"""Spectral analysis of a lossless file (cutoff), then codec grid traces (grid.py).

v0: look for a sharp low-pass ("cliff") in the average spectrum, measured on a
few seconds taken at several points of the track. Lossy encoders cut the
highs (LAME 128k ~17 kHz, 192k ~19 kHz, 320k ~20 kHz); a CD master usually
goes on close to 22 kHz, or fades out slowly.

The answer is "suspect", never "fake": old recordings and filtered masters
can show a cutoff too.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from .grid import GridTrace, grid_trace
from .mp3grid import mp3_trace
from .resolution import HIRES_FROM, RATE_BAND, BitCounter, source_rate
from .verdict import Cancelled, Clue, Status, Verdict

NFFT = 8192
SEGMENTS = 8
SEGMENT_SECONDS = 4.0
SILENT_RMS = 1e-4

# A cliff: the level falls by at least CLIFF_DB within CLIFF_WIDTH_HZ and
# stays down up to Nyquist.
CLIFF_DB = 30.0
CLIFF_WIDTH_HZ = 600.0
FLOOR_FLATNESS_DB = 12.0
# Below this share of Nyquist, a cut is suspect (20.3 kHz at 44.1 kHz). Bench
# MP3 320 and Opus cut at 20.0-20.2 kHz; a real album (Tate McRae, THINK LATER)
# has mastering cliffs at 20.4-21 kHz: give those the benefit of the doubt.
SUSPECT_RATIO = 0.92
SEARCH_FROM_HZ = 8000.0
CD_NYQUIST = 22050.0
# Dead band: within DEAD_MARGIN_DB of the rounding noise floor, with content at
# least DEAD_CONTENT_DB above it just below.
DEAD_MARGIN_DB = 3.0
DEAD_CONTENT_DB = 8.0
# Same over a dithered floor: higher margin, but the last 500 Hz below must fall
# by DITHER_FALL_DB (genuine bench files: 1.5 dB at most; walls: 8 to 48 dB).
DITHER_MARGIN_DB = 6.5
DITHER_CONTENT_DB = 6.0
DITHER_FALL_DB = 6.0
# Grid trace: a contrast this high is suspect (genuine music of the bench, of real
# albums, of MUSDB18-HQ and of EBU SQAM stays at 7.3 or below; a SQAM synthetic gong
# reached 9.8 through one click, 4.4 since clicks are smoothed away).
GRID_CONTRAST = 10.0


BITS = {"PCM_S8": 8, "PCM_U8": 8, "PCM_16": 16, "PCM_24": 24}


@dataclass(frozen=True)
class Spectrum:
    """What one read of the spectrum segments gives."""

    freqs: np.ndarray
    level: np.ndarray  # mean power per frame, dB
    rate: int
    floor: float | None  # rounding floor of the file's bit depth, dB
    source_bits: int | None
    source_rate: int | None


def _floor_db(bits: int, window: np.ndarray) -> float:
    step = 2.0 ** -(bits - 1)
    return float(10 * np.log10(step**2 / 12 * (window**2).sum()))


def measure_spectrum(path: str | Path) -> Spectrum:
    """Read a few segments spread over the track, once, for the spectrum and
    the content's real resolution (resolution.py).

    The level is the power per frame averaged over channels and over the
    non-silent frames. Files at 88.2 kHz and above also keep each frame's power,
    for the typical (median) spectrum of the sample-rate check.
    """
    window = np.hanning(NFFT)
    with sf.SoundFile(str(path)) as f:
        rate = f.samplerate
        total = f.frames
        bits = BITS.get(f.subtype)
        seg = int(SEGMENT_SECONDS * rate)
        if total <= seg:
            starts = [0]
        else:
            lo, hi = int(total * 0.05), max(int(total * 0.95) - seg, int(total * 0.05))
            starts = np.linspace(lo, hi, SEGMENTS).astype(int).tolist()
        counter = BitCounter(bits) if bits else None
        acc = np.zeros(NFFT // 2 + 1)
        rows: list[np.ndarray] = []  # power per frame, in RATE_BAND only
        lo, hi = (int(f * NFFT / rate) for f in RATE_BAND)
        band = slice(lo, hi + 2)
        count = 0
        for start in starts:
            f.seek(start)
            chunk = f.read(seg, dtype="float64", always_2d=True)
            if counter is not None:
                counter.add(chunk)
            if len(chunk) < NFFT:
                continue
            frames = np.lib.stride_tricks.sliding_window_view(chunk, NFFT, axis=0)[:: NFFT // 2]
            # frames: (n, channels, NFFT)
            rms = np.sqrt((frames**2).mean(axis=(1, 2)))
            frames = frames[rms > SILENT_RMS]
            if not len(frames):
                continue
            power = (np.abs(np.fft.rfft(frames * window, axis=2)) ** 2).mean(axis=1)
            acc += power.sum(axis=0)
            if rate >= HIRES_FROM:
                rows.append(power[:, band].astype(np.float32))
            count += len(frames)
    freqs = np.fft.rfftfreq(NFFT, 1.0 / rate)
    floor = _floor_db(bits, window) if bits else None
    source_bits = counter.source_bits() if counter is not None else None
    if not count:
        return Spectrum(freqs, np.full_like(freqs, -200.0), rate, floor, source_bits, rate if bits else None)
    source = None
    if source_bits is not None:
        source = rate
        if rows:
            typical = 10 * np.log10(np.median(np.concatenate(rows), axis=0).astype(np.float64) + 1e-30)
            source = source_rate(freqs[band], typical, rate, _floor_db(source_bits, window))
    return Spectrum(freqs, 10 * np.log10(acc / count + 1e-30), rate, floor, source_bits, source)


def average_spectrum(path: str | Path) -> tuple[np.ndarray, np.ndarray, int, float | None]:
    """Return (frequencies, level in dB, sample rate, quantization floor in dB).

    The level is the power per frame averaged over channels and over the
    non-silent frames of a few segments spread over the track. The floor is
    the level of plain rounding noise at the file's bit depth (None when the
    format has no fixed depth).
    """
    s = measure_spectrum(path)
    return s.freqs, s.level, s.rate, s.floor


def _smooth(values: np.ndarray, bins: int) -> np.ndarray:
    kernel = np.ones(bins) / bins
    return np.convolve(values, kernel, mode="same")


def find_cliff(freqs: np.ndarray, level: np.ndarray, rate: int) -> tuple[float, float] | None:
    """Return (cutoff Hz, drop dB) of the sharpest low-pass, or None.

    Only the CD band counts (up to 22.05 kHz): above it, a file resampled to
    96 kHz carries resampler images that are no music and no proof."""
    nyquist = min(rate / 2, CD_NYQUIST)
    hz_per_bin = freqs[1]
    smooth = _smooth(level, max(3, int(100 / hz_per_bin)))
    half = int(CLIFF_WIDTH_HZ / 2 / hz_per_bin)
    # ignore the last 300 Hz (filter edge, smoothing)
    top = min(len(freqs), int((nyquist - 300) / hz_per_bin))
    best: tuple[float, float] | None = None
    for i in range(int(SEARCH_FROM_HZ / hz_per_bin), top - half):
        below = np.median(smooth[max(0, i - 3 * half) : i - half])
        above_band = smooth[i + half : top]
        if len(above_band) < 3:
            break
        above = np.median(above_band)
        drop = below - above
        if drop < CLIFF_DB:
            continue
        # The floor must stay down up to the top (no music coming back).
        if np.percentile(above_band, 95) - above > FLOOR_FLATNESS_DB:
            continue
        if best is None or drop > best[1] + 1.0:
            # Cutoff: last frequency still above halfway down the drop.
            limit = above + drop / 2
            j = i - half
            while j < top and smooth[j] > limit:
                j += 1
            best = (float(freqs[j]), float(drop))
    if best and best[0] >= nyquist - 400:
        return None
    return best


def _dead_band(
    freqs: np.ndarray, smooth: np.ndarray, floor: float, margin: float, min_content: float, min_fall: float
) -> tuple[float, float] | None:
    hz_per_bin = freqs[1]
    top = len(freqs) - int(300 / hz_per_bin)
    live = np.nonzero(smooth[:top] > floor + margin)[0]
    if not len(live):
        return None
    start = live[-1] + 1
    if start >= top or freqs[start] < SEARCH_FROM_HZ:
        return None
    lo = max(0, start - int(1200 / hz_per_bin))
    content = float(np.median(smooth[lo : start - int(200 / hz_per_bin)]) - floor)
    fall = float(smooth[start - int(500 / hz_per_bin)] - smooth[start])
    if content < min_content or fall < min_fall:
        return None
    return float(freqs[start]), content


def find_dead_band(freqs: np.ndarray, level: np.ndarray, floor: float | None) -> tuple[float, float] | None:
    """Return (start Hz, content above floor dB) of a band of pure rounding noise
    reaching up to Nyquist, right above real content, or None.

    Lossy encoders throw away the highs (all of them above their low-pass, or
    the quiet ones in VBR); decoded, that band holds nothing but the rounding
    noise of the bit depth. A recording, even dull, keeps some noise of its own
    above that floor.

    A decoder that dithers raises that floor by ~5 dB (TPDF). A higher margin
    alone would catch dull recordings that fade into their own dither, so it
    also asks for a steep fall just below: an encoder's wall, not a fade.
    """
    if floor is None:
        return None
    smooth = _smooth(level, max(3, int(100 / freqs[1])))
    return _dead_band(freqs, smooth, floor, DEAD_MARGIN_DB, DEAD_CONTENT_DB, -np.inf) or _dead_band(
        freqs, smooth, floor, DITHER_MARGIN_DB, DITHER_CONTENT_DB, DITHER_FALL_DB
    )


def _grid_suspect(trace: GridTrace | None) -> bool:
    return trace is not None and trace.agree and trace.contrast >= GRID_CONTRAST


def analyze(path: str | Path, cancel: Callable[[], bool] | None = None) -> Verdict:
    """Tell whether one file was made from a lossy source.

    Looks first for highs cut like by an encoder, then, when the highs tell
    nothing, for the block grid of an MP3, AAC or Vorbis encoder. Never prints,
    never writes, and is safe to call from several threads at once.

    Args:
        path: A FLAC, WAV or AIFF file (any format libsndfile reads).
        cancel: Checked between stages, each well under a second; when it returns
            True, the analysis stops. `threading.Event().is_set` fits.

    Returns:
        The verdict. A file that cannot be read gives `Status.UNREADABLE`, not an
        exception.

    Raises:
        Cancelled: When `cancel` returned True.
    """

    def check() -> None:
        if cancel is not None and cancel():
            raise Cancelled(str(path))

    check()
    try:
        info = sf.info(str(path))
        spectrum = measure_spectrum(path)
        about = dict(
            path=str(path),
            sample_rate=info.samplerate,
            bit_depth=BITS.get(info.subtype),
            channels=info.channels,
            seconds=info.duration,
            source_sample_rate=spectrum.source_rate,
            source_bit_depth=spectrum.source_bits,
        )
        freqs, level, rate, floor = spectrum.freqs, spectrum.level, spectrum.rate, spectrum.floor
        found = [c for c in (find_cliff(freqs, level, rate), find_dead_band(freqs, level, floor)) if c]
        cutoff = min(found)[0] if found else None
        if cutoff is not None and cutoff < SUSPECT_RATIO * min(rate / 2, CD_NYQUIST):
            return Verdict(status=Status.SUSPECT, clue=Clue.CUT, cutoff_hz=cutoff, **about)
        # The grids cost more: only when the highs told nothing. MP3 first
        # (commonest fake), the AAC/Vorbis grid only when MP3 found nothing.
        check()
        trace = mp3_trace(path)
        if not _grid_suspect(trace):
            check()
            other = grid_trace(path)
            if other and (trace is None or (other.agree, other.contrast) > (trace.agree, trace.contrast)):
                trace = other
    except (RuntimeError, sf.LibsndfileError) as exc:
        return Verdict(str(path), Status.UNREADABLE, error=str(exc))
    contrast = trace.contrast if trace else None
    if trace is not None and _grid_suspect(trace):
        return Verdict(
            status=Status.SUSPECT, clue=Clue.GRID, codec=trace.codec, cutoff_hz=cutoff, grid_contrast=contrast, **about
        )
    return Verdict(status=Status.OK, cutoff_hz=cutoff, grid_contrast=contrast, **about)
