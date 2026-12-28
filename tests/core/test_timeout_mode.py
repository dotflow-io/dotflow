"""Test the timeout modes"""

import os
import pickle
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import (
    active_children,
    current_process,
    get_all_start_methods,
)
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

from dotflow import Config, DotFlow
from dotflow.core.action import Action as action
from dotflow.core.context import Context
from dotflow.core.engine import TaskEngine
from dotflow.core.exception import InvalidTimeoutMode
from dotflow.core.task import Task
from dotflow.core.types import TypeStatus, TypeTimeout
from dotflow.core.workflow import Parallel
from tests.mocks import simple_step
from tests.mocks.step_timeout import (
    StepClass,
    deadline_after_first_tick,
    run_with_deadline_after_first_tick,
    step_exits,
    step_ignores_sigterm,
    step_outlives_its_worker,
    step_overruns_with_retry,
    step_raises_custom_error,
    step_raises_timeout_error,
    step_raises_value_error,
    step_returns_large_output,
    step_returns_lock,
    step_returns_pid,
    step_ticks_forever,
    wait_for_ticks,
)

ROOT = Path(__file__).parents[2]

TICKS_SCRIPT = """
import sys

from dotflow import DotFlow
from tests.mocks.step_timeout import step_ticks_forever

if __name__ == "__main__":
    step_ticks_forever.timeout = 60
    workflow = DotFlow()
    workflow.task.add(step=step_ticks_forever, initial_context=sys.argv[1])
    workflow.start()
"""

MODES_SCRIPT = """
from dotflow import DotFlow
from tests.mocks.step_timeout import step_returns_pid

if __name__ == "__main__":
    for mode in ("sequential", "parallel", "sequential_group"):
        workflow = DotFlow()
        workflow.task.add(step=step_returns_pid)
        workflow.start(mode=mode)
        print(mode, workflow.task.queue[0].status)
"""


def script_environment(**extra) -> dict:
    return {**os.environ, "PYTHONPATH": str(ROOT), **extra}


def run_step(
    step, initial_context=None, previous_context=None, config=None
) -> Task:
    task = Task(
        task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        step=step,
        initial_context=initial_context,
        config=config,
    )
    engine = TaskEngine(
        task=task,
        workflow_id=uuid4(),
        previous_context=previous_context or Context(),
    )

    with engine.start():
        engine.execute_with_retry()

    return task


