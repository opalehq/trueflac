import numpy as np
import soundfile as sf

from trueflac.grid import FRAMES, HOP, WINDOWS, N, _limits, _zero_shares, grid_trace, mdct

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


def _shares_by_mdct(signal, window, limits, kmin):
    """The plain way: the MDCT of every block, then the share under each limit."""
    blocks = np.lib.stride_tricks.sliding_window_view(signal.astype(np.float32), N)
    index = np.arange(HOP)[:, None] + HOP * np.arange(FRAMES)[None, :]
    size = np.abs(mdct(blocks[index], window)[..., kmin:])
    return np.array([(size < limit).mean(axis=(1, 2)) for limit in limits])


def test_zero_shares_equal_the_plain_mdct():
    # Quiet 16-bit noise, so that every limit catches part of the coefficients.
    rng = np.random.default_rng(3)
    signal = np.round(rng.standard_normal(HOP * (FRAMES + 2)) * 4) / 2**15
    for kmin in (64, 139):  # 3 kHz at 96 and 44.1 kHz
        windows = [(w, _limits(16, w)) for w in WINDOWS.values()]
        for (window, limits), shares in zip(windows, _zero_shares(signal, windows, kmin), strict=True):
            expected = _shares_by_mdct(signal, window, limits, kmin)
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
