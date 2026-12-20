"""The resolution a file's content really has: its source sample rate and bit depth.

A CD (44.1 kHz / 16 bits) can be blown up to 24 bits or to 96 kHz without
gaining anything. Both checks below only ever lower the answer when the file
proves it; when nothing is proven, the answer is the file's own value.

Bit depth, on the samples of the spectrum segments:

- exact: a 16-bit file padded to 24 bits never uses its low 8 bits;
- lattice: after a gain change (and even some dither), a 16-bit source keeps
  its values on a regular grid of step ~ 256 x gain (24-bit units). The FFT of
  the histogram of small values shows it as one strong line. Genuine 24-bit
  recordings stay at 0.010 or below; a CD with a gain change, 0.9 or more.

Sample rate, for files at 88.2 kHz and above, on the typical spectrum (median
over frames, so that a few clipped frames, whose splatter reaches every
frequency, do not count):

- wall: the level falls by WALL_DB or more right above 22.05 kHz. Genuine
  96 kHz recordings fell by 31 dB at most; CDs and 48 kHz recordings blown up
  to 88.2-192 kHz, by 45 dB or more;
- images: a converter without a filter mirrors the spectrum around 22.05 kHz.

Measured on 52 genuine 24-bit live recordings (Live Music Archive) and on CDs
and recordings converted with ffmpeg and soxr (see the bench).
"""

from __future__ import annotations

import numpy as np

CD_RATE = 44100
DAT_RATE = 48000
HIRES_FROM = 88200  # the sample-rate check runs from this rate up

# Lattice (bit depth): small values only, in units of the file's last bit.
LATTICE_RANGE = 2**17
LATTICE_MIN_VALUES = 1000
LATTICE_LINE = 0.25  # genuine 24-bit: 0.010 at most; CD with a gain change: >= 0.90
LATTICE_STEPS = (64, 1024)  # grid steps searched, 24-bit units
SIXTEEN_BIT_STEPS = (128, 512)  # 16 bits with a gain of -6 to +6 dB

# Sample rate (all levels in dB).
BELOW_CD = (19550.0, 21050.0)  # content just under 22.05 kHz
ABOVE_CD = (23550.0, 34050.0)  # the band an upsampled CD leaves empty
BELOW_DAT = (21500.0, 23000.0)  # content between the CD and DAT limits
WALL_DB = 40.0
DAT_STEP_DB = -9.0  # BELOW_DAT within this of BELOW_CD: content went past 22.05 kHz
MIRROR = 0.9  # images: correlation of the spectrum mirrored around 22.05 kHz
MIRROR_SPAN = (1000.0, 8000.0)
# The only frequencies the sample-rate check reads (a small margin around them):
# the typical spectrum is computed there alone.
RATE_BAND = (CD_RATE / 2 - MIRROR_SPAN[1] - 100.0, ABOVE_CD[1] + 100.0)
IMAGE_MAX_DROP_DB = 20.0
IMAGE_MIN_CONTENT_DB = 20.0


class BitCounter:
    """Collects, segment by segment, what the bit-depth check needs."""

    def __init__(self, bits: int) -> None:
        self.bits = bits
        self.used = 0  # OR of the magnitudes of all sample values (0: silence)
        self.hist = np.zeros(2 * LATTICE_RANGE, dtype=np.int64) if bits > 16 else None
        self.small = 0

    def add(self, samples: np.ndarray) -> None:
        """Samples as read (float, full scale 1.0)."""
        values: np.ndarray = np.rint(samples * 2.0 ** (self.bits - 1)).astype(np.int32).ravel()
        size = np.abs(values)
        self.used |= int(np.bitwise_or.reduce(size, keepdims=True)[0]) if len(size) else 0
        if self.hist is not None:
            small = values[(size < LATTICE_RANGE) & (values != 0)]
            self.hist += np.bincount(small + LATTICE_RANGE, minlength=2 * LATTICE_RANGE)
            self.small += len(small)

    def source_bits(self) -> int:
        if not self.used:
            return self.bits  # silence proves nothing
        zeros = (self.used & -self.used).bit_length() - 1
        if zeros:
            return self.bits - zeros
        if self.hist is not None and self.small >= LATTICE_MIN_VALUES and _sixteen_bit_lattice(self.hist, self.small):
            return 16
        return self.bits


def _sixteen_bit_lattice(hist: np.ndarray, count: int) -> bool:
    """True when the small values sit on a 16-bit grid scaled by a gain."""
    lines = np.abs(np.fft.rfft(hist.astype(np.float64))) / count
    lo = int(2 * LATTICE_RANGE / LATTICE_STEPS[1])
    hi = int(2 * LATTICE_RANGE / LATTICE_STEPS[0])
    strong = np.nonzero(lines[lo : hi + 1] > LATTICE_LINE)[0]
    if not len(strong):
        return False
    step = 2 * LATTICE_RANGE / (strong[0] + lo)  # the lowest line is the grid itself
    return SIXTEEN_BIT_STEPS[0] <= step < SIXTEEN_BIT_STEPS[1]


def _band(freqs: np.ndarray, level: np.ndarray, lo: float, hi: float) -> float:
    inside = (freqs >= lo) & (freqs < hi)
    return float(np.median(level[inside]))


def source_rate(freqs: np.ndarray, typical: np.ndarray, rate: int, floor: float) -> int:
    """The sample rate the content really has, from the typical spectrum (dB)
    and the rounding floor (dB) of the content's real bit depth."""
    if rate < HIRES_FROM:
        return rate
    below = _band(freqs, typical, *BELOW_CD)
    above = _band(freqs, typical, ABOVE_CD[0], min(ABOVE_CD[1], rate / 2 - 1000))
    drop = below - above
    span = np.arange(*MIRROR_SPAN, freqs[1] - freqs[0])
    nyquist = CD_RATE / 2
    up = np.interp(nyquist + span, freqs, typical)
    down = np.interp(nyquist - span, freqs, typical)
    mirror = float(np.corrcoef(up, down)[0, 1]) if np.std(up) and np.std(down) else 0.0
    if mirror >= MIRROR and drop <= IMAGE_MAX_DROP_DB and below - floor >= IMAGE_MIN_CONTENT_DB:
        return CD_RATE
    if drop >= WALL_DB:
        return DAT_RATE if _band(freqs, typical, *BELOW_DAT) - below > DAT_STEP_DB else CD_RATE
    return rate
