"""角色：每个角色只剪一套关节纸片，全片共用。"""
import math
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from paper import (build, E, P, S, R, L, G, Piece, place, rot_vec, drop_shadow, fbm,
                   value_noise, tex_patch)
from timeline import SEED

SKIN = (243, 204, 172)
SKIN_D = (226, 172, 140)
BLUSH = (236, 134, 128)
HAIR = (40, 32, 36)
HAIR_HI = (98, 86, 100)
WHITE = (250, 246, 236)
INK = (38, 28, 30)
RED = (196, 52, 46)
CREAM = (238, 222, 190)


def stack(w, h, items, shadow=0.35):
    """把若干已剪好的纸片(img, (x,y))叠起来，上层在下层投小阴影（只落在下层上）。"""
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for img, (x, y) in items:
        if out.getbbox() is not None and shadow > 0:
            a = Image.new("L", (w, h), 0)
            a.paste(img.getchannel("A"), (int(x) + 2, int(y) + 3))
            a = a.filter(ImageFilter.GaussianBlur(2.2))
            base_a = np.asarray(out.getchannel("A"), np.float32) / 255
            sa = np.asarray(a, np.float32) / 255 * shadow * base_a
            arr = np.asarray(out, np.float32)
            arr[..., :3] *= (1 - sa[..., None])
            out = Image.fromarray(arr.astype(np.uint8), "RGBA")
        out.alpha_composite(img, (int(x), int(y)))
    return out


def sd(name):
    """每个纸片固定的随机种子 → 每个镜头毛边都一样。"""
    return (SEED + sum(ord(c) * (i + 1) * 131 for i, c in enumerate(name))) % (2 ** 31)


# ============================================================== 人物
GIRL = dict(name="jie", shirt=(56, 92, 150), shirt_d=(40, 68, 118), trim=CREAM, piping=RED,
            pants=(46, 44, 52), shoe=(36, 34, 40), hair="braids", ribbon=RED, eye_big=1.0)
LITTLE = dict(name="mei", shirt=(214, 96, 92), shirt_d=(180, 70, 70), trim=(246, 214, 120), piping=(60, 110, 80),
              pants=(70, 66, 96), shoe=(150, 40, 40), hair="buns", ribbon=(240, 190, 60), eye_big=1.12)
MOM = dict(name="mom", shirt=(44, 64, 110), shirt_d=(30, 46, 84), trim=(220, 210, 186), piping=(170, 60, 50),
           pants=(40, 38, 44), shoe=(36, 34, 40), hair="bun", ribbon=(170, 60, 50), eye_big=0.92, hat=True,
           apron=True)


def _eye(kind, cx, cy, big, iris=(70, 44, 36), lid=SKIN, wide=False):
    """返回 [(shape,color,opts)] 列表（作为面部之上的子层）"""
    ew, eh = 15 * big, 17 * big
    if wide:
        ew, eh = 17 * big, 20 * big
    out = []
    if kind == "closed":
        out.append((L([(cx - ew, cy + 2), (cx, cy + 7), (cx + ew, cy + 2)], 4.5), INK, {"rough": False}))
        out.append((L([(cx + ew - 1, cy + 2), (cx + ew + 6, cy - 3)], 2.5), INK, {"rough": False}))
        return out
    out.append((E(cx - ew, cy - eh, cx + ew, cy + eh), WHITE, {"edge": 0.6}))
    ir = (8 if wide else 10.5) * big
    out.append((E(cx - ir + 1, cy - ir * 1.15 + 2, cx + ir + 1, cy + ir * 1.15 + 2), iris, {"edge": 0.5}))
    pr = ir * 0.55
    out.append((E(cx - pr + 1, cy - pr + 3, cx + pr + 1, cy + pr + 3), (24, 16, 16), {"rough": False, "shadow": 0}))
    out.append((E(cx - 3 + 5 * big, cy - 7 * big, cx + 3 + 5 * big, cy - 1 * big), (255, 255, 255), {"rough": False, "shadow": 0}))
    out.append((E(cx - 6 * big, cy + 4 * big, cx - 3 * big, cy + 7 * big), (255, 255, 255), {"rough": False, "shadow": 0}))
    if kind == "half":
        out.append((S([(cx - ew - 2, cy + 1), (cx - ew, cy - eh * 0.7), (cx, cy - eh - 3), (cx + ew, cy - eh * 0.7), (cx + ew + 2, cy - 1)]), lid, {"edge": 0.5}))
        out.append((L([(cx - ew - 1, cy), (cx + ew + 2, cy - 2)], 4), INK, {"rough": False}))
    else:
        out.append((L([(cx - ew - 1, cy - eh * 0.35), (cx - ew * 0.3, cy - eh - 1), (cx + ew * 0.6, cy - eh), (cx + ew + 2, cy - eh * 0.45)], 4.2), INK, {"rough": False}))
        out.append((L([(cx + ew, cy - eh * 0.5), (cx + ew + 7, cy - eh * 0.9)], 2.4), INK, {"rough": False}))
        out.append((L([(cx + ew - 4, cy - eh * 0.85), (cx + ew + 3, cy - eh - 6)], 2.2), INK, {"rough": False}))
    return out