class TestTimeoutOption(unittest.TestCase):
    def test_default_mode_is_thread(self):
        self.assertEqual(action(timeout=1).timeout_mode, TypeTimeout.THREAD)

    def test_mode_reaches_the_decorated_step(self):
        self.assertEqual(step_ticks_forever.timeout_mode, TypeTimeout.PROCESS)

    def test_mode_survives_the_trip_to_a_worker_process(self):
        step = action(timeout=5, timeout_mode=TypeTimeout.PROCESS)(simple_step)
        task = Task(task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV", step=step)

        restored = pickle.loads(pickle.dumps(task))

        self.assertEqual(restored.step.timeout, 5)
        self.assertEqual(restored.step.timeout_mode, TypeTimeout.PROCESS)

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(InvalidTimeoutMode):
            action(timeout=1, timeout_mode="fiber")


class TestThreadTimeout(unittest.TestCase):
    def test_thread_keeps_running_after_the_timeout(self):
        release = Event()
        finished = Event()

        @action(timeout=0.2)
        def slow_step():
            release.wait(30)
            finished.set()

        task = run_step(slow_step)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertIn("keeps running", task.errors[-1].message)
        self.assertFalse(finished.is_set())

        release.set()

        self.assertTrue(finished.wait(10))


class TestProcessTimeout(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "ticks"

    def assert_step_stopped(self, task: Task) -> None:
        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertEqual(task.errors[-1].exception, "TimeoutError")
        self.assertIn("being stopped", task.errors[-1].message)

        size = self.path.stat().st_size
        sleep(0.5)

        self.assertGreater(size, 0)
        self.assertEqual(self.path.stat().st_size, size)
        self.assertEqual(active_children(), [])

    def test_timeout_error_raised_by_the_step_is_retried(self):
        task = run_step(step_raises_timeout_error)

        self.assertEqual(task.retry_count, 1)
        self.assertEqual(task.errors[-1].message, "connection timed out")

    def test_task_timeout_is_not_retried(self):
        task = run_step(step_overruns_with_retry)

        self.assertEqual(task.retry_count, 0)
        self.assertEqual(task.errors[-1].exception, "TimeoutError")
        self.assertIn("being stopped", task.errors[-1].message)

    def test_step_is_stopped_at_the_deadline(self):
        started = monotonic()

        with deadline_after_first_tick(str(self.path)):
            task = run_step(step_ticks_forever, initial_context=str(self.path))

        self.assertLess(monotonic() - started, 20)
        self.assert_step_stopped(task)

    def test_step_that_ignores_sigterm_is_killed(self):
        with (
            patch("dotflow.core.isolation.STOP_GRACE_SECONDS", 1),
            deadline_after_first_tick(str(self.path)),
        ):
            task = run_step(
                step_ignores_sigterm, initial_context=str(self.path)
            )

        self.assert_step_stopped(task)

    def test_step_is_stopped_inside_a_parallel_worker(self):
        start_worker = Parallel._start_worker

        def start_with_deadline_after_first_tick(flow, target, *args):
            return start_worker(
                flow,
                run_with_deadline_after_first_tick,
                str(self.path),
                target,
                *args,
            )

        workflow = DotFlow()
        workflow.task.add(
            step=step_ticks_forever, initial_context=str(self.path)
        )

        with patch.object(
            Parallel, "_start_worker", start_with_deadline_after_first_tick
        ):
            workflow.start(mode="parallel")

        self.assert_step_stopped(workflow.task.queue[0])

    def test_step_runs_in_another_process_with_its_contexts(self):
        task = run_step(
            step_returns_pid,
            initial_context={"a": 1},
            previous_context=Context(storage={"b": 2}),
        )
        output = task.current_context.storage

        self.assertEqual(task.status, TypeStatus.COMPLETED)
        self.assertNotEqual(output["pid"], os.getpid())
        self.assertEqual(output["initial"], {"a": 1})
        self.assertEqual(output["previous"], {"b": 2})

    def test_large_output_is_returned(self):
        task = run_step(step_returns_large_output)

        self.assertEqual(task.status, TypeStatus.COMPLETED)
        self.assertEqual(len(task.current_context.storage), 5_000_000)

    def test_class_step_runs_in_another_process(self):
        task = run_step(StepClass)

        self.assertEqual(task.status, TypeStatus.COMPLETED)
        self.assertNotEqual(
            task.current_context.storage[0].storage["pid"], os.getpid()
        )

    def test_step_error_is_reported_and_retried(self):
        task = run_step(step_raises_value_error)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertEqual(task.retry_count, 1)
        self.assertEqual(task.errors[-1].exception, "ValueError")
        self.assertEqual(task.errors[-1].message, "broken input")
        self.assertIn("in step_raises_value_error", task.errors[-1].traceback)

    def test_error_that_cannot_be_rebuilt_keeps_its_text(self):
        task = run_step(step_raises_custom_error)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertEqual(task.errors[-1].message, "CustomError: 42: custom")

    def test_result_that_cannot_be_pickled_fails_the_task(self):
        task = run_step(step_returns_lock)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertEqual(task.errors[-1].exception, "ResultNotPicklable")

    def test_process_that_dies_fails_the_task(self):
        task = run_step(step_exits)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertIn("exit code 7", task.errors[-1].message)

    def test_environment_chooses_the_start_method(self):
        for name in get_all_start_methods():
            with (
                self.subTest(name),
                patch.dict(os.environ, {"DOTFLOW_MP_CONTEXT": name}),
            ):
                task = run_step(step_returns_pid)

                self.assertEqual(
                    task.current_context.storage["process"].lower(),
                    f"{name}process",
                )

    def test_config_wins_over_the_environment(self):
        for name in get_all_start_methods():
            config = Config(mp_context=name)

            with (
                self.subTest(name),
                patch.dict(os.environ, {"DOTFLOW_MP_CONTEXT": "unknown"}),
            ):
                task = run_step(step_returns_pid, config=config)

                self.assertEqual(
                    task.current_context.storage["process"].lower(),
                    f"{name}process",
                )

    def test_step_is_stopped_with_every_start_method(self):
        for name in get_all_start_methods():
            self.path.unlink(missing_ok=True)

            with (
                self.subTest(name),
                patch.dict(os.environ, {"DOTFLOW_MP_CONTEXT": name}),
                deadline_after_first_tick(str(self.path)),
            ):
                task = run_step(
                    step_ticks_forever, initial_context=str(self.path)
                )

                self.assert_step_stopped(task)

    def test_unknown_start_method_fails_the_task(self):
        with patch.dict(os.environ, {"DOTFLOW_MP_CONTEXT": "unknown"}):
            task = run_step(step_returns_pid)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertIn("unknown", task.errors[-1].message)

    def test_step_ends_when_the_workflow_process_is_killed(self):
        for name in get_all_start_methods():
            self.path.unlink(missing_ok=True)

            with self.subTest(name):
                workflow = subprocess.Popen(
                    [sys.executable, "-c", TICKS_SCRIPT, str(self.path)],
                    env=script_environment(DOTFLOW_MP_CONTEXT=name),
                )
                self.addCleanup(workflow.kill)

                self.assertTrue(wait_for_ticks(str(self.path)))

                workflow.kill()
                workflow.wait()
                sleep(2)
                size = self.path.stat().st_size
                sleep(0.5)

                self.assertEqual(self.path.stat().st_size, size)

    def test_parallel_run_ends_when_a_worker_is_killed(self):
        started = monotonic()
        workflow = DotFlow()
        workflow.task.add(step=step_outlives_its_worker)
        workflow.start(mode="parallel")

        self.assertLess(monotonic() - started, 30)
        self.assertEqual(workflow.task.queue[0].status, TypeStatus.FAILED)

    def test_every_mode_works_with_every_start_method(self):
        for name in get_all_start_methods():
            with self.subTest(name):
                result = subprocess.run(
                    [sys.executable, "-c", MODES_SCRIPT],
                    env=script_environment(DOTFLOW_MP_CONTEXT=name),
                    capture_output=True,
                    text=True,
                    check=True,
                )

                for mode in ("sequential", "parallel", "sequential_group"):
                    self.assertIn(f"{mode} Completed", result.stdout)

    def test_step_runs_from_a_background_thread(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(run_step, step_returns_large_output).result()

        self.assertEqual(task.status, TypeStatus.COMPLETED)

    def test_daemonic_process_fails_the_task(self):
        with patch.dict(current_process()._config, {"daemon": True}):
            task = run_step(step_returns_large_output)

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertIn("daemonic", task.errors[-1].message)
