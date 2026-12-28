"""Test scheduled runs of a workflow"""

import pickle
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from dotflow import action
from dotflow.abc.scheduler import Scheduler
from dotflow.core.config import Config
from dotflow.core.dotflow import DotFlow
from dotflow.core.types.status import TypeStatus
from dotflow.providers.server_default import ServerDefault
from dotflow.providers.storage_default import StorageDefault
from dotflow.providers.storage_file import StorageFile

calls = []
failures = []

FIXED_ID = "9f1c2b3a-4d5e-4f60-8a7b-1c2d3e4f5a6b"


@action
def first_step():
    calls.append("first")
    return "first"


@action
def second_step(previous_context):
    calls.append("second")

    if failures:
        raise ValueError(failures.pop())

    return f"{previous_context.storage}-second"


@action
def fail_on_first_run(initial_context):
    path = Path(initial_context.storage)

    if not path.exists():
        path.touch()
        raise ValueError("boom")


@action
def count_run(initial_context):
    with Path(initial_context.storage).open("a") as file:
        file.write("run\n")

    return "done"


class SchedulerTicks(Scheduler):
    def __init__(self, ticks: int = 3):
        self.ticks = ticks
        self.runs = []

    def start(self, workflow, **kwargs) -> None:
        for _ in range(self.ticks):
            self.runs.append(workflow(**kwargs))

    def stop(self) -> None:
        pass


