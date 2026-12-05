"""由 assets/vo/*.wav 生成 vo_data.py：每句配音的帧长，以及每帧(12fps)的音量包络（对口型用）。
配音换了以后重跑：python3 make_vo.py"""
import os, glob, wave, json
import numpy as np

FPS = 12
here = os.path.dirname(os.path.abspath(__file__))
out = {}
for p in sorted(glob.glob(os.path.join(here, "assets", "vo", "*.wav"))):
    vid = os.path.splitext(os.path.basename(p))[0]
    w = wave.open(p)
    sr, n = w.getframerate(), w.getnframes()
    x = np.frombuffer(w.readframes(n), np.int16).astype(np.float64) / 32768
    hop = sr // FPS
    rms = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2)) if len(x[i:i + hop]) else 0 for i in range(0, n, hop)])
    ref = np.percentile(rms[rms > 0], 90) if np.any(rms > 0) else 1
    env = [round(float(min(1.0, r / ref)), 2) for r in rms]
    out[vid] = {"sec": round(n / sr, 3), "frames": len(env), "env": env}
with open(os.path.join(here, "vo_data.py"), "w", encoding="utf-8") as f:
    f.write('"""自动生成（make_vo.py），不要手改。每句配音：秒数、帧数、每帧音量包络 0..1。"""\nVO_DATA = ')
    f.write(json.dumps(out, ensure_ascii=False))
    f.write("\n")
print("vo_data.py:", ", ".join("%s %.2fs" % (k, v["sec"]) for k, v in out.items()))
