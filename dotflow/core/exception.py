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
MESSAGE_CHAIN_GROUPS_MODE = (
    "chain_groups cannot be used with the '{mode}' mode, where tasks do not "
    "receive the context of other tasks."
)

MESSAGE_INVALID_CONCURRENCY_LIMIT = (
    "{name} must be a positive integer or None; got '{value}'."
)


class MissingActionDecorator(Exception):
    def __init__(self):
        super().__init__(MESSAGE_MISSING_STEP_DECORATOR)


class ExecutionModeNotExist(Exception):
    def __init__(self):
        super().__init__(MESSAGE_EXECUTION_NOT_EXIST)


class ImportModuleError(Exception):
    def __init__(self, module: str):
        super().__init__(MESSAGE_IMPORT_MODULE_ERROR.format(module=module))


class NotCallableObject(Exception):
    def __init__(self, name: str):
        super().__init__(MESSAGE_NOT_CALLABLE_OBJECT.format(name=name))


class CallableNotImportable(Exception):
    def __init__(self, name: str):
        super().__init__(MESSAGE_CALLABLE_NOT_IMPORTABLE.format(name=name))


class ProblemOrdering(Exception):
    def __init__(self, name: str):
        super().__init__(MESSAGE_PROBLEM_ORDERING.format(name=name))


class ModuleNotFound(Exception):
    def __init__(self, module: str, library: str):
        super().__init__(
            MESSAGE_MODULE_NOT_FOUND.format(module=module, library=library)
        )


class InvalidWorkflowFactory(Exception):
    def __init__(self, factory: str):
        super().__init__(
            MESSAGE_INVALID_WORKFLOW_FACTORY.format(factory=factory)
        )


class InvalidFlowTarget(Exception):
    def __init__(self, target: str):
        super().__init__(MESSAGE_INVALID_FLOW_TARGET.format(target=target))


class WorkflowFlagConflict(Exception):
    def __init__(self, flag: str):
        super().__init__(MESSAGE_WORKFLOW_FLAG_CONFLICT.format(flag=flag))


class ExecutionWithClassError(Exception):
    def __init__(self):
        super().__init__("Unknown")

    def __reduce__(self):
        return type(self), ()


class InputChangedError(Exception):
    def __init__(self, workflow_id: str):
        super().__init__(MESSAGE_INPUT_CHANGED.format(workflow_id=workflow_id))


class InvalidOnInputChange(Exception):
    def __init__(self, value: str):
        super().__init__(MESSAGE_INVALID_ON_INPUT_CHANGE.format(value=value))


class InvalidTimeoutMode(Exception):
    def __init__(self, value: str):
        super().__init__(MESSAGE_INVALID_TIMEOUT_MODE.format(value=value))


class StepProcessTerminated(Exception):
    def __init__(self, exit_code: int):
        super().__init__(
            MESSAGE_STEP_PROCESS_TERMINATED.format(exit_code=exit_code)
        )


class ResultNotPicklable(Exception):
    def __init__(self, reason: str):
        super().__init__(MESSAGE_RESULT_NOT_PICKLABLE.format(reason=reason))
        self.reason = reason

    def __reduce__(self):
        return type(self), (self.reason,)


class RemoteTraceback(Exception):
    """Traceback text of an error raised in another process."""


class InvalidConcurrencyLimit(Exception):
    def __init__(self, name: str, value):
        super().__init__(
            MESSAGE_INVALID_CONCURRENCY_LIMIT.format(name=name, value=value)
        )


class InvalidChainGroups(Exception):
    def __init__(self, mode: str):
        super().__init__(MESSAGE_CHAIN_GROUPS_MODE.format(mode=mode))


class TaskError:
    def __init__(self, error: Exception = None, attempt: int = None) -> None:
        self.attempt = attempt
        self.exception = type(error).__name__ if error else ""
        self.traceback = traceback_error(error=error) if error else ""
        self.message = message_error(error=error) if error else ""
