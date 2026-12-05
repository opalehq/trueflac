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


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def flac_urls(identifier: str, limit: int) -> list[tuple[str, str, float]]:
    with urllib.request.urlopen(f"https://archive.org/metadata/{identifier}") as r:
        meta = json.load(r)
    files = [
        f for f in meta["files"]
        if f["name"].lower().endswith(".flac") and f.get("source") == "original"
    ]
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
            run(["ffmpeg", "-y", "-ss", str(start), "-t", "60", "-i", url,
                 "-vn", "-ac", "2", "-ar", "44100", "-sample_fmt", "s16", "-map_metadata", "-1",
                 str(out)])


def build_fakes() -> None:
    clips = sorted(GENUINE.glob("*.flac"))
    with tempfile.TemporaryDirectory() as tmp:
        for codec, (args, ext) in CODECS.items():
            folder = FAKES / codec
            folder.mkdir(parents=True, exist_ok=True)
            for clip in clips:
                out = folder / clip.name
                if out.exists():
                    continue
                lossy = Path(tmp) / f"x.{ext}"
                if args is None:
                    run(["oggenc", "-Q", "-q", "6", "-o", str(lossy), str(clip)])
                else:
                    run(["ffmpeg", "-y", "-i", str(clip), "-vn", *args, str(lossy)])
                run(["ffmpeg", "-y", "-i", str(lossy), "-vn", "-ar", "44100",
                     "-sample_fmt", "s16", str(out)])
            print("fakes", codec, len(list(folder.glob("*.flac"))), flush=True)


if __name__ == "__main__":
    build_genuine()
    build_fakes()
    sys.exit(0)
