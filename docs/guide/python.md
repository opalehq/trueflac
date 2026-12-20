---
title: Python
description: Use trueflac as a library, word its verdicts in your own language, cancel and parallelize analyses.
---

```python
from trueflac import Clue, Status, analyze

verdict = analyze("02 - Single.flac")
if verdict.status is Status.SUSPECT:
    if verdict.clue is Clue.CUT:
        print(f"highs cut at {verdict.cutoff_hz:.0f} Hz")
    else:  # Clue.GRID
        print(f"made from {verdict.codec}")  # "MP3", "AAC" or "Vorbis"
```

`analyze()` takes a path (a string or a `pathlib.Path`) and returns a `Verdict`. It never prints and
never writes. A file it cannot read gives a verdict with `Status.UNREADABLE` and the reason in
`error`, not an exception. The full reference is in the [Python API](/api/).

## The verdict

A `Verdict` holds data, not sentences, so an application can word it in its own language:

| Field | Meaning |
| --- | --- |
| `path` | The file, as given to `analyze()`. |
| `status` | `Status.OK`, `Status.SUSPECT` or `Status.UNREADABLE`. |
| `clue` | Why it is suspect: `Clue.CUT` or `Clue.GRID`; `None` otherwise. |
| `codec` | `"MP3"`, `"AAC"` or `"Vorbis"`, for a grid. |
| `cutoff_hz` | Where the highs end, when they end sharply, also on a genuine file. |
| `grid_contrast` | Strength of the best block grid, when the grids were measured (suspect from 10). |
| `sample_rate`, `bit_depth`, `channels`, `seconds` | The file. `bit_depth` is `None` for float and 32-bit formats. |
| `error` | Why the file could not be read. |
| `source_sample_rate`, `source_bit_depth` | The resolution the content really has (below). |

`verdict.suspect` is a shortcut for `verdict.status is Status.SUSPECT`. `Status` and `Clue` are
string enums: `verdict.status == "suspect"` works too, and `dataclasses.asdict(verdict)` turns a
verdict into a dictionary ready for JSON.

`describe(verdict)` gives the English line the command line prints. An application in another
language builds its own sentence from the fields instead.

## The real resolution

A CD (44.1 kHz, 16 bits) can be sold or shared as 24 bits or 96 kHz without gaining anything.
`source_sample_rate` and `source_bit_depth` say what the content really has:

```python
v = analyze("01 - Track (96 kHz).flac")
if v.source_bit_depth is not None:  # None for unreadable, float and 32-bit files
    if v.source_sample_rate < v.sample_rate or v.source_bit_depth < v.bit_depth:
        print(f"made from {v.source_sample_rate} Hz / {v.source_bit_depth} bits")
```

- A value lower than the file's is proven: the low bits are never used, the samples sit on a
  16-bit grid, or the spectrum stops at a wall right above 22.05 kHz.
- A value equal to the file's means nothing lower was proven, not that the file is genuine
  high resolution. A CD resampled to 96 kHz loses its 16-bit grid, for instance, so its
  `source_bit_depth` stays 24 while `source_sample_rate` gives 44100.
- The sample rate is only checked from 88.2 kHz up: a 48 kHz file is answered 48000.
- Both are `None` when the file could not be measured (unreadable, float or 32-bit formats).

These fields do not change `status`: a CD blown up to 96 kHz is `Status.OK`, as nothing in it
comes from a lossy file.

## Canceling

`analyze()` takes an optional `cancel` callable. It is checked between the stages of the analysis,
each well under a second; when it returns `True`, `analyze()` raises `Cancelled`:

```python
import threading
from trueflac import Cancelled, analyze

stop = threading.Event()  # stop.set() from another thread, e.g. a Cancel button
try:
    verdict = analyze(path, cancel=stop.is_set)
except Cancelled:
    ...
```

## Several files at once

`analyze()` keeps nothing between calls but read-only tables: it is safe to call from several
threads. numpy releases the interpreter lock in its heavy parts, so threads help:

```python
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from trueflac import analyze

files = sorted(Path("~/Music").expanduser().rglob("*.flac"))
with ThreadPoolExecutor(max_workers=4) as pool:
    for verdict in pool.map(analyze, files):
        if verdict.suspect:
            print(verdict.path, verdict.clue, verdict.codec)
```

Four threads analyze a genuine track in about 0.5 s instead of 1.3 s on an Apple Silicon Mac.