def _mouth(kind, cx, cy):
    if kind == "smile":
        return [(L([(cx - 13, cy - 3), (cx, cy + 6), (cx + 13, cy - 3)], 3.6), (150, 54, 54), {"rough": False})]
    if kind == "open":
        return [(S([(cx - 12, cy - 4), (cx, cy - 6), (cx + 12, cy - 4), (cx + 9, cy + 9), (cx, cy + 13), (cx - 9, cy + 9)]), (130, 40, 44), {"edge": 0.4}),
                (E(cx - 7, cy + 3, cx + 7, cy + 12), (226, 120, 122), {"rough": False, "shadow": 0})]
    if kind == "O":
        return [(E(cx - 7, cy - 6, cx + 7, cy + 9), (120, 36, 40), {"edge": 0.4}),
                (E(cx - 4, cy + 2, cx + 4, cy + 8), (220, 110, 112), {"rough": False, "shadow": 0})]
    return [(L([(cx - 9, cy), (cx, cy + 3), (cx + 9, cy)], 3.4), (150, 54, 54), {"rough": False})]


HW, HH = 250, 270   # 人头画布


@lru_cache(None)
def _head_layers(st_name):
    st = {"jie": GIRL, "mei": LITTLE, "mom": MOM}[st_name]
    n = st["name"]
    face_pts = [(122, 56), (168, 64), (194, 104), (192, 150), (172, 190), (124, 212), (76, 192), (52, 150), (50, 106), (76, 64)]
    # 后发
    if st["hair"] == "braids":
        back = build(HW, HH, [
            (G(S([(124, 26), (190, 42), (216, 100), (210, 170), (190, 178), (186, 120), (60, 120), (56, 178), (36, 170), (30, 100), (58, 42)]),
               L([(204, 150), (214, 200), (208, 244)], 24), L([(42, 150), (36, 200), (40, 244)], 24)), HAIR),
            (L([(200, 160), (212, 196)], 3), HAIR_HI, {"rough": False, "shadow": 0}),
            (L([(44, 160), (36, 196)], 3), HAIR_HI, {"rough": False, "shadow": 0}),
            (G(E(196, 214, 222, 232), E(26, 214, 52, 232)), st["ribbon"], {"edge": 0.6}),
        ], sd(n + "hairback"))
    elif st["hair"] == "buns":
        back = build(HW, HH, [
            (G(S([(124, 30), (190, 46), (214, 100), (206, 160), (186, 166), (184, 120), (62, 120), (60, 166), (40, 160), (32, 100), (58, 46)]),
               E(26, 4, 96, 70), E(152, 4, 222, 70)), HAIR),
            (L([(40, 30), (60, 18), (80, 24)], 4), HAIR_HI, {"rough": False, "shadow": 0}),
            (L([(168, 24), (190, 18), (208, 30)], 4), HAIR_HI, {"rough": False, "shadow": 0}),
            (G(S([(70, 58), (96, 50), (104, 70), (84, 80)]), S([(152, 58), (178, 50), (186, 70), (164, 80)])), st["ribbon"], {"edge": 0.6}),
        ], sd(n + "hairback"))
    else:  # bun（阿妈，发髻在后脑）
        back = build(HW, HH, [
            (G(S([(124, 28), (190, 44), (214, 100), (206, 150), (186, 150), (184, 120), (62, 120), (60, 150), (40, 150), (32, 100), (58, 44)]),
               E(176, 60, 240, 124)), HAIR),
            (L([(190, 74), (222, 80), (230, 104)], 4), HAIR_HI, {"rough": False, "shadow": 0}),
            (L([(170, 70), (244, 100)], 5), (210, 190, 120), {"rough": False}),
        ], sd(n + "hairback"))
    neck = build(HW, HH, [(R(106, 190, 142, 228, 12), SKIN_D)], sd(n + "neck"), fringe=1.0)
    face = build(HW, HH, [
        (S(face_pts), SKIN),
        (E(70, 160, 100, 176), BLUSH, {"alpha": 0.55, "shadow": 0, "rough": False}),
        (E(150, 160, 180, 176), BLUSH, {"alpha": 0.55, "shadow": 0, "rough": False}),
        (S([(124, 150), (130, 164), (122, 168), (116, 164)]), SKIN_D, {"edge": 0.4, "shadow": 0.2}),
        (E(184, 112, 206, 150), SKIN, {"clip": False}),  # 耳朵
    ], sd(n + "face"))
    if st["hair"] == "bun":
        bang_pts = [(54, 104), (66, 62), (100, 42), (152, 40), (186, 62), (196, 104), (178, 80), (150, 70), (124, 64), (98, 70), (70, 84)]
    else:
        bang_pts = [(52, 102), (60, 60), (96, 38), (152, 38), (186, 60), (196, 104), (180, 92), (162, 100), (144, 88), (124, 102), (104, 90), (84, 102), (66, 92)]
    bangs = build(HW, HH, [
        (S(bang_pts), HAIR),
        (L([(84, 54), (110, 46), (140, 46)], 4), HAIR_HI, {"rough": False, "shadow": 0}),
        (L([(150, 50), (176, 64)], 3), HAIR_HI, {"rough": False, "shadow": 0}),
    ], sd(n + "bangs"))
    return st, back, neck, face, bangs


