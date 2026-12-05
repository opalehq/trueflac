"""Rebuild the bench: genuine 60 s clips from archive.org, then lossy-made fakes.

Needs ffmpeg (with libmp3lame, libopus; aac_at on macOS) and oggenc.
Usage: python bench/build.py   (writes bench/data/, ~250 MB)
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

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


if __name__ == "__main__":
    build_genuine()
    build_genuine_variants()
    build_fakes()
    build_extra()
    sys.exit(0)
