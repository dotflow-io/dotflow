"""Test context of execution result"""

import unittest
from collections import namedtuple
from functools import partial
from types import FunctionType
from uuid import uuid4

from dotflow.core.action import Action as action
from dotflow.core.context import Context
from dotflow.core.engine import TaskEngine
from dotflow.core.task import Task
from dotflow.core.types import TypeStatus
from tests.mocks import simple_callback


def inside():
    pass


class Inside:
    def __init__(self):
        pass


Point = namedtuple("Point", "x y")


def run_generated():
    return {"run": True}


Generated = type("Generated", (), {"run": action(run_generated)})


@action
def task_namedtuple():
    return Point(1, 2)


@action
def task_generated_class():
    return Generated()


class WithProperties:
    reads = []

    @property
    def broken(self):
        raise RuntimeError("property was evaluated")

    @property
    def lazy(self):
        self.reads.append(1)
        return 1


@action
def task_with_properties():
    return WithProperties()


class WithDecoratedMethods:
    @staticmethod
    @action
    def first():
        return {"first": True}

    @action(retry=2)
    def second(self):
        return {"second": True}


@action
def task_with_decorated_methods():
    return WithDecoratedMethods()


@action
def task_str():
    return ""


@action
def task_int():
    return 1


@action
def task_float():
    return 1.0


@action
def task_dict():
    return {}


@action
def task_list():
    return []


@action
def task_tuple():
    return ()


@action
def task_function():
    return inside


@action
def task_class():
    return Inside()


class TestExecutionResult(unittest.TestCase):
    def setUp(self):
        self.task = partial(
            Task,
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            callback=simple_callback,
        )
        self.workflow_id = uuid4()

    def _run(self, step):
        task = self.task(step=step)
        engine = TaskEngine(
            task=task, workflow_id=self.workflow_id, previous_context=Context()
        )
        with engine.start():
            engine.execute()
        return task

    def test_execution_result_str(self):
        task = self._run(task_str)
        self.assertEqual(task.current_context.storage, "")
        self.assertIsInstance(task.current_context.storage, str)

    def test_execution_result_int(self):
        task = self._run(task_int)
        self.assertEqual(task.current_context.storage, 1)
        self.assertIsInstance(task.current_context.storage, int)

    def test_execution_result_float(self):
        task = self._run(task_float)
        self.assertEqual(task.current_context.storage, 1.0)
        self.assertIsInstance(task.current_context.storage, float)

    def test_execution_result_dict(self):
        task = self._run(task_dict)
        self.assertEqual(task.current_context.storage, {})
        self.assertIsInstance(task.current_context.storage, dict)

    def test_execution_result_list(self):
        task = self._run(task_list)
        self.assertEqual(task.current_context.storage, [])
        self.assertIsInstance(task.current_context.storage, list)

    def test_execution_result_tuple(self):
        task = self._run(task_tuple)
        self.assertEqual(task.current_context.storage, ())
        self.assertIsInstance(task.current_context.storage, tuple)

    def test_execution_result_function(self):
        task = self._run(task_function)
        self.assertIsInstance(task.current_context.storage, FunctionType)

    def test_execution_result_class(self):
        task = self._run(task_class)
        self.assertIsInstance(task.current_context.storage, Inside)

    def test_execution_result_namedtuple(self):
        task = self._run(task_namedtuple)
        self.assertEqual(task.status, TypeStatus.COMPLETED)
        self.assertEqual(task.current_context.storage, Point(1, 2))

    def test_execution_result_class_without_source(self):
        task = self._run(task_generated_class)
        self.assertEqual(task.status, TypeStatus.COMPLETED)
        self.assertEqual(
            task.current_context.storage[0].storage, {"run": True}
        )

    def test_execution_result_properties_are_not_evaluated(self):
        task = self._run(task_with_properties)

        self.assertEqual(task.status, TypeStatus.COMPLETED)
        self.assertIsInstance(task.current_context.storage, WithProperties)
        self.assertEqual(WithProperties.reads, [])

    def test_execution_result_static_and_parametrized_actions(self):
        task = self._run(task_with_decorated_methods)

        self.assertEqual(
            [context.storage for context in task.current_context.storage],
            [{"first": True}, {"second": True}],
        )
