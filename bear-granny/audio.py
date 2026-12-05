"""配乐与音效：全部代码合成，从 timeline.py 读取时间。输出 out/music.wav（48kHz 立体声，-16 LUFS，≤-1 dBTP）。"""
import math, os, sys
import numpy as np
from scipy.signal import lfilter, fftconvolve, butter, sosfilt, resample_poly
import timeline as TL
from timeline import F, SYNC, BAR, BEAT, SR, SEED

DUR = TL.DURATION + 0.0
N = int(round(DUR * SR))
rng = np.random.default_rng(SEED)


def t_of(frame):
    return frame / TL.FPS


def T(bar, beat=0.0):
    return t_of(F(bar, 0)) + beat * 60.0 / TL.BPM


BEAT_S = 60.0 / TL.BPM


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


class Bus:
    def __init__(self, name, pan=0.0):
        self.name = name
        self.x = np.zeros(N + SR * 3, np.float32)
        self.pan = pan

    def add(self, t, sig, gain=1.0):
        i = int(round(t * SR))
        if i < 0:
            sig = sig[-i:]
            i = 0
        j = min(len(self.x), i + len(sig))
        self.x[i:j] += sig[: j - i] * gain


def tt(dur):
    return np.arange(int(dur * SR), dtype=np.float32) / SR


def adsr(n, a=0.005, d=0.1, s=0.7, r=0.1):
    e = np.ones(n, np.float32) * s
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    na = max(1, min(na, n))
    e[:na] = np.linspace(0, 1, na)
    nd = min(nd, n - na)
    if nd > 0:
        e[na:na + nd] = np.linspace(1, s, nd)
    nr = min(nr, n)
    if nr > 0:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def lp(x, fc, order=2):
    sos = butter(order, min(fc, SR * 0.45), "low", fs=SR, output="sos")
    return sosfilt(sos, x).astype(np.float32)


def hp(x, fc, order=2):
    sos = butter(order, fc, "high", fs=SR, output="sos")
    return sosfilt(sos, x).astype(np.float32)


def bp(x, f0, f1, order=2):
    sos = butter(order, [f0, min(f1, SR * 0.45)], "band", fs=SR, output="sos")
    return sosfilt(sos, x).astype(np.float32)


def noise(dur):
    return rng.standard_normal(int(dur * SR)).astype(np.float32)


# ------------------------------------------------------------------ 乐器
def music_box(f, dur=1.6):
    t = tt(dur)
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t * 3.2)
         + 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 7)
         + 0.18 * np.sin(2 * np.pi * f * 5.40 * t) * np.exp(-t * 12)
         + 0.08 * np.sin(2 * np.pi * f * 8.93 * t) * np.exp(-t * 20))
    x[:48] *= np.linspace(0, 1, 48)
    return x.astype(np.float32)


def pluck(f, dur=1.8, bright=0.6, decay=0.996):
    """Karplus-Strong 拨弦（古筝/拨弦乐）"""
    n = int(dur * SR)
    L = max(2, int(SR / f))
    exc = np.zeros(n, np.float32)
    burst = rng.uniform(-1, 1, L).astype(np.float32)
    burst = lfilter([bright, 1 - bright], [1], burst).astype(np.float32)
    exc[:L] = burst
    a = np.zeros(L + 2)
    a[0] = 1
    a[L] = -decay * 0.5
    a[L + 1] = -decay * 0.5
    y = lfilter([1], a, exc).astype(np.float32)
    y = hp(y, 60)
    return y / (np.max(np.abs(y)) + 1e-6)


def guzheng(f, dur=2.2):
    y = pluck(f, dur, 0.75, 0.9975)
    t = tt(dur)
    # 揉弦：轻微颤音（用延时调制近似）
    return y * np.exp(-t * 0.8)


def dizi(f, dur, vib=True):
    t = tt(dur)
    v = 1 + (0.006 * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - 0.25) / 0.3, 0, 1) if vib else 0)
    ph = 2 * np.pi * np.cumsum(f * v) / SR
    x = np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph) + 0.05 * np.sin(4 * ph)
    br = bp(noise(dur), f * 0.9, f * 3.5) * 0.25
    e = adsr(len(t), 0.06, 0.1, 0.85, 0.12)
    # 笛膜的轻微“沙”声
    return ((x + br) * e).astype(np.float32) * 0.5