@lru_cache(None)
def head_variant(st_name, eyes="open", mouth="closed", brows="normal", scared=False):
    st, back, neck, face, bangs = _head_layers(st_name)
    n = st["name"]
    big = st["eye_big"]
    feat = [(E(0, 0, 1, 1), (0, 0, 0), {"ghost": True})]
    for cx in (96, 150):
        feat += _eye(eyes, cx, 136, big, wide=scared)
    if brows == "worried":
        feat += [(L([(80, 110), (96, 106), (110, 98)], 4.5), HAIR, {"rough": False}),
                 (L([(136, 98), (150, 106), (166, 110)], 4.5), HAIR, {"rough": False})]
    elif brows == "up":
        feat += [(L([(80, 100), (96, 94), (110, 98)], 4.5), HAIR, {"rough": False}),
                 (L([(136, 98), (150, 94), (166, 100)], 4.5), HAIR, {"rough": False})]
    else:
        feat += [(L([(80, 108), (96, 102), (110, 105)], 4.5), HAIR, {"rough": False}),
                 (L([(136, 105), (150, 102), (166, 108)], 4.5), HAIR, {"rough": False})]
    feat += _mouth(mouth, 124, 186)
    feats = build(HW, HH, feat, sd(n + "feat" + eyes + mouth + brows + str(scared)), fringe=0, inner=0, tex=False)
    items = [(back, (0, 0)), (neck, (0, 0)), (face, (0, 0)), (feats, (0, 0)), (bangs, (0, 0))]
    if st.get("hat"):
        items.append((mom_hat(), (0, 0)))
    img = stack(HW, HH, items)
    return Piece(img, (124, 222), "head")


@lru_cache(None)
def mom_hat():
    """客家凉帽：竹编圆帽，中间开孔，四周垂黑蓝布帘。"""
    w, h = HW, HH
    fringe = build(w, h, [
        (S([(12, 46), (124, 32), (238, 46), (234, 150), (214, 160), (200, 110), (50, 110), (34, 160), (16, 150)]), (32, 40, 66)),
        *[(L([(x, 56), (x - 2 + (x - 124) * 0.06, 148)], 2), (22, 28, 50), {"rough": False, "shadow": 0}) for x in range(30, 230, 14)],
    ], sd("momhatfringe"))
    # 前面布帘挖空（露出脸）
    fa = np.asarray(fringe, np.float32)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse([48, 58, 200, 262], fill=255)
    m = np.asarray(m.filter(ImageFilter.GaussianBlur(1)), np.float32) / 255
    fa[..., 3] *= (1 - m)
    fringe = Image.fromarray(fa.astype(np.uint8), "RGBA")
    brim = build(w, h, [
        (E(0, 18, 250, 70), (222, 190, 116)),
        (E(86, 30, 164, 52), (44, 34, 36), {"edge": 0.6}),
        *[(L([(14 + i * 22, 44 + abs(i - 5) * 1.5), (24 + i * 22, 36)], 2), (190, 156, 86), {"rough": False, "shadow": 0}) for i in range(11)],
        (L([(6, 46), (60, 60), (124, 66), (190, 60), (244, 46)], 3), (170, 132, 70), {"rough": False, "shadow": 0}),
    ], sd("momhatbrim"))
    return stack(w, h, [(fringe, (0, 0)), (brim, (0, 0))])


