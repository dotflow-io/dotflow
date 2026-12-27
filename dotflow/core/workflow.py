"""Workflow module"""

from __future__ import annotations

import os
import pickle
import sys
import threading
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import datetime
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess
from multiprocessing.reduction import ForkingPickler
from pickle import PicklingError
from uuid import UUID, uuid4

from dotflow.abc.flow import Flow
from dotflow.core.concurrency import validate_limit
from dotflow.core.context import Context
from dotflow.core.engine import TaskEngine, discard_checkpoint
from dotflow.core.exception import (
    ExecutionModeNotExist,
    InputChangedError,
    InvalidChainGroups,
    InvalidOnInputChange,
    TaskNotPicklable,
)
from dotflow.core.fingerprint import (
    fingerprint_of,
    read_fingerprint,
    write_fingerprint,
)
from dotflow.core.start_method import dump_work, resolve_context
from dotflow.core.task import Task, TaskError
from dotflow.core.types import VALID_POLICIES, TypeExecution, TypeStatus
from dotflow.core.types.workflow import WorkflowStatus
from dotflow.logging import logger
from dotflow.utils import basic_callback

READY = "ready"
WINDOWS_WAIT_LIMIT = 60
WINDOWS_WAIT_INTERVAL = 0.05


def grouper(tasks: list[Task]) -> dict[str, list[Task]]:
    """Grouper"""
    groups = {}
    for task in tasks:
        if not groups.get(task.group_name):
            groups[task.group_name] = []
        groups[task.group_name].append(task)

    return groups


def _run_worker(connection: Connection, work: tuple | None) -> None:
    """Runs in the worker process, which reads its work from the parent."""
    if work is None:
        connection.send(READY)
        work = pickle.loads(connection.recv_bytes())

    run, target, args = work
    run(connection, target, args)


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

        chain_groups (bool):
            If True, groups run one after another, in the order in which they
            were added, and the last context of a group is the previous
            context of the next one. By default groups are independent.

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
        chain_groups: bool = False,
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

        if chain_groups and mode == TypeExecution.PARALLEL:
            raise InvalidChainGroups(mode=mode)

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

        if chain_groups:
            tasks = [task for group in groups.values() for task in group]
            groups = {"default": tasks}

            if mode != TypeExecution.BACKGROUND:
                execution = self.sequential

        try:
            self.tasks = execution(
                tasks=tasks,
                workflow_id=self.workflow_id,
                ignore=keep_going,
                groups=groups,
                resume=resume,
                mp_context=getattr(self.config, "mp_context", None),
            )
        except Exception:
            self._end_workflow(failed=True)
            raise

        if mode != TypeExecution.BACKGROUND:
            self._callback_workflow(tasks=self.tasks)
        else:

            def _background_cleanup():
                self.thread.join()
                self._callback_workflow(
                    tasks=self.tasks, failed=self._background.failed
                )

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

    def _end_workflow(self, failed: bool) -> None:
        duration = (datetime.now() - self.started).total_seconds()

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

    def _callback_workflow(self, tasks: list[Task], failed: bool = False):
        final_status = [task.status for task in tasks]
        failed = failed or TypeStatus.FAILED in final_status

        self._end_workflow(failed=failed)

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
        self._background = process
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

            previous_context = self._output_of(task=task)

            if not self.ignore and task.status == TypeStatus.FAILED:
                break


