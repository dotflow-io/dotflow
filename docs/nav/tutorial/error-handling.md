# Error Handling

## Accessing Errors

Each task tracks all errors that occur during execution, including retry attempts and the final failure. Errors are stored in `task.errors` as a list of `TaskError` objects.

Each `TaskError` contains:

| Attribute   | Type         | Description                                      |
|-------------|--------------|--------------------------------------------------|
| `attempt`   | `int | None` | Which attempt triggered the error (retry errors)  |
| `exception` | `str`        | Exception class name (e.g. `"ValueError"`)        |
| `message`   | `str`        | Error message                                     |
| `traceback` | `str`        | Full traceback string                             |

## Example

{* ./docs_src/errors/errors.py hl[4,16,17,20] *}

## Output

```
Retry count: 2
Total errors: 3
  Attempt 1: [ValueError] Something went wrong
  Attempt 2: [ValueError] Something went wrong
  Attempt None: [ValueError] Something went wrong
```

The first two errors come from retry attempts (with `attempt` set). The last error is the final failure recorded by the execution engine (no `attempt` since it's not a retry).

## Accessing the Last Error

To get only the final error:

```python
task = workflow.result_task()[0]
if task.errors:
    last = task.errors[-1]
    print(last.message)
    print(last.exception)
    print(last.traceback)
```

/// warning
`task.error` is deprecated. Use `task.errors` instead.
///

## Exception Hierarchy

Every exception that Dotflow defines inherits from `DotflowError`. Catch it to handle Dotflow's own exceptions apart from errors in your own code. Some failures still raise built-in exceptions such as `ValueError` or `TypeError`.

```python
from dotflow import DotFlow
from dotflow.core.exception import DotflowError

workflow = DotFlow()

try:
    workflow.start(mode="unknown")
except DotflowError as error:
    print(f"Dotflow refused the workflow: {error}")
```

| Exception                 | Raised when                                                  |
|---------------------------|--------------------------------------------------------------|
| `MissingActionDecorator`  | A step has no `@action` decorator                            |
| `NotCallableObject`       | A callback or a `Config` provider has the wrong type         |
| `CallableNotImportable`   | A step or callback cannot be sent to a worker process        |
| `TaskNotPicklable`        | `initial_context` or a provider cannot be sent to a worker process |
| `InvalidStartMethod`      | `mp_context` or `DOTFLOW_MP_CONTEXT` has an unknown value    |
| `ImportModuleError`       | A step given as a string cannot be imported                  |
| `ModuleNotFound`          | An optional dependency is not installed                      |
| `ExecutionModeNotExist`   | The execution mode does not exist                            |
| `ExecutionWithClassError` | A class step method is called without its instance           |
| `InvalidOnInputChange`    | `on_input_change` has an unknown value                       |
| `InvalidChainGroups`      | `chain_groups` is used with the `parallel` mode              |
| `InvalidConcurrencyLimit` | A concurrency limit is not a positive integer                |
| `InputChangedError`       | `initial_context` changed, with `resume=True` and `on_input_change="raise"` |
| `InvalidWorkflowFactory`  | `--workflow` does not return a `DotFlow` instance            |
| `InvalidFlowTarget`       | The `flow` command target is not a workflow or task list     |
| `WorkflowFlagConflict`    | A `--step` only flag is used with `--workflow`               |

`ProblemOrdering`, `RetryExhausted`, `TaskTimeout`, `CycleError` and `CompensationFailed` are part of the hierarchy, but the engine does not raise them yet. An exception raised while a task runs, including `ExecutionWithClassError`, is not propagated by `start()`. It is recorded in `task.errors`, as are retries and timeouts.

`TaskError` is a record of a failure, not an exception, so it does not inherit from `DotflowError`.

## References

- [TaskError](https://dotflow-io.github.io/dotflow/nav/reference/task-error/)
- [Task Retry](https://dotflow-io.github.io/dotflow/nav/tutorial/task-retry/)
