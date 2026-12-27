"""Workflow module"""

from __future__ import annotations

import os
import sys
import threading
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from multiprocessing import get_context
from queue import Empty
from uuid import UUID, uuid4

from dotflow.abc.flow import Flow
from dotflow.core.concurrency import validate_limit
from dotflow.core.context import Context
from dotflow.core.engine import TaskEngine
from dotflow.core.exception import (
    ExecutionModeNotExist,
    InputChangedError,
    InvalidOnInputChange,
)
from dotflow.core.fingerprint import (
    fingerprint_of,
    read_fingerprint,
    write_fingerprint,
)
from dotflow.core.task import Task, TaskError
from dotflow.core.types import VALID_POLICIES, TypeExecution, TypeStatus
from dotflow.core.types.workflow import WorkflowStatus
from dotflow.utils import basic_callback

if sys.platform == "win32":
    _mp = get_context("spawn")
else:
    import multiprocessing

    if sys.platform == "darwin" and hasattr(
        multiprocessing, "set_forkserver_preload"
    ):
        os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")
    _mp = get_context("fork")


def grouper(tasks: list[Task]) -> dict[str, list[Task]]:
    """Grouper"""
    groups = {}
    for task in tasks:
        if not groups.get(task.group_name):
            groups[task.group_name] = []
        groups[task.group_name].append(task)

    return groups


class Manager:
    """
    Import:
        You can import the **Manager** class with:

            from dotflow.core.workflow import Manager

    Example:
        `class` dotflow.core.workflow.Manager

            workflow = Manager(
                tasks=[tasks],
                on_success=basic_callback,
                on_failure=basic_callback,
                keep_going=True
            )

    Args:
        tasks (List[Task]):
            A list containing objects of type Task.

        on_success (Callable):
            Success function to be executed after the completion of the entire
            workflow. It's essentially a callback for successful scenarios.

        on_failure (Callable):
            Failure function to be executed after the completion of the entire
            workflow. It's essentially a callback for error scenarios

        mode (TypeExecution):
            Parameter that defines the execution mode of the workflow. Currently,
            there are options to execute in **sequential**, **background**, or **parallel** mode.
            The sequential mode is used by default.


        keep_going (bool):
            A parameter that receives a boolean object with the purpose of continuing
            or not the execution of the workflow in case of an error during the
            execution of a task. If it is **true**, the execution will continue;
            if it is **False**, the workflow will stop.

        workflow_id (UUID): Workflow ID.

        max_workers (int):
            Maximum number of worker processes in **parallel** mode. Overrides
            **Config.max_concurrency**. Defaults to the number of CPUs.

        resume (bool):
            If True, checks for existing checkpoints before executing each task.
            Tasks with a checkpoint are skipped and their saved context is used.
            Requires a persistent storage provider and a fixed workflow_id.

    Attributes:
        on_success (Callable):

        on_failure (Callable):

        workflow_id (UUID):

        started (datetime):
    """

    def __init__(
        self,
        tasks: list[Task],
        on_success: Callable = basic_callback,
        on_failure: Callable = basic_callback,
        mode: TypeExecution = TypeExecution.SEQUENTIAL,
        keep_going: bool = False,
        workflow_id: UUID = None,
        resume: bool = False,
        on_input_change: str = "reuse",
        fingerprint: str | None = None,
        config=None,
        max_workers: int | None = None,
    ) -> None:
        self.tasks = tasks
        self.on_success = on_success
        self.on_failure = on_failure
        self.workflow_id = workflow_id or uuid4()
        self.started = datetime.now()
        self.config = config
        self.max_workers = validate_limit(
            name="max_workers", value=max_workers
        ) or getattr(config, "max_concurrency", None)

        if on_input_change not in VALID_POLICIES:
            raise InvalidOnInputChange(value=on_input_change)

        self.on_input_change = on_input_change
        self.fingerprint = fingerprint

        if resume and self.config:
            self._enforce_input_fingerprint(tasks=tasks)

        if self.config:
            self.config.tracer.start_workflow(
                workflow_id=self.workflow_id, mode=mode, tasks_count=len(tasks)
            )
            self.config.metrics.workflow_started(
                workflow_id=self.workflow_id, mode=mode
            )
            self.config.server.update_workflow(
                workflow=self.workflow_id,
                status=WorkflowStatus.IN_PROGRESS,
            )

        execution = None
        groups = grouper(tasks=tasks)

        VALID_MODES = {
            "sequential",
            "sequential_group",
            "background",
            "parallel",
        }
        if mode not in VALID_MODES:
            raise ExecutionModeNotExist()

        execution = getattr(self, mode)

        self.tasks = execution(
            tasks=tasks,
            workflow_id=self.workflow_id,
            ignore=keep_going,
            groups=groups,
            resume=resume,
        )

        if mode != TypeExecution.BACKGROUND:
            self._callback_workflow(tasks=self.tasks)
        else:

            def _background_cleanup():
                self.thread.join()
                self._callback_workflow(tasks=self.tasks)

            self.cleanup = threading.Thread(
                target=_background_cleanup, daemon=True
            )
            self.cleanup.start()

    def _enforce_input_fingerprint(self, tasks: list[Task]) -> None:
        storage = self.config.storage
        workflow_key = str(self.workflow_id)

        if self.fingerprint is not None:
            current_fp = self.fingerprint
        else:
            initial_payloads = [
                getattr(task.initial_context, "storage", None)
                for task in tasks
            ]
            current_fp = fingerprint_of(initial_payloads)

        stored_fp = read_fingerprint(storage=storage, workflow_id=workflow_key)

        if stored_fp is None:
            write_fingerprint(
                storage=storage,
                workflow_id=workflow_key,
                value=current_fp,
            )
            return

        if stored_fp == current_fp:
            return

        if self.on_input_change == "reuse":
            return

        if self.on_input_change == "raise":
            raise InputChangedError(workflow_id=workflow_key)

        storage.clear(workflow_id=workflow_key)
        write_fingerprint(
            storage=storage,
            workflow_id=workflow_key,
            value=current_fp,
        )

    def _callback_workflow(self, tasks: list[Task]):
        duration = (datetime.now() - self.started).total_seconds()
        final_status = [task.status for task in tasks]
        failed = TypeStatus.FAILED in final_status

        if self.config:
            self.config.tracer.end_workflow(
                workflow_id=self.workflow_id,
                duration=duration,
                failed=failed,
            )
            if failed:
                self.config.metrics.workflow_failed(self.workflow_id, duration)
            else:
                self.config.metrics.workflow_completed(
                    self.workflow_id, duration
                )

        if self.config:
            wf_status = (
                WorkflowStatus.FAILED if failed else WorkflowStatus.COMPLETED
            )
            self.config.server.update_workflow(
                workflow=self.workflow_id,
                status=wf_status,
            )

        if failed:
            self.on_failure(tasks=tasks)
        else:
            self.on_success(tasks=tasks)

    def sequential(self, **kwargs) -> list[Task]:
        """Run tasks sequentially. Auto-selects SequentialGroup when multiple groups exist."""
        if len(kwargs.get("groups", {})) > 1:
            process = SequentialGroup(**kwargs)
            return process.get_tasks()

        process = Sequential(**kwargs)
        return process.get_tasks()

    def sequential_group(self, **kwargs) -> list[Task]:
        """Run task groups sequentially, with tasks within each group also sequential."""
        process = SequentialGroup(**kwargs)
        return process.get_tasks()

    def background(self, **kwargs) -> list[Task]:
        """Run tasks in a background thread."""
        process = Background(**kwargs)
        self.thread = process.thread
        return process.get_tasks()

    def parallel(self, **kwargs) -> list[Task]:
        """Run task groups in parallel using multiprocessing."""
        process = Parallel(max_workers=self.max_workers, **kwargs)
        return process.get_tasks()


