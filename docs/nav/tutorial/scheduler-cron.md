# Scheduler Cron

Run workflows on a recurring schedule using cron expressions. No external tools needed — everything stays in Python.

/// note
Requires `pip install dotflow[scheduler]`
///

## Example

{* ./docs_src/scheduler/scheduler_cron.py hl[2,17,23] *}

## Each tick is a new run

Every tick runs all the steps on its own copy of the tasks, so runs do not share status, errors, outputs or checkpoints, even with `overlap="parallel"`. The `initial_context` object is the same in every run, so do not mutate it. Each run gets a new `workflow_id`, unless you set one; a fixed `workflow_id` is kept and only the task ids change. Calling `workflow.start()` twice still runs the workflow once.

In a scheduled run, `mode="background"` waits for the tasks to finish, so the overlap strategy applies to it too.

## With resume

Combine scheduling with checkpoint-based resume. If a run fails, the next scheduled run picks up from the last completed step. After a run that completes, the next one starts from the first step again. This state is kept by the running scheduler process.

{* ./docs_src/scheduler/scheduler_resume.py hl[22:24,30] *}

## Overlap strategies

Controls what happens when a new execution is triggered while the previous one is still running.

| Strategy | Behavior |
|----------|----------|
| `skip` (default) | If previous run is still active, skip this execution |
| `queue` | Queue the execution, run when previous completes |
| `parallel` | Run regardless, even if previous is still active |

{* ./docs_src/scheduler/scheduler_overlap.py ln[13:28] hl[15,19,23] *}

## Execution flow

**skip — cron every 5 min, task takes 7 min:**

```mermaid
graph LR
    A["00:00 — run"] -->|running| B["00:05 — skip"]
    B -->|still running| C["00:10 — run"]
    style A fill:#4caf50,color:#fff
    style B fill:#9e9e9e,color:#fff
    style C fill:#4caf50,color:#fff
```

**queue — cron every 5 min, task takes 7 min:**

```mermaid
graph LR
    A["00:00 — run"] -->|running| B["00:05 — queued"]
    B -->|"run at ~00:07"| C["00:10 — queued"]
    style A fill:#4caf50,color:#fff
    style B fill:#ff9800,color:#fff
    style C fill:#ff9800,color:#fff
```

**parallel — cron every 5 min, task takes 7 min:**

```mermaid
graph LR
    A["00:00 — run"] -->|running| B["00:05 — run"]
    B -->|both running| C["00:10 — run"]
    style A fill:#4caf50,color:#fff
    style B fill:#4caf50,color:#fff
    style C fill:#4caf50,color:#fff
```

## Graceful shutdown

The scheduler listens for `SIGINT` (Ctrl+C) and `SIGTERM` signals. When received, the current execution finishes and the scheduler stops cleanly.

## References

- [SchedulerCron](https://dotflow-io.github.io/dotflow/nav/reference/scheduler-cron/)
- [Checkpoint](https://dotflow-io.github.io/dotflow/nav/tutorial/checkpoint/)
