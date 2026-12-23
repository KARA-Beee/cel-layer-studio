import scenes as s
from scenes import (
    draw,
    grain,
    txt,
    smooth,
    cyan,
    gold,
    red,
    white,
    ink,
    pi,
    sin,
    cos,
    I,
)
import numpy as np
from score import DEFAULT, load, cuts
import os

legacy = False
oldcuts = s.cuts
beats, rows = load(os.getenv("CEL_SCORE", DEFAULT))
words = [(r["lead"], r["hit"]) for r in rows]
s.cuts = cuts(beats)
base = s.header
notes = [
    ("海中の雪", "食べる？", -1, -1),
    ("一粒を追え", "どこまで？", 0, -1),
    ("氷じゃない", "正体は？", -1, 5),
    ("光の海", "小さな命", 2, 5),
    ("小さな殻", "沈んでいく", 5, -1),
    ("いろいろ", "ひと粒に", 5, -1),
    ("回転中", "すき間も！", 5, -1),
    ("接近！", "合体！", -1, -1),
    ("小さな粒", "大きな塊", -1, -1),
    ("暗い海へ", "まだ先…", 0, 1),
    ("１日…", "何週間も", -2, -2),
    ("左の粒", "右の粒", -1, -1),
    ("接近中！", "Ａを捕食", 8, 8),
    ("食べ物だ！", "Ｂはどこ？", 4, -1),
    ("あと少し", "着いた！", -1, -1),
    ("見つけた", "いただきます", 8, 8),
    ("泥の中へ", "細かく…", -1, -1),
    ("海の上から", "海の底へ", 5, 8),
]


def burst(x, y, q, c):
    if not 0 < q < 1:
        return
    for j in range(19):
        a = j * 2 * pi / 19
        r = 38 + 155 * q
        b = r + (1 - q) * (90 if j % 2 else 47)
        s.d.line(
            (x + r * cos(a), y + r * sin(a), x + b * cos(a), y + b * sin(a)),
            (*c, int(255 * (1 - q * q))),
            6,
        )


