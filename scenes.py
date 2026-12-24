from PIL import (
    Image as I,
    ImageDraw as D,
    ImageChops as C,
)
import numpy as np, random
from math import pi, cos, sin, radians, ceil
import functools
from fonts import font_for


random.seed(50)
W, H = 1080, 1920


@functools.lru_cache(maxsize=1)
def load_marine_art():
    # Template rendering uses drawing helpers only, never the artwork.
    global j, flake, sea, cells, floorpic, cold, black
    s = I.open("assets/sprites.png").convert("RGB")
    j = s.crop((5, 140, 593, 1130))
    flake = s.crop((610, 225, 1190, 905))
    sea = I.open("assets/sea.png").convert("RGB").resize((1620, 2880))
    atlas = I.open("assets/atlas.png")
    cells = [atlas.crop(b) for b in boxes]
    floorpic = I.open("assets/floor.png").convert("RGB").resize((1240, 2204))
    cold = sea.point(lambda v: v * 0.56)
    black = sea.point(lambda v: v * 0.19)


def smooth(u):
    u = max(0, min(u, 1))
    return u * u * (3 - 2 * u)


def over(a, x, y, f=1):
    x = int(x - a.width / 2)
    y = int(y - a.height / 2)
    if f < 1:
        a = a.point(lambda v: v * max(0, f))
    im.paste(C.screen(im.crop((x, y, x + a.width, y + a.height)), a), (x, y))


def glow(r, col):
    a = I.new("RGB", (2 * r, 2 * r))
    d = D.Draw(a)
    for k in range(r, 0, -1):
        d.ellipse(
            (r - k, r - k, r + k, r + k), tuple(int(v * (1 - k / r) ** 3) for v in col)
        )
    return a


halo = glow(360, (34, 104, 154))
star = glow(64, (255, 248, 207))
snow = [
    (
        random.random() * 1350,
        random.random() * 2200,
        random.random() ** 3,
        random.random() * 10,
    )
    for _ in range(620)
]
fish = [
    (
        random.uniform(-1400, -100),
        random.uniform(340, 1270),
        random.uniform(0.32, 1.35),
        random.random() * 6,
    )
    for _ in range(45)
]


def school(t):
    d = D.Draw(im, "RGBA")
    for a, b, z, u in fish:
        x = a + t * (520 + 240 * z)
        y = b - 80 * t + 24 * sin(t * 3 + u)
        l = z * 192
        if not -50 < x < 1400:
            continue

        def pts(p):
            return [(x + l * h, y + l * (v - 0.05 * h)) for h, v in p]

        c = (1, 23, 48, int(118 + 90 * z))
        w = 0.07 * sin(t * 12 + u)
        tail = -1 + 0.075 * sin(t * 12 + u)
        d.polygon(pts([(-0.71, 0), (tail, w - 0.135), (-0.91, w), (tail, w + 0.13)]), c)
        d.polygon(
            pts(
                [
                    (-0.69, -0.02),
                    (-0.43, -0.18),
                    (-0.3, -0.08),
                    (-0.18, -0.07),
                    (-0.05, -0.042),
                    (0, 0),
                    (-0.17, 0.068),
                    (-0.41, 0.076),
                    (-0.77, 0.017),
                    (-0.83, 0),
                ]
            ),
            c,
        )
        d.line(
            pts([(-0.7, -0.026), (-0.31, -0.08), (-0.16, -0.065), (-0.05, -0.037)]),
            (150, 247, 255, 153),
            max(1, int(z * 2)),
        )
        d.line(
            pts([(-0.43, 0.04), (-0.22, 0.035), (-0.11, 0.018)]), (124, 224, 244, 96), 2
        )
        d.ellipse((x - l * 0.12 - 2, y - 4, x - l * 0.12 + 2, y), (162, 237, 248, 180))


def jelly(x, y, w, t, f):
    h = int(w * 1.68)
    a = j.resize((w, h))
    mesh = []
    for b in range(0, h, 14):
        e = min(h, b + 14)

        def shift(v):
            z = v / h
            return 0.055 * w * z * sin(6 * z - t * 3), v + sin(t * 3) * w * 0.019 * sin(
                z * pi
            )

        u, v = shift(b)
        q, r = shift(e)
        mesh.append(((0, b, w, e), (u, v, q, r, w + q, r, w + u, v)))
    over(a.transform(a.size, I.Transform.MESH, mesh, I.Resampling.BILINEAR), x, y, f)


