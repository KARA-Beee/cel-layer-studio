"""Run from repository root. No speech engine needed for preview."""

import argparse
import math
import os
import subprocess as sp
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from captions import CAPTION_STYLES
from fonts import resolve
from score import DEFAULT, load
from timing import clock, frame_count, rate, segments, source_frame


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["preview", "render", "clip", "part"])
    parser.add_argument("--jobs", choices=range(1, 5), type=int, default=1)
    parser.add_argument("--part", type=int)
    parser.add_argument("--caption-style", default="default", choices=CAPTION_STYLES)
    parser.add_argument("--cells", type=Path)
    parser.add_argument("--overlay-render", action="store_true")
    parser.add_argument("--overlay-dir", type=Path)
    parser.add_argument("--score", type=Path, default=DEFAULT)
    parser.add_argument("--script-events", type=Path)
    parser.add_argument("--state-dir", type=Path)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--fps", type=rate, default=30)
    parser.add_argument("--seconds", type=float)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bgm-only", action="store_true")
    mode.add_argument("--audio", type=Path)
    mode.add_argument("--silent", action="store_true")
    return parser


def grid(count):
    return min(count, 6), (count + 5) // 6


def preview(frame, beats, path):
    from PIL import Image

    cols, rows = grid(len(beats) - 1)
    sheet = Image.new("RGB", (cols * 225, rows * 400))
    for j, (x, y) in enumerate(zip(beats, beats[1:])):
        sheet.paste(
            frame(round(x * 0.28 + y * 0.72)).resize((225, 400)),
            (225 * (j % cols), 400 * (j // cols)),
        )
    sheet.save(path, quality=92)


def main():
    parser = arguments()
    args = parser.parse_args()
    if args.overlay_render and not args.cells:
        parser.error("--overlay-render requires --cells")
    fps = args.fps
    scale, ticks = clock(fps)
    beats, rows = load(args.score)
    total = frame_count(beats[-1], fps)
    if args.action == "clip":
        total = (total + 3) // 4
    if args.seconds is not None:
        if not math.isfinite(args.seconds) or args.seconds <= 0:
            parser.error("Expected positive seconds")
        total = min(total, round(args.seconds * fps))
    if total < 1:
        parser.error("Duration too short for one frame")
    parts = segments(total, fps)
    out = Path("build") / "v51"
    out.mkdir(exist_ok=True, parents=True)
    if args.script_events:
        from script_events import run_cli as export_script_events

        export_script_events(args.script_events, args.score, fps, args.state_dir or out)
    ff = ["ffmpeg", "-v", "error", "-y"]
    if args.font:
        os.environ["CEL_FONT_PATH"] = str(args.font)
    os.environ["CEL_SCORE"] = str(args.score)
    if os.getenv("CEL_FONT_PATH"):
        resolve("meiryob.ttc")
    if args.cells:
        from cells import renderer

        if args.overlay_render:
            from overlays import render_layout_overlays
            args.overlay_dir = args.overlay_dir or out / "overlays"
            render_layout_overlays(args.cells, args.score, fps, args.overlay_dir)
        frame = renderer(args.cells, args.caption_style, overlay_dir=args.overlay_dir)
    else:
        import dense

        if len(rows) != 2 * len(dense.notes):
            parser.error(f"Marine Snow requires {2 * len(dense.notes)} cues. "
                         "Use --cells layout.json with one shot per cue.")
        dense.set_caption_style(args.caption_style)
        frame = dense.frame
    if args.action == "preview":
        preview(frame, beats, out / "preview.jpg")
        return
    if args.action == "part":
        if args.part not in range(len(parts)):
            parser.error(f"--part required (0 to {len(parts) - 1})")
        frames = parts[args.part]
        cmd = (
            ff
            + f"-f rawvideo -pix_fmt rgb24 -s 1080x1920 -r {fps} -i -".split()
            + "-c:v libx264 -threads 3 -preset veryfast -crf 16 -pix_fmt yuv420p".split()
            + ["-video_track_timescale", str(scale), out / f"{frames.start}.mp4"]
        )
        with sp.Popen(cmd, stdin=sp.PIPE) as enc:
            for n in frames:
                enc.stdin.write(frame(source_frame(n, fps)).tobytes())
        if enc.returncode:
            raise RuntimeError("encoder failed")
        return

    suffix = ""
    if args.silent:
        suffix = "-silent"
    elif args.bgm_only:
        suffix = "-bgm"
    elif args.audio:
        suffix = "-audio"
    master = out / f"master{suffix}.m4a"
    legacy_clip = args.action == "clip" and not (args.seconds or suffix) and fps == 30
    if not args.silent:
        sound = args.audio or out / "mix.wav"
        if args.bgm_only:
            from mix51 import mix

            sound = mix(beats, rows, out, bgm_only=True)
        if not sound.is_file():
            parser.error(f"Missing {sound}. Run mix51.py or use --bgm-only, --audio or --silent")
        filters = "loudnorm=I=-16:TP=-1.5:LRA=8"
        if args.audio:
            filters += ",apad"
        limit = []
        if args.audio or args.seconds or (args.action == "clip" and not legacy_clip):
            limit = ["-t", str(float(total / fps))]
        sp.run(ff + ["-i", sound, "-map", "0:a:0", "-af", filters, "-ar", "48000",
                     "-c:a", "aac", "-b:a", "192k"] + limit + [master], check=True)

    extra = ["--caption-style", args.caption_style, "--score", args.score, "--fps", str(fps), "--seconds", str(float(total / fps))]
    if args.cells:
        extra += ["--cells", args.cells]
        if args.overlay_dir:
            extra += ["--overlay-dir", args.overlay_dir]

    def part(i):
        sp.run([sys.executable, __file__, "part", "--part", str(i)] + extra, check=True)

    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(part, range(len(parts))))
    manifest = out / "parts.txt"
    # Avoid accumulating MP4 container duration rounding across many parts.
    with manifest.open("w", encoding="ascii", newline="\n") as stream:
        for frames in parts:
            print(f"file '{frames.start}.mp4'", file=stream)
            print(f"duration {float(len(frames) / fps):.9f}", file=stream)
    name = ("clip" if args.action == "clip" else "snow51") + suffix
    if args.seconds:
        name += "-sample"
    temp = out / (name + ".partial.mp4")
    timestamps = (f"setts=pts=round(PTS/{ticks})*{ticks}:"
                  f"dts=round(DTS/{ticks})*{ticks}:duration={ticks}")
    sp.run(
        ff + ["-f", "concat", "-safe", "1", "-i", manifest]
        + ([] if args.silent else ["-i", master])
        + ["-map", "0:v"]
        + ([] if args.silent else ["-map", "1:a"])
        + ["-c", "copy", "-bsf:v", timestamps, "-video_track_timescale", str(scale),
           "-movflags", "+faststart"]
        + (["-shortest"] if legacy_clip else [])
        + [temp],
        check=True,
    )
    temp.replace(out / (name + ".mp4"))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from None
