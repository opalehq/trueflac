"""Rebuild the bench: genuine 60 s clips from archive.org, then lossy-made fakes.

Needs ffmpeg (with libmp3lame, libopus; aac_at on macOS) and oggenc.
Usage: python bench/build.py   (writes bench/data/, ~4 GB)

High resolution (data/hires/, ~1 GB): `uv run --with soxr bench/build.py --hires`.
"""

from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

DATA = Path(__file__).parent / "data"
GENUINE = DATA / "genuine"
FAKES = DATA / "fakes"

# Public items on archive.org. (identifier, max tracks)
SOURCES = [
    ("nine_inch_nails_the_slip", 10),
    ("OpenGoldbergVariations", 6),
    ("78_house-of-the-rising-sun_josh-white-and-his-guitar_gbia0001628b", 1),
    ("78_brass-tracks_the-new-concert-orchestra-andrew-basil_gbia3017256b", 1),
    ("78_cuban-rhythms_hotel-nacional-orchestra-beltran_gbia0002479", 1),
    ("78_tarantella-venezia-e-napoli_berliner-philharmoniker-franz-liszt-erich-kleiber_gbia7027161a", 1),
    ("78_mr-sandman_the-chordettes-archie-bleyer-pat-ballard-archie-ballard_gbia0017988b", 1),
    ("78_rebild-schottish_bror-kalles-kapel-harry-jensen_gbia7023676a", 1),
]

# name -> ffmpeg encoder args (output extension)
CODECS = {
    "mp3_128": (["-c:a", "libmp3lame", "-b:a", "128k"], "mp3"),
    "mp3_192": (["-c:a", "libmp3lame", "-b:a", "192k"], "mp3"),
    "mp3_256": (["-c:a", "libmp3lame", "-b:a", "256k"], "mp3"),
    "mp3_320": (["-c:a", "libmp3lame", "-b:a", "320k"], "mp3"),
    "mp3_v0": (["-c:a", "libmp3lame", "-q:a", "0"], "mp3"),
    "aac_256": (["-c:a", "aac", "-b:a", "256k"], "m4a"),
    "aac_apple_256": (["-c:a", "aac_at", "-b:a", "256k"], "m4a"),
    "opus_192": (["-c:a", "libopus", "-b:a", "192k"], "opus"),
    "vorbis_q6": (None, "ogg"),  # oggenc: Homebrew ffmpeg has no libvorbis
}