@lru_cache(None)
def person_parts(st_name):
    st = {"jie": GIRL, "mei": LITTLE, "mom": MOM}[st_name]
    n = st["name"]
    sh, sh_d, trim, pip = st["shirt"], st["shirt_d"], st["trim"], st["piping"]
    BW, BH = 210, 250
    shirt_pts = [(72, 16), (138, 16), (172, 40), (178, 120), (186, 232), (24, 232), (32, 120), (38, 40)]
    body_layers = [
        (S(shirt_pts), sh),
        (L([(60, 128), (64, 220)], 2.5), sh_d, {"rough": False, "shadow": 0}),         # 褶线
        (L([(150, 130), (148, 222)], 2.5), sh_d, {"rough": False, "shadow": 0}),
        (L([(86, 20), (110, 44), (150, 62), (170, 104)], 13), trim),                   # 大襟斜襟
        (L([(86, 20), (110, 44), (150, 62), (170, 104)], 3), pip, {"rough": False, "shadow": 0}),
        (R(78, 6, 134, 24, 6), trim),                                                    # 立领
        (P([(24, 214), (186, 214), (188, 236), (22, 236)]), trim),                        # 下摆滚边
        *[(L([(x, 224), (x + 7, 224)], 1.6), pip, {"rough": False, "shadow": 0}) for x in range(30, 180, 13)],  # 缝线
        *[(G(E(bx - 5, by - 4, bx + 5, by + 4), L([(bx, by), (bx - 10, by + 2)], 2.2)), (232, 212, 150), {"edge": 0.4}) for bx, by in [(112, 46), (138, 58), (160, 76)]],  # 盘扣
    ]
    if st.get("apron"):
        body_layers += [
            (S([(60, 62), (150, 62), (164, 232), (46, 232)]), (32, 34, 46)),
            (R(56, 56, 154, 76, 4), (178, 58, 52)),
            *[(E(x - 6, 60, x + 6, 72), (240, 200, 90), {"edge": 0.4}) for x in (72, 96, 120, 144)],
            *[(L([(x, 70), (x + 6, 70)], 1.6), (240, 230, 210), {"rough": False, "shadow": 0}) for x in range(64, 150, 11)],
        ]
    else:
        body_layers += [(R(130, 150, 160, 180, 5), sh_d), (L([(132, 152), (158, 152)], 1.5), trim, {"rough": False})]  # 口袋
    body = Piece(build(BW, BH, body_layers, sd(n + "body")), (105, 225), "body")

    AW, AH = 70, 180
    arm = build(AW, AH, [
        (S([(20, 10), (50, 10), (58, 60), (54, 136), (16, 136), (12, 60)]), sh),
        (L([(20, 70), (26, 120)], 2), sh_d, {"rough": False, "shadow": 0}),
        (R(13, 122, 57, 140, 5), trim),
        (L([(16, 131), (54, 131)], 1.5), pip, {"rough": False, "shadow": 0}),
        (E(18, 134, 54, 172), SKIN, {"clip": False}),
        (L([(22, 158), (28, 168)], 2.5), SKIN_D, {"rough": False, "shadow": 0}),
    ], sd(n + "arm"))
    arm_b = build(AW, AH, [
        (S([(20, 10), (50, 10), (58, 60), (54, 136), (16, 136), (12, 60)]), sh_d),
        (R(13, 122, 57, 140, 5), tuple(int(c * 0.82) for c in trim)),
        (E(18, 134, 54, 172), SKIN_D, {"clip": False}),
    ], sd(n + "armb"))
    LW, LH = 72, 200
    leg = build(LW, LH, [
        (S([(14, 8), (58, 8), (56, 150), (18, 150)]), st["pants"]),
        (L([(36, 30), (38, 140)], 2), tuple(int(c * 0.7) for c in st["pants"]), {"rough": False, "shadow": 0}),
        (R(15, 140, 57, 156, 4), tuple(min(255, c + 40) for c in st["pants"])),
        (S([(14, 160), (40, 152), (68, 166), (66, 186), (16, 188)]), st["shoe"], {"clip": False}),
        (L([(16, 184), (66, 182)], 4), WHITE, {"rough": False}),
        (L([(28, 166), (54, 164)], 1.4), (200, 190, 170), {"rough": False, "shadow": 0}),
    ], sd(n + "leg"))
    leg_b = build(LW, LH, [
        (S([(14, 8), (58, 8), (56, 150), (18, 150)]), tuple(int(c * 0.78) for c in st["pants"])),
        (S([(14, 160), (40, 152), (68, 166), (66, 186), (16, 188)]), tuple(int(c * 0.8) for c in st["shoe"]), {"clip": False}),
        (L([(16, 184), (66, 182)], 4), (210, 206, 196), {"rough": False}),
    ], sd(n + "legb"))
    return dict(
        body=body,
        arm_f=Piece(arm, (35, 22), "arm_f"), arm_b=Piece(arm_b, (35, 22), "arm_b"),
        leg_f=Piece(leg, (36, 18), "leg_f"), leg_b=Piece(leg_b, (36, 18), "leg_b"),
    )


PERSON_JOINTS = {
    "body": (None, None),
    "head": ("body", (106, 18)),
    "arm_b": ("body", (150, 40)),
    "arm_f": ("body", (64, 40)),
    "leg_b": ("body", (132, 218)),
    "leg_f": ("body", (78, 218)),
}
PERSON_ORDER = ["arm_b", "leg_b", "leg_f", "body", "head", "arm_f"]


# ============================================================== 熊家婆（华南黑熊，胸前月牙白毛；侧脸长吻）
FUR_D, FUR_M, FUR_L = (58, 46, 44), (86, 68, 60), (124, 98, 84)
MUZ = (188, 154, 120)
MOON = (238, 228, 204)
SCARF = (84, 92, 120)


def spiky(cx, cy, rx, ry, n, depth, seed, a0=0.0, a1=2 * math.pi, squash=None, pear=0.0):
    """毛簇轮廓：长短不一的一圈毛，再用样条变软。"""
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(n * 2):
        a = a0 + (a1 - a0) * (i + (rng.random() - 0.5) * 0.5) / (n * 2)
        if i % 2 == 0:
            r = 1.0 + depth * (rng.random() - 0.3) * 0.8
            a += 0.04
        else:
            r = 1.0 - depth * (0.5 + 0.7 * rng.random())
        r *= (1 - pear) + pear * (0.5 + 0.5 * math.sin(a))
        yy = math.sin(a) * ry * r
        if squash and yy > 0:
            yy *= squash
        pts.append((cx + math.cos(a) * rx * r, cy + yy))
    from paper import smooth
    return smooth(pts, n=3)


