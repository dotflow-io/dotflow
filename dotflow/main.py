"""Main"""

import argparse
import sys

from dotflow import __description__
from dotflow.cli.setup import Command


def _use_utf8_output():
    """Redirected output on Windows defaults to a code page without emoji"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)

        if reconfigure:
            reconfigure(encoding="utf-8", errors="backslashreplace")


def main():
    """CLI DotFlow"""
    _use_utf8_output()

    Command(parser=argparse.ArgumentParser(description=__description__))


if __name__ == "__main__":
    main()
