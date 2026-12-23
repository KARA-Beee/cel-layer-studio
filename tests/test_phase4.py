import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw

import cells
import dense
import overlays


PRESETS = ("rich_subtitle", "prop_tag", "prop_note", "prop_badge", "comic_burst",
           "odometer_counter", "thermometer_gauge", "cpu_formula")


class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            overlays.find_browser()
            with overlays.OverlayHTTPServer("probe"):
                pass
        except (PermissionError, RuntimeError) as exc:
            raise unittest.SkipTest(f"Local Chrome or loopback unavailable: {exc}") from exc

    def test_rich_text(self):
        literal = "</script><img src=x onerror=alert(1)> ]] [[other:foo]] [[em:]] "
        tail = " [[accent:foo"
        text = literal + "[[accent:A]][[em:B]][[cool:C]][[warm:D]]" + tail
        with overlays.overlay_page(dict(preset="rich_subtitle", hit=text)) as page:
            self.assertEqual(page.evaluate("document.querySelector('#hit').textContent"), literal + "ABCD" + tail)
            self.assertEqual(page.evaluate("document.querySelectorAll('img, main script').length"), 0)
            self.assertEqual(page.evaluate("Array.from(document.querySelectorAll('#hit span'), s => s.className)"),
                             ["hl hl-" + kind for kind in ("accent", "em", "cool", "warm")])

    def test_motion(self):
        self.assertEqual(overlays.PRESETS[3:], PRESETS)
        for preset in PRESETS:
            cue = dict(preset=preset, seconds=2, lead="比較", hit="温度の[[warm:変化]]" * 4,
                       variant="pin", end_value=12345, unit="頭", cold_label="中", cold_value="4℃",
                       lines=["1 + 2", "3 × 4"], result="12")
            with self.subTest(preset=preset), overlays.overlay_page(cue) as page:
                early = page.screenshot(.05)
                late = page.screenshot(cue["seconds"] * .8)
                self.assertEqual(page.screenshot(.05), early)
                with Image.open(io.BytesIO(early)) as a, Image.open(io.BytesIO(late)) as b:
                    for frame in (a, b):
                        self.assertEqual(frame.mode, "RGBA")
                        self.assertGreater(frame.getchannel("A").getextrema()[1], 0)
                        x, y, right, bottom = frame.getbbox()
                        self.assertTrue(0 < x < right < 1080 and 0 < y < bottom < 1920)
                    self.assertTrue(any(high for _, high in ImageChops.difference(a, b).getextrema()))