class TestScheduledRuns(unittest.TestCase):
    def setUp(self):
        calls.clear()
        failures.clear()

    def build(self, ticks=3, storage=None, **kwargs):
        scheduler = SchedulerTicks(ticks=ticks)
        config = Config(
            storage=storage or StorageDefault(), scheduler=scheduler
        )
        workflow = DotFlow(config=config, **kwargs)
        workflow.task.add(step=first_step)
        workflow.task.add(step=second_step)

        return workflow, scheduler

    def outputs(self, scheduler):
        return [
            run.tasks[-1].current_context.storage for run in scheduler.runs
        ]

    def test_every_tick_runs(self):
        for mode in ("sequential", "background", "parallel"):
            with self.subTest(mode=mode):
                workflow, scheduler = self.build()

                workflow.schedule(mode=mode)

                self.assertEqual(len(set(map(id, scheduler.runs))), 3)

                for run in scheduler.runs:
                    self.assertEqual(
                        [task.status for task in run.tasks],
                        [TypeStatus.COMPLETED] * 2,
                    )

    def test_each_tick_has_its_own_identifiers(self):
        workflow, scheduler = self.build()

        workflow.schedule()

        workflow_ids = {run.workflow_id for run in scheduler.runs}
        task_ids = {
            task.task_id for run in scheduler.runs for task in run.tasks
        }
        self.assertEqual(len(workflow_ids), 3)
        self.assertEqual(len(task_ids), 6)
        self.assertEqual(scheduler.runs[0].workflow_id, workflow.workflow_id)

    def test_fixed_workflow_id_does_not_accumulate_outputs(self):
        with tempfile.TemporaryDirectory() as path:
            workflow, scheduler = self.build(
                storage=StorageFile(path=path), workflow_id=FIXED_ID
            )

            workflow.schedule()

        self.assertEqual(
            {run.workflow_id for run in scheduler.runs}, {FIXED_ID}
        )
        self.assertEqual(self.outputs(scheduler), ["first-second"] * 3)

    def test_resume_continues_the_failed_run_then_starts_over(self):
        for workflow_id in (None, FIXED_ID):
            with (
                self.subTest(workflow_id=workflow_id),
                tempfile.TemporaryDirectory() as path,
            ):
                calls.clear()
                failures.append("boom")
                workflow, scheduler = self.build(
                    storage=StorageFile(path=path), workflow_id=workflow_id
                )

                workflow.schedule(resume=True)

                self.assertEqual(
                    calls,
                    ["first", "second", "second", "first", "second"],
                )
                self.assertEqual(
                    self.outputs(scheduler)[1:], ["first-second"] * 2
                )

    def test_parallel_resume_continues_the_failed_run(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            scheduler = SchedulerTicks(ticks=3)
            workflow = DotFlow(
                config=Config(
                    storage=StorageFile(path=path / "storage"),
                    scheduler=scheduler,
                )
            )
            workflow.task.add(
                step=count_run, initial_context=str(path / "count")
            )
            workflow.task.add(
                step=fail_on_first_run, initial_context=str(path / "failed")
            )

            workflow.schedule(mode="parallel", resume=True)

            runs = (path / "count").read_text().splitlines()

        failed, resumed, restarted = scheduler.runs
        self.assertEqual(failed.workflow_id, resumed.workflow_id)
        self.assertNotEqual(resumed.workflow_id, restarted.workflow_id)
        self.assertEqual(len(runs), 2)

    def test_resume_after_a_failed_start(self):
        failures.append("boom")
        workflow, scheduler = self.build(ticks=2)
        workflow.start()

        workflow.schedule(resume=True)

        self.assertEqual(
            calls, ["first", "second", "second", "first", "second"]
        )

    def test_ticks_do_not_share_task_errors(self):
        failures.append("boom")
        workflow, scheduler = self.build(ticks=2)

        workflow.schedule()

        failed, completed = (run.tasks[-1] for run in scheduler.runs)
        self.assertEqual(len(failed.errors), 1)
        self.assertEqual(completed.errors, [])
        self.assertEqual(completed.status, TypeStatus.COMPLETED)

    def test_result_reflects_the_last_run(self):
        workflow, _ = self.build()

        workflow.schedule()

        self.assertEqual(workflow.result_storage(), ["first", "first-second"])

    def test_in_memory_storage_does_not_grow(self):
        storage = StorageDefault()
        workflow, _ = self.build(storage=storage)

        workflow.schedule(resume=True)

        self.assertEqual(list(storage.list_keys("")), [])

    def test_error_after_completed_run_is_not_resumed(self):
        workflow, scheduler = self.build(ticks=1)
        on_success = MagicMock(side_effect=[RuntimeError("callback"), None])
        runner = workflow.schedule.keywords["workflow"]

        with self.assertRaises(RuntimeError):
            runner(resume=True, on_success=on_success)

        runner(resume=True, on_success=on_success)

        self.assertEqual(calls, ["first", "second"] * 2)

    def test_every_failed_overlapping_run_is_resumed(self):
        barrier = threading.Barrier(2, timeout=10)
        attempts = []

        @action
        def fail_once():
            attempts.append("run")

            if len(attempts) <= 2:
                barrier.wait()
                raise ValueError("boom")

        workflow = DotFlow(config=Config(scheduler=SchedulerTicks(ticks=0)))
        workflow.task.add(step=fail_once)
        runner = workflow.schedule.keywords["workflow"]
        failed = []
        threads = [
            threading.Thread(
                target=lambda: failed.append(runner(resume=True).workflow_id)
            )
            for _ in range(2)
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=10)

        resumed = [runner(resume=True).workflow_id for _ in range(2)]

        self.assertEqual(set(resumed), set(failed))

    def test_new_runs_are_registered_on_the_server(self):
        server = ServerDefault()
        server.create_workflow = MagicMock()
        server.create_task = MagicMock()
        config = Config(server=server, scheduler=SchedulerTicks(ticks=3))
        workflow = DotFlow(config=config)
        workflow.task.add(step=first_step)

        workflow.schedule()

        self.assertEqual(server.create_workflow.call_count, 3)
        self.assertEqual(server.create_task.call_count, 3)

    def test_start_still_ignores_duplicate_calls(self):
        workflow, _ = self.build()
        first = workflow.start()

        workflow.schedule()

        self.assertIs(workflow.start(), first)
        self.assertEqual(calls.count("first"), 4)

    def test_overlapping_ticks_are_isolated(self):
        barrier = threading.Barrier(2, timeout=10)

        @action
        def wait_for_the_other():
            barrier.wait()
            return "done"

        workflow = DotFlow(config=Config(scheduler=SchedulerTicks(ticks=0)))
        workflow.task.add(step=wait_for_the_other)
        runner = workflow.schedule.keywords["workflow"]
        runs = []
        threads = [
            threading.Thread(target=lambda: runs.append(runner(resume=True)))
            for _ in range(2)
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=10)

        self.assertEqual(len({run.workflow_id for run in runs}), 2)
        self.assertEqual(
            [run.tasks[0].status for run in runs], [TypeStatus.COMPLETED] * 2
        )

    def test_workflow_stays_picklable(self):
        copied = pickle.loads(pickle.dumps(DotFlow()))

        self.assertIsNotNone(copied.schedule)


if __name__ == "__main__":
    unittest.main()