def saw(f, t, det=0.0):
    ph = (f * (1 + det)) * t
    return 2 * (ph - np.floor(ph + 0.5))


def strings(f, dur, trem=False, cutoff=2200, a=0.25, r=0.4):
    t = tt(dur)
    x = (saw(f, t) + saw(f, t, 0.004) + saw(f, t, -0.0045)) / 3
    x = lp(x.astype(np.float32), cutoff, 2)
    if trem:
        x *= 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 6.0 * t))
    return x * adsr(len(t), a, 0.2, 0.9, r)


def pad(fs, dur, a=0.8, r=1.0):
    t = tt(dur)
    x = np.zeros(len(t), np.float32)
    for f in fs:
        x += (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t + 0.5) + 0.12 * saw(f, t, 0.002)).astype(np.float32)
    return x / len(fs) * adsr(len(t), a, 0.3, 0.9, r)


def pizz(f, dur=0.6):
    y = pluck(f, dur, 0.4, 0.985)
    return lp(y, 1800) * np.exp(-tt(dur) * 4)


def brass(fs, dur, a=0.015):
    t = tt(dur)
    out = np.zeros(len(t), np.float32)
    env_f = 600 + 3400 * np.exp(-t * 2.2)
    for f in fs:
        x = (saw(f, t) + saw(f, t, 0.003)) / 2
        # 时变低通：用两段近似
        x1 = lp(x.astype(np.float32), 3600)
        x2 = lp(x.astype(np.float32), 900)
        mixk = np.clip((env_f - 900) / 2700, 0, 1)
        out += x1 * mixk + x2 * (1 - mixk)
    return out / len(fs) * adsr(len(t), a, 0.25, 0.75, 0.3)


def timpani(f, dur=2.0, hard=1.0):
    t = tt(dur)
    fr = f * (1 + 0.12 * np.exp(-t * 18))
    ph = 2 * np.pi * np.cumsum(fr) / SR
    x = (np.sin(ph) + 0.5 * np.sin(1.5 * ph) + 0.25 * np.sin(1.99 * ph)) * np.exp(-t * 1.6)
    x += lp(noise(dur), 1200) * np.exp(-t * 30) * 0.6 * hard
    x[:24] *= np.linspace(0, 1, 24)
    return x.astype(np.float32)


def gong(f=420, dur=2.6):
    t = tt(dur)
    x = np.zeros(len(t), np.float32)
    for k, (m, a, d) in enumerate([(1, 1, 1.4), (1.52, 0.6, 1.9), (2.3, 0.45, 2.6), (3.1, 0.3, 3.5), (4.4, 0.2, 5)]):
        fr = f * m * (1 + 0.02 * (1 - np.exp(-t * 3)))
        x += a * np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * d)
    x += hp(noise(dur), 2000) * np.exp(-t * 25) * 0.4
    x[:20] *= np.linspace(0, 1, 20)
    return x


def woodblock(f=880, dur=0.25):
    t = tt(dur)
    x = (np.sin(2 * np.pi * f * t) + 0.6 * np.sin(2 * np.pi * f * 1.58 * t)) * np.exp(-t * 38)
    x += hp(noise(dur), 3000) * np.exp(-t * 300) * 0.5
    return x.astype(np.float32)


def cymbal(dur=2.0):
    t = tt(dur)
    return hp(noise(dur), 5000, 4) * (np.exp(-t * 2.2) * 0.8 + np.exp(-t * 40) * 0.6)


# ------------------------------------------------------------------ 音效
def sfx_knock():
    d = 0.35
    t = tt(d)
    x = np.sin(2 * np.pi * 95 * t) * np.exp(-t * 22) * 1.0
    x += np.sin(2 * np.pi * 210 * t) * np.exp(-t * 40) * 0.5
    x += bp(noise(d), 500, 3500) * np.exp(-t * 120) * 0.9
    x[:8] *= np.linspace(0, 1, 8)
    return x.astype(np.float32)


