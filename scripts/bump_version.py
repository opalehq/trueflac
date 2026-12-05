#!/usr/bin/env python3
"""Write the release version into pyproject.toml and uv.lock.

Usage: python scripts/bump_version.py 1.2.0
Called by semantic-release (see .releaserc.json). The package reads its
version from the installed metadata (trueflac.__version__).
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# File -> pattern whose "version" group holds the version.
FILES = {
    "pyproject.toml": re.compile(r'(?ms)^\[project\]$.*?^version = "(?P<version>[^"]*)"'),
    "uv.lock": re.compile(r'(?m)^name = "trueflac"\nversion = "(?P<version>[^"]*)"'),
}


def main() -> None:
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        sys.exit("Usage: bump_version.py X.Y.Z")
    for name, pattern in FILES.items():
        path = ROOT / name
        content = path.read_text(encoding="utf-8")
        match = pattern.search(content)
        if not match:
            sys.exit(f"Version not found in {name}")
        start, end = match.span("version")
        path.write_text(content[:start] + sys.argv[1] + content[end:], encoding="utf-8")


if __name__ == "__main__":
    main()
