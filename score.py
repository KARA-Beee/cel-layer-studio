"""Validate cues at 30 fps, with exclusive end frames."""

import argparse, csv, re
from pathlib import Path
from timing import rate, frame_count
import numpy as np


DEFAULT = Path("assets") / "score.tsv"


def cuts(beats):
    return np.r_[beats[:-1:2], beats[-1]] / 30


def load(path=DEFAULT):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    if not rows:
        raise ValueError("Expected at least one cue")
    beats = [0]
    for i, r in enumerate(rows, 1):
        if None in r or any(
            not (r.get(k) or "").strip() for k in ("text", "reading", "lead", "hit")
        ):
            raise ValueError(f"Empty field or extra tab at cue {i}")
        try:
            start, end = int(r["start"]), int(r["end"])
        except (KeyError, ValueError, TypeError):
            raise ValueError(f"Invalid start/end at cue {i}") from None
        if start != beats[-1] or end - start < 24:
            raise ValueError(f"Gap, overlap or <24 frames at cue {i}")
        beats.append(end)
    return np.array(beats), rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path, nargs="?", default=DEFAULT)
    parser.add_argument("--fps", type=rate)
    args = parser.parse_args()
    b, rows = load(args.path)
    if args.fps:
        print(frame_count(b[-1], args.fps), "frames")
    counts = [len(re.sub(r"[、。！？\s]", "", "".join(r["text"]))) for r in rows]
    print(
        len(rows),
        "cues",
        sum(counts),
        "characters",
        round(sum(counts) * 1800 / b[-1]),
        "CPM",
    )
    for i, (n, d, r) in enumerate(zip(counts, np.diff(b), rows), 1):
        if n * 30 / d > 11 or len(r["hit"]) > 8:
            print("Review", i, r["text"])
