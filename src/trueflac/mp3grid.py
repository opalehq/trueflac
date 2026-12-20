"""Traces of an MP3 encoder's granule grid.

MP3 (layer III) codes each granule of 576 samples as 576 frequency lines:
a 32-band polyphase filter bank, then an 18-point MDCT in each band (36-sample
window, long blocks). Lines too weak to be heard are set to zero. A decoder
rebuilds the sound as a sum of 576 fixed shapes per granule; projecting a
decoded file on those shapes, at the right granule start, gives the zeros
back. A recording has no preferred start. Same contrast as grid.py.

The shapes are rebuilt here from the standard: IMDCT 36 with a sine window,
alias-reduction butterflies, frequency inversion of odd bands, then the
polyphase synthesis window D (ISO/IEC 11172-3, table 3-B.3). The 512 values of
D below were read back from the minimp3 decoder (public domain, CC0) and the
shapes checked against it (max relative error 3e-6). Eight entries are 0: the
synthesis cosine is zero there for every band, so they never count.
Idea after Derrien et al. (AES 2015, 2019).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from .grid import GridTrace, confirm, read_chunks

GRANULE = 576
GRANULES = 12  # granules per measure (~0.16 s at 44.1 kHz)
FROM_HZ = 3000.0
# "Zero" limits for a line, as 2^-e of full scale (unit-norm shapes).
ZERO_LEVELS = (18, 17, 16, 15, 14, 13)
BATCH = 96  # line shapes per FFT batch

# Polyphase synthesis window D, times 32768.
# fmt: off
_D = np.array([
    0, -1, -1, -1, -1, -1, -1, -2, -2, -2, -2, -3, -3, -4, -4, -5,
    0, -6, -7, -7, -8, -9, -10, -11, -13, -14, -16, -17, -19, -21, -24, -26,
    -29, -31, -35, -38, -41, -45, -49, -53, -58, -63, -68, -73, -79, -85, -91, -97,
    -104, -111, -117, -125, -132, -139, -147, -154, -161, -169, -176, -183, -190, -196, -202, -208,
    -213, -218, -222, -225, -227, -228, -228, -227, -224, -221, -215, -208, -200, -189, -177, -163,
    0, -127, -106, -83, -57, -29, 2, 36, 72, 111, 153, 197, 244, 294, 347, 401,
    459, 519, 581, 645, 711, 779, 848, 919, 991, 1064, 1137, 1210, 1283, 1356, 1428, 1498,
    1567, 1634, 1698, 1759, 1817, 1870, 1919, 1962, 2001, 2032, 2057, 2075, 2085, 2087, 2080, 2063,
    2037, 2000, 1952, 1893, 1822, 1739, 1644, 1535, 1414, 1280, 1131, 970, 794, 605, 402, 185,
    0, -288, -545, -814, -1095, -1388, -1692, -2006, -2330, -2663, -3004, -3351, -3705, -4063, -4425, -4788,
    -5153, -5517, -5879, -6237, -6589, -6935, -7271, -7597, -7910, -8209, -8491, -8755, -8998, -9219, -9416, -9585,
    -9727, -9838, -9916, -9959, -9966, -9935, -9863, -9750, -9592, -9389, -9139, -8840, -8492, -8092, -7640, -7134,
    -6574, -5959, -5288, -4561, -3776, -2935, -2037, -1082, -70, 998, 2122, 3300, 4533, 5818, 7154, 8540,
    0, 11455, 12980, 14548, 16155, 17799, 19478, 21189, 22929, 24694, 26482, 28289, 30112, 31947, 33791, 35640,
    37489, 39336, 41176, 43006, 44821, 46617, 48390, 50137, 51853, 53534, 55178, 56778, 58333, 59838, 61289, 62684,
    64019, 65290, 66494, 67629, 68692, 69679, 70590, 71420, 72169, 72835, 73415, 73908, 74313, 74630, 74856, 74992,
    75038, 74992, 74856, 74630, 74313, 73908, 73415, 72835, 72169, 71420, 70590, 69679, 68692, 67629, 66494, 65290,
    0, 62684, 61289, 59838, 58333, 56778, 55178, 53534, 51853, 50137, 48390, 46617, 44821, 43006, 41176, 39336,
    37489, 35640, 33791, 31947, 30112, 28289, 26482, 24694, 22929, 21189, 19478, 17799, 16155, 14548, 12980, 11455,
    9975, 8540, 7154, 5818, 4533, 3300, 2122, 998, -70, -1082, -2037, -2935, -3776, -4561, -5288, -5959,
    -6574, -7134, -7640, -8092, -8492, -8840, -9139, -9389, -9592, -9750, -9863, -9935, -9966, -9959, -9916, -9838,
    0, -9585, -9416, -9219, -8998, -8755, -8491, -8209, -7910, -7597, -7271, -6935, -6589, -6237, -5879, -5517,
    -5153, -4788, -4425, -4063, -3705, -3351, -3004, -2663, -2330, -2006, -1692, -1388, -1095, -814, -545, -288,
    -45, 185, 402, 605, 794, 970, 1131, 1280, 1414, 1535, 1644, 1739, 1822, 1893, 1952, 2000,
    2037, 2063, 2080, 2087, 2085, 2075, 2057, 2032, 2001, 1962, 1919, 1870, 1817, 1759, 1698, 1634,
    0, 1498, 1428, 1356, 1283, 1210, 1137, 1064, 991, 919, 848, 779, 711, 645, 581, 519,
    459, 401, 347, 294, 244, 197, 153, 111, 72, 36, 2, -29, -57, -83, -106, -127,
    -146, -163, -177, -189, -200, -208, -215, -221, -224, -227, -228, -228, -227, -225, -222, -218,
    -213, -208, -202, -196, -190, -183, -176, -169, -161, -154, -147, -139, -132, -125, -117, -111,
    0, -97, -91, -85, -79, -73, -68, -63, -58, -53, -49, -45, -41, -38, -35, -31,
    -29, -26, -24, -21, -19, -17, -16, -14, -13, -11, -10, -9, -8, -7, -7, -6,
    -5, -5, -4, -4, -3, -3, -2, -2, -2, -2, -1, -1, -1, -1, -1, -1,
]) / 32768.0
# fmt: on

# Alias-reduction coefficients (ISO/IEC 11172-3, table 3-B.9).
_CI = np.array([-0.6, -0.535, -0.33, -0.185, -0.095, -0.041, -0.0142, -0.0037])
_CS = 1 / np.sqrt(1 + _CI**2)
_CA = _CI / np.sqrt(1 + _CI**2)


@lru_cache(maxsize=1)
def shapes() -> np.ndarray:
    """The 576 line shapes of one granule, unit norm: (576, 1632) float32."""
    # 1. lines -> band samples: alias reduction, IMDCT 36, window. Linear, so
    #    run it on the identity (one line per row).
    lines = np.eye(GRANULE).reshape(GRANULE, 32, 18)
    for sb in range(31):
        for i in range(8):
            a = lines[:, sb, 17 - i].copy()
            b = lines[:, sb + 1, i].copy()
            lines[:, sb, 17 - i] = a * _CS[i] - b * _CA[i]
            lines[:, sb + 1, i] = b * _CS[i] + a * _CA[i]
    n = np.arange(36)[:, None]
    j = np.arange(18)[None, :]
    imdct = np.cos(np.pi / 72 * (2 * n + 1 + 18) * (2 * j + 1))  # (36, 18)
    window = np.sin(np.pi / 36 * (np.arange(36) + 0.5))
    bands = np.einsum("lbj,nj->lbn", lines, imdct) * window  # (576, 32, 36 slots)
    bands[:, 1::2, 1::2] *= -1  # frequency inversion
    # 2. band samples -> sound: polyphase synthesis, one slot every 32 samples.
    k = np.arange(32)[:, None]
    m = np.arange(512)[None, :]
    synthesis = _D * np.cos((2 * k + 1) * (m + 16) * np.pi / 64)  # (32, 512)
    out = np.zeros((GRANULE, 32 * 36 + 512 - 32))
    for slot in range(36):
        out[:, 32 * slot : 32 * slot + 512] += bands[:, :, slot] @ synthesis
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return out.astype(np.float32)


def _fft_size(length: int) -> int:
    """The smallest 2^a * 3^b at or above `length`: a fast FFT size."""
    best = 1 << (length - 1).bit_length()
    three = 1
    while three < best:
        size = three * (1 << max(0, (length - 1) // three).bit_length())
        best = min(best, size)
        three *= 3
    return best


@lru_cache(maxsize=4)
def _spectra(kmin: int, size: int) -> np.ndarray:
    """Conjugate spectra of the line shapes from line kmin, for correlations
    over `size` samples: (lines, size // 2 + 1) complex."""
    return np.conj(np.fft.rfft(shapes()[kmin:].astype(np.float64), n=size, axis=1))


def _zero_shares(signal: np.ndarray, spectra: np.ndarray, size: int, limits: np.ndarray) -> np.ndarray:
    """Share of line values below each limit, for each granule start: (limits, 576).

    The value of line l at sample p is the correlation of the sound with its
    shape at p. One FFT correlation per line gives it at every p at once:
    each start s reads its GRANULES granules at s, s + 576... That is about
    40 times fewer operations than projecting each start on the shapes."""
    sound = np.fft.rfft(signal.astype(np.float64), n=size)
    starts = GRANULE * GRANULES
    below = np.zeros((len(limits), GRANULE))
    for lo in range(0, spectra.shape[0], BATCH):
        values = np.fft.irfft(spectra[lo : lo + BATCH] * sound, n=size)[:, :starts]
        magnitudes = np.abs(values).reshape(-1, GRANULES, GRANULE)  # (lines, granules, start)
        for t, limit in enumerate(limits):
            below[t] += (magnitudes < limit).sum(axis=(0, 1))
    return below / (spectra.shape[0] * GRANULES)


def mp3_trace(path: str | Path) -> GridTrace | None:
    full = shapes()
    read = read_chunks(path, GRANULE * (GRANULES + 1) + full.shape[1])
    if read is None:
        return None
    rate, _bits, chunks = read
    kmin = int(FROM_HZ / (rate / 2) * GRANULE)
    size = _fft_size(chunks[0][1].shape[0])
    spectra = _spectra(kmin, size)
    limits = np.array([2.0**-e for e in ZERO_LEVELS])
    candidates = {ch: "MP3" for ch in range(chunks[0][1].shape[1])}

    def measure(chosen: list[int], samples: np.ndarray) -> dict[int, np.ndarray]:
        return {ch: _zero_shares(samples[:, ch], spectra, size, limits) for ch in chosen}

    return confirm(candidates, measure, chunks, GRANULE)
