"""Tests for the start method of worker processes."""

import os
import subprocess
import sys
import threading
from multiprocessing import get_all_start_methods, get_context
from multiprocessing.context import SpawnProcess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dotflow import Config, DotFlow, action
from dotflow.core import start_method as start_method_module
from dotflow.core.exception import (
    CallableNotImportable,
    InvalidStartMethod,
    TaskNotPicklable,
)
from dotflow.core.start_method import resolve_context
from dotflow.core.types import TypeStatus, WorkflowStatus
from dotflow.utils import basic_callback
from tests.mocks import action_step

ROOT = Path(__file__).parents[2]

START_METHODS = get_all_start_methods()

UNGUARDED = """
from dotflow import DotFlow, action


@action
def step(initial_context):
    return 1


workflow = DotFlow()
workflow.task.add(step=step, initial_context="x" * {size})
workflow.start(mode="parallel")
print([task.status for task in workflow.result_task()])
"""


@action
def start_method():
    from multiprocessing import current_process

    return type(current_process()).__name__


@action
def use_lock(initial_context):
    with initial_context.storage:
        return "locked"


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
    def test_refused_task_starts_no_process(
        self, mode, context, callback, error, monkeypatch
    ):
        started = []
        monkeypatch.setattr(
            SpawnProcess, "start", lambda process: started.append(process)
        )

        workflow = DotFlow()
        workflow.task.add(
            step=action_step, callback=callback, initial_context=context
        )

        with pytest.raises(error):
            workflow.start(mode=mode)

        assert started == []

    def test_refused_run_ends_as_failed(self, mode):
        config = Config()
        config.server = MagicMock()
        config.metrics = MagicMock()

        workflow = DotFlow(config=config)
        workflow.task.add(step=action_step, callback=lambda _: None)

        with pytest.raises(CallableNotImportable):
            workflow.start(mode=mode)

        status = config.server.update_workflow.call_args.kwargs["status"]

        assert status == WorkflowStatus.FAILED
        config.metrics.workflow_failed.assert_called_once()

    def test_lock_shared_by_the_context_reaches_the_worker(self, mode):
        workflow = DotFlow()
        workflow.task.add(
            step=use_lock, initial_context=get_context("spawn").Lock()
        )
        workflow.start(mode=mode)

        assert workflow.result_storage() == ["locked"]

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


def run_python(*args):
    return subprocess.run(
        [sys.executable, *args],
        env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )


@pytest.mark.parametrize("size", [1, 5_000_000])
def test_script_without_main_guard_ends(size, tmp_path):
    script = tmp_path / "unguarded.py"
    script.write_text(UNGUARDED.replace("{size}", str(size)), encoding="utf-8")

    result = run_python(str(script))

    assert "['Failed']" in result.stdout
    assert "if __name__ == '__main__'" in result.stderr


def test_step_of_an_inline_script_is_refused():
    result = run_python("-c", UNGUARDED.replace("{size}", "1"))

    assert result.returncode == 1
    assert "CallableNotImportable: '__main__.step'" in result.stderr


def test_cli_shows_the_invalid_start_method():
    result = run_python(
        "-c",
        "import os, sys\n"
        "os.environ['DOTFLOW_MP_CONTEXT'] = 'unknown'\n"
        "sys.argv = ['dotflow', 'start', '--step',"
        " 'tests.mocks.action_step', '--mode', 'parallel']\n"
        "from dotflow.main import main\n"
        "main()\n",
    )

    assert "start method must be one of" in result.stdout
    assert "Unknown error" not in result.stdout
