---
title: References
description: The papers, specifications and tools trueflac relies on.
---

trueflac follows ideas from published research and is written from the codec specifications. The
papers below are in the AES E-Library, most of them for members or for purchase: trueflac takes
their idea, not their code.

## Detecting lossy coding in decoded audio

- J. Herre, M. Schug, *Analysis of Decompressed Audio: The "Inverse Decoder"*, AES 109th
  Convention, Los Angeles, paper 5256, 2000.
  [AES E-Library](https://aes.org/publications/elibrary-page/?id=9082)

  Asks whether the coding parameters of an AAC stream can be recovered from the decoded signal, and
  presents a way to do it. The [codec grid](/explain/how-it-works/#2-codec-grid) of trueflac starts
  from this idea.

- S. Moehrs, J. Herre, R. Geiger, *Analysing Decompressed Audio with the "Inverse Decoder":
  Towards an Operative Algorithm*, AES 112th Convention, Munich, paper 5576, 2002.
  [AES E-Library](https://aes.org/publications/elibrary-page/?id=11346)

  The first working inverse decoder, built on MP3.

- J. Lacroix, Y. Prime, A. Remy, O. Derrien, *Lossless Audio Checker: A Software for the Detection
  of Upscaling, Upsampling, and Transcoding in Lossless Musical Tracks*, AES 139th Convention,
  New York, 2015. [AES E-Library](https://aes.org/publications/elibrary-page/?id=17972)

  A detector of lossy sources in lossless files, for listeners: the same aim as trueflac.

- O. Derrien, *Detection of Genuine Lossless Audio Files: Application to the MPEG-AAC Codec*,
  Journal of the Audio Engineering Society, vol. 67, no. 3, pp. 116–123, 2019.
  [AES E-Library](https://aes.org/publications/elibrary/elibrary-page/?id=19892)

  Detects AAC sources from the quantization traces in the MDCT domain, without machine learning,
  and reports no false positive on its test set.

## Codecs

- **MP3**: ISO/IEC 11172-3:1993, *Coding of moving pictures and associated audio for digital
  storage media at up to about 1,5 Mbit/s, Part 3: Audio*, Layer III. The polyphase synthesis window
  was read back from [minimp3](https://github.com/lieff/minimp3), a decoder in the public domain
  (CC0), and the 576 line shapes were checked against it.
- **AAC**: ISO/IEC 13818-7, *Advanced Audio Coding*, which defines the sine and Kaiser-Bessel
  derived (KBD) windows. ffmpeg's AAC encoder uses the KBD window with alpha 4 for long blocks:
  see `ff_kbd_window_init` in
  [libavcodec/aactab.c](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/aactab.c).
- **Vorbis**: Xiph.Org Foundation,
  [*Vorbis I specification*](https://www.xiph.org/vorbis/doc/Vorbis_I_spec.html). Section 4.3.1
  gives the window slope, y = sin(π/2 · sin²((x + 0.5)/n · π)); section 4.2.2 the allowed block
  sizes, from 64 to 8192 samples.

## Tools

- [flac-detective](https://github.com/Guillain-RDCDE/FLAC_Detective) 2.6.1, the reference in the
  [results](/explain/results/).
- [libsndfile](https://libsndfile.github.io/libsndfile/), through
  [soundfile](https://github.com/bastibe/python-soundfile), reads the files.
- [numpy](https://numpy.org/) computes the transforms.
- [ffmpeg](https://ffmpeg.org/), LAME and oggenc build the fakes of the bench.

## Recordings of the bench

Streamed from the [Internet Archive](https://archive.org/) by `bench/build.py`; none is stored in the
repository.

- Nine Inch Nails, *The Slip*, CC BY-NC-SA 3.0.
- Kimiko Ishizaka, *The Open Goldberg Variations*, CC0.
- Six 78 rpm transfers from the [Great 78 Project](https://great78.archive.org/).