def sfx_swish():
    d = 0.32
    t = tt(d)
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    fc = 1500 + 2000 * t / d
    x = bp(noise(d), 900, 5000) * e
    return x * 0.6


def sfx_cloth():
    d = 0.5
    t = tt(d)
    return bp(noise(d), 300, 2500) * np.exp(-t * 7) * 0.7


def sfx_step(soft=1.0):
    d = 0.18
    t = tt(d)
    return (np.sin(2 * np.pi * 70 * t) * np.exp(-t * 35) + lp(noise(d), 900) * np.exp(-t * 50) * 0.4).astype(np.float32) * soft


def sfx_creak():
    d = 0.7
    t = tt(d)
    f = 240 + 120 * np.sin(2 * np.pi * 1.6 * t) + 30 * np.sin(2 * np.pi * 23 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sign(np.sin(ph)) * 0.5 + np.sin(2 * ph) * 0.3
    x = bp(x.astype(np.float32), 300, 2400)
    return x * adsr(len(t), 0.05, 0.1, 0.8, 0.2) * 0.35


def sfx_blow():
    d = 0.45
    t = tt(d)
    x = lp(noise(d), 1800) * np.exp(-t * 7)
    x += hp(noise(d), 2500) * np.exp(-t * 60) * 0.8
    x[:6] *= np.linspace(0, 1, 6)
    return x * 1.0


def sfx_heart():
    d = 0.3
    t = tt(d)
    return (np.sin(2 * np.pi * 52 * t) * np.exp(-t * 16) + np.sin(2 * np.pi * 95 * t) * np.exp(-t * 30) * 0.4).astype(np.float32)


def sfx_crunch():
    out = np.zeros(int(0.35 * SR), np.float32)
    for k in range(5):
        i = int((0.012 + k * 0.05 + rng.random() * 0.02) * SR)
        d = 0.04
        b = hp(noise(d), 1800) * np.exp(-tt(d) * 90)
        out[i:i + len(b)] += b * (0.9 - 0.12 * k)
    return out


def sfx_rope():
    d = 0.4
    t = tt(d)
    return bp(noise(d), 600, 3000) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 14 * t))) * np.exp(-t * 4) * 0.5


def sfx_climb():
    out = np.zeros(int(1.2 * SR), np.float32)
    for k in range(4):
        i = int(k * 0.28 * SR)
        s = bp(noise(0.2), 400, 2000) * np.exp(-tt(0.2) * 14) * 0.5
        out[i:i + len(s)] += s
    return out


def sfx_crash():
    d = 1.6
    t = tt(d)
    x = np.sin(2 * np.pi * 62 * t) * np.exp(-t * 9) * 1.2
    x += bp(noise(d), 300, 6000) * (np.exp(-t * 14) * 1.2)
    for m in (1870, 2610, 3420, 4980):
        x += np.sin(2 * np.pi * m * t + rng.random() * 6) * np.exp(-t * (6 + rng.random() * 5)) * 0.18
    for k in range(6):   # 碎片
        i = int((0.08 + rng.random() * 0.6) * SR)
        b = hp(noise(0.05), 2500) * np.exp(-tt(0.05) * 70) * 0.5
        x[i:i + len(b)] += b
    x[:6] *= np.linspace(0, 1, 6)
    return x.astype(np.float32)


def sfx_roar():
    d = 1.0
    t = tt(d)
    f = 85 * (1 + 0.15 * np.sin(2 * np.pi * 7 * t)) * (1 + 0.3 * np.exp(-t * 3))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (saw(1, ph / (2 * np.pi)) * 0.6 + lp(noise(d), 900) * 0.5)
    return lp(x.astype(np.float32), 1400) * adsr(len(t), 0.03, 0.2, 0.8, 0.4) * 0.8


def sfx_creepy():
    d = 1.6
    t = tt(d)
    x = strings(mtof(82), d, trem=True, cutoff=5000, a=0.1) + strings(mtof(83), d, trem=True, cutoff=5000, a=0.1)
    return x * 0.25


