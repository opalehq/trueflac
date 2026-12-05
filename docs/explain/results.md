---
title: Results and limits
description: What trueflac finds on its bench, compared with flac-detective, and what it still misses.
---

These results come from the [bench](/contribute/bench/): 22 genuine clips of 60 seconds (rock,
solo piano, 78 rpm transfers), the same clips encoded with lossy codecs and decoded back, and many
variants. They were measured on 2026-12-05.
[flac-detective](https://github.com/Guillain-RDCDE/FLAC_Detective) 2.6.1, another open source
detector, was run on the same files for reference.

## Genuine files

**No genuine file is flagged**, in every form tried:

| Genuine clips | Flagged | Highest grid contrast |
| --- | --- | --- |
| 44.1 kHz, 16 bits (22) | 0 | 5.8 |
| With a gain change and triangular dither (22) | 0 | 4.7 |
| With a gain change and noise-shaped dither (22) | 0 | 4.5 |
| 48 kHz and 96 kHz, 24 bits; mono; 3 seconds; WAV; AIFF (8 each) | 0 | 4.5 |

A grid is suspect from a contrast of 10.

## Fakes

Files flagged out of 22:

| Source, decoded by ffmpeg to 16 bits | trueflac | flac-detective |
| --- | --- | --- |
| MP3 128 kbit/s | **22** | 4 |
| MP3 192 kbit/s | **22** | 5 |
| MP3 256 kbit/s | **21** | 0 |
| MP3 320 kbit/s | **21** | 0 |
| MP3 V0 | **22** | 0 |
| AAC 256 kbit/s, ffmpeg encoder | **19** | 12 |
| AAC 256 kbit/s, Apple encoder | **18** | 0 |
| Opus 192 kbit/s | **17** | 12 |
| Vorbis q6 | **22** | 21 |
| Time per file, on average | **0.86 s** | about 2.7 s |

Decoders do not all write the same samples, so the bench decodes some fakes in other ways too
(trueflac only):

| Source and decoding | Flagged out of 22 |
| --- | --- |
| MP3 128, triangular dither | 22 |
| MP3 320, triangular dither | 16 |
| MP3 192, noise-shaped dither | 22 |
| MP3 256, 24 bits | 22 |
| AAC ffmpeg, triangular dither | 18 |
| AAC ffmpeg, 24 bits | 22 |
| AAC Apple, noise-shaped dither | 11 |
| Vorbis, triangular dither | 22 |

And in other shapes, 8 clips each: MP3 at 48 kHz 8, MP3 blown up to 96 kHz and 24 bits 6, MP3 in
mono 7, MP3 clips of 3 seconds 8, MP3 in WAV 8, AAC at 48 kHz 7, AAC in AIFF 7, Opus decoded at
48 kHz 8.

## Known limits

- **Opus** is only seen through its cut. It works at 48 kHz, and the resampling back to 44.1 kHz
  blurs its grid.
- **Noise-shaped dither** fills the highs and hides the cut; the grid still finds the MP3, but not
  always the AAC (Apple AAC: 11 of 22).
- **MP3 320 with triangular dither** keeps its highs and blurs its grid: 16 of 22.
- **Very quiet highs** (solo piano) leave little to measure.
- **Lossy at the source**: a phone recording, or a master made from an MP3, is reported suspect,
  and rightly so, even when a shop sells it as lossless.
- **A small bench.** 22 clips cannot cover every style and every encoder. A
  [wrong verdict](https://github.com/opalehq/trueflac/issues/new/choose) is the most useful report:
  it is how the bench grows.
