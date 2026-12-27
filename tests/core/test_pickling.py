"""Tests for the state that reaches worker processes."""

import logging
import pickle
from functools import partial
from multiprocessing import get_context
from unittest.mock import patch
from uuid import uuid4

import pytest

from dotflow import Config, action
from dotflow.core.action import Action
from dotflow.core.context import Context
from dotflow.core.exception import CallableNotImportable
from dotflow.core.task import Task
from dotflow.core.types import TypeStatus
from dotflow.core.workflow import Parallel, SequentialGroup, grouper
from dotflow.providers import LogDefault, StorageDefault, StorageFile
from tests.mocks import (
    ActionStep,
    action_step,
    action_step_with_error,
    action_step_with_retry,
    simple_callback,
    simple_step,
)

TASK_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAV"


def build_task(step, callback=simple_callback, **kwargs):
    return Task(
        task_id=TASK_ID, step=step, callback=callback, config=Config(**kwargs)
    )


def roundtrip(value):
    return pickle.loads(pickle.dumps(value))


class TestTaskPickling:
    @pytest.mark.parametrize(
        "step", [action_step, action_step_with_retry, ActionStep]
    )
    def test_module_level_step_is_the_same_object(self, step):
        assert roundtrip(build_task(step=step)).step is step

    def test_action_applied_to_a_plain_function_keeps_its_options(self):
        step = action(retry=4, timeout=7)(simple_step)

        restored = roundtrip(build_task(step=step))

        assert restored.step.retry == 4
        assert restored.step.timeout == 7
        assert restored.step(task=restored).storage == {"foo": "bar"}

    def test_action_instance_over_a_plain_function(self):
        restored = roundtrip(build_task(step=Action(simple_step)))

        assert restored.step(task=restored).storage == {"foo": "bar"}

    def test_nested_step_names_the_function(self):
        @action
        def nested():
            return None

        with pytest.raises(CallableNotImportable, match="nested"):
            pickle.dumps(build_task(step=nested))

    def test_lambda_callback_is_rejected(self):
        with pytest.raises(CallableNotImportable, match="lambda"):
            pickle.dumps(
                build_task(step=action_step, callback=lambda **_: None)
            )

    def test_partial_callback_is_kept(self):
        callback = partial(simple_callback, extra=1)

        restored = roundtrip(build_task(step=action_step, callback=callback))

        assert restored.callback.func is simple_callback
        assert restored.callback.keywords == {"extra": 1}


class LabelledStorage(StorageDefault):
    def __init__(self, label):
        super().__init__()
        self.label = label


class TestProviderPickling:
    def test_storage_default_subclass_keeps_its_attributes(self):
        storage = LabelledStorage(label="cache")
        storage.post(key="a", context=Context(storage=1))

        restored = roundtrip(storage)

        assert restored.label == "cache"
        assert restored.get(key="a").storage == 1

    def test_storage_default_keeps_its_content(self):
        storage = StorageDefault()
        storage.post(key="a", context=Context(storage=1), ttl=60)

        restored = roundtrip(storage)
        restored.post(key="b", context=Context(storage=2))

        assert restored.get(key="a").storage == 1
        assert storage.get(key="b").storage is None

    def test_storage_file_keeps_its_path(self, tmp_path):
        storage = StorageFile(path=str(tmp_path))
        storage.post(key="a", context=Context(storage=1))

        assert roundtrip(storage).get(key="a").storage == 1

    def test_log_default_keeps_level_and_handlers(self, tmp_path):
        log = LogDefault(
            level="ERROR", output="file", path=str(tmp_path / "flow.log")
        )

        restored = roundtrip(log)

        assert restored._logger.level == logging.ERROR
        assert len(restored._logger.handlers) == 1

        for logger in (log._logger, restored._logger):
            for handler in logger.handlers:
                handler.close()


class TestSpawnedWorkers:
    @pytest.mark.parametrize("flow", [Parallel, SequentialGroup])
    @pytest.mark.parametrize(
        ("step", "status"),
        [
            (action_step, TypeStatus.COMPLETED),
            (action_step_with_retry, TypeStatus.COMPLETED),
            (action_step_with_error, TypeStatus.FAILED),
        ],
    )
    def test_task_runs_under_spawn(self, flow, step, status):
        tasks = [
            Task(
                task_id=f"{TASK_ID[:-1]}{index}",
                step=step,
                callback=simple_callback,
                config=Config(),
                group_name=str(index),
            )
            for index in range(2)
        ]

        with patch("dotflow.core.workflow._mp", get_context("spawn")):
            result = flow(
                tasks=tasks,
                workflow_id=uuid4(),
                ignore=False,
                groups=grouper(tasks=tasks),
            ).get_tasks()

        assert [task.status for task in result] == [status, status]
