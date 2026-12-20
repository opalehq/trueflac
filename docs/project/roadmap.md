---
title: Roadmap
description: What trueflac may do next.
---

Ideas, in no promised order. A [discussion in an issue](https://github.com/opalehq/trueflac/issues/new/choose)
comes before any of them.

- **A larger bench**: more genuine music, from more styles and eras, and fakes from more encoders
  and converters. Wrong verdicts reported by users are the best source.
- **Opus through its own grid**, measured before the resampling back to 44.1 kHz.
- **Noise-shaped AAC**: the case where trueflac misses the most fakes today.
- **A cut in one element of the mix**: a sample or a synth band-limited inside a genuine master,
  which the cut rule takes for a lossy file.
- **Clipping**: it can raise the AAC/Vorbis grid contrast of a genuine file.
- **Fake high resolution, harder cases**: a 48 kHz file made from a CD, a 192 kHz file made from
  96 kHz, and a CD resampled to 96 kHz told as 16 bits (today only its sample rate is found).
- **Speed**: a quicker first pass over a whole library (several files at once and a faster grid
  came in 0.2).
