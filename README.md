# trueflac

Tells whether a FLAC file (or WAV, AIFF) was made from a lossy source: MP3,
AAC, Opus or Vorbis converted back to lossless.

The answer is **suspect**, never "fake": an old recording or a filtered master
can look the same. trueflac would rather miss a fake than accuse a genuine file.

```console
$ trueflac check ~/Music/Album/
ok         01 - Intro.flac  No sign of a lossy source
suspect    02 - Single.flac  Block grid of a lossy encoder (MP3)
suspect    03 - Demo.flac  Highs cut at 16.0 kHz, like a lossy file
```

## Install

```console
pip install trueflac
```

Python 3.11 or later. It needs only numpy and soundfile (which ships its own
libsndfile on Linux, macOS and Windows).

## Command line

```console
trueflac check <file or folder>... [--json]
```

Folders are searched for `.flac`, `.wav`, `.aiff` and `.aif` files. `--json`
prints one JSON object per file. The exit code is 1 when a file is suspect,
0 otherwise.

## Python

```python
from trueflac import Clue, Status, analyze

verdict = analyze("02 - Single.flac")
if verdict.status is Status.SUSPECT:
    if verdict.clue is Clue.CUT:
        print(f"highs cut at {verdict.cutoff_hz:.0f} Hz")
    else:  # Clue.GRID
        print(f"made from {verdict.codec}")  # "MP3", "AAC" or "Vorbis"
```

A `Verdict` holds data, not sentences, so an application can word it in its own
language:

| Field | Meaning |
| --- | --- |
| `status` | `Status.OK`, `Status.SUSPECT` or `Status.UNREADABLE` |
| `clue` | why it is suspect: `Clue.CUT` (the highs stop like after an encoder) or `Clue.GRID` (the encoder's block grid is still there) |
| `codec` | `"MP3"`, `"AAC"` or `"Vorbis"`, for a grid |
| `cutoff_hz` | where the highs end, when they end sharply |
| `grid_contrast` | strength of the best block grid (suspect from 10) |
| `sample_rate`, `bit_depth`, `channels`, `seconds` | the file |
| `error` | why the file could not be read |

`describe(verdict)` gives the English line the command line prints.

`analyze()` never prints and is safe to call from several threads (about twice
as fast on four). It takes an optional `cancel` callable, checked between its
stages; when it returns `True`, `analyze()` raises `Cancelled`:

```python
import threading
from trueflac import Cancelled, analyze

stop = threading.Event()
try:
    verdict = analyze(path, cancel=stop.is_set)
except Cancelled:
    ...
```

## How it works

1. **Cut highs.** The average spectrum, taken at several points of the track. An
   encoder throws the highs away: above its low-pass, a decoded file holds nothing
   but the rounding noise of its bit depth. A sharp cut below 20.3 kHz is suspect.
2. **Codec grid**, when the highs tell nothing (MP3 V0, 320 kbit/s, AAC...). An
   encoder sets to zero the coefficients it finds inaudible. Analysed with the
   same transform at the same block start, the decoded file shows those zeros
   again; a recording has no preferred start. trueflac tries every start for MP3
   (its 576 granule lines are rebuilt from the standard) and for AAC and Vorbis
   (MDCT 2048), and only trusts a grid that two separate parts of the track agree
   on. Idea after Derrien et al. (AES).

## Results

On a bench of 22 genuine clips (rock, piano, 78 rpm transfers) and the same
clips encoded and decoded back, with flac-detective 2.6.1 on the same files for
reference:

| Files (out of 22) | trueflac | flac-detective |
| --- | --- | --- |
| Genuine, flagged by mistake | **0** | 0 |
| MP3 128 / 192 / 256 / 320 / V0 | **22 / 22 / 21 / 21 / 22** | 4 / 5 / 0 / 0 / 0 |
| AAC (ffmpeg / Apple) | **19 / 18** | 12 / 0 |
| Opus 192 | **17** | 12 |
| Vorbis q6 | **22** | 21 |

Also checked: dithered and 24-bit decodes, 48 and 96 kHz, mono, 3-second clips,
WAV and AIFF, with no genuine file flagged. About 1.5 s for a genuine track (the
longest case: every test runs).

**Known limits.** Opus is only seen through its cut (it is resampled from 48 kHz,
which blurs its grid). Noise-shaped dither can hide an AAC. Very quiet highs (solo
piano) leave little to measure.

## Bench

`bench/` rebuilds the clips above from public archive.org recordings and scores
trueflac on them. No audio is committed. See [bench/README.md](bench/README.md).

## Development

```console
uv sync                 # Python 3.13 and the dev tools, from uv.lock
uv run pytest
uv run ruff check src tests bench scripts
uv run mypy src
```

## Credits

The MP3 synthesis window (ISO/IEC 11172-3) was read back from
[minimp3](https://github.com/lieff/minimp3) (CC0), and the MP3 line shapes were
checked against it.

## Licence

MIT, see [LICENSE](LICENSE).
