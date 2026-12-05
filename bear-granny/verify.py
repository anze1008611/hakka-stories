"""核对成片：总帧数、时长、响度，以及每个同步点的声画对齐。"""
import json, subprocess, sys
import numpy as np
import timeline as TL

path = sys.argv[1] if len(sys.argv) > 1 else "out/xiong-jia-po.mp4"


def probe():
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                        "stream=codec_type,codec_name,nb_read_frames,r_frame_rate,width,height,duration,sample_rate,channels",
                        "-show_entries", "format=duration", "-of", "json", path], capture_output=True, text=True)
    return json.loads(r.stdout)


def audio():
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "48000", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)


def frames(f0, f1):
    w, h = 480, 270
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "select='between(n\\,%d\\,%d)',scale=%d:%d" % (f0, f1, w, h),
                        "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    return a.reshape(-1, h, w).astype(np.float32)


info = probe()
v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
a = [s for s in info["streams"] if s["codec_type"] == "audio"][0]
nf = int(v["nb_read_frames"])
print("视频: %s %sx%s %s fps, 帧数 %d (期望 %d) %s" % (v["codec_name"], v["width"], v["height"], v["r_frame_rate"], nf, TL.TOTAL_FRAMES, "✓" if nf == TL.TOTAL_FRAMES else "✗"))
print("音频: %s %s Hz %s ch, 时长 %.3fs" % (a["codec_name"], a["sample_rate"], a["channels"], float(a["duration"])))
print("容器时长 %.3fs (期望 %.3fs)" % (float(info["format"]["duration"]), TL.DURATION))

x = audio()
sr = 48000
hop = int(0.002 * sr)
env = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same")[::hop] + 1e-12)
envdb = 20 * np.log10(env)
ok_all = True
print("\n同步点            期望时间   声音起点偏差   画面变化峰值帧(期望)")
for name, f in TL.SYNC.items():
    t = f / TL.FPS
    i0, i1 = int((t - 0.15) / 0.002), int((t + 0.15) / 0.002)
    seg = envdb[i0:i1]
    rise = seg[6:] - seg[:-6]       # 12ms 上升
    k = int(np.argmax(rise))
    t_on = (i0 + k + 3) * 0.002
    da = (t_on - t) * 1000
    fr = frames(f - 4, f + 4)
    diffs = [np.mean(np.abs(fr[i + 1] - fr[i])) for i in range(len(fr) - 1)]
    pk = f - 4 + 1 + int(np.argmax(diffs))
    good = abs(da) <= 25 and abs(pk - f) <= 1
    ok_all &= good
    print("%-14s %8.3fs   %+7.1f ms      帧 %d (%d)   %s" % (name, t, da, pk, f, "✓" if good else "✗"))
s0, s1 = TL.SILENCE_BEFORE_OIL
segx = x[int(s0 / TL.FPS * sr) + 200:int(s1 / TL.FPS * sr) - 50]
print("\n反转前半拍静音 RMS: %.1f dBFS" % (20 * np.log10(np.sqrt(np.mean(segx ** 2)) + 1e-12)))
r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
lines = r.stderr.splitlines()
summ = [l.strip() for l in lines[-14:] if ("I:" in l or "Peak:" in l)]
print("响度:", " | ".join(summ))
print("\n全部同步点对齐 ✓" if ok_all else "\n有同步点未对齐 ✗")
