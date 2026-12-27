"""Action module"""

import asyncio
import inspect
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from types import FunctionType

from dotflow.core.concurrency import validate_limit
from dotflow.core.context import Context
from dotflow.core.exception import ExecutionWithClassError, InvalidTimeoutMode
from dotflow.core.types import VALID_TIMEOUT_MODES, TypeTimeout


def is_execution_with_class_internal_error(error: Exception) -> bool:
    message = str(error)
    patterns = [
        "initial_context",
        "previous_context",
        "missing 1 required positional argument: 'self'",
    ]
    return any(pattern in message for pattern in patterns)


class Action:
    """Decorator for creating task steps.

    Accepts configuration for retry, timeout, retry_delay, and backoff,
    which are stored as attributes and consumed by TaskEngine during execution.

    Import:
        You can import the **action** decorator directly from dotflow:

            from dotflow import action

    Example:
        `class` dotflow.core.action.Action

        Standard

            @action
            def my_task():
                print("task")

        With Retry

            @action(retry=5)
            def my_task():
                print("task")

        With Timeout

            @action(timeout=60)
            def my_task():
                print("task")

        With Timeout that stops the step

            @action(timeout=60, timeout_mode="process")
            def my_task():
                print("task")

        With Retry delay

            @action(retry=5, retry_delay=5)
            def my_task():
                print("task")

        With Backoff

            @action(retry=5, backoff=True)
            def my_task():
                print("task")

    Note:
        Retry, timeout, and backoff are enforced by TaskEngine.execute_with_retry(),
        not by Action itself. Action stores the configuration as attributes.

    Args:
        func (Callable):

        task (Callable):

        retry (int): Number of task retries on on_failure.

        timeout (int): Execution timeout for a task. Duration (in seconds)

        timeout_mode (str): How the timeout is enforced. **thread** (default)
            fails the task at the deadline but cannot stop the thread, which
            keeps running until the step returns. **process** runs the step in
            its own process and stops that process at the deadline.

        retry_delay (int): Retry delay on task on_failure. Duration (in seconds)

        backoff (bool): Exponential backoff. Doubles retry_delay after each attempt.

        max_concurrency (int): Maximum number of tasks of this step running
            at the same time in parallel mode.

    """

    OPTIONS = (
        "retry",
        "timeout",
        "retry_delay",
        "backoff",
        "max_concurrency",
        "timeout_mode",
    )

    def __init__(
        self,
        func: Callable = None,
        task: Callable = None,
        retry: int = 1,
        timeout: int = 0,
        retry_delay: int = 1,
        backoff: bool = False,
        max_concurrency: int = None,
        timeout_mode: str = TypeTimeout.THREAD,
    ) -> None:
        if timeout_mode not in VALID_TIMEOUT_MODES:
            raise InvalidTimeoutMode(value=timeout_mode)

        self.func = func
        self.task = task
        self.retry = retry
        self.timeout = timeout
        self.retry_delay = retry_delay
        self.backoff = backoff
        self.max_concurrency = validate_limit(
            name="max_concurrency", value=max_concurrency
        )
        self.timeout_mode = timeout_mode
        self.params = []

    def __call__(self, *args, **kwargs):
        if self.func:
            self._set_params()

            task = self._get_task(kwargs=kwargs)
            contexts = self._get_context(kwargs=kwargs)

            if contexts:
                return Context(
                    storage=self._run_action(*args, **contexts),
                    task_id=task.task_id,
                    workflow_id=task.workflow_id,
                )

            return Context(
                storage=self._run_action(*args),
                task_id=task.task_id,
                workflow_id=task.workflow_id,
            )

        def action(*_args, **_kwargs):
            self.func = args[0]
            self._set_params()

            task = self._get_task(kwargs=_kwargs)
            contexts = self._get_context(kwargs=_kwargs)

            if contexts:
                return Context(
                    storage=self._run_action(*_args, **contexts),
                    task_id=task.task_id,
                    workflow_id=task.workflow_id,
                )

            return Context(
                storage=self._run_action(*_args),
                task_id=task.task_id,
                workflow_id=task.workflow_id,
            )

        action.func = args[0]

        for option in self.OPTIONS:
            setattr(action, option, getattr(self, option))

        return action

    def _run_action(self, *args, **kwargs):
        is_async = inspect.iscoroutinefunction(self.func)

        try:
            return self._call_func(is_async, *args, **kwargs)
        except Exception as error:
            if is_execution_with_class_internal_error(error=error):
                raise ExecutionWithClassError() from None
            raise

    def _call_func(self, is_async, *args, **kwargs):
        if not is_async:
            return self.func(*args, **kwargs)

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.func(*args, **kwargs))

        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(
                asyncio.run, self.func(*args, **kwargs)
            ).result()

    def _set_params(self):
        if isinstance(self.func, FunctionType):
            code = self.func.__code__
            self.params = list(
                code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
            )

        if (
            type(self.func) is type
            and hasattr(self.func, "__init__")
            and hasattr(self.func.__init__, "__code__")
        ):
            code = self.func.__init__.__code__
            self.params = list(
                code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
            )

    def _get_context(self, kwargs: dict):
        context = {}
        if "initial_context" in self.params:
            context["initial_context"] = Context(kwargs.get("initial_context"))

        if "previous_context" in self.params:
            context["previous_context"] = Context(
                kwargs.get("previous_context")
            )

        return context

    def _get_task(self, kwargs: dict):
        return kwargs.get("task")
