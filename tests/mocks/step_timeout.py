"""Mock steps for the timeout modes"""

import os
import signal
from multiprocessing import current_process, parent_process
from pathlib import Path
from threading import Lock
from time import monotonic, sleep

from dotflow.core.action import Action as action


class CustomError(Exception):
    def __init__(self, code: int, reason: str) -> None:
        super().__init__(f"{code}: {reason}")


def _tick_forever(path: str) -> None:
    while True:
        with Path(path).open("a", encoding="utf-8") as file:
            file.write(".")

        sleep(0.05)


@action(timeout=5, timeout_mode="process")
def step_ticks_forever(initial_context):
    _tick_forever(initial_context.storage)


@action(timeout=5, timeout_mode="process")
def step_ignores_sigterm(initial_context):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    _tick_forever(initial_context.storage)


@action(timeout=120, timeout_mode="process")
def step_outlives_its_worker():
    os.kill(parent_process().pid, signal.SIGTERM)
    deadline = monotonic() + 40

    while monotonic() < deadline:
        sleep(0.05)


@action(timeout=60, timeout_mode="process")
def step_returns_pid(initial_context, previous_context):
    return {
        "pid": os.getpid(),
        "process": type(current_process()).__name__,
        "initial": initial_context.storage,
        "previous": previous_context.storage,
    }


@action(timeout=60, timeout_mode="process")
def step_returns_large_output():
    return "x" * 5_000_000


@action(timeout=60, timeout_mode="process", retry=2, retry_delay=0)
def step_raises_value_error():
    raise ValueError("broken input")


@action(timeout=60, timeout_mode="process")
def step_raises_custom_error():
    raise CustomError(42, "custom")


@action(timeout=60, timeout_mode="process")
def step_returns_lock():
    return {"lock": Lock()}


@action(timeout=60, timeout_mode="process")
def step_exits():
    os._exit(7)


@action(timeout=60, timeout_mode="process")
class StepClass:
    @action
    def first(self):
        return {"pid": os.getpid()}
