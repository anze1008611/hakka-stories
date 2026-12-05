"""逐格渲染：render(f) -> 1920×1080 RGB。所有时间读自 timeline.py。"""
import zlib
import math
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import timeline as TL
from timeline import F, SYNC, SHOTS, SUBS, BEAT, BAR, W, H, SEED
import chars as C
import sets as S
from paper import Piece, place, text_piece, font, FONT_SANS, FONT_BLACK, FONT_SERIF, build, E, R, rot_vec
from chars import sd

CW, CH = S.CW, S.CH
CX0, CY0 = CW / 2, CH / 2
PJ, PO = C.PERSON_JOINTS, C.PERSON_ORDER
BJ, BO = C.BEAR_JOINTS, C.BEAR_ORDER


# ------------------------------------------------------------------ 工具
def h01(*a):
    """确定性伪随机 [0,1)"""
    # 不用内置 hash()：它对字符串每个进程随机加盐，同一格每次渲染会不一样
    x = (SEED * 1000003) ^ zlib.crc32(repr(a).encode()) & 0xFFFFFFFF
    x = (x ^ (x >> 13)) * 0x5bd1e995 & 0xFFFFFFFF
    x ^= x >> 15
    return (x & 0xFFFFFF) / float(0x1000000)


def jit(f, tag, amp=1.5):
    return (round((h01(f, tag, 1) - 0.5) * 2 * amp), round((h01(f, tag, 2) - 0.5) * 2 * amp))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def seg(f, a, b):
    return ease((f - a) / max(1, b - a))


def lin(f, a, b):
    return max(0.0, min(1.0, (f - a) / max(1, b - a)))


def mix(a, b, t):
    return a + (b - a) * t


def step2(f):
    """镜头运动每 2 格走一步"""
    return f - (f % 2)


def root_person(ground, k):
    return ground - 136 * k


def root_bear(ground, k):
    return ground - 142 * k


def blink(f, who):
    off = {"jie": 0, "mei": 17, "mom": 29, "bear": 9}.get(who, 0)
    p = (f + off) % 44
    if p == 0:
        return "half"
    if p == 1:
        return "closed"
    if p == 2:
        return "half"
    return None


def mouth_for(f, who, rest="closed"):
    """按客家话配音的音量换嘴型（timeline.vo_level 已按“一拍两格”取样）。"""
    a = TL.vo_level(who, f)
    if a is None:
        return rest
    if who == "bear":   # 熊：闭着冷笑 → 嚼 → 露牙狞笑；大张嘴留给被烫那一下
        return "smirk" if a < 0.15 else "chew" if a < 0.5 else "grin"
    return "closed" if a < 0.15 else "O" if a < 0.5 else "open"


def walk(phase, amp=20):
    s = math.sin(phase)
    return dict(leg_f=amp * s, leg_b=-amp * s, arm_f=-amp * 0.6 * s, arm_b=amp * 0.6 * s), abs(math.cos(phase)) * 6


