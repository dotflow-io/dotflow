import time
from types import SimpleNamespace

from dotflow import action
from dotflow.cli.commands.start import StartCommand
from dotflow.utils.basic_functions import basic_callback

FINISHED = []


@action
def slow_step():
    time.sleep(0.2)


def record(*args, **kwargs):
    FINISHED.append(True)


def test_background_waits_for_tasks_without_a_shell():
    cmd = StartCommand.__new__(StartCommand)
    cmd.params = SimpleNamespace(
        step=slow_step,
        workflow=None,
        callback=record,
        initial_context=None,
        storage=None,
        mode="background",
        resume=False,
    )

    cmd.setup()

    assert FINISHED
