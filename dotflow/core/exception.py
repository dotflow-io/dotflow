"""Exception module"""

from dotflow.utils import message_error, traceback_error

MESSAGE_UNKNOWN_ERROR = (
    "Unknown error, please check logs for more information."
)
MESSAGE_MISSING_STEP_DECORATOR = "A step function necessarily needs an '@action' decorator to circulate in the workflow. For more implementation details, access the documentation: https://dotflow-io.github.io/dotflow/#3-task-function."
MESSAGE_NOT_CALLABLE_OBJECT = "Problem validating the '{name}' object type; this is not a callable object"
MESSAGE_CALLABLE_NOT_IMPORTABLE = (
    "'{name}' cannot be sent to a worker process because it cannot be "
    "imported by name. Define steps and callbacks at the top level of a "
    "module, not inside a function or as a lambda."
)
MESSAGE_EXECUTION_NOT_EXIST = "The execution mode does not exist. Allowed parameter is 'sequential', 'background' and 'parallel'."
MESSAGE_IMPORT_MODULE_ERROR = "Error importing Python module '{module}'."
MESSAGE_PROBLEM_ORDERING = (
    "Problem with correctly ordering functions of the '{name}' class."
)
MESSAGE_MODULE_NOT_FOUND = (
    "Module '{module}' not found. Please install with 'pip install {library}'"
)
MESSAGE_INVALID_WORKFLOW_FACTORY = (
    "'{factory}' must be a callable that returns a DotFlow instance."
)
MESSAGE_INVALID_FLOW_TARGET = (
    "'{target}' is not a DotFlow instance, a TaskBuilder or a list of tasks. "
    "Use --workflow for a factory that returns a DotFlow instance."
)
MESSAGE_WORKFLOW_FLAG_CONFLICT = (
    "{flag} is only valid with --step and cannot be used with --workflow."
)
MESSAGE_INPUT_CHANGED = (
    "Workflow '{workflow_id}' was previously executed with a different "
    "initial_context. Pass on_input_change='reset' to discard prior "
    "checkpoints, or 'reuse' to ignore the new input."
)
MESSAGE_INVALID_ON_INPUT_CHANGE = (
    "on_input_change must be one of 'reuse', 'reset', 'raise'; got '{value}'."
)
MESSAGE_INVALID_TIMEOUT_MODE = (
    "timeout_mode must be one of 'thread', 'process'; got '{value}'."
)
MESSAGE_STEP_PROCESS_TERMINATED = (
    "The step process ended without a result (exit code {exit_code})."
)
MESSAGE_RESULT_NOT_PICKLABLE = (
    "The step result cannot be sent back from its process: {reason}"
)
MESSAGE_INVALID_START_METHOD = (
    "The multiprocessing start method must be one of {allowed} on this "
    "system; got {value!r}."
)
MESSAGE_TASK_NOT_PICKLABLE = (
    "A task cannot be sent to a worker process: {error}. Pass plain data in "
    "initial_context and open connections, files and locks inside the step."
)
MESSAGE_RETRY_EXHAUSTED = "Task {task_id} failed after {attempts} attempts"
MESSAGE_TASK_TIMEOUT = "Task {task_id} exceeded timeout of {seconds}s"
MESSAGE_CHAIN_GROUPS_MODE = (
    "chain_groups cannot be used with the '{mode}' mode, where tasks do not "
    "receive the context of other tasks."
)
MESSAGE_INVALID_CONCURRENCY_LIMIT = (
    "{name} must be a positive integer or None; got '{value}'."
)


class DotflowError(Exception):
    """Root of the exceptions that Dotflow defines."""


class RetryExhausted(DotflowError):
    """Task failed after all retry attempts."""

    def __init__(self, task_id: int, attempts: int, last_error: Exception):
        self.task_id = task_id
        self.attempts = attempts
        self.last_error = last_error

        super().__init__(
            MESSAGE_RETRY_EXHAUSTED.format(task_id=task_id, attempts=attempts)
        )

    def __reduce__(self):
        return type(self), (self.task_id, self.attempts, self.last_error)


class TaskTimeout(DotflowError):
    """Task exceeded its timeout."""

    def __init__(self, task_id: int, seconds: float):
        self.task_id = task_id
        self.seconds = seconds

        super().__init__(
            MESSAGE_TASK_TIMEOUT.format(task_id=task_id, seconds=seconds)
        )

    def __reduce__(self):
        return type(self), (self.task_id, self.seconds)


