"""Start method of the worker processes"""

from __future__ import annotations

import os
import sys
from contextlib import suppress
from multiprocessing import get_all_start_methods, get_context
from multiprocessing.context import BaseContext
from multiprocessing.reduction import ForkingPickler
from typing import Any

from dotflow.core.exception import InvalidStartMethod

DEFAULT_START_METHOD = "spawn"


def resolve_context(name: str | None = None) -> BaseContext:
    """Multiprocessing context from the config, the environment or spawn."""
    if name is None:
        name = os.environ.get("DOTFLOW_MP_CONTEXT") or DEFAULT_START_METHOD

    allowed = get_all_start_methods()

    if name not in allowed:
        raise InvalidStartMethod(value=name, allowed=allowed)

    if name == "fork" and sys.platform == "darwin":
        os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")

    return get_context(name)


def check_picklable(value: Any) -> None:
    """Raises before Windows creates a process that cannot get its task."""
    if sys.platform != "win32":
        return

    with suppress(RuntimeError):
        ForkingPickler.dumps(value)
