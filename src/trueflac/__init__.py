"""Detect FLAC files made from a lossy source."""

from importlib.metadata import PackageNotFoundError, version

from .analysis import analyze
from .verdict import Cancelled, Clue, Status, Verdict, describe

try:
    __version__ = version("trueflac")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0"

__all__ = ["Cancelled", "Clue", "Status", "Verdict", "__version__", "analyze", "describe"]
