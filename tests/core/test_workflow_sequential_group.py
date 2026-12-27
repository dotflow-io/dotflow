"""Test context of controller"""

import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from dotflow.core.task import Task, TaskError
from dotflow.core.types import TypeStatus
from dotflow.core.workflow import Manager, SequentialGroup, grouper
from tests.mocks import (
    action_step,
    action_step_with_error,
    simple_callback,
)


class TestWorkflowSequentialGroup(unittest.TestCase):
    def setUp(self):
        self.workflow_id = uuid4()
        self.ignore = False

    def test_instantiating_sequential_group_class(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]
        groups = grouper(tasks=tasks)

        execution = SequentialGroup(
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

    def test_workflow_with_sequential_group_function_completed(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]

        execution = SequentialGroup(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=grouper(tasks=tasks),
        )

        tasks = execution.get_tasks()

        self.assertEqual(tasks[0].status, TypeStatus.COMPLETED)
        self.assertEqual(tasks[0].current_context.storage, {"foo": "bar"})
        self.assertEqual(tasks[0].errors, [])

    def test_workflow_with_sequential_group_function_failed(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step_with_error,
                callback=simple_callback,
            )
        ]

        execution = SequentialGroup(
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

    def test_instantiating_sequential_group_setup_queue(self):
        tasks = [
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=simple_callback,
            )
        ]
        groups = grouper(tasks=tasks)

        execution = SequentialGroup(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.setup_queue()

        self.assertListEqual(execution.queue, [])

    def test_instantiating_sequential_group_flow_callback(self):
        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=action_step,
            callback=simple_callback,
        )
        groups = grouper(tasks=[task])

        execution = SequentialGroup(
            tasks=[task],
            workflow_id=self.workflow_id,
            ignore=self.ignore,
            groups=groups,
        )

        execution.setup_queue()
        execution._flow_callback(task=task)

        tasks = execution.get_tasks()
        self.assertEqual(tasks[0].task_id, "01ARZ3NDEKTSV4RRFFQ69G5FAV")


def raising_callback(task):
    raise ValueError("callback")


class TestWorkflowSequentialGroupCallback(unittest.TestCase):
    def build_tasks(self, step=action_step):
        return [
            Task(
                task_id=str(index),
                step=step,
                callback=raising_callback,
                group_name=group_name,
            )
            for index, group_name in enumerate(["a", "a", "b"])
        ]

    def test_raising_callback_keeps_the_results_and_the_group_runs(self):
        for mode in ("sequential", "sequential_group"):
            with self.subTest(mode=mode):
                on_success = Mock()

                tasks = Manager(
                    tasks=self.build_tasks(), mode=mode, on_success=on_success
                ).tasks

                for task in tasks:
                    self.assertEqual(task.status, TypeStatus.COMPLETED)
                    self.assertEqual(
                        task.current_context.storage, {"foo": "bar"}
                    )
                    self.assertEqual(task.errors, [])

                on_success.assert_called_once_with(tasks=tasks)

    def test_raising_callback_keeps_the_error_of_a_failed_task(self):
        tasks = Manager(
            tasks=self.build_tasks(step=action_step_with_error),
            mode="sequential_group",
            keep_going=True,
        ).tasks

        for task in tasks:
            self.assertEqual(task.status, TypeStatus.FAILED)
            self.assertEqual(
                [error.message for error in task.errors], ["Fail!"]
            )

    def test_callback_error_is_logged(self):
        task = self.build_tasks()[0]
        report = Mock()

        with patch("dotflow.core.workflow.logger") as logger:
            SequentialGroup._finish_task(task=task, flow_callback=report)

        logger.error.assert_called_once()
        self.assertEqual(str(logger.error.call_args.args[-1]), "callback")
        report.assert_called_once_with(task=task)
