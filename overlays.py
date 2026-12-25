"""Render local caption pages to transparent PNG sequences via Chrome DevTools."""
import argparse
import base64
from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection, parse_headers
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import unquote

from timing import rate
from verify_vendor import VENDOR, verify_vendor

HOST = "127.0.0.1"
TEMPLATES = Path(__file__).resolve().parent / "overlay_templates"
PRESETS = ("anime_kinetic", "rough_highlight", "torph_morph",
           "rich_subtitle", "prop_tag", "prop_note", "prop_badge", "comic_burst",
           "odometer_counter", "thermometer_gauge", "cpu_formula")
MARKS = ("highlight", "underline", "circle", "box")


def render_html(cue):
    data = json.dumps(cue, ensure_ascii=False, allow_nan=False)
    for char in "<>&\u2028\u2029":
        data = data.replace(char, f"\\u{ord(char):04x}")
    return (TEMPLATES / "index.html").read_text("utf-8").replace("__CUE_DATA__", data)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = unquote(self.path.split("?", 1)[0])
        if ".." in path or "\\" in path or "\0" in path:
            return self.send_error(403)
        if path in ("/", "/index.html"):
            body, mime = self.server.html, "text/html; charset=utf-8"
        else:
            for prefix, root in (("/templates/", TEMPLATES), ("/vendor/text-animation/", VENDOR)):
                if path.startswith(prefix):
                    break
            else:
                return self.send_error(404)
            try:
                file = root / path[len(prefix):]
                if root.is_symlink() or not file.resolve().is_relative_to(root):
                    return self.send_error(403)
                mime = {".css": "text/css", ".js": "text/javascript",
                        ".mjs": "text/javascript", ".html": "text/html"}.get(file.suffix)
                if not mime or not file.is_file():
                    return self.send_error(404)
                body = file.read_bytes()
            except (OSError, ValueError):
                return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


class OverlayHTTPServer(ThreadingHTTPServer):
    def __init__(self, html):
        self.html = html.encode("utf-8")
        super().__init__((HOST, 0), _Handler)
        self.url = f"http://{HOST}:{self.server_port}/"

    def __enter__(self):
        self.thread = threading.Thread(target=self.serve_forever, args=(.05,), daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.shutdown()
        self.thread.join()
        self.server_close()


MAC_BROWSERS = ("Google Chrome.app/Contents/MacOS/Google Chrome",
                "Chromium.app/Contents/MacOS/Chromium",
                "Microsoft Edge.app/Contents/MacOS/Microsoft Edge")


def _usable_browser(candidate):
    """Return an executable browser file, or None. Directories and missing paths are skipped."""
    if not candidate:
        return None
    path = Path(candidate)
    try:
        if path.is_file() and (os.name == "nt" or os.access(path, os.X_OK)):
            return str(path)
    except OSError:
        return None
    found = shutil.which(str(candidate))
    if not found:
        return None
    try:
        resolved = Path(found)
        if resolved.is_file() and (os.name == "nt" or os.access(resolved, os.X_OK)):
            return found
    except OSError:
        return None
    return None


def find_browser():
    candidates = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                  "/opt/google/chrome/chrome", "msedge", "chrome"]
    for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if key in os.environ:
            for path in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
                candidates.append(str(Path(os.environ[key]) / path))
    if sys.platform == "darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            candidates.extend(str(base / path) for path in MAC_BROWSERS)
    if os.getenv("CEL_BROWSER_PATH"):
        candidates = [os.environ["CEL_BROWSER_PATH"]]
    for candidate in candidates:
        if found := _usable_browser(candidate):
            return found
    raise RuntimeError("Chrome, Chromium or Edge required for overlays. Set CEL_BROWSER_PATH.")


