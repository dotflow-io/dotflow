from types import SimpleNamespace

import pytest

from dotflow.cli.commands.schedule import ScheduleCommand
from dotflow.cli.commands.start import StartCommand
from dotflow.cli.commands.storage import StorageResolver
from dotflow.providers import StorageDefault

PARAMS = SimpleNamespace(
    storage="default", path=".output", cron="0 6 * * *", overlap="skip"
)


@pytest.mark.parametrize("command", [StartCommand, ScheduleCommand])
def test_command_builds_default_storage(command):
    cmd = command.__new__(command)
    cmd.params = PARAMS

    if command is ScheduleCommand:
        pytest.importorskip("croniter")

    workflow = cmd._new_workflow()

    assert isinstance(workflow.task.config.storage, StorageDefault)


def test_resolver_builds_default_storage():
    assert isinstance(StorageResolver(PARAMS).resolve(), StorageDefault)
