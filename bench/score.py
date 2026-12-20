"""Score the detector on bench/data. Usage: python bench/score.py"""

from __future__ import annotations

import time
from pathlib import Path

from build import HIRES_EXPECTED

from trueflac import Verdict, analyze, describe

DATA = Path(__file__).parent / "data"
AUDIO = {".flac", ".wav", ".aiff"}


def main() -> None:
    groups = {p.name: p for p in sorted(DATA.glob("genuine*")) if p.is_dir()}
    groups |= {p.name: p for p in sorted((DATA / "fakes").iterdir()) if p.is_dir()}
    if (DATA / "extra").is_dir():
        groups |= {f"x {p.name}": p for p in sorted((DATA / "extra").iterdir()) if p.is_dir()}
    started = time.perf_counter()
    count = 0
    print(f"{'group':16} {'suspect':>8} {'total':>6}   cutoffs (kHz)")
    for name, folder in groups.items():
        verdicts = [analyze(p) for p in sorted(folder.iterdir()) if p.suffix in AUDIO]
        count += len(verdicts)
        sus = [v for v in verdicts if v.suspect]
        cuts = sorted(round(v.cutoff_hz / 1000, 1) for v in verdicts if v.cutoff_hz)
        grid = max((v.grid_contrast or 0) for v in verdicts)
        print(f"{name:16} {len(sus):>8} {len(verdicts):>6}   max grid {grid:5.1f}   {cuts}")
        if name.removeprefix("x ").startswith("genuine"):
            for v in sus:
                print("   FALSE ACCUSATION:", Path(v.path).name, describe(v))
        else:
            for v in verdicts:
                if not v.suspect:
                    print("   missed:", Path(v.path).name, describe(v))
    print(f"\n{count} files, {(time.perf_counter() - started) / max(count, 1):.2f} s per file")
    if (DATA / "hires").is_dir():
        hires()


def _claim(v: Verdict) -> tuple[int | None, int | None]:
    return v.source_sample_rate, v.source_bit_depth


def hires() -> None:
    """The real resolution, field by field. A rate or depth left at the file's value is not
    proven (a known limit); one below the truth is a wrong claim."""
    print(f"\n{'hi-res group':16} {'truth':>11} {'rate ok':>8} {'bits ok':>8} {'total':>6}   answers")
    for group, truth in HIRES_EXPECTED.items():
        folder = DATA / "hires" / group
        files = sorted(p for p in folder.glob("*.flac") if not p.name.startswith("._"))
        verdicts = [analyze(p) for p in files]
        answers: dict[str, int] = {}
        rate_ok = bits_ok = 0
        notes = []
        for v in verdicts:
            want = (truth[0] or v.sample_rate, truth[1] or v.bit_depth)
            got = _claim(v)
            rate_ok += got[0] == want[0]
            bits_ok += got[1] == want[1]
            key = f"{got[0]}/{got[1]}"
            answers[key] = answers.get(key, 0) + 1
            if v.suspect and group in ("genuine_lma", "lma_doubtful"):
                notes.append(f"   FALSE ACCUSATION: {Path(v.path).name} {describe(v)}")
            if (got[0] or 0) < (want[0] or 0) or (got[1] or 0) < (want[1] or 0):
                notes.append(f"   below the truth: {Path(v.path).name} {describe(v)}")
        label = "file" if truth == (None, None) else f"{truth[0]}/{truth[1]}"
        print(f"{group:16} {label:>11} {rate_ok:>8} {bits_ok:>8} {len(verdicts):>6}   {answers}")
        for note in notes:
            print(note)


if __name__ == "__main__":
    main()