def lens(x, y, age, obj, word, c, t, i):
    z = smooth(age / 0.24) * (1 - smooth((age - 1.26) / 0.23))
    if z < 0.08:
        return
    r = int((98 + 12 * sin(min(age / 0.36, 1) * pi) + 3 * sin(6 * t)) * z)
    d = s.d
    d.ellipse(
        (x - r - 8, y - r - 8, x + r + 8, y + r + 8), (*ink, 235), outline=ink, width=6
    )
    d.ellipse((x - r, y - r, x + r, y + r), outline=c, width=5)
    a = t * 134
    d.arc((x - r - 8, y - r - 8, x + r + 8, y + r + 8), a, a + 106, white, 4)
    if obj >= 0:
        draw(obj, x, y, int(r * 1.56), 10 * sin(5 * t), 1, obj in (4, 8))
    elif obj == -2:
        for k in range(21):
            xx = x + (k % 7 - 3) * r * 0.216
            yy = y + (k // 7 - 1) * r * 0.33
            d.rectangle(
                (xx - 6, yy - 9, xx + 6, yy + 9), c if k < age * 19 else (38, 74, 102)
            )
    else:
        grain(x, y, (0.55 if i in (7, 8) and c == cyan else 1.26) * r, t + age * 3)
    if z > 0.7:
        w = 21 * len(word) + 15
        d.rounded_rectangle((x - w, y + r - 9, x + w, y + r + 48), 12, c)
        txt(x, y + r + 17, word, 36, ink, stroke=0)
    burst(x, y, age * 2, c)


def trail(i, u, t):
    d = s.d
    y = 257 if i in (14, 15, 16) else 1716
    if i in (14, 15, 16):
        y = 284
    d.rounded_rectangle(
        (71, y - 43, 925, y + 44), 38, (0, 15, 32, 215), outline=(71, 151, 177), width=2
    )
    if i < 11:
        names = ["海面", "集合", "沈降", "海底"]
        q = np.interp(i + u, [0, 3, 7, 10, 11], [0, 0.08, 1, 2, 2.45])
        pts = [143, 379, 610, 851]
        for j in range(3):
            for k in range(9):
                x = pts[j] + 66 + 12 * k
                d.line(
                    (x, y - 3, x + 5, y + 3),
                    gold if j + k / 9 < q else (49, 116, 142),
                    4,
                )
        for j, w in enumerate(names):
            txt(pts[j], y, w, 35, gold if j <= q else white)
        x = float(np.interp(q, range(4), pts))
        grain(x, y - 42 + 5 * sin(t * 7), 44, t)
    else:
        for k, c in enumerate([cyan, gold]):
            x = 121 + 428 * k
            eaten = t > s.cuts[12] + (0.68 if legacy else 0.48)
            end = t > s.cuts[14] + (2.52 if legacy else 2.12)
            word = (
                ("海底に到着" if end else "沈降中" if eaten else "追跡中")
                if k
                else "食べられた"
                if eaten
                else "追跡中"
            )
            d.ellipse((x - 27, y - 27, x + 27, y + 27), c)
            txt(x, y, "AB"[k], 37, ink, True, stroke=0)
            txt(x + 161, y, word, 37, c)
            if k == 0 and eaten:
                draw(8, x + 312, y, 73, 9 * sin(t * 5))
            else:
                grain(x + 301, y + 11 * sin(5 * t), 42, t)


def action(i, t):
    u = (t - s.cuts[i]) / (s.cuts[i + 1] - s.cuts[i])
    p = t - s.cuts[i]
    d = s.d
    # Small shoals travel behind the subject, with a leader and a lagging tail.
    if i not in (5, 6, 7, 8):
        for j in range(12):
            x = (t * 326 - 51 * j + 870) % 1750 - 295
            y = (
                (905 if 14 <= i <= 16 else 363)
                + 52 * sin(4 * t - j * 0.5)
                + (j % 3) * 43
            )
            draw(
                4 if i in (3, 4, 13, 15) else 2,
                x,
                y,
                83 + 14 * (j % 4),
                8 * cos(4 * t - j * 0.5),
                0.77,
                False,
                0.07 * sin(t * 10 + j),
            )
    else:
        for k in range(24):
            a = k * 0.262 + 2.1 * t
            x = 507 + 435 * cos(a)
            y = 740 + 345 * sin(a)
            d.arc((72, 395, 942, 1085), a * 180 / pi, a * 180 / pi + 7, (*cyan, 90), 3)
            if k % 6 == 0:
                draw(5, x, y, 66 + int(28 * sin(a)), t * 39 + k)
    # Fast foreground snow with depth-dependent drift and near-field bubbles
    for k in range(32):
        x = (k * 367 + 65 * sin(t * 1.7 + k)) % 1100
        y = 222 + (k * 153 + t * (134 + 43 * (k % 5))) % 1018
        if k % 7 == 0 and i < 14:
            grain(x, y, 35 + k, t, 0.58)
        elif x < 255 or x > 831:
            r = 5 + k % 15
            d.ellipse(
                (x - r, y - r, x + r, y + r), outline=(157, 239, 255, 108), width=2
            )
            d.arc((x - r + 3, y - r + 3, x + r - 3, y + r - 3), 205, 275, white, 2)
    # Speed lines converge on the impact, never on the caption.
    if i in (0, 7, 11, 12, 14, 17):
        phase = p - {0: 0.48, 7: 2.46, 11: 0.9, 12: 0.45, 14: 2.03, 17: 1.3}[i]
        if legacy:
            phase = p - {0: 0.68, 7: 2.46, 11: 0.9, 12: 0.63, 14: 2.42, 17: 1.3}[i]
        if 0 < phase < (0.68 if legacy else 0.48):
            for j in range(58):
                a = j * 2.4
                r = 530 + 120 * sin(51 * j) - 178 * sin(phase * 4.62)
                b = r + 250
                d.line(
                    (
                        510 + r * cos(a),
                        792 + r * sin(a),
                        510 + b * cos(a),
                        792 + b * sin(a),
                    ),
                    (*(gold if j % 3 == 0 else cyan), int(155 * sin(phase * 4.62))),
                    2 + j % 5,
                )
    if i == 12:
        burst(300, 817, (p - (0.68 if legacy else 0.48)) * 1.65, red)
    if i == 7:
        burst(510, 760, (u - 0.62) * 4, gold)
    if i == 14:
        burst(517, 1202, (p - (2.5 if legacy else 2.12)) * 1.45, gold)
    if i == 8:
        x = 170 + 660 * smooth(u * 1.35)
        d.line((170, 1029, x, 1029), gold, 8)
        d.polygon([(x, 1051), (x - 16, 1018), (x + 16, 1018)], gold)
    if i == 10:
        for k in range(60):
            a = pi * k / 30
            d.line(
                (
                    489 + 303 * sin(a),
                    737 - 303 * cos(a),
                    489 + 325 * sin(a),
                    737 - 325 * cos(a),
                ),
                gold if k < 60 * u else cyan,
                6 if k % 5 == 0 else 2,
            )
    if i == 11:
        for k in range(2):
            x = 510 + (2 * k - 1) * (112 + 100 * smooth(u))
            for j in range(4):
                y = 885 + 55 * j + 25 * sin(6 * t - j)
                d.line([(x - 19, y), (x, y + 13), (x + 19, y)], gold if k else cyan, 5)
    if i in (0, 1, 2, 3, 4, 9, 10, 13, 17):
        # A foreground pass between reveals.
        a = (u - 0.33) * 3.55
        if 0 < a < 1:
            for j in range(3):
                draw(
                    6 if i % 2 else 2,
                    1440 - 2080 * a + 180 * j,
                    1024 + 66 * j + 63 * sin(6 * a + j),
                    335 - j * 74,
                    8 * sin(t * 4),
                    0.95,
                    i % 2 == 0,
                )
    if not legacy:
        j = int(np.searchsorted(beats, t * 30 + 1e-9, side="right") - 1)
        elapsed = t - beats[j] / 30
        if j % 2:
            # Cut to a closer framing before drawing the overlay cells
            strength = 0.09 if i in (2, 4, 5, 6, 8, 11, 12, 13, 14, 15) else 0.22
            zoom = strength * (0.77 + 0.23 * smooth(elapsed / 0.55))
            fx, fy = (514, 778) if i < 14 else (502, 1160)
            w, h = int(1080 / (1 + zoom)), int(1920 / (1 + zoom))
            l = int((1080 - w) * fx / 1080)
            top = int((1920 - h) * fy / 1920)
            s.im = s.im.crop((l, top, l + w, top + h)).resize(
                (1080, 1920), I.Resampling.BILINEAR
            )
            s.d = s.D.Draw(s.im, "RGBA")
            d = s.d
        if j == 1:
            a = smooth((elapsed - 0.48) / 0.83)
            draw(2, 1360 - 1920 * a, 838 + 78 * sin(a * pi), 694, -4, 1, True)
            burst(510, 845, (elapsed - 0.88) * 1.8, gold)
        if j == 11:
            for h in range(38):
                a = h * 2.4 + elapsed * 0.6
                r = 368 * (1 - smooth((elapsed - h * 0.012) / 1.45)) + 65
                xx = 510 + r * cos(a)
                yy = 750 + r * sin(a)
                d.ellipse(
                    (xx - 8, yy - 8, xx + 8, yy + 8),
                    (19, 27, 43),
                    outline=(153, 155, 164),
                )
        if j == 23:
            for h in range(3):
                xx = 115 + h * 47
                yy = 689 + 17 * sin(9 * t)
                d.line([(xx, yy - 26), (xx + 25, yy), (xx, yy + 26)], red, 9)
        if j == 27:
            for h in range(9):
                a = (elapsed * 0.86 + h * 0.111) % 1
                grain(837 - 358 * a, 800 + 155 * sin(h * 2.4) * (1 - a), 34 - a * 15, t)
        if j == 35:
            for h in range(12):
                a = h * pi / 6 + t
                grain(509 + 290 * cos(a), 794 + 170 * sin(a), 30 + 15 * sin(a), t)
    first, second, m, n = notes[i]
    for k in (0, 1):
        if legacy:
            age = p - (0.19 if k == 0 else (s.cuts[i + 1] - s.cuts[i]) * 0.53)
        else:
            age = p - (0.09 if k == 0 else beats[i * 2 + 1] / 30 - s.cuts[i] + 0.04)
        if i == 12 and k == 0:
            age = p + 0.64
        if age < 0 or age > 1.5:
            continue
        x = (193 if k == 0 else 820) + 11 * sin(4 * t)
        y = (
            898
            if i in (14, 15, 16)
            else 518
            if i in (8, 11, 12, 17)
            else 895
            if k == 0
            else 578
        ) + 16 * cos(4 * t)
        if i in (11, 12):
            y = 382
        if i == 9 and k:
            y = 942
        if i == 13 and k:
            y = 496
        if i == 14 and k:
            y = 1002
        lens(x, y, age, (m, n)[k], (first, second)[k], cyan if not k else gold, t, i)
    trail(i, u, t)
    base(i, t)


s.header = action
star103 = s.star.resize((103, 103))
star105 = s.star.resize((105, 105))
original = s.captions


def typebeat(i, p, u, top=None):
    t = p + s.cuts[i]
    j = int(np.searchsorted(beats, t * 30 + 1e-9, side="right") - 1)
    a, b = words[j]
    dt = t - beats[j] / 30
    span = (beats[j + 1] - beats[j]) / 30
    y = 469 if (i in (14, 15, 16) if top is None else top) else 1302
    c = red if j in (1, 10, 15, 23, 24, 29) else gold if j % 2 else cyan
    v = smooth((dt + 0.04) / 0.165)
    wait = min(0.58, span * 0.28)
    q = smooth((dt - wait) / 0.175)
    s.label(a, 86, y, white, 3, 1, v, 508 + (1 - v) * (-145 if j % 2 else 145))
    if q > 0:
        w = 410 * q
        s.d.polygon(
            [
                (505 - w, y + 220),
                (505 + w, y + 220),
                (530 + w, y + 187),
                (530 - w, y + 187),
            ],
            (*c, 136),
        )
        if j in (0, 4, 12, 18, 34, 35):
            size = min(149, 828 // len(b))
            for k, ch in enumerate(b):
                z = smooth((dt - wait - 0.044 * k) / 0.17)
                s.label(
                    ch,
                    size,
                    y + 149 + 49 * (1 - z),
                    c,
                    1,
                    0.86 + 0.14 * z,
                    z,
                    508 + (k - (len(b) - 1) / 2) * size,
                )
        else:
            s.label(
                b,
                148,
                y + 149,
                c,
                0 if j % 2 else 2,
                0.76 + 0.24 * q + 0.128 * sin(pi * q),
                q,
                maxw=838,
            )
        s.over(
            star103,
            510 + w,
            y + 201,
            1 - smooth((dt - wait - 0.21) / 0.36),
        )
    if j in (1, 10, 15, 24, 29):
        burst(123, y + 106, (dt - wait) * 2, c)


s.captions = typebeat


def set_caption_style(style):
    from captions import draw_caption, validate_style
    from functools import partial

    validate_style(style)
    s.captions = typebeat if style == "default" else partial(draw_caption, style)


def frame(j):
    return s.long_scene(j, fast=True)


def v4_title(i, p, u):
    original(i, p, u)
    q = p - min(1.18, (s.cuts[i + 1] - s.cuts[i]) * 0.28)
    if i in (0, 1, 2, 9, 17):
        q = p - 0.67
    if 0 < q < 1.15:
        y = 741 if i in (14, 15, 16) else 1571
        x = 105 + 818 * smooth(q / 0.83)
        for k in range(12):
            xx = x - k * 13
            if xx < 96:
                break
            s.d.line(
                (xx, y, xx + 12, y),
                (*gold, int(210 * (1 - k / 12) * (1 - smooth((q - 0.75) / 0.4)))),
                6,
            )
        s.over(star105, x, y, 1 - smooth((q - 0.7) / 0.45))


def use_v4():
    global legacy
    legacy = True
    s.cuts = oldcuts
    s.captions = v4_title
    notes[0] = ("海中の雪", "雪かな？", -1, -1)