class CycleError(DotflowError):
    """Task graph contains a cycle."""


class CompensationFailed(DotflowError):
    """Saga rollback step failed."""


class MissingActionDecorator(DotflowError):
    def __init__(self):
        super().__init__(MESSAGE_MISSING_STEP_DECORATOR)


class ExecutionModeNotExist(DotflowError):
    def __init__(self):
        super().__init__(MESSAGE_EXECUTION_NOT_EXIST)


class ImportModuleError(DotflowError):
    def __init__(self, module: str):
        super().__init__(MESSAGE_IMPORT_MODULE_ERROR.format(module=module))


class NotCallableObject(DotflowError):
    def __init__(self, name: str):
        super().__init__(MESSAGE_NOT_CALLABLE_OBJECT.format(name=name))


class CallableNotImportable(DotflowError):
    def __init__(self, name: str):
        super().__init__(MESSAGE_CALLABLE_NOT_IMPORTABLE.format(name=name))


class ProblemOrdering(DotflowError):
    def __init__(self, name: str):
        super().__init__(MESSAGE_PROBLEM_ORDERING.format(name=name))


class ModuleNotFound(DotflowError):
    def __init__(self, module: str, library: str):
        super().__init__(
            MESSAGE_MODULE_NOT_FOUND.format(module=module, library=library)
        )


class InvalidWorkflowFactory(DotflowError):
    def __init__(self, factory: str):
        super().__init__(
            MESSAGE_INVALID_WORKFLOW_FACTORY.format(factory=factory)
        )


class InvalidFlowTarget(DotflowError):
    def __init__(self, target: str):
        super().__init__(MESSAGE_INVALID_FLOW_TARGET.format(target=target))


class WorkflowFlagConflict(DotflowError):
    def __init__(self, flag: str):
        super().__init__(MESSAGE_WORKFLOW_FLAG_CONFLICT.format(flag=flag))


class ExecutionWithClassError(DotflowError):
    def __init__(self):
        super().__init__("Unknown")

    def __reduce__(self):
        return type(self), ()


class InputChangedError(DotflowError):
    def __init__(self, workflow_id: str):
        super().__init__(MESSAGE_INPUT_CHANGED.format(workflow_id=workflow_id))


class InvalidOnInputChange(DotflowError):
    def __init__(self, value: str):
        super().__init__(MESSAGE_INVALID_ON_INPUT_CHANGE.format(value=value))


class InvalidTimeoutMode(DotflowError):
    def __init__(self, value: str):
        super().__init__(MESSAGE_INVALID_TIMEOUT_MODE.format(value=value))


class StepProcessTerminated(DotflowError):
    def __init__(self, exit_code: int):
        super().__init__(
            MESSAGE_STEP_PROCESS_TERMINATED.format(exit_code=exit_code)
        )


class ResultNotPicklable(DotflowError):
    def __init__(self, reason: str):
        super().__init__(MESSAGE_RESULT_NOT_PICKLABLE.format(reason=reason))
        self.reason = reason

    def __reduce__(self):
        return type(self), (self.reason,)


class RemoteTraceback(DotflowError):
    """Traceback text of an error raised in another process."""


class InvalidStartMethod(DotflowError, ValueError):
    def __init__(self, value: object, allowed: list[str]):
        super().__init__(
            MESSAGE_INVALID_START_METHOD.format(value=value, allowed=allowed)
        )


class TaskNotPicklable(DotflowError, TypeError):
    def __init__(self, error: object):
        super().__init__(MESSAGE_TASK_NOT_PICKLABLE.format(error=error))


class InvalidConcurrencyLimit(DotflowError):
    def __init__(self, name: str, value):
        super().__init__(
            MESSAGE_INVALID_CONCURRENCY_LIMIT.format(name=name, value=value)
        )


class InvalidChainGroups(DotflowError):
    def __init__(self, mode: str):
        super().__init__(MESSAGE_CHAIN_GROUPS_MODE.format(mode=mode))


class TaskError:
    def __init__(self, error: Exception = None, attempt: int = None) -> None:
        self.attempt = attempt
        self.exception = type(error).__name__ if error else ""
        self.traceback = traceback_error(error=error) if error else ""
        self.message = message_error(error=error) if error else ""
