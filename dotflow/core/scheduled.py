"""Scheduled runs of a workflow"""

from __future__ import annotations

import threading
from contextlib import suppress
from copy import copy
from datetime import datetime
from uuid import uuid4

from ulid import ULID

from dotflow.core.engine import discard_checkpoint
from dotflow.core.fingerprint import fp_key
from dotflow.core.task import Task, TaskBuilder
from dotflow.core.types.execution import TypeExecution
from dotflow.core.types.status import TypeStatus
from dotflow.core.workflow import Manager

RUN_STATE = (
    "_status",
    "_errors",
    "_duration",
    "_current_context",
    "_previous_context",
    "retry_count",
    "started_at",
    "finished_at",
)


class ScheduledRunner:
    """Turns each scheduler tick into an independent run of a DotFlow.

    Every run works on its own copy of the tasks. With ``resume=True``, a run
    that did not complete leaves its identifiers to a later tick, which
    continues from its checkpoints.
    """

    def __init__(self, workflow) -> None:
        self.workflow = workflow
        self._lock = threading.Lock()
        self._unfinished: list[tuple] = []
        self._first = True

    def __getstate__(self) -> dict:
        return {
            name: value
            for name, value in self.__dict__.items()
            if name != "_lock"
        }

    def __setstate__(self, state: dict) -> None:
        self.__dict__.update(state)
        self._lock = threading.Lock()

    def __call__(self, **kwargs) -> Manager:
        mode = kwargs.get("mode")
        resume = kwargs.get("resume", False) and mode != TypeExecution.PARALLEL
        identity = self._claim(resume=resume)
        run = self._build(identity=identity)

        try:
            return self._execute(run=run, **kwargs)
        finally:
            self._settle(run=run, resume=resume)

    def _claim(self, resume: bool) -> tuple:
        with self._lock:
            first, self._first = self._first, False

            if resume and self._unfinished:
                return self._unfinished.pop(0)

        declared = self.workflow.task.queue
        unused = self.workflow._manager is None
        pending = resume and any(
            task.status != TypeStatus.COMPLETED for task in declared
        )

        if first and (unused or pending):
            ids = {task.task_id: task.task_id for task in declared}
            return self.workflow.workflow_id, ids

        if self.workflow._externally_provided_id:
            return self.workflow.workflow_id, {}

        return uuid4(), {}

    def _build(self, identity: tuple):
        workflow_id, ids = identity
        config = self.workflow._config

        run = copy(self.workflow)
        run.workflow_id = workflow_id
        run.task = TaskBuilder(
            config=config,
            workflow_id=workflow_id,
            workflow_name=self.workflow.name,
        )

        is_new = workflow_id != self.workflow.workflow_id

        if is_new and not ids:
            config.server.create_workflow(workflow=run)

        for declared in self.workflow.task.queue:
            task_id = ids.get(declared.task_id) or str(ULID())
            task = self._copy_task(
                declared=declared, task_id=task_id, workflow_id=workflow_id
            )
            run.task.queue.append(task)

            if declared.task_id not in ids:
                config.server.create_task(task=task)

        return run

    @staticmethod
    def _copy_task(declared: Task, task_id: str, workflow_id) -> Task:
        task = Task.__new__(Task)
        task.__dict__.update(declared.__dict__)
        task.__dict__.update(dict.fromkeys(RUN_STATE))
        task.__dict__.update(
            task_id=task_id,
            workflow_id=workflow_id,
            retry_count=0,
            created_at=datetime.now(),
        )

        return task

    def _execute(self, run, **kwargs) -> Manager:
        manager = Manager(
            tasks=run.task.queue,
            workflow_id=run.workflow_id,
            config=run._config,
            **kwargs,
        )

        if kwargs.get("mode") == TypeExecution.BACKGROUND:
            manager.thread.join()
            manager.cleanup.join()

        return manager

    def _settle(self, run, resume: bool) -> None:
        tasks = run.task.queue
        self._mirror(tasks=tasks)
        completed = all(task.status == TypeStatus.COMPLETED for task in tasks)

        if completed or not resume:
            self._release(run=run)
            return

        declared = self.workflow.task.queue
        ids = {
            origin.task_id: task.task_id
            for origin, task in zip(declared, tasks)
        }

        with self._lock:
            self._unfinished.append((run.workflow_id, ids))

    def _mirror(self, tasks: list[Task]) -> None:
        with self._lock:
            for declared, task in zip(self.workflow.task.queue, tasks):
                for name in RUN_STATE:
                    declared.__dict__[name] = task.__dict__.get(name)

    def _release(self, run) -> None:
        """Frees what an in-memory storage holds for a run nobody resumes."""
        for task in run.task.queue:
            if task.config.storage.process_local:
                discard_checkpoint(task=task)

        storage = run._config.storage

        if storage.process_local and not self.workflow._externally_provided_id:
            with suppress(NotImplementedError):
                storage.delete(key=fp_key(run.workflow_id))
