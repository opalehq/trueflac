---
title: How it works
description: The two clues trueflac looks for, the cut highs and the codec grid, and the thresholds that keep genuine files safe.
---

trueflac reads the decoded samples of a file and looks for two traces that a lossy encoder leaves
behind, in this order:

1. **Cut highs**, on the average spectrum. Quick, and enough for most MP3 and AAC files.
2. **Codec grid**, when the highs tell nothing: the block grid of an MP3, AAC or Vorbis encoder.

The first clue found makes the file suspect; the search stops there.

On the same reads, it also tells the [real resolution](#3-real-resolution) of the content, a CD
blown up to 24 bits or 96 kHz for instance. That never changes the status.

## 1. Cut highs

An encoder spends its bits where the ear hears them. Above a low-pass frequency that depends on
its settings (about 16 kHz for an MP3 at 128 kbit/s, 19 to 20 kHz at 256 or 320 kbit/s), it throws
the sound away. Decoded, the file holds nothing there but the rounding noise of its bit depth.

trueflac averages the spectrum of eight segments of four seconds spread over the track (an FFT of
8192 samples, silent passages left out). Two shapes make a cut:

- **A cliff**: the level falls by at least 30 dB within 600 Hz, and the spectrum stays flat above
  that point.
- **A dead band**: the highs sit exactly on the rounding floor of the file's bit depth (within
  3 dB). A recording, even a 78 rpm transfer or a quiet piano, keeps a little noise of its own
  above that floor. When a decoder adds dither, the floor rises by about 5 dB; trueflac then
  allows 6.5 dB, but only after a fall of at least 6 dB over the last 500 Hz. Genuine files never
  fall more than 1.5 dB there.

A cut is **suspect below 20.3 kHz** (92 % of the 22.05 kHz limit of a CD). Some CD masters are
filtered at 20.8 to 21 kHz: those stay ok. The search stops at 22.05 kHz, so a lossy file
resampled to 96 kHz is judged on its audible band, not on the images of the resampler.

## 2. Codec grid

Some encoders keep the highs: MP3 V0 and 320 kbit/s, AAC at 256 kbit/s, Vorbis. Their trace is
elsewhere.

An encoder cuts the sound into blocks, moves each block to frequencies with a fixed transform,
and quantizes the coefficients: many of them, judged inaudible, become exactly zero. The decoder
runs the inverse transform. So, when the decoded file is analyzed again **with the same transform,
at the same block start**, those zeros come back. At any other start they are smeared over all the
coefficients. A recording has no preferred start: every start looks the same.

This follows the idea of the "inverse decoder" of Herre and Schug, and of the detectors of Derrien and
his co-authors (see [References](/explain/references/)). trueflac applies it this way:

- **Every start is tried**: the 576 starts of an MP3 granule, the 1024 starts of an AAC or Vorbis
  block. For each, trueflac counts the coefficients under several limits of "zero" (the rounding
  floor of the file, then 2⁻¹⁹, 2⁻¹⁷ and 2⁻¹⁵ for AAC and Vorbis, 2⁻¹⁸ to 2⁻¹³ for MP3: a 24-bit
  or dithered decode does not land exactly on the floor).
- **The contrast** is how far the best start stands above all the others, in robust deviations
  (median and median absolute deviation). Genuine music has stayed at 7.3 or below (a
  synthetic gong reached 9.8 through one click, 4.4 once clicks are smoothed away); a grid is
  **suspect from 10**.
- **Two places must agree.** The measure is taken at 35 % and 65 % of the track, separately. A grid
  counts only when both places find the same start (to 128 samples for Vorbis, whose short blocks
  shift its grid). A chance peak lands anywhere; a codec grid stays put.
- **Clicks are smoothed away first.** An isolated click (one sample jumping, from a glitch or a
  record) mimics a block edge: the start that lays a block edge on it keeps the most zeros. In
  quiet or band-limited music, one click reached a contrast of 17 to 26, and two clicks at the same
  place of the grid in both places made a genuine file suspect. A click is a jump of the second
  difference 50 times the spread of the excerpt and 8 times anything within 64 samples around it
  (music stayed under 3, clicks above 24); trueflac replaces it with a straight line over
  7 samples before the search. On the bench and on 358 genuine tracks, no verdict changed but
  for the clicked test files; only one genuine track had such a click (an EBU SQAM gong).