def tufts(pts, seed, depth=10, every=2):
    """在一条轮廓上加毛尖：每隔几个点向外戳一下。"""
    rng = np.random.default_rng(seed)
    from paper import smooth
    sm = smooth(pts, n=6)
    out = []
    cx = sum(p[0] for p in sm) / len(sm)
    cy = sum(p[1] for p in sm) / len(sm)
    for i, (x, y) in enumerate(sm):
        if i % every == 0:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) + 1e-6
            k = depth * (0.4 + 0.8 * rng.random())
            out.append((x + dx / d * k, y + dy / d * k))
        else:
            out.append((x, y))
    return out


BHW, BHH = 380, 330
HEAD_OUT = [(70, 252), (46, 190), (52, 128), (82, 78), (132, 50), (192, 50), (238, 82), (266, 114), (314, 128),
            (344, 146), (354, 172), (340, 198), (302, 212), (260, 228), (212, 258), (162, 280), (110, 278)]


@lru_cache(None)
def bear_head_base():
    w, h = BHW, BHH
    ears = build(w, h, [
        (G(E(62, 34, 132, 104), E(128, 22, 190, 84)), FUR_D),
        (G(E(80, 52, 116, 88), E(142, 36, 176, 70)), (150, 100, 92), {"edge": 0.8}),
    ], sd("bearears"))
    head = build(w, h, [
        (P(tufts(HEAD_OUT, 41, depth=9, every=3)), FUR_D),
        (P(tufts([(60, 200), (90, 170), (150, 180), (210, 230), (190, 270), (140, 290), (90, 280)], 42, depth=12, every=2)), FUR_M),
        (S([(236, 108), (310, 124), (348, 150), (354, 178), (338, 202), (298, 214), (252, 206), (226, 168)]), MUZ),
        (L([(250, 196), (300, 204), (334, 196)], 2), (150, 118, 92), {"rough": False, "shadow": 0}),
        *[(E(x - 2, y - 2, x + 2, y + 2), (120, 92, 76), {"rough": False, "shadow": 0}) for x, y in [(292, 172), (304, 180), (290, 186), (306, 190)]],
    ], sd("bearhead"))
    return w, h, ears, head


@lru_cache(None)
def bear_soot():
    """锅底灰：脸前半部一片不均匀的黑。"""
    w, h = BHW, BHH
    rng = np.random.default_rng(sd("soot"))
    nz = fbm(w, h, rng, cells=(40, 16, 6, 2), amps=(0.5, 0.3, 0.15, 0.05))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse([150, 70, 372, 262], fill=255)
    m = np.asarray(m.filter(ImageFilter.GaussianBlur(16)), np.float32) / 255
    a = np.clip((m * 1.3 + (nz - 0.5) * 0.9) - 0.2, 0, 1)
    a = np.clip(a * 1.6, 0, 0.95)
    arr = np.zeros((h, w, 4), np.float32)
    arr[..., 0], arr[..., 1], arr[..., 2] = 30, 27, 30
    arr[..., :3] *= (0.8 + 0.4 * nz)[..., None]
    arr[..., 3] = a * 255
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    for k in range(6):   # 手指抹过的刷痕
        y = 110 + k * 22 + int(rng.integers(-6, 6))
        x0 = 190 + int(rng.integers(0, 30))
        d.line([(x0, y), (x0 + 60, y - 5), (x0 + 140, y + 2)], fill=(64, 58, 60, 110), width=5)
    return im


@lru_cache(None)
def bear_scarf():
    w, h = BHW, BHH
    knot = build(w, h, [
        (S([(176, 262), (214, 248), (232, 282), (200, 300), (172, 292)]), SCARF),
        (S([(214, 270), (250, 296), (240, 318), (206, 300)]), SCARF),
        (L([(190, 270), (214, 286)], 2), (60, 66, 92), {"rough": False, "shadow": 0}),
    ], sd("scarfknot"))
    tip = build(w, h, [(E(132, 18, 176, 58), FUR_D), (E(144, 28, 168, 50), (150, 100, 92))], sd("eartip"))
    cloth = build(w, h, [
        (S([(40, 210), (34, 128), (64, 66), (128, 32), (202, 34), (256, 72), (270, 104), (222, 98), (168, 100), (118, 126), (96, 176), (100, 250), (184, 270), (176, 286), (84, 268)]), SCARF),
        (L([(262, 96), (210, 100), (160, 106), (118, 132), (100, 182), (104, 248), (180, 268)], 13), (196, 66, 58)),
        *[(E(x - 7, y - 7, x + 7, y + 7), (242, 210, 104), {"edge": 0.5}) for x, y in [(236, 98), (180, 102), (130, 124), (104, 172), (104, 226)]],
        *[(E(x - 3, y - 3, x + 3, y + 3), (250, 240, 220), {"rough": False, "shadow": 0}) for x, y in [(236, 98), (180, 102), (130, 124), (104, 172), (104, 226)]],
        *[(L([(x, 52 + abs(x - 150) * 0.2), (x + 8, 52 + abs(x - 150) * 0.2)], 2), (176, 184, 206), {"rough": False, "shadow": 0}) for x in range(64, 240, 15)],
        (L([(70, 90), (54, 160), (58, 214)], 2.5), (62, 68, 94), {"rough": False, "shadow": 0}),
    ], sd("bearscarf"))
    return stack(w, h, [(tip, (0, 0)), (cloth, (0, 0)), (knot, (0, 0))])


