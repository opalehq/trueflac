import numpy as np
import soundfile as sf

from trueflac import analyze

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


def test_verdict_is_structured(tmp_path):
    from trueflac import Clue, Status

    v = analyze(_write(tmp_path, "cut.flac", _noise(16000)))
    assert v.status is Status.SUSPECT and v.clue is Clue.CUT
    assert (v.sample_rate, v.bit_depth, v.channels) == (RATE, 16, 1)
    assert 5.9 < v.seconds < 6.1


def test_unreadable_file(tmp_path):
    from trueflac import Status

    bad = tmp_path / "bad.flac"
    bad.write_bytes(b"not audio at all")
    v = analyze(bad)
    assert v.status is Status.UNREADABLE and v.error


def test_cancel_stops_before_work(tmp_path):
    import pytest

    from trueflac import Cancelled

    with pytest.raises(Cancelled):
        analyze(_write(tmp_path, "full.flac", _noise(None)), cancel=lambda: True)


def test_cli_json_line(tmp_path, capsys):
    import json

    from trueflac.cli import main

    path = _write(tmp_path, "cut.flac", _noise(16000))
    assert main(["check", "--json", str(path)]) == 1
    row = json.loads(capsys.readouterr().out)
    assert row["status"] == "suspect" and row["clue"] == "cut"


def test_cli_version(capsys):
    import pytest

    from trueflac import __version__
    from trueflac.cli import main

    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"trueflac {__version__}"
