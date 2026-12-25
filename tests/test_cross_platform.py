import os
from pathlib import Path
import tempfile
import unittest
import unicodedata
from unittest.mock import Mock, patch

import fonts
import overlays


class FontLookup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        fonts.catalogue.cache_clear()
        fonts._resolve.cache_clear()
        self.addCleanup(fonts.catalogue.cache_clear)
        self.addCleanup(fonts._resolve.cache_clear)

    def test_missing_folder_is_empty(self):
        self.assertEqual(fonts.catalogue(self.folder / "missing"), {})
        file = self.folder / "not-a-dir"
        file.write_text("x", encoding="utf-8")
        self.assertEqual(fonts.catalogue(file), {})

    def test_nfd_filename_matches_nfc_candidate(self):
        nfc = "ヒラギノ角ゴシック W6.ttc"
        nfd = unicodedata.normalize("NFD", nfc)
        self.assertNotEqual(nfc, nfd)
        path = self.folder / nfd
        path.write_bytes(b"font")
        found = fonts.catalogue(self.folder)
        self.assertEqual(found.get(fonts.font_key(nfc)), path)
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(fonts, "roots", return_value=[self.folder]), \
                patch.object(fonts, "face", return_value=0), \
                patch.object(fonts.sys, "platform", "darwin"):
            self.assertEqual(fonts.resolve("meiryob.ttc")[0], path)

    def test_windows_falls_back_to_yu_gothic(self):
        path = self.folder / "YuGothB.ttc"
        path.write_bytes(b"font")
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(fonts, "roots", return_value=[self.folder]), \
                patch.object(fonts, "face", return_value=0), \
                patch.object(fonts.sys, "platform", "win32"):
            self.assertEqual(fonts.resolve("meiryob.ttc")[0], path)

    def test_utf8_text_roundtrip(self):
        path = self.folder / "note.txt"
        path.write_text("日本語の字幕", encoding="utf-8")
        self.assertEqual(path.read_text(encoding="utf-8"), "日本語の字幕")


class BrowserLookup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def executable(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        path.chmod(0o755)
        return path

    def test_macos_application_paths(self):
        home_chrome = self.executable(
            self.folder / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        system_edge = Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
        real = overlays._usable_browser

        def only_mac_apps(candidate):
            # Ignore browsers installed elsewhere so the macOS locations decide the result.
            if ".app/Contents/MacOS/" not in str(candidate).replace("\\", "/"):
                return None
            return real(candidate)

        env = {k: v for k, v in os.environ.items() if k != "CEL_BROWSER_PATH"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(overlays.sys, "platform", "darwin"), \
                patch.object(overlays.Path, "home", return_value=self.folder), \
                patch.object(overlays, "_usable_browser", side_effect=only_mac_apps):
            found = Path(overlays.find_browser())
        if real(system_edge) or any(real(Path("/Applications") / name) for name in overlays.MAC_BROWSERS):
            self.assertIn(Path("/Applications"), found.parents)
        else:
            self.assertEqual(found, home_chrome)

    def test_macos_paths_are_not_used_elsewhere(self):
        self.executable(self.folder / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        seen = []
        real = overlays._usable_browser

        def record(candidate):
            seen.append(str(candidate))
            return real(candidate)

        env = {k: v for k, v in os.environ.items() if k != "CEL_BROWSER_PATH"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(overlays.sys, "platform", "linux"), \
                patch.object(overlays, "_usable_browser", side_effect=record):
            try:
                overlays.find_browser()
            except RuntimeError:
                # macOS runners may have no Linux browser candidate. The recorded
                # candidates are still checked below.
                pass
        self.assertTrue(seen)
        self.assertFalse(any(".app/" in item.replace("\\", "/") for item in seen))

    def test_directory_is_not_a_browser(self):
        folder = self.folder / "chrome"
        folder.mkdir()
        self.assertIsNone(overlays._usable_browser(folder))
        self.assertIsNone(overlays._usable_browser(self.folder / "missing-browser"))

    def test_explicit_browser_must_be_a_file(self):
        browser = self.executable(self.folder / "custom-chrome")
        with patch.dict(os.environ, {"CEL_BROWSER_PATH": str(browser)}):
            self.assertEqual(Path(overlays.find_browser()), browser)
        with patch.dict(os.environ, {"CEL_BROWSER_PATH": str(self.folder)}):
            with self.assertRaises(RuntimeError):
                overlays.find_browser()


class BrowserStop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_taskkill_uses_system_copy(self):
        taskkill = self.folder / "System32" / "taskkill.exe"
        taskkill.parent.mkdir()
        taskkill.write_bytes(b"")
        with patch.dict(os.environ, {"SystemRoot": str(self.folder), "WINDIR": str(self.folder)}):
            self.assertEqual(Path(overlays._taskkill_executable()), taskkill)

    def test_taskkill_falls_back_to_windir_then_name(self):
        taskkill = self.folder / "System32" / "taskkill.exe"
        taskkill.parent.mkdir()
        taskkill.write_bytes(b"")
        missing = str(self.folder / "missing")
        with patch.dict(os.environ, {"SystemRoot": missing, "WINDIR": str(self.folder)}):
            self.assertEqual(Path(overlays._taskkill_executable()), taskkill)
        with patch.dict(os.environ, {"SystemRoot": missing, "WINDIR": missing}):
            self.assertEqual(overlays._taskkill_executable(), "taskkill")
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("SYSTEMROOT", "WINDIR")}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(overlays._taskkill_executable(), "taskkill")

    def test_windows_stop_runs_absolute_taskkill(self):
        taskkill = self.folder / "System32" / "taskkill.exe"
        taskkill.parent.mkdir()
        taskkill.write_bytes(b"")
        from unittest.mock import Mock
        process = Mock(pid=4321)
        with patch.dict(os.environ, {"SystemRoot": str(self.folder)}), \
                patch.object(overlays.os, "name", "nt"), \
                patch.object(overlays.subprocess, "run") as run:
            overlays._stop_browser(process)
        self.assertEqual(run.call_args.args[0], [str(taskkill), "/PID", "4321", "/T", "/F"])
        process.wait.assert_called_once_with(5)
