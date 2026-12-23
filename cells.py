"""Alternate art direction. One JSON shot per spoken cue, back to front."""

import json
import math
import captions
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from overlays import overlay_specs
import dense
import scenes as s


@lru_cache(64)
def load_image(path):
    with Image.open(path) as im:
        return im.convert("RGBA")


@lru_cache(32)
def _fit_bg(path):
    return ImageOps.fit(load_image(path).convert("RGB"), (1080, 1920))


@lru_cache(24)
def _resized_layer(path, w, h):
    return load_image(path).resize((w, h), Image.Resampling.LANCZOS)


@lru_cache(24)
def _styled_layer(path, w, h, angle, opacity):
    layer = _resized_layer(path, w, h)
    if angle:
        layer = layer.rotate(angle, Image.Resampling.BICUBIC, expand=True)
    if opacity < 1:
        if not angle:
            layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda a: a * opacity))
    return layer


@lru_cache(maxsize=8)
def _load_overlay(path):
    with Image.open(path) as image:
        return image.convert("RGBA")


def clear_cache():
    for fn in (_load_overlay, _styled_layer, _resized_layer, _fit_bg, load_image):
        fn.cache_clear()


IDENTITY = (540., 960., 1., 0.)
EASE = {
    "linear": lambda u: u,
    "ease_in_out": lambda u: u*u*(3-2*u),
    "ease_out": lambda u: 1-(1-u)**3,
    "ease_in": lambda u: u**3,
}


