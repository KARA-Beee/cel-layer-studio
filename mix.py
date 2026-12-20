from pathlib import Path
import wave, subprocess as sp, numpy as np
import math
from math import pi


def short():
    R = 24000
    t = np.arange(R * 15) / R
    a = np.zeros(len(t))
    for i, start in enumerate([0.26, 2.95, 6.09, 10.53]):
        with wave.open(f"build/short/{i}.wav") as f:
            if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (22050, 1, 2):
                raise ValueError("Need 22050 Hz mono PCM16")
            v = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
        ids = np.where(abs(v) > 120)[0]
        v = v[max(0, ids[0] - 1100) : ids[-1] + 1200]
        p = int(start * R)
        a[p : p + len(v)] = v * 20000 / max(abs(v))
        print(start, len(v) / R)
    for start, f in [(0, 146.83), (2.7, 110), (5.8, 130.81), (10.25, 98), (12, 146.83)]:
        x = np.maximum(0, t - start)
        for b in (1, 1.5, 2, 3.005):
            a += (
                1070
                * np.sin(2 * pi * f * b * x)
                * np.exp(-0.64 * x)
                * (1 - np.exp(-4 * x))
                / b**0.6
            )
    for start, f in [
        (0, 880),
        (0.22, 1318),
        (2.75, 587),
        (3.1, 880),
        (5.51, 1175),
        (6.44, 1760),
        (10.4, 659),
        (11.94, 880),
        (12.25, 1175),
        (12.5, 1318),
    ]:
        x = np.maximum(0, t - start)
        a += 1700 * np.sin(2 * pi * f * x) * np.exp(-2 * x) * (1 - np.exp(-80 * x))
    a *= np.minimum(1, (15 - t) * 2)
    with wave.open("build/short/audio.wav", "wb") as out:
        out.setparams((1, 2, R, 0, "NONE", ""))
        out.writeframes(a.astype("<i2").tobytes())


def long():
    R = 24000
    base = Path("build/long")
    lines = (Path("assets/long.txt")).read_text("utf-8-sig").splitlines()

    def stamp(s):
        m = round(s * 1000)
        return "00:%02d:%02d,%03d" % (m // 60000, m // 1000 % 60, m % 1000)

    if len(lines) != 18:
        raise ValueError("long.txt requires 18 lines")
    srt = ""
    t = 0
    cuts = []
    audio = []
    for i, line in enumerate(lines):
        a = np.frombuffer(
            sp.check_output(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-i",
                    str(base / f"{i}.wav"),
                    "-af",
                    "asetrate=24000,atempo=1.11",
                    "-f",
                    "s16le",
                    "-",
                ]
            ),
            "<i2",
        ).astype(float)
        z = np.where(abs(a) > 135)[0]
        if not len(z):
            raise ValueError(f"Silent scene {i}")
        a = a[max(0, z[0] - 1100) : z[-1] + 1700]
        a *= 19200 / max(abs(a))
        a = np.r_[
            np.zeros(2400),
            a,
            np.zeros(
                int(R * ({1: 0.58, 6: 0.4, 10: 0.46, 11: 0.64, 17: 1.05}.get(i, 0.20)))
            ),
        ]
        a = np.pad(a, (0, -len(a) % 800))
        audio.append(a)
        cuts.append(t)
        line = (
            line.replace("死がい", "死骸")
            .replace("ふん", "フン")
            .replace("砂つぶ", "砂粒")
            .replace("ひと粒", "一粒")
        )
        srt += f"{i + 1}\n{stamp(t)} --> {stamp(t + len(a) / R - 0.05)}\n{line}\n\n"
        t += len(a) / R
    cuts.append(t)
    np.save("build/long/cuts.npy", cuts)
    Path("build/long/subtitles.srt").write_text(srt, "utf-8-sig")
    print(cuts)
    v = np.concatenate(audio)
    x = np.arange(len(v)) / R
    rng = np.random.default_rng(52)
    a = np.zeros_like(v)

    def note(start, h, d, level):
        i = int(start * R)
        b = a[i : i + int(d * R * 5)]
        t = np.arange(len(b)) / R
        b += (
            level
            * np.sin(2 * np.pi * h * t)
            * np.exp(-t / d)
            * np.minimum(1, t * (70 if h > 250 else 4))
        )

    for i in range(math.ceil(len(x) / R / 3)):
        h = [146.83, 110, 130.81, 98, 87.31, 110, 130.81, 146.83][i % 8]
        for k in [1, 1.5, 2.002, 3.003]:
            note(i * 3, h * k, 2.15, 790 / k)
        for j in range(3):
            note(
                i * 3 + j * 0.75,
                [587.33, 880, 659.25, 523.25, 440, 392, 523.25, 659.25][(i + j) % 8],
                0.63,
                510,
            )
    for i in [0, 1, 2, 4, 6, 8, 10, 11, 12, 14, 17]:
        for k in range(3):
            note(cuts[i] + k * 0.084, 880 * 2 ** ([0, 4, 7][k] / 12), 0.31, 1470)
    for i in [3, 6, 9, 11, 14, 17]:
        p = int(cuts[i] * R)
        t = np.arange(24000) / R
        a[p : p + R] += (
            np.sin(2 * np.pi * (154 * t - 56 * t * t)) * np.exp(-3 * t) * 1420
        )
    for i in range(180):
        p = rng.integers(0, len(a) - 4000)
        t = np.arange(4000) / R
        a[p : p + 4000] += (
            rng.uniform(100, 720)
            * np.sin(6.283 * rng.uniform(330, 1510) * (t + 2 * t * t))
            * np.exp(-44 * t)
            * np.minimum(1, t * 380)
        )
    a = (a + v) * np.clip((x[-1] - x) / 0.85, 0, 1)
    with wave.open("build/long/audio.wav", "wb") as w:
        w.setparams((1, 2, R, 0, "NONE", ""))
        w.writeframes(a.clip(-31500, 31500).astype("<i2").tobytes())
