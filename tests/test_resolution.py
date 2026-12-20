import numpy as np
import pytest
import soundfile as sf

from trueflac import analyze, describe

SECONDS = 6


def _music(rate: int, top_hz: float, seed: int = 1) -> np.ndarray:
    """Noise with a music-like slope, band-limited at `top_hz` (sharp)."""
    n = rate * SECONDS
    spec = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    freqs = np.fft.rfftfreq(n, 1 / rate)
    spec /= 1 + freqs / 2000
    spec[freqs > top_hz] = 0
    out = np.fft.irfft(spec, n)
    return 0.3 * out / np.abs(out).max()


def _resample(sound: np.ndarray, rate: int, new_rate: int) -> np.ndarray:
    """Ideal (FFT) resampling, as a sharp converter does."""
    n = len(sound)
    m = n * new_rate // rate
    spec = np.fft.rfft(sound)
    padded = np.zeros(m // 2 + 1, dtype=complex)
    padded[: len(spec)] = spec
    return np.fft.irfft(padded, m) * m / n


def _write(tmp_path, name, sound, rate, subtype):
    path = tmp_path / name
    sf.write(path, np.stack([sound, sound[::-1]], axis=1), rate, subtype=subtype)
    return path


def _cd(sound: np.ndarray) -> np.ndarray:
    """Rounded to 16 bits, as on a CD."""
    return np.round(sound * 2**15) / 2**15


def test_genuine_24_bit_keeps_its_depth(tmp_path):
    v = analyze(_write(tmp_path, "a.flac", _music(44100, 21000), 44100, "PCM_24"))
    assert (v.source_sample_rate, v.source_bit_depth) == (44100, 24)
    assert "made from" not in describe(v)


def test_cd_padded_to_24_bits(tmp_path):
    v = analyze(_write(tmp_path, "a.flac", _cd(_music(44100, 21000)), 44100, "PCM_24"))
    assert (v.bit_depth, v.source_bit_depth) == (24, 16)
    assert describe(v).endswith("; made from 16 bits")


@pytest.mark.parametrize("gain", [0.6, 0.89, 1.4])
def test_cd_with_a_gain_change_is_still_16_bit(tmp_path, gain):
    v = analyze(_write(tmp_path, "a.flac", _cd(_music(44100, 21000)) * gain, 44100, "PCM_24"))
    assert v.source_bit_depth == 16


def test_16_bit_and_float_files(tmp_path):
    cd = analyze(_write(tmp_path, "a.flac", _cd(_music(44100, 21000)), 44100, "PCM_16"))
    assert (cd.source_sample_rate, cd.source_bit_depth) == (44100, 16)
    flt = analyze(_write(tmp_path, "a.wav", _music(44100, 21000), 44100, "FLOAT"))
    assert (flt.source_sample_rate, flt.source_bit_depth) == (None, None)


def test_genuine_96k_keeps_its_rate(tmp_path):
    v = analyze(_write(tmp_path, "a.flac", _music(96000, 40000), 96000, "PCM_24"))
    assert (v.source_sample_rate, v.source_bit_depth) == (96000, 24)


def test_cd_blown_up_to_96k(tmp_path):
    sound = _resample(_cd(_music(44100, 21000)), 44100, 96000)
    v = analyze(_write(tmp_path, "a.flac", sound, 96000, "PCM_24"))
    assert v.status == "ok"
    assert v.source_sample_rate == 44100
    assert "; made from 44.1 kHz" in describe(v)


def test_a_few_clipped_samples_do_not_hide_the_wall(tmp_path):
    # Three short loud bursts clip after the conversion: their splatter covers
    # every frequency, enough to fool a mean spectrum (checked), not the median.
    sound = _resample(_cd(_music(44100, 21000)), 44100, 96000)
    n = len(sound)
    for start in (n // 5, n // 2, 4 * n // 5):
        sound[start : start + 2000] *= 8
    sound = np.clip(sound, -1, 1 - 2**-23)
    assert 0 < np.mean(np.abs(sound) >= 1 - 2**-23) < 0.001
    v = analyze(_write(tmp_path, "a.flac", sound, 96000, "PCM_24"))
    assert v.source_sample_rate == 44100


def test_48k_recording_blown_up_to_96k(tmp_path):
    sound = _resample(_music(48000, 23500), 48000, 96000)
    v = analyze(_write(tmp_path, "a.flac", sound, 96000, "PCM_24"))
    assert v.source_sample_rate == 48000


def test_sample_repeat_images(tmp_path):
    sound = np.repeat(_cd(_music(44100, 21000)), 2)
    v = analyze(_write(tmp_path, "a.flac", sound, 88200, "PCM_24"))
    assert (v.source_sample_rate, v.source_bit_depth) == (44100, 16)
