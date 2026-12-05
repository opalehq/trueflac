import numpy as np
import soundfile as sf

from flac_detector.mp3grid import GRANULE, mp3_trace, shapes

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
