# flac-detector (working name)

Tells whether a FLAC file was made from a lossy source (MP3, AAC, Opus, Vorbis).
The answer is **suspect**, never "fake": old recordings and filtered masters can
look the same.

```
flac-detector check ~/Music/Album/
```

## How it works

1. **Cut highs**: average spectrum on a few seconds at several points of the track.
   A sharp low-pass below 20.3 kHz (at 44.1 kHz), or highs sitting on the exact
   rounding-noise floor of the bit depth, is suspect.
2. **Codec grid** (`grid.py`), when the highs told nothing: AAC and Vorbis zero the
   MDCT coefficients they find inaudible. Analysed with the same transform at the
   same block start, a decoded file shows those zeros again; a recording has no
   preferred start. After Derrien et al. (AES 2015, 2019).

Not covered yet: MP3 at high bit rates when it keeps the full band (MP3 uses a
different filter bank).

## Bench

`bench/` rebuilds a set of genuine clips and lossy-made fakes, then scores the
detector. No audio is committed. See `bench/README.md`.
