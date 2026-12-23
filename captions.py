"""Caption presets shared by Marine Snow and JSON shots."""

import math
from functools import lru_cache

from PIL import Image, ImageDraw
from fonts import font_for

CAPTION_STYLES = ("default", "manga_pop", "science_card", "editorial_band", "impact_center")
NAVY = "#09142b"
GOLD = "#ffce55"
CYAN = "#55f6ff"


def validate_style(name):
    if name not in CAPTION_STYLES:
        raise ValueError(f"Unknown caption style {name!r}")
    return name


@lru_cache(128)
def _text(value, size, width, color, stroke=0, role="meiryob.ttc"):
    """Fit actual ink bounds including stroke, bearings and TTC face metrics."""
    while True:
        font = font_for(role, size)
        l, t, r, b = font.getbbox(value, stroke_width=stroke)
        if r-l <= width or size == 1:
            break
        size = max(1, min(size-1, int(size*width/(r-l))))
    tile = Image.new("RGBA", (max(1, r-l), max(1, b-t)))
    ImageDraw.Draw(tile).text((-l, -t), value, color, font, stroke_width=stroke,
                              stroke_fill=NAVY)
    if tile.width > width:
        tile = tile.resize((width, tile.height), Image.Resampling.LANCZOS)
    return tile


def _place(band, tile, y, left=None, shadow=False):
    x = (1080-tile.width)//2 if left is None else left
    y -= tile.height//2
    if shadow:
        band.paste((3, 5, 17, 235), (x+8, y+10, x+8+tile.width, y+10+tile.height),
                   tile.getchannel("A"))
    band.alpha_composite(tile, (x, y))


def draw_caption(style, i, p, u, top=None):
    # Import after produce has installed CEL_SCORE and CEL_FONT_PATH.
    import dense
    import scenes as s

    validate_style(style)
    if style == "default":
        return dense.typebeat(i, p, u, top=top)

    time = p + s.cuts[i]
    j = int(dense.beats.searchsorted(time*30 + 1e-9, side="right")) - 1
    lead, hit = dense.words[j]
    age = time - dense.beats[j]/30
    upper = i in (14, 15, 16) if top is None else top
    center = 520 if upper else 1370
    accent = GOLD if j % 2 else CYAN
    band = Image.new("RGBA", (1080, 520))
    d = ImageDraw.Draw(band)
    offset = 0

    if style == "manga_pop":
        accent = ("#ffed39", "#ff7465", CYAN)[j % 3]
        d.polygon([(117, 451), (160, 418), (975, 392), (946, 422)], NAVY)
        d.polygon([(130, 442), (163, 421), (963, 397), (940, 412)], accent)
        _place(band, _text(lead, 84, 878, "white", 9), 143, shadow=True)
        q = s.smooth(age/.32)
        scale = .84 + .16*q + .125*math.sin(math.pi*q)
        tile = _text(hit, 154, 850, accent, 12)
        if scale != 1:
            tile = tile.resize(tuple(max(1, round(n*scale)) for n in tile.size),
                               Image.Resampling.LANCZOS)
        _place(band, tile, 314, shadow=True)

    elif style == "science_card":
        d.rounded_rectangle((62, 62, 1018, 458), 36, (4, 18, 42, 231), accent, 4)
        d.rounded_rectangle((410, 58, 670, 70), 6, accent)
        d.line((119, 211, 961, 211), "#42617b", 2)
        _place(band, _text(lead, 68, 834, "white"), 142)
        _place(band, _text(hit, 136, 844, accent), 326)

    elif style == "editorial_band":
        d.rectangle((66, 94, 1014, 426), (10, 16, 30, 218))
        d.rectangle((92, 129, 101, 391), accent)
        _place(band, _text(lead, 56, 824, accent), 173, left=142)
        _place(band, _text(hit, 116, 824, "white", role="yumindb.ttf"), 310, left=138)
        fade = s.smooth((age+.04)/.3)
        offset = round(45*(1-fade))
        if fade < 1:
            band.putalpha(band.getchannel("A").point(lambda a: a*fade))

    else:
        center = 665 if upper else 960
        for y in range(520):
            alpha = round(232*s.smooth(min(y, 519-y)/150))
            d.line((0, y, 1079, y), (6, 7, 22, alpha))
        tile = _text(lead, 52, 790, NAVY)
        half = tile.width//2 + 44
        d.rounded_rectangle((540-half, 78, 540+half, 170), 46, GOLD)
        _place(band, tile, 124)
        for width, color in [(44, "#641e28"), (24, "#e64235"), (9, GOLD)]:
            d.line((260, 423, 820, 423), color, width)
        _place(band, _text(hit, 184, 930, "white", 12), 293, shadow=True)

    s.im.paste(band, (0, center-260+offset), band)
