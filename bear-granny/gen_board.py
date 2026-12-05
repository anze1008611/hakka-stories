"""从 timeline.py 生成分镜表（与画面、音乐同一来源）。"""
import timeline as TL
sec=lambda f: "%05.2f" % (f / TL.FPS)
L=["# 《熊家婆》分镜表", "", "90 BPM · 4/4 · 12 fps（1拍 = 8格，1小节 = 32格）· 共 %d 小节 / %d 帧 / %.2f 秒 · 1920×1080" % (TL.N_BARS, TL.TOTAL_FRAMES, TL.DURATION), "",
   "| 镜头 | 时间 | 小节 | 画面内容 | 字幕（中 / 英） | 音乐与同步点 |", "|---|---|---|---|---|---|"]
inv={v:k for k,v in TL.SYNC.items()}
names={"title_stamp":"片名落下","knock":"第一下敲门","lamp_out":"吹灯","jar_crash":"水缸倒地","oil_pour":"滚油倒下"}
for s in TL.SHOTS:
    subs="<br>".join("%s–%s %s<br>*%s*" % (sec(a), sec(b), cn, en) for a, b, cn, en in TL.SUBS if s["f0"] <= a < s["f1"])
    sy="".join("<br>**同步点：%s** @ %ss（第%d帧）" % (names[k], sec(f), f) for k, f in TL.SYNC.items() if s["f0"] <= f < s["f1"])
    if s["id"] == 7:
        sy += "<br>反转前半拍完全静音：%ss–%ss" % (sec(TL.SILENCE_BEFORE_OIL[0]), sec(TL.SILENCE_BEFORE_OIL[1]))
    L.append("| %d %s | %s–%s | %d–%d | %s | %s | %s%s |" % (s["id"], s["name"], sec(s["f0"]), sec(s["f1"]), s["bar0"] + 1, s["bar1"], s["picture"], subs, s["music"], sy))
open("out/分镜表.md","w").write("\n".join(L)+"\n")
print("\n".join(L))
