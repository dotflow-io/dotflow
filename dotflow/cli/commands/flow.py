"""Command flow module"""

from dotflow.cli.command import Command
from dotflow.core.dotflow import DotFlow
from dotflow.core.exception import InvalidFlowTarget, InvalidWorkflowFactory
from dotflow.core.module import Module
from dotflow.core.task import Task, TaskBuilder
from dotflow.utils.visualizer import visualize


class FlowCommand(Command):
    def setup(self):
        if getattr(self.params, "workflow", None):
            tasks = self._tasks_from_factory(self.params.workflow)
        else:
            tasks = self._extract_tasks(self.params.step)

        visualize(tasks=tasks, mode=self.params.mode, fmt=self.params.format)

    @staticmethod
    def _tasks_from_factory(path: str) -> list:
        factory = Module(path)

        if not callable(factory):
            raise InvalidWorkflowFactory(factory=path)

        workflow = factory()

        if not isinstance(workflow, DotFlow):
            raise InvalidWorkflowFactory(factory=path)

        return list(workflow.task.queue)

    @staticmethod
    def _extract_tasks(path: str) -> list:
        """Return the tasks of a DotFlow, a TaskBuilder or a list of tasks."""
        target = Module(path)

        if isinstance(target, DotFlow):
            return list(target.task.queue)

        if isinstance(target, TaskBuilder):
            return list(target.queue)

        if isinstance(target, list) and all(
            isinstance(item, Task) for item in target
        ):
            return target

        raise InvalidFlowTarget(target=path)
