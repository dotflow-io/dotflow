# Worker processes

`parallel`, `sequential_group` and the default mode with more than one group run tasks in worker processes. `sequential` with one group, `background` and any run with `chain_groups=True` run them in the process that called `start()`, and nothing on this page applies to them, except for steps with `timeout_mode="process"`: each attempt of such a step runs in a worker process in every mode.

## Start method

Worker processes start with `spawn` on every system: each one is a new Python interpreter that imports your module and then runs the task.

You can choose another method for one config or for the whole environment. The value in `Config` wins.

```python
config = Config(mp_context="fork")
```

```bash
export DOTFLOW_MP_CONTEXT=fork
```

| Value | Systems | Behaviour |
|-------|---------|-----------|
| `spawn` | All | New interpreter. Nothing is shared by accident. This is the default |
| `forkserver` | Linux, macOS | Forks from a clean server process |
| `fork` | Linux, macOS | Copies the current process. Starts faster, but open sockets are shared and threads or native libraries can deadlock |

## Upgrading from a version that used fork

Before this change Linux and macOS used `fork`. Check these points, or set `DOTFLOW_MP_CONTEXT=fork` to keep the old behaviour while you adapt:

- The script that calls `workflow.start()` needs an `if __name__ == "__main__":` guard. Without it the worker processes stop with a `RuntimeError` and the tasks are marked as failed.
- Steps and callbacks must follow the rules in the next section.
- Variables changed at run time, open connections and mocks of the main process do not exist in the worker. Create them at import time or inside the step.
- Telemetry exporters and log handlers that you add by hand must be added at import time, so that the worker adds them too.
- Every worker takes the time of a Python start plus the imports of your module, usually from half a second to one second. Group short tasks instead of giving each one a process.

## Step picklability

A worker receives the task through `pickle`:

- **Steps and callbacks** travel as an import path. Define them at the top level of a module. A function inside another function, a lambda, or a function typed in a notebook or in `python -c` cannot be imported and raises `CallableNotImportable`. A step defined under the `if __name__ == "__main__":` guard does not exist in the worker, and its task is marked as failed.
- **`initial_context` and results** travel as data. Numbers, strings, lists, dictionaries, dataclasses and data frames work. Open files, locks, sockets and database connections do not: in `initial_context` they raise `TaskNotPicklable`, and as the result of a step they mark the task as failed.
- **Providers** included in dotflow are supported. A custom provider that holds a client or a lock must create it in the worker, for example with `__getstate__` and `__setstate__`.

```python
@action
def load(initial_context):
    connection = connect(initial_context.storage["dsn"])
    return connection.run("select 1")
```

## References

- [Parallel](process-mode-parallel.md)
- [Parallel Group](process-mode-parallel-group.md)
- [Config](../reference/config.md)
