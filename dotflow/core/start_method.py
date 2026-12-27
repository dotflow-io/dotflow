"""Start method of the worker processes"""

from __future__ import annotations

import os
import sys
from multiprocessing import get_context
from multiprocessing.context import BaseContext

DEFAULT_START_METHOD = "spawn" if sys.platform == "win32" else "fork"


def resolve_context(name: str | None = None) -> BaseContext:
    """Multiprocessing context from the name, the environment or the default."""
    if name is None:
        name = os.environ.get("DOTFLOW_MP_CONTEXT") or DEFAULT_START_METHOD

    if name == "fork" and sys.platform == "darwin":
        os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")

    return get_context(name)
