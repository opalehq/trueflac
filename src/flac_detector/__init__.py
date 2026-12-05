"""Detect FLAC files made from a lossy source."""

from .analysis import analyze
from .verdict import Cancelled, Clue, Status, Verdict, describe

__all__ = ["Cancelled", "Clue", "Status", "Verdict", "analyze", "describe"]
