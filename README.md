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
2. **Codec grid**, when the highs told nothing: encoders zero the coefficients they
   find inaudible. Analysed with the same transform at the same block start, a
   decoded file shows those zeros again; a recording has no preferred start.
   `mp3grid.py` rebuilds the 576 line shapes of an MP3 granule (polyphase bank +
   MDCT 36); `grid.py` uses the MDCT 2048 of AAC and Vorbis. Two parts of the
   track, measured apart, must point at the same start. After Derrien et al.
   (AES 2015, 2019).

Known limits: noise-shaped dither can hide the cut of an AAC; Opus is only seen
through its cut (it is resampled from 48 kHz, which blurs its grid).

## Credits

The MP3 synthesis window (ISO/IEC 11172-3) was read back from
[minimp3](https://github.com/lieff/minimp3) (CC0), and the line shapes checked
against it.

## Bench

`bench/` rebuilds a set of genuine clips and lossy-made fakes, then scores the
detector. No audio is committed. See `bench/README.md`.