def sfx_rustle():
    d = 0.8
    return bp(noise(d), 1500, 6000) * (0.3 + 0.7 * np.abs(np.sin(2 * np.pi * 9 * tt(d)))) * np.exp(-tt(d) * 3) * 0.4


# ------------------------------------------------------------------ 编曲
G_PENT = [55, 57, 60, 62, 64, 67, 69, 72, 74, 76, 79, 81]   # G 徵调式
A_PENT = [45, 48, 50, 52, 55, 57, 60, 62, 64, 67, 69, 72]   # A 羽调式

THEME = [  # (bar相对, beat, midi, beats)  —— 山歌风主题（五声）
    (0, 0, 74, 1), (0, 1, 76, .5), (0, 1.5, 74, .5), (0, 2, 72, 1), (0, 3, 69, 1),
    (1, 0, 67, 1.5), (1, 1.5, 69, .5), (1, 2, 72, 1), (1, 3, 74, 1),
    (2, 0, 76, 1), (2, 1, 79, .5), (2, 1.5, 76, .5), (2, 2, 74, 1.5), (2, 3.5, 72, .5),
    (3, 0, 74, 2), (3, 2, 69, 1), (3, 3, 72, 1),
]
THEME_END = [
    (0, 0, 74, 1), (0, 1, 76, .5), (0, 1.5, 74, .5), (0, 2, 72, 1), (0, 3, 69, 1),
    (1, 0, 67, 1.5), (1, 1.5, 69, .5), (1, 2, 72, 1), (1, 3, 74, 1),
    (2, 0, 76, 1), (2, 1, 74, .5), (2, 1.5, 72, .5), (2, 2, 69, 1), (2, 3, 72, 1),
    (3, 0, 67, 4),
]


