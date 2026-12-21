import numpy as np
import soundfile as sf

from trueflac.grid import FRAMES, HOP, PLACES, WINDOWS, N, _limits, _zero_shares, clicks, declick, grid_trace, mdct
from trueflac.mp3grid import mp3_trace

RATE = 44100


def _basis(window):
    n0 = N // 2
    n = np.arange(N)[:, None]
    k = np.arange(n0)[None, :]
    return window[:, None] * np.cos(np.pi / n0 * (n + 0.5 + n0 / 2) * (k + 0.5))


def _codec_like(signal, window, start, drop_share=0.6, seed=2):
    """Zero a share of the MDCT coefficients above 3 kHz on the grid that
    begins at `start`, then rebuild the signal (overlap-add)."""
    rng = np.random.default_rng(seed)
    basis = _basis(window.astype(np.float64))
    out = np.zeros_like(signal)
    kmin = int(3000 / (RATE / 2) * HOP)
    for pos in range(start, len(signal) - N, HOP):
        coefs = signal[pos : pos + N] @ basis
        mask = rng.random(HOP) < drop_share
        mask[:kmin] = False
        coefs[mask] = 0
        out[pos : pos + N] += basis @ coefs * (2 / HOP)
    return out


def _write(tmp_path, name, mono):
    mono = 0.5 * mono / np.abs(mono).max()
    path = tmp_path / name
    sf.write(path, np.stack([mono, mono], axis=1), RATE, subtype="PCM_16")
    return path


def test_fast_mdct_matches_formula():
    x = np.random.default_rng(0).standard_normal((2, N))
    for window in WINDOWS.values():
        expected = x @ _basis(window.astype(np.float64))
        assert np.abs(mdct(x.astype(np.float32), window) - expected).max() < 1e-3


def _shares_by_mdct(signal, window, limits, kmin, kmax=HOP):
    """The plain way: the MDCT of every block, then the share under each limit."""
    blocks = np.lib.stride_tricks.sliding_window_view(signal.astype(np.float32), N)
    index = np.arange(HOP)[:, None] + HOP * np.arange(FRAMES)[None, :]
    size = np.abs(mdct(blocks[index], window)[..., kmin:kmax])
    return np.array([(size < limit).mean(axis=(1, 2)) for limit in limits])


def test_zero_shares_equal_the_plain_mdct():
    # Quiet 16-bit noise, so that every limit catches part of the coefficients.
    rng = np.random.default_rng(3)
    signal = np.round(rng.standard_normal(HOP * (FRAMES + 2)) * 4) / 2**15
    # 3 kHz at 96 and 44.1 kHz; up to 21 kHz at 96 kHz (447 and 448: both parities)
    for kmin, kmax in ((64, HOP), (139, HOP), (64, 447), (64, 448)):
        windows = [(w, _limits(16, w)) for w in WINDOWS.values()]
        for (window, limits), shares in zip(windows, _zero_shares(signal, windows, kmin, kmax), strict=True):
            expected = _shares_by_mdct(signal, window, limits, kmin, kmax)
            assert 0 < expected.min() and expected.max() < 1
            assert np.array_equal(shares, expected)


def test_plain_noise_has_no_grid(tmp_path):
    noise = np.random.default_rng(1).standard_normal(RATE * 8)
    trace = grid_trace(_write(tmp_path, "noise.flac", noise))
    assert trace.contrast < 10


def test_codec_grid_is_found(tmp_path):
    noise = np.random.default_rng(1).standard_normal(RATE * 8)
    made = _codec_like(noise, WINDOWS["AAC sine"], start=300)
    trace = grid_trace(_write(tmp_path, "aac.flac", made))
    assert trace.contrast >= 10
    assert trace.codec == "AAC"
    assert trace.start == 300


def _tones(rate, seconds=8.0, seed=4):
    """Six notes with their harmonics: most coefficients between the harmonics
    are near zero, as in a harpsichord, so a click stands out."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(rate * seconds)) / rate
    out = np.zeros_like(t)
    for f0 in rng.uniform(110, 440, 6):
        for h in range(1, 12):
            out += np.sin(2 * np.pi * f0 * h * t + rng.uniform(0, 6.3)) / h**2
    return 0.3 * out / np.abs(out).max()


def _with_clicks(mono, rate, aligned):
    """One click in each grid chunk, at positions with the same remainder mod HOP
    (the worst case: both chunks agree on the fake start) or not."""
    starts = [int(len(mono) * p) for p in PLACES]
    first = starts[0] + 5000
    second = starts[1] + 7000
    second += (first - second) % HOP if aligned else (first - second) % HOP + 300
    out = mono.copy()
    out[[first, second]] += 0.3
    return out


def test_clicks_are_found_and_smoothed():
    rng = np.random.default_rng(5)
    chunk = np.round(rng.standard_normal((HOP * (FRAMES + 2), 2)) * 30) / 2**15
    assert clicks(chunk) == []
    assert declick(chunk) is chunk  # nothing to fix: the very same samples
    chunk[4000, 1] += 0.3
    assert clicks(chunk) == [4000]
    fixed = declick(chunk)
    assert abs(fixed[4000, 1] - (fixed[3997, 1] + fixed[4003, 1]) / 2) < 1e-12
    assert np.array_equal(fixed[:3997], chunk[:3997]) and np.array_equal(fixed[4004:], chunk[4004:])


def test_clicks_make_no_grid(tmp_path):
    # Without the smoothing these clicks gave contrasts of 23 to 58 (MP3 grid: 10.6 at 96 kHz).
    for rate, subtype in ((RATE, "PCM_16"), (96000, "PCM_24")):
        for aligned in (True, False):
            mono = _with_clicks(_tones(rate), rate, aligned)
            path = tmp_path / f"clicks_{rate}_{aligned}.flac"
            sf.write(path, np.stack([mono, mono], axis=1), rate, subtype=subtype)
            for trace in (grid_trace(path), mp3_trace(path)):
                assert trace.contrast < 10, (rate, aligned, trace)
