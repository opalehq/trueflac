import numpy as np
import soundfile as sf

from trueflac import mp3grid as m
from trueflac.mp3grid import GRANULE, mp3_trace, shapes

RATE = 44100


def _mp3_like(seconds=8.0, start=200, drop_share=0.6, seed=3):
    """Sum of MP3 line shapes on a granule grid beginning at `start`, with a
    share of the lines above 3 kHz at zero, as an encoder leaves them."""
    rng = np.random.default_rng(seed)
    basis = shapes().astype(np.float64)
    kmin = int(3000 / (RATE / 2) * GRANULE)
    out = np.zeros(int(RATE * seconds) + basis.shape[1])
    for pos in range(start, int(RATE * seconds) - basis.shape[1], GRANULE):
        lines = rng.standard_normal(GRANULE) / (1 + np.arange(GRANULE) / 40)
        lines[kmin:][rng.random(GRANULE - kmin) < drop_share] = 0
        out[pos : pos + basis.shape[1]] += lines @ basis
    return out[: int(RATE * seconds)]


def _write(tmp_path, name, mono):
    mono = 0.5 * mono / np.abs(mono).max()
    path = tmp_path / name
    sf.write(path, np.stack([mono, mono], axis=1), RATE, subtype="PCM_16")
    return path


def test_shapes_are_unit_and_nearly_orthogonal():
    basis = shapes().astype(np.float64)
    gram = basis @ basis.T
    assert np.allclose(np.diag(gram), 1, atol=1e-5)
    assert np.abs(gram - np.eye(GRANULE)).max() < 1e-4


def test_plain_noise_has_no_mp3_grid(tmp_path):
    noise = np.random.default_rng(1).standard_normal(RATE * 8)
    trace = mp3_trace(_write(tmp_path, "noise.flac", noise))
    assert trace.contrast < 10 or not trace.agree


def test_mp3_grid_is_found(tmp_path):
    trace = mp3_trace(_write(tmp_path, "mp3.flac", _mp3_like(start=200)))
    assert trace.contrast >= 10
    assert trace.agree
    assert trace.start == 200


def test_fft_size_is_a_fast_size_at_or_above():
    for length in (7, 8, 9, 1000, 4097, 9120):
        size = m._fft_size(length)
        assert size >= length
        rest = size
        for factor in (2, 3):
            while rest % factor == 0:
                rest //= factor
        assert rest == 1
    assert m._fft_size(9120) == 9216


def test_fft_shares_match_a_projection_at_every_start():
    # The FFT correlation gives what projecting each start on the shapes gives.
    kmin = m.GRANULE - 12  # a few shapes: the direct projection stays quick
    length = m.shapes().shape[1]
    signal = np.random.default_rng(3).standard_normal(m.GRANULE * (m.GRANULES + 1) + length) * 0.01
    limits = np.array([2.0**-e for e in m.ZERO_LEVELS]) * 40
    size = m._fft_size(len(signal))
    shares = m._zero_shares(signal, m._spectra(kmin, size), size, limits)

    basis = m.shapes()[kmin:].astype(np.float64).T  # (length, lines)
    frames = np.lib.stride_tricks.sliding_window_view(signal, length)
    index = np.arange(m.GRANULE)[:, None] + m.GRANULE * np.arange(m.GRANULES)[None, :]
    values = np.abs(frames[index] @ basis)  # (starts, granules, lines)
    direct = np.stack([(values < limit).mean(axis=(1, 2)) for limit in limits])
    assert shares.shape == (len(limits), m.GRANULE)
    assert 0.05 < shares.mean() < 0.95  # the limits split the values
    np.testing.assert_allclose(shares, direct, atol=1e-12)
