import argparse
from pathlib import Path
from score import DEFAULT, load
import numpy as np, wave, subprocess as sp

R = 24000
SAMPLES = R // 30
OUT = Path("build") / "v51"


def read(folder, i):
    with wave.open(str(folder / f"{i}.wav")) as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (22050, 1, 2):
            raise ValueError(i)
        x = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
    if not len(x) or not max(abs(x)):
        raise ValueError(f"silent clip {i}")
    x = x * 21000 / max(abs(x))
    z = np.where(abs(x) > 140)[0]
    x = x[max(0, z[0] - 390) : z[-1] + 540]
    mask = np.ones(len(x), bool)
    for a in np.where(np.diff(z) > 2990)[0]:
        mask[z[a] - max(0, z[0] - 390) + 1080 : z[a + 1] - max(0, z[0] - 390) - 880] = (
            False
        )
    return x[mask]


def stamp(f):
    m = round(f * 1000 / 30)
    return f"{m // 3600000:02}:{m // 60000 % 60:02}:{m // 1000 % 60:02},{m % 1000:03}"


def save(path, a):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, R, 0, "NONE", ""))
        w.writeframes(a.clip(-31600, 31600).astype("<i2").tobytes())


def tempo_filter(ratio):
    filters = []
    while ratio > 100:
        filters.append("atempo=2")
        ratio /= 2
    while ratio < 0.5:
        filters.append("atempo=0.5")
        ratio *= 2
    return ",".join(filters + [f"atempo={ratio}"])


def speech(folder, beats, rows, v):
    raw = [read(folder, i) for i in range(len(rows))]
    pauses = [0.105 if i % 2 else 0.078 for i in range(len(rows))]
    for i, pause in ((0, 0.19), (14, 0.18), (23, 0.18), (len(rows) - 1, 0.23)):
        if i < len(rows):
            pauses[i] = pause
    lines = [r["text"] for r in rows]
    with open(folder / "subtitles.srt", "w", encoding="utf8") as out:
        for i, a in enumerate(raw):
            n = (beats[i + 1] - beats[i]) * SAMPLES - round(R * pauses[i])
            if not 0.78 < len(a) / n < 1.35:
                print("Check speech tempo", i + 1, round(len(a) / n, 2))
            b = np.frombuffer(
                sp.check_output(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-f",
                        "s16le",
                        "-ar",
                        "24000",
                        "-i",
                        "-",
                        "-af",
                        tempo_filter(len(a) / n),
                        "-f",
                        "s16le",
                        "-",
                    ],
                    input=np.r_[a, np.zeros(900)].astype("<i2").tobytes(),
                ),
                "<i2",
            )
            b = np.interp(np.linspace(0, len(b) - 1, n), np.arange(len(b)), b)
            start = beats[i] * SAMPLES + 780
            v[start : start + n] = b
            print(
                i + 1,
                stamp(beats[i]) + " --> " + stamp(beats[i + 1]),
                lines[i],
                sep="\n",
                end="\n\n",
                file=out,
            )
    z = np.where(np.max(abs(v[: len(v) // 240 * 240].reshape(-1, 240)), 1) > 210)[0]
    g = np.diff(z) - 1
    print("gap", sum(g[g >= 20]) / 100)

    save(folder / "voice.wav", v)


def mix(beats, rows, folder=OUT, bgm_only=False):
    folder.mkdir(parents=True, exist_ok=True)
    v = np.zeros(int(beats[-1]) * SAMPLES)
    if not bgm_only:
        speech(folder, beats, rows, v)
    path = folder / ("bgm.wav" if bgm_only else "mix.wav")
    x = np.arange(len(v)) / R
    a = np.zeros_like(v)

    def note(t, h, amp, decay, slide=0):
        pos = int(t * R)
        arr = a[pos : pos + int(R * decay * 5)]
        tx = np.arange(len(arr)) / R
        arr += (
            amp
            * np.sin(2 * np.pi * (h * tx + slide * tx**2))
            * np.exp(-tx / decay)
            * np.minimum(1, tx * 300)
        )

    for j in range(max(1, len(v) * 136 // (R * 60))):
        t = j * 60 / 136
        f = [146.83, 110, 130.81, 98, 87.31, 110, 130.81, 146.83][(j // 8) % 8]
        if j % 4 == 0:
            for q in (1, 1.5, 2):
                note(t, f * q, 710 / q, 1.2)
        if j % 2 == 0:
            note(t, 95, 1020, 0.068, -128)
        note(t, f * [4, 6, 8, 3, 6, 4, 8, 6][j % 8], 370, 0.112)
    for j, f in enumerate(beats[:-1]):
        note(f / 30, 530 if j % 2 else 780, 840, 0.075, 850)
        if j in [1, 10, 15, 24, 29]:
            note(f / 30 + 0.05, 162, 1900, 0.124, -201)
            note(f / 30 + 0.133, 1150, 980, 0.14)
    save(path, v + a * np.clip((x[-1] - x) / 0.38, 0, 1))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score", type=Path, default=DEFAULT)
    parser.add_argument("--bgm-only", action="store_true")
    args = parser.parse_args()
    mix(*load(args.score), bgm_only=args.bgm_only)
