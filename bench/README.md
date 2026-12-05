# Bench

Rebuilds a set of genuine clips and lossy-made fakes, then scores the detector.
Nothing in `bench/data/` is committed.

```
python bench/build.py   # ~500 MB, needs ffmpeg (libmp3lame, libopus, aac_at) and oggenc
python bench/score.py
```

- **Genuine**: 22 clips of 60 s, streamed from public archive.org items (Nine Inch Nails
  *The Slip*, *Open Goldberg Variations*, six Great 78 transfers), converted to 44.1 kHz/16 bits.
- **Fakes**: each genuine clip encoded with MP3 128/192/256/320/V0 (LAME), AAC 256 (ffmpeg
  and Apple), Opus 192, Vorbis q6, then decoded back to FLAC 44.1/16 by ffmpeg (no dither).
- **Other decoders** (`*_tpdf`, `*_shaped`, `*_24bit`): the same fakes decoded with
  triangular dither, noise-shaped dither (shibata) or to 24 bits, as players and
  converters do.
- **Dithered genuine** (`genuine_tpdf`, `genuine_shaped`): genuine clips with a small
  gain change and dither, as a CD master leaves them. Every `genuine*` group counts
  for false accusations.

Known limit: noise-shaped dither fills the highs, so a cut is hard to see there
(MP3 192 shaped: 3 of 22).

A genuine clip marked suspect is a false accusation: the target is zero.
