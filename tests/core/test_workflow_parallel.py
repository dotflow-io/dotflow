"""Test context of controller"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from dotflow import action
from dotflow.core.config import Config
from dotflow.core.task import Task, TaskError
from dotflow.core.types import TypeStatus
from dotflow.core.workflow import Manager, Parallel, grouper
from dotflow.providers.storage_default import StorageDefault
from dotflow.providers.storage_file import StorageFile
from tests.mocks import (
    action_step,
    action_step_with_error,
    simple_callback,
)


class TestWorkflowParallel(unittest.TestCase):
    def setUp(self):
        self.workflow_id = uuid4()
        self.ignore = False

    def test_instantiating_parallel_class(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]
        groups = grouper(tasks=tasks)

        execution = Parallel(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        tasks = execution.get_tasks()

        self.assertListEqual(tasks, tasks)
        self.assertDictEqual(execution.groups, groups)
        self.assertEqual(execution.workflow_id, self.workflow_id)
        self.assertEqual(execution.ignore, self.ignore)

    def test_workflow_with_parallel_function_completed(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]

        execution = Parallel(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=grouper(tasks=tasks),
        )

        tasks = execution.get_tasks()

        self.assertEqual(tasks[0].status, TypeStatus.COMPLETED)
        self.assertEqual(tasks[0].current_context.storage, {"foo": "bar"})
        self.assertEqual(tasks[0].errors, [])

    def test_workflow_with_parallel_function_failed(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step_with_error,
                callback=simple_callback,
            )
        ]

        execution = Parallel(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=grouper(tasks=tasks),
        )

        tasks = execution.get_tasks()

        self.assertEqual(tasks[0].status, TypeStatus.FAILED)
        self.assertIsNone(tasks[0].current_context.storage)
        self.assertIsInstance(tasks[0].errors[-1], TaskError)
        self.assertEqual(tasks[0].errors[-1].message, "Fail!")

    def test_instantiating_parallel_setup_queue(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]
        groups = grouper(tasks=tasks)

        execution = Parallel(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.setup_queue()

        self.assertListEqual(execution.queue, [])

    def test_instantiating_parallel_flow_callback(self):
        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=action_step,
            callback=simple_callback,
        )
        groups = grouper(tasks=[task])

        execution = Parallel(
            tasks=[task],
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.setup_queue()
        execution._flow_callback(task=task)

        tasks = execution.get_tasks()
        self.assertEqual(tasks[0].task_id, "01ARZ3NDEKTSV4RRFFQ69G5FAV")


@action
def recording_step(initial_context):
    path = Path(initial_context.storage)

    with path.open("a") as file:
        file.write("run\n")

    return path.name


def raising_callback(task):
    raise ValueError("callback")


def exiting_callback(task):
    raise SystemExit(1)


class TestWorkflowParallelCallback(unittest.TestCase):
    def build_task(self, step=action_step, callback=raising_callback):
        return Task(task_id="1", step=step, callback=callback)

    def test_broken_callback_keeps_a_completed_task(self):
        for callback in (raising_callback, exiting_callback):
            with self.subTest(callback=callback.__name__):
                on_success = Mock()

                manager = Manager(
                    tasks=[self.build_task(callback=callback)],
                    mode="parallel",
                    on_success=on_success,
                )

                task = manager.tasks[0]
                self.assertEqual(task.status, TypeStatus.COMPLETED)
                self.assertEqual(task.current_context.storage, {"foo": "bar"})
                self.assertEqual(task.errors, [])
                on_success.assert_called_once_with(tasks=manager.tasks)

    def test_raising_callback_keeps_the_error_of_a_failed_task(self):
        manager = Manager(
            tasks=[self.build_task(step=action_step_with_error)],
            mode="parallel",
        )

        task = manager.tasks[0]
        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertEqual([error.message for error in task.errors], ["Fail!"])

    def test_callback_error_is_logged(self):
        report = Mock()
        task = self.build_task()

        with patch("dotflow.core.workflow.logger") as logger:
            Parallel._run_task(task, uuid4(), None, report)

        logger.error.assert_called_once()
        self.assertEqual(str(logger.error.call_args.args[-1]), "callback")
        report.assert_called_once_with(task=task)


class TestWorkflowParallelResume(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.workflow_id = uuid4()

    def run_tasks(self, storage, names, **kwargs):
        config = Config(storage=storage)
        manager = Manager(
            tasks=[
                Task(
                    task_id=name,
                    step=recording_step,
                    initial_context=str(self.path / name),
                    workflow_id=self.workflow_id,
                    config=config,
                )
                for name in names
            ],
            mode="parallel",
            workflow_id=self.workflow_id,
            config=config,
            **kwargs,
        )

        return manager.tasks

    def count_runs(self, name):
        return len((self.path / name).read_text().splitlines())

    def test_resume_runs_only_the_tasks_without_a_checkpoint(self):
        for storage in (
            StorageFile(path=self.path / "storage"),
            StorageDefault(),
        ):
            with self.subTest(storage=type(storage).__name__):
                first = f"{type(storage).__name__}-first"
                second = f"{type(storage).__name__}-second"
                on_success = Mock()
                self.run_tasks(storage, [first])

                tasks = self.run_tasks(
                    storage,
                    [first, second],
                    resume=True,
                    on_success=on_success,
                )

                self.assertEqual(self.count_runs(first), 1)
                self.assertEqual(self.count_runs(second), 1)
                self.assertEqual(
                    [task.status for task in tasks],
                    [TypeStatus.COMPLETED] * 2,
                )
                self.assertEqual(
                    [task.current_context.storage for task in tasks],
                    [first, second],
                )
                on_success.assert_called_once_with(tasks=tasks)

    def test_without_resume_every_task_runs_again(self):
        storage = StorageFile(path=self.path / "storage")

        for _ in range(2):
            self.run_tasks(storage, ["first"])

        self.assertEqual(self.count_runs("first"), 2)
