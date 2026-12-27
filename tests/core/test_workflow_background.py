"""Test context of controller"""

import unittest
from unittest.mock import ANY, Mock, patch
from uuid import uuid4

from dotflow import action
from dotflow.core.config import Config
from dotflow.core.exception import TaskError
from dotflow.core.task import Task
from dotflow.core.types import TypeExecution, TypeStatus
from dotflow.core.types.workflow import WorkflowStatus
from dotflow.core.workflow import Background, Manager, grouper
from tests.mocks import (
    action_step,
    action_step_with_error,
    simple_callback,
)


class TestWorkflowBackground(unittest.TestCase):
    def setUp(self):
        self.workflow_id = uuid4()
        self.ignore = False

    def test_instantiating_background_class(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]
        groups = grouper(tasks=tasks)

        execution = Background(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.thread.join()
        tasks = execution.get_tasks()

        self.assertListEqual(tasks, tasks)
        self.assertDictEqual(execution.groups, groups)
        self.assertEqual(execution.workflow_id, self.workflow_id)
        self.assertEqual(execution.ignore, self.ignore)

    def test_workflow_with_background_function_completed(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]

        execution = Background(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=grouper(tasks=tasks),
        )

        execution.thread.join()
        tasks = execution.get_tasks()

        self.assertEqual(tasks[0].status, TypeStatus.COMPLETED)
        self.assertEqual(tasks[0].current_context.storage, {"foo": "bar"})
        self.assertEqual(tasks[0].errors, [])

    def test_workflow_with_background_function_failed(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step_with_error,
                callback=simple_callback,
            )
        ]

        execution = Background(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=grouper(tasks=tasks),
        )

        execution.thread.join()
        tasks = execution.get_tasks()

        self.assertEqual(tasks[0].status, TypeStatus.FAILED)
        self.assertIsNone(tasks[0].current_context.storage)
        self.assertIsInstance(tasks[0].errors[-1], TaskError)
        self.assertEqual(tasks[0].errors[-1].message, "Fail!")

    def test_instantiating_background_setup_queue(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]
        groups = grouper(tasks=tasks)

        execution = Background(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.thread.join()
        execution.setup_queue()

        self.assertListEqual(execution.queue, [])

    def test_instantiating_background_flow_callback(self):
        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=action_step,
            callback=simple_callback,
        )
        groups = grouper(tasks=[task])

        execution = Background(
            tasks=[task],
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.thread.join()
        execution.setup_queue()
        execution._flow_callback(task=task)

        tasks = execution.get_tasks()
        self.assertEqual(tasks[0].task_id, "01ARZ3NDEKTSV4RRFFQ69G5FAV")


@action
def asserting_step():
    raise AssertionError("boom")


@action
def exiting_step():
    raise SystemExit(1)


def pausing_callback(task):
    task.status = TypeStatus.PAUSED


def raising_callback(**_kwargs):
    raise ValueError("callback")


class TestWorkflowBackgroundInterrupted(unittest.TestCase):
    def setUp(self):
        self.on_success = Mock()
        self.on_failure = Mock()
        self.config = Config()
        self.config.server = Mock()

        hook = patch("threading.excepthook")
        self.excepthook = hook.start()
        self.addCleanup(hook.stop)

    def run_steps(self, *steps, **task_kwargs):
        tasks = [
            Task(
                task_id=str(index),
                step=step,
                config=self.config,
                **task_kwargs,
            )
            for index, step in enumerate(steps)
        ]
        manager = Manager(
            tasks=tasks,
            mode=TypeExecution.BACKGROUND,
            on_success=self.on_success,
            on_failure=self.on_failure,
            config=self.config,
        )
        manager.cleanup.join(timeout=10)

        return tasks

    def assert_failed(self, tasks, statuses):
        self.on_success.assert_not_called()
        self.on_failure.assert_called_once_with(tasks=tasks)
        self.config.server.update_workflow.assert_called_with(
            workflow=ANY, status=WorkflowStatus.FAILED
        )
        self.assertEqual([task.status for task in tasks], statuses)

    def test_assertion_in_a_step_fails_the_workflow(self):
        tasks = self.run_steps(asserting_step, action_step)

        self.assert_failed(tasks, [TypeStatus.FAILED, TypeStatus.NOT_STARTED])
        self.assertEqual(tasks[0].errors[-1].message, "boom")
        self.excepthook.assert_called_once()

    def test_exit_in_a_step_fails_the_workflow(self):
        tasks = self.run_steps(exiting_step, action_step)

        self.assert_failed(tasks, [TypeStatus.FAILED, TypeStatus.NOT_STARTED])
        self.assertEqual(tasks[0].errors[-1].exception, "SystemExit")

    def test_raising_callback_fails_the_workflow(self):
        tasks = self.run_steps(
            action_step, action_step, callback=raising_callback
        )

        self.assert_failed(
            tasks, [TypeStatus.COMPLETED, TypeStatus.NOT_STARTED]
        )

    def test_raising_callback_of_the_last_task_fails_the_workflow(self):
        tasks = self.run_steps(action_step, callback=raising_callback)

        self.assert_failed(tasks, [TypeStatus.COMPLETED])

    def test_task_that_did_not_complete_fails_the_workflow(self):
        tasks = self.run_steps(action_step, callback=pausing_callback)

        self.assert_failed(tasks, [TypeStatus.PAUSED])

    def test_completed_tasks_call_on_success(self):
        tasks = self.run_steps(action_step, action_step)

        self.on_success.assert_called_once_with(tasks=tasks)
        self.on_failure.assert_not_called()
