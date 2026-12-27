"""Test StorageFile"""

import unittest
from json import dumps, loads
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from dotflow.core.context import Context
from dotflow.core.task import Task
from dotflow.providers.storage_file import StorageFile
from tests.mocks import action_step


class TestStorageFile(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.file_name = "file.json"

    def test_storage_file_instance(self):
        storage = StorageFile(path=self.path)

        self.assertTrue(storage.path.exists())

    def test_post(self):
        expected_value = {"foo": "bar"}

        storage = StorageFile(path=self.path)
        storage.post(
            key=self.file_name, context=Context(storage=expected_value)
        )

        self.assertTrue(storage.path.joinpath(self.file_name).exists())

        with open(file=self.path.joinpath("tasks", self.file_name)) as file:
            result = loads(file.read())

            self.assertEqual(loads(result[0]), expected_value)

    def test_post_many(self):
        expected_value_one = {"foo": True}
        expected_value_two = {"foo": False}

        input_value = Context(
            storage=[
                Context(storage=expected_value_one),
                Context(storage=expected_value_two),
            ]
        )

        storage = StorageFile(path=self.path)
        storage.post(key=self.file_name, context=input_value)

        self.assertTrue(storage.path.joinpath(self.file_name).exists())

        with open(file=self.path.joinpath("tasks", self.file_name)) as file:
            result = loads(file.read())

            self.assertEqual(loads(result[0]), expected_value_one)
            self.assertEqual(loads(result[1]), expected_value_two)

    def test_post_with_existing_file(self):
        expected_value_one = {"foo": "bar"}
        expected_value_two = True

        self.path.joinpath("tasks").mkdir()

        with open(
            file=self.path.joinpath("tasks", self.file_name), mode="w"
        ) as file:
            file.write(dumps([dumps(expected_value_one)]))

        storage = StorageFile(path=self.path)
        storage.post(
            key=self.file_name, context=Context(storage=expected_value_two)
        )

        self.assertTrue(storage.path.joinpath(self.file_name).exists())

        with open(file=self.path.joinpath("tasks", self.file_name)) as file:
            result = loads(file.read())

            self.assertEqual(loads(result[0]), expected_value_one)
            self.assertEqual(loads(result[1]), expected_value_two)

    def test_get(self):
        expected_value = [{"foo": "bar"}]
        self.path.joinpath("tasks").mkdir()

        with open(
            file=self.path.joinpath("tasks", self.file_name), mode="w"
        ) as file:
            file.write(dumps(expected_value))

        storage = StorageFile(path=self.path)
        result = storage.get(key=self.file_name)

        self.assertIsInstance(result, Context)
        self.assertEqual(result.storage, expected_value[0])

    def test_get_many(self):
        expected_value_one = {"foo": "bar"}
        expected_value_two = True

        self.path.joinpath("tasks").mkdir()

        with open(
            file=self.path.joinpath("tasks", self.file_name), mode="w"
        ) as file:
            file.write(dumps([expected_value_one, expected_value_two]))

        storage = StorageFile(path=self.path)
        result = storage.get(key=self.file_name)

        self.assertIsInstance(result, Context)
        self.assertEqual(result.storage[0].storage, expected_value_one)
        self.assertEqual(result.storage[1].storage, expected_value_two)

    def test_post_with_corrupted_file(self):
        self.path.joinpath("tasks").mkdir()

        with open(
            file=self.path.joinpath("tasks", self.file_name), mode="w"
        ) as file:
            file.write("not valid json {{{")

        storage = StorageFile(path=self.path)
        storage.post(
            key=self.file_name, context=Context(storage={"new": "data"})
        )

        result = storage.get(key=self.file_name)
        self.assertEqual(result.storage, {"new": "data"})

    def test_get_with_corrupted_file(self):
        self.path.joinpath("tasks").mkdir()

        with open(
            file=self.path.joinpath("tasks", self.file_name), mode="w"
        ) as file:
            file.write("corrupted content")

        storage = StorageFile(path=self.path)
        result = storage.get(key=self.file_name)

        self.assertIsInstance(result, Context)
        self.assertIsNone(result.storage)

    def test_get_missing_file(self):
        storage = StorageFile(path=self.path)
        result = storage.get(key="nonexistent.json")

        self.assertIsInstance(result, Context)
        self.assertIsNone(result.storage)

    def test_key(self):
        workflow_id = uuid4()

        task = Task(
            task_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
            workflow_id=workflow_id,
            step=action_step,
        )

        storage = StorageFile(path=self.path)
        result = storage.key(task=task)

        self.assertEqual(
            result, f"{workflow_id}-01ARZ3NDEKTSV4RRFFQ69G5FAV.json"
        )

    def test_clear_removes_only_matching_workflow(self):
        storage = StorageFile(path=self.path)

        storage.post(key="wf-A-task-1.json", context=Context(storage="a"))
        storage.post(key="wf-A-task-2.json", context=Context(storage="b"))
        storage.post(key="wf-B-task-1.json", context=Context(storage="c"))

        storage.clear(workflow_id="wf-A")

        self.assertFalse(storage.path.joinpath("wf-A-task-1.json").exists())
        self.assertFalse(storage.path.joinpath("wf-A-task-2.json").exists())
        self.assertTrue(storage.path.joinpath("wf-B-task-1.json").exists())

    def test_post_plain_list(self):
        storage = StorageFile(path=self.path)
        storage.post(key=self.file_name, context=Context(storage=[1, 2, 3]))

        result = storage.get(key=self.file_name)

        self.assertEqual(result.storage, [1, 2, 3])

    def test_post_list_mixing_context_and_values(self):
        storage = StorageFile(path=self.path)
        value = [Context(storage="a"), 2]

        storage.post(key=self.file_name, context=Context(storage=value))
        result = storage.get(key=self.file_name)

        self.assertEqual(result.storage, ["a", 2])