# ------------------------------------------------------------------ 缓存的道具与文字纸片
@lru_cache(None)
def title_card():
    w, h = 820, 360
    im = build(w, h, [(R(0, 0, w, h, 40), (120, 70, 46)), (R(16, 16, w - 16, h - 16, 30), (150, 92, 58)),
                      S.stitch_line([(30, 30), (w - 30, 30), (w - 30, h - 30), (30, h - 30), (30, 30)], (240, 210, 160), 2.6, 14, 9)],
               sd("titlecard"), ss=1)
    t = text_piece("熊家婆", 150, (250, 236, 200), (176, 46, 40), sd("titletxt"), path=FONT_SERIF, pad=30)
    im.alpha_composite(t, ((w - t.width) // 2, 34))
    d = ImageDraw.Draw(im)
    d.text((w / 2, 300), "Bear Granny · 河源和平客家民间故事", font=font(FONT_SANS, 34), fill=(250, 232, 196), anchor="mm")
    return Piece(im, (w / 2, h / 2))


@lru_cache(None)
def end_card():
    w, h = 900, 300
    im = build(w, h, [(R(0, 0, w, h, 36), (64, 92, 138)), (R(14, 14, w - 14, h - 14, 28), (80, 112, 160)),
                      S.stitch_line([(28, 28), (w - 28, 28), (w - 28, h - 28), (28, h - 28), (28, 28)], (236, 226, 200), 2.6, 14, 9)],
               sd("endcard"), ss=1)
    t = text_piece("熊家婆", 110, (250, 236, 200), (176, 46, 40), sd("endtxt"), path=FONT_SERIF, pad=26)
    im.alpha_composite(t, ((w - t.width) // 2, 24))
    d = ImageDraw.Draw(im)
    d.text((w / 2, 236), "外婆讲过的故事 · 河源和平客家民间故事", font=font(FONT_SANS, 34), fill=(244, 236, 214), anchor="mm")
    return Piece(im, (w / 2, h / 2))


@lru_cache(None)
def pop(text, size, col, back, seed):
    im = text_piece(text, size, col, back, seed)
    return Piece(im, (im.width / 2, im.height / 2))


@lru_cache(None)
def door():
    return Piece(S.door_piece(), (0, 420))


@lru_cache(None)
def bolt():
    return Piece(S.bolt_piece(), (0, 15))


@lru_cache(None)
def jar():
    return Piece(S.jar_piece(), (110, 220))


@lru_cache(None)
def pot():
    return Piece(S.pot_piece(), (105, 40))


@lru_cache(None)
def quilt():
    return S.quilt_piece()


@lru_cache(None)
def net():
    return S.net_layer()


@lru_cache(None)
def flame(i):
    w, h = 60, 90
    sc = 1.0 + 0.12 * (i - 1)
    return Piece(build(w, h, [(S.S([(30, 4), (46, 50 - 8 * sc), (44, 76), (30, 86), (16, 76), (14, 50 - 8 * sc)]), (250, 170, 60)),
                              (S.S([(30, 30), (38, 58), (30, 80), (22, 58)]), (255, 236, 150))], sd("flame%d" % i), ss=2, fringe=0.5),
                 (30, 86))


@lru_cache(None)
def puff(i):
    rng = np.random.default_rng(sd("puff%d" % i))
    w = h = 120
    blobs = [E(20 + rng.integers(0, 30), 20 + rng.integers(0, 30), 80 + rng.integers(0, 30), 80 + rng.integers(0, 30)) for _ in range(3)]
    im = build(w, h, [(S.G(*blobs), (240, 240, 236))], sd("puffp%d" % i), ss=2)
    return Piece(im, (60, 60))


@lru_cache(None)
def puff_s(i):
    return puff(i).scaled(0.5)


@lru_cache(None)
def shard(i):
    rng = np.random.default_rng(sd("shard%d" % i))
    pts = [(rng.integers(0, 50), rng.integers(0, 50)) for _ in range(4)]
    return Piece(build(60, 60, [(S.P(pts), (122, 74, 46))], sd("shardp%d" % i), ss=2, fringe=0.6), (30, 30))


@lru_cache(None)
def oil_stream():
    w, h = 120, 420
    return Piece(build(w, h, [(S.S([(40, 0), (80, 0), (86, 200), (110, 400), (10, 400), (34, 200)]), (236, 170, 50)),
                              (S.S([(54, 10), (66, 10), (70, 380), (50, 380)]), (255, 226, 120))], sd("oil"), ss=1, fringe=0.6), (60, 0))


@lru_cache(None)
def scarf_fly():
    im = C.bear_scarf()
    bb = im.getbbox()
    im = im.crop(bb)
    return Piece(im, (im.width / 2, im.height / 2))


@lru_cache(None)
def lamp_glow():
    return S.glow_layer(1740, 600, 900, (255, 200, 110), 0.38)


@lru_cache(None)
def dim_head(eyes, mouth):
    p = C.bear(eyes, mouth, 1.0, True, True)["head"]
    a = np.asarray(p.img, np.float32)
    a[..., :3] *= 0.5
    return Piece(Image.fromarray(a.astype(np.uint8), "RGBA"), p.pivot)


@lru_cache(None)
def sub_strip(i):
    _, _, cn, en = SUBS[i]
    fc = font(FONT_SANS, 46)
    try:
        fe = font("/usr/share/fonts/truetype/google-fonts/ofl/sourcesans3/SourceSans3[wght].ttf", 32)
        fe.set_variation_by_name("SemiBold")
    except Exception:
        fe = font(FONT_SANS, 30)
    wc = fc.getbbox(cn)[2]
    we = fe.getbbox(en)[2]
    w = max(wc, we) + 80
    h = 132
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 18, fill=(20, 16, 18, 165))
    d.text((w / 2, 44), cn, font=fc, fill=(255, 248, 232), anchor="mm")
    d.text((w / 2, 100), en, font=fe, fill=(232, 222, 204), anchor="mm")
    return im


def eye_world(state, idx_k, flip, local):
    """头部局部坐标 -> 世界坐标（熊头放大了1.1）"""
    (pos, a), k = state, idx_k
    px, py = 140 * 1.1, 296 * 1.1
    lx, ly = local[0] * 1.1, local[1] * 1.1
    dx = (lx - px) * k
    dy = (ly - py) * k
    if flip:
        dx = -dx
    rx, ry = rot_vec(dx, dy, a)
    return pos[0] + rx, pos[1] + ry


def glow_eyes(img, st, k, flip, half=True):
    d = ImageDraw.Draw(img)
    for loc in ((194, 124), (240, 118)):
        x, y = eye_world(st, k, flip, loc)
        r = 17 * k * 1.1
        d.ellipse([x - r, y - r * 0.55, x + r, y + r * 0.75], fill=(250, 214, 60, 255))
        d.ellipse([x - r * 0.3 + 3 * k, y - r * 0.3, x + r * 0.3 + 3 * k, y + r * 0.6], fill=(30, 18, 12, 255))


# ------------------------------------------------------------------ 帧容器
class Ctx:
    def __init__(self, f, cam):
        self.f = f
        self.cam = cam   # (cx, cy, zoom)
        self.img = None

    def base(self, im, depth=0.6):
        dx = int((self.cam[0] - CX0) * (1 - depth))
        self.img = Image.new("RGBA", (CW, CH), (0, 0, 0, 255))
        place(self.img, im, (0, 0), (dx, 0), 0)

    def layer(self, im, depth=1.0, j=0):
        if im is None:
            return
        dx = int((self.cam[0] - CX0) * (1 - depth))
        jx, jy = jit(self.f, im.size, j) if j else (0, 0)
        place(self.img, im, (0, 0), (dx + jx, jy), 0)

    def put(self, piece, at, deg=0, alpha=1.0, shadow=True, j=1.5, tag="p"):
        jx, jy = jit(self.f, tag, j)
        at = (at[0] + jx, at[1] + jy)
        if shadow:
            place(self.img, piece.sh_big, (piece.pivot[0] + piece.pad_big, piece.pivot[1] + piece.pad_big), (at[0] + 8, at[1] + 11), deg, alpha * 0.85)
            place(self.img, piece.sh_small, (piece.pivot[0] + piece.pad_small, piece.pivot[1] + piece.pad_small), (at[0] + 3, at[1] + 4), deg, alpha)
        place(self.img, piece.img, piece.pivot, at, deg, alpha)

    def rig(self, parts, joints, order, root, ang, k, flip=False, tag="c", extra=None, alpha=1.0):
        jx, jy = jit(self.f, tag, 1.5)
        return C.draw_rig(self.img, parts, joints, order, (root[0] + jx, root[1] + jy), ang, k=k, flip=flip, extra=extra, alpha=alpha)


def pop_at(ctx, f0, text, at, size=120, col=(110, 50, 30), back=(250, 226, 160), seed=1, life=10, deg=0):
    lf = ctx.f - f0
    if 0 <= lf < life:
        p = pop(text, size, col, back, seed)
        s = 1.25 if lf == 0 else (1.08 if lf == 1 else 1.0)
        if s != 1.0:
            p = Piece(p.img.resize((int(p.img.width * s), int(p.img.height * s)), Image.BICUBIC), (p.pivot[0] * s, p.pivot[1] * s))
        ctx.put(p, at, deg, tag="pop" + text)


# ================================================================== 各镜头
def shot1(ctx, f):
    V = S.village(S.PAL_DUSK)
    ctx.base(V["far"], 0.5)
    ctx.layer(V["main"], 0.85)
    G = S.GROUND_V
    # 阿姊、老妹在门口
    wave = math.sin(f * 0.9) * 25 if f >= F(3, 0) else 0
    ctx.rig(C.person("mei", blink(f, "mei") or "open", "smile"), PJ, PO, (930, root_person(G, 0.32)), {"arm_f": 150 + wave if f >= F(3, 0) else 0}, 0.32, tag="mei")
    ctx.rig(C.person("jie", blink(f, "jie") or "open", "smile"), PJ, PO, (1010, root_person(G, 0.36)), {"arm_f": 140 - wave if f >= F(3, 0) else 0}, 0.36, tag="jie")
    # 阿妈：门口 -> 向右走 -> 回头叮嘱
    k = 0.4
    if f < F(2, 0):
        x, flip, ang, bob = 1150, True, {"arm_f": 10}, 0
    elif f < F(3, 0):
        t = (f - F(2, 0)) / BAR
        x = mix(1150, 1560, t)
        ang, bob = walk((f - F(2, 0)) / BEAT * math.pi)
        flip = False
    else:
        x, flip, bob = 1560, True, 0
        ang = {"arm_f": 120 + math.sin(f * 0.7) * 15 if TL.talking("mom", f) else 30}
    ang["arm_b"] = ang.get("arm_b", 0) - 20
    basket = (Piece(basket_img(), (60, 10)))
    ctx.rig(C.person("mom", blink(f, "mom") or "open", mouth_for(f, "mom", "smile")), PJ, PO, (x, root_person(G, k) - bob), ang, k, flip=flip, tag="mom",
            extra=[("basket", basket, "arm_b", (35, 150), 0, "arm_b")])
    ctx.layer(V["fore"], 1.25, j=1)
    # 片名纸牌：从上方砸落，F(1,0) 落定
    t0 = SYNC["title_stamp"]
    if t0 - 5 <= f < F(2, 2) + 8:
        if f < t0:
            y = mix(-300, 420, ((f - (t0 - 5)) / 5) ** 2)
        elif f < F(2, 2):
            y = 420 + (-14 if f == t0 + 1 else 0)
        else:
            y = mix(420, -400, ease((f - F(2, 2)) / 8))
        deg = -3 if f >= t0 else -10
        ctx.put(title_card(), (CX0, y), deg, tag="title")


@lru_cache(None)
def basket_img():
    w, h = 130, 110
    return build(w, h, [(S.S([(6, 30), (124, 30), (110, 104), (20, 104)]), (196, 154, 90)),
                        *[(S.L([(x, 34), (x + 6, 100)], 2), (160, 120, 66), {"rough": False, "shadow": 0}) for x in range(16, 120, 12)],
                        (S.L([(10, 60), (120, 60)], 3), (160, 120, 66), {"rough": False}),
                        (S.L([(20, 34), (40, 4), (90, 4), (110, 34)], 6), (170, 128, 70), {"clip": False}),
                        (E(30, 14, 70, 40), (220, 70, 60), {"clip": False})], sd("basket"), ss=2)


def cam_shot1(f):
    t = lin(step2(f), 0, F(4) - 1)
    z = mix(1.0, 1.07, t)
    shake = 8 if f in (SYNC["title_stamp"], SYNC["title_stamp"] + 1) else 0
    return (CX0 + mix(0, 120, t), CY0 + mix(0, 40, t) + (shake if f % 2 == 0 else -shake), z)


def shot2(ctx, f):
    Fo = S.forest()
    ctx.base(Fo["far"], 0.4)
    ctx.layer(Fo["main"], 0.85)
    k = 0.62
    G = 930
    f0 = F(4)
    soot_steps = [e[0] for e in TL.events("swish")]
    soot = sum(1 for s in soot_steps if f >= s) / len(soot_steps)
    dressed = f >= F(6, 2)
    if f < F(4, 3):
        x = mix(300, 860, seg(f, f0, F(4, 3)))
        ang, bob = walk((f - f0) / BEAT * math.pi, 16)
        body_a = 0
    else:
        x, bob = 860, 0
        ang = {}
        if f < F(5, 2):            # 弯腰去镬底蹭灰
            t = seg(f, F(4, 3), F(5, 0))
            ang = {"arm_f": mix(0, 70, t), "arm_b": mix(0, 30, t)}
            body_a = mix(0, -14, t)
            if f >= F(5, 0):
                ang["arm_f"] = 70 + 8 * math.sin(f * 1.6)
        elif f < F(6, 2):          # 往脸上抹
            hits = [s for s in soot_steps if s <= f]
            last = hits[-1] if hits else F(5, 2)
            ph = f - last
            ang = {"arm_f": 150 + (15 if ph < 2 else -5), "arm_b": 20}
            body_a = 4
        else:
            ang = {"arm_f": 20 + 10 * math.sin(f), "arm_b": -10}
            body_a = 0
    ang["body"] = body_a if f >= F(4, 3) else 0
    eyes = "squint" if (F(5, 2) <= f < F(6, 2) and any(0 <= f - s < 3 for s in soot_steps)) else (blink(f, "bear") or "half")
    mouth = "grin" if f >= F(6, 2) else "smirk"
    ctx.rig(C.bear(eyes, mouth, soot, dressed, dressed), BJ, BO, (x, root_bear(G, k) - bob), ang, k, tag="bear")
    # 换装瞬间的纸屑
    if F(6, 2) <= f < F(6, 2) + 8:
        lf = f - F(6, 2)
        for i in range(6):
            a = i / 6 * 2 * math.pi
            ctx.put(puff(i % 3), (x + 40 + math.cos(a) * (60 + lf * 22), 560 + math.sin(a) * (60 + lf * 18)), lf * 20, alpha=max(0, 1 - lf / 8), shadow=False, tag="puff%d" % i)
    ctx.layer(Fo["fore"], 1.3, j=1)


def cam_shot2(f):
    t = seg(step2(f), F(4, 3), F(6, 0))
    return (mix(CX0, 1000, t), mix(CY0, 520, t), mix(1.0, 1.32, t))


def door_state(f):
    """门的开合：0 关，1 开"""
    return seg(f, F(10, 0) + 8, F(10, 1) + 4)


def cut_scene(ctx, f):
    Cu = S.cutaway()
    ctx.base(Cu["far"], 0.7)
    ctx.layer(lamp_glow() if f < SYNC["lamp_out"] else None, 0.9)
    ctx.layer(Cu["main"], 0.9)
    G = 930
    dx = int((ctx.cam[0] - CX0) * (1 - 0.9))
    # 油灯火苗
    if f < SYNC["lamp_out"]:
        fl = flame(int(h01(f, "fl") * 3))
        lean = 0
        if F(11, 1) <= f < SYNC["lamp_out"]:
            lean = -25 * seg(f, F(11, 1), SYNC["lamp_out"])
        ctx.put(fl, (1740 + dx, 596), lean, shadow=False, j=0.5, tag="flame")
    # 门
    o = door_state(f)
    dp = door()
    wscale = max(0.12, 1 - o * 0.88)
    di = dp.img.resize((max(4, int(dp.img.width * wscale)), dp.img.height), Image.BICUBIC)
    knock = any(0 <= f - e[0] < 2 for e in TL.events("knock"))
    # 第一下敲门是同步点：门震得最狠，后两下轻一些，画面变化峰值才落在第 256 帧
    amp = 18 if 0 <= f - SYNC["knock"] < 2 else 3
    shake = (amp if f % 2 == 0 else -amp) if knock else 0
    ctx.put(Piece(di, (0, 420)), (S.DOOR_X - 75 + dx + shake, 930), 0, tag="door", j=0.5)
    # 门闩：老妹拔开
    bx = S.DOOR_X + 20 + dx + int(70 * seg(f, F(10, 0), F(10, 0) + 8))
    if o < 0.5:
        ctx.put(bolt(), (bx, 720), 0, tag="bolt", j=0.5)
    return G, dx


def shot3(ctx, f):
    G, dx = cut_scene(ctx, f)
    k = 0.52
    f0 = F(7)
    # 熊家婆走到门口
    if f < F(7, 3):
        x = mix(160, 700, seg(f, f0, F(7, 3)))
        ang, bob = walk((f - f0) / BEAT * math.pi, 16)
    else:
        x, bob = 700, 0
        ang = {"arm_f": 85}
        kn = [e[0] for e in TL.events("knock")]
        if any(0 <= f - s < 2 for s in kn):
            ang["arm_f"] = 100
        if f >= F(9, 1):           # 伸毛手进门缝
            t = seg(f, F(9, 1), F(9, 2))
            ang["arm_f"] = mix(85, 92, t)
            x = mix(700, 800, t)
    st = ctx.rig(C.bear(blink(f, "bear") or "half", mouth_for(f, "bear", "smirk"), 1.0, True, True), BJ, BO, (x, root_bear(G, k) - bob), ang, k, tag="bear")
    # 屋内两姊妹
    scared = f >= SYNC["knock"]
    jie_eyes = "open" if not scared else "open"
    worried = "worried" if scared else "normal"
    ctx.rig(C.person("mei", blink(f, "mei") or "open", "smile" if scared else "closed", "up" if scared else "normal"), PJ, PO,
            (1260, root_person(G, 0.42)), {"arm_f": 30 if scared else 0}, 0.42, flip=True, tag="mei")
    ctx.rig(C.person("jie", blink(f, "jie") or "open", mouth_for(f, "sis", "closed"), worried, scared and f >= F(9, 1)), PJ, PO,
            (1440, root_person(G, 0.48)), {"arm_f": 40 if f >= F(9, 2) else 0, "arm_b": -10}, 0.48, flip=True, tag="jie")
    for i, e in enumerate(TL.events("knock")):
        pop_at(ctx, e[0], "咚", ((930, 1010, 1070)[i] + dx, (430, 330, 250)[i]), size=(150, 84, 70)[i], seed=11 + i, life=14 - i * 2, deg=8 - i * 8)


def cam_shot3(f):
    return (1000, CY0 + 20, 1.06)


def shot4(ctx, f):
    G, dx = cut_scene(ctx, f)
    o = door_state(f)
    k = 0.52
    # 老妹去开门（拔门闩）
    if f < F(10, 0):
        mx = 1260
        mang = {"arm_f": 30}
    else:
        mx = mix(1260, 1120, seg(f, F(10, 0) - 4, F(10, 0) + 2))
        mang = {"arm_f": 110 if f < F(10, 1) + 4 else 40}
    # 熊家婆进屋：走向油灯
    if f < F(10, 2):
        bx, bang, bob = 700, {"arm_f": 85}, 0
    else:
        t = seg(f, F(10, 2), F(11, 0))
        bx = mix(700, 1510, t)
        bang, bob = walk((f - F(10, 2)) / BEAT * math.pi, 14) if f < F(11, 0) else ({}, 0)
    body_a = 0
    mouth = mouth_for(f, "bear", "grin")
    if F(11, 1) <= f < SYNC["lamp_out"] + 2:
        body_a = -10 * seg(f, F(11, 1), F(11, 1) + 4)
        mouth = "O"
    bang["body"] = body_a
    st = ctx.rig(C.bear(blink(f, "bear") or "half", mouth, 1.0, True, True), BJ, BO, (bx, root_bear(G, k) - bob), bang, k, tag="bear")
    ctx.rig(C.person("mei", blink(f, "mei") or "open", "smile", "up"), PJ, PO, (mx, root_person(G, 0.42)), mang, 0.42, flip=f < F(10, 2), tag="mei")
    jx = mix(1440, 1880, seg(f, F(10, 3), F(11, 1)))
    ctx.rig(C.person("jie", blink(f, "jie") or "open", "O" if F(10, 3) <= f < F(11, 1) else "closed", "worried", True), PJ, PO,
            (jx, root_person(G, 0.48)), {"arm_f": 60, "arm_b": 30}, 0.48, flip=True, tag="jie")
    if f >= SYNC["lamp_out"]:
        ctx.dark = (0.16, 0.18, 0.3)
        ctx.eyes = (st["head"], k, False)


def cam_shot4(f):
    t = seg(step2(f), F(10, 2), F(11, 0))
    return (mix(1160, 1380, t), CY0 + 10, mix(1.08, 1.14, t))


def shot5(ctx, f):
    B = S.bedroom()
    ctx.base(B["far"], 0.6)
    ctx.layer(B["main"], 0.9)
    dx = int((ctx.cam[0] - CX0) * 0.1)
    # 阿姊躺在枕头上（头侧放），被子盖住身体
    hb = 1 if any(0 <= f - e[0] < 1 for e in TL.events("heart")) else 0
    head = C._big_head("jie", blink(f, "jie") or "open", mouth_for(f, "sis", "closed"), "worried", f >= TL.events("crunch")[0][0])
    hp = head.scaled(0.62)
    ctx.put(hp, (440 + dx, 556 - hb * 2), 90, tag="jiehead", j=2.0 if f >= TL.events("crunch")[0][0] else 1.0)
    # 床尾：熊家婆只露出黑影的头
    crunch = [e[0] for e in TL.events("crunch")]
    chewing = any(0 <= f - c < 4 for c in crunch)
    mouth = mouth_for(f, "bear", ("chew" if f % 2 else "grin") if chewing else "smirk")
    bp = dim_head("half", mouth)
    bpk = bp.scaled(0.62)
    bpos = (1640 + dx, 590 + (2 if chewing and f % 2 else 0))
    ctx.put(bpk, bpos, 6, tag="bearhead")
    ctx.eyes = ((bpos, 6), 0.62, False)
    # 被子
    ctx.put(Piece(quilt(), (0, 0)), (300 + dx, 548), 0, tag="quilt", j=0.8)
    ctx.layer(net(), 1.0)
    for i, c in enumerate(crunch):
        pop_at(ctx, c, "喀嚓", (1440 + dx - i * 40, 380 + i * 50), size=96, col=(70, 40, 90), back=(236, 226, 250), seed=31 + i, life=12, deg=-6 + i * 6)


def cam_shot5(f):
    t = seg(step2(f), F(13), F(16) - 1)
    return (mix(CX0, 900, t), mix(CY0, 560, t), mix(1.0, 1.12, t))


def yard_base(ctx):
    Y = S.yard()
    ctx.base(Y["far"], 0.4)
    ctx.layer(Y["main"], 1.0)
    ctx.layer(Y["canopy"], 1.0)
    return Y


def shot6(ctx, f):
    Y = yard_base(ctx)
    G = 930
    k = 0.42
    door_pt = (450, 900)
    jar_x = 800
    # 阿姊动作
    climb = False
    if f < F(16, 2):
        sx, flip, ang, bob = 640, True, {"arm_f": 60 if f >= F(16, 1) else 10, "arm_b": 40 if f >= F(16, 1) else 0, "body": -12 if f >= F(16, 1) else 0}, 0
    elif f < F(17, 0):
        t = seg(f, F(16, 2), F(17, 0))
        sx = mix(640, 760, t)
        flip, bob = False, 0
        ang = {"arm_f": 70, "arm_b": 50, "body": -10}
    elif f < F(17, 2):
        t = seg(f, F(17, 0), F(17, 2))
        sx = mix(760, 1470, t)
        flip = False
        ang, bob = walk((f - F(17, 0)) / (BEAT / 2) * math.pi, 30)
    else:
        climb = True
        t = seg(f, F(17, 2), F(18, 0))
        sx = 1470
        flip = False
        ang = {"arm_f": 170 + 15 * math.sin(f * 1.5), "arm_b": 160 - 15 * math.sin(f * 1.5), "leg_f": 30 * math.sin(f * 1.5), "leg_b": -30 * math.sin(f * 1.5)}
        bob = t * 380
    sy = root_person(G, k) - bob
    if f >= F(18, 0):
        sx, sy = 1830, 392
        ang = {"leg_f": 70, "leg_b": 60, "arm_f": 20, "arm_b": -20}
    # 绳子：先在脚上，F(17,0) 起改绑在水缸上
    foot = (sx + 10, G - 8)
    rope_end = foot if f < F(16, 2) + 4 else (jar_x, 820)
    tension = f >= F(18, 0) - 2
    # 水缸：F(18,0) 被拉倒
    tip = seg(f, F(18, 0) - 2, F(18, 0))
    ctx_rope(ctx, door_pt, rope_end, taut=tension)
    jar_deg = 90 * tip
    ctx.put(jar(), (jar_x - 60 * tip, 930), jar_deg, tag="jar")
    ctx.rig(C.person("jie", blink(f, "jie") or "open", "O" if f >= F(18, 0) else "closed", "worried", True), PJ, PO, (sx, sy), ang, k, flip=flip, tag="jie")
    if f >= F(18, 0):
        lf = f - F(18, 0)
        for i in range(7):
            a = -math.pi * (0.1 + 0.8 * i / 6)
            ctx.put(shard(i % 4), (jar_x - 80 + math.cos(a) * lf * 26, 880 + math.sin(a) * lf * 30 + lf * lf * 2.4), lf * 30 + i * 40, shadow=False, tag="sh%d" % i)
    pop_at(ctx, SYNC["jar_crash"], "哐当", (jar_x - 40, 640), size=130, col=(120, 60, 30), back=(250, 226, 160), seed=41, life=16, deg=-8)
    # 熊冲出门
    if f >= F(18, 1):
        bx = mix(380, 1000, seg(f, F(18, 1), F(19, 0)))
        bang, bob2 = walk((f - F(18, 1)) / 4 * math.pi, 26)
        ctx.rig(C.bear("half", "grin", 1.0, True, True), BJ, BO, (bx, root_bear(G, 0.5) - bob2), bang, 0.5, tag="bear")
    ctx.layer(Y["fore"], 1.25, j=1)


def ctx_rope(ctx, a, b, taut=False):
    d = ImageDraw.Draw(ctx.img)
    pts = []
    sag = 0 if taut else 60
    for i in range(21):
        t = i / 20
        x = a[0] + (b[0] - a[0]) * t
        y = a[1] + (b[1] - a[1]) * t + sag * math.sin(math.pi * t)
        pts.append((x, y))
    d.line([(x + 2, y + 4) for x, y in pts], fill=(20, 16, 14, 90), width=7)
    d.line(pts, fill=(196, 168, 112, 255), width=6)
    d.line(pts, fill=(160, 130, 82, 255), width=2)


def cam_shot6(f):
    t = seg(step2(f), F(17, 0), F(18, 0))
    z = 1.0
    sh = (10 if f % 2 == 0 else -10) if 0 <= f - SYNC["jar_crash"] < 3 else 0
    return (mix(900, 1250, t) + sh, mix(CY0, 700, t), mix(1.0, 1.08, t))


def shot7(ctx, f):
    t0 = SYNC["oil_pour"]
    burst = t0 <= f < t0 + 16
    if burst:
        Y = S.yard()
        ctx.img = Image.new("RGBA", (CW, CH), (0, 0, 0, 255))
        ctx.layer(S.burst_layer(1500, 640), 1.0)
        ctx.layer(Y["canopy"], 1.0)
    else:
        Y = yard_base(ctx)
    G = 930
    # 树上的阿姊 + 油锅
    pour = seg(f, F(20, 2), F(20, 3)) * 0.25 + (0.75 if f >= t0 else 0)
    sang = {"leg_f": 70, "leg_b": 60, "arm_f": 80 - 30 * pour, "arm_b": 70 - 30 * pour}
    if f >= t0 + 12:
        sang = {"leg_f": 70 + 10 * math.sin(f), "leg_b": 60, "arm_f": 165 + 10 * math.sin(f * 1.3), "arm_b": 160}
    smouth = mouth_for(f, "sis", "smile" if f >= t0 + 12 else "closed")
    extra = None if f >= t0 + 12 else [("pot", pot(), "arm_f", (35, 160), -100 * pour - 80, "arm_f")]
    sst = ctx.rig(C.person("jie", blink(f, "jie") or "open", smouth, "up" if f >= t0 + 12 else "normal"), PJ, PO, (1830, 392), sang, 0.42, flip=True, tag="jie", extra=extra)
    # 热气
    if f < t0:
        for i in range(3):
            ph = ((f + i * 7) % 20) / 20
            ctx.put(puff_s(i), (1700 + i * 24 + math.sin(ph * 6 + i) * 10, 330 - ph * 150), 0, alpha=0.5 * (1 - ph), shadow=False, tag="st%d" % i, j=0.5)
    # 熊在树下仰头张嘴
    k = 0.6
    if f < t0:
        clean = False
        bx = 1520
        bang = {"arm_f": 30 + 6 * math.sin(f * 0.8), "arm_b": -10, "body": 8}
        bmouth = mouth_for(f, "bear", "open" if f >= F(20, 0) else "grin")
        beyes = "half" if f < F(20, 0) else "squint"
        bflip = False
    elif f < t0 + 16:
        clean = True
        bx = 1520 + ((6 if f % 2 == 0 else -6) if f < t0 + 6 else 0)
        bang = {"arm_f": 160, "arm_b": 150, "body": 10}
        bmouth, beyes, bflip = "open", "wide", False
    else:
        clean = True
        bx = mix(1460, 500, seg(f, t0 + 16, F(22)))
        bang, _ = walk((f - t0) / 3 * math.pi, 30)
        bang["arm_f"] = 160
        bmouth, beyes, bflip = "open", "wide", True
    st = ctx.rig(C.bear(beyes, bmouth, 0.0 if clean else 1.0, not clean, not clean), BJ, BO, (bx, root_bear(G, k)),
                 dict(bang, head=bang.get("head", 0) + (28 if not bflip else 0)), k, flip=bflip, tag="bear")
    if f >= t0 + 16:
        for i in range(2):
            ph = ((f + i * 5) % 10) / 10
            ctx.put(puff(i), (bx + 60 + i * 40, 360 - ph * 120), 0, alpha=0.8 * (1 - ph), shadow=False, tag="bst%d" % i)
    # 滚油倒下
    if t0 <= f < t0 + 6 and "pot" in sst:
        a = sst["pot"][0]
        b = eye_world(st["head"], k, bflip, (300, 205))
        d = ImageDraw.Draw(ctx.img)
        pts = [(a[0] - 60, a[1] + 10), ((a[0] + b[0]) / 2 - 20, (a[1] + b[1]) / 2 - 30), b]
        d.line(pts, fill=(214, 140, 40, 255), width=46, joint="curve")
        d.line(pts, fill=(250, 200, 80, 255), width=26, joint="curve")
        d.line(pts, fill=(255, 238, 160, 255), width=8, joint="curve")
        for i in range(5):
            x = b[0] + (h01(f, i, "dr") - 0.5) * 160
            y = b[1] - 20 + h01(f, i, "dy") * 80
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=(250, 200, 80, 255))
    # 头帕飞走
    if t0 <= f < t0 + 20:
        lf = f - t0
        ctx.put(scarf_fly().scaled(0.6), (1560 - lf * 34, 520 - lf * 36 + lf * lf * 0.8), lf * 24, tag="scarf")
    pop_at(ctx, t0, "砰！", (1240, 330), size=200, col=(190, 30, 30), back=(255, 236, 120), seed=51, life=18, deg=-10)
    if not burst:
        ctx.layer(Y["fore"], 1.25, j=1)


def cam_shot7(f):
    t0 = SYNC["oil_pour"]
    sh = 0
    if 0 <= f - t0 < 8:
        sh = int((14 - (f - t0) * 1.6) * (1 if f % 2 == 0 else -1))
    if f < t0:
        t = seg(step2(f), F(19), F(20, 3))
        return (mix(1660, 1640, t), mix(540, 560, t), mix(1.16, 1.24, t))
    if f < t0 + 16:
        return (1620 + sh, 560 + sh // 2, 1.2)
    t = seg(step2(f), t0 + 16, F(22))
    return (mix(1600, 1300, t), 580, mix(1.3, 1.15, t))


def shot8(ctx, f):
    V = S.village(S.PAL_DAWN)
    ctx.base(V["far"], 0.5)
    ctx.layer(V["main"], 0.85)
    G = S.GROUND_V
    f0 = F(22)
    hug = f >= F(23, 0)
    if f < F(22, 3):
        mx = mix(1760, 1260, seg(f, f0, F(22, 3)))
        mang, bob = walk((f - f0) / BEAT * math.pi, 18)
        mflip = True
    else:
        mx, bob, mflip = 1260, 0, True
        mang = {"arm_f": 70, "arm_b": 60} if hug else {"arm_f": 40}
    if f < F(22, 2):
        jx, jang, jb = 1020, {"arm_f": 0}, 0
    elif f < F(23, 0):
        jx = mix(1020, 1150, seg(f, F(22, 2), F(23, 0)))
        jang, jb = walk((f - F(22, 2)) / 4 * math.pi, 26)
    else:
        jx, jang, jb = 1150, {"arm_f": 130, "arm_b": 120}, 0
    ctx.rig(C.person("mom", "closed" if hug else (blink(f, "mom") or "open"), "smile", "worried" if not hug else "normal"), PJ, PO, (mx, root_person(G, 0.42) - bob), mang, 0.42, flip=mflip, tag="mom",
            extra=[("basket", Piece(basket_img(), (60, 10)), "arm_b", (35, 150), 0, "arm_b")] if not hug else None)
    ctx.rig(C.person("jie", "closed" if hug else (blink(f, "jie") or "open"), "smile"), PJ, PO, (jx, root_person(G, 0.38) - jb), jang, 0.38, tag="jie")
    ctx.layer(V["fore"], 1.25, j=1)
    t0 = [e[0] for e in TL.events("stamp_soft")][0]
    if f >= t0 - 4:
        y = mix(-260, 330, ease((f - (t0 - 4)) / 4)) if f < t0 else 330
        ctx.put(end_card(), (CX0 + int((ctx.cam[0] - CX0)), y), -2, tag="end")


def cam_shot8(f):
    t = seg(step2(f), F(22), F(24))
    return (mix(CX0, 1180, t), mix(CY0, 600, t), mix(1.0, 1.12, t))


SHOT_FN = {1: (shot1, cam_shot1), 2: (shot2, cam_shot2), 3: (shot3, cam_shot3), 4: (shot4, cam_shot4),
           5: (shot5, cam_shot5), 6: (shot6, cam_shot6), 7: (shot7, cam_shot7), 8: (shot8, cam_shot8)}


# ------------------------------------------------------------------ 合成
def render(f):
    sh = TL.shot_at(f)
    fn, camfn = SHOT_FN[sh["id"]]
    cx, cy, z = camfn(f)
    ctx = Ctx(f, (cx, cy, z))
    ctx.dark = None
    ctx.eyes = None
    fn(ctx, f)
    if ctx.dark is not None:
        a = np.asarray(ctx.img, np.float32)
        a[..., :3] *= np.array(ctx.dark, np.float32)
        ctx.img = Image.fromarray(a.astype(np.uint8), "RGBA")
    if ctx.eyes is not None:
        glow_eyes(ctx.img, ctx.eyes[0], ctx.eyes[1], ctx.eyes[2])
    # 镜头：裁切 + 缩放
    vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), CW - vw)
    y0 = min(max(cy - vh / 2, 0), CH - vh)
    out = ctx.img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + vh)).convert("RGB")
    # 定格闪烁：轻微明暗
    fl = 1.0 + (h01(f, "flick") - 0.5) * 0.03
    if 0 <= f - SYNC["title_stamp"] < 1 or 0 <= f - SYNC["oil_pour"] < 1:
        fl *= 1.12
    out = out.point(lambda v: min(255, int(v * fl)))
    # 暗角
    out = Image.composite(out, Image.new("RGB", (W, H), (0, 0, 0)), vignette())
    # 字幕
    for i, (a, b, cn, en) in enumerate(SUBS):
        if a <= f < b:
            strip = sub_strip(i)
            x = (W - strip.width) // 2
            y = H - strip.height - 46
            o = out.convert("RGBA")
            o.alpha_composite(strip, (x, y))
            out = o.convert("RGB")
    # 结尾淡出
    if f >= TL.TOTAL_FRAMES - 10:
        k = (TL.TOTAL_FRAMES - f) / 10
        out = out.point(lambda v: int(v * k))
    return out


@lru_cache(None)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    m = np.clip(1.0 - 0.28 * np.clip(d - 0.55, 0, 1) ** 1.5, 0, 1)
    return Image.fromarray((m * 255).astype(np.uint8))


if __name__ == "__main__":
    import sys, time
    fr = [int(x) for x in sys.argv[1:]] or [40]
    for f in fr:
        t = time.time()
        render(f).save("out/key_%04d.png" % f)
        print(f, round(time.time() - t, 2), flush=True)
