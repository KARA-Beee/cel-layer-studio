"""Run from repository root. No speech engine needed for preview."""

from pathlib import Path
import argparse, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor
from score import load


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["preview", "render", "clip", "part"])
    parser.add_argument("--jobs", choices=range(1, 5), type=int, default=1)
    parser.add_argument("--part", type=int, choices=range(4))
    parser.add_argument("--cells", type=Path)
    args = parser.parse_args()
    b, _ = load()
    out = Path("build/v51")
    out.mkdir(exist_ok=True, parents=True)
    ff = ["ffmpeg", "-v", "error", "-y"]
    extra = []
    if args.cells:
        extra = ["--cells", str(args.cells)]
    if args.action in ("preview", "part"):
        if args.cells:
            from cells import renderer

            frame = renderer(args.cells)
        else:
            from dense import frame
    if args.action == "preview":
        from PIL import Image

        sheet = Image.new("RGB", (6 * 225, 6 * 400))
        for j, (x, y) in enumerate(zip(b, b[1:])):
            sheet.paste(
                frame(round(x * 0.28 + y * 0.72)).resize((225, 400)),
                (225 * (j % 6), 400 * (j // 6)),
            )
        sheet.save(out / "preview.jpg", quality=92)
        return
    if args.action == "part":
        if args.part is None:
            parser.error("--part required")
        start = args.part * 532
        cmd = (
            ff
            + "-f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - -c:v libx264 -threads 3 -preset veryfast -crf 16 -pix_fmt yuv420p -video_track_timescale 15360".split()
            + [out / f"{start}.mp4"]
        )
        with sp.Popen(cmd, stdin=sp.PIPE) as enc:
            for n in range(start, start + 532):
                enc.stdin.write(frame(n).tobytes())
        if enc.returncode:
            raise RuntimeError("encoder failed")
        return
    if not (out / "mix.wav").exists():
        parser.error("Run mix51.py first")
    sp.run(
        ff
        + [
            "-i",
            out / "mix.wav",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=8",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            out / "master.m4a",
        ],
        check=True,
    )

    def part(i):
        sp.run([sys.executable, __file__, "part", "--part", str(i)] + extra, check=True)

    count = 1 if args.action == "clip" else 4
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(part, range(count)))
    (out / "parts.txt").write_text(
        "".join(f"file '{i * 532}.mp4'\n" for i in range(count)), encoding="ascii"
    )
    name = "clip" if count == 1 else "snow51"
    sp.run(
        ff
        + [
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            out / "parts.txt",
            "-i",
            out / "master.m4a",
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c",
            "copy",
            "-bsf:v",
            "setts=pts=round(PTS/512)*512:dts=round(DTS/512)*512:duration=512",
            "-movflags",
            "+faststart",
        ]
        + (["-shortest"] if count == 1 else [])
        + [out / (name + ".partial.mp4")],
        check=True,
    )
    (out / (name + ".partial.mp4")).replace(out / (name + ".mp4"))


if __name__ == "__main__":
    main()
