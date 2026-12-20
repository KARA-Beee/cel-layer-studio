"""Validate the 36 cues at 30 fps, with exclusive end frames."""

import csv, re, sys
import numpy as np


def load(path="assets/score.tsv"):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    if len(rows) != 36:
        raise ValueError("Expected 36 cues")
    beats = [0]
    for i, r in enumerate(rows, 1):
        if None in r or any(
            not (r.get(k) or "").strip() for k in ("text", "reading", "lead", "hit")
        ):
            raise ValueError(f"Empty field or extra tab at cue {i}")
        start, end = int(r["start"]), int(r["end"])
        if start != beats[-1] or end - start < 24:
            raise ValueError(f"Gap, overlap or <24 frames at cue {i}")
        beats.append(end)
    if beats[-1] != 2128:
        raise ValueError("Expected final frame boundary 2128")
    return np.array(beats), rows


if __name__ == "__main__":
    b, rows = load(*sys.argv[1:])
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