# Plain decoding: ffmpeg to 16 bits, no dither.
PLAIN_DECODE = ["-ar", "44100", "-sample_fmt", "s16"]
# Other decoders, as players and converters do it: group -> (codec, decode args)
VARIANTS = {
    "mp3_128_tpdf": ("mp3_128", ["-af", "aresample=44100:dither_method=triangular", "-sample_fmt", "s16"]),
    "mp3_320_tpdf": ("mp3_320", ["-af", "aresample=44100:dither_method=triangular", "-sample_fmt", "s16"]),
    "aac_256_tpdf": ("aac_256", ["-af", "aresample=44100:dither_method=triangular", "-sample_fmt", "s16"]),
    "vorbis_q6_tpdf": ("vorbis_q6", ["-af", "aresample=44100:dither_method=triangular", "-sample_fmt", "s16"]),
    "mp3_192_shaped": ("mp3_192", ["-af", "aresample=44100:dither_method=shibata", "-sample_fmt", "s16"]),
    "aac_apple_256_shaped": ("aac_apple_256", ["-af", "aresample=44100:dither_method=shibata", "-sample_fmt", "s16"]),
    "mp3_256_24bit": ("mp3_256", ["-ar", "44100", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"]),
    "aac_256_24bit": ("aac_256", ["-ar", "44100", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"]),
}


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def flac_urls(identifier: str, limit: int) -> list[tuple[str, str, float]]:
    with urllib.request.urlopen(f"https://archive.org/metadata/{identifier}") as r:
        meta = json.load(r)
    files = [f for f in meta["files"] if f["name"].lower().endswith(".flac") and f.get("source") == "original"]
    files.sort(key=lambda f: f["name"])
    out = []
    for f in files[:limit]:
        url = f"https://archive.org/download/{identifier}/{urllib.request.quote(f['name'])}"
        out.append((url, f["name"], float(f.get("length", 0) or 0)))
    return out


def clip_name(identifier: str, filename: str) -> str:
    stem = Path(filename).stem.replace(" ", "_")
    return f"{identifier[:20]}__{stem[-40:]}.flac"


def build_genuine() -> None:
    GENUINE.mkdir(parents=True, exist_ok=True)
    for identifier, limit in SOURCES:
        for url, name, length in flac_urls(identifier, limit):
            out = GENUINE / clip_name(identifier, name)
            if out.exists():
                continue
            start = max(0.0, length / 2 - 30) if length > 70 else 0.0
            print("clip", out.name, flush=True)
            run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    str(start),
                    "-t",
                    "60",
                    "-i",
                    url,
                    "-vn",
                    "-ac",
                    "2",
                    "-ar",
                    "44100",
                    "-sample_fmt",
                    "s16",
                    "-map_metadata",
                    "-1",
                    str(out),
                ]
            )


# Genuine clips as a CD master leaves them: a small gain change, then dither.
GENUINE_VARIANTS = {
    "genuine_tpdf": ["-af", "volume=0.94,aresample=44100:dither_method=triangular", "-sample_fmt", "s16"],
    "genuine_shaped": ["-af", "volume=0.94,aresample=44100:dither_method=shibata", "-sample_fmt", "s16"],
}


def build_genuine_variants() -> None:
    for group, args in GENUINE_VARIANTS.items():
        folder = DATA / group
        folder.mkdir(parents=True, exist_ok=True)
        for clip in sorted(GENUINE.glob("*.flac")):
            out = folder / clip.name
            if not out.exists():
                run(["ffmpeg", "-y", "-i", str(clip), "-vn", *args, str(out)])
        print("genuine", group, len(list(folder.glob("*.flac"))), flush=True)


def encode(clip: Path, codec: str, lossy: Path) -> None:
    args, _ = CODECS[codec]
    if args is None:
        run(["oggenc", "-Q", "-q", "6", "-o", str(lossy), str(clip)])
    else:
        run(["ffmpeg", "-y", "-i", str(clip), "-vn", *args, str(lossy)])


def build_fakes() -> None:
    clips = sorted(GENUINE.glob("*.flac"))
    groups = {name: (name, PLAIN_DECODE) for name in CODECS} | VARIANTS
    with tempfile.TemporaryDirectory() as tmp:
        for group, (codec, decode) in groups.items():
            folder = FAKES / group
            folder.mkdir(parents=True, exist_ok=True)
            for clip in clips:
                out = folder / clip.name
                if out.exists():
                    continue
                lossy = Path(tmp) / f"x.{CODECS[codec][1]}"
                encode(clip, codec, lossy)
                run(["ffmpeg", "-y", "-i", str(lossy), "-vn", *decode, str(out)])
            print("fakes", group, len(list(folder.glob("*.flac"))), flush=True)


# Other formats, from 8 varied genuine clips (data/extra/<group>/).
EXTRA = DATA / "extra"
S16 = ["-sample_fmt", "s16"]
S24 = ["-sample_fmt", "s32", "-bits_per_raw_sample", "24"]
# group -> (lossy codec or None for genuine, args before encoding, decode args, extension)
EXTRA_GROUPS = {
    "genuine_48k_24bit": (None, ["-af", "aresample=48000"], S24, "flac"),
    "genuine_96k_24bit": (None, ["-af", "aresample=96000"], S24, "flac"),
    "genuine_mono": (None, ["-ac", "1"], S16, "flac"),
    "genuine_3s": (None, ["-t", "3"], S16, "flac"),
    "genuine_wav": (None, [], S16, "wav"),
    "genuine_aiff": (None, [], S16, "aiff"),
    "mp3_256_48k": ("mp3_256", ["-ar", "48000"], ["-ar", "48000", *S16], "flac"),
    "aac_256_48k": ("aac_256", ["-ar", "48000"], ["-ar", "48000", *S16], "flac"),
    "opus_192_48k": ("opus_192", [], ["-ar", "48000", *S16], "flac"),
    "mp3_256_96k_24bit": ("mp3_256", [], ["-af", "aresample=96000", *S24], "flac"),
    "mp3_192_mono": ("mp3_192", ["-ac", "1"], S16, "flac"),
    "mp3_256_3s": ("mp3_256", ["-t", "3"], S16, "flac"),
    "mp3_320_wav": ("mp3_320", [], S16, "wav"),
    "aac_256_aiff": ("aac_256", [], S16, "aiff"),
}


def build_extra() -> None:
    clips = sorted(GENUINE.glob("*.flac"))[::3][:8]
    with tempfile.TemporaryDirectory() as tmp:
        for group, (codec, before, decode, ext) in EXTRA_GROUPS.items():
            folder = EXTRA / group
            folder.mkdir(parents=True, exist_ok=True)
            for clip in clips:
                out = folder / f"{clip.stem}.{ext}"
                if out.exists():
                    continue
                source = Path(tmp) / "source.flac"
                run(["ffmpeg", "-y", "-i", str(clip), "-vn", *before, str(source)])
                if codec is None:
                    run(["ffmpeg", "-y", "-i", str(source), *decode, str(out)])
                    continue
                lossy = Path(tmp) / f"x.{CODECS[codec][1]}"
                encode(source, codec, lossy)
                run(["ffmpeg", "-y", "-i", str(lossy), "-vn", *decode, str(out)])
            print("extra", group, len(list(folder.iterdir())), flush=True)


# High resolution (data/hires/<group>/): files whose real resolution is known,
# for the source_sample_rate / source_bit_depth rules. Genuine 24-bit live
# recordings of the Live Music Archive (archive.org, collection etree), made at
# 44.1, 48 or 96 kHz by their tapers: (identifier, files).
LMA = [
    ("NRPS2012-03-08.flac2496", ["NRPS2012-03-08set1t10.flac", "NRPS2012-03-08set1t11.flac"]),
    (
        "alabamashakes2016-12-12.alabamashakes2016-12-12.flac24",
        ["alabamashakes2016-12-12t10.flac", "alabamashakes2016-12-12t11.flac"],
    ),
    ("dbt2008-03-26.flac2496", ["dbt2008-03-26t13.flac", "dbt2008-03-26t14.flac"]),
    ("decemberists2009-05-20.km140.flac24", ["decemberists2009-05-20d1t16.flac", "decemberists2009-05-20d1t17.flac"]),
    (
        "eo2016-05-19.cmc621xt.sbd.matrix.flac24",
        ["eo2016-05-19.cmc621xt.sbd.matrix-t05.flac", "eo2016-05-19.cmc621xt.sbd.matrix-t06.flac"],
    ),
    ("fgcu2025-04-24.mk41v.flac24", ["fgcu2025-04-24s1t07.flac", "fgcu2025-04-24s1t08.flac"]),
    # An analog cassette transferred at 96 kHz: genuine 96 kHz, no highs above ~16 kHz.
    ("gd1977-09-03.aud.102409.flemming.berger.flac24", ["gd77-09-03d1t09.flac", "gd77-09-03d2t01.flac"]),
    (
        "glenphillips2007-02-24.late.flac24",
        ["glenphillips2007-02-24.late.t09.flac", "glenphillips2007-02-24.late.t10.flac"],
    ),
    ("gptn2008-09-25.flac24", ["gptn2008-09-25t10.flac", "gptn2008-09-25t11.flac"]),
    (
        "jrad2016-12-30.cmc621.cmc641vxt.sbd.matrix.flac24",
        [
            "jrad2016-12-30.cmc621.cmc641vxt.sbd.matrix-s1t12.flac",
            "jrad2016-12-30.cmc621.cmc641vxt.sbd.matrix-s1t13.flac",
        ],
    ),
    ("maroon5-2007-10-02.4023.flac24", ["maroon5-2007-10-02t09.flac", "maroon5-2007-10-02t10.flac"]),
    ("nathanson2008-06-26.mkh8040st.flac24", ["nathanson2008-06-26t08.flac", "nathanson2008-06-26t09.flac"]),
    (
        "nbr3pm2021-09-11.schoeps_mk22_mk4v_sbd_matrix_flac24",
        [
            "neighbor2021-09-11.mk22.mk4v.sbd.matrix.sxr4+.s1t06.flac",
            "neighbor2021-09-11.mk22.mk4v.sbd.matrix.sxr4+.s1t07.flac",
        ],
    ),
    # Declared 96 kHz, but both tracks stop at a wall near 25 kHz with only a floor
    # above: probably made at 48 kHz, then converted. Kept apart (lma_doubtful).
    ("swatkins2009-05-07.flac24", ["swatkins2009-05-07d1t18.flac", "swatkins2009-05-07d1t19.flac"]),
    ("bw2019-03-30.peluso.flac24", ["bobweir2019-03-30s2t01.flac", "bobweir2019-03-30s2t02.flac"]),
    ("dso2019-10-31.aud.c480b.ck63.mkh8040.nico11104.flac24", ["12 Casey Jones.flac", "13 Playin' in the Band.flac"]),
    ("gybe2015-04-07.aud.flac24", ["gybe2015-04-07.aud.flac24_T04.flac", "gybe2015-04-07.aud.flac24_T05.flac"]),
    ("skb2004-03-27.flac24", ["skb2004-03-27d1t06.flac", "skb2004-03-27d2t01.flac"]),
    ("snarkypuppy2013-03-30.bsc2.flac24", ["snarkypuppy2013-03-30t08.flac", "snarkypuppy2013-03-30t09.flac"]),
    ("tr32008-01-19.akg-c480b.tetzeli.xxxxx.flac24", ["tr3_2008-01-19t11.flac", "tr3_2008-01-19t12.flac"]),
    # A promo tape transferred at 48 kHz: genuine 48 kHz, tape-limited highs.
    ("tsp1993-07-04.sbd.ana.promo.flac24", ["tsp1993-07-04t08.flac", "tsp1993-07-04t09.flac"]),
    ("turkuaz2021-07-03.travitz.litz.schoepsCMC64v.flac24", ["turkuaz2021-07-03t07.flac", "turkuaz2021-07-03t08.flac"]),
    (
        "ween2021-10-31.telefunken.m60.card.flac24",
        ["ween2021-10-31-telefunken-m60-t19.flac", "ween2021-10-31-telefunken-m60-t20.flac"],
    ),
    (
        "yarn2014-02-16.dpa4022.mixpred.dr40.cd2go.flac24",
        ["yarn2014-02-16t11.dpa4022.mixpred.dr40.flac", "yarn2014-02-16t12.dpa4022.mixpred.dr40.flac"],
    ),
    (
        "JohnButlerTrio2010-04-28.zenith.aud.flac24",
        ["11-TreatYoMama.flac", "12-AcrossTheUniverseTheBeatlescoverfeat.RobertFrancis.flac"],
    ),
    ("duo2009-04-08.flac24", ["marco2009-04-08d1t09.flac", "marco2009-04-08d1t10.flac"]),
    ("lf2019-03-13.mrsoul_FLAC24", ["LittleFeat2019-03-13s1t08.flac", "LittleFeat2019-03-13s1t09.flac"]),
]
DOUBTFUL = {"swatkins2009-05-07.flac24"}
HIRES = DATA / "hires"
HIRES_SECONDS = 30
# group -> (source sample rate, source bit depth) the content really has;
# None: the file's own values (genuine).
HIRES_EXPECTED = {
    "genuine_lma": (None, None),
    "lma_doubtful": (48000, 24),  # what the spectrum shows, not what the taper declared
    # A CD (44.1 kHz / 16 bits) blown up to 24 bits.
    "cd_pad24": (44100, 16),  # zeros appended to each sample
    "cd_gain24": (44100, 16),  # a gain change after the 16 bits
    "cd_dither24": (44100, 16),  # a gain change and 24-bit dither
    # A CD blown up to a higher rate, by several resamplers.
    "cd_up88_swr": (44100, 16),
    "cd_up96_swr": (44100, 16),
    "cd_up192_swr": (44100, 16),
    "cd_up96_swr_wide": (44100, 16),  # filter open up to 99 % of the old Nyquist
    "cd_up96_soxr": (44100, 16),
    "cd_up88_hold": (44100, 16),  # each sample repeated: images of the music above 22 kHz
    # Genuine hi-res made smaller, then blown up again.
    "lma96_cd_up96": (44100, 16),  # 96 kHz master -> CD (dithered) -> 96 kHz / 24 bits
    "lma96_48_up96": (48000, 24),  # 96 -> 48 -> 96 kHz, 24 bits all along
    "lma48_up96": (48000, 24),
}


def _flacs(folder: Path) -> list[Path]:
    """The FLAC files of a folder, without the `._*` files macOS writes on exFAT disks."""
    return sorted(p for p in folder.glob("*.flac") if not p.name.startswith("._"))


def _seconds(value: str | float | None) -> float:
    """archive.org gives lengths as seconds or as "mm:ss"."""
    if value is None:
        return 0.0
    parts = str(value).split(":")
    return sum(float(p) * 60**i for i, p in enumerate(reversed(parts)))


def build_lma_clips() -> list[Path]:
    """30 s from the middle of each LMA track, bit for bit (no conversion).

    Returns the genuine clips only; the doubtful show goes to lma_doubtful."""
    for identifier, names in LMA:
        folder = HIRES / ("lma_doubtful" if identifier in DOUBTFUL else "genuine_lma")
        folder.mkdir(parents=True, exist_ok=True)
        if all((folder / clip_name(identifier, name)).exists() for name in names):
            continue
        with urllib.request.urlopen(f"https://archive.org/metadata/{identifier}") as r:
            lengths = {f["name"]: _seconds(f.get("length")) for f in json.load(r)["files"]}
        for name in names:
            out = folder / clip_name(identifier, name)
            if out.exists():
                continue
            url = f"https://archive.org/download/{identifier}/{urllib.parse.quote(name)}"
            start = max(0.0, lengths.get(name, 0) / 2 - HIRES_SECONDS / 2)
            part = out.with_name(out.name + ".part")  # a failed run leaves no .flac that looks done
            run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    str(start),
                    "-t",
                    str(HIRES_SECONDS),
                    "-i",
                    url,
                    "-vn",
                    *S24,
                    # After a seek the first frame can be tiny, and ffmpeg's FLAC
                    # encoder would take that size for every frame and refuse it.
                    "-frame_size",
                    "4096",
                    "-map_metadata",
                    "-1",
                    "-f",
                    "flac",
                    str(part),
                ]
            )
            part.replace(out)
    for group in ("genuine_lma", "lma_doubtful"):
        print("hires", group, len(_flacs(HIRES / group)), flush=True)
    return _flacs(HIRES / "genuine_lma")


