"""Tests for the workflow visualizer."""

import io
import unittest
from unittest.mock import patch

from rich.cells import cell_len
from rich.console import Console

from dotflow import DotFlow, action
from dotflow.core.types.status import TypeStatus
from dotflow.utils import visualizer
from dotflow.utils.visualizer import (
    _build_box,
    _render_mermaid,
    _render_parallel,
    _render_sequential,
    _task_name,
    visualize,
)


def _make_tasks(*steps, groups=None):
    workflow = DotFlow()

    for index, step in enumerate(steps):
        group = groups[index] if groups else "default"
        workflow.task.add(step, group_name=group)

    return list(workflow.task.queue)


def _output(tasks, **kwargs):
    stream = io.StringIO()

    with patch.object(visualizer, "console", Console(file=stream, width=80)):
        visualize(tasks, **kwargs)

    return stream.getvalue()


@action
def step_a():
    pass


@action(retry=3)
def step_b():
    pass


@action(timeout=60)
def step_c():
    pass


@action
def abcdefghijklmnopqrstuvwxyz():
    pass


class TestTaskName(unittest.TestCase):
    def test_direct_decorator(self):
        tasks = _make_tasks(step_a)
        self.assertEqual(_task_name(tasks[0]), "step_a")

    def test_parametrised_decorator(self):
        tasks = _make_tasks(step_b)
        self.assertEqual(_task_name(tasks[0]), "step_b")


class TestBuildBox(unittest.TestCase):
    def test_box_shows_name_and_retry(self):
        box = "\n".join(_build_box(_make_tasks(step_b)[0]))

        self.assertIn("step_b", box)
        self.assertIn("retry: 3", box)

    def test_box_shows_timeout(self):
        box = "\n".join(_build_box(_make_tasks(step_c)[0]))

        self.assertIn("timeout: 60s", box)

    def test_long_name_is_truncated_with_ellipsis(self):
        box = _build_box(_make_tasks(abcdefghijklmnopqrstuvwxyz)[0])

        self.assertEqual(box[1], "│ abcdefghijklmn…│")

    def test_status_lines_keep_the_box_aligned(self):
        for status in (
            TypeStatus.COMPLETED,
            TypeStatus.FAILED,
            TypeStatus.PAUSED,
            TypeStatus.RETRY,
            TypeStatus.IN_PROGRESS,
        ):
            task = _make_tasks(step_a)[0]
            task.status = status
            task.duration = 1.5
            task.errors = ValueError("boom")

            box = _build_box(task)

            self.assertEqual({cell_len(line) for line in box}, {18})
            self.assertIn("1.50s", "\n".join(box))
            self.assertIn("ValueError", "\n".join(box))


class TestRenderSequential(unittest.TestCase):
    def test_arrow_between_tasks_only(self):
        self.assertNotIn("──▶", _render_sequential(_make_tasks(step_a)))
        self.assertIn("──▶", _render_sequential(_make_tasks(step_a, step_b)))

    def test_long_chain_continues_within_width(self):
        tasks = _make_tasks(*[step_a] * 7)

        output = _render_sequential(tasks, width=80)

        self.assertLessEqual(max(map(cell_len, output.splitlines())), 80)
        self.assertEqual(output.count("step_a"), 7)
        self.assertEqual(output.count("──▶"), 6)

    def test_empty_returns_fallback(self):
        self.assertEqual(_render_sequential([]), "(no tasks)")


class TestRenderParallel(unittest.TestCase):
    def test_bracket_spans_first_to_last_task(self):
        output = _render_parallel(_make_tasks(step_a, step_a)).splitlines()

        self.assertEqual(
            [line[2:4].rstrip() for line in output],
            ["", "┌─", "│", "│", "│", "└─", ""],
        )

    def test_single_task_has_no_bracket(self):
        output = _render_parallel(_make_tasks(step_a))

        self.assertNotIn("─┌", output)
        self.assertTrue(output.startswith("    ┌"))

    def test_empty_returns_fallback(self):
        self.assertEqual(_render_parallel([]), "(no tasks)")


class TestRenderMermaid(unittest.TestCase):
    def test_sequential_chain(self):
        output = _render_mermaid(_make_tasks(step_a, step_b), "sequential")

        self.assertEqual(
            output,
            'graph LR\n  n0["step_a"]\n  n1["step_b"]\n  n0 --> n1',
        )

    def test_single_task_has_a_node(self):
        output = _render_mermaid(_make_tasks(step_a), "sequential")

        self.assertEqual(output, 'graph LR\n  n0["step_a"]')

    def test_parallel_uses_start_end(self):
        output = _render_mermaid(_make_tasks(step_a, step_b), "parallel")

        self.assertIn('START --> n0["step_a"]', output)
        self.assertIn("n1 --> END", output)

    def test_groups_become_subgraphs(self):
        tasks = _make_tasks(step_a, step_b, groups=["extract", "load"])

        output = _render_mermaid(tasks, "sequential")

        self.assertIn('subgraph g0["extract"]', output)
        self.assertIn('subgraph g1["load"]', output)
        self.assertNotIn("-->", output)

    def test_lambda_has_a_valid_id(self):
        tasks = _make_tasks(action(lambda: None))

        output = _render_mermaid(tasks, "sequential")

        self.assertIn('n0["#lt;lambda#gt;"]', output)


class TestVisualize(unittest.TestCase):
    def test_header_and_wrapped_boxes(self):
        output = _output(_make_tasks(*[step_a] * 6))

        self.assertIn("dotflow flow", output)
        self.assertIn("6 tasks", output)
        self.assertEqual(output.count("┌"), 6)
        self.assertEqual(output.count("step_a"), 6)

    def test_group_names_are_not_read_as_markup(self):
        tasks = _make_tasks(
            step_a, step_b, groups=["[bold]raw[/bold]", ":smile:"]
        )

        output = _output(tasks)

        self.assertIn("group: [bold]raw[/bold]", output)
        self.assertIn("group: :smile:", output)
        self.assertIn("sequential_group", output)

    def test_mermaid_lines_are_not_wrapped(self):
        tasks = _make_tasks(*[abcdefghijklmnopqrstuvwxyz] * 2)

        output = _output(tasks, mode="parallel", fmt="mermaid")

        self.assertIn('  START --> n0["abcdefghijklmnopqrstuvwxyz"]\n', output)

        for line in output.splitlines()[1:]:
            self.assertTrue(line.startswith("  "))

    def test_background_mode_label(self):
        output = _output(_make_tasks(step_a), mode="background")

        self.assertIn("mode: background", output)