@lru_cache(None)
def bear_head_variant(eyes="half", mouth="smirk", soot=0.0, scarf=False):
    w, h, ears, head = bear_head_base()
    soot_q = round(soot, 1)
    lid_col = FUR_M if soot_q < 0.5 else (46, 40, 44)
    feat = [(E(0, 0, 1, 1), (0, 0, 0), {"ghost": True})]
    for cx, cy, s in ((194, 124, 0.9), (240, 118, 1.0)):
        rx, ry = 19 * s, 21 * s
        if eyes == "wide":
            feat += [(E(cx - rx - 3, cy - ry - 3, cx + rx + 3, cy + ry + 3), WHITE, {"edge": 0.6}),
                     (E(cx - 5, cy - 5, cx + 5, cy + 5), (30, 20, 18), {"rough": False})]
        elif eyes == "squint":
            feat += [(L([(cx - rx, cy - 8), (cx + 4, cy + 2), (cx - rx, cy + 10)], 6), INK, {"rough": False})]
        else:
            feat += [(E(cx - rx, cy - ry, cx + rx, cy + ry), (250, 214, 60), {"edge": 0.6}),
                     (E(cx - 7 * s + 4, cy - 9 * s + 3, cx + 7 * s + 4, cy + 9 * s + 3), (34, 20, 14), {"rough": False}),
                     (E(cx + 4, cy - 2, cx + 9, cy + 3), WHITE, {"rough": False, "shadow": 0}),
                     (P([(cx - rx - 4, cy - ry - 4), (cx + rx + 4, cy - ry - 6), (cx + rx + 4, cy - 1), (cx - rx - 4, cy + 3)]), lid_col, {"edge": 0.5}),
                     (L([(cx - rx - 2, cy + 3), (cx + rx + 2, cy - 1)], 5), INK, {"rough": False})]
        feat += [(L([(cx - rx - 6, cy - ry - 14), (cx + rx, cy - ry - 2)], 9), FUR_D if soot_q < 0.5 else (26, 22, 24), {"edge": 0.6})]
    feat += [(S([(328, 140), (352, 146), (360, 164), (344, 172), (326, 160)]), (26, 20, 20), {"edge": 0.5, "clip": False}),
             (E(338, 146, 348, 152), (130, 120, 120), {"rough": False, "shadow": 0})]
    if mouth == "open":   # 大张嘴（被烫/吼）
        feat += [(S([(248, 186), (344, 186), (346, 210), (304, 270), (258, 256), (236, 214)]), (110, 26, 34), {"clip": False}),
                 (G(*[P([(x - 7, 188), (x + 7, 188), (x, 204)]) for x in (264, 290, 316, 336)]), WHITE, {"edge": 0.4, "clip": False}),
                 (E(262, 226, 316, 262), (214, 100, 108), {"rough": False, "clip": False})]
    elif mouth == "grin":   # 狞笑露牙
        feat += [(S([(254, 190), (346, 192), (336, 222), (292, 236), (262, 220)]), (110, 26, 34), {"clip": False}),
                 (G(*[P([(x - 6, 192), (x + 6, 192), (x, 206)]) for x in (266, 286, 306, 326)]), WHITE, {"edge": 0.3, "clip": False}),
                 (G(P([(280, 230), (290, 214), (296, 232)]), P([(306, 228), (314, 212), (320, 226)])), WHITE, {"edge": 0.3, "clip": False})]
    elif mouth == "chew":
        feat += [(S([(270, 196), (336, 196), (322, 214), (284, 214)]), (110, 26, 34), {"clip": False})]
    else:   # smirk
        feat += [(L([(338, 198), (300, 208), (266, 200), (256, 188)], 5), INK, {"rough": False})]
    feats = build(w, h, feat, sd("bearfeat" + eyes + mouth + str(soot_q)), fringe=0, inner=0, tex=False)
    items = [(ears, (0, 0)), (head, (0, 0))]
    if soot_q > 0:
        s = bear_soot().copy()
        fa = np.asarray(head.getchannel("A"), np.float32) / 255
        sa = np.asarray(s.getchannel("A"), np.float32) * fa * soot_q
        s.putalpha(Image.fromarray(sa.astype(np.uint8)))
        items.append((s, (0, 0)))
    items.append((feats, (0, 0)))
    if scarf:
        items.append((bear_scarf(), (0, 0)))
    img = stack(w, h, items)
    return Piece(img, (140, 296), "head")


