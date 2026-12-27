"""Tests for the context that goes from one group to the next."""

import os

import pytest

from dotflow import DotFlow, action
from dotflow.core.context import Context
from dotflow.core.exception import InvalidChainGroups
from dotflow.core.types import TypeStatus
from tests.mocks import action_step_with_error


@action
def fetch():
    return ["fetch"]


@action
def append(previous_context):
    return [*(previous_context.storage or []), "append"]


@action
def process_id():
    return os.getpid()


def build(*steps):
    workflow = DotFlow()

    for group_name, step in steps:
        workflow.task.add(step=step, group_name=group_name)

    return workflow


@pytest.mark.parametrize("mode", ["sequential", "sequential_group"])
class TestChainGroups:
    def test_next_group_receives_the_last_context(self, mode):
        workflow = build(
            ("extract", fetch),
            ("extract", append),
            ("transform", append),
            ("load", append),
        )
        workflow.start(mode=mode, chain_groups=True)

        assert workflow.result_storage() == [
            ["fetch"],
            ["fetch", "append"],
            ["fetch", "append", "append"],
            ["fetch", "append", "append", "append"],
        ]

    def test_order_follows_the_groups(self, mode):
        workflow = build(
            ("extract", fetch), ("transform", append), ("extract", append)
        )
        workflow.start(mode=mode, chain_groups=True)

        assert workflow.result_storage() == [
            ["fetch"],
            ["fetch", "append", "append"],
            ["fetch", "append"],
        ]

    def test_failure_stops_the_next_groups(self, mode):
        workflow = build(("extract", action_step_with_error), ("load", append))
        workflow.start(mode=mode, chain_groups=True)

        assert [task.status for task in workflow.result_task()] == [
            TypeStatus.FAILED,
            TypeStatus.NOT_STARTED,
        ]

    def test_keep_going_runs_the_next_groups(self, mode):
        workflow = build(("extract", action_step_with_error), ("load", append))
        workflow.start(mode=mode, chain_groups=True, keep_going=True)

        assert workflow.result_storage() == [None, ["append"]]

    def test_groups_are_independent_by_default(self, mode):
        workflow = build(
            ("extract", fetch), ("load", append), ("id", process_id)
        )
        workflow.start(mode=mode)

        assert workflow.result_storage()[:2] == [["fetch"], ["append"]]
        assert workflow.result_storage()[2] != os.getpid()


def test_background_chains_the_groups_in_order():
    workflow = build(
        ("extract", fetch), ("transform", append), ("extract", append)
    )
    manager = workflow.start(mode="background", chain_groups=True)
    manager.cleanup.join()

    assert workflow.result_storage()[1] == ["fetch", "append", "append"]


def test_resume_passes_the_saved_context_to_the_next_group():
    workflow = build(("extract", fetch), ("load", append))
    task = workflow.result_task()[0]
    storage = task.config.storage
    storage.post(
        key=storage.key(task=task), context=Context(storage=["saved"])
    )

    workflow.start(resume=True, chain_groups=True)

    assert workflow.result_storage() == [["saved"], ["saved", "append"]]


def test_parallel_refuses_the_option():
    workflow = build(("extract", fetch), ("load", append))

    with pytest.raises(InvalidChainGroups, match="parallel"):
        workflow.start(mode="parallel", chain_groups=True)