def arrange():
    B = {k: Bus(k) for k in ("box", "zheng", "dizi", "pad", "bass", "str", "brass", "perc", "sfx")}
    # ---------------- 镜头1：黄昏围龙屋（G 徵）
    B["pad"].add(T(0), pad([mtof(43), mtof(50), mtof(55), mtof(62)], 4 * BAR / TL.FPS + 0.3, a=1.2, r=0.6), 0.35)
    for bar in range(0, 4):
        for k, m in enumerate([43, 50, 55, 57, 62, 57, 55, 50]):
            B["zheng"].add(T(bar, k * 0.5), guzheng(mtof(m + 12)), 0.22 if bar else 0.28)
    for (b, bt, m, d) in THEME[:14]:   # 主题从片名落下的小节开始
        B["box"].add(T(1 + b, bt), music_box(mtof(m + 12), 1.8), 0.5)
        if b == 2:
            B["dizi"].add(T(1 + b, bt), dizi(mtof(m), d * BEAT_S + 0.1), 0.35)
    # 片名：木鱼 + 小锣（同步点1）
    B["perc"].add(t_of(SYNC["title_stamp"]), woodblock(1000), 1.0)
    B["perc"].add(t_of(SYNC["title_stamp"]), gong(520, 2.4), 0.45)
    B["bass"].add(t_of(SYNC["title_stamp"]), timpani(mtof(43), 1.6, 0.6), 0.6)

    # ---------------- 镜头2：老林（A 羽，夜）
    t2 = T(4)
    B["pad"].add(t2, pad([mtof(45), mtof(52)], 3 * BAR / TL.FPS, a=0.4, r=0.3), 0.32)
    walkline = [45, 52, 45, 43, 45, 48, 50, 52, 45, 52, 43, 40]
    for i, m in enumerate(walkline):
        B["bass"].add(T(4, i), pizz(mtof(m), 0.7), 0.85)
    for (b, bt, m, d) in [(0, 1, 69, 1.5), (0, 2.5, 67, .5), (0, 3, 64, 1), (1, 0, 62, 1), (1, 1, 64, 2), (2, 0, 60, 1), (2, 1, 57, 2.5)]:
        B["dizi"].add(T(4 + b, bt), dizi(mtof(m), d * BEAT_S + 0.15), 0.42)
    for e in TL.events(None, F(4), F(7)):
        if e[1] == "swish":
            B["sfx"].add(t_of(e[0]), sfx_swish(), 0.7)
        elif e[1] == "cloth":
            B["sfx"].add(t_of(e[0]), sfx_cloth(), 0.8)
            B["box"].add(t_of(e[0]), music_box(mtof(81), 1.2), 0.3)
        elif e[1] == "rustle":
            B["sfx"].add(t_of(e[0]), sfx_rustle(), 0.6)

    # ---------------- 镜头3：敲门（低音持续，敲门为同步点）
    B["str"].add(T(7), strings(mtof(33), 3 * BAR / TL.FPS - 0.2, cutoff=900, a=0.5), 0.5)
    B["str"].add(T(7), strings(mtof(40), 3 * BAR / TL.FPS - 0.2, cutoff=900, a=0.5), 0.35)
    for i in range(3):
        B["bass"].add(T(7, i * 2), pizz(mtof(45 if i % 2 == 0 else 44), 0.7), 0.6)
    for k, e in enumerate(TL.events("knock")):
        B["sfx"].add(t_of(e[0]), sfx_knock(), 1.0 if k == 0 else 0.85)
    for e in TL.events("creepy"):
        B["sfx"].add(t_of(e[0]), sfx_creepy(), 0.9)
    for e in TL.events("step", F(7), F(13)):
        B["sfx"].add(t_of(e[0]), sfx_step(), 0.55)

    # ---------------- 镜头4：开门 / 吹灯
    for e in TL.events("creak"):
        B["sfx"].add(t_of(e[0]), sfx_creak(), 0.8)
    B["str"].add(T(10), strings(mtof(45), t_of(SYNC["lamp_out"]) - T(10), trem=True, cutoff=1500, a=0.3, r=0.01), 0.35)
    B["str"].add(T(10), strings(mtof(51), t_of(SYNC["lamp_out"]) - T(10), trem=True, cutoff=1500, a=0.6, r=0.01), 0.22)
    for i in range(6):
        B["bass"].add(T(10, i), pizz(mtof([45, 45, 46, 46, 47, 47][i]), 0.5), 0.6)
    B["sfx"].add(t_of(SYNC["lamp_out"]), sfx_blow(), 1.0)
    # 吹灯后：极弱的低音，熊说话
    B["pad"].add(T(12), pad([mtof(33), mtof(40)], BAR / TL.FPS, a=0.6, r=0.3), 0.28)

    # ---------------- 镜头5：半夜（弦乐震音 + 心跳）
    B["str"].add(T(13), strings(mtof(64), 3 * BAR / TL.FPS, trem=True, cutoff=3000, a=0.5), 0.2)
    B["str"].add(T(13), strings(mtof(65), 3 * BAR / TL.FPS, trem=True, cutoff=3000, a=0.8), 0.12)
    B["str"].add(T(13), strings(mtof(33), 3 * BAR / TL.FPS, cutoff=600, a=0.5), 0.4)
    for e in TL.events("heart"):
        B["perc"].add(t_of(e[0]), sfx_heart(), 0.9)
    for e in TL.events("crunch"):
        B["sfx"].add(t_of(e[0]), sfx_crunch(), 0.9)

    # ---------------- 镜头6：脱身（快速拨弦）
    for i in range(24):
        m = A_PENT[[4, 6, 5, 7, 6, 8, 7, 9][i % 8]]
        B["bass"].add(T(16, i * 0.5), pizz(mtof(m), 0.4), 0.45)
    for i in range(12):
        B["bass"].add(T(16, i), pizz(mtof(33 if i % 2 == 0 else 40), 0.5), 0.6)
    for e in TL.events(None, F(16), F(19)):
        if e[1] == "rope":
            B["sfx"].add(t_of(e[0]), sfx_rope(), 0.8)
        elif e[1] == "step":
            B["sfx"].add(t_of(e[0]), sfx_step(0.8), 0.6)
        elif e[1] == "climb":
            B["sfx"].add(t_of(e[0]), sfx_climb(), 0.7)
    B["sfx"].add(t_of(SYNC["jar_crash"]), sfx_crash(), 1.1)
    B["perc"].add(t_of(SYNC["jar_crash"]), timpani(mtof(38), 1.2), 0.7)
    B["str"].add(T(18), strings(mtof(45), BAR / TL.FPS, trem=True, cutoff=2500, a=0.2), 0.28)

    # ---------------- 镜头7：蓄势 -> 半拍静音 -> 爆发
    rise = [57, 58, 59, 60, 61, 62, 63, 64]
    for i, m in enumerate(rise):
        B["str"].add(T(19, i), strings(mtof(m), BEAT_S * 1.05, trem=True, cutoff=3500, a=0.05, r=0.05), 0.24 + i * 0.02)
        B["str"].add(T(19, i), strings(mtof(m - 12), BEAT_S * 1.05, trem=True, cutoff=1500, a=0.05, r=0.05), 0.2)
    for i in range(6):   # 定音鼓轻敲，在反转前一拍停止
        B["perc"].add(T(19, 2 + i), timpani(mtof(33), 0.6, 0.5), 0.25 + 0.05 * i)
    t0 = t_of(SYNC["oil_pour"])
    B["brass"].add(t0, brass([mtof(50), mtof(57), mtof(62), mtof(66)], 1.4, a=0.006), 0.9)
    B["perc"].add(t0, timpani(mtof(38), 2.2, 1.0), 1.0)
    B["perc"].add(t0, cymbal(2.0), 0.55)
    B["sfx"].add(t0, sfx_crash() * 0.5 + np.pad(sfx_blow(), (0, len(sfx_crash()) - len(sfx_blow()))), 0.5)
    # 胜利号角（G 徵）
    for (bt, ms, d) in [(2, [55, 62, 67], .5), (2.5, [57, 64, 69], .5), (3, [59, 62, 67, 71], 1.0)]:
        B["brass"].add(T(21, bt), brass([mtof(m) for m in ms], d * BEAT_S + 0.2), 0.55)
    for e in TL.events("roar"):
        B["sfx"].add(t_of(e[0]), sfx_roar(), 0.6)

    # ---------------- 镜头8：天亮（主题回归）
    t8 = T(22)
    B["pad"].add(t8, pad([mtof(43), mtof(50), mtof(55), mtof(59), mtof(62)], 4 * BAR / TL.FPS - 0.2, a=1.0, r=1.6), 0.38)
    for bar in range(22, 25):
        for k, m in enumerate([43, 50, 55, 57, 62, 57, 55, 50]):
            B["zheng"].add(T(bar, k * 0.5), guzheng(mtof(m + 12)), 0.2)
    for (b, bt, m, d) in THEME_END:
        B["box"].add(T(22 + b, bt), music_box(mtof(m + 12), 2.4 if b == 3 else 1.8), 0.5)
        B["dizi"].add(T(22 + b, bt), dizi(mtof(m), min(d * BEAT_S + 0.1, 2.4)), 0.32)
    B["zheng"].add(T(25), guzheng(mtof(55)) + guzheng(mtof(62)) + guzheng(mtof(67)), 0.25)
    for e in TL.events("stamp_soft"):
        B["perc"].add(t_of(e[0]), woodblock(1200), 0.5)
    for e in TL.events("step", F(0), F(4)) + TL.events("step", F(22), F(26)):
        B["sfx"].add(t_of(e[0]), sfx_step(0.6), 0.45)
    return B


