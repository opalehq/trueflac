"""What an analysis returns, as data an application can translate."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    OK = "ok"
    SUSPECT = "suspect"  # never "fake": old recordings can look the same
    UNREADABLE = "unreadable"


class Clue(StrEnum):
    """Why a file is suspect."""

    CUT = "cut"  # the highs stop like after a lossy encoder (see cutoff_hz)
    GRID = "grid"  # the block grid of a lossy encoder is still there (see codec)


class Cancelled(Exception):
    """Raised by analyze() when its cancel check returns True."""


@dataclass(frozen=True)
class Verdict:
    path: str
    status: Status
    clue: Clue | None = None
    codec: str | None = None  # "MP3", "AAC" or "Vorbis", for a GRID clue
    cutoff_hz: float | None = None  # where the highs end, when they end sharply
    grid_contrast: float | None = None  # strength of the best grid (suspect from 10)
    sample_rate: int | None = None
    bit_depth: int | None = None
    channels: int | None = None
    seconds: float | None = None
    error: str | None = None  # for UNREADABLE

    @property
    def suspect(self) -> bool:
        return self.status is Status.SUSPECT


def describe(verdict: Verdict) -> str:
    """One English line, for the command line. Applications build their own."""
    if verdict.status is Status.UNREADABLE:
        return f"Unreadable: {verdict.error}"
    if verdict.clue is Clue.CUT and verdict.cutoff_hz is not None:
        return f"Highs cut at {verdict.cutoff_hz / 1000:.1f} kHz, like a lossy file"
    if verdict.clue is Clue.GRID:
        return f"Block grid of a lossy encoder ({verdict.codec})"
    if verdict.cutoff_hz:
        return f"Highs end at {verdict.cutoff_hz / 1000:.1f} kHz, as on a CD"
    return "No sign of a lossy source"
