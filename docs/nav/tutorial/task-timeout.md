# Task Timeout

Set a maximum execution time for a task with `timeout`, in seconds, on the `@action` decorator. When the step exceeds it, the task is marked as failed with a `TimeoutError`. A timeout is not retried, even when `retry` is set.

What happens to the step itself depends on `timeout_mode`, which has no effect without `timeout`.

| | `thread` (default) | `process` |
|---|---|---|
| Task fails at the deadline | Yes | Yes |
| Step stops at the deadline | **No** | Yes |
| Step shares memory with the workflow | Yes | No |
| Contexts and result must be picklable | No | Result always, contexts with `spawn` and `forkserver` |
| Cost | Low | One new process per attempt |

## Thread mode

{* ./docs_src/timeout/timeout.py hl[6,14,19] *}

Python cannot stop a running thread. After the timeout the workflow moves on, but the step keeps running in the background, with its CPU, memory and connections, until it returns. Its result is discarded, its side effects still happen, and the Python program does not exit before it ends.

Use this mode when the step always returns by itself, for example when its network calls have their own timeouts.

## Process mode

{* ./docs_src/timeout/timeout_process.py hl[6] *}

The step runs in its own process. At the deadline that process receives `SIGTERM` and, if it is still alive 5 seconds later, `SIGKILL`. On Windows it is ended at once.

Use this mode when the step can get stuck, such as in an endless loop or in a library call without a timeout.

### Start method

The process starts with `fork` on Linux and macOS and with `spawn` on Windows. Set `DOTFLOW_MP_CONTEXT` to `spawn`, `fork` or `forkserver` to choose another method that the system supports. The worker processes of `parallel` and `sequential_group` use it too.

```bash
export DOTFLOW_MP_CONTEXT=spawn
```

With `spawn` and `forkserver` the task is sent to the process, so the step must be defined at the top level of a module, the contexts must be picklable and the script needs an `if __name__ == "__main__":` guard. With `fork` this does not apply.

### Limits

- The process is stopped wherever it is. `finally` blocks and context managers do not run, so a file may be half written or a remote operation half done. To clean up, install a `SIGTERM` handler in the step and finish within 5 seconds.
- Only the process of the step is stopped. Processes that the step started keep running, and so does work already sent to another system, such as a database query.
- The time to start the process counts toward the timeout. With `spawn` this includes importing your modules.
- Changes to global variables or to objects of the workflow are lost. Only the return value comes back, and it must be picklable, otherwise the task fails with `ResultNotPicklable`.
- An exception that cannot be rebuilt in the workflow process is reported as a `RuntimeError` with its original name, message and traceback.
- With `fork`, starting the process from a program with several threads can, in rare cases, block it before the step begins. The timeout still ends it.
- A process blocked inside the operating system, for example on an unresponsive network disk, ends only when that call returns. A warning is logged and the task still fails.
- If the workflow process dies, the step process ends too. The exception is a step blocked in native code that does not release the GIL.
- Daemonic processes, such as the workers of a `multiprocessing.Pool`, cannot start other processes, so in them the task fails.

## References

- [Action](https://dotflow-io.github.io/dotflow/nav/reference/action/)
- [TypeTimeout](https://dotflow-io.github.io/dotflow/nav/reference/type-timeout/)
- [Task Retry](https://dotflow-io.github.io/dotflow/nav/tutorial/task-retry/)
