import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
import captions
import cells
import dense
import fonts
import produce
import scenes as s
import score


class Camera(unittest.TestCase):
    def test_schema(self):
        for spec, pose in [
            ({}, cells.IDENTITY),
            ({"from": [1, 2]}, (1, 2, 1, 0)),
            ({"from": (1, 2, 3)}, (1, 2, 3, 0)),
            ({"x": 600, "zoom": .1}, (600, 960, .1, 0)),
            ({"from": {"angle": 90}}, (540, 960, 1, 90)),
        ]:
            self.assertEqual(cells._camera(spec)(.6), pose)

    def test_easing(self):
        for name, fraction in [("linear", .25), ("ease_in", .25**3),
                               ("ease_out", 1-.75**3), ("ease_in_out", .15625)]:
            sample = cells._camera({"from": [0, 0, 1, 0], "to": {"x": 100},
                                    "span": [.25, .75], "ease": name})
            self.assertEqual(sample(0)[0], 0)
            self.assertEqual(sample(.375)[0], fraction*100)
            self.assertEqual(sample(1)[0], 100)

    def test_errors(self):
        for spec in [{"zoom": 0}, {"zoom": 8.1}, {"angle": float("nan")},
                     {"from": [1]}, {"to": [1, 2, float("inf")]}, {"ease": "fast"},
                     {"span": [0]}, {"span": [.5, .5]}, {"span": [-1, 1]},
                     {"span": [0, 2]}, {"span": None}]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                cells._camera(spec)
        for obj in [{"depth": float("inf")}, {"fixed": 1}]:
            with self.assertRaises(ValueError):
                cells._depth(obj)


class Rendering(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(folder.cleanup)
        self.addCleanup(cells.clear_cache)
        root = Path(folder.name)
        self.path = root / "layout.json"
        Image.new("RGB", (108, 192)).save(root / "bg.png")
        Image.new("RGBA", (20, 10), "red").save(root / "dot.png")

    def render(self, camera=None, layer=None, **opts):
        pose = [740, 960, 20, 0, 1]
        cell = {"file": "dot.png", "from": pose, "to": pose, **(layer or {})}
        shot = dict(bg="bg.png", layers=[cell], camera=camera, **opts)
        self.path.write_text(json.dumps([shot]*len(dense.rows)))
        with patch.object(dense, "typebeat"):
            return cells.renderer(self.path)(0)

    def test_motion(self):
        base = self.render().tobytes()
        self.assertEqual(base, self.render({}).tobytes())
        self.assertEqual(base, self.render({"x": 640, "zoom": 2, "angle": 90},
                                           {"fixed": True}).tobytes())
        self.assertEqual(self.render({"x": 640}).getbbox(), (630, 955, 650, 965))
        self.assertEqual(self.render({"x": 640}, {"depth": .5}).getbbox(),
                         (680, 955, 700, 965))
        self.assertEqual(self.render({"x": 640, "zoom": 2, "angle": 90}).getbbox(),
                         (530, 740, 550, 780))
        with self.assertRaises(ValueError):
            self.render({"zoom": 8}, {"depth": 40})

    def test_background(self):
        bg = Image.new("RGB", (1080, 1920))
        ImageDraw.Draw(bg).rectangle((730, 955, 749, 964), "blue")
        bg.save(self.path.parent / "bg.png")
        pose = {"x": 640, "zoom": 2, "angle": 90}
        frame = self.render(pose, {"fixed": True})
        self.assertEqual(frame.getpixel((540, 760)), (0, 0, 255))
        for opts in [{"bg_fixed": True}, {"bg_depth": 0}]:
            self.assertEqual(self.render(pose, **opts).getpixel((740, 960)), (0, 0, 255))

    def test_cache(self):
        pose = [740, 960, 31.4, 22, .6]
        layer = {"from": pose, "to": pose}
        expected = Image.new("RGB", (1080, 1920))
        dot = Image.new("RGBA", (20, 10), "red").resize((31, 16), Image.Resampling.LANCZOS)
        dot = dot.rotate(22, Image.Resampling.BICUBIC, expand=True)
        dot.putalpha(dot.getchannel("A").point(lambda a: a*.6))
        expected.paste(dot, (round(740-dot.width/2), round(960-dot.height/2)), dot)
        for _ in range(2):
            self.assertEqual(self.render(layer=layer).tobytes(), expected.tobytes())
        self.assertGreater(cells._styled_layer.cache_info().hits, 0)
        self.assertGreater(cells._fit_bg.cache_info().hits, 0)
        self.render(layer={"from": [740, 960, 20, 0, .5]})
        self.assertEqual(self.render().getpixel((740, 960)), (255, 0, 0))
        cells.clear_cache()
        for fn in [cells._fit_bg, cells.load_image, cells._styled_layer, cells._resized_layer]:
            self.assertEqual(fn.cache_info().currsize, 0)

    def test_override(self):
        with self.assertRaises(ValueError):
            self.render(caption_style="unknown")
        self.render(caption_style="impact_center")
        with patch.object(captions, "draw_caption") as draw:
            cells.renderer(self.path, "science_card")(0)
            self.assertEqual(draw.call_args.args[0], "impact_center")


class Captions(unittest.TestCase):
    def test_font_env(self):
        with patch.dict(os.environ), patch.object(fonts, "face", return_value=0):
            for name in ("one.ttf", "two.ttf"):
                os.environ["CEL_FONT_PATH"] = name
                self.assertEqual(fonts.resolve("meiryob.ttc")[0], Path(name))

    def test_styles(self):
        def draw(fn, *args):
            s.im = Image.new("RGB", (1080, 1920))
            s.d = ImageDraw.Draw(s.im, "RGBA")
            fn(*args, 0, 1, .5, top=False)
            return s.im

        original = draw(dense.typebeat)
        default = draw(captions.draw_caption, "default")
        self.assertEqual(original.tobytes(), default.tobytes())
        boxes = set()
        with patch.object(dense, "words", [("長い見出しABC"*5, "強調の言葉"*6)]):
            for style in captions.CAPTION_STYLES[1:]:
                frame = draw(captions.draw_caption, style)
                self.assertEqual(frame.size, (1080, 1920))
                boxes.add(frame.getbbox())
                tile = captions._text("長い台詞"*8, 144, 850, "white", 10)
                self.assertLessEqual(tile.width, 850)
        self.assertEqual(len(boxes), 4)
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            produce.arguments().parse_args(["preview", "--caption-style", "oops"])

    def test_templates(self):
        for name in ("two_char_short", "explainer_short"):
            root = Path("templates") / name
            table = root / "score.tsv"
            beats, rows = score.load(table)
            self.assertEqual(list(beats), [0, 60, 120, 180, 240])
            report = subprocess.check_output([sys.executable, "score.py", table], text=True)
            self.assertNotIn("Review", report)
            with patch.multiple(dense, rows=rows, beats=beats,
                                words=[(r["lead"], r["hit"]) for r in rows]), \
                    patch.object(s, "cuts", score.cuts(beats)):
                frame = cells.renderer(root / "layout.json")
                for start in beats[:-1]:
                    self.assertEqual(frame(start+30).size, (1080, 1920))