def _number(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError(f"Expected finite number, got {value!r}")
    return float(value)


def _pose(value):
    if isinstance(value, dict):
        value = [value.get(k, v) for k, v in zip(("x", "y", "zoom", "angle"), IDENTITY)]
    if not isinstance(value, (list, tuple)) or not 2 <= len(value) <= 4:
        raise ValueError("Expected camera coordinates [x, y, zoom, angle] or object")
    pose = tuple(map(_number, value)) + IDENTITY[len(value):]
    if not 0.1 <= pose[2] <= 8:
        raise ValueError("Bad camera zoom")
    return pose


def _camera(spec):
    if not isinstance(spec, dict):
        raise ValueError("Expected camera object")
    a = _pose(spec.get("from", spec))
    b = _pose(spec.get("to", a))
    ease = spec.get("ease", "ease_in_out")
    if not isinstance(ease, str) or ease not in EASE:
        raise ValueError("Bad camera ease")
    span = spec.get("span", [0, 1])
    if not isinstance(span, (list, tuple)) or len(span) != 2:
        raise ValueError("Bad camera span")
    start, end = map(_number, span)
    if not 0 <= start < end <= 1:
        raise ValueError("Bad camera span")

    def sample(progress):
        u = EASE[ease](min(1, max(0, (progress-start)/(end-start))))
        return tuple(x if x == y else x*(1-u) + y*u for x, y in zip(a, b))

    return sample


def _depth(obj, prefix=""):
    d = _number(obj.get(prefix+"depth", 1))
    fixed = obj.get(prefix+"fixed", False)
    if not isinstance(fixed, bool):
        raise ValueError("Expected boolean fixed flag")
    return 0 if fixed else d


def _transform(pose, depth):
    x, y, zoom, angle = pose
    return (540 + (x-540)*depth, 960 + (y-960)*depth,
            max(.05, 1 + (zoom-1)*depth), angle*depth)


def _project(x, y, size, angle, pose, depth):
    """Apply the same camera to a cel center or an overlay canvas center."""
    cx, cy, zoom, rotation = _transform(pose, depth)
    rx, ry = (x-cx)*zoom, (y-cy)*zoom
    rad = math.radians(rotation)
    c, t = math.cos(rad), math.sin(rad)
    return 540 + rx*c + ry*t, 960 - rx*t + ry*c, size*zoom, angle+rotation


def _background(image, transform):
    x, y, zoom, angle = transform
    rad = math.radians(angle)
    c, t = math.cos(rad)/zoom, math.sin(rad)/zoom
    # Inverse rotation and scale about the output center, then translate to focus.
    matrix = (c, -t, x-540*c+960*t, t, c, y-540*t-960*c)
    return image.transform(image.size, Image.Transform.AFFINE, matrix, Image.Resampling.BICUBIC)


def _overlay_slot(spec, count):
    z = spec.get("z_order", "front")
    if type(z) is int:
        return min(count, max(0, z))
    if z not in ("back", "mid", "front"):
        raise ValueError("Bad overlay z_order")
    # Reserve one slot after the Pillow caption for front overlays.
    return {"back": 0, "mid": count // 2, "front": count + 1}[z]


def _paste_overlay(sequence, time, pose):
    spec, files, start, end, opacity = sequence
    if not start <= time < end:
        return
    index = int((time - start) / (end - start) * len(files) + 1e-9)
    overlay = _load_overlay(files[min(index, len(files) - 1)])
    depth = _depth(spec) if "depth" in spec else 0
    x, y = spec.get("x", 0), spec.get("y", 0)
    scale, angle = spec.get("scale", 1), spec.get("rotation", 0)
    if depth and pose != IDENTITY:
        x, y, scale, angle = _project(540 + x, 960 + y, scale, angle, pose, depth)
        x, y = x - 540, y - 960
    if scale != 1 or angle:
        # Inverse map directly into the viewport, even for large camera zooms.
        rad = math.radians(angle)
        c, t = math.cos(rad)/scale, math.sin(rad)/scale
        x, y = 540 + x, 960 + y
        matrix = (c, -t, 540-x*c+y*t, t, c, 960-x*t-y*c)
        overlay = overlay.transform(s.im.size, Image.Transform.AFFINE, matrix, Image.Resampling.BICUBIC)
        x = y = 0
    mask = overlay.getchannel("A")
    if opacity != 1:
        mask = mask.point(lambda alpha: round(alpha * opacity))
    s.im.paste(overlay, (round(x), round(y)), mask)


def read_shots(manifest, count):
    shots = json.loads(Path(manifest).read_text("utf-8-sig"))
    if not isinstance(shots, list):
        raise ValueError("Expected a JSON array of shots")
    if len(shots) != count:
        raise ValueError(f"Expected {count} shots for {count} cues, got {len(shots)}")
    for j, shot in enumerate(shots):
        captions.validate_style(shot.get("caption_style", "default"))
        if shot.get("camera") is not None:
            _camera(shot["camera"])
        _depth(shot, "bg_")
        for layer in shot["layers"]:
            _depth(layer)
        for spec, _ in overlay_specs(shot, j):
            _overlay_slot(spec, len(shot["layers"]))
            _depth(spec)
            for key in ("x", "y", "rotation"):
                _number(spec.get(key, 0))
            if _number(spec.get("scale", 1)) <= 0:
                raise ValueError("Expected positive overlay scale")
            if not isinstance(spec.get("suppress_caption", False), bool):
                raise ValueError("Expected boolean suppress_caption")
    return shots


def renderer(manifest, caption_style="default", overlay_dir=None):
    captions.validate_style(caption_style)
    root = Path(manifest).resolve().parent
    shots = read_shots(manifest, len(dense.rows))

    cameras = [_camera(sh["camera"]) if sh.get("camera") is not None else None
               for sh in shots]

    def art(name):
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError(name)
        return path

    sequences = []
    suppress = []
    for j, shot in enumerate(shots):
        slots = [[] for _ in range(len(shot["layers"]) + 2)]
        explicit = []
        for spec, directory in overlay_specs(shot, j):
            if "sequence" in spec:
                folder = art(spec["sequence"])
                files = sorted(folder.glob("*.png"))
                if any(not path.resolve().is_relative_to(root) for path in files):
                    raise ValueError("Overlay outside layout directory")
            elif overlay_dir is not None and "preset" in spec:
                folder = Path(overlay_dir) / directory
                files = sorted(folder.glob("frame_*.png"))
            else:
                continue
            if not files:
                raise ValueError(f"No overlay frames in {folder}")
            start, end = spec.get("span", [0, 1])
            opacity = _number(spec.get("opacity", 1))
            if not 0 <= start < end <= 1 or not 0 <= opacity <= 1:
                raise ValueError("Bad overlay span or opacity")
            slot = _overlay_slot(spec, len(shot["layers"]))
            slots[slot].append((spec, files, start, end, opacity))
            if "suppress_caption" in spec:
                explicit.append(spec["suppress_caption"])
        sequences.append(slots)
        suppress.append(any(explicit) if explicit else bool(slots[-1]))

    def frame(n):
        b = dense.beats
        j = int(np.searchsorted(b, n, side="right") - 1)
        shot = shots[j]
        progress = min(1, (n - b[j]) / (b[j + 1] - b[j] - 1))
        pose = cameras[j](progress) if cameras[j] else IDENTITY
        bg = _fit_bg(art(shot["bg"]))
        depth = _depth(shot, "bg_")
        s.im = (_background(bg, _transform(pose, depth))
                if pose != IDENTITY and depth else bg.copy())
        # Overlay timing uses the exclusive cue end, including fractional frames.
        time = (n - b[j]) / (b[j + 1] - b[j])
        slots = sequences[j]
        for k, cell in enumerate(shot["layers"]):
            for sequence in slots[k]:
                _paste_overlay(sequence, time, pose)
            start, end = cell.get("span", [0, 1])
            if not 0 <= start < end <= 1:
                raise ValueError("Bad span")
            if not start <= progress <= end:
                continue
            u = s.smooth((progress - start) / (end - start))
            x, y, w, angle, opacity = (
                np.asarray(cell["from"]) * (1 - u) + np.asarray(cell["to"]) * u
            )
            depth = _depth(cell)
            if pose != IDENTITY and depth:
                x, y, w, angle = _project(x, y, w, angle, pose, depth)
            if not 1 <= w <= 4320 or not 0 <= opacity <= 1:
                raise ValueError("Bad width or opacity")
            path = art(cell["file"])
            src = load_image(path)
            h = max(1, round(w * src.height / src.width))
            layer = _styled_layer(path, round(w), h, angle, opacity)
            s.im.paste(
                layer, (round(x - layer.width / 2), round(y - layer.height / 2)), layer
            )
        for sequence in slots[-2]:
            _paste_overlay(sequence, time, pose)
        s.d = ImageDraw.Draw(s.im, "RGBA")
        i = j // 2
        p = n / 30 - s.cuts[i]
        if not suppress[j]:
            captions.draw_caption(
                shot.get("caption_style", caption_style), i, p,
                p / (s.cuts[i + 1] - s.cuts[i]), top=shot.get("top", False)
            )
        for sequence in slots[-1]:
            _paste_overlay(sequence, time, pose)
        return s.im

    return frame