GAIN = dict(box=0.62, zheng=1.7, dizi=0.7, pad=0.5, bass=0.75, str=0.7, brass=0.8, perc=0.9, sfx=0.9)
PAN = dict(box=0.25, zheng=-0.3, dizi=0.15, pad=0.0, bass=-0.05, str=-0.15, brass=0.1, perc=0.0, sfx=0.0)
REVERB = dict(box=0.35, zheng=0.3, dizi=0.3, pad=0.2, bass=0.08, str=0.25, brass=0.18, perc=0.12, sfx=0.06)


def reverb_ir(dur=1.8):
    t = tt(dur)
    L = (noise(dur) * np.exp(-t * 3.2)).astype(np.float32)
    R = (noise(dur) * np.exp(-t * 3.2)).astype(np.float32)
    L, R = lp(L, 5000), lp(R, 5000)
    return L / np.sqrt(np.sum(L ** 2)), R / np.sqrt(np.sum(R ** 2))


# ------------------------------------------------------------------ 响度
def k_weight(x):
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x))


def lufs(st):
    y = np.stack([k_weight(c) for c in st])
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    ms = []
    for i in range(0, y.shape[1] - blk, hop):
        ms.append(np.sum(np.mean(y[:, i:i + blk] ** 2, axis=1)))
    ms = np.array(ms)
    l = -0.691 + 10 * np.log10(ms + 1e-12)
    g = ms[l > -70]
    rel = -0.691 + 10 * np.log10(np.mean(g)) - 10
    g2 = ms[(l > -70) & (l > rel)]
    return -0.691 + 10 * np.log10(np.mean(g2))


