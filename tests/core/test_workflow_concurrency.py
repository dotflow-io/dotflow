"""Test concurrency limits of the parallel mode"""

import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from dotflow import Config, DotFlow, action
from dotflow.core.exception import InvalidConcurrencyLimit
from dotflow.core.types import TypeStatus

LARGE_OUTPUT_SIZE = 2_000_000


def _record(folder: str, name: str) -> None:
    started = time.time_ns()
    time.sleep(0.2)
    finished = time.time_ns()

    Path(folder, f"{name}-{uuid4().hex}").write_text(f"{started} {finished}")


@action
def tracked_step(initial_context):
    _record(folder=initial_context.storage, name="free")


@action(max_concurrency=2)
def limited_step(initial_context):
    _record(folder=initial_context.storage, name="limited")


@action
def large_output_step():
    return "x" * LARGE_OUTPUT_SIZE


class TestWorkflowConcurrency(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def _run(self, steps, config=None, **kwargs):
        workflow = DotFlow(config=config)

        for step in steps:
            workflow.task.add(step=step, initial_context=self.folder)

        workflow.start(mode="parallel", **kwargs)

        return workflow.result_task()

    def _peak(self, name="*"):
        events = []

        for path in Path(self.folder).glob(f"{name}-*"):
            started, finished = path.read_text().split()
            events.extend([(int(started), 1), (int(finished), -1)])

        running = peak = 0

        for _, change in sorted(events):
            running += change
            peak = max(peak, running)

        return peak

    def assert_completed(self, tasks, total):
        self.assertEqual(len(tasks), total)
        self.assertEqual(
            {task.status for task in tasks}, {TypeStatus.COMPLETED}
        )

    def test_config_limit_with_many_tasks(self):
        tasks = self._run(
            [tracked_step] * 100, config=Config(max_concurrency=4)
        )

        self.assert_completed(tasks, 100)
        self.assertLessEqual(self._peak(), 4)

    def test_max_workers_overrides_config(self):
        tasks = self._run(
            [tracked_step] * 6,
            config=Config(max_concurrency=6),
            max_workers=1,
        )

        self.assert_completed(tasks, 6)
        self.assertEqual(self._peak(), 1)

    def test_default_limit_is_the_cpu_count(self):
        with patch("os.cpu_count", return_value=2):
            tasks = self._run([tracked_step] * 8)

        self.assert_completed(tasks, 8)
        self.assertLessEqual(self._peak(), 2)

    def test_default_limit_when_cpu_count_is_unknown(self):
        with patch("os.cpu_count", return_value=None):
            tasks = self._run([tracked_step] * 3)

        self.assert_completed(tasks, 3)
        self.assertEqual(self._peak(), 1)

    def test_step_limit_does_not_block_other_steps(self):
        tasks = self._run(
            [limited_step] * 6 + [tracked_step] * 4, max_workers=4
        )

        self.assert_completed(tasks, 10)
        self.assertLessEqual(self._peak("limited"), 2)
        self.assertLessEqual(self._peak(), 4)

    def test_large_outputs_with_more_tasks_than_workers(self):
        tasks = self._run([large_output_step] * 5, max_workers=2)

        self.assert_completed(tasks, 5)
        self.assertEqual(
            {len(task.current_context.storage) for task in tasks},
            {LARGE_OUTPUT_SIZE},
        )

    def test_invalid_limits(self):
        for value in (0, -1, 1.5, "4", True):
            with self.subTest(value=value):
                with self.assertRaises(InvalidConcurrencyLimit):
                    Config(max_concurrency=value)

                with self.assertRaises(InvalidConcurrencyLimit):
                    action(max_concurrency=value)

                with self.assertRaises(InvalidConcurrencyLimit):
                    self._run([tracked_step], max_workers=value)
