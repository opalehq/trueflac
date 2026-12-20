"""What an analysis returns, as data an application can translate."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    """The answer for one file.

    Attributes:
        OK: No sign of a lossy source.
        SUSPECT: A clue points at a lossy source. Never read it as "fake": an old
            recording or a filtered master can look the same.
        UNREADABLE: The file could not be decoded; `Verdict.error` says why.
    """

    OK = "ok"
    SUSPECT = "suspect"
    UNREADABLE = "unreadable"


class Clue(StrEnum):
    """Why a file is suspect.

    Attributes:
        CUT: The highs stop like after a lossy encoder; `Verdict.cutoff_hz` says where.
        GRID: The block grid of a lossy encoder is still in the sound; `Verdict.codec`
            names the encoder.
    """

    CUT = "cut"
    GRID = "grid"


class Cancelled(Exception):
    """Raised by `analyze()` when its `cancel` check returns True.

    Its message is the path of the file being analyzed.
    """


@dataclass(frozen=True)
class Verdict:
    """What `analyze()` found in one file: data, not sentences, so that an
    application can word it in its own language.

    Attributes:
        path: The file, as given to `analyze()`.
        status: The answer.
        clue: Why the file is suspect, or None.
        codec: "MP3", "AAC" or "Vorbis", for a `Clue.GRID`; else None.
        cutoff_hz: Where the highs end, in hertz, when they end sharply (also on a
            genuine file, as on a CD); else None.
        grid_contrast: Strength of the best block grid found (suspect from 10;
            genuine music stays at 7.3 or below, a synthetic test tone reached 9.8),
            when the grids were measured; else None.
        sample_rate: Samples per second of the file.
        bit_depth: 16 or 24 for PCM files, None for float or unknown formats.
        channels: Number of channels.
        seconds: Duration of the file.
        error: Why the file could not be read, for `Status.UNREADABLE`.
    """

    path: str
    status: Status
    clue: Clue | None = None
    codec: str | None = None
    cutoff_hz: float | None = None
    grid_contrast: float | None = None
    sample_rate: int | None = None
    bit_depth: int | None = None
    channels: int | None = None
    seconds: float | None = None
    error: str | None = None

    @property
    def suspect(self) -> bool:
        """True when `status` is `Status.SUSPECT`."""
        return self.status is Status.SUSPECT


def describe(verdict: Verdict) -> str:
    """Word a verdict as the one English line the command line prints.

    Applications build their own sentence from the verdict's fields instead.

    Args:
        verdict: A verdict returned by `analyze()`.

    Returns:
        A line such as "Highs cut at 16.6 kHz, like a lossy file".
    """
    if verdict.status is Status.UNREADABLE:
        return f"Unreadable: {verdict.error}"
    if verdict.clue is Clue.CUT and verdict.cutoff_hz is not None:
        return f"Highs cut at {verdict.cutoff_hz / 1000:.1f} kHz, like a lossy file"
    if verdict.clue is Clue.GRID:
        return f"Block grid of a lossy encoder ({verdict.codec})"
    if verdict.cutoff_hz:
        return f"Highs end at {verdict.cutoff_hz / 1000:.1f} kHz, as on a CD"
    return "No sign of a lossy source"
