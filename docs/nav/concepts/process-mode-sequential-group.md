# Sequential Group

Tasks are organized into named groups. Groups run sequentially one after another, and tasks within each group also run sequentially, passing context between them.

This mode is automatically selected when you use `mode="sequential"` with multiple groups. You can also use `mode="sequential_group"` explicitly.

/// note
Worker processes start with `spawn`. Define steps at the top level of a module and call `start()` under `if __name__ == "__main__":`. See [Worker processes](worker-processes.md).
///

## Implementation

{* ./docs_src/process_mode/sequential_group.py hl[32] *}

## Workflow

```mermaid
flowchart TD
    A[Start] -->|run| B[Group A]
    B --> C[step_a]
    C -->|response| D[step_b]
    D --> E[Group B]
    E --> F[step_c]
    F -->|response| G[step_d]
    G --> H[Finish]
```

## References

- [Task Groups](https://dotflow-io.github.io/dotflow/nav/tutorial/groups/)
- [Manager](https://dotflow-io.github.io/dotflow/nav/reference/workflow/)
