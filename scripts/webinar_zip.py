"""Build the classroom ZIP from a reviewed allowlist, with no Marine Snow media."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
FILES = """LICENSE NOTICE.md SECURITY.md requirements.txt captions.py cells.py dense.py fonts.py
mix51.py overlays.py produce.py scenes.py score.py timing.py verify_vendor.py""".split()
RESOURCES = """
overlay_templates/index.html
overlay_templates/renderer.js
overlay_templates/styles.css
templates/explainer_short/README.md
templates/explainer_short/layers/3.png
templates/explainer_short/layers/4.png
templates/explainer_short/layers/5.png
templates/explainer_short/layers/6.png
templates/explainer_short/layers/back.png
templates/explainer_short/layers/badge.png
templates/explainer_short/layers/rings.png
templates/explainer_short/layout.json
templates/explainer_short/score.tsv
templates/overlay_short/README.md
templates/overlay_short/layers/3.png
templates/overlay_short/layers/4.png
templates/overlay_short/layers/5.png
templates/overlay_short/layers/back.png
templates/overlay_short/layers/rings.png
templates/overlay_short/layout.json
templates/overlay_short/score.tsv
templates/two_char_short/README.md
templates/two_char_short/layers/back.png
templates/two_char_short/layers/badge.png
templates/two_char_short/layers/blue.png
templates/two_char_short/layers/red.png
templates/two_char_short/layers/rings.png
templates/two_char_short/layout.json
templates/two_char_short/score.tsv
vendor/text-animation/README.md
vendor/text-animation/SHA256SUMS
vendor/text-animation/animejs/LICENSE.md
vendor/text-animation/animejs/anime.esm.min.js
vendor/text-animation/animejs/anime.umd.min.js
vendor/text-animation/rough-notation/LICENSE
vendor/text-animation/rough-notation/rough-notation.esm.js
vendor/text-animation/rough-notation/rough-notation.iife.js
vendor/text-animation/torph/LICENSE
vendor/text-animation/torph/dist/index.mjs
""".splitlines()[1:]


def build():
    entries = {name: ROOT / name for name in FILES}
    entries["README.md"] = ROOT / "docs/webinar.md"
    for name in RESOURCES:
        entries[name] = ROOT / name
    for path in entries.values():
        if not path.is_file() or path.resolve() != path:
            raise ValueError(path)
    dest = ROOT / "build" / "Cel-Layer-Studio-Webinar.zip"
    dest.parent.mkdir(exist_ok=True)
    with ZipFile(dest, "w", ZIP_DEFLATED) as z:
        for name, path in sorted(entries.items()):
            z.write(path, name)
    digest = sha256(dest.read_bytes()).hexdigest()
    checksum = dest.with_suffix(".sha256.txt")
    checksum.write_text(f"{digest}  {dest.name}\n", encoding="ascii")
    print(dest, checksum, digest, sep="\n")


if __name__ == "__main__":
    build()