def build_browser_args(browser, profile):
    args = [str(browser), "--headless=new", "--disable-gpu", "--remote-debugging-port=0",
            "--remote-debugging-address=127.0.0.1", f"--user-data-dir={profile}",
            "--window-size=1080,1920", "--force-device-scale-factor=1", "--hide-scrollbars",
            "--mute-audio", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--disable-dev-shm-usage", "--no-proxy-server",
            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
    if sys.platform.startswith("linux") and os.getenv("CEL_BROWSER_NO_SANDBOX") == "1":
        args.append("--no-sandbox")
    return args + ["about:blank"]


@contextmanager
def _browser():
    profiles = Path.cwd() / "build" / "browser-profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    folder = tempfile.mkdtemp(dir=profiles)
    try:
        active = Path(folder) / "DevToolsActivePort"
        args = build_browser_args(find_browser(), folder)
        with tempfile.TemporaryFile(dir=folder) as log:
            process = subprocess.Popen(args, stderr=log, stdout=subprocess.DEVNULL)
            try:
                deadline = time.monotonic() + 20
                while process.poll() is None and time.monotonic() < deadline:
                    if active.exists():
                        try:
                            port = int(active.read_text(encoding="utf-8").splitlines()[0])
                            http = HTTPConnection(HOST, port, timeout=3)
                            try:
                                http.request("GET", "/json/list")
                                pages = json.load(http.getresponse())
                            finally:
                                http.close()
                            target = next(p["id"] for p in pages if p["type"] == "page")
                        except (OSError, ValueError, IndexError, StopIteration):
                            pass
                        else:
                            yield port, target
                            return
                    time.sleep(.05)
                log.seek(0)
                raise RuntimeError("Browser startup failed: " + log.read().decode(errors="replace")[-1500:])
            finally:
                _stop_browser(process)

    finally:
        _cleanup_profile(folder)


def _taskkill_executable():
    # Use the system copy so a taskkill.exe earlier on PATH or in the working folder is not run.
    for key in ("SystemRoot", "WINDIR"):
        root = os.environ.get(key)
        if root:
            # os.path, not Path: tests patch os.name, which changes Path's flavour.
            candidate = os.path.join(root, "System32", "taskkill.exe")
            try:
                if os.path.isfile(candidate):
                    return str(candidate)
            except OSError:
                pass
    return "taskkill"


def _stop_browser(process):
    # Windows does not end child processes when the parent is terminated, and those
    # children keep the temporary profile locked.
    if os.name == "nt":
        subprocess.run([_taskkill_executable(), "/PID", str(process.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    elif process.poll() is None:
        process.terminate()
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _cleanup_profile(folder):
    # Chrome children may still be flushing files after the parent exits.
    for _ in range(40):
        try:
            shutil.rmtree(folder)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(.05)
    shutil.rmtree(folder, ignore_errors=True)


class CDP:
    """Single outstanding command, plus asynchronous Fetch responses."""
    def __init__(self, sock, target, origin):
        self.sock = sock
        self.reader = sock.makefile("rb")
        self.origin = origin
        self.serial = 0
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((f"GET /devtools/page/{target} HTTP/1.1\r\nHost: {HOST}:{sock.getpeername()[1]}\r\n"
                      "Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
                      f"Sec-WebSocket-Key: {key}\r\n\r\n").encode())
        status = self.reader.readline()
        headers = parse_headers(self.reader)
        digest = hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
        if b" 101 " not in status or headers.get("Sec-WebSocket-Accept") != base64.b64encode(digest).decode():
            raise RuntimeError("DevTools WebSocket handshake failed")

    def _send(self, data, opcode=1):
        size = len(data)
        if size < 126:
            header = bytes([128 | size])
        elif size < 65536:
            header = struct.pack("!BH", 254, size)
        else:
            header = struct.pack("!BQ", 255, size)
        mask = os.urandom(4)
        self.sock.sendall(bytes([128 | opcode]) + header + mask +
                          bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _receive(self):
        data = bytearray()
        while True:
            header = self.reader.read(2)
            if len(header) != 2:
                raise ConnectionError("DevTools disconnected")
            first, size = header
            if size >= 128 or first & 112:
                raise ConnectionError("Invalid Chrome frame")
            if size in (126, 127):
                size = int.from_bytes(self.reader.read(2 if size == 126 else 8), "big")
            payload = self.reader.read(size)
            opcode = first & 15
            if opcode == 8:
                self._send(payload, 8)
                raise ConnectionError("DevTools closed")
            if opcode == 9:
                self._send(payload, 10)
                continue
            if opcode == 10:
                continue
            data.extend(payload)
            if first & 128:
                return json.loads(data)

    def _command(self, method, params):
        self.serial += 1
        self._send(json.dumps(dict(id=self.serial, method=method, params=params)).encode())
        return self.serial

    def call(self, method, **params):
        serial = self._command(method, params)
        while True:
            msg = self._receive()
            if "error" in msg:
                raise RuntimeError(msg["error"])
            if msg.get("id") == serial:
                return msg["result"]
            if msg.get("method") == "Fetch.requestPaused":
                request = msg["params"]
                url = request["request"]["url"]
                token = dict(requestId=request["requestId"])
                if url.startswith((self.origin, "file://", "data:")) or url == "about:blank":
                    self._command("Fetch.continueRequest", token)
                else:
                    self._command("Fetch.failRequest", dict(token, errorReason="BlockedByClient"))
            if msg.get("method") == "Runtime.exceptionThrown":
                raise RuntimeError(msg["params"]["exceptionDetails"])

    def evaluate(self, expression):
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

    def screenshot(self, seconds):
        self.evaluate(f"window.__celRenderAt({float(seconds)})")
        result = self.call("Page.captureScreenshot", format="png", omitBackground=True)
        return base64.b64decode(result["data"])


@contextmanager
def overlay_page(cue):
    verify_vendor()
    with OverlayHTTPServer(render_html(cue)) as server, _browser() as (port, target):
        with socket.create_connection((HOST, port), timeout=20) as sock:
            page = CDP(sock, target, server.url)
            with page.reader:
                page.call("Fetch.enable")
                page.call("Runtime.enable")
                page.call("Emulation.setDeviceMetricsOverride", width=1080, height=1920,
                          deviceScaleFactor=1, mobile=False)
                page.call("Emulation.setDefaultBackgroundColorOverride", color=dict(r=0, g=0, b=0, a=0))
                navigation = page.call("Page.navigate", url=server.url)
                if "errorText" in navigation:
                    raise RuntimeError(navigation["errorText"])
                deadline = time.monotonic() + 12
                while not page.evaluate("typeof window.__celRenderAt === 'function'"):
                    if time.monotonic() > deadline:
                        raise RuntimeError("Overlay modules failed to initialize")
                    time.sleep(.03)
                yield page


def render_sequence(cue, fps, out):
    if cue["preset"] not in PRESETS or cue.get("annotation_type", "highlight") not in MARKS:
        raise ValueError("Unknown overlay preset or annotation type")
    seconds = cue["seconds"]
    if not math.isfinite(seconds) or seconds <= 0 or fps <= 0:
        raise ValueError("Expected positive seconds and fps")
    count = max(1, round(seconds * fps))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with overlay_page(cue) as page:
        for i in range(count):
            (out / f"frame_{i:06d}.png").write_bytes(page.screenshot(i / fps))
    for path in out.glob("frame_*.png"):
        number = path.stem[6:]
        if len(number) == 6 and number.isdecimal() and int(number) >= count:
            path.unlink()
    return count


def overlay_specs(shot, j):
    """Keep list indices stable even when a sequence needs no browser pass."""
    specs = shot.get("overlays", shot.get("overlay"))
    base = f"shot_{j:02d}"
    if isinstance(specs, dict) and "overlays" not in shot:
        yield specs, base
    elif isinstance(specs, list):
        for k, spec in enumerate(specs):
            if not isinstance(spec, dict):
                raise ValueError("Expected overlay object")
            yield spec, f"{base}_{k:02d}"
    elif specs is not None:
        raise ValueError("Expected overlay object or list")


def render_layout_overlays(layout_path, score_path, fps, out):
    from score import load
    beats, rows = load(score_path)
    shots = json.loads(Path(layout_path).read_text("utf-8-sig"))
    if not isinstance(shots, list) or len(shots) != len(rows):
        raise ValueError("Expected one shot per score cue")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"fps": float(fps), "shots": []}
    for j, (shot, row) in enumerate(zip(shots, rows)):
        for spec, folder in overlay_specs(shot, j):
            if "sequence" in spec:
                continue
            start, end = spec.get("span", [0, 1])
            if not 0 <= start < end <= 1:
                raise ValueError("Bad overlay span")
            seconds = int(beats[j + 1] - beats[j]) / 30 * (end - start)
            cue = dict(lead=row["lead"], hit=row["hit"], top=shot.get("top", False))
            cue.update(spec, seconds=seconds)
            count = render_sequence(cue, fps, out / folder)
            manifest["shots"].append(dict(shot=j, directory=folder, frames=count, preset=cue["preset"]))
    (out / "overlays_manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    render = commands.add_parser("render")
    batch = commands.add_parser("batch")
    for command in (render, batch):
        command.add_argument("--fps", type=rate, default=60)
        command.add_argument("--out", type=Path, required=True)
    render.add_argument("--preset", choices=PRESETS, required=True)
    render.add_argument("--lead", required=True)
    render.add_argument("--hit", required=True)
    render.add_argument("--seconds", type=float, default=2)
    render.add_argument("--top", action="store_true")
    render.add_argument("--annotation-type", choices=MARKS, default="highlight")
    render.add_argument("--accent", default="#FFD54F")
    render.add_argument("--font-family")
    batch.add_argument("--layout", type=Path, required=True)
    batch.add_argument("--score", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "verify":
        verify_vendor()
        print("Vendor files verified")
    elif args.command == "batch":
        render_layout_overlays(args.layout, args.score, args.fps, args.out)
    else:
        cue = {k: v for k, v in vars(args).items() if k not in ("command", "fps", "out")}
        render_sequence(cue, args.fps, args.out)


if __name__ == "__main__":
    main()
