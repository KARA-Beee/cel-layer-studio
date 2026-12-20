import numpy as np, wave, subprocess as sp

R = 24000


def read(i):
    with wave.open(f"build/v51/{i}.wav") as f:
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


raw = list(map(read, range(36)))
pauses = np.array([0.105 if i % 2 else 0.078 for i in range(36)])
pauses[[0, 14, 23, 35]] = [0.19, 0.18, 0.18, 0.23]
from score import load

beats, rows = load()
v = np.zeros(2128 * 800)


def stamp(f):
    m = round(f * 1000 / 30)
    return f"00:{m // 60000:02}:{m // 1000 % 60:02},{m % 1000:03}"


lines = [r["text"] for r in rows]
with open("build/v51/subtitles.srt", "w", encoding="utf8") as out:
    for i, a in enumerate(raw):
        n = (beats[i + 1] - beats[i]) * 800 - round(R * pauses[i])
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
                    f"atempo={len(a) / n}",
                    "-f",
                    "s16le",
                    "-",
                ],
                input=np.r_[a, np.zeros(900)].astype("<i2").tobytes(),
            ),
            "<i2",
        )
        b = np.interp(np.linspace(0, len(b) - 1, n), np.arange(len(b)), b)
        start = beats[i] * 800 + 780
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


def save(name, a):
    with wave.open("build/v51/" + name + ".wav", "wb") as w:
        w.setparams((1, 2, R, 0, "NONE", ""))
        w.writeframes(a.clip(-31600, 31600).astype("<i2").tobytes())


save("voice", v)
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


for j in range(160):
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
save("mix", v + a * np.clip((x[-1] - x) / 0.38, 0, 1))
