import numpy as np
import soundfile as sf

from flac_detector import analyze

RATE = 44100


def _noise(cutoff_hz: float | None, seconds: float = 6.0) -> np.ndarray:
    rng = np.random.default_rng(1)
    spec = np.fft.rfft(rng.standard_normal(int(RATE * seconds)))
    freqs = np.fft.rfftfreq(int(RATE * seconds), 1 / RATE)
    spec /= 1 + freqs / 2000  # music-like slope
    if cutoff_hz:
        spec[freqs > cutoff_hz] = 0
    out = np.fft.irfft(spec)
    return 0.3 * out / np.abs(out).max()


def _write(tmp_path, name, data):
    path = tmp_path / name
    sf.write(path, data, RATE, subtype="PCM_16")
    return path


def test_full_band_is_ok(tmp_path):
    assert analyze(_write(tmp_path, "full.flac", _noise(None))).status == "ok"


def test_cut_at_16k_is_suspect(tmp_path):
    v = analyze(_write(tmp_path, "cut.flac", _noise(16000)))
    assert v.status == "suspect"
    assert 15500 < v.cutoff_hz < 16500


def test_cut_at_21_5k_is_ok(tmp_path):
    assert analyze(_write(tmp_path, "cd.flac", _noise(21500))).status == "ok"