class ProcessFlow(Flow):
    """Base for the modes that run tasks in worker processes."""

    def _discard_failed(self, reports: dict) -> None:
        """Repeats the removal in the parent, for in-memory storages."""
        for task in self.tasks:
            report = reports.get(task.task_id)

            if report and report["status"] == TypeStatus.FAILED:
                discard_checkpoint(task=task)

    def __getstate__(self) -> dict:
        return {
            **self.__dict__,
            "tasks": [],
            "groups": {},
            "_processes": [],
            "_connections": {},
            "_payloads": {},
            "_context": None,
        }

    def setup_queue(self) -> None:
        self.queue = []
        self._processes = []
        self._connections = {}
        self._payloads = {}
        self._report_connection = None
        self._context = resolve_context(self.mp_context)

    def get_tasks(self) -> list[Task]:
        contexts = {}
        for report in self.queue:
            contexts.update(report)

        self._discard_failed(reports=contexts)

        for task in self.tasks:
            if task.task_id in contexts:
                task.current_context = contexts[task.task_id][
                    "current_context"
                ]
                task.duration = contexts[task.task_id]["duration"]
                task.errors = contexts[task.task_id]["errors"]
                task.retry_count = contexts[task.task_id]["retry_count"]
                task.status = contexts[task.task_id]["status"]
                self._keep_result(task=task)
            else:
                task.status = TypeStatus.FAILED
                task.errors = TaskError(
                    RuntimeError(
                        "Worker process terminated without reporting a result"
                    )
                )

        return self.tasks

    def _keep_result(self, task: Task) -> None:
        """Copies a worker result to a storage the parent does not share."""
        storage = task.config.storage

        if not storage.process_local or task.status == TypeStatus.FAILED:
            return

        storage.post(
            key=storage.key(task=task),
            context=task.current_context,
        )

    def _flow_callback(self, task: Task) -> None:
        report = {
            "current_context": task.current_context,
            "duration": task.duration,
            "errors": task.errors,
            "retry_count": task.retry_count,
            "status": task.status,
        }

        if self._report_connection is None:
            self.queue.append({task.task_id: report})
            return

        try:
            report["current_context"] = bytes(
                ForkingPickler.dumps(task.current_context)
            )
        except Exception as error:
            self._reject_output(report=report, error=error)

        self._report_connection.send({task.task_id: report})

    @staticmethod
    def _finish_task(task: Task, flow_callback: Callable) -> None:
        """Runs the task callback and reports the task even if it raises."""
        try:
            task.callback(task=task)
        except Exception as error:
            logger.error(
                "The callback of the task %s raised an error: %s",
                task.task_id,
                error,
                exc_info=True,
            )
        finally:
            flow_callback(task=task)

    def _load_outputs(self, reports: dict) -> dict:
        """Unpickles each output; one that fails only fails its own task."""
        for report in reports.values():
            if not isinstance(report["current_context"], bytes):
                continue

            try:
                report["current_context"] = ForkingPickler.loads(
                    report["current_context"]
                )
            except Exception as error:
                self._reject_output(report=report, error=error)

        return reports

    @staticmethod
    def _reject_output(report: dict, error: Exception) -> None:
        report["current_context"] = Context()
        report["errors"] = [*report["errors"], TaskError(error)]
        report["status"] = TypeStatus.FAILED

    def _run_workers(self, jobs: Iterable[tuple]) -> None:
        """Runs one process per job and reads the reports while they work."""
        pending = list(jobs)

        try:
            while pending or self._connections:
                self._start_workers(pending=pending)
                self._read_reports()
        except BaseException:
            for process in self._processes:
                process.terminate()

            raise

        for process in self._processes:
            process.join()

    def _start_workers(self, pending: list[tuple]) -> None:
        while pending:
            self._start_worker(*pending.pop(0))

    def _start_worker(self, target: Callable, *args) -> BaseProcess:
        work = (self._work, target, args)
        connection, worker_connection = self._context.Pipe()

        with worker_connection:
            try:
                payload = dump_work(context=self._context, work=work)
                process = self._context.Process(
                    target=_run_worker,
                    args=(worker_connection, None if payload else work),
                )
                process.start()
            except (AttributeError, PicklingError, TypeError) as error:
                connection.close()

                raise TaskNotPicklable(error=error) from error

        if payload:
            self._payloads[connection] = payload

        self._processes.append(process)
        self._connections[connection] = process

        return process

    def _work(self, connection: Connection, target: Callable, args) -> None:
        self._report_connection = connection
        target(*args)

    @staticmethod
    def _wait_any(items: list) -> None:
        """Blocks until one item is ready, within the Windows handle limit."""
        if sys.platform != "win32" or len(items) <= WINDOWS_WAIT_LIMIT:
            wait(items)
            return

        batches = [
            items[start : start + WINDOWS_WAIT_LIMIT]
            for start in range(0, len(items), WINDOWS_WAIT_LIMIT)
        ]

        while not any(
            wait(batch, timeout=WINDOWS_WAIT_INTERVAL) for batch in batches
        ):
            continue

    def _receive(self, connection: Connection) -> None:
        """Reads a report, or sends the work to a worker that is ready."""
        message = connection.recv()

        if connection in self._payloads:
            connection.send_bytes(self._payloads.pop(connection))
            return

        self.queue.append(self._load_outputs(message))

    def _read_reports(self) -> None:
        sentinels = [
            process.sentinel for process in self._connections.values()
        ]
        self._wait_any([*self._connections, *sentinels])

        for connection, process in list(self._connections.items()):
            ended = not process.is_alive()

            try:
                if connection.poll():
                    self._receive(connection)
                    continue
            except (EOFError, OSError):
                ended = True

            if ended:
                connection.close()
                del self._connections[connection]
                self._payloads.pop(connection, None)