@lru_cache(None)
def bear_parts():
    BW, BH = 380, 430
    body_pts = [(60, 380), (36, 300), (40, 200), (70, 120), (130, 60), (210, 40), (280, 70), (320, 140), (340, 240), (334, 330), (310, 400), (180, 416), (90, 410)]
    base = build(BW, BH, [
        (P(tufts(body_pts, 51, depth=12, every=3)), FUR_D),
        (P(tufts([(150, 230), (220, 170), (300, 200), (318, 300), (290, 380), (200, 396), (150, 340)], 52, depth=10, every=2)), FUR_M),
        (S([(196, 92), (262, 104), (314, 150), (320, 176), (296, 164), (262, 134), (216, 120)]), MOON),   # 月牙白毛
        (L([(220, 112), (290, 140)], 1.6), (200, 190, 170), {"rough": False, "shadow": 0}),
    ], sd("bearbody"))
    tail = build(BW, BH, [(P(spiky(44, 330, 30, 26, 8, 0.25, 53)), FUR_M)], sd("beartail"), fringe=0.8)
    body = Piece(stack(BW, BH, [(tail, (0, 0)), (base, (0, 0))]), (180, 396), "body")
    dress = build(BW, BH, [
        (S([(110, 56), (260, 50), (318, 112), (338, 260), (352, 420), (28, 420), (40, 260), (62, 112)]), (74, 72, 90)),
        (L([(140, 58), (190, 100), (260, 124), (316, 180)], 17), (214, 202, 178)),
        (L([(140, 58), (190, 100), (260, 124), (316, 180)], 3), (176, 62, 52), {"rough": False, "shadow": 0}),
        (P([(28, 392), (352, 392), (354, 422), (26, 422)]), (214, 202, 178)),
        *[(L([(x, 407), (x + 8, 407)], 2), (176, 62, 52), {"rough": False, "shadow": 0}) for x in range(36, 344, 15)],
        *[(L([(x, 72), (x + 7, 72)], 1.8), (150, 150, 172), {"rough": False, "shadow": 0}) for x in range(120, 250, 14)],
        (L([(110, 220), (104, 380)], 3), (56, 54, 70), {"rough": False, "shadow": 0}),
        (L([(260, 230), (266, 380)], 3), (56, 54, 70), {"rough": False, "shadow": 0}),
        (R(236, 260, 290, 316, 6), (62, 60, 78)),
        *[(L([(x, 264), (x + 6, 264)], 1.6), (170, 170, 190), {"rough": False, "shadow": 0}) for x in range(240, 286, 10)],
        *[(G(E(x - 7, y - 5, x + 7, y + 5), L([(x, y), (x - 13, y + 2)], 3)), (232, 212, 150), {"edge": 0.4}) for x, y in [(196, 106), (236, 120), (276, 142)]],
    ], sd("beardress"))
    dressed = Piece(stack(BW, BH, [(tail, (0, 0)), (base, (0, 0)), (dress, (0, 0))]), (180, 396), "body")
    AW, AH = 120, 280
    arm = build(AW, AH, [
        (P(tufts([(32, 14), (90, 14), (104, 120), (100, 230), (22, 230), (16, 120)], 54, depth=6, every=3)), FUR_D),
        (L([(44, 60), (50, 170)], 3), FUR_M, {"rough": False, "shadow": 0}),
        (E(18, 196, 104, 262), FUR_D, {"clip": False}),
        *[(P([(x - 7, 250), (x + 7, 250), (x + 2, 274)]), (236, 226, 200), {"clip": False, "edge": 0.4}) for x in (40, 62, 84)],
    ], sd("beararm"))
    arm_d = build(AW, AH, [
        (S([(26, 14), (94, 14), (108, 120), (104, 200), (16, 200), (12, 120)]), (74, 72, 90)),
        (R(12, 182, 108, 206, 6), (214, 202, 178)),
        *[(L([(x, 194), (x + 7, 194)], 1.6), (176, 62, 52), {"rough": False, "shadow": 0}) for x in range(18, 104, 12)],
        (E(18, 200, 104, 262), FUR_D, {"clip": False}),
        *[(P([(x - 7, 250), (x + 7, 250), (x + 2, 274)]), (236, 226, 200), {"clip": False, "edge": 0.4}) for x in (40, 62, 84)],
    ], sd("beararmd"))
    LW, LH = 150, 170
    leg = build(LW, LH, [
        (S([(24, 10), (106, 10), (112, 110), (100, 136), (24, 136), (16, 100)]), FUR_D),
        (S([(10, 126), (80, 116), (142, 134), (136, 164), (14, 164)]), FUR_D, {"clip": False}),
        *[(E(x - 8, 120, x + 8, 136), (110, 90, 82), {"clip": False, "edge": 0.5}) for x in (100, 118, 134)],
        (E(36, 140, 104, 160), (140, 104, 92), {"edge": 0.6, "clip": False}),
    ], sd("bearleg"))

    def dim(im, k=0.78):
        a = np.asarray(im, np.float32)
        a[..., :3] *= k
        return Image.fromarray(a.astype(np.uint8), "RGBA")
    return dict(
        body=body, body_dressed=dressed,
        arm_f=Piece(arm, (60, 30), "arm_f"), arm_b=Piece(dim(arm), (60, 30), "arm_b"),
        arm_f_d=Piece(arm_d, (60, 30), "arm_f"), arm_b_d=Piece(dim(arm_d), (60, 30), "arm_b"),
        leg_f=Piece(leg, (64, 22), "leg_f"), leg_b=Piece(dim(leg), (64, 22), "leg_b"),
    )


