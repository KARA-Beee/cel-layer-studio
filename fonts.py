"""Resolve the original Windows font roles, including Japanese TTC faces."""

import os
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from PIL import ImageFont

SANS = ("NotoSansCJK-Bold.ttc", "NotoSansCJKjp-Bold.otf", "ipaexg.ttf",
        "BIZUDPGothic-Bold.ttf", "NotoSansCJK-Regular.ttc", "ヒラギノ角ゴシック W6.ttc",
        # Yu Gothic ships with English Windows; Meiryo is a Japanese supplemental font.
        "YuGothB.ttc", "YuGothM.ttc", "BIZ-UDGothicB.ttc",
        "ヒラギノ角ゴシック W3.ttc", "Hiragino Sans GB.ttc")
SERIF = ("NotoSerifCJK-Bold.ttc", "NotoSerifCJKjp-Bold.otf", "ipaexm.ttf",
         "BIZUDPMincho-Bold.ttf", "NotoSerifCJK-Regular.ttc", "ヒラギノ明朝 ProN.ttc",
         "ヒラギノ明朝 ProN W6.ttc", "ヒラギノ明朝 ProN W3.ttc", "yumin.ttf")
LATIN = "arialbd.ttf"
ROLES = {
    "meiryob.ttc": SANS,
    "yumindb.ttf": SERIF + SANS,
    "BIZ-UDGothicB.ttc": SANS,
    "YuGothB.ttc": SANS,
    LATIN: ("Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf") + SANS,
}


def roots():
    if sys.platform == "win32":
        # Windows is not always installed on C:. Per-user fonts live under LOCALAPPDATA.
        windows = Path(os.environ.get("WINDIR") or os.environ.get("SystemRoot") or "C:/Windows")
        found = [windows / "Fonts"]
        if os.environ.get("LOCALAPPDATA"):
            found.append(Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Windows/Fonts")
        return found
    if sys.platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
            Path.home() / ".local/share/fonts", Path.home() / ".fonts"]


def font_key(name):
    # macOS stores Japanese file names decomposed (NFD); compare them composed (NFC).
    return unicodedata.normalize("NFC", str(name)).casefold()


@lru_cache
def catalogue(folder):
    folder = Path(folder)
    found = {}
    if not folder.is_dir():
        return found
    try:
        for p in folder.rglob("*"):
            if p.suffix.lower() in (".ttf", ".ttc", ".otf", ".otc"):
                found.setdefault(font_key(p.name), p)
    except OSError:
        pass
    return found


@lru_cache
def face(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    for index in range(256):
        try:
            family = ImageFont.truetype(str(path), 16, index=index).getname()[0]
        except OSError:
            if not index:
                raise
            break
        if family.upper().endswith("JP") or path.suffix.lower() not in (".ttc", ".otc"):
            return index
    return 0


def resolve(role, explicit=None):
    return _resolve(role, explicit, os.getenv("CEL_FONT_PATH"), os.getenv("CEL_FONT_DIR"), roots)


@lru_cache(256)
def _resolve(role, explicit, override, directory, search_roots):
    override = explicit or override
    locations = search_roots()
    candidates = []
    if override and role != LATIN:
        candidates.append(Path(override))
        locations = []
    else:
        if directory:
            candidates.append(Path(directory) / role)
        names = ROLES[role]
        if sys.platform == "win32" or role == LATIN:
            names = (role, *names)
        else:
            names = (*names, role)
        for name in names:
            for folder in locations:
                path = catalogue(folder).get(font_key(name))
                if path:
                    candidates.append(path)
        if override:
            candidates.append(Path(override))
    for path in candidates:
        try:
            return path, face(path)
        except OSError:
            continue
    searched = ", ".join(map(str, candidates + locations))
    raise ValueError(f"Cannot load {role}. Searched {searched}. "
                     "Specify a Japanese font with --font FILE or CEL_FONT_PATH.")


@lru_cache(256)
def font_for(role, size):
    path, index = resolve(role)
    return ImageFont.truetype(str(path), size, index=index)