def _to_24bit(clip: Path, out: Path, gain: float, dither: bool) -> None:
    """A 16-bit clip written as 24 bits, after a gain, with or without TPDF dither."""
    sound, rate = sf.read(str(clip), dtype="float64")
    sound = sound * gain
    if dither:
        rng = np.random.default_rng(random.Random(clip.name).randrange(2**32))
        sound = sound + (rng.random(sound.shape) - rng.random(sound.shape)) * 2.0**-23
    sf.write(str(out), np.clip(sound, -1, 1 - 2.0**-23), rate, subtype="PCM_24")


def _soxr(clip: Path, out: Path, rate: int) -> bool:
    try:
        import soxr  # type: ignore[import-not-found]  # optional: uv run --with soxr
    except ImportError:
        return False
    sound, old = sf.read(str(clip), dtype="float64")
    sf.write(str(out), soxr.resample(sound, old, rate, quality="VHQ"), rate, subtype="PCM_24")
    return True


def _hold(clip: Path, out: Path) -> None:
    """Each sample twice: 88.2 kHz with no filter, as a cheap converter does."""
    sound, rate = sf.read(str(clip), dtype="float64")
    sf.write(str(out), np.repeat(sound, 2, axis=0), rate * 2, subtype="PCM_24")


def build_hires() -> None:
    lma = build_lma_clips()
    cds = sorted(GENUINE.glob("*.flac"))[::3][:8]
    rate_of = {c: sf.info(str(c)).samplerate for c in lma}
    lma96 = [c for c in lma if rate_of[c] == 96000][::3][:8]
    lma48 = [c for c in lma if rate_of[c] == 48000][::2][:8]
    up = {
        "cd_up88_swr": ["-af", "aresample=88200"],
        "cd_up96_swr": ["-af", "aresample=96000"],
        "cd_up192_swr": ["-af", "aresample=192000"],
        "cd_up96_swr_wide": ["-af", "aresample=96000:filter_size=64:cutoff=0.99"],
    }
    skipped = []
    with tempfile.TemporaryDirectory() as tmp:
        for group in HIRES_EXPECTED:
            if group in ("genuine_lma", "lma_doubtful"):
                continue
            folder = HIRES / group
            folder.mkdir(parents=True, exist_ok=True)
            sources = lma96 if group.startswith("lma96") else lma48 if group.startswith("lma48") else cds
            for clip in sources:
                out = folder / clip.name
                if out.exists():
                    continue
                cut = Path(tmp) / "cut.flac"
                if group.startswith("cd_"):  # the bench clips are 60 s: keep 30
                    run(["ffmpeg", "-y", "-i", str(clip), "-t", str(HIRES_SECONDS), str(cut)])
                else:
                    cut = clip
                if group == "cd_pad24":
                    _to_24bit(cut, out, 1.0, dither=False)
                elif group == "cd_gain24":
                    _to_24bit(cut, out, 0.89, dither=False)
                elif group == "cd_dither24":
                    _to_24bit(cut, out, 0.89, dither=True)
                elif group in up:
                    run(["ffmpeg", "-y", "-i", str(cut), *up[group], *S24, str(out)])
                elif group == "cd_up96_soxr":
                    if not _soxr(cut, out, 96000):
                        skipped.append(group)
                        break
                elif group == "cd_up88_hold":
                    _hold(cut, out)
                elif group == "lma96_cd_up96":
                    cd = Path(tmp) / "cd.flac"
                    run(
                        [
                            "ffmpeg",
                            "-y",
                            "-i",
                            str(cut),
                            "-af",
                            "aresample=44100:dither_method=triangular",
                            *S16,
                            str(cd),
                        ]
                    )
                    run(["ffmpeg", "-y", "-i", str(cd), "-af", "aresample=96000", *S24, str(out)])
                elif group == "lma96_48_up96":
                    half = Path(tmp) / "half.flac"
                    run(["ffmpeg", "-y", "-i", str(cut), "-af", "aresample=48000", *S24, str(half)])
                    run(["ffmpeg", "-y", "-i", str(half), "-af", "aresample=96000", *S24, str(out)])
                elif group == "lma48_up96":
                    run(["ffmpeg", "-y", "-i", str(cut), "-af", "aresample=96000", *S24, str(out)])
            print("hires", group, len(_flacs(folder)), flush=True)
    for group in skipped:
        print("skipped", group, "(needs soxr: uv run --with soxr bench/build.py --hires)", flush=True)


if __name__ == "__main__":
    build_genuine()
    if "--hires" in sys.argv:
        build_hires()
        sys.exit(0)
    build_genuine_variants()
    build_fakes()
    build_extra()
    sys.exit(0)
