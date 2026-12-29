"""Entry point for ``python -m philbert`` — communicate with Philbert via CLI."""

from __future__ import annotations

import sys

from .console import PhilbertCLI

if __name__ == "__main__":
    PhilbertCLI().parse_args(sys.argv[1:])