class SequentialGroup(ProcessFlow):
    """Execute task groups sequentially using multiprocessing per group."""

    def run(self) -> None:
        self._run_workers(
            (self._run_group, group_tasks)
            for group_tasks in self.groups.values()
        )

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

            self._finish_task(task=task, flow_callback=self._flow_callback)

            previous_context = self._output_of(task=task)

            if not self.ignore and task.status == TypeStatus.FAILED:
                break


class Background(Flow):
    """Execute tasks sequentially in a background thread."""

    def setup_queue(self) -> None:
        self.queue = []
        self.error = None
        self._lock = threading.Lock()

    @property
    def failed(self) -> bool:
        """Tells if the thread died or a task did not complete."""
        return self.error is not None or any(
            task.status != TypeStatus.COMPLETED for task in self.tasks
        )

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

            previous_context = self._output_of(task=task)

            if not self.ignore and task.status == TypeStatus.FAILED:
                break

    def _run_thread(self) -> None:
        try:
            self._run_sequential()
        except BaseException as error:
            self.error = error
            self._fail_running_task(error=error)
            raise

    def _fail_running_task(self, error: BaseException) -> None:
        """Fails the task that was running when the thread died."""
        for task in self.tasks:
            if task.status not in (TypeStatus.IN_PROGRESS, TypeStatus.RETRY):
                continue

            task.errors = TaskError(error)
            task.current_context = None
            task.status = TypeStatus.FAILED
            discard_checkpoint(task=task)
            task.config.server.update_task(task=task)

    def run(self) -> None:
        self.thread = threading.Thread(target=self._run_thread, daemon=True)
        self.thread.start()


class Parallel(ProcessFlow):
    """Execute tasks in parallel using a bounded number of processes."""

    def __init__(
        self, *args, max_workers: int | None = None, **kwargs
    ) -> None:
        self.max_workers = max_workers
        super().__init__(*args, **kwargs)

    def __getstate__(self) -> dict:
        return {**super().__getstate__(), "queue": [], "_active": {}}

    def setup_queue(self) -> None:
        super().setup_queue()
        self._active = {}

    def _start_workers(self, pending: list[tuple]) -> None:
        limit = self.max_workers or os.cpu_count() or 1
        working = set(self._connections.values())

        for process in [item for item in self._active if item not in working]:
            process.join()
            del self._active[process]

        while len(self._active) < limit:
            job = self._next_job(pending=pending)

            if job is None:
                break

            _, task, *_ = job
            self._active[self._start_worker(*job)] = task.step

    def _next_job(self, pending: list[tuple]) -> tuple | None:
        running = Counter(self._active.values())

        for index, (_, task, *_) in enumerate(pending):
            step_limit = getattr(task.step, "max_concurrency", None)

            if step_limit is None or running[task.step] < step_limit:
                return pending.pop(index)

        return None

    @staticmethod
    def _run_task(task, workflow_id, previous_context, flow_callback):
        engine = TaskEngine(
            task=task,
            workflow_id=workflow_id,
            previous_context=previous_context,
        )

        with engine.start():
            engine.execute_with_retry()

        ProcessFlow._finish_task(task=task, flow_callback=flow_callback)

    def run(self) -> None:
        previous_context = Context(workflow_id=self.workflow_id)
        pending = [
            task
            for task in self.tasks
            if self._try_restore_checkpoint(task) is None
        ]

        self._run_workers(
            (
                self._run_task,
                task,
                self.workflow_id,
                previous_context,
                self._flow_callback,
            )
            for task in pending
        )
