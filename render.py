"""Render Marine Snow editions from the repository root."""

import argparse
from pathlib import Path
import subprocess
from PIL import Image
import numpy as np
import mix
import scenes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", choices=["v1", "v2", "v3", "v4"])
    parser.add_argument("action", choices=["preview", "mix", "render"])
    parser.add_argument(
        "--silent", action="store_true", help="Render a video without an audio stream"
    )
    parser.add_argument("--seconds", type=float, help="Render just the first N seconds")
    args = parser.parse_args()
    long = args.edition in ("v3", "v4")
    if args.edition == "v4":
        import dense

        dense.use_v4()
    folder = Path("build") / ("long" if long else "short")
    folder.mkdir(parents=True, exist_ok=True)
    if args.action == "mix":
        (mix.long if long else mix.short)()
        return
    if long and (folder / "cuts.npy").exists():
        scenes.cuts = np.load(folder / "cuts.npy")

    def frame(n):
        return (
            scenes.long_scene(n)
            if long
            else scenes.short_scene(n / 30, args.edition == "v2")
        )

    count = round(scenes.cuts[-1] * 30) if long else 450
    if args.action == "preview":
        samples = (
            [
                round((x * 0.37 + y * 0.63) * 30)
                for x, y in zip(scenes.cuts, scenes.cuts[1:])
            ]
            if long
            else [30, 72, 108, 148, 207, 261, 353, 374, 400]
        )
        cols = 6 if long else 3
        board = Image.new("RGB", (cols * 270, 1440))
        for k, n in enumerate(samples):
            board.paste(
                frame(n).resize((270, 480)), (270 * (k % cols), 480 * (k // cols))
            )
        board.save(f"build/{args.edition}.jpg", quality=92)
        return
    if args.seconds is not None:
        if args.seconds < 1 / 30:
            parser.error("Minimum duration: one frame")
        count = min(count, round(args.seconds * 30))
    sound = folder / "audio.wav"
    if not args.silent and not sound.exists():
        parser.error("Run voice.ps1 and mix first or use --silent")
    name = (
        args.edition
        + ("-silent" if args.silent else "")
        + ("-clip" if args.seconds else "")
    )
    out = Path("build") / (name + ".mp4")
    temp = out.with_suffix(".partial.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1080x1920",
        "-r",
        "30",
        "-i",
        "-",
    ]
    if not args.silent:
        cmd += [
            "-i",
            str(sound),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=8",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
        ]
    cmd += [
        "-t",
        str(count / 30),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(temp),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for n in range(count):
            proc.stdin.write(frame(n).tobytes())
            if n % 300 == 0:
                print(n, count, flush=True)
    if proc.returncode:
        raise SystemExit(proc.returncode)
    temp.replace(out)
    print(out)


if __name__ == "__main__":
    main()
