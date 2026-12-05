# flac-detector (working name)

Tells whether a FLAC file was made from a lossy source (MP3, AAC, Opus, Vorbis).
The answer is **suspect**, never "fake": old recordings and filtered masters can
look the same.

```
flac-detector check ~/Music/Album/
```

## How it works

- **v0 (now)**: average spectrum on a few seconds at several points of the track;
  a sharp low-pass well below Nyquist (16 kHz, 19 kHz, 20 kHz...) is suspect.
- **v1 (planned)**: traces of the MP3 encoder in the spectrum (Derrien, AES 2015/2019)
  for the high bit rates a cutoff misses.

## Bench

`bench/` rebuilds a set of genuine clips and lossy-made fakes, then scores the
detector. No audio is committed. See `bench/README.md`.
