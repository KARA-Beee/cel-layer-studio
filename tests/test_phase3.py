import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image
import cells
import dense
import overlays
import produce
import score
from verify_vendor import VENDOR, VendorVerificationError, verify_vendor

PAYLOAD = '</script><img src=x onerror=alert(1)><b>bold</b>'
TEMPLATE = Path("templates/overlay_short")


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)


class Vendor(Workspace):
    def test_distribution(self):
        verify_vendor()
        copy = shutil.copytree(VENDOR, self.root / "copy")
        file = copy / "torph/LICENSE"
        for change in ("extra", "modified", "missing", "symlink"):
            with self.subTest(change=change):
                extra = copy / "torph/.hidden"
                if change == "extra":
                    extra.touch()
                elif change == "modified":
                    file.write_bytes(b"modified")
                elif change == "missing":
                    file.unlink()
                elif os.name != "nt":
                    extra.symlink_to(file.resolve())
                else:
                    continue
                with self.assertRaises(VendorVerificationError):
                    verify_vendor(copy)
                extra.unlink(missing_ok=True)
                shutil.copy(VENDOR / "torph/LICENSE", file)


class Isolation(Workspace):
    @unittest.skipIf(os.name == "nt", "Creating Windows links can require elevated privileges")
    def test_symlink_escape(self):
        templates = self.root / "templates"
        templates.mkdir()
        secret = self.root / "secret.js"
        secret.write_text("private")
        (templates / "link.js").symlink_to(secret.resolve())
        handler = Mock(path="/templates/link.js")
        with patch.object(overlays, "TEMPLATES", templates.resolve()):
            overlays._Handler.do_GET(handler)
        handler.send_error.assert_called_once_with(403)


    def test_html(self):
        cue = {"hit": PAYLOAD, "lead": "&\u2028\u2029"}
        html = overlays.render_html(cue)
        self.assertIn("""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'none';">""", html)
        self.assertEqual(html.count("<script"), 2)
        data = html.split('id="cue-data">')[1].split("</script>")[0]
        self.assertFalse(set(data) & set("<>&\u2028\u2029"))
        self.assertEqual(json.loads(data), cue)
        self.assertIn('<script type="module" src="/templates/renderer.js"></script>', html)

    def test_server(self):
        with patch.object(overlays.ThreadingHTTPServer, "__init__", return_value=None) as init, \
                patch.object(overlays.OverlayHTTPServer, "server_port", 1234, create=True):
            server = overlays.OverlayHTTPServer("page")
            init.assert_called_once_with(("127.0.0.1", 0), overlays._Handler)
        for path in ["/", "/index.html", "/templates/renderer.js", "/vendor/text-animation/torph/dist/index.mjs",
                     "/templates/../README.md", "/templates/%2e%2e/styles.css", "/templates/%00",
                     "/templates/%5cstyles.css", "/vendor/text-animation/../../cells.py", "/cells.py"]:
            with self.subTest(path=path):
                handler = Mock(path=path, server=server)
                overlays._Handler.do_GET(handler)
                if path in ("/", "/index.html", "/templates/renderer.js", "/vendor/text-animation/torph/dist/index.mjs"):
                    handler.send_response.assert_called_once_with(200)
                else:
                    self.assertIn(handler.send_error.call_args.args[0], (403, 404))

    def test_flags(self):
        with patch.dict(os.environ, CEL_BROWSER_NO_SANDBOX="0"):
            args = overlays.build_browser_args("chrome", "profile")
        self.assertNotIn("--disable-web-security", args)
        self.assertNotIn("--no-sandbox", args)
        self.assertIn("--remote-debugging-address=127.0.0.1", args)
        self.assertIn("--remote-debugging-port=0", args)

    def test_fetch(self):
        page = object.__new__(overlays.CDP)
        page.origin = "http://127.0.0.1:1234/"
        page.serial = 0
        messages = []
        page._send = lambda data: messages.append(json.loads(data))
        urls = [page.origin + "index.html", "file:///example", "about:blank", "data:,test",
                "http://127.0.0.1:12345/", "https://example.org/", "http://127.0.0.1:1234@example.org/"]
        page._receive = Mock(side_effect=[
            dict(method="Fetch.requestPaused", params=dict(requestId=str(i), request=dict(url=url)))
            for i, url in enumerate(urls)
        ] + [dict(id=1, result={})])
        page.call("Fetch.enable")
        self.assertEqual([m["method"] for m in messages[1:]],
                         ["Fetch.continueRequest"] * 4 + ["Fetch.failRequest"] * 3)
        self.assertEqual(messages[-1]["params"]["errorReason"], "BlockedByClient")

    def test_fragmented_websocket(self):
        page = object.__new__(overlays.CDP)
        page.reader = io.BytesIO(b'\x01\x05{"x":\x89\x01!\x80\x021}')
        page._send = Mock()
        self.assertEqual(page._receive(), {"x": 1})
        page._send.assert_called_once_with(b"!", 10)


