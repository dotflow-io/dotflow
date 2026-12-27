"""Test context of task"""

import json
import unittest
from uuid import uuid4

from dotflow.core.action import Action
from dotflow.core.config import Config
from dotflow.core.context import Context
from dotflow.core.exception import (
    ImportModuleError,
    MissingActionDecorator,
    NotCallableObject,
)
from dotflow.core.serializers.task import SerializerTask, SerializerTaskError
from dotflow.core.task import Task
from dotflow.core.types.status import TypeStatus
from tests.mocks import action_step, simple_callback, simple_step


class TestTask(unittest.TestCase):
    def setUp(self):
        self.task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=action_step,
            callback=simple_callback,
        )
        self.content = {"foo": "bar"}

    def test_instantiating_task_class(self):
        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            initial_context=Context(storage=self.content),
            step=action_step,
            callback=simple_callback,
        )

        self.assertIsInstance(task.initial_context, Context)
        self.assertIsInstance(task.current_context, Context)
        self.assertIsInstance(task.previous_context, Context)
        self.assertEqual(task.errors, [])
        self.assertEqual(task.group_name, "default")

    def test_task_id(self):
        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            initial_context=Context(storage=self.content),
            step=action_step,
            callback=simple_callback,
        )

        self.assertEqual(task.task_id, "01ARZ3NDEKTSV4RRFFQ69G5FAV")

    def test_workflow_id(self):
        workflow_id = uuid4()

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            workflow_id=workflow_id,
            initial_context=Context(storage=self.content),
            step=action_step,
            callback=simple_callback,
        )

        self.assertEqual(task.workflow_id, workflow_id)

    def test_task_schema(self):
        expected_error_message = "System error"
        expected_duration = 1.0
        expected_workflow_id = uuid4()

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            workflow_id=expected_workflow_id,
            initial_context=Context(storage=self.content),
            step=action_step,
            callback=simple_callback,
        )

        try:
            raise SystemError(expected_error_message)
        except Exception as error:
            task.errors = error

        task.current_context = self.content
        task.previous_context = self.content
        task.duration = expected_duration

        schema = task.schema()

        self.assertIsInstance(schema, SerializerTask)
        self.assertIsInstance(schema.errors[-1], SerializerTaskError)

        self.assertEqual(schema.task_id, "01ARZ3NDEKTSV4RRFFQ69G5FAV")
        self.assertEqual(schema.workflow_id, expected_workflow_id)
        self.assertEqual(schema.status, TypeStatus.NOT_STARTED)
        self.assertEqual(schema.errors[-1].message, expected_error_message)
        self.assertEqual(schema.duration, expected_duration)
        self.assertEqual(schema.initial_context, json.dumps(self.content))
        self.assertEqual(schema.current_context, json.dumps(self.content))
        self.assertEqual(schema.previous_context, json.dumps(self.content))
        self.assertEqual(schema.group_name, "default")

    def test_task_result(self):
        expected_duration = 1.0
        expected_workflow_id = uuid4()
        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            workflow_id=expected_workflow_id,
            initial_context=Context(storage=self.content),
            step=action_step,
            callback=simple_callback,
        )

        task.current_context = self.content
        task.previous_context = self.content
        task.duration = expected_duration

        result = task.result()
        self.assertEqual(result["task_id"], "01ARZ3NDEKTSV4RRFFQ69G5FAV")
        self.assertEqual(
            result["workflow_id"],
            str(expected_workflow_id),
        )
        self.assertEqual(result["status"], "Not started")
        self.assertEqual(result["duration"], expected_duration)
        self.assertEqual(result["retry_count"], 0)
        self.assertEqual(result["error"], None)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["group_name"], "default")
        self.assertIn("created_at", result)
        self.assertIn("started_at", result)
        self.assertIn("finished_at", result)


class TestTaskSetter(unittest.TestCase):
    def setUp(self):
        self.task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=action_step,
            callback=simple_callback,
        )
        self.content = {"foo": "bar"}

    def test_set_step_with_path_module_success(self):
        input_value = "tests.mocks.step_function:action_step"
        expected_value = Action

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=input_value,
            callback=simple_callback,
        )

        self.assertIsInstance(task.step, expected_value)

    def test_set_step_with_path_module_fail(self):
        input_value = "tests.mocks.step_function:XPTO"

        with self.assertRaises(ImportModuleError):
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=input_value,
                callback=simple_callback,
            )

    def test_set_step_with_dot_format_fallback_success(self):
        input_value = "tests.mocks.step_function.action_step"
        expected_value = Action

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=input_value,
            callback=simple_callback,
        )

        self.assertIsInstance(task.step, expected_value)

    def test_set_step_with_function_success(self):
        input_value = action_step
        expected_value = Action

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=input_value,
            callback=simple_callback,
        )

        self.assertIsInstance(task.step, expected_value)

    def test_set_step_with_function_fail(self):
        input_value = simple_step

        with self.assertRaises(MissingActionDecorator):
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=input_value,
                callback=simple_callback,
            )

    def test_set_callback_with_path_module_success(self):
        input_value = "tests.mocks.step_function:action_step"
        expected_value = Action

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            step=action_step,
            callback=input_value,
        )

        self.assertIsInstance(task.step, expected_value)

    def test_set_callback_with_path_module_fail(self):
        input_value = "tests.mocks.step_function:XPTO"

        with self.assertRaises(ImportModuleError):
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=input_value,
            )

    def test_set_callback_with_path_module_not_callable_fail(self):
        input_value = "tests.mocks.constants:NOT_CALLABLE"

        with self.assertRaises(NotCallableObject):
            Task(
                task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
                step=action_step,
                callback=input_value,
            )

    def test_set_initial_context(self):
        expected_value = Context(storage=self.content)

        self.task.initial_context = expected_value
        self.assertEqual(
            self.task.initial_context.storage, expected_value.storage
        )

    def test_set_previous_context(self):
        expected_value = Context(storage=self.content)

        self.task.previous_context = expected_value
        self.assertEqual(
            self.task.previous_context.storage, expected_value.storage
        )

    def test_set_current_context(self):
        expected_value = Context(storage=self.content)

        self.task.current_context = expected_value
        self.assertEqual(
            self.task.current_context.storage, expected_value.storage
        )

    def test_set_duration(self):
        expected_value = 42

        self.task.duration = expected_value
        self.assertEqual(self.task.duration, expected_value)

    def test_set_error(self):
        expected_value = "Fail!"

        try:
            raise Exception(expected_value)
        except Exception as err:
            self.task.errors = err

        self.assertEqual(self.task.errors[-1].message, expected_value)
        self.assertEqual(self.task.errors[-1].exception, "Exception")

    def test_set_status(self):
        expected_value = TypeStatus.COMPLETED

        self.task.status = expected_value
        self.assertEqual(self.task.status, expected_value)

    def test_default_config_is_created_once(self):
        self.assertIs(self.task.config, self.task.config)

    def test_set_config(self):
        expected_value = Config()

        self.task.config = expected_value
        self.assertEqual(self.task.config, expected_value)
