"""Test when and how the task checkpoint is committed"""

import shutil
import tempfile
import unittest
from unittest.mock import Mock
from uuid import uuid4

import pytest

from dotflow import action
from dotflow.core.config import Config
from dotflow.core.context import Context
from dotflow.core.engine import TaskEngine
from dotflow.core.task import Task
from dotflow.core.types import TypeStatus
from dotflow.core.workflow import Manager
from dotflow.providers import StorageDefault, StorageFile
from tests.mocks import action_step, action_step_with_error

TASK_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
OTHER_TASK_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAW"

CALLS = []


@action(retry=3)
def action_step_counted():
    CALLS.append(1)

    return {"foo": "bar"}


class StorageWithoutDelete(StorageDefault):
    def delete(self, key):
        raise NotImplementedError


class StorageWithFailingDelete(StorageDefault):
    def delete(self, key):
        raise ConnectionError("storage is down")


class FailingStorage(StorageDefault):
    def post(self, *args, **kwargs):
        raise ConnectionError("storage is down")


class SharedStorage(StorageDefault):
    process_local = False


class TestCheckpointCommit(unittest.TestCase):
    def setUp(self):
        CALLS.clear()

    def build_task(self, storage, step=action_step, task_id=TASK_ID):
        config = Config()
        config.storage = storage

        return Task(task_id=task_id, step=step, config=config)

    def test_setter_does_not_touch_storage(self):
        storage = Mock()
        task = self.build_task(storage=storage)

        task.current_context = {"foo": "bar"}

        self.assertEqual(storage.method_calls, [])
        self.assertEqual(task.current_context.storage, {"foo": "bar"})

    def test_successful_task_is_committed_once(self):
        storage = StorageDefault()
        storage.post = Mock(wraps=storage.post)
        task = self.build_task(storage=storage)

        Manager(tasks=[task], workflow_id=uuid4())

        storage.post.assert_called_once()
        self.assertEqual(
            storage.get(key=storage.key(task=task)).storage, {"foo": "bar"}
        )

    def test_execute_commits_the_checkpoint(self):
        storage = StorageDefault()
        task = self.build_task(storage=storage)
        engine = TaskEngine(task=task, workflow_id=uuid4())

        with engine.start():
            engine.execute()

        self.assertEqual(
            storage.get(key=storage.key(task=task)).storage, {"foo": "bar"}
        )

    def test_failed_task_writes_no_checkpoint(self):
        storage = Mock(wraps=StorageDefault())
        task = self.build_task(storage=storage, step=action_step_with_error)

        Manager(tasks=[task], workflow_id=uuid4())

        storage.post.assert_not_called()
        self.assertEqual(task.status, TypeStatus.FAILED)

    def test_storage_failure_fails_the_task(self):
        task = self.build_task(storage=FailingStorage())

        Manager(tasks=[task], workflow_id=uuid4())

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertEqual(task.errors[-1].exception, "ConnectionError")
        self.assertIsNone(task.current_context.storage)

    def test_storage_failure_does_not_run_the_step_again(self):
        task = self.build_task(
            storage=FailingStorage(), step=action_step_counted
        )

        Manager(tasks=[task], workflow_id=uuid4())

        self.assertEqual(len(CALLS), 1)
        self.assertEqual(task.retry_count, 0)

    def fail_after_checkpoint(self, storage, **kwargs):
        workflow_id = uuid4()
        task = self.build_task(storage=storage, step=action_step_with_error)
        task.workflow_id = workflow_id
        key = storage.key(task=task)
        storage.post(key=key, context=Context(storage="stale"))

        Manager(tasks=[task], workflow_id=workflow_id, **kwargs)

        return task, storage.get(key=key).storage

    def test_failed_task_removes_the_checkpoint_of_an_earlier_run(self):
        task, saved = self.fail_after_checkpoint(storage=StorageDefault())

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertIsNone(saved)

    def test_failed_worker_removes_the_checkpoint_of_the_parent(self):
        for mode in ("parallel", "sequential_group"):
            with self.subTest(mode=mode):
                task, saved = self.fail_after_checkpoint(
                    storage=StorageDefault(), mode=mode
                )

                self.assertEqual(task.status, TypeStatus.FAILED)
                self.assertIsNone(saved)

    def test_storage_without_delete_receives_an_empty_context(self):
        task, saved = self.fail_after_checkpoint(
            storage=StorageWithoutDelete()
        )

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertIsNone(saved)

    def test_failing_delete_keeps_the_task_error(self):
        task, _ = self.fail_after_checkpoint(
            storage=StorageWithFailingDelete()
        )

        self.assertEqual(task.status, TypeStatus.FAILED)
        self.assertNotIn(
            "ConnectionError", [error.exception for error in task.errors]
        )

    def test_failed_task_does_not_pass_a_stale_checkpoint_forward(self):
        received = []

        @action
        def action_step_receiver(previous_context):
            received.append(previous_context.storage)

        storage = StorageDefault()
        first = self.build_task(storage=storage, step=action_step_with_error)
        second = self.build_task(
            storage=storage,
            step=action_step_receiver,
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAW",
        )
        workflow_id = uuid4()
        first.workflow_id = workflow_id
        storage.post(
            key=storage.key(task=first), context=Context(storage="stale")
        )

        Manager(
            tasks=[first, second], workflow_id=workflow_id, keep_going=True
        )

        self.assertEqual(received, [None])


class TestCheckpointCommitFile(unittest.TestCase):
    def setUp(self):
        self.path = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.path)
        self.workflow_id = uuid4()

    def build_tasks(self):
        config = Config()
        config.storage = StorageFile(path=self.path)

        return [
            Task(
                task_id=TASK_ID,
                step=action_step,
                workflow_id=self.workflow_id,
                config=config,
            )
        ]

    def run_tasks(self, **kwargs):
        tasks = self.build_tasks()

        Manager(tasks=tasks, workflow_id=self.workflow_id, **kwargs)

        return tasks[0]

    def assert_single_checkpoint(self, task):
        storage = task.config.storage

        self.assertEqual(
            storage.get(key=storage.key(task=task)).storage, {"foo": "bar"}
        )

    def test_parallel_writes_the_checkpoint_once(self):
        task = self.run_tasks(mode="parallel")

        self.assert_single_checkpoint(task)

    def test_resume_does_not_write_the_checkpoint_again(self):
        self.run_tasks()

        task = self.run_tasks(resume=True)

        self.assert_single_checkpoint(task)


@pytest.mark.parametrize("mode", ["parallel", "sequential_group"])
class TestCheckpointCommitProcess:
    def run_tasks(self, mode, storage):
        config = Config()
        config.storage = storage
        workflow_id = uuid4()
        tasks = [
            Task(
                task_id=task_id,
                step=step,
                workflow_id=workflow_id,
                config=config,
                group_name=task_id,
            )
            for task_id, step in (
                (TASK_ID, action_step),
                (OTHER_TASK_ID, action_step_with_error),
            )
        ]

        Manager(
            tasks=tasks,
            workflow_id=workflow_id,
            mode=mode,
            keep_going=True,
        )

        return [storage.get(key=storage.key(task=task)) for task in tasks]

    def test_parent_reads_the_results_from_memory(self, mode):
        succeeded, failed = self.run_tasks(mode=mode, storage=StorageDefault())

        assert succeeded.storage == {"foo": "bar"}
        assert failed.storage is None

    def test_parent_does_not_write_a_shared_storage(self, mode):
        succeeded, failed = self.run_tasks(mode=mode, storage=SharedStorage())

        assert succeeded.storage is None
        assert failed.storage is None