- **High rates count up to 21 kHz.** From 88.2 kHz up, the AAC and Vorbis grid only counts the
  coefficients from 3 to 21 kHz: above, a CD blown up to 96 kHz holds next to nothing, where any
  click stands out.

### The transforms

- **MP3** (MPEG-1 Layer III) codes each granule of 576 lines through two stages: a polyphase filter
  bank of 32 bands, then an 18-point MDCT in each band, with alias butterflies between them.
  trueflac rebuilds the 576 line shapes from the standard (the polyphase window, the MDCT with its
  sine window, the butterflies and the frequency inversion of odd bands) and projects the track on
  them. The shapes were checked against the [minimp3](https://github.com/lieff/minimp3) decoder:
  they match to 2 × 10⁻⁷. Projecting on a shape at every start is a correlation, so trueflac
  computes it with one FFT per shape, for all 576 starts at once: about 40 times fewer operations
  than one projection per start, with the same verdicts on the whole bench.
- **AAC and Vorbis** use a 2048-point MDCT, moved by 1024 samples. trueflac computes it at every
  start through a quarter-length FFT, with the three windows their encoders use: the sine window
  (which fits Apple's AAC encoder best on the bench), the Kaiser-Bessel derived window with alpha 4 (ffmpeg's AAC encoder), and
  the Vorbis power window. The window that fits best also names the codec.

MP3 is tried first; AAC and Vorbis only when MP3 is not suspect.

## 3. Real resolution

Apart from the lossy checks, trueflac tells the resolution the content really has
(`source_sample_rate` and `source_bit_depth`). It never changes the status: a CD blown up to 96 kHz
holds nothing lossy. Both values only go below the file's when the file proves it.

### Bit depth

On the same segments as the spectrum:

- **Unused low bits.** A CD padded to 24 bits leaves its 8 lowest bits at zero in every sample.
- **A 16-bit grid.** After a gain change, even with some dither, the samples of a 16-bit source
  still sit on a regular grid, its step about 256 times the gain (in 24-bit steps). The histogram
  of the small values shows it as one strong line in its Fourier transform: the CD clips of the
  bench reach 0.9 and more with gains from 0.5 to 1.9; genuine 24-bit recordings stay at 0.01 or
  below. trueflac answers 16 from 0.25.

A resampled CD keeps no grid: every sample is computed again. Its bit depth stays the file's; its
sample rate gives it away.

### Sample rate

From 88.2 kHz up, on the typical spectrum: the median of each frame's power rather than the mean,
because a few clipped samples splatter energy over every frequency and would fill the gap.

- **A wall above 22.05 kHz.** When the level just under 22.05 kHz is 40 dB or more above the band
  from 23.5 to 34 kHz, the content stopped there: trueflac answers 44100, or 48000 when the music
  still reaches 21.5 to 23 kHz. Genuine 96 kHz recordings of the bench fall by 31 dB at most;
  converted CDs, by 45 dB and more.
- **Images.** A converter without a filter (each sample repeated) mirrors the music around
  22.05 kHz; a mirror correlation of 0.9 with content well above the floor gives 44100.

A 48 kHz file is answered 48000: genuine 48 kHz recorders already stop near 21.8 kHz, so a CD at
48 kHz looks the same. A dull source (a 78 rpm transfer) leaves nothing under 22.05 kHz to prove a
wall, so its rate stays the file's.

## What it costs

On an Apple Silicon Mac, about 1.3 s for a genuine track, the longest case since every test runs,
and less for a suspect one. The grid search works on short excerpts (16 blocks or 12 granules at
each of the two places), whatever the length of the track.

## What was tried and dropped

- **Counting holes in a short-time spectrum**: the window leaks energy into the zeros, and a genuine
  78 rpm transfer showed as many holes as most fakes.
- **Highs folding to mono** (the side channel vanishing in the highs, as joint stereo does): it did
  not separate genuine files from fakes on the bench.
- **Confirming only the best grid candidate** at the second place: faster, but it lost 8 of about
  370 detections on the bench. trueflac confirms the best three.
