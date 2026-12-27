# Flow

The `flow` command draws a workflow pipeline without running it.

## Usage

```bash
dotflow flow --workflow docs_src.cli.cli_with_workflow:pipeline
```

| Flag | Description |
|------|-------------|
| `--step` / `-s` | Path to a `DotFlow` instance, a `TaskBuilder` or a list of `Task` |
| `--workflow` / `-w` | Path to a factory that returns a `DotFlow` instance |
| `--mode` / `-m` | `sequential` (default), `background`, `parallel` or `sequential_group` |
| `--format` | `terminal` (default) or `mermaid` |

`--step` and `--workflow` are mutually exclusive.

Tasks added with different `group_name` values are drawn as one chain per group.

## Mermaid

```bash
dotflow flow --workflow docs_src.cli.cli_with_workflow:pipeline --format mermaid
```

The output is a `graph LR` diagram that can be pasted into a Markdown file.

## References

- [With Workflow](./with-workflow.md)
- [With Mode](./with-mode.md)
