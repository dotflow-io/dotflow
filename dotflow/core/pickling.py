"""Pickling module"""

from __future__ import annotations

import sys
from collections.abc import Callable
from importlib import import_module
from types import FunctionType
from typing import Any

from dotflow.core.action import Action
from dotflow.core.exception import CallableNotImportable


class Rebuildable:
    """Pickled as its constructor arguments, so each process builds its own."""

    def __new__(cls, *args, **kwargs):
        instance = super().__new__(cls)
        instance._init_args = (args, kwargs)

        return instance

    def __reduce__(self):
        args, kwargs = self._init_args

        return _rebuild, (type(self), args, kwargs)


class CallableReference:
    """Import path of a step or callback, resolved in the worker process."""

    def __init__(
        self,
        module: str,
        name: str,
        options: dict[str, Any] | None = None,
    ) -> None:
        self.module = module
        self.name = name
        self.options = options

    @classmethod
    def of(cls, value: Callable) -> Any:
        """Reference for functions and actions; other objects are returned."""
        is_action = getattr(value, "__module__", None) == Action.__module__

        if not is_action and not isinstance(value, FunctionType):
            return value

        func = value.func if is_action else value
        module = getattr(func, "__module__", None)
        name = getattr(func, "__qualname__", None)
        found = _find(module, name)

        if module == "__main__" and not _has_main_file():
            raise CallableNotImportable(name=f"{module}.{name}")

        if found is value:
            return cls(module=module, name=name)

        if found is not None and found is func:
            return cls(
                module=module,
                name=name,
                options={
                    option: getattr(value, option) for option in Action.OPTIONS
                },
            )

        raise CallableNotImportable(name=f"{module}.{name}")

    def resolve(self) -> Callable:
        found = _find(self.module, self.name)

        if found is None:
            raise CallableNotImportable(name=f"{self.module}.{self.name}")

        if self.options is None:
            return found

        return Action(**self.options)(found)


def _rebuild(cls: type, args: tuple, kwargs: dict) -> Any:
    return cls(*args, **kwargs)


def _has_main_file() -> bool:
    return hasattr(sys.modules["__main__"], "__file__")


def _find(module: str | None, name: str | None) -> Any:
    try:
        found = import_module(module)

        for part in name.split("."):
            found = getattr(found, part)
    except (AttributeError, ImportError, TypeError):
        return None

    return found
