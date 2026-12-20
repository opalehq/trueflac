import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from trueflac.cli import main

RATE = 44100


def _album(tmp_path):
    rng = np.random.default_rng(2)
    for i in range(5):
        spec = np.fft.rfft(rng.standard_normal(RATE * 4))
        freqs = np.fft.rfftfreq(RATE * 4, 1 / RATE)
        spec /= 1 + freqs / 2000
        if i % 2:
            spec[freqs > 16000] = 0  # every other file cut like an MP3
        out = np.fft.irfft(spec)
        sf.write(tmp_path / f"{i:02d}.flac", 0.3 * out / np.abs(out).max(), RATE, subtype="PCM_16")
    return tmp_path


def test_jobs_give_the_same_output_in_the_same_order(tmp_path, capsys):
    album = _album(tmp_path)
    codes, outputs = [], []
    for jobs in ("1", "3"):
        codes.append(main(["check", "--json", "--jobs", jobs, str(album)]))
        outputs.append(capsys.readouterr().out)
    assert codes == [1, 1]
    assert outputs[0] == outputs[1]
    lines = [json.loads(line) for line in outputs[0].splitlines()]
    assert [Path(line["path"]).name for line in lines] == [f"{i:02d}.flac" for i in range(5)]
    assert [line["status"] for line in lines] == ["ok", "suspect", "ok", "suspect", "ok"]


@pytest.mark.parametrize("jobs", ["0", "-2", "two"])
def test_jobs_must_be_a_whole_number_from_1(tmp_path, capsys, jobs):
    with pytest.raises(SystemExit) as exit_info:
        main(["check", "--jobs", jobs, str(tmp_path)])
    assert exit_info.value.code == 2
    assert "must be a whole number from 1" in capsys.readouterr().err
