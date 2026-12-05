"""熊家婆 —— 唯一时间表（single source of truth）。
画面(film.py)与音乐(audio.py)都只从这里读取时间。所有时间单位：帧(12fps)。
90 BPM、4/4：1拍 = 8帧，1小节 = 32帧。
"""
FPS = 12
BPM = 90
BEAT = 8          # frames per beat
BAR = 32          # frames per bar
W, H = 1920, 1080
SR = 48000        # audio sample rate
SEED = 20261204   # 全片固定随机种子


def F(bar, beat=0.0):
    """bar 从0起；beat 从0起，可为小数。返回帧号（整数）。"""
    return int(round(bar * BAR + beat * BEAT))


def sec(frame):
    return frame / FPS


N_BARS = 26
TOTAL_FRAMES = N_BARS * BAR          # 832 帧
DURATION = TOTAL_FRAMES / FPS        # 69.333 s

# ---------------------------------------------------------------- 镜头
# (id, 起始小节, 结束小节, 小节说明, 画面, 调性/配器)
SHOTS = [
    dict(id=1, bar0=0, bar1=4, name="围龙屋·黄昏",
         picture="远山、东江、围龙屋与半月池。片名纸牌“熊家婆”砸落；阿妈戴凉帽、挎竹篮出门，回头叮嘱两姊妹。",
         music="G徵调式山歌主题：八音盒 + 古筝分解 + 柔和长音；片名落下时木鱼+小锣。"),
    dict(id=2, bar0=4, bar1=7, name="老林·抹黑脸",
         picture="夜色老林，月亮。熊家婆从树后探出，抓锅底灰往脸上抹，脸一下下变黑，套上头帕和大襟衫。",
         music="A羽调式小调：低音拨弦行进 + 竹笛低吟；每抹一下一个“唰”。"),
    dict(id=3, bar0=7, bar1=10, name="敲门",
         picture="屋门特写：红对联、灯笼。黑脸“外婆”咚咚敲门，门缝里伸进毛茸茸的手。",
         music="弦乐低音持续；敲门三声（同步点）；毛手出现时不协和长音。"),
    dict(id=4, bar0=10, bar1=13, name="开门·吹灯",
         picture="屋内油灯暖光。老妹拔开门闩，熊家婆进屋；一口吹灯，画面骤黑。",
         music="门轴吱呀；吹灯一刻全部声音切断（同步点），留下黑暗与余音。"),
    dict(id=5, bar0=13, bar1=16, name="半夜·喀嚓",
         picture="深蓝夜色的床。阿姊睁大眼睛，床尾黑影里一双半垂的眼；“喀嚓”纸字弹出。",
         music="弦乐震音 + 心跳；三声“喀嚓”。"),
    dict(id=6, bar0=16, bar1=19, name="脱身",
         picture="屋外：阿姊解下脚上的绳子绑在水缸上，爬上村口大樟树；熊一拉，水缸“哐当”倒地。",
         music="快速拨弦奔跑；水缸倒地（同步点）。"),
    dict(id=7, bar0=19, bar1=22, name="滚油·反转",
         picture="大樟树下熊张大嘴，树上阿姊端着冒烟的油锅。半拍静音后滚油倒下——“砰！”放射纸背景、震屏，黑灰被烫掉，熊现原形逃走。",
         music="弦乐上行蓄势，反转前半拍完全静音；铜管+定音鼓爆发（同步点）。"),
    dict(id=8, bar0=22, bar1=26, name="天亮·团圆",
         picture="清晨粉色天空下的围龙屋，阿妈回来抱住阿姊。片尾纸牌。",
         music="回到G徵调式主题：八音盒+竹笛，结束在长和弦。"),
]
for s in SHOTS:
    s["f0"], s["f1"] = F(s["bar0"]), F(s["bar1"])

# ---------------------------------------------------------------- 同步点（声画都要有清晰起点）
SYNC = {
    "title_stamp": F(1, 0),     # 片名砸落 + 木鱼/锣
    "knock":       F(8, 0),     # 第一下敲门（随后 8.5拍、9拍 两下）
    "lamp_out":    F(11, 2),    # 吹灯：画面骤黑 + 声音切断
    "jar_crash":   F(18, 0),    # 水缸倒地
    "oil_pour":    F(21, 0),    # 滚油倒下：反转
}
SILENCE_BEFORE_OIL = (F(20, 3.5), F(21, 0))   # 反转前半拍完全静音

