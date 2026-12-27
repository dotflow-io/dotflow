"""Tests for the reports that worker processes send to the parent."""

import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from dotflow import Config, action
from dotflow.core import workflow
from dotflow.core.exception import CallableNotImportable
from dotflow.core.task import Task
from dotflow.core.types import TypeStatus
from dotflow.core.workflow import Parallel, SequentialGroup, grouper
from tests.mocks import action_step, simple_callback

ROOT = Path(__file__).parents[2]

SCRIPT = """
import sys

from dotflow import DotFlow, action


@action
def large():
    return "x" * 5_000_000


if __name__ == "__main__":
    workflow = DotFlow()
    workflow.task.add(step=[large, large], group_name="a")
    workflow.task.add(step=large, group_name="b")
    workflow.start(mode=sys.argv[1])

    for task in workflow.result_task():
        print(task.status, len(task.current_context.storage))
"""


@action
def exits_without_reporting():
    os._exit(1)


@action
def returns_what_cannot_be_pickled():
    return lambda: None


class TwoArgumentsError(Exception):
    def __init__(self, first, second):
        super().__init__(first)


@action
def returns_what_cannot_be_unpickled():
    return [TwoArgumentsError(1, 2)]


@action
def finishes_later():
    time.sleep(1)

    return "done"


def build_tasks(steps):
    return [
        Task(
            task_id=f"01ARZ3NDEKTSV4RRFFQ69G5FA{index}",
            step=step,
            callback=simple_callback,
            config=Config(),
            group_name=str(index),
        )
        for index, step in enumerate(steps)
    ]


def run(flow, tasks):
    return flow(
        tasks=tasks,
        workflow_id=uuid4(),
        ignore=False,
        groups=grouper(tasks=tasks),
    ).get_tasks()


@pytest.mark.parametrize(
    "mode", ["parallel", "sequential_group", "sequential"]
)
def test_large_output_does_not_block_the_workflow(mode, tmp_path):
    script = tmp_path / "large_output.py"
    script.write_text(SCRIPT, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(script), mode],
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.stdout.splitlines() == ["Completed 5000000"] * 3


@pytest.mark.parametrize("flow", [Parallel, SequentialGroup])
class TestWorkerReports:
    def test_dead_worker_fails_only_its_task(self, flow):
        tasks = run(flow, build_tasks([exits_without_reporting, action_step]))

        assert tasks[0].status == TypeStatus.FAILED
        assert "without reporting" in tasks[0].errors[-1].message
        assert tasks[1].status == TypeStatus.COMPLETED

    def test_output_that_cannot_be_pickled_names_the_cause(self, flow):
        tasks = run(flow, build_tasks([returns_what_cannot_be_pickled]))

        assert tasks[0].status == TypeStatus.FAILED
        assert "lambda" in tasks[0].errors[-1].message

    def test_output_that_cannot_be_unpickled_fails_only_its_task(self, flow):
        tasks = run(
            flow,
            build_tasks([returns_what_cannot_be_unpickled, finishes_later]),
        )

        assert tasks[0].status == TypeStatus.FAILED
        assert tasks[0].errors[-1].exception == "TypeError"
        assert tasks[1].status == TypeStatus.COMPLETED
        assert tasks[1].current_context.storage == "done"

    def test_workers_are_terminated_when_one_cannot_start(
        self, flow, monkeypatch
    ):
        started = []
        start_worker = flow._start_worker

        def fail_on_second(self, target, *args):
            if self._processes:
                started.extend(self._processes)
                raise CallableNotImportable(name="step")

            start_worker(self, target, *args)

        monkeypatch.setattr(flow, "_start_worker", fail_on_second)

        with pytest.raises(CallableNotImportable):
            run(flow, build_tasks([action_step, action_step]))

        started[0].join(timeout=30)

        assert not started[0].is_alive()


def test_wait_stays_within_the_windows_handle_limit(monkeypatch):
    connections = [Mock(**{"poll.return_value": False}) for _ in range(70)]
    ready = connections[-1]
    ready.poll.return_value = True
    ready.recv.return_value = {"task": {"current_context": "done"}}
    sizes = []

    def limited_wait(items, timeout=None):
        sizes.append(len(items))

        if len(items) > 63:
            raise ValueError("need at most 63 handles")

        return [item for item in items if item is ready]

    monkeypatch.setattr(workflow, "wait", limited_wait)
    monkeypatch.setattr(workflow.sys, "platform", "win32")

    flow = object.__new__(SequentialGroup)
    flow.queue = []
    flow._payloads = {}
    flow._connections = {
        connection: Mock(**{"is_alive.return_value": True})
        for connection in connections
    }

    flow._read_reports()

    assert flow.queue == [{"task": {"current_context": "done"}}]
    assert max(sizes) <= 63


@pytest.mark.skipif(sys.platform != "win32", reason="Windows handle limit")
def test_more_groups_than_the_windows_handle_limit():
    tasks = [
        Task(
            task_id=f"01ARZ3NDEKTSV4RRFFQ69G5F{index:02d}",
            step=action_step,
            callback=simple_callback,
            config=Config(),
            group_name=str(index),
        )
        for index in range(33)
    ]

    run(SequentialGroup, tasks)

    assert {task.status for task in tasks} == {TypeStatus.COMPLETED}
