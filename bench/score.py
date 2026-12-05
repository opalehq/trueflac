"""Score the detector on bench/data. Usage: python bench/score.py"""

from __future__ import annotations

import time
from pathlib import Path

from flac_detector import analyze

DATA = Path(__file__).parent / "data"


def main() -> None:
    groups = {p.name: p for p in sorted(DATA.glob("genuine*")) if p.is_dir()}
    groups |= {p.name: p for p in sorted((DATA / "fakes").iterdir()) if p.is_dir()}
    started = time.perf_counter()
    count = 0
    print(f"{'group':16} {'suspect':>8} {'total':>6}   cutoffs (kHz)")
    for name, folder in groups.items():
        verdicts = [analyze(p) for p in sorted(folder.glob("*.flac"))]
        count += len(verdicts)
        sus = [v for v in verdicts if v.status == "suspect"]
        cuts = sorted(round(v.cutoff_hz / 1000, 1) for v in verdicts if v.cutoff_hz)
        grid = max((v.grid_contrast or 0) for v in verdicts)
        print(f"{name:16} {len(sus):>8} {len(verdicts):>6}   max grid {grid:5.1f}   {cuts}")
        if name.startswith("genuine"):
            for v in sus:
                print("   FALSE ACCUSATION:", Path(v.path).name, v.reason)
        else:
            for v in verdicts:
                if v.status != "suspect":
                    print("   missed:", Path(v.path).name, v.reason)
    print(f"\n{count} files, {(time.perf_counter() - started) / max(count, 1):.2f} s per file")


if __name__ == "__main__":
    main()
