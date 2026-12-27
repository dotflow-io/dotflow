"""Type Timeout mode module"""

from typing import Annotated

from typing_extensions import Doc


class TypeTimeout:
    """
    Import:
        You can import the **TypeTimeout** class with:

            from dotflow.core.types import TypeTimeout
    """

    THREAD: Annotated[
        str,
        Doc(
            "Run the step in a thread. The task fails at the deadline, "
            "but the thread keeps running until the step returns."
        ),
    ] = "thread"
    PROCESS: Annotated[
        str,
        Doc(
            "Run the step in its own process. "
            "The process is stopped at the deadline."
        ),
    ] = "process"


VALID_TIMEOUT_MODES = (TypeTimeout.THREAD, TypeTimeout.PROCESS)
