"""Command line: trueflac check <file or folder>..."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .analysis import analyze
from .verdict import describe

EXTENSIONS = {".flac", ".wav", ".aiff", ".aif"}


def _files(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            found += sorted(x for x in p.rglob("*") if x.suffix.lower() in EXTENSIONS)
        else:
            found.append(p)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="trueflac")
    parser.add_argument("--version", action="version", version=f"trueflac {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="analyze files or folders")
    check.add_argument("paths", nargs="+")
    check.add_argument("--json", action="store_true", help="one JSON object per line")
    args = parser.parse_args(argv)

    suspects = 0
    for path in _files(args.paths):
        v = analyze(path)
        suspects += v.suspect
        if args.json:
            print(json.dumps(asdict(v)))
        else:
            print(f"{v.status.value:10} {path.name}  {describe(v)}")
    return 1 if suspects else 0


if __name__ == "__main__":
    sys.exit(main())
