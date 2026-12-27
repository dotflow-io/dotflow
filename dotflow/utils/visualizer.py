"""Workflow visualizer for terminal and Mermaid output."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.cells import cell_len, set_cell_size
from rich.console import Console
from rich.text import Text

from dotflow.core.types.execution import TypeExecution
from dotflow.core.types.status import TypeStatus
from dotflow.core.workflow import grouper

if TYPE_CHECKING:
    from dotflow.core.task import Task

console = Console()

_BOX_WIDTH = 18
_ARROW = " ──▶ "
_GROUP_INDENT = "  "


def _task_name(task: Task) -> str:
    step = task.step

    func = getattr(step, "func", None)

    if func is not None:
        return getattr(func, "__name__", None) or type(func).__name__

    if getattr(step, "__closure__", None):
        free_vars = step.__code__.co_freevars

        if "args" in free_vars:
            args = step.__closure__[free_vars.index("args")].cell_contents

            if args:
                return (
                    getattr(args[0], "__name__", None)
                    or type(args[0]).__name__
                )

    return getattr(step, "__name__", None) or type(step).__name__


def _task_config(task: Task) -> list[str]:
    """Return the retry and timeout lines of a task box."""
    lines = []
    retry = getattr(task.step, "retry", 1)
    timeout = getattr(task.step, "timeout", 0)

    if retry != 1:
        lines.append(f"retry: {retry}")

    if timeout:
        lines.append(f"timeout: {timeout}s")

    return lines


def _task_status(task: Task) -> list[str]:
    """Return the status lines of an executed task."""
    if task.status == TypeStatus.NOT_STARTED:
        return []

    symbol = (TypeStatus.get_symbol(task.status) or "").replace("\ufe0f", "")
    duration = "" if task.duration is None else f" {task.duration:.2f}s"
    lines = [f"{symbol}{duration}".strip()]

    if task.errors:
        lines.append(str(task.errors[-1].exception))

    return lines


def _fit(text: str, width: int) -> str:
    """Pad or truncate text to an exact number of terminal cells."""
    if cell_len(text) > width:
        return set_cell_size(text, width - 1) + "…"

    return set_cell_size(text, width)


def _build_box(task: Task, width: int = _BOX_WIDTH) -> list[str]:
    """Return the lines of a single task box."""
    content = [_task_name(task)]
    config = _task_config(task)

    if config:
        content += ["", *config]

    content += _task_status(task)
    rows = [f"│ {_fit(line, width - 3)}│" for line in content]

    return [
        "┌" + "─" * (width - 2) + "┐",
        *rows,
        "└" + "─" * (width - 2) + "┘",
    ]


def _join_row(boxes: list[list[str]], lead: str) -> list[str]:
    """Place boxes side by side, connected by arrows on the name row."""
    height = max(len(box) for box in boxes)
    filler = f"│{' ' * (_BOX_WIDTH - 2)}│"
    padded = [
        box[:-1] + [filler] * (height - len(box)) + box[-1:] for box in boxes
    ]
    lines = []

    for row in range(height):
        connector = _ARROW if row == 1 else " " * len(_ARROW)
        prefix = connector if lead else ""
        lines.append(prefix + connector.join(box[row] for box in padded))

    return lines


def _render_sequential(tasks: list[Task], width: int | None = None) -> str:
    """Render a chain of tasks, continuing on new rows to fit the width."""
    if not tasks:
        return "(no tasks)"

    boxes = [_build_box(task) for task in tasks]
    per_row = len(boxes)

    if width:
        per_row = max(1, width // (_BOX_WIDTH + len(_ARROW)))

    rows = [
        "\n".join(_join_row(boxes[start : start + per_row], _ARROW[:start]))
        for start in range(0, len(boxes), per_row)
    ]

    return "\n\n".join(rows)


def _render_parallel(tasks: list[Task]) -> str:
    """Render tasks stacked, joined by a bracket from the first to the last."""
    if not tasks:
        return "(no tasks)"

    lines = []
    anchors = []

    for index, task in enumerate(tasks):
        if index:
            lines.append("")

        anchors.append(len(lines) + 1)
        lines.extend(_build_box(task))

    if len(tasks) == 1:
        return "\n".join(f"    {line}" for line in lines)

    first, last = anchors[0], anchors[-1]
    output = []

    for row, line in enumerate(lines):
        if row == first:
            bracket = "┌─"
        elif row == last:
            bracket = "└─"
        elif row in anchors:
            bracket = "├─"
        elif first < row < last:
            bracket = "│ "
        else:
            bracket = "  "

        output.append(f"  {bracket}{line}".rstrip())

    return "\n".join(output)


def _render_groups(
    groups: dict[str, list[Task]], width: int | None = None
) -> str:
    """Render one chain per group."""
    body_width = width - len(_GROUP_INDENT) * 2 if width else None
    sections = []

    for group_name, tasks in groups.items():
        body = _render_sequential(tasks, width=body_width)
        indented = "\n".join(
            _GROUP_INDENT * 2 + line if line else ""
            for line in body.splitlines()
        )
        sections.append(
            f"{_GROUP_INDENT}── group: {group_name} ──\n{indented}"
        )

    return "\n\n".join(sections)


def _mermaid_label(text: str) -> str:
    return (
        text.replace("#", "#35;")
        .replace('"', "#quot;")
        .replace("<", "#lt;")
        .replace(">", "#gt;")
    )


def _resolve_mode(tasks: list[Task], mode: str) -> str:
    """Return the mode the workflow runs in, detecting sequential groups."""
    if mode == TypeExecution.SEQUENTIAL and len(grouper(tasks)) > 1:
        return "sequential_group"

    return mode


def _render_mermaid(tasks: list[Task], mode: str) -> str:
    mode = _resolve_mode(tasks, mode)
    nodes = {
        id(task): (f"n{index}", _mermaid_label(_task_name(task)))
        for index, task in enumerate(tasks)
    }

    def declare(task: Task) -> str:
        node_id, label = nodes[id(task)]
        return f'{node_id}["{label}"]'

    def chain(items: list[Task], indent: str) -> list[str]:
        ids = [nodes[id(task)][0] for task in items]
        declarations = [f"{indent}{declare(task)}" for task in items]
        edges = [f"{indent}{a} --> {b}" for a, b in zip(ids, ids[1:])]
        return declarations + edges

    lines = ["graph LR"]

    if mode == TypeExecution.PARALLEL:
        lines += ["  START:::hidden", "  END:::hidden"]

        for task in tasks:
            lines.append(f"  START --> {declare(task)}")
            lines.append(f"  {nodes[id(task)][0]} --> END")

        lines.append("  classDef hidden display:none")
    elif mode == "sequential_group":
        for index, (group_name, items) in enumerate(grouper(tasks).items()):
            lines.append(
                f'  subgraph g{index}["{_mermaid_label(group_name)}"]'
            )
            lines += chain(items, "    ")
            lines.append("  end")
    else:
        lines += chain(tasks, "  ")

    return "\n".join(lines)


def _print_raw(text: str) -> None:
    """Print text as is: no markup, emoji codes or rich line wrapping."""
    console.print(
        text, markup=False, emoji=False, highlight=False, soft_wrap=True
    )


def visualize(
    tasks: list[Task],
    mode: str = TypeExecution.SEQUENTIAL,
    fmt: str = "terminal",
) -> None:
    """
    Render a workflow pipeline to the terminal or as Mermaid markup.

    Args:
        tasks: The task list from a DotFlow / TaskBuilder instance.
        mode:  Execution mode: 'sequential', 'parallel', 'background'
               or 'sequential_group'.
        fmt:   Output format: 'terminal' (default) or 'mermaid'.
    """
    if fmt == "mermaid":
        _print_raw(_render_mermaid(tasks, mode))
        return

    mode = _resolve_mode(tasks, mode)

    if mode == TypeExecution.PARALLEL:
        diagram = _render_parallel(tasks)
    elif mode == "sequential_group" and tasks:
        diagram = _render_groups(grouper(tasks), width=console.width)
    else:
        diagram = _render_sequential(tasks, width=console.width)

    count = len(tasks)
    header = Text()
    header.append("dotflow flow", style="bold cyan")
    header.append(f"  ·  {count} task{'s' if count != 1 else ''}", style="dim")
    header.append("  ·  mode: ", style="dim")
    header.append(str(mode), style="bold yellow")

    console.print()
    console.print(header)
    console.print()
    _print_raw(diagram)
    console.print()
