# Bench

Rebuilds a set of genuine clips and lossy-made fakes, then scores the detector.
Nothing in `bench/data/` is committed.

```
uv run bench/build.py   # ~4 GB, needs ffmpeg (libmp3lame, libopus, aac_at) and oggenc
uv run bench/score.py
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

- **Other formats** (`extra/`, 8 clips each): genuine clips at 48 kHz/24 bits,
  96 kHz/24 bits, mono, 3 seconds, WAV and AIFF, and fakes in the same shapes
  (MP3 at 48 kHz, blown up to 96 kHz, mono, 3 s, WAV; AAC at 48 kHz, AIFF; Opus
  decoded at 48 kHz).

Known limit: noise-shaped dither fills the highs, so a cut is hard to see there
(MP3 192 shaped: 3 of 22).

A genuine clip marked suspect is a false accusation: the target is zero.
