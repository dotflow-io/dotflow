# Parallel

Each task runs in its own process, several at a time up to a concurrency limit. Each task executes independently without receiving context from other tasks.

/// note
Worker processes start with `spawn`. Define steps at the top level of a module and call `start()` under `if __name__ == "__main__":`. See [Worker processes](worker-processes.md).
///

## Implementation

{* ./docs_src/process_mode/parallel.py hl[26] *}

## Workflow

```mermaid
flowchart TD
    S[Start] -->|run| A[task_a]
    S[Start] -->|run| B[task_b]
    S[Start] -->|run| C[task_c]
    S[Start] -->|run| D[task_d]
    A --> H[Finish]
    B --> H[Finish]
    C --> H[Finish]
    D --> H[Finish]
```

## Concurrency limit

At most `os.cpu_count()` task processes run at the same time (1 if the CPU count is unknown). The remaining tasks wait and start in the order they were added, as running tasks finish.

| Setting | Scope |
|---------|-------|
| `workflow.start(mode="parallel", max_workers=N)` | One run. Overrides `Config`. |
| `Config(max_concurrency=N)` | Every parallel run that uses the config. |
| `@action(max_concurrency=N)` | Tasks of that step within one run, on top of the run limit. |

Every value must be a positive integer.

{* ./docs_src/process_mode/parallel_max_workers.py hl[4,15,23] *}

!!! warning
    Tasks that wait for each other while running (a barrier, a producer and its consumer) need a limit at least as large as the number of tasks that must be alive together. Raise it with `max_workers`.

The limit applies to `parallel` mode only. `sequential_group` still starts one process per group.

## References

- [Manager](https://dotflow-io.github.io/dotflow/nav/reference/workflow/)