def title(v, y, size, alpha=1, gold=False, latin=False):
    font = font_for(("arialbd.ttf" if latin else "yumindb.ttf"), size)
    a = I.new("RGBA", (1080, size * 2 + 40))
    d = D.Draw(a)
    d.text(
        (540, a.height // 2),
        v,
        font=font,
        anchor="mm",
        fill=((255, 221, 142) if gold else (240, 255, 255)) + (int(255 * alpha),),
        stroke_width=1 if latin else 2,
        stroke_fill=(0, 17, 36, int(220 * alpha)),
    )
    im.paste(a, (0, int(y - a.height / 2)), a)


boxes = [
    (0, 40, 414, 362),
    (416, 16, 837, 388),
    (839, 67, 1254, 324),
    (0, 418, 409, 812),
    (412, 468, 839, 732),
    (849, 423, 1250, 814),
    (0, 898, 416, 1146),
    (420, 815, 837, 1233),
    (846, 839, 1254, 1224),
]

cyan = (113, 249, 255)
gold = (255, 208, 94)
red = (255, 105, 85)
ink = (3, 18, 35)
white = (239, 253, 255)


@functools.lru_cache(240)
def sprite(i, w):
    a = cells[i]
    return a.resize((w, int(w * a.height / a.width)), I.Resampling.LANCZOS)


def draw(i, x, y, w, angle=0, f=1, flip=False, beat=0):
    if f <= 0.01 or w < 4 or x < -w or x > 1080 + w or y < -w or y > 1920 + w:
        return
    a = sprite(i, int(w))
    if flip:
        a = a.transpose(I.Transpose.FLIP_LEFT_RIGHT)
    if beat:
        a = a.resize((a.width, max(1, int(a.height * (1 + beat)))))
    if angle:
        a = a.rotate(angle, I.Resampling.BILINEAR, expand=True)
    if f < 1:
        a = a.copy()
        a.putalpha(a.getchannel(3).point(lambda v: v * f))
    im.paste(a, (round(x - a.width / 2), round(y - a.height / 2)), a)


@functools.lru_cache(256)
def font(n, lat):
    return font_for(("arialbd.ttf" if lat else "meiryob.ttc"), n)


def txt(x, y, v, n, col=white, lat=False, anchor="mm", stroke=3):
    d.text(
        (x, y),
        v,
        font=font(n, lat),
        anchor=anchor,
        fill=col,
        stroke_width=stroke,
        stroke_fill=ink,
    )


def pill(x, y, v, n=30, col=cyan):
    w = font(n, False).getlength(v) / 2 + 19
    d.rounded_rectangle(
        (x - w, y - n * 0.8 - 4, x + w, y + n * 0.8 + 4),
        10,
        fill=(3, 18, 35, 228),
        outline=col,
        width=2,
    )
    txt(x, y, v, n, col, stroke=0)


def ring(x, y, r, t, col=cyan):
    for k in range(4):
        u = t * 44 + 90 * k
        d.arc((x - r, y - r, x + r, y + r), u, u + 52, col, 4)
        d.arc((x - r - 10, y - r - 10, x + r + 10, y + r + 10), -u, -u + 17, gold, 2)
    for k in range(36):
        a = radians(k * 10 + t * 20)
        v = cos(a)
        h = sin(a)
        d.line((x + r * v, y + r * h, x + (r - 9) * v, y + (r - 9) * h), col, 2)


def wake(x, y, t):
    for k in range(19):
        b = (k * 0.35 + 2 * t) % 3
        xx = x - b * 66
        yy = y - 18 * b * b + 17 * sin(k * 7)
        d.ellipse(
            (xx, yy, xx + 5 + b * 4, yy + 5 + b * 4),
            (70, 199, 255, 40),
            outline=(148, 239, 255, 142),
            width=2,
        )


def deep(t, u, zoom, back):
    global d
    d = D.Draw(im, "RGBA")
    fog = 1 - zoom + back
    for k in range(10):
        xx = (k * 151 - 86 * t) % 1390 - 150
        yy = 400 + (k * 327) % 1250 - 58 * t + 22 * sin(k + t)
        draw(6, xx, yy, 100 + k * 9, 10 * sin(k + t), 0.36 * fog)
    if t < 3.7:
        for k in range(15):
            z = 0.48 + (k % 5) * 0.16
            draw(
                2,
                (t * (620 + 180 * z) - 270 * k) % 2750 - 825,
                480 + 68 * (k % 6) + 200 * sin(k) - t * 42,
                204 * z,
                5 + 4 * sin(9 * t + k),
                0.55 * z,
                beat=0.06 * sin(14 * t + k),
            )
        draw(
            2,
            -530 + 980 * t,
            970 - 110 * t,
            478,
            6 * sin(7 * t),
            0.95,
            beat=0.06 * sin(t * 12),
        )
        draw(2, -1920 + 1250 * t, 1790 - t * 120, 710, 8, 0.92)
    if t < 6.6:
        x = -220 + 440 * smooth(t / 1.7) - 390 * smooth((t - 4.8) / 1.5)
        y = 450 + 42 * sin(2 * t) + 235 * smooth((t - 2) / 2)
        endx = 1490
        endy = 1100 + 440 * sin(1.8 * t)
        for k in range(18):
            w = 16 + 22 * k
            d.polygon(
                [(x + 64, y - 37), (endx + 40, endy - w), (endx + 40, endy + w)],
                (176, 241, 255, 3),
            )
        wake(x - 123, y, t)
        draw(0, x, y, 313, 5 * sin(t * 2))
        over(star, x + 56, y - 41)
        if t > 2.2:
            xx = 1360 - 479 * smooth((t - 2.2) / 1.4) + 500 * smooth((t - 5) / 1.3)
            yy = 364 + 25 * sin(t * 4)
            draw(1, xx, yy, 358, 4 * sin(4 * t))
            over(star, xx - 145, yy - 55, 0.8 + 0.2 * sin(t * 8))
            draw(
                2,
                xx - 285 + 113 * smooth((t - 3) / 1.4) - 800 * smooth((t - 4.4) / 0.8),
                yy + 5 + 30 * sin(4 * t),
                90,
                0,
                1,
                t > 4.4,
            )
    for k in range(3):
        draw(
            7,
            1074 * k,
            2660 - 370 * t + 164 * k,
            548,
            (-76 if k else 76),
            0.69 * smooth((t - 2.8) / 1.3) * (1 - zoom),
        )
    if back:
        for k in range(4):
            draw(
                7,
                k * 357,
                2070 - 246 * back - 30 * (t - 11) + 58 * sin(k * 2),
                525,
                0,
                0.83 * back,
                k % 2 == 0,
            )
        for k in range(12):
            x = 1220 - (t - 10) * (205 + 24 * (k % 3)) + 100 * k
            y = 395 + (k * 143) % 710 + 24 * sin(5 * t + k)
            draw(4, x, y, 127 + 23 * (k % 4), 15 * sin(t * 4 + k), 0.78 * back)


def front(t, u, zoom, back, X, Y):
    global d
    d = D.Draw(im, "RGBA")
    for k in range(21):
        xx = (k * 371 + 37 * t) % 1120 - 20
        yy = (k * 173 + 218 * t) % 2130 - 110
        over(star.resize((94 + 5 * k, 94 + 5 * k)), xx, yy, 0.19 + 0.15 * sin(t + k))
    if 4.03 < t < 6.3:
        r = 152 - 88 * smooth((t - 4.03) / 0.91) + 330 * zoom
        ring(X, Y, r, t * 2)
        pill(716, 1015, "一粒を追跡" if t < 5.46 else "拡大中", 32, gold)
    if 6.4 < t < 10.64:
        ring(523, 841, 389, t * 0.48)
        for k in range(82):
            a = k * 2.399 + t * 0.19
            r = 398 + 40 * sin(k * 38 + t)
            x = 523 + r * cos(a)
            y = 841 + r * sin(a)
            d.ellipse((x - 3, y - 3, x + 3, y + 3), gold if k % 3 else cyan)
        for k in range(16):
            a = k * 2.4 + t * 0.13
            r = 473 + 61 * sin(t + k)
            draw(
                5,
                538 + r * cos(a),
                835 + r * sin(a),
                34 + k % 4 * 14,
                t * 18 + k * 43,
                0.6,
            )
        z = smooth((t - 6.45) / 0.58) * (1 - smooth((t - 9.67) / 0.66))
        if z:
            x = 527 - 317 * z
            y = 830 - 254 * z
            d.line((504, 799, x, y), gold, 4)
            draw(5, x, y, 215 * z, t * 14)
            if z > 0.8:
                pill(225, 426, "プランクトンの殻", 31, gold)
        if 7.5 < t < 10.12:
            z = smooth((t - 7.5) / 0.52)
            x = 529 + 292 * z
            y = 819 + 168 * z
            d.line((570, 868, x, y), cyan, 4)
            d.ellipse(
                (x - 117, y - 117, x + 117, y + 117),
                (2, 24, 48, 241),
                outline=cyan,
                width=4,
            )
            for k in range(6):
                a = k * 2.4 + t / 2
                xx = x + 66 * cos(a)
                yy = y + 64 * sin(a)
                d.rounded_rectangle(
                    (xx - 19, yy - 9, xx + 19, yy + 9),
                    9,
                    (198, 132 + k * 14, 78),
                    outline=gold,
                    width=2,
                )
            pill(811, 1151, "小さなフン", 32)
    if t >= 10.6:
        a = smooth((t - 10.6) / 1.35)
        x = 1330 - 608 * a - 550 * smooth((t - 12.2) / 2.8)
        y = 687 + 357 * a - 365 * smooth((t - 12.4) / 2.5) + 20 * sin(t * 5)
        draw(8, x, y, 344, 12 * sin(t * 3), 1, True)
        if t < 12.11:
            ring(X, Y, 69, t * 2)
        if 12.08 < t < 13.08:
            for k in range(15):
                r = 40 + 190 * (t - 12.08)
                h = cos(2 * pi * k / 15)
                v = sin(2 * pi * k / 15)
                d.line(
                    (
                        605 + r * h,
                        1020 + r * v,
                        605 + (r + 35) * h,
                        1020 + (r + 35) * v,
                    ),
                    gold,
                    6,
                )
            txt(601, 787, "ぱくっ！", 61, gold)
        if t > 13:
            pill(600, 478, "海底で拾う生き物も", 36, gold)
            for k in range(3):
                draw(
                    8,
                    125 + k * 302 + 36 * sin(t * 3 + k),
                    1639 + 45 * cos(k * 6 + t * 4),
                    152,
                    14 * sin(t * 4 + k),
                    1,
                    k % 2,
                )
    for a, x, y, w in [
        (0.48, 850, 931, 175),
        (4.23, 198, 990, 184),
        (12.52, 855, 1060, 175),
    ]:
        v = (t - a) / 1.38
        if 0 < v < 1:
            draw(
                3,
                x,
                y + 175 * (1 - sin(pi * v)),
                w,
                15 * sin(7 * v),
                min(1, v * 6, (1 - v) * 6),
                beat=0.09 * sin(t * 14),
            )
    # Instrument panel
    # Sonar sweep with moving returns
    x, y = 126, 922 + 286 * smooth((t - 2.65) / 0.63)
    d.ellipse((x - 78, y - 78, x + 78, y + 78), (1, 21, 41, 178), outline=cyan, width=2)
    for r in [24, 47, 68]:
        d.ellipse((x - r, y - r, x + r, y + r), outline=(96, 231, 250, 110), width=1)
    d.pieslice(
        (x - 74, y - 74, x + 74, y + 74), t * 220 - 60, t * 220, (81, 244, 222, 59)
    )
    d.line(
        (x, y, x + 73 * cos(radians(t * 220)), y + 73 * sin(radians(t * 220))), cyan, 3
    )
    for k in range(5):
        xx = x + 52 * cos(k * 14 + t * 0.7)
        yy = y + 38 * sin(t + k * 2)
        d.ellipse((xx - 4, yy - 4, xx + 4, yy + 4), gold)
    for k in range(56):
        xx = 143 + 14 * k
        h = 4 + int(13 * (1 + sin(t * 5 + k * 0.33)) * (1 + 0.7 * sin(k * 2 + t * 4)))
        d.line((xx, 1692 - h, xx, 1692 + h), cyan if k > t * 56 / 15 else gold, 5)
    if 2.7 < t < 4.35:
        pill(788, 611, "待ち伏せ中", 28, gold)
    if 4.48 < t < 5.33:
        txt(835, 578, "逃げた！", 37, gold)
    if 14.03 < t < 14.98:
        pill(493, 284, "　正解は ３ 回！　", 44, gold)
    d.rounded_rectangle(
        (49, 96, 961, 177), 16, (2, 19, 38, 208), outline=(114, 230, 255, 174), width=2
    )
    d.ellipse((81, 124, 104, 147), red if t % 1 < 0.75 else gold)
    txt(248, 137, "ABYSS   /   02", 35, white, True)
    txt(780, 137, "T + %05.2f s" % t, 33, cyan, True)
    d.line((63, 190, 951, 190), (143, 240, 255, 124), 4)
    d.line((63, 190, 63 + 888 * t / 15, 190), gold, 6)
    for k in range(4):
        d.rectangle(
            (411 + 51 * k, 126, 451 + 51 * k, 145),
            gold if k == sum(t >= z for z in [2.76, 6.15, 10.45]) else (73, 112, 144),
        )
    for k in range(41):
        y = 253 + k * 22 + int(80 * t) % 22
        w = 35 if k % 5 == 0 else 16
        d.line((1007 - w, y, 1007, y), (173, 248, 255, 185), 2)
    h = 267 + 872 * smooth(t / 14)
    d.polygon([(955, h), (1009, h - 11), (1009, h + 11)], gold)
    if t < 2.75:
        pill(481, 299, "オレンジのタコ、何回出る？", 42)
    elif t < 5.94:
        pill(381, 266, "海面から届く小さな粒", 36)
    elif t < 10.45:
        pill(519, 251, "一粒の中身は？", 39)
    elif t < 12.82:
        pill(479, 289, "深海の食卓へ", 40)
    elif t < 14.03:
        pill(493, 284, "タコの登場回数は…？", 40)
    note = [
        "水中の粒を追ってみよう",
        "沈みながら大きくなる粒も",
        "砂やちりが混ざることも",
        "海底まで数週間かかる粒も",
    ][sum(t >= z for z in [3, 6.2, 10.45])]
    pill(510, 1587, note, 32, gold)
    txt(497, 1788, "生き物の大きさ・動きはイメージ", 24, white)


def short_scene(t, dense=False):
    load_marine_art()
    global im
    u = smooth((t - 2) / 2.4)
    zoom = smooth((t - 5.35) / 1.26)
    back = smooth((t - 10.03) / 0.92)
    y = int(945 * smooth(t / 5))
    x = int(295 + 90 * sin(t * 0.6))
    im = sea.crop((x, y, x + W, y + H))
    im = im.point(lambda v: v * (0.91 - 0.31 * u - 0.42 * zoom + 0.31 * back))
    if dense:
        deep(t, u, zoom, back)
    if t < 3.9:
        school(t)
    if t < 6.65:
        jelly(916 - 90 * t, 2110 - 315 * t, 665, t, u * (1 - zoom))
        jelly(1110 - 46 * t, 1730 - 196 * t, 210, t + 3, 0.46 * u * (1 - zoom))
    if back:
        jelly(267 - 34 * (t - 11), 960 - 90 * (t - 11), 380, t, 0.75 * back)
        jelly(930 - 23 * (t - 11), 678 - 43 * (t - 11), 218, t, 0.47 * back)
        jelly(670 - 12 * (t - 11), 1210 - 26 * (t - 11), 117, t, 0.4 * back)
    d = D.Draw(im, "RGBA")
    for xx, yy, z, k in snow:
        X = (xx + 40 * sin(t * 0.6 + k) + z * t * 11) % 1350 - 130
        Y = (yy + (35 + 105 * z) * t - y * (0.56 + z * 0.59)) % 2200 - 140
        r = 0.8 + z * 4
        f = (
            (0.45 + 0.55 * u)
            * (0.65 + 0.3 * sin(k + t))
            * (1 - 0.7 * zoom + 0.65 * back)
        )
        if z > 0.94:
            over(star.resize((59, 59)), X, Y, f * 0.66)
        d.ellipse(
            (X - r, Y - r, X + r, Y + r), (213, 249, 255, int((134 + 104 * z) * f))
        )
    if t > 3.65:
        X = 679 - 158 * zoom + 80 * back
        Y = 518 + 112 * (t - 3.65) - 112 * max(0, t - 6.5) + 125 * max(0, t - 10)
        f = smooth((t - 3.65) / 0.8)
        over(halo, X, Y, f * zoom * (1 - back))
        over(
            star,
            X,
            Y,
            f * (1 - zoom + back) * (1 - smooth((t - 11.96) / 0.15))
            if dense
            else f * (1 - zoom),
        )
        w = int(18 + (677 + 12 * (t - 6)) * zoom * (1 - back))
        a = flake.resize((w, int(w * 1.17))).rotate(
            (t - 7) * 5, I.Resampling.BILINEAR, expand=True
        )
        over(a, X, Y, f * (1 - smooth((t - 11.96) / 0.15)) if dense else f)
        if zoom == 1 and back == 0:
            d.arc(
                (111, 433, 931, 1253),
                210,
                210 + int(115 * smooth(t - 6.55)),
                (139, 230, 252, 183),
                3,
            )
            d.arc(
                (111, 433, 931, 1253),
                30,
                30 + int(115 * smooth(t - 6.55)),
                (139, 230, 252, 183),
                3,
            )
            title("拡大イメージ", 350, 36, smooth((t - 6.65) * 3))
    if dense:
        front(t, u, zoom, back, X if t > 3.65 else 0, Y if t > 3.65 else 0)
    else:
        title("O C E A N    /    0 1", 158, 29, 0.87, False, True)
    if t < 2.75:
        f = 1 - smooth((t - 2.41) / 0.34)
        title("深海に、", 1090, 94, f)
        title("雪が降る？", 1250 - 28 * smooth(t * 2), 145, f, True)
    elif t < 5.95:
        f = smooth((t - 2.75) * 3) * (1 - smooth((t - 5.55) * 2.5))
        title("M A R I N E    S N O W", 1380, 35, f, True, True)
        title("マリンスノー", 1495, 116, f)
    elif t < 10.45:
        f = smooth((t - 5.95) * 3) * (1 - smooth((t - 10.08) * 3))
        title("プランクトンの", 1340 if dense else 1365, 86, f)
        title(
            "死がいやフンの集まり",
            1463 if dense else 1490,
            80,
            f * smooth((t - 7.65) * 3),
            True,
        )
    else:
        f = smooth((t - 10.45) * 2)
        title("この雪が、", 1320, 83, f)
        title("深海のごちそうに。", 1457, 98, f * smooth((t - 11.72) * 2), True)
    if t > 14.6:
        im = im.point(lambda v: v * (1 - smooth((t - 14.6) / 0.45)))
    return im


# Long episode: use the reference edit until narration is mixed.
cuts = np.array(
    [
        0.0,
        3.2333333333333334,
        7.6,
        11.666666666666666,
        15.899999999999999,
        19.799999999999997,
        23.166666666666664,
        27.299999999999997,
        31.63333333333333,
        34.99999999999999,
        38.26666666666666,
        42.566666666666656,
        46.26666666666666,
        49.79999999999999,
        54.966666666666654,
        58.499999999999986,
        61.899999999999984,
        66.46666666666665,
        70.93333333333332,
    ]
)


st = star.resize((51, 51))
words = [
    ("海の中に", "雪が降る？"),
    ("この一粒、", "海底まで届く？"),
    ("その名は", "マリンスノー"),
    ("旅の始まりは", "海面の近く"),
    ("プランクトンの", "死骸が沈む"),
    ("動物のフンや", "砂粒も混ざる"),
    ("一粒の中を", "ぐるっと一周"),
    ("沈みながら", "くっつく！"),
    ("大きな粒は", "数センチにも"),
    ("海の底は", "まだ遠い。"),
    ("海底まで", "数週間かかることも"),
    ("２つの粒に", "注目！"),
    ("あっ！", "食べられた！"),
    ("この雪は", "深海のごちそう"),
    ("もう一粒は", "海底に到着！"),
    ("落ちた雪も", "拾って食べる"),
    ("食べ残しは泥に混ざり", "分解されていく"),
    ("海の上から命をつなぐ", "白い雪。"),
]


@functools.lru_cache(140)
def letters(v, n, kind, color):
    ft = font_for(
        ["meiryob.ttc", "yumindb.ttf", "BIZ-UDGothicB.ttc", "YuGothB.ttc"][kind],
        n,
    )
    w = ceil(ft.getlength(v)) + 48
    a = I.new("RGBA", (w, n * 2))
    e = D.Draw(a)
    for delta, sz, fill in [
        (7, 10, (0, 7, 22, 232)),
        (0, 7, (2, 20, 37, 255)),
        (0, 1, color),
    ]:
        e.text(
            (w // 2, n + delta),
            v,
            font=ft,
            anchor="mm",
            fill=fill,
            stroke_width=sz,
            stroke_fill=fill,
        )
    return a.crop(a.getbbox())


def label(v, n, y, col=white, kind=0, scale=1, alpha=1, x=509, maxw=904):
    if alpha < 0.01 or scale < 0.02:
        return
    a = letters(v, n, kind, col)
    s = min(maxw / a.width, 1) * scale
    if s != 1:
        a = a.resize(
            (max(1, int(a.width * s)), max(1, int(a.height * s))), I.Resampling.BILINEAR
        )
    if alpha < 1:
        a = a.copy()
        a.putalpha(a.getchannel(3).point(lambda n: n * alpha))
    im.paste(a, (int(x - a.width / 2), int(y - a.height / 2)), a)


def captions(i, p, u):
    a, b = words[i]
    f = smooth(p / 0.22)
    g = smooth((p - min(1.18, (cuts[i + 1] - cuts[i]) * 0.28)) / 0.28)
    serif = i in (0, 1, 2, 9, 17)
    y = 1310 if i not in (14, 15, 16) else 476
    if serif:
        label(a, 84, y + 35 * (1 - f), white, 1, 1, f)
        for k, ch in enumerate(b):
            z = smooth((p - 0.64 - k * 0.092) / 0.29)
            w = min(157, 868 // len(b))
            label(
                ch,
                w,
                y + 152 + 50 * (1 - z),
                gold if i != 2 else cyan,
                1,
                0.94 + 0.06 * z,
                z,
                514 + (k - (len(b) - 1) / 2) * w,
            )
    elif i in (7, 11, 12, 14):
        label(a, 94, y, white, 0, 0.77 + 0.23 * f + 0.12 * sin(f * pi), f)
        label(
            b,
            144,
            y + 161,
            gold if i != 12 else (255, 135, 98),
            0,
            0.48 + 0.52 * g + 0.12 * sin(g * pi),
            g,
        )
    else:
        label(a, 82, y, white, 3, 1, f, 509 - 156 * (1 - f))
        if g > 0:
            d.polygon(
                [
                    (83, y + 203),
                    (83 + 840 * g, y + 203),
                    (104 + 840 * g, y + 177),
                    (104, y + 177),
                ],
                (21, 106, 145, 200),
            )
        label(
            b,
            141 if i in (8, 10) else 113,
            y + 145,
            cyan if i in (4, 6, 16) else gold,
            2,
            1,
            g,
            509 + 172 * (1 - g),
        )


def header(i, t):
    m = sum(i >= h for h in [3, 6, 9, 11, 14, 17])
    ch = [
        "深海に降る雪",
        "粒の正体",
        "拡大観察",
        "長い旅",
        "運命の分かれ道",
        "海底の食卓",
        "命をつなぐ雪",
    ][m]
    d.rounded_rectangle((56, 104, 946, 186), 14, (2, 18, 37, 202))
    txt(182, 144, "DIVE   /   0" + str(m + 1), 34, cyan, True)
    txt(517, 144, ch, 35)
    txt(834, 144, "%02d : %02d" % (int(t // 60), int(t % 60)), 33, gold, True)
    for j in range(7):
        d.line(
            (59 + j * 127, 196, 178 + j * 127, 196),
            gold if j <= m else (101, 175, 201, 166),
            6,
        )
    for k in range(30):
        y = 340 + 26 * k + int(t * 45) % 26
        d.line((980 - (26 if k % 5 == 0 else 13), y, 980, y), (139, 219, 243, 151), 3)
    y = 348 + t * 741 / cuts[-1]
    d.polygon([(944, y), (987, y - 11), (987, y + 11)], gold)


def specks(t, mask=1900):
    for k, (x, y, z, b) in enumerate(snow[:465]):
        x = (x + t * 11 * z + 27 * sin(t * 0.64 + b)) % 1240 - 80
        y = (y + t * (37 + 99 * z)) % 2130 - 90
        if y > mask:
            continue
        r = 1 + z * 3
        if z > 0.94:
            over(st, x, y, 0.42 + 0.21 * sin(b + t))
        d.ellipse(
            (x - r, y - r, x + r, y + r),
            (216, 248, 255, int((89 + 120 * z) * (0.74 + 0.24 * sin(b + t)))),
        )


def grain(x, y, w, t, f=1):
    if w < 3:
        return
    over(star.resize((min(330, int(100 + w)),) * 2), x, y, f * 0.62)
    over(
        flake.resize((int(w), int(1.17 * w))).rotate(
            t * 9, I.Resampling.BILINEAR, expand=True
        ),
        x,
        y,
        f,
    )


def rover(x, y, t):
    for k in range(14):
        h = 22 * k
        d.polygon(
            [
                (x + 43, y - 31),
                (1270, y + 260 + 165 * sin(t) - h),
                (1270, y + 260 + 165 * sin(t) + h),
            ],
            (167, 255, 253, 5),
        )
    wake(x - 108, y, t)
    draw(0, x, y, 301, 3 * sin(2 * t))
    over(star, x + 56, y - 43)


def shoal(t):
    for k in range(22):
        x = (t * (280 + k % 4 * 30) - k * 242) % 2020 - 450
        draw(
            2,
            x,
            523 + 85 * (k % 7) + 86 * sin(k * 3 + t),
            91 + 24 * (k % 6),
            5 * sin(k + t * 6),
            0.75,
            beat=0.07 * sin(11 * t + k),
        )


def squid(t):
    for k in range(8):
        draw(
            6,
            ((145 * k - t * 64) % 1480) - 160,
            395 + (k * 237) % 780 + 53 * sin(t + k),
            145 + 17 * k,
            9 * sin(k + t),
            0.46,
        )


def mini(t):
    for k in range(8):
        draw(
            5,
            500 + 460 * cos(k * 2.35 + t * 0.14),
            781 + 446 * sin(k * 2.35 + t * 0.14),
            50 + 12 * k,
            t * 9 + k * 21,
            0.63,
        )


rng = np.random.default_rng(88)
xyz = rng.normal(size=(430, 3))
xyz /= np.linalg.norm(xyz, axis=1)[:, None]
xyz *= rng.random((430, 1)) ** 0.42
xyz *= np.array([250, 300, 254])


def cluster(u, t):
    # Perspective projected point cloud and 3D cylindrical diatom frustules
    a = 2 * pi * u
    co = cos(a)
    si = sin(a)
    rot = np.array([[co, 0, si], [0, 1, 0], [-si, 0, co]])
    pts = xyz @ rot
    depth = 1020 / (1020 + pts[:, 2])
    xy = pts[:, :2] * depth[:, None] + [512, 784]
    over(halo, 512, 788, 0.68)
    for k in np.argsort(-pts[:, 2]):
        x, y = xy[k]
        f = depth[k]
        r = (4 + k % 9) * f * f
        if k % 19 == 0:
            h = xyz[k]
            angle = k * 1.33
            axis = np.array([sin(angle), cos(angle), 0.4])
            axis /= np.linalg.norm(axis)
            v = np.cross(axis, [0, 0, 1])
            v /= np.linalg.norm(v)
            w = np.cross(axis, v)

            def project(p):
                x1, y1, z1 = p @ rot
                return (512 + x1 * 1020 / (1020 + z1), 784 + y1 * 1020 / (1020 + z1))

            def ellipse(s, r):
                return [
                    project(
                        h + s * axis + r * (v * cos(j * pi / 16) + w * sin(j * pi / 16))
                    )
                    for j in range(32)
                ]

            low, high = ellipse(-11, 46), ellipse(11, 46)
            if (axis @ rot)[2] > 0:
                low, high = high, low
            for l in range(32):
                n = (l + 1) % 32
                d.polygon(
                    [low[l], low[n], high[n], high[l]],
                    (154 + int(63 * cos(l * 0.2 + a)), 105, 51, 243),
                )
            d.polygon(high, (231, 179, 75, 216), gold, 2)
            for l in range(0, 32, 2):
                d.line((high[l], high[(l + 16) % 32]), (255, 243, 184, 185), 1)
            for f1 in [0.37, 0.75]:
                line1 = ellipse(11 if (axis @ rot)[2] < 0 else -11, 46 * f1)
                d.line(line1 + [line1[0]], (117, 65, 14, 196), 2)
        else:
            d.ellipse(
                (x - r, y - r, x + r, y + r),
                (244, 217, 162, int(min(240, 80 * f**3))),
                outline=(255, 248, 209, 178),
            )
            if k % 2 == 0:
                n = (k + 1) % len(xy)
                if np.linalg.norm(xy[k] - xy[n]) < 190:
                    d.line((x, y, *xy[n]), (249, 234, 202, 94), 2)
    ring(512, 784, 366, t * 0.54)
    pill(512, 303, "３Ｄ模式図　｜　回転 " + str(round(u * 360)) + "°", 31)


def long_scene(frame,fast=False):
    load_marine_art()
    global im, d
    t = frame / 30
    i = min(len(cuts) - 2, int(np.searchsorted(cuts, t, side="right")) - 1)
    p = t - cuts[i]
    u = p / (cuts[i + 1] - cuts[i])
    if i >= 14:
        y = int(162 + 20 * sin((t - cuts[14]) * 0.46))
        im = floorpic.crop((80, y, 1160, y + 1920))
    else:
        plate = sea if i in [0, 3] else black if i in [5, 6, 7, 8] else cold
        y = (
            int(850 * u)
            if i == 0
            else int(370 * u)
            if i == 3
            else 858 + int(80 * sin(t * 0.54))
        )
        x = 250 + int(108 * sin(t * 0.32))
        im = plate.crop((x, y, x + W, y + H))
    d = D.Draw(im, "RGBA")
    specks(t, 1250 if i >= 14 else 1900)
    if i == 0:
        school(p)
        shoal(t)
        draw(2, -421 + p * 720, 1043 - 80 * p, 503, 6 * sin(t * 5))
        rover(-100 + 342 * smooth(u * 2), 449 + 29 * sin(t * 3), t)
        grain(530, 467 + u * 402, 32 + 36 * u, t)
    elif i == 1:
        squid(t)
        jelly(870 - 109 * u, 943 - 222 * u, 379, t, 0.8)
        rover(190, 510 + 49 * sin(t * 2), t)
        x = 495 + 67 * sin(u * 4)
        y = 565 + 343 * u
        grain(x, y, 55, t)
        ring(x, y, 215 - 122 * smooth(u * 3), t)
        pill(496, 1100, "追跡開始", 36)
    elif i == 2:
        jelly(518 + 49 * cos(t), 870 - 176 * u, 589, t, 1)
        jelly(947, 552, 173, t + 2, 0.58)
        for k in range(5):
            grain(150 + k * 187, 413 + (k * 189 + t * 111) % 811, 25 + k * 6, t + k)
        pill(510, 306, "氷の結晶ではありません", 34)
    elif i == 3:
        shoal(t)
        draw(2, -321 + 1744 * u, 654 + 59 * sin(t * 2), 482, -4)
        for k in range(8):
            draw(
                5,
                (k * 213 + 46 * t) % 1267 - 60,
                396 + k * 105 + 54 * sin(t + k),
                60 + 13 * k,
                t * 24 + k,
                0.89,
            )
        for k in range(4):
            draw(
                4,
                1206 - 356 * u - 257 * k,
                854 + 110 * sin(t * 2 + k),
                192,
                8 * sin(t * 5 + k),
            )
    elif i == 4:
        squid(t)
        draw(5, 457 + 66 * sin(t), 524 + 401 * u, 330 - 108 * u, 72 * t)
        for k in range(7):
            grain(93 + 147 * k, 396 + (k * 211 + p * 130) % 830, 66 + k * 7, t + k)
        d.line((469, 977, 469, 1153), gold, 5)
        d.polygon([(449, 1143), (489, 1143), (469, 1174)], gold)
        pill(525, 315, "例　｜　プランクトンの殻")
    elif i == 5:
        mini(t)
        grain(505, 766, 393, t)
        for k in range(20):
            a = k * 2.4
            r = (1 - smooth(u)) * 337 + 64 + k % 3 * 23
            x = 510 + r * cos(a)
            y = 747 + r * sin(a)
            d.rounded_rectangle(
                (x - 24, y - 12, x + 24, y + 12),
                11,
                (189, 136, 77),
                outline=gold,
                width=2,
            ) if k % 2 else d.polygon(
                [(x - 8, y), (x, y - 14), (x + 16, y + 9), (x - 5, y + 10)], white
            )
        pill(272, 347, "動物のフン", 31, gold)
        pill(776, 347, "砂粒", 31)
    elif i == 6:
        cluster(smooth(u), t)
    elif i == 7:
        mini(t)
        for k in range(6):
            a = k * pi / 3 + t * 0.29
            r = 537 * (1 - smooth(u * 1.5))
            grain(
                508 + r * cos(a),
                760 + r * sin(a),
                130,
                t + k,
                1 - smooth((u - 0.5) * 5),
            )
        grain(508, 760, 140 + 396 * smooth(u * 1.32), t)
        ring(508, 760, 146 + 191 * smooth(u * 1.32), t)
    elif i == 8:
        grain(510, 716, 500, t)
        mini(t)
        for k in range(31):
            x = 170 + 22 * k
            d.line(
                (x, 1111, x, 1111 - (58 if k % 10 == 0 else 26 if k % 5 == 0 else 14)),
                gold,
                3,
            )
            if k % 10 == 0:
                txt(x, 1153, str(k // 10), 32)
        txt(895, 1153, "cm", 32)
        pill(524, 305, "大きく育った例・模式図", 31)
    elif i == 9:
        squid(t)
        draw(1, 1058 - 288 * smooth(u * 2), 539 + 35 * sin(t * 4), 393, -9)
        draw(
            2,
            613 - 922 * smooth((u - 0.52) * 2.4),
            583 + 42 * cos(t * 4),
            125,
            3,
            1,
            u > 0.52,
        )
        rover(156 + 135 * u, 856 + 25 * sin(t * 2), t)
        grain(571, 568 + 600 * u, 72, t)
        for k in range(2):
            draw(7, 1080 * k, 1840 - 890 * u, 505, 75 - 150 * k, 0.77)
    elif i == 10:
        squid(t)
        jelly(833, 978 - 353 * u, 292, t, 0.56)
        ring(489, 737, 332, t * 0.35)
        for h in [t * 3.1, t * 0.31]:
            d.line((489, 737, 489 + 218 * sin(h), 737 - 218 * cos(h)), cyan, 6)
        grain(489, 737, 115, t)
        pill(490, 1120, "粒によって速さは違う", 32)
    elif i in [11, 12]:
        squid(t)
        q = smooth(u) if i == 11 else 1
        Y = 516 + 241 * q + (p * 66 if i == 12 else 0)
        for k in [0, 1]:
            x = 510 + (2 * k - 1) * (112 + 100 * q)
            y = Y + sin(t * 3 + k) * 19
            if not k and i == 12 and p > (0.48 if fast else 0.68):
                continue
            grain(x, y, 110, t + 4 * k)
            ring(x, y, 95, t, gold if k else cyan)
            pill(x, y - 153, "Ｂ" if k else "Ａ", 31, gold if k else cyan)
        x = (
            -145 + 282 * smooth((u - 0.5) * 2)
            if i == 11
            else 137 + 275 * smooth(p / (0.53 if fast else 0.77)) + 802 * smooth((p - 1.42) / 2)
        )
        draw(8, x, 843 - 99 * sin(t * 2), 335, 9 * sin(t * 3), 1, True)
        if i == 12 and p > (0.46 if fast else 0.66):
            label(
                "ぱくっ！",
                75,
                540,
                gold,
                0,
                1 + 0.11 * sin(7 * p),
                1 - smooth(p - 1.75),
                333,
            )
    elif i == 13:
        jelly(265, 954 - 282 * u, 364, t, 0.77)
        for k in range(14):
            draw(
                4,
                1200 - (u * 1600 + k * 293) % 1550,
                454 + (k * 243) % 672 + 45 * sin(t * 4 + k),
                130 + 40 * (k % 4),
                13 * sin(k + t * 4),
                0.86,
            )
        y = 623 + 416 * u
        grain(702, y, 82, t)
        ring(702, y, 78, t, gold)
        pill(702, y - 141, "Ｂ", 30, gold)
        pill(484, 303, "水中の粒をこし取る生き物も", 33)
    elif i >= 14:
        land = cuts[14]
        delta = t - land
        y = 755 + 452 * smooth(delta / (2.12 if fast else 2.6))
        x = 532 + 39 * sin(min(delta, 2.12 if fast else 2.6) * 2)
        if i == 14:
            grain(x, y, 86, t)
            ring(x, y, 78, t, gold)
            pill(x, y - 143, "Ｂ", 31, gold)
            if p > (2.12 if fast else 2.5):
                for k in range(17):
                    a = k * pi / 17
                    r = (p - (2.12 if fast else 2.5)) * 260
                    xx = x + r * cos(a)
                    yy = y - r * sin(a) * 0.4
                    d.ellipse((xx, yy, xx + 6, yy + 6), gold)
        if i == 15:
            if u < 0.62:
                grain(x, y, 78, t)
            draw(8, 955 - 926 * u, 1178 + 24 * sin(t * 6), 325, 10 * sin(5 * t))
        if i == 16:
            ring(506, 1170, 234, t)
            for k in range(24):
                a = k * 2.399
                r = 180 * u
                grain(
                    506 + r * cos(a),
                    1170 + r * sin(a) * 0.56,
                    45 - 31 * u,
                    t + k,
                    1 - u * 0.86,
                )
        if i == 17:
            jelly(804, 1001 - 256 * u, 246, t, 0.76)
            for k in range(12):
                grain(
                    95 + (k * 349) % 872,
                    730 + (k * 207 + 113 * p + 22 * sin(k * 6.6 + p)) % 531,
                    37,
                    t + k,
                )
        for k in range(4):
            draw(
                8,
                141 + 241 * k + 50 * sin(t + k),
                1460 + 90 * sin(k + t * 0.8),
                121,
                16 * sin(t * 4 + k),
                0.88,
                k % 2,
            )
    header(i, t)
    captions(i, p, u)
    if i in [5, 7, 8, 11, 12]:
        txt(494, 1631, "模式図・大きさはイメージ", 26)
    if i == 17:
        txt(490, 1616, "SOURCE    NOAA   /   What is marine snow?", 27, white, True)
    if t > cuts[-1] - 0.48:
        im = im.point(lambda v: v * smooth((cuts[-1] - t) / 0.48))
    return im