def true_peak_db(st):
    up = resample_poly(st, 4, 1, axis=1)
    return 20 * np.log10(np.max(np.abs(up)) + 1e-12)


def limit(st, ceiling_db=-1.3):
    thr = 10 ** (ceiling_db / 20)
    up = np.abs(resample_poly(st, 4, 1, axis=1)).max(0)
    pk = up.reshape(-1, 4).max(1)[: st.shape[1]]
    pk = np.pad(pk, (0, st.shape[1] - len(pk)), constant_values=0)
    w = int(0.004 * SR)
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    env = maximum_filter1d(pk, size=2 * w + 1)
    g = np.minimum(1.0, thr / np.maximum(env, 1e-9))
    g = uniform_filter1d(g, size=w)
    g = np.minimum(g, np.minimum(1.0, thr / np.maximum(env, 1e-9)) + 0.0)
    return st * g[None, :]


# ---------------------------------------------------------------- 客家话配音
VO_PAN = dict(narr=0.0, mom=-0.15, sis=0.2, bear=-0.2)
VO_WET = dict(narr=0.05, mom=0.12, sis=0.12, bear=0.16)   # 对白比旁白多一点房间感
VO_RMS_DB = -20.0      # 每句先统一到同样的 RMS，再整体按 VO_GAIN 混
VO_GAIN = 2.0
DUCK_DEPTH = 0.72      # 配音时音乐压低约 11 dB


def vo_track():
    import wave
    here = os.path.dirname(os.path.abspath(__file__))
    irL, irR = reverb_ir()
    out = np.zeros((2, N), np.float64)
    mono = np.zeros(N, np.float64)
    for v in TL.VO:
        w = wave.open(os.path.join(here, "assets", "vo", v["id"] + ".wav"))
        assert w.getframerate() == SR
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
        x *= 10 ** ((VO_RMS_DB - 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)) / 20) * VO_GAIN
        i = int(round(t_of(v["f0"]) * SR))
        j = min(N, i + len(x))
        x = x[: j - i]
        p = VO_PAN[v["who"]]
        wet = VO_WET[v["who"]]
        tailn = min(N - i, len(x) + int(1.2 * SR))
        l = np.zeros(tailn); r = np.zeros(tailn)
        l[: len(x)] = x * math.sqrt((1 - p) / 2) * 1.414
        r[: len(x)] = x * math.sqrt((1 + p) / 2) * 1.414
        l += fftconvolve(x, irL)[:tailn] * wet
        r += fftconvolve(x, irR)[:tailn] * wet
        out[0, i:i + tailn] += l
        out[1, i:i + tailn] += r
        mono[i:j] += x
    # 闪避包络：起 20 ms、放 350 ms
    env = np.abs(mono)
    a_up, a_dn = math.exp(-1 / (0.02 * SR)), math.exp(-1 / (0.35 * SR))
    from scipy.signal import lfilter
    hop = 48
    e = env[::hop]
    sm = np.zeros_like(e); acc = 0.0
    up, dn = a_up ** hop, a_dn ** hop
    for k, val in enumerate(e):
        acc = up * acc + (1 - up) * val if val > acc else dn * acc + (1 - dn) * val
        sm[k] = acc
    sm = np.repeat(sm, hop)[:N]
    duck = 1 - DUCK_DEPTH * np.clip(sm / 0.02, 0, 1)
    return out, duck


