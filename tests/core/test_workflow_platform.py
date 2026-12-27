"""Tests for the start method of worker processes."""

import os
import subprocess
import sys
import threading
from multiprocessing import get_all_start_methods
from multiprocessing.context import SpawnProcess
from pathlib import Path

import pytest

from dotflow import Config, DotFlow, action
from dotflow.core import start_method as start_method_module
from dotflow.core.exception import (
    CallableNotImportable,
    InvalidStartMethod,
    TaskNotPicklable,
)
from dotflow.core.start_method import resolve_context
from dotflow.core.types import TypeStatus
from dotflow.utils import basic_callback
from tests.mocks import action_step

ROOT = Path(__file__).parents[2]

START_METHODS = get_all_start_methods()

UNGUARDED = """
from dotflow import DotFlow, action


@action
def step():
    return 1


workflow = DotFlow()
workflow.task.add(step=step)
workflow.start(mode="parallel")
print([task.status for task in workflow.result_task()])
"""


@action
def start_method():
    from multiprocessing import current_process

    return type(current_process()).__name__


@pytest.fixture(autouse=True)
def without_override(monkeypatch):
    monkeypatch.delenv("DOTFLOW_MP_CONTEXT", raising=False)


class TestResolveContext:
    @pytest.mark.parametrize("platform", ["linux", "darwin", "win32"])
    def test_default_is_spawn_on_every_system(self, platform, monkeypatch):
        monkeypatch.setattr(start_method_module.sys, "platform", platform)

        assert resolve_context().get_start_method() == "spawn"

    @pytest.mark.parametrize("name", START_METHODS)
    def test_environment_variable(self, name, monkeypatch):
        monkeypatch.setenv("DOTFLOW_MP_CONTEXT", name)

        assert resolve_context().get_start_method() == name

    def test_empty_environment_variable_is_ignored(self, monkeypatch):
        monkeypatch.setenv("DOTFLOW_MP_CONTEXT", "")

        assert resolve_context().get_start_method() == "spawn"

    def test_name_wins_over_the_environment(self, monkeypatch):
        monkeypatch.setenv("DOTFLOW_MP_CONTEXT", "unknown")

        assert resolve_context("spawn").get_start_method() == "spawn"

    def test_unknown_name_is_refused(self, monkeypatch):
        with pytest.raises(InvalidStartMethod, match="unknown"):
            Config(mp_context="unknown")

        monkeypatch.setenv("DOTFLOW_MP_CONTEXT", "unknown")

        with pytest.raises(InvalidStartMethod, match="unknown"):
            resolve_context()


@pytest.mark.parametrize("mode", ["parallel", "sequential_group"])
class TestWorkflowStartMethod:
    @pytest.mark.parametrize("name", START_METHODS)
    def test_config_chooses_the_start_method(self, mode, name):
        workflow = DotFlow(config=Config(mp_context=name))
        workflow.task.add(step=start_method)
        workflow.start(mode=mode)

        assert workflow.result_storage()[0].lower() == f"{name}process"

    def test_default_run_uses_spawn(self, mode):
        workflow = DotFlow()
        workflow.task.add(step=start_method)
        workflow.start(mode=mode)

        assert workflow.result_storage() == ["SpawnProcess"]

    def test_nested_step_is_refused(self, mode):
        @action
        def nested():
            return None

        workflow = DotFlow()
        workflow.task.add(step=[action_step, nested])

        with pytest.raises(CallableNotImportable, match="nested"):
            workflow.start(mode=mode)

    def test_context_that_cannot_be_pickled_is_refused(self, mode):
        workflow = DotFlow()
        workflow.task.add(step=action_step, initial_context=threading.Lock())

        with pytest.raises(TaskNotPicklable, match="lock.*initial_context"):
            workflow.start(mode=mode)

    @pytest.mark.parametrize(
        ("context", "callback", "error"),
        [
            (threading.Lock(), basic_callback, TaskNotPicklable),
            (None, lambda _: None, CallableNotImportable),
        ],
    )
    def test_refused_task_leaves_no_process_on_windows(
        self, mode, context, callback, error, monkeypatch
    ):
        started = []
        monkeypatch.setattr(
            SpawnProcess, "start", lambda process: started.append(process)
        )
        monkeypatch.setattr(start_method_module.sys, "platform", "win32")

        workflow = DotFlow()
        workflow.task.add(
            step=action_step, callback=callback, initial_context=context
        )

        with pytest.raises(error):
            workflow.start(mode=mode)

        assert started == []

    @pytest.mark.skipif(
        "fork" not in START_METHODS, reason="This system cannot fork"
    )
    def test_nested_step_runs_with_fork(self, mode):
        @action
        def nested():
            return "nested"

        workflow = DotFlow(config=Config(mp_context="fork"))
        workflow.task.add(step=nested)
        workflow.start(mode=mode)

        assert workflow.result_task()[0].status == TypeStatus.COMPLETED


def test_script_without_main_guard_ends(tmp_path):
    script = tmp_path / "unguarded.py"
    script.write_text(UNGUARDED, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(script)],
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert "['Failed']" in result.stdout
    assert "if __name__ == '__main__'" in result.stderr
