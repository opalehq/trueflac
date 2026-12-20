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
BATCH = 16  # block starts per FFT batch: 64 was ~20 % slower on a Pi 4 (cache)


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


Fold = tuple[slice, slice, slice, float, float]  # (output, p1, p2, sign1, sign2)


def _fold_plan() -> tuple[list[Fold], list[Fold]]:
    """How mdct() builds the real and imaginary parts of its FFT input from a
    block: each value is sign1 * x[p1] + sign2 * x[p2] (x = windowed block).
    In each half of a part, signs are fixed and positions move by 2, so a half
    is one pair of slices. Returns the halves of the real part, then of the
    imaginary part."""
    pos = np.arange(N)
    a, b, c, d = (pos[i * _n4 : (i + 1) * _n4] for i in range(4))
    rows = np.stack(
        [
            np.concatenate([c[::-1], a]),
            np.concatenate([d, b[::-1]]),
            np.repeat([-1, 1], _n4),
            np.full(_n0, -1),
        ],
        axis=1,
    )  # the fold of mdct(): u = sign1 * x[p1] + sign2 * x[p2], one row per u
    half = _n4 // 2

    def halves(part: np.ndarray) -> list[Fold]:
        out = []
        for lo in (0, half):
            r = part[lo : lo + half]
            spans = []
            for col in (0, 1):
                step = int(r[1, col] - r[0, col])
                end = int(r[-1, col]) + step
                spans.append(slice(int(r[0, col]), end if end >= 0 else None, step))
                assert np.array_equal(pos[spans[-1]], r[:, col])
            assert np.all(r[:, 2:] == r[0, 2:])
            out.append((slice(lo, lo + half), spans[0], spans[1], float(r[0, 2]), float(r[0, 3])))
        return out

    return halves(rows[0::2]), halves(rows[::-1][0::2])


_FOLD = _fold_plan()


def _zero_shares(signal: np.ndarray, windows: list[tuple[np.ndarray, np.ndarray]], kmin: int) -> list[np.ndarray]:
    """Share of coefficients below each limit, for each block start, for each
    (window, limits): a list of (limits, HOP) arrays.

    Same numbers as taking mdct() of every block, but computed the way the Pi
    likes it: blocks are read in place from the excerpt (small enough for the
    cache) instead of being copied, the window and the fold of mdct() are one
    step, every window reuses the same blocks, and only the coefficients from
    `kmin` up are looked at."""
    sound = np.ascontiguousarray(signal, dtype=np.float32)
    if len(sound) < HOP * FRAMES + N - 1:
        raise ValueError("excerpt too short for the grid search")
    step = sound.strides[0]
    # blocks[s, m] = the block of `start` s, number m: sound[s + HOP*m : ... + N]
    blocks = np.lib.stride_tricks.as_strided(sound, (HOP, FRAMES, N), (step, HOP * step, step), writeable=False)
    weights = [
        [
            [
                (dst, p1, p2, (s1 * w[p1]).astype(np.float32), (s2 * w[p2]).astype(np.float32))
                for dst, p1, p2, s1, s2 in part
            ]
            for part in _FOLD
        ]
        for w, _ in windows
    ]
    first_real = (kmin + 1) // 2  # coefficient 2k comes from the real part of y[k]
    last_imag = (_n0 - 1 - kmin) // 2  # coefficient n0-1-2k from its imaginary part
    count = FRAMES * (_n0 - kmin)
    shares = [np.empty((len(limits), HOP)) for _, limits in windows]
    for lo in range(0, HOP, BATCH):
        x = blocks[lo : lo + BATCH]
        for (_, limits), plan, out in zip(windows, weights, shares, strict=True):
            t = np.empty((*x.shape[:2], _n4), dtype=np.complex64)
            for part, view in zip(plan, (t.real, t.imag), strict=True):
                for dst, p1, p2, w1, w2 in part:
                    view[..., dst] = x[..., p1] * w1 + x[..., p2] * w2
            t *= _PRE
            y = np.fft.fft(t, axis=-1)
            y *= _POST
            real = np.abs(y.real[..., first_real:])
            imag = np.abs(y.imag[..., : last_imag + 1])
            for k, limit in enumerate(limits):
                below = np.count_nonzero(real < limit, axis=(1, 2)) + np.count_nonzero(imag < limit, axis=(1, 2))
                out[k, lo : lo + BATCH] = below / count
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
    measure: Callable[[list[K], np.ndarray], dict[K, np.ndarray]],
    chunks: list[tuple[int, np.ndarray]],
    step: int,
) -> GridTrace | None:
    """Measure the first chunk for every candidate (window, channel...), then
    the other chunks only for the CONFIRM most promising ones: they only
    confirm. Bench: with 4 candidates, confirming 1 lost 8 of ~370 detections and
    2 lost none; with the KBD window (6 candidates), 2 lost one Vorbis, 3 none.

    `measure(candidates, samples)` returns the shares of one chunk for each
    candidate (all at once, so they can share work);
    `codec_of` maps each candidate to its codec name.
    """
    first_start, first = chunks[0]
    measured = measure(list(codec_of), first)
    firsts = {c: np.roll(measured[c], first_start % step, axis=1) for c in codec_of}
    ranked = sorted(firsts, key=lambda c: best_contrast(firsts[c])[0], reverse=True)
    leads = ranked[:CONFIRM]
    later = [(start, measure(leads, chunk)) for start, chunk in chunks[1:]]
    best: GridTrace | None = None
    for lead in leads:
        parts = [firsts[lead]] + [np.roll(shares[lead], start % step, axis=1) for start, shares in later]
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

    def measure(chosen: list[tuple[str, int]], samples: np.ndarray) -> dict[tuple[str, int], np.ndarray]:
        out = {}
        for channel in sorted({ch for _, ch in chosen}):
            names = [name for name, ch in chosen if ch == channel]
            shares = _zero_shares(samples[:, channel], [(WINDOWS[name], limits[name]) for name in names], kmin)
            out.update({(name, channel): share for name, share in zip(names, shares, strict=True)})
        return out

    # Block starts are the same along the whole track only modulo HOP, so each
    # chunk is rolled to its own position in the file.
    return confirm(candidates, measure, chunks, HOP)