def master(B):
    irL, irR = reverb_ir()
    L = np.zeros(N, np.float64)
    R = np.zeros(N, np.float64)
    stems = {}
    for k, bus in B.items():
        x = bus.x[:N].astype(np.float64) * GAIN[k]
        p = PAN[k]
        l, r = x * math.sqrt((1 - p) / 2) * 1.414, x * math.sqrt((1 + p) / 2) * 1.414
        wet = REVERB[k]
        if wet > 0:
            l = l + fftconvolve(x, irL)[:N] * wet
            r = r + fftconvolve(x, irR)[:N] * wet
        stems[k] = np.stack([l, r])
        L += l
        R += r
    st = np.stack([L, R])
    st = np.stack([hp(c.astype(np.float32), 30) for c in st]).astype(np.float64)
    # —— 门：吹灯后声音切断；反转前半拍完全静音（混响尾巴也切掉）
    def gate(a, b, fade=0.008):
        i, j = int(a * SR), int(b * SR)
        nf = int(fade * SR)
        st[:, i:j] = 0
        st[:, i - nf:i] *= np.linspace(1, 0, nf)[None, :]
        return i, j
    lo = t_of(SYNC["lamp_out"])
    # 吹灯：除了吹气声，其他全部在 0.06s 内切断，直到下一小节
    blow = np.zeros_like(st)
    bi = int(lo * SR)
    bb = sfx_blow() * GAIN["sfx"]
    blow[:, bi:bi + len(bb)] = bb[None, :] * 1.0
    pre = st[:, :bi].copy()
    st[:, bi:int(T(12) * SR)] = 0
    st[:, bi - int(0.006 * SR):bi] *= np.linspace(1, 0, int(0.006 * SR))[None, :]
    st += blow
    # 客家话配音：音乐在配音下压低，再加上配音（放在吹灯切断之后，熊在黑暗里说的话才不会被切掉；
    # 放在滚油前静音门之前，那半拍仍然完全无声）
    vo, duck = vo_track()
    st *= duck[None, :]
    stems = {k: v * duck[None, :] for k, v in stems.items()}
    st += vo
    stems["vo"] = vo
    # 吹灯后从下一小节开始的弱音保持（pad 已在 bus 中，从 T(12) 起）
    s0, s1 = TL.SILENCE_BEFORE_OIL
    gate(t_of(s0), t_of(s1))
    # 结尾淡出
    nf = int(0.8 * SR)
    st[:, -nf:] *= np.linspace(1, 0, nf)[None, :]
    # 响度 -16 LUFS、真峰值 ≤ -1 dBTP
    for it in range(4):
        cur = lufs(st)
        st *= 10 ** ((-16.0 - cur) / 20)
        if true_peak_db(st) > -2.3:      # 给 AAC 编码留余量，成片峰值 ≤ -1 dBTP
            st = limit(st, -2.6)
    return st, stems


def write_wav(path, st):
    import wave
    x = np.clip(st.T, -1, 1)
    x = (x * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(x.tobytes())


if __name__ == "__main__":
    B = arrange()
    st, stems = master(B)
    out = os.path.join(os.path.dirname(__file__), "out", "music.wav")
    write_wav(out, st)
    print("LUFS %.2f  TP %.2f dBTP  dur %.3f s" % (lufs(st), true_peak_db(st), st.shape[1] / SR))
    # 分段电平（每个镜头 RMS / 峰值）
    for s in TL.SHOTS:
        a, b = int(t_of(s["f0"]) * SR), int(t_of(s["f1"]) * SR)
        seg = st[:, a:b]
        rms = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)
        pk = 20 * np.log10(np.max(np.abs(seg)) + 1e-9)
        line = "shot %d  rms %6.1f dB  peak %6.1f dB |" % (s["id"], rms, pk)
        for k, v in stems.items():
            sv = v[:, a:b]
            r = 20 * np.log10(np.sqrt(np.mean(sv ** 2)) + 1e-9)
            if r > -60:
                line += " %s %.0f" % (k, r)
        print(line)
