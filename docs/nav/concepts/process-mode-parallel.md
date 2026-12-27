# Parallel

All tasks run simultaneously in separate processes. Each task executes independently without receiving context from other tasks.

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

## References

- [Manager](https://dotflow-io.github.io/dotflow/nav/reference/workflow/)