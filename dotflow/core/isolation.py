"""Isolation module"""

from __future__ import annotations

import os
import pickle
import signal
from collections.abc import Callable
from contextlib import suppress
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess, parent_process
from threading import Thread
from typing import Any

from dotflow.core.exception import (
    RemoteTraceback,
    ResultNotPicklable,
    StepProcessTerminated,
)
from dotflow.core.start_method import resolve_context
from dotflow.logging import logger
from dotflow.utils import traceback_error

STOP_GRACE_SECONDS = 5


def run_in_process(
    function: Callable[[], Any],
    seconds: float,
    mp_context: str | None = None,
    on_deadline: Callable[[], None] | None = None,
) -> Any:
    """Runs the function in a new process and stops it at the deadline."""
    context = resolve_context(mp_context)
    reader, writer = context.Pipe(duplex=False)

    with reader:
        with writer:
            process = context.Process(target=_worker, args=(writer, function))

            try:
                process.start()
            except AssertionError as error:
                raise RuntimeError(str(error)) from error

        try:
            if not wait([reader, process.sentinel], timeout=seconds):
                if on_deadline:
                    on_deadline()

                raise TimeoutError(
                    f"Task exceeded the timeout of {seconds}s; "
                    "its process is being stopped"
                )

            result, error, trace = _receive(reader, process)
            process.join(STOP_GRACE_SECONDS)
        finally:
            _stop(process)

    if error is not None:
        raise error from RemoteTraceback(trace)

    return result


def _receive(reader: Connection, process: BaseProcess) -> tuple:
    payload = None

    with suppress(EOFError, OSError):
        if reader.poll():
            payload = reader.recv_bytes()

    if payload is None:
        process.join(STOP_GRACE_SECONDS)

        raise StepProcessTerminated(exit_code=process.exitcode)

    return pickle.loads(payload)


def _stop(process: BaseProcess) -> None:
    for stop in (process.terminate, process.kill):
        if not process.is_alive():
            return

        stop()
        process.join(STOP_GRACE_SECONDS)

    if process.is_alive():
        logger.warning("Step process %s did not stop", process.pid)


def _exit_with_parent() -> None:
    parent_process().join()
    os._exit(1)


def _worker(writer: Connection, function: Callable[[], Any]) -> None:
    """Runs the function and ends early if the parent process dies."""
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    Thread(target=_exit_with_parent, daemon=True).start()

    try:
        payload = _dump_result(function())
    except Exception as error:
        payload = _dump_error(error)

    writer.send_bytes(payload)
    writer.close()


def _dump_result(result: Any) -> bytes:
    try:
        return pickle.dumps((result, None, ""))
    except Exception as error:
        raise ResultNotPicklable(reason=str(error)) from error


def _dump_error(error: Exception) -> bytes:
    trace = traceback_error(error=error)

    with suppress(Exception):
        payload = pickle.dumps((None, error, trace))
        _, restored, _ = pickle.loads(payload)

        if str(restored) == str(error):
            return payload

    fallback = RuntimeError(f"{type(error).__name__}: {error}")

    return pickle.dumps((None, fallback, trace))
