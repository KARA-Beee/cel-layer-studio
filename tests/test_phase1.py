import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

import fonts
import mix51
import produce
import score
import timing


class PhaseOne(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def table(self, ends):
        path = self.folder / "score.tsv"
        with path.open("w", encoding="utf-8-sig") as f:
            print("start\tend\ttext\treading\tlead\thit", file=f)
            for x, y in zip([0] + ends, ends):
                print(x, y, "雪", "ゆき", "白い", "雪", sep="\t", file=f)
        return path

    def test_timelines(self):
        for count, seconds in [(1, 1), (3, 10), (5, 15), (50, 140), (63, 156)]:
            with self.subTest(count=count):
                ends = [round(i * seconds * 30 / count) for i in range(1, count + 1)]
                beats, rows = score.load(self.table(ends))
                self.assertEqual(len(rows), count)
                cuts = score.cuts(beats)
                self.assertEqual(len(cuts), (count + 1) // 2 + 1)
                self.assertEqual(cuts[-1], seconds)
                for fps in (30, 60):
                    total = timing.frame_count(beats[-1], fps)
                    self.assertEqual(total, seconds * fps)
                    for b in ends:
                        self.assertEqual(timing.source_frame(b * fps // 30, fps), b)
                    parts = timing.segments(total, fps)
                    self.assertEqual([n for p in parts for n in p], list(range(total)))

    def test_invalid(self):
        for ends in ([], [23], [30, 30], [60, 30]):
            with self.assertRaises(ValueError):
                score.load(self.table(ends))
        for start in (29, 31):
            path = self.table([30, 60])
            path.write_text(path.read_text("utf8").replace("30\t60", f"{start}\t60"), "utf8")
            with self.assertRaises(ValueError):
                score.load(path)
        for value in ("0", "-1", "nan", "inf", "bad"):
            with self.assertRaises(argparse.ArgumentTypeError):
                timing.rate(value)

    def test_clock(self):
        self.assertEqual(timing.clock(30), (15360, 512))
        for value in ("60", "29.97", "23.976", "59.94"):
            fps = timing.rate(value)
            scale, ticks = timing.clock(fps)
            self.assertEqual(ticks * fps, scale)
            self.assertEqual(timing.frame_count(2128, fps), round(2128 / 30 * float(value)))
        self.assertEqual(timing.source_frame(3, 60), 1.5)

    def test_original(self):
        beats, rows = score.load()
        self.assertEqual((len(rows), beats[-1]), (36, 2128))
        self.assertEqual(produce.grid(len(rows)), (6, 6))
        self.assertEqual(produce.grid(37), (6, 7))
        self.assertEqual([len(p) for p in timing.segments(2128, 30)], [532] * 4)
        self.assertEqual(timing.frame_count(beats[-1], 60), 4256)
        output = subprocess.check_output([sys.executable, "score.py"], text=True)
        self.assertEqual(output.splitlines()[0], "36 cues 583 characters 493 CPM")

    def test_preview_samples(self):
        beats, _ = score.load()
        samples = []

        def capture(n):
            samples.append(n)
            return Image.new("RGB", (9, 16))

        path = self.folder / "preview.jpg"
        produce.preview(capture, beats, path)
        self.assertEqual(samples, [round(x * 0.28 + y * 0.72)
                                   for x, y in zip(beats, beats[1:])])
        with Image.open(path) as sheet:
            self.assertEqual(sheet.size, (1350, 2400))

    def test_audio_options(self):
        parser = produce.arguments()
        self.assertTrue(parser.parse_args(["clip", "--silent"]).silent)
        self.assertTrue(parser.parse_args(["render", "--bgm-only"]).bgm_only)
        self.assertEqual(parser.parse_args(["render", "--audio", "a.wav"]).audio, Path("a.wav"))
        options = [["--silent"], ["--bgm-only"], ["--audio", "a.wav"]]
        for i, option in enumerate(options):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                parser.parse_args(["clip"] + option + options[i - 1])

    def test_bgm(self):
        beats, rows = score.load(self.table([30, 60, 90]))
        path = mix51.mix(beats, rows, self.folder, bgm_only=True)
        self.assertFalse((self.folder / "mix.wav").exists())
        with wave.open(str(path)) as wav:
            self.assertEqual((wav.getframerate(), wav.getnframes()), (24000, 72000))
            self.assertTrue(any(wav.readframes(72000)))

    def test_fonts(self):
        role = "meiryob.ttc"
        explicit = self.folder / "explicit.ttf"
        env = self.folder / "env.ttf"
        fallback = self.folder / fonts.SANS[0]
        for path in (explicit, env, fallback):
            path.touch()
        with patch.dict(os.environ, {}, clear=True), patch.object(fonts, "roots", return_value=[self.folder]):
            with patch.object(fonts, "face", return_value=0):
                self.assertEqual(fonts.resolve(role)[0], fallback)
                (self.folder / role).touch()
                os.environ["CEL_FONT_DIR"] = str(self.folder)
                self.assertEqual(fonts.resolve(role)[0], self.folder / role)
                os.environ["CEL_FONT_PATH"] = str(env)
                self.assertEqual(fonts.resolve(role)[0], env)
                self.assertEqual(fonts.resolve(role, explicit)[0], explicit)
            with self.assertRaisesRegex(ValueError, "--font.*CEL_FONT_PATH"):
                fonts.resolve(role, self.folder / "missing.ttf")

    def test_jp_face(self):
        path = self.folder / "collection.ttc"
        path.touch()
        with patch.object(fonts.ImageFont, "truetype") as load:
            load.return_value.getname.side_effect = [("CJK KR", "Bold"), ("CJK JP", "Bold")]
            self.assertEqual(fonts.face(path), 1)

    def test_cells(self):
        import cells
        import dense
        import scenes

        beats, rows = score.load(self.table([30, 60, 90]))
        path = self.folder / "layout.json"
        path.write_text("[]")
        with patch.object(dense, "rows", rows), patch.object(dense, "beats", beats), \
                patch.object(scenes, "cuts", score.cuts(beats)), patch.object(scenes, "label") as label:
            with self.assertRaisesRegex(ValueError, "3 shots.*got 0"):
                cells.renderer(path)
            Image.new("RGB", (9, 16)).save(self.folder / "bg.png")
            path.write_text(json.dumps([{"bg": "bg.png", "layers": []}] * 3))
            frame = cells.renderer(path)
            self.assertEqual(frame(89.5).size, (1080, 1920))
            self.assertTrue(label.called)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_mux(self):
        try:
            font, _ = fonts.resolve("meiryob.ttc")
        except ValueError as error:
            self.skipTest(str(error))
        assets = self.folder / "assets"
        assets.mkdir()
        for name in ("sea", "sprites", "atlas", "floor"):
            Image.new("RGBA", (9, 16), "blue").save(assets / f"{name}.png")
        layout = assets / "layout.json"
        layout.write_text(json.dumps([{"bg": "sea.png", "layers": []}] * 3))
        table = self.table([30, 60, 90])
        command = [sys.executable, Path(produce.__file__).resolve(), "render",
                   "--score", table, "--cells", layout, "--font", font.resolve(),
                   "--seconds", "0.1", "--fps", "60"]
        output = self.folder / "build" / "v51"
        for suffix, options in [("silent", ["--silent"]), ("bgm", ["--bgm-only"]),
                                ("audio", ["--audio", output / "bgm.wav"])]:
            subprocess.run(command + options, cwd=self.folder, check=True)
            streams = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_streams", "-of", "json",
                output / f"snow51-{suffix}-sample.mp4",
            ]))["streams"]
            self.assertEqual(len(streams), 1 if suffix == "silent" else 2)
            self.assertEqual(streams[0]["nb_frames"], "6")
            self.assertEqual(streams[0]["avg_frame_rate"], "60/1")
            if suffix != "silent":
                self.assertEqual(streams[1]["codec_type"], "audio")