class Sequential(Flow):
    """Execute tasks one after another, passing context between them."""

    def setup_queue(self) -> None:
        self.queue = []

    def get_tasks(self) -> list[Task]:
        return self.queue

    def _flow_callback(self, task: Task) -> None:
        self.queue.append(task)

    def run(self) -> None:
        previous_context = Context(workflow_id=self.workflow_id)

        for task in self.tasks:
            restored = self._try_restore_checkpoint(task)
            if restored:
                previous_context = restored
                continue

            engine = TaskEngine(
                task=task,
                workflow_id=self.workflow_id,
                previous_context=previous_context,
            )

            with engine.start():
                engine.execute_with_retry()

            task.callback(task=task)
            self._flow_callback(task=task)

            previous_context = task.config.storage.get(
                key=task.config.storage.key(task=task)
            )

            if not self.ignore and task.status == TypeStatus.FAILED:
                break


class SequentialGroup(Flow):
    """Execute task groups sequentially using multiprocessing per group."""

    def setup_queue(self) -> None:
        self.queue = _mp.Queue()
        self._processes = []

    def get_tasks(self) -> list[Task]:
        contexts = {}
        while len(contexts) < len(self.tasks):
            try:
                contexts.update(self.queue.get(timeout=0.1))
            except Empty:
                if all(not p.is_alive() for p in self._processes):
                    break

        for task in self.tasks:
            if task.task_id in contexts:
                task.current_context = contexts[task.task_id][
                    "current_context"
                ]
                task.duration = contexts[task.task_id]["duration"]
                task.errors = contexts[task.task_id]["errors"]
                task.retry_count = contexts[task.task_id]["retry_count"]
                task.status = contexts[task.task_id]["status"]
            else:
                task.status = TypeStatus.FAILED
                task.errors = TaskError(
                    RuntimeError(
                        "Worker process terminated without reporting a result"
                    )
                )

        return self.tasks

    def _flow_callback(self, task: Task) -> None:
        current_task = {
            task.task_id: {
                "current_context": task.current_context,
                "duration": task.duration,
                "errors": task.errors,
                "retry_count": task.retry_count,
                "status": task.status,
            }
        }
        self.queue.put(current_task)

    def run(self) -> None:
        for _, group_tasks in self.groups.items():
            process = _mp.Process(target=self._run_group, args=(group_tasks,))
            process.start()
            self._processes.append(process)

        for process in self._processes:
            process.join()

    def _run_group(self, groups: list[Task]) -> None:
        previous_context = Context(workflow_id=self.workflow_id)

        for task in groups:
            restored = self._try_restore_checkpoint(task)
            if restored:
                previous_context = restored
                continue

            engine = TaskEngine(
                task=task,
                workflow_id=self.workflow_id,
                previous_context=previous_context,
            )

            with engine.start():
                engine.execute_with_retry()

            task.callback(task=task)
            self._flow_callback(task=task)

            previous_context = task.config.storage.get(
                key=task.config.storage.key(task=task)
            )

            if not self.ignore and task.status == TypeStatus.FAILED:
                break