class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            overlays.find_browser()
            with overlays.OverlayHTTPServer("probe") as server:
                assert server.server_address[0] == "127.0.0.1"
        except (PermissionError, RuntimeError) as exc:
            raise unittest.SkipTest(f"Local Chrome or loopback unavailable: {exc}") from exc

    def test_presets(self):
        for preset in overlays.PRESETS:
            with self.subTest(preset=preset), overlays.overlay_page(
                    dict(preset=preset, lead="文字", hit=PAYLOAD, seconds=2)) as page:
                self.assertEqual(page.evaluate("document.querySelectorAll('img,b,main script').length"), 0)
                self.assertEqual(page.evaluate("document.scripts.length"), 2)
                text = page.evaluate('document.querySelector("[torph-sr], #hit:not([torph-root])").textContent')
                self.assertEqual(text.replace("\xa0", " "), PAYLOAD)
                mid = .81 if preset == "torph_morph" else .22
                data = page.screenshot(mid)
                final = page.screenshot(1.9)
                self.assertNotEqual(data, final)
                self.assertEqual(data, page.screenshot(mid))
                with Image.open(io.BytesIO(final)) as image:
                    self.assertEqual(image.mode, "RGBA")
                    self.assertEqual(image.size, (1080, 1920))
                    self.assertEqual(image.getchannel("A").getextrema(), (0, 255))
                    left, top, right, bottom = image.getbbox()
                    self.assertTrue(0 < left < right < 1080 and 0 < top < bottom < 1920)


class Composition(Workspace):
    def test_frames(self):
        self.addCleanup(cells.clear_cache)
        layout = self.root / "layout.json"
        Image.new("RGB", (1, 1)).save(self.root / "back.png")
        folder = self.root / "shot_00"
        folder.mkdir()
        for i, color in enumerate([(255, 0, 0, 128), (0, 255, 0, 255)]):
            Image.new("RGBA", (1080, 1920), color).save(folder / f"frame_{i:06d}.png")
        shot = dict(bg="back.png", layers=[])

        def renderer(directory=None):
            layout.write_text(json.dumps([shot] + [dict(bg="back.png", layers=[])] * (len(dense.rows)-1)))
            return cells.renderer(layout, overlay_dir=directory)

        with patch("captions.draw_caption") as caption:
            base = renderer()(0).tobytes()
            self.assertEqual(renderer(self.root)(0).tobytes(), base)
            shot["overlay"] = dict(preset="anime_kinetic", span=[.25, .75], opacity=.5)
            self.assertEqual(renderer()(0).tobytes(), base)
            self.assertEqual(caption.call_count, 3)
            caption.reset_mock()
            frame = renderer(self.root)
            for u, pixel in [(0, (0, 0, 0)), (.25, (64, 0, 0)), (.5, (0, 128, 0)), (.8, (0, 0, 0))]:
                self.assertEqual(frame(dense.beats[1]*u).getpixel((0, 0)), pixel)
            caption.assert_not_called()
            shot["overlay"] = dict(sequence="shot_00", suppress_caption=False)
            self.assertEqual(renderer()(0).getpixel((0, 0)), (128, 0, 0))
            caption.assert_called_once()

    def test_sequence_clock(self):
        cue = dict(preset="rough_highlight", seconds=.05)
        with patch("overlays.overlay_page") as open_page:
            page = open_page.return_value.__enter__.return_value
            page.screenshot.return_value = b"frame"
            self.assertEqual(overlays.render_sequence(cue, 60, self.root), 3)
        self.assertEqual([call.args[0] for call in page.screenshot.call_args_list], [0, 1/60, 2/60])
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         [f"frame_{i:06d}.png" for i in range(3)])

    def test_batch(self):
        with patch("overlays.render_sequence", return_value=120) as render:
            result = overlays.render_layout_overlays(TEMPLATE / "layout.json", TEMPLATE / "score.tsv", 60, self.root)
        self.assertEqual(json.loads((self.root / "overlays_manifest.json").read_text()), result)
        self.assertEqual([item["preset"] for item in result["shots"]], ["anime_kinetic", "rough_highlight", "torph_morph"])
        beats, rows = score.load(TEMPLATE / "score.tsv")
        for j, call in enumerate(render.call_args_list):
            cue, fps, out = call.args
            self.assertEqual((cue["hit"], cue["seconds"], fps, out),
                             (rows[j]["hit"], 2, 60, self.root / f"shot_{j:02d}"))
        with patch.multiple(dense, beats=beats, rows=rows), patch.object(cells.s, "cuts", score.cuts(beats)):
            frame = cells.renderer(TEMPLATE / "layout.json")
            for start in beats[:-1]:
                self.assertEqual(frame(start+30).size, (1080, 1920))

    def test_worker_flags(self):
        args = ["produce.py", "render", "--silent", "--cells", "layout.json", "--overlay-render",
                "--overlay-dir", "frames", "--fps", "60"]
        events = []
        def run(cmd, **kwargs):
            events.append(cmd)
            if cmd[0] == "ffmpeg":
                cmd[-1].touch()
        cwd = Path.cwd()
        with patch.dict(os.environ), patch("sys.argv", args), patch.object(produce, "load", return_value=([0, 60], [])), \
                patch("cells.renderer") as renderer, patch("overlays.render_layout_overlays", side_effect=lambda *a: events.append(a)), \
                patch("produce.sp.run", side_effect=run):
            try:
                os.chdir(self.root)
                produce.main()
            finally:
                os.chdir(cwd)
        self.assertEqual(events[0][-1], Path("frames"))
        self.assertEqual(events[1][-2:], ["--overlay-dir", Path("frames")])
        self.assertNotIn("--overlay-render", events[1])
        self.assertEqual(renderer.call_args.kwargs["overlay_dir"], Path("frames"))