BEAR_JOINTS = {
    "body": (None, None),
    "head": ("body", (250, 90)),
    "arm_b": ("body", (170, 120)),
    "arm_f": ("body", (262, 130)),
    "leg_b": ("body", (126, 380)),
    "leg_f": ("body", (236, 384)),
}
BEAR_ORDER = ["arm_b", "leg_b", "body", "leg_f", "head", "arm_f"]


# ============================================================== 绘制装配好的角色
_scaled_cache = {}


def _get(piece, k, flip):
    key = (id(piece), round(k, 3), flip)
    p = _scaled_cache.get(key)
    if p is None:
        p = piece.scaled(k)
        if flip:
            p = p.flipped()
        _scaled_cache[key] = p
        _scaled_cache[(key, "keep")] = piece  # 防止 id 复用
    return p


def draw_rig(dst, parts, joints, order, root, ang, k=1.0, flip=False, shadow_dst=None,
             big_shadow=(10, 14), alpha=1.0, extra=None):
    """parts: name->Piece；ang: name->角度(度，逆时针为正，以朝右为准)；root：body 关节点在 dst 中的位置。
    flip=True 时角色朝左（镜像）。extra: [(name, piece, parent, attach_xy, angle, after_name)] 道具。"""
    sgn = -1 if flip else 1
    T = {}

    def world(name):
        if name in T:
            return T[name]
        parent, att = joints[name]
        p = _get(parts[name], k, flip)
        a = ang.get(name, 0) * sgn
        if parent is None:
            T[name] = (root, a, p)
        else:
            (pp, pa, ppiece) = world(parent)
            base = parts[parent]
            ax, ay = att
            if flip:
                ax = base.img.width - ax
            ax, ay = ax * k, ay * k
            dx, dy = rot_vec(ax - ppiece.pivot[0], ay - ppiece.pivot[1], pa)
            T[name] = ((pp[0] + dx, pp[1] + dy), pa + a, p)
        return T[name]

    items = []
    for name in order:
        pos, a, p = world(name)
        items.append((name, pos, a, p))
    if extra:
        for (nm, piece, parent, att, a_self, after) in extra:
            pp, pa, ppiece = world(parent)
            base = parts[parent]
            ax, ay = att
            if flip:
                ax = base.img.width - ax
            ax, ay = ax * k, ay * k
            dx, dy = rot_vec(ax - ppiece.pivot[0], ay - ppiece.pivot[1], pa)
            p = _get(piece, k, flip)
            idx = [i for i, it in enumerate(items) if it[0] == after][0]
            items.insert(idx + 1, (nm, (pp[0] + dx, pp[1] + dy), pa + a_self * sgn, p))
    sdst = shadow_dst if shadow_dst is not None else dst
    if big_shadow:
        bx, by = big_shadow[0] * k, big_shadow[1] * k
        for name, pos, a, p in items:
            place(sdst, p.sh_big, (p.pivot[0] + p.pad_big, p.pivot[1] + p.pad_big), (pos[0] + bx, pos[1] + by), a, alpha * 0.9)
    for name, pos, a, p in items:
        place(dst, p.sh_small, (p.pivot[0] + p.pad_small, p.pivot[1] + p.pad_small), (pos[0] + 3 * k, pos[1] + 4 * k), a, alpha)
        place(dst, p.img, p.pivot, pos, a, alpha)
    return {n: (pos, a) for n, pos, a, p in items}


@lru_cache(None)
def _big_head(st_name, eyes, mouth, brows, scared):
    return head_variant(st_name, eyes, mouth, brows, scared).scaled(1.38)


@lru_cache(None)
def _chibi_limbs(st_name):
    pp = person_parts(st_name)
    return dict(leg_f=pp["leg_f"].scaled(0.8), leg_b=pp["leg_b"].scaled(0.8),
                arm_f=pp["arm_f"].scaled(0.88), arm_b=pp["arm_b"].scaled(0.88))


def person(st_name, eyes="open", mouth="closed", brows="normal", scared=False):
    """大头比例：头放大，腿和手臂略缩短。"""
    parts = dict(person_parts(st_name))
    parts.update(_chibi_limbs(st_name))
    parts["head"] = _big_head(st_name, eyes, mouth, brows, scared)
    return parts


def bear(eyes="half", mouth="smirk", soot=0.0, scarf=False, dressed=False):
    bp = bear_parts()
    parts = dict(body=bp["body_dressed"] if dressed else bp["body"],
                 arm_f=bp["arm_f_d"] if dressed else bp["arm_f"],
                 arm_b=bp["arm_b_d"] if dressed else bp["arm_b"],
                 leg_f=bp["leg_f"], leg_b=bp["leg_b"])
    parts["head"] = _bear_head_big(eyes, mouth, round(soot, 1), scarf)
    return parts


@lru_cache(None)
def _bear_head_big(eyes, mouth, soot, scarf):
    return bear_head_variant(eyes, mouth, soot, scarf).scaled(1.1)
