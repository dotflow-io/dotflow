import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        ([], "\U0001f3b2"),
        (["--help"], "\U0001f3b2"),
        (["logout"], "\U0001f3b2"),
        (["logs"], "\U0001f3b2"),
        (["flow", "-w", "tests.cli.test_flow_command.factory"], "\u250c"),
    ],
)
def test_redirected_output_in_a_code_page_without_emoji(
    tmp_path, arguments, expected
):
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "USERPROFILE": str(tmp_path),
        "DOTFLOW_OUTPUT_PATH": str(tmp_path / "output"),
        "PYTHONPATH": str(ROOT),
        "PYTHONIOENCODING": "cp1252",
    }

    result = subprocess.run(
        [sys.executable, "-m", "dotflow.main", *arguments],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        cwd=tmp_path,
        env=env,
        timeout=60,
    )

    assert result.returncode == 0
    assert b"UnicodeEncodeError" not in result.stderr
    assert expected in result.stdout.decode("utf-8")
