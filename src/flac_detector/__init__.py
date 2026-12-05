"""Detect FLAC files made from a lossy source."""

from .analysis import Verdict, analyze

__all__ = ["Verdict", "analyze"]
