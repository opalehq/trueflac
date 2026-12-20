"""Command line: trueflac check <file or folder>..."""

from __future__ import annotations

import argparse
import json
import sys
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .analysis import analyze
from .verdict import Verdict, describe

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


def _jobs(text: str) -> int:
    try:
        jobs = int(text)
    except ValueError:
        jobs = 0
    if jobs < 1:
        raise argparse.ArgumentTypeError(f"must be a whole number from 1, not {text!r}")
    return jobs


def _verdicts(files: list[Path], jobs: int) -> Iterator[Verdict]:
    """Analyze the files, `jobs` at a time, and yield their verdicts in the files' order."""
    if jobs == 1:
        for path in files:
            yield analyze(path)
        return
    stop = threading.Event()
    pool = ThreadPoolExecutor(max_workers=jobs)
    try:
        yield from pool.map(lambda path: analyze(path, cancel=stop.is_set), files)
    finally:
        # On Ctrl-C: files not started are dropped, running ones stop at their next stage.
        stop.set()
        pool.shutdown(wait=True, cancel_futures=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="trueflac")
    parser.add_argument("--version", action="version", version=f"trueflac {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="analyze files or folders")
    check.add_argument("paths", nargs="+")
    check.add_argument("--json", action="store_true", help="one JSON object per line")
    check.add_argument("--jobs", type=_jobs, default=1, metavar="N", help="files analyzed at once (default 1)")
    args = parser.parse_args(argv)

    suspects = 0
    files = _files(args.paths)
    for path, v in zip(files, _verdicts(files, args.jobs), strict=True):
        suspects += v.suspect
        if args.json:
            print(json.dumps(asdict(v)))
        else:
            print(f"{v.status.value:10} {path.name}  {describe(v)}")
    return 1 if suspects else 0


if __name__ == "__main__":
    sys.exit(main())
