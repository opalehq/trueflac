#!/usr/bin/env python3
"""Write the release version into pyproject.toml (its only home).

Usage: python scripts/bump_version.py 1.2.0
Called by semantic-release (see .releaserc.json). The package reads its
version from the installed metadata (trueflac.__version__).
"""

import re
import sys
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"
PATTERN = re.compile(r'(?ms)^\[project\]$.*?^version = "(?P<version>[^"]*)"')


def main() -> None:
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        sys.exit("Usage: bump_version.py X.Y.Z")
    content = PYPROJECT.read_text(encoding="utf-8")
    match = PATTERN.search(content)
    if not match:
        sys.exit("Version not found in pyproject.toml")
    start, end = match.span("version")
    PYPROJECT.write_text(content[:start] + sys.argv[1] + content[end:], encoding="utf-8")


if __name__ == "__main__":
    main()
