"""Alternate art direction. One JSON shot per spoken cue, back to front."""

import json
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps
import dense
import scenes as s


@lru_cache(12)
def load_image(path):
    with Image.open(path) as im:
        return im.convert("RGBA")


def read_shots(manifest, count):
    shots = json.loads(Path(manifest).read_text("utf-8-sig"))
    if not isinstance(shots, list):
        raise ValueError("Expected a JSON array of shots")
    if len(shots) != count:
        raise ValueError(f"Expected {count} shots for {count} cues, got {len(shots)}")
    return shots


def renderer(manifest):
    root = Path(manifest).resolve().parent
    shots = read_shots(manifest, len(dense.rows))

    def art(name):
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError(name)
        return load_image(path)

    def frame(n):
        b = dense.beats
        j = int(np.searchsorted(b, n, side="right") - 1)
        shot = shots[j]
        progress = min(1, (n - b[j]) / (b[j + 1] - b[j] - 1))
        s.im = ImageOps.fit(art(shot["bg"]).convert("RGB"), (1080, 1920))
        for cell in shot["layers"]:
            start, end = cell.get("span", [0, 1])
            if not 0 <= start < end <= 1:
                raise ValueError("Bad span")
            if not start <= progress <= end:
                continue
            u = s.smooth((progress - start) / (end - start))
            x, y, w, angle, opacity = (
                np.asarray(cell["from"]) * (1 - u) + np.asarray(cell["to"]) * u
            )
            if not 1 <= w <= 4320 or not 0 <= opacity <= 1:
                raise ValueError("Bad width or opacity")
            src = art(cell["file"])
            h = max(1, round(w * src.height / src.width))
            layer = src.resize((round(w), h), Image.Resampling.LANCZOS)
            if angle:
                layer = layer.rotate(angle, Image.Resampling.BICUBIC, expand=True)
            if opacity < 1:
                layer.putalpha(layer.getchannel("A").point(lambda a: a * opacity))
            s.im.paste(
                layer, (round(x - layer.width / 2), round(y - layer.height / 2)), layer
            )
        s.d = ImageDraw.Draw(s.im, "RGBA")
        i = j // 2
        p = n / 30 - s.cuts[i]
        dense.typebeat(
            i, p, p / (s.cuts[i + 1] - s.cuts[i]), top=shot.get("top", False)
        )
        return s.im

    return frame