class Layout(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(directory.cleanup)
        self.addCleanup(cells.clear_cache)
        self.root = Path(directory.name)
        self.layout = self.root / "layout.json"
        Image.new("RGB", (2, 2)).save(self.root / "bg.png")
        for color in ("red", "blue"):
            Image.new("RGB", (10, 10), color).save(self.root / (color + ".png"))
        self.shot = dict(bg="bg.png", layers=[], bg_fixed=True)
        caption = patch("captions.draw_caption")
        self.caption = caption.start()
        self.addCleanup(caption.stop)

    def renderer(self):
        self.layout.write_text(json.dumps([self.shot] + [dict(layers=[])] * (len(dense.rows)-1)))
        return cells.renderer(self.layout, overlay_dir=self.root)

    def mark(self, name, color="white"):
        folder = self.root / name
        folder.mkdir()
        im = Image.new("RGBA", (1080, 1920))
        ImageDraw.Draw(im).rectangle((510, 950, 569, 969), fill=color)
        im.save(folder / "frame_000000.png")

    def test_stack(self):
        self.mark("a")
        for color, width in (("red", 40), ("blue", 20)):
            pose = [540, 960, width, 0, 1]
            self.shot["layers"].append({"file": color + ".png", "from": pose, "to": pose})
        red, blue, white = (255, 0, 0), (0, 0, 255), (255, 255, 255)
        for z, expected in (("back", (blue, red)), ("mid", (blue, white)), ("front", (white, white)),
                            (-5, (blue, red)), (1, (blue, white)), (20, (white, white))):
            with self.subTest(z=z):
                self.caption.reset_mock()
                self.shot["overlay"] = dict(sequence="a", z_order=z)
                frame = self.renderer()(0)
                self.assertEqual((frame.getpixel((540, 960)), frame.getpixel((555, 960))), expected)
                self.assertEqual(self.caption.called, z != "front")

    def test_placement(self):
        def bounds(image):
            # Ignore faint bicubic resampling fringes.
            return image.point(lambda n: 255 if n >= 128 else 0).getbbox()

        self.mark("shot_00")
        self.shot["camera"] = {"from": [540, 960], "to": [740, 960]}
        spec = dict(preset="prop_note", x=100, y=-60, rotation=90, scale=2, depth=.5)
        self.shot["overlay"] = spec
        frame = self.renderer()
        self.assertEqual(bounds(frame(0)), (620, 840, 660, 960))
        last = dense.beats[1] - 1
        self.assertEqual(bounds(frame(last)), (520, 840, 560, 960))
        self.shot["camera"] = dict(zoom=3, angle=180)
        spec.update(scale=1, rotation=0, y=0)
        self.assertEqual(bounds(self.renderer()(0)), (520, 700, 560, 820))
        spec.update(scale=2, rotation=90, y=-60)
        spec["fixed"] = True
        self.assertEqual(bounds(self.renderer()(last)), (620, 840, 660, 960))
        self.shot["overlay"] = {"preset": "prop_note"}
        self.assertEqual(self.renderer()(last).getbbox(), (510, 950, 570, 970))

    def test_multiple(self):
        self.mark("shot_00_00")
        self.mark("shot_00_01", "red")
        specs = [dict(preset="prop_note", z_order="back", suppress_caption=False),
                 dict(preset="prop_badge", x=30)]
        for key in ("overlay", "overlays"):
            self.shot[key] = specs
            frame = self.renderer()(0)
            self.assertEqual(frame.getpixel((520, 960)), (255, 255, 255))
            self.assertEqual(frame.getpixel((540, 960)), (255, 0, 0))
            self.shot.pop(key)
        self.assertEqual(self.caption.call_count, 2)
        self.layout.write_text(json.dumps([dict(overlays=specs), dict(overlay=[{"sequence": "a"}, specs[0]]),
                                           dict(overlay=specs[1])]))
        with patch("overlays.render_sequence", return_value=120):
            manifest = overlays.render_layout_overlays(self.layout, "templates/overlay_short/score.tsv", 60, self.root)
        self.assertEqual([row["directory"] for row in manifest["shots"]],
                         ["shot_00_00", "shot_00_01", "shot_01_01", "shot_02"])

    def test_invalid(self):
        for key, value in (("z_order", True), ("z_order", "above"), ("depth", "1"), ("fixed", 1),
                           ("scale", 0), ("rotation", None), ("x", float("inf")), ("y", False)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.shot["overlays"] = [{key: value}]
                self.renderer()

    def test_cache(self):
        folder = self.root / "frames"
        folder.mkdir()
        for i in range(16):
            Image.new("RGBA", (1, 1), (i, 0, 0, 255)).save(folder / f"{i:02d}.png")
        self.shot["overlay"] = dict(sequence="frames")
        frame = self.renderer()
        for i in range(16):
            self.assertEqual(frame(dense.beats[1]*i/16).getpixel((0, 0))[0], i)
        info = cells._load_overlay.cache_info()
        self.assertLessEqual(info.maxsize, 8)
        self.assertLessEqual(info.currsize, 8)
        cells.clear_cache()
        self.assertEqual(cells._load_overlay.cache_info().currsize, 0)


class Cleanup(unittest.TestCase):
    @patch("overlays.time.sleep")
    @patch("overlays.shutil.rmtree")
    def test_retry(self, remove, sleep):
        busy = OSError(39, "Directory not empty")
        remove.side_effect = [busy, busy, None]
        overlays._cleanup_profile("profile")
        self.assertEqual(remove.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

        def persistent_failure(path, ignore_errors=False):
            if not ignore_errors:
                raise busy

        remove.side_effect = persistent_failure
        overlays._cleanup_profile("profile")
        remove.assert_called_with("profile", ignore_errors=True)
