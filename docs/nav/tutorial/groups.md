# Task Groups

Assign tasks to named groups to run independent branches in parallel while keeping tasks within each group sequential. Use `group_name` when adding tasks to the queue.

## Example

{* ./docs_src/group/step_with_groups.py ln[1:31] hl[23:25] *}

## Sequential Group Mode

{* ./docs_src/workflow/sequential_group_mode.py ln[1:33] hl[25:27] *}

## Pass context between groups

Groups are independent by default: they run at the same time and the first task of each group receives an empty `previous_context`. Start the workflow with `chain_groups=True` when a group needs the result of the group before it:

{* ./docs_src/group/chain_groups.py hl[25] *}

- Groups run one after another, in the order in which their first task was added, so they no longer run in parallel.
- The context of the last task of a group is the `previous_context` of the first task of the next group.
- All tasks run in the process that called `start()`.
- When a task fails, the groups after it do not run, unless `keep_going=True`.

The option works with the default mode, `sequential_group` and `background`. The `parallel` mode does not pass context between tasks and refuses it.

## References

- [Process Mode — Parallel Group](https://dotflow-io.github.io/dotflow/nav/concepts/process-mode-parallel-group/)
- [TaskBuilder](https://dotflow-io.github.io/dotflow/nav/reference/task-builder/)
