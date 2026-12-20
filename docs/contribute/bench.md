---
title: The bench
description: How the bench of genuine and lossy-made files is built, and how to score trueflac on it.
---

Every threshold of trueflac was set on the bench, and a change to the detection is only accepted
when the bench says so. It rebuilds its files from public recordings: no audio is stored in the
repository.

## Running it

The bench needs [ffmpeg](https://ffmpeg.org/) with `libmp3lame`, `libopus` and, on macOS,
`aac_at` (Apple's AAC encoder), and `oggenc` for Vorbis. On macOS:

```sh
brew install ffmpeg vorbis-tools
uv run bench/build.py   # once: about 4 GB in bench/data/, about 20 minutes
uv run bench/score.py   # about 8 minutes
```

`build.py` skips the files that already exist, so it can be run again after a change to the list.

The high-resolution part is built apart, as it streams 52 clips from the Internet Archive and uses
[soxr](https://github.com/dofuuz/python-soxr) as a second resampler:

```sh
uv run --with soxr bench/build.py --hires   # about 1 GB in bench/data/hires/
```

`score.py` scores it when `bench/data/hires/` exists.

## What it holds

- **Genuine**: 22 clips of 60 seconds, streamed from the Internet Archive and converted to
  44.1 kHz/16 bits: 10 from Nine Inch Nails, *The Slip*, 6 from Kimiko Ishizaka, *The Open
  Goldberg Variations*, and 6 transfers of 78 rpm discs from the Great 78 Project. Rock, solo piano
  and old recordings: three ways for the highs to be quiet.
- **Fakes**: each genuine clip encoded with MP3 128, 192, 256 and 320 kbit/s and V0 (LAME), AAC
  256 kbit/s (ffmpeg's and Apple's encoders), Opus 192 kbit/s and Vorbis q6, then decoded back to
  FLAC 44.1 kHz/16 bits by ffmpeg, without dither.
- **Other decoders**: the same fakes decoded with triangular dither, noise-shaped dither or to
  24 bits, as players and converters do.
- **Dithered genuine**: the genuine clips with a small gain change and dither, as a CD master leaves
  them.
- **Other formats**, 8 clips each: genuine clips at 48 and 96 kHz in 24 bits, in mono, of
  3 seconds, in WAV and in AIFF, and fakes in the same shapes. The 48 and 96 kHz "genuine" clips
  are CD clips converted: genuine for the lossy checks, not for the resolution.
- **High resolution** (`hires/`): 52 genuine 24-bit clips of 30 seconds from 26 concerts of the
  [Live Music Archive](https://archive.org/details/etree), recorded at 44.1, 48 and 96 kHz on
  different recorders and kept bit for bit. Then fakes, 8 clips each: CD clips padded to 24 bits,
  with a gain change, with dither; CD clips resampled to 88.2, 96 and 192 kHz (ffmpeg, a wide
  ffmpeg filter, soxr, and plain sample repetition); 96 kHz recordings brought to CD quality or to
  48 kHz and back; 48 kHz recordings converted to 96 kHz. `HIRES_EXPECTED` in `build.py` gives
  the real resolution of each group. One concert sold as 96 kHz (Sara Watkins, 2009) shows a wall
  near 25 kHz, the mark of a 48 kHz recording converted: it is kept apart, in `lma_doubtful`.

## Reading the score

```text
group             suspect  total   cutoffs (kHz)
genuine                 0     22   max grid   5.8   []
mp3_128                22     22   max grid  63.0   [13.5, 14.8, 14.9, ...]
opus_192               17     22   max grid   4.5   [20.0, 20.0, 20.0, ...]
```

For each group: the files flagged, the highest grid contrast, and the cuts found. Under it,
`FALSE ACCUSATION` lines name the genuine files flagged and `missed` lines the fakes that passed.
The last line gives the time per file.

With `hires/`, a second table gives, for each group, how many files got the right sample rate and
the right bit depth. `below the truth` lines name a file given a lower resolution than it has.
`genuine_lma` must stay at 52 of 52 on both, with no such line.

**Every `genuine*` group must stay at 0.** A genuine clip flagged is a false accusation, and it
weighs more than any number of fakes caught. A pull request that changes the detection gives the
score before and after.

The current results are on [Results and limits](/explain/results/).
