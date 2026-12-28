"""Backward-compatible wrapper for the packaged `toneops` CLI (`src/toneops/cli.py`)."""

from __future__ import annotations

from toneops.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