class Background(Flow):
    """Execute tasks sequentially in a background thread."""

    def setup_queue(self) -> None:
        self.queue = []
        self._lock = threading.Lock()

    def get_tasks(self) -> list[Task]:
        return self.tasks

    def _flow_callback(self, task: Task) -> None:
        with self._lock:
            self.queue.append(task)

    def _run_sequential(self) -> None:
        previous_context = Context(workflow_id=self.workflow_id)

        for task in self.tasks:
            restored = self._try_restore_checkpoint(task)
            if restored:
                previous_context = restored
                continue

            engine = TaskEngine(
                task=task,
                workflow_id=self.workflow_id,
                previous_context=previous_context,
            )

            with engine.start():
                engine.execute_with_retry()

            task.callback(task=task)
            self._flow_callback(task=task)

            previous_context = task.config.storage.get(
                key=task.config.storage.key(task=task)
            )

            if not self.ignore and task.status == TypeStatus.FAILED:
                break

    def run(self) -> None:
        self.thread = threading.Thread(
            target=self._run_sequential, daemon=True
        )
        self.thread.start()


class Parallel(Flow):
    """Execute tasks in parallel using a bounded number of processes."""

    def __init__(
        self, *args, max_workers: int | None = None, **kwargs
    ) -> None:
        self.max_workers = max_workers
        super().__init__(*args, **kwargs)

    def setup_queue(self) -> None:
        self.queue = _mp.Queue()
        self._processes = []
        self._results = {}

    def get_tasks(self) -> list[Task]:
        contexts = dict(self._results)
        while len(contexts) < len(self.tasks):
            try:
                contexts.update(self.queue.get(timeout=0.1))
            except Empty:
                if all(not p.is_alive() for p in self._processes):
                    break

        for task in self.tasks:
            if task.task_id in contexts:
                task.current_context = contexts[task.task_id][
                    "current_context"
                ]
                task.duration = contexts[task.task_id]["duration"]
                task.errors = contexts[task.task_id]["errors"]
                task.retry_count = contexts[task.task_id]["retry_count"]
                task.status = contexts[task.task_id]["status"]
            else:
                task.status = TypeStatus.FAILED
                task.errors = TaskError(
                    RuntimeError(
                        "Worker process terminated without reporting a result"
                    )
                )

        return self.tasks

    def _flow_callback(self, task: Task) -> None:
        current_task = {
            task.task_id: {
                "current_context": task.current_context,
                "duration": task.duration,
                "errors": task.errors,
                "retry_count": task.retry_count,
                "status": task.status,
            }
        }
        self.queue.put(current_task)

    @staticmethod
    def _run_task(task, workflow_id, previous_context, flow_callback):
        engine = TaskEngine(
            task=task,
            workflow_id=workflow_id,
            previous_context=previous_context,
        )

        with engine.start():
            engine.execute_with_retry()

        task.callback(task=task)
        flow_callback(task=task)

    def run(self) -> None:
        previous_context = Context(workflow_id=self.workflow_id)
        limit = self.max_workers or os.cpu_count() or 1
        pending = list(self.tasks)
        active = {}
        results = {}

        while pending or active:
            while len(active) < limit:
                task = self._next_task(pending=pending, active=active)

                if task is None:
                    break

                process = _mp.Process(
                    target=self._run_task,
                    args=(
                        task,
                        self.workflow_id,
                        previous_context,
                        self._flow_callback,
                    ),
                )
                process.start()
                self._processes.append(process)
                active[process] = task.step

            with suppress(Empty):
                results.update(self.queue.get(timeout=0.01))

            for process in [item for item in active if not item.is_alive()]:
                process.join()
                del active[process]

        self._results = results

    @staticmethod
    def _next_task(pending: list[Task], active: dict) -> Task | None:
        running = Counter(active.values())

        for index, task in enumerate(pending):
            step_limit = getattr(task.step, "max_concurrency", None)

            if step_limit is None or running[task.step] < step_limit:
                return pending.pop(index)

        return None
