"""TaskEngine module"""

from __future__ import annotations

import re
from collections.abc import Callable
from concurrent.futures import (
    ThreadPoolExecutor,
)
from concurrent.futures import (
    TimeoutError as FuturesTimeoutError,
)
from contextlib import contextmanager
from datetime import datetime
from inspect import getsourcelines
from time import sleep
from types import FunctionType
from uuid import UUID

from ulid import ULID

try:
    from types import NoneType
except ImportError:
    NoneType = type(None)

from dotflow.core.action import Action
from dotflow.core.context import Context
from dotflow.core.exception import ExecutionWithClassError, TaskError
from dotflow.core.isolation import run_in_process
from dotflow.core.task import Task
from dotflow.core.types import TypeStatus, TypeTimeout
from dotflow.logging import logger


def discard_checkpoint(task: Task) -> None:
    """Removes what an earlier run saved, so resume runs the task again."""
    storage = task.config.storage

    try:
        key = storage.key(task=task)

        try:
            storage.delete(key=key)
        except NotImplementedError:
            if storage.get(key=key).storage is not None:
                storage.post(key=key, context=Context())
    except Exception as error:
        logger.error(
            "Could not remove the checkpoint of the failed task %s: %s",
            task.task_id,
            error,
        )


class TaskEngine:
    """Manages the execution lifecycle of a single task.

    Separates the task lifecycle (status, duration, error handling)
    from how tasks are executed (sequential, parallel, background).
    """

    VALID_OBJECTS = [
        str,
        int,
        float,
        complex,
        dict,
        list,
        tuple,
        set,
        frozenset,
        range,
        bool,
        FunctionType,
        NoneType,
        bytes,
        bytearray,
        memoryview,
    ]

    def __init__(
        self,
        task: Task,
        workflow_id: UUID,
        previous_context: Context = None,
    ) -> None:
        self.task = task
        self.workflow_id = workflow_id
        self.previous_context = previous_context
        self._start_time = None

    @contextmanager
    def start(self):
        """Prepares the task for execution and manages its lifecycle."""
        self.task.workflow_id = self.workflow_id
        self.task.previous_context = self.previous_context
        self.task.config.tracer.start_task(task=self.task)
        self.task.started_at = datetime.now()
        self.task.status = TypeStatus.IN_PROGRESS
        self._start_time = self.task.started_at

        try:
            yield self
        except AssertionError as err:
            raise err
        except Exception as err:
            self.task.errors = err
            self.task.current_context = None
            self.task.status = TypeStatus.FAILED
            discard_checkpoint(task=self.task)
        else:
            if self.task.status in (
                TypeStatus.IN_PROGRESS,
                TypeStatus.RETRY,
            ):
                self.task.status = TypeStatus.COMPLETED
        finally:
            self.task.finished_at = datetime.now()
            self.task.duration = (
                self.task.finished_at - self._start_time
            ).total_seconds()
            self.task.config.tracer.end_task(task=self.task)
            self.task.config.server.update_task(task=self.task)

    def execute(self):
        """Executes the task function and returns the context."""
        current_context = self.task.step(
            initial_context=self.task.initial_context,
            previous_context=self.task.previous_context,
            task=self.task,
        )

        if type(current_context.storage) not in self.VALID_OBJECTS:
            current_context = self._execution_with_class(
                class_instance=current_context.storage
            )

        self.task.current_context = current_context
        self._commit_checkpoint()

        return current_context

    def execute_with_retry(self):
        """Executes the task with retry, timeout, and backoff managed by the engine.

        Reads retry, timeout, retry_delay, and backoff from the task's step
        (the @action decorator) and manages the full retry loop.
        """
        step = self.task.step
        max_attempts = max(1, step.retry)
        timeout = step.timeout
        retry_delay = step.retry_delay
        backoff = step.backoff
        current_delay = retry_delay

        for attempt in range(1, max_attempts + 1):
            try:
                if timeout:
                    result = self._execute_with_timeout(timeout)
                else:
                    result = self._execute_single()

                break

            except (TimeoutError, FuturesTimeoutError):
                raise

            except Exception as error:
                if self._is_class_internal_error(error):
                    raise

                if attempt == max_attempts:
                    raise

                self.task.retry_count += 1
                self.task.errors = TaskError(
                    error=error,
                    attempt=attempt,
                )
                self.task.status = TypeStatus.RETRY

                sleep(current_delay)
                if backoff:
                    current_delay *= 2

        self.task.current_context = result
        self._commit_checkpoint()

        return result

    def _commit_checkpoint(self):
        """Persists the context of a successful task."""
        storage = self.task.config.storage

        storage.post(
            key=storage.key(task=self.task),
            context=self.task.current_context,
        )

    def _execute_single(self):
        """Executes the task function once, handling class-based steps."""
        current_context = self.task.step(
            initial_context=self.task.initial_context,
            previous_context=self.task.previous_context,
            task=self.task,
        )

        if type(current_context.storage) not in self.VALID_OBJECTS:
            current_context = self._execution_with_class(
                class_instance=current_context.storage
            )

        return current_context

    def _execute_with_timeout(self, seconds: int):
        """Executes the task function once, failing it at the deadline.

        In thread mode the step keeps running after the timeout, because
        Python cannot stop a thread. In process mode the step is stopped.
        """
        if self.task.step.timeout_mode == TypeTimeout.PROCESS:
            return run_in_process(
                self._execute_single,
                seconds=seconds,
                mp_context=getattr(self.task.config, "mp_context", None),
            )

        executor = ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(self._execute_single)
            return future.result(timeout=seconds)
        except (TimeoutError, FuturesTimeoutError):
            future.cancel()
            raise TimeoutError(
                f"Task exceeded the timeout of {seconds}s; "
                "its thread keeps running until the step returns"
            ) from None
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    @staticmethod
    def _is_class_internal_error(error: Exception) -> bool:
        """Checks if an error is an internal class execution error."""
        if isinstance(error, ExecutionWithClassError):
            return True
        message = str(error)
        patterns = [
            "initial_context",
            "previous_context",
            "missing 1 required positional argument: 'self'",
        ]
        return any(pattern in message for pattern in patterns)

    def _is_action(self, class_instance: Callable, func: Callable):
        try:
            return (
                callable(getattr(class_instance, func))
                and getattr(class_instance, func).__module__
                == Action.__module__
                and not func.startswith("__")
            )
        except AttributeError:
            return False

    def _execution_orderer(
        self, callable_list: list[str], class_instance: Callable
    ) -> tuple[int, Callable]:
        ordered_list = []

        try:
            inside_code = getsourcelines(class_instance.__class__)[0]

            for callable_name in callable_list:
                pattern = re.compile(
                    rf"\bdef\s+{re.escape(callable_name)}\s*\("
                )
                for index, code in enumerate(inside_code):
                    if pattern.search(code):
                        ordered_list.append((index, callable_name))
                        break

            ordered_list.sort()
            return ordered_list

        except (OSError, TypeError) as err:
            logger.error(
                "Internal problem with ordering the class functions, "
                "but don't worry, it was executed.: %s",
                str(err),
            )

        for index, callable_name in enumerate(callable_list):
            ordered_list.append((index, callable_name))

        return ordered_list

    def _execution_with_class(self, class_instance: Callable):
        new_context = Context(storage=[])
        previous_context = self.task.previous_context
        callable_list = [
            func
            for func in dir(class_instance)
            if self._is_action(class_instance, func)
        ]

        if not callable_list:
            return Context(storage=class_instance)

        ordered_list = self._execution_orderer(
            callable_list=callable_list, class_instance=class_instance
        )

        for new in ordered_list:
            new_object = getattr(class_instance, new[1])
            task_ulid = str(ULID())
            try:
                subcontext = new_object(
                    initial_context=self.task.initial_context,
                    previous_context=previous_context,
                    task=self.task,
                )
                subcontext.task_id = task_ulid
                new_context.storage.append(subcontext)
                previous_context = subcontext

            except Exception as error:
                if not isinstance(error, ExecutionWithClassError):
                    raise error

                subcontext = new_object(
                    class_instance,
                    initial_context=self.task.initial_context,
                    previous_context=previous_context,
                    task=self.task,
                )
                subcontext.task_id = task_ulid
                new_context.storage.append(subcontext)
                previous_context = subcontext

        return new_context
