"""Tests for the flow command."""

import argparse
import unittest
from argparse import Namespace
from unittest.mock import patch

from dotflow import DotFlow, action
from dotflow.cli.commands.flow import FlowCommand
from dotflow.cli.setup import Command
from dotflow.core.exception import InvalidFlowTarget, InvalidWorkflowFactory


@action
def step():
    pass


def factory():
    workflow = DotFlow()
    workflow.task.add(step)

    return workflow


instance = factory()
builder = instance.task
task_list = list(instance.task.queue)
function_list = [step]


def _params(**kwargs):
    defaults = {
        "step": None,
        "workflow": None,
        "mode": "sequential",
        "format": "terminal",
    }

    return Namespace(**{**defaults, **kwargs})


@patch("dotflow.cli.commands.flow.visualize")
class TestFlowCommand(unittest.TestCase):
    def test_step_accepts_instance_builder_and_list(self, visualize):
        for name in ("instance", "builder", "task_list"):
            FlowCommand(arguments=_params(step=f"{__name__}.{name}"))

            tasks = visualize.call_args.kwargs["tasks"]
            self.assertEqual(len(tasks), 1)

    def test_workflow_accepts_a_factory(self, visualize):
        FlowCommand(arguments=_params(workflow=f"{__name__}.factory"))

        self.assertEqual(len(visualize.call_args.kwargs["tasks"]), 1)

    def test_step_rejects_unrecognized_objects(self, visualize):
        for name in ("factory", "step", "function_list"):
            with self.assertRaises(InvalidFlowTarget):
                FlowCommand(arguments=_params(step=f"{__name__}.{name}"))

        visualize.assert_not_called()

    def test_workflow_rejects_a_non_factory(self, visualize):
        with self.assertRaises(InvalidWorkflowFactory):
            FlowCommand(arguments=_params(workflow=f"{__name__}.instance"))

        visualize.assert_not_called()


class TestFlowParser(unittest.TestCase):
    def _parse(self, *argv):
        parser = argparse.ArgumentParser()

        with patch.object(Command, "command"):
            Command(parser=parser)

        return parser.parse_args(["flow", *argv])

    def test_defaults(self):
        arguments = self._parse("-s", "module.flow")

        self.assertEqual(arguments.mode, "sequential")
        self.assertEqual(arguments.format, "terminal")
        self.assertIs(arguments.exec, FlowCommand)

    def test_step_and_workflow_are_exclusive(self):
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            self._parse("-s", "a.b", "-w", "c.d")
