"""Test context of exception"""

import pickle
import unittest
from inspect import getmembers, isclass

from dotflow.core import exception as exception_module
from dotflow.core.exception import (
    MESSAGE_EXECUTION_NOT_EXIST,
    MESSAGE_MISSING_STEP_DECORATOR,
    CallableNotImportable,
    CompensationFailed,
    CycleError,
    DotflowError,
    ExecutionModeNotExist,
    ExecutionWithClassError,
    ImportModuleError,
    InputChangedError,
    InvalidChainGroups,
    InvalidConcurrencyLimit,
    InvalidFlowTarget,
    InvalidOnInputChange,
    InvalidWorkflowFactory,
    MissingActionDecorator,
    ModuleNotFound,
    NotCallableObject,
    ProblemOrdering,
    RetryExhausted,
    TaskError,
    TaskTimeout,
    WorkflowFlagConflict,
)


class TestException(unittest.TestCase):
    def test_missing_action_decorator(self):
        exception = MissingActionDecorator()

        self.assertEqual(exception.args[0], MESSAGE_MISSING_STEP_DECORATOR)

    def test_execution_mode_not_exist(self):
        exception = ExecutionModeNotExist()

        self.assertEqual(exception.args[0], MESSAGE_EXECUTION_NOT_EXIST)


class TestExceptionHierarchy(unittest.TestCase):
    def test_root_is_exception(self):
        self.assertTrue(issubclass(DotflowError, Exception))

    def test_existing_exceptions_inherit_from_root(self):
        exceptions = [
            MissingActionDecorator(),
            ExecutionModeNotExist(),
            ImportModuleError(module="module"),
            NotCallableObject(name="name"),
            CallableNotImportable(name="name"),
            ProblemOrdering(name="name"),
            ModuleNotFound(module="module", library="library"),
            InvalidWorkflowFactory(factory="factory"),
            InvalidFlowTarget(target="target"),
            WorkflowFlagConflict(flag="flag"),
            ExecutionWithClassError(),
            InputChangedError(workflow_id="workflow"),
            InvalidOnInputChange(value="value"),
            InvalidChainGroups(mode="parallel"),
            InvalidConcurrencyLimit(name="name", value=0),
        ]

        for exception in exceptions:
            with self.subTest(exception=type(exception).__name__):
                self.assertIsInstance(exception, DotflowError)
                self.assertIsInstance(exception, Exception)

    def test_every_module_exception_inherits_from_root(self):
        for name, value in getmembers(exception_module, isclass):
            if issubclass(value, BaseException):
                with self.subTest(exception=name):
                    self.assertTrue(issubclass(value, DotflowError))

    def test_new_exceptions_inherit_from_root(self):
        for exception in (
            RetryExhausted,
            TaskTimeout,
            CycleError,
            CompensationFailed,
        ):
            with self.subTest(exception=exception.__name__):
                self.assertTrue(issubclass(exception, DotflowError))

    def test_retry_exhausted(self):
        last_error = ValueError("boom")

        exception = RetryExhausted(
            task_id=1, attempts=3, last_error=last_error
        )

        self.assertEqual(exception.task_id, 1)
        self.assertEqual(exception.attempts, 3)
        self.assertIs(exception.last_error, last_error)
        self.assertEqual(str(exception), "Task 1 failed after 3 attempts")

    def test_task_timeout(self):
        exception = TaskTimeout(task_id=1, seconds=5)

        self.assertEqual(exception.task_id, 1)
        self.assertEqual(exception.seconds, 5)
        self.assertEqual(str(exception), "Task 1 exceeded timeout of 5s")

    def test_pickle_round_trip(self):
        exceptions = [
            RetryExhausted(task_id=1, attempts=3, last_error=ValueError("x")),
            TaskTimeout(task_id=1, seconds=5),
        ]

        for exception in exceptions:
            with self.subTest(exception=type(exception).__name__):
                restored = pickle.loads(pickle.dumps(exception))

                self.assertIs(type(restored), type(exception))
                self.assertEqual(str(restored), str(exception))
                self.assertEqual(restored.task_id, exception.task_id)

    def test_task_error_is_not_an_exception(self):
        self.assertFalse(issubclass(TaskError, BaseException))
