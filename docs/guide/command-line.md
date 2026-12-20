---
title: Command line
description: Check files and folders with the trueflac command, and read its output.
---

```text
trueflac check <file or folder>... [--json] [--jobs N]
trueflac --version
```

`check` takes files, folders, or both. Folders are searched with their subfolders for `.flac`,
`.wav`, `.aiff` and `.aif` files, in name order.

## Reading the output

```console
$ trueflac check Album/
ok         01 - Echoplex (CD).flac  No sign of a lossy source
suspect    02 - Echoplex (from MP3 128).flac  Highs cut at 16.6 kHz, like a lossy file
suspect    03 - Echoplex (from MP3 V0).flac  Block grid of a lossy encoder (MP3)
suspect    04 - Echoplex (from AAC 256).flac  Block grid of a lossy encoder (AAC)
suspect    05 - Echoplex (from Vorbis q6).flac  Block grid of a lossy encoder (Vorbis)
```

This is a real run on one clip of the [bench](/contribute/bench/) (Nine Inch Nails, *The Slip*) and
four fakes made from it. Each line holds the status, the file name and the clue:

| Line | Meaning |
| --- | --- |
| `No sign of a lossy source` | Nothing found. |
| `Highs end at 21.0 kHz, as on a CD` | The highs stop sharply, but high enough for a CD master. |
| `Highs cut at 16.6 kHz, like a lossy file` | Suspect: the highs stop where an encoder stops them. |
| `Block grid of a lossy encoder (MP3)` | Suspect: the block grid of an MP3, AAC or Vorbis encoder is in the sound. |
| `Unreadable: …` | The file could not be decoded; the reason follows. |

When the content proves a lower resolution than the file, the line ends with it, for example
`No sign of a lossy source; made from 44.1 kHz / 16 bits` for a CD blown up to 96 kHz and 24 bits.
Only what is proven is named: `; made from 16 bits` for a CD padded to 24 bits. See
[the real resolution](/guide/python/#the-real-resolution).

## JSON

`--json` prints one JSON object per file and per line, with the fields of the
[verdict](/guide/python/#the-verdict):

```console
$ trueflac check --json "Album/02 - Echoplex (from MP3 128).flac"
{"path": "Album/02 - Echoplex (from MP3 128).flac", "status": "suspect", "clue": "cut", "codec": null, "cutoff_hz": 16618.24951171875, "grid_contrast": null, "sample_rate": 44100, "bit_depth": 16, "channels": 2, "seconds": 60.0, "error": null, "source_sample_rate": 44100, "source_bit_depth": 16}
```

## Exit code

| Code | When |
| --- | --- |
| `0` | No file is suspect (unreadable files do not count). |
| `1` | At least one file is suspect. |
| `2` | The command line is wrong. |

So a script can stop on the first suspect album:

```sh
trueflac check "$album" > /dev/null || echo "$album: suspect files"
```

## Speed

About 1.3 s for a genuine track on an Apple Silicon Mac, less for a suspect one: a file cut in the
highs needs no grid search.

By default the command checks one file at a time; `--jobs N` analyzes N files at once: on 282
genuine tracks, `--jobs 4` took 0.46 s per track on average on an Apple Silicon Mac. The output is
the same, in the same order, whatever N.

Which N to choose:

| Machine | `--jobs` | Seconds per track |
| --- | --- | --- |
| Apple Silicon Mac | 4 | 0.5 to 0.6 |
| Raspberry Pi 4 (4 GB) | 2 | 10 to 11 |

On a Raspberry Pi 4, more than 2 brought nothing in these measures. Memory is no concern: 4 jobs
used less than 550 MB, on 96 kHz / 24-bit files too.
