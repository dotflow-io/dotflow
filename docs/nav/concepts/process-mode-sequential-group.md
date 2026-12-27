# Sequential Group

Tasks are organized into named groups. Tasks within each group run sequentially, passing context between them. Groups are independent: each one runs in its own process, at the same time as the others.

To run the groups one after another and pass the context from one to the next, use `workflow.start(chain_groups=True)`. See [Pass context between groups](../tutorial/groups.md#pass-context-between-groups).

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
    A -->|run| E[Group B]
    B --> C[step_a]
    C -->|response| D[step_b]
    E --> F[step_c]
    F -->|response| G[step_d]
    D --> H[Finish]
    G --> H
```

## References

- [Task Groups](https://dotflow-io.github.io/dotflow/nav/tutorial/groups/)
- [Manager](https://dotflow-io.github.io/dotflow/nav/reference/workflow/)
