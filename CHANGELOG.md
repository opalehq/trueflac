# Changelog

## [0.2.1](https://github.com/opalehq/trueflac/compare/v0.2.0...v0.2.1) (2026-12-23)

### Bug Fixes

* **detector:** smooth clicks away before the grid search ([3d0f111](https://github.com/opalehq/trueflac/commit/3d0f1110ef37891d02e14a64127708b8612df2ad)), closes [#23](https://github.com/opalehq/trueflac/issues/23)

# [0.2.0](https://github.com/opalehq/trueflac/compare/v0.1.2...v0.2.0) (2026-12-20)

### Features

* **cli:** analyze several files at once with --jobs ([1139935](https://github.com/opalehq/trueflac/commit/11399359daa288f17910e9e36dbc52e22d4162c1))
* **detector:** tell the resolution the content really has ([d6c5776](https://github.com/opalehq/trueflac/commit/d6c5776882a85804cd87d9c12a3fbd49b55e0ee1))

### Performance Improvements

* **detector:** compute the block grid search without copies ([be4ad6a](https://github.com/opalehq/trueflac/commit/be4ad6a47168493716c6bf9a8bbf251751eb8575))

## [0.1.2](https://github.com/opalehq/trueflac/compare/v0.1.1...v0.1.2) (2026-12-07)

### Performance Improvements

* **detector:** compute the MP3 grid with one FFT per line shape ([4e93325](https://github.com/opalehq/trueflac/commit/4e9332547904cafbdca98b1390b0695829b5f9fb))

## [0.1.1](https://github.com/opalehq/trueflac/compare/v0.1.0...v0.1.1) (2026-12-05)

### Bug Fixes

* **release:** show the logo and the links of the readme on PyPI ([6dc6125](https://github.com/opalehq/trueflac/commit/6dc6125743ff09a9a5941f15a73e6e5c8e6a3ec1))

# [0.1.0](https://github.com/opalehq/trueflac/compare/v0.0.0...v0.1.0) (2026-12-05)

* feat(detector)!: return structured verdicts and accept a cancel check ([41f3316](https://github.com/opalehq/trueflac/commit/41f33162f0365a0c1d4221d0ddd0cfdf0bc65feb))

### Bug Fixes

* **detector:** look for a cut only in the CD band ([8dd478f](https://github.com/opalehq/trueflac/commit/8dd478f0a1cdc65720bcc2a901504e5ac121f070))

### Features

* **bench:** add dithered and 24-bit decodes, and dithered genuine clips ([94890f5](https://github.com/opalehq/trueflac/commit/94890f544a45f8f6afcbd01ca382da3be63aa31b))
* **bench:** add hi-res, mono, short, WAV and AIFF clips ([5399354](https://github.com/opalehq/trueflac/commit/539935472187c0641f120dc5aeaf8b4b321c4308))
* **bench:** rebuild and score genuine and lossy-made clips ([585d72a](https://github.com/opalehq/trueflac/commit/585d72a6c88010e0f080a1616afc701bcb6fab35))
* **bench:** show the highest grid contrast of each group ([2142b05](https://github.com/opalehq/trueflac/commit/2142b05c543e109c72d7740fbf7a7d3f61844e53))
* **cli:** add --version ([6723a43](https://github.com/opalehq/trueflac/commit/6723a4382b9a84fd1b811135d1a3267368704170))
* **detector:** add AAC's KBD window to the codec grid ([987365a](https://github.com/opalehq/trueflac/commit/987365aea07f3f15a1469a10261c343b063ad089))
* **detector:** find the block grid of AAC and Vorbis encoders ([c9b2f0d](https://github.com/opalehq/trueflac/commit/c9b2f0d4a823fa5a5df4d804d8d3e6a55df78423))
* **detector:** find the granule grid of MP3 encoders ([4572869](https://github.com/opalehq/trueflac/commit/4572869d683391ef2c05a34a262808c7c605edae))
* **detector:** flag highs cut by a lossy encoder ([a7fbce5](https://github.com/opalehq/trueflac/commit/a7fbce5557d66ca68819ee5144b6ee85cada4d04))
* **detector:** see through dither and 24-bit decoding ([d9af276](https://github.com/opalehq/trueflac/commit/d9af27679e64fd2e5f3e084187c271efbd744c73))

### Performance Improvements

* **detector:** confirm only the two leading grid candidates ([2e87724](https://github.com/opalehq/trueflac/commit/2e877243640be7e1f37078186a4e29b08ecc26c5))

### BREAKING CHANGES

* Verdict lost reason and drop_db; status is a Status.
