"""Traces of a transform codec's block grid.

AAC and Vorbis code a track as blocks of an MDCT (2048 samples, hop 1024 for
long blocks) and set to zero every coefficient too weak to be heard. Decoded,
the track still holds those zeros, but only when it is analyzed with the same
transform, the same window and the same block start. So we compute the MDCT
at every possible start (0 to 1023 samples) and count the coefficients that sit
at the level of rounding noise:

- a file made from such a codec has one start far above all the others;
- a recording has no preferred start: all counts look alike.

The contrast is a robust z-score: (best - median) / MAD over the 1024 starts.
Idea after Derrien et al. (AES 2015, 2019) on MDCT-domain traces.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

import numpy as np
import soundfile as sf

N = 2048
HOP = N // 2
FRAMES = 16  # blocks per measure (~0.4 s at 44.1 kHz)
PLACES = (0.35, 0.65)  # where in the track the measures are taken
FROM_HZ = 3000.0  # count only above this: the highs are where codecs drop most
ZERO_NOISE_FACTOR = 2.0  # "zero" = below this many rounding-noise deviations
ZERO_LEVELS = (19, 17, 15)  # further limits, as 2^-e of full scale (2^-13 raised genuine contrasts to 6.5)
MIN_MAD = 0.002
CONFIRM = 3  # candidates measured on the other chunks (see confirm)
BATCH = 64  # block starts per FFT batch (memory: BATCH * FRAMES * N complex)


def _kbd(alpha: float) -> np.ndarray:
    """Kaiser-Bessel-derived window (AAC's other long-block window)."""
    kaiser = np.kaiser(N // 2 + 1, np.pi * alpha)
    half = np.sqrt(np.cumsum(kaiser[:-1]) / kaiser.sum())
    return np.concatenate([half, half[::-1]])


def _windows() -> dict[str, np.ndarray]:
    t = np.sin(np.pi * (np.arange(N) + 0.5) / N)
    windows = {"AAC sine": t, "AAC KBD": _kbd(4.0), "Vorbis": np.sin(np.pi / 2 * t**2)}
    return {name: w.astype(np.float32) for name, w in windows.items()}


# Window name -> codec it points at. ffmpeg's AAC answers best to KBD, Apple's
# to the sine window; without KBD, ffmpeg's AAC was often taken for Vorbis.
WINDOWS = _windows()
CODEC_OF_WINDOW = {name: name.split()[0] for name in WINDOWS}
_n0 = N // 2
_n4 = N // 4
_j = np.arange(_n0 // 2)
_PRE = np.exp(-1j * np.pi * (4 * _j + 1) / (4 * _n0)).astype(np.complex64)
_POST = np.exp(-1j * np.pi * _j / _n0).astype(np.complex64)


def mdct(frames: np.ndarray, window: np.ndarray) -> np.ndarray:
    """MDCT of each row (length N): fold into a DCT-IV of length N/2, computed
    through one complex FFT of length N/4."""
    x = frames * window
    a, b, c, d = (x[..., i * _n4 : (i + 1) * _n4] for i in range(4))
    u = np.concatenate([-c[..., ::-1] - d, a - b[..., ::-1]], axis=-1)
    t = (u[..., 0::2] + 1j * u[..., ::-1][..., 0::2]) * _PRE
    y = np.fft.fft(t, axis=-1) * _POST
    out = np.empty(u.shape, dtype=np.float32)
    out[..., 0::2] = y.real
    out[..., ::-1][..., 0::2] = -y.imag
    return out


@dataclass(frozen=True)
class GridTrace:
    contrast: float  # robust z-score of the best block start
    codec: str  # "AAC", "Vorbis" or "MP3"
    start: int
    # Every chunk, measured alone, points at the same start. A codec's grid
    # stays put along the track; chance peaks land anywhere.
    agree: bool = True


def _zero_shares(signal: np.ndarray, window: np.ndarray, limits: np.ndarray, kmin: int) -> np.ndarray:
    """Share of coefficients below each limit, for each block start: (limits, HOP)."""
    blocks = np.lib.stride_tricks.sliding_window_view(signal.astype(np.float32), N)
    # Row (start + HOP * m) of `blocks` is block m for that start.
    index = np.arange(HOP)[:, None] + HOP * np.arange(FRAMES)[None, :]
    shares = np.empty((len(limits), HOP))
    for lo in range(0, HOP, BATCH):
        frames = blocks[index[lo : lo + BATCH]]  # (batch, FRAMES, N)
        size = np.abs(mdct(frames, window)[..., kmin:])
        for t, limit in enumerate(limits):
            shares[t, lo : lo + BATCH] = (size < limit).mean(axis=(1, 2))
    return shares


def _limits(bits: int, window: np.ndarray) -> np.ndarray:
    """ "Zero" limits for MDCT coefficients, from the rounding noise of the bit
    depth up to 2^-15 of full scale. A decoder computes in floating point, so
    its zeros are not always at the rounding floor (24-bit output above all)."""
    norm = np.sqrt((window**2).sum() / 2)
    floor = ZERO_NOISE_FACTOR * 2.0 ** -(bits - 1) / np.sqrt(12)
    levels = [floor] + [2.0**-e for e in ZERO_LEVELS if 2.0**-e > floor]
    return np.array(levels) * norm


def read_chunks(path: str | Path, length: int) -> tuple[int, int, list[tuple[int, np.ndarray]]] | None:
    """(sample rate, bit depth, [(start, samples)]) at each of PLACES, or None
    when the format has no fixed bit depth or the track is too short."""
    with sf.SoundFile(str(path)) as f:
        rate, total = f.samplerate, f.frames
        bits = {"PCM_16": 16, "PCM_24": 24}.get(f.subtype)
        if bits is None:
            return None
        chunks = []
        for place in PLACES:
            start = int(total * place)
            if start + length > total:
                continue
            f.seek(start)
            chunks.append((start, f.read(length, dtype="float64", always_2d=True)))
    return (rate, bits, chunks) if chunks else None


def best_contrast(shares: np.ndarray) -> tuple[float, int, int]:
    """Robust z-score of the best start over all limits: (contrast, limit, start)."""
    median = np.median(shares, axis=1, keepdims=True)
    mad = np.maximum(np.median(np.abs(shares - median), axis=1) * 1.4826, MIN_MAD)
    contrasts = (shares.max(axis=1) - median[:, 0]) / mad
    t = int(contrasts.argmax())
    return float(contrasts[t]), t, int(shares[t].argmax())


# Chunks must agree on the start modulo this step. MP3 granules and AAC frames
# never change size; Vorbis switches to short blocks (256) and its long-block
# grid then moves by multiples of 128.
AGREE_STEP = {"AAC": HOP, "MP3": 576, "Vorbis": 128}


def combine(codec: str, parts: list[np.ndarray]) -> GridTrace:
    """Trace from the per-chunk shares (each already rolled to file positions)."""
    contrast, limit, start = best_contrast(np.sum(parts, axis=0))
    step = AGREE_STEP[codec]
    agree = all((int(part[limit].argmax()) - start) % step == 0 for part in parts)
    return GridTrace(contrast, codec, start, agree)


K = TypeVar("K")  # a grid candidate: (window, channel) or channel


def confirm(
    codec_of: dict[K, str],
    shares_of: Callable[[K, np.ndarray], np.ndarray],
    chunks: list[tuple[int, np.ndarray]],
    step: int,
) -> GridTrace | None:
    """Measure the first chunk for every candidate (window, channel...), then
    the other chunks only for the CONFIRM most promising ones: they only
    confirm. Bench: with 4 candidates, confirming 1 lost 8 of ~370 detections and
    2 lost none; with the KBD window (6 candidates), 2 lost one Vorbis, 3 none.

    `shares_of(candidate, samples)` returns the shares of one chunk;
    `codec_of` maps each candidate to its codec name.
    """
    first_start, first = chunks[0]
    firsts = {c: np.roll(shares_of(c, first), first_start % step, axis=1) for c in codec_of}
    ranked = sorted(firsts, key=lambda c: best_contrast(firsts[c])[0], reverse=True)
    best: GridTrace | None = None
    for lead in ranked[:CONFIRM]:
        parts = [firsts[lead]] + [np.roll(shares_of(lead, chunk), start % step, axis=1) for start, chunk in chunks[1:]]
        best = better(best, combine(codec_of[lead], parts))
    return best


def better(a: GridTrace | None, b: GridTrace) -> GridTrace:
    """The stronger trace, agreeing ones first."""
    if a is None:
        return b
    return max(a, b, key=lambda t: (t.agree, t.contrast))


def grid_trace(path: str | Path) -> GridTrace | None:
    read = read_chunks(path, HOP * (FRAMES + 2))
    if read is None:
        return None
    rate, bits, chunks = read
    kmin = int(FROM_HZ / (rate / 2) * _n0)
    limits = {name: _limits(bits, window) for name, window in WINDOWS.items()}
    candidates = {(name, ch): CODEC_OF_WINDOW[name] for name in WINDOWS for ch in range(chunks[0][1].shape[1])}

    def shares_of(candidate, samples):
        name, channel = candidate
        return _zero_shares(samples[:, channel], WINDOWS[name], limits[name], kmin)

    # Block starts are the same along the whole track only modulo HOP, so each
    # chunk is rolled to its own position in the file.
    return confirm(candidates, shares_of, chunks, HOP)