# ---------------------------------------------------------------- 事件（画面动作与音效共用）
EVENTS = [
    # shot 1
    (SYNC["title_stamp"], "stamp", {}),
    *[(F(2, b), "step", {"who": "mom"}) for b in (0, 1, 2, 3)],
    (F(3, 0) + 2, "speak", {"who": "mom"}),
    # shot 2
    (F(4, 2), "rustle", {}),
    *[(F(5, b), "swish", {}) for b in (2, 3)],
    *[(F(6, b), "swish", {}) for b in (0, 1)],
    (F(6, 2), "cloth", {}),
    # shot 3
    (F(8, 0), "knock", {}), (F(8, 0.5), "knock", {}), (F(8, 1), "knock", {}),
    (F(9, 1), "creepy", {}),
    # shot 4
    (F(10, 0) + 4, "creak", {}),
    *[(F(10, b), "step", {"who": "bear"}) for b in (2, 3)],
    (SYNC["lamp_out"], "blow", {}),
    # shot 5
    *[(F(b, k), "heart", {}) for b in (13, 14, 15) for k in (0, 0.5, 2, 2.5)],
    (F(13, 2), "crunch", {}), (F(14, 0), "crunch", {}), (F(14, 1), "crunch", {}),
    # shot 6
    (F(16, 1), "rope", {}),
    *[(F(17, b), "step", {"who": "sis"}) for b in (0, 0.5, 1, 1.5)],
    (F(17, 2), "climb", {}),
    (SYNC["jar_crash"], "crash", {}),
    # shot 7
    (SYNC["oil_pour"], "boom", {}),
    (F(21, 2), "roar", {}),
    # shot 8
    *[(F(22, b), "step", {"who": "mom"}) for b in (0, 1, 2)],
    (F(24, 0), "stamp_soft", {}),
]
EVENTS.sort(key=lambda e: e[0])


def events(kind=None, f0=0, f1=10**9):
    return [e for e in EVENTS if (kind is None or e[1] == kind) and f0 <= e[0] < f1]


# ---------------------------------------------------------------- 字幕（中文上、英文下）
SUBS = [
    (F(1, 2), F(3, 0), "东江边的山坳里，住着阿妈和两姊妹。",
     "In a valley by the Dongjiang River lived a mother and her two daughters."),
    (F(3, 0), F(4, 0), "阿妈：“天黑闩好门，谁敲门都莫开！”",
     "Mother: \"Bolt the door at dark. Open it for no one!\""),
    (F(4, 1), F(5, 2), "山后老林里，住着专吃细人仔的熊家婆。",
     "Deep in the woods lived Bear Granny, who ate little children."),
    (F(5, 2), F(7, 0), "她抓起锅底灰，把脸抹得乌漆墨黑。",
     "She smeared pot soot all over her face to pass as Grandma."),
    (F(8, 1), F(9, 1), "“阿姊、老妹，开门喔，外婆来了！”",
     "\"Open up, girls. Grandma's here!\""),
    (F(9, 1), F(10, 0), "阿姊：“伸手进来，给我摸摸？”",
     "Elder sister: \"Put your hand through. Let me feel it.\""),
    (F(10, 0) + 4, F(11, 2), "老妹等不及，拔开了门闩……",
     "Little sister couldn't wait, and slid back the bolt..."),
    (F(11, 3), F(13, 0), "“外婆眼睛不好，见不得光。”",
     "\"Grandma's old eyes can't stand the light.\""),
    (F(13, 0) + 4, F(14, 2), "半夜，床尾传来“喀嚓、喀嚓”……",
     "At midnight, from the foot of the bed: crunch... crunch..."),
    (F(14, 2), F(16, 0), "“外婆，你在吃什么？”“炒豆子。”",
     "\"Grandma, what are you eating?\" \"Roasted beans.\""),
    (F(16, 0) + 4, F(17, 2), "阿姊说要去屎缸，熊家婆把绳子绑在她脚上。",
     "She asked to use the outhouse; the bear tied a rope to her foot."),
    (F(17, 2), F(19, 0), "她把绳子绑上水缸，爬上了村口的大樟树！",
     "She tied it to the water jar and climbed the village camphor tree!"),
    (F(19, 0) + 4, F(20, 3), "“外婆，张大嘴，鸟仔炸好就丢给你！”",
     "\"Open wide, Grandma. I'll toss you fried birds!\""),
    (F(21, 1), F(22, 0), "一锅滚油倒下去，熊家婆现了原形！",
     "Down went the boiling oil, and the bear was unmasked!"),
    (F(22, 1), F(24, 0), "天亮了，阿妈回来，紧紧抱住阿姊。",
     "At dawn, Mother came home and held her daughter tight."),
    (F(24, 0), F(26, 0) - 6, "天暗闩好门，莫信陌生声。",
     "Bolt the door at dark; never trust a stranger's voice."),
]

# 口型：谁在说话（画面据此换嘴型）
TALK = [
    ("mom", F(3, 0) + 2, F(3, 3)),
    ("bear", F(8, 1), F(9, 0)),
    ("sis", F(9, 1) + 2, F(9, 3)),
    ("bear", F(11, 3), F(12, 2)),
    ("sis", F(14, 2), F(15, 0)),
    ("bear", F(15, 0) + 2, F(15, 2)),
    ("sis", F(19, 0) + 4, F(20, 2)),
]


def talking(who, f):
    return any(w == who and a <= f < b for w, a, b in TALK)


def shot_at(f):
    for s in SHOTS:
        if s["f0"] <= f < s["f1"]:
            return s
    return SHOTS[-1]


if __name__ == "__main__":
    print("frames", TOTAL_FRAMES, "duration", DURATION)
    for k, v in SYNC.items():
        print(k, v, round(sec(v), 3))
