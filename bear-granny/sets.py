"""布景：每个布景分 远景(far) / 主景(main) / 前景(fore) 三层，全部毛毡纸片拼贴。画布 2112×1188。"""
import math, os
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from paper import build, E, P, S, R, L, G, smooth, tex_patch, font, FONT_SERIF, FONT_BLACK, roughen
from chars import stack, sd, spiky, tufts
from timeline import SEED

CW, CH = 2112, 1188
CACHE = os.path.join(os.path.dirname(__file__), "out", "cache")
os.makedirs(CACHE, exist_ok=True)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def sky(top, bottom, seed, w=CW, h=CH):
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    a = np.array(top, np.float32)[None, None]
    b = np.array(bottom, np.float32)[None, None]
    arr = (a + (b - a) * y) * np.ones((1, w, 1), np.float32)
    arr *= tex_patch(w, h, seed)[..., None]
    out = np.concatenate([np.clip(arr, 0, 255), np.full((h, w, 1), 255, np.float32)], 2)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def piece_at(w, h, layers, seed, x, y, **kw):
    """在 (x,y) 处放一张 w×h 的纸片（返回 (img,(x,y)) 供 stack 使用）。"""
    kw.setdefault("clip_default", False)
    return (build(w, h, layers, seed, ss=1, **kw), (x, y))


def ridge(y0, amp, n, seed, w=CW, h=CH, bottom=None):
    rng = np.random.default_rng(seed)
    pts = [(-40, bottom or h)]
    for i in range(n + 1):
        x = -40 + (w + 80) * i / n
        pts.append((x, y0 - amp * (0.4 + 0.6 * rng.random())))
    pts.append((w + 40, bottom or h))
    return pts


def stitch_line(pts, col, w=2.2, dash=12, gap=9):
    """沿折线生成虚线缝线的若干短线段形状。"""
    sm = smooth(pts, closed=False, n=6) if len(pts) > 2 else list(pts)
    segs, acc, on, cur = [], 0.0, True, [sm[0]]
    for (x0, y0), (x1, y1) in zip(sm, sm[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        t = 0.0
        while d > 0 and t < d:
            step = min((dash if on else gap) - acc, d - t)
            t += step
            acc += step
            px, py = x0 + (x1 - x0) * t / d, y0 + (y1 - y0) * t / d
            if on:
                cur.append((px, py))
            if acc >= (dash if on else gap) - 1e-6:
                if on and len(cur) > 1:
                    segs.append(("line", (cur, w)))
                on, acc, cur = not on, 0.0, [(px, py)]
    return (G(*segs), col, {"rough": False, "shadow": 0, "clip": False})


def cloud(cx, cy, s, col, seed):
    rng = np.random.default_rng(seed)
    blobs = [E(cx - 110 * s, cy - 20 * s, cx + 110 * s, cy + 40 * s)]
    for i in range(4):
        bx = cx + (-80 + 55 * i) * s
        r = (38 + rng.random() * 24) * s
        blobs.append(E(bx - r, cy - r * 1.2, bx + r, cy + r * 0.6))
    return [(G(*blobs), col), stitch_line([(cx - 96 * s, cy + 26 * s), (cx, cy + 32 * s), (cx + 96 * s, cy + 26 * s)], shade(col, 0.82), 2)]


def roof(x0, x1, y, h, col, seed, up=18):
    """青瓦屋顶：两端略翘起，瓦垄用竖线。"""
    pts = [(x0 - 30, y + h), (x0 - 40, y - up), (x0 + 60, y), (x1 - 60, y), (x1 + 40, y - up), (x1 + 30, y + h)]
    lines = [(L([(x, y + 4), (x, y + h - 4)], 2.2), shade(col, 0.75), {"rough": False, "shadow": 0}) for x in range(int(x0), int(x1), 16)]
    return [(P(pts), col), *lines, (L([(x0 - 34, y + h - 4), (x1 + 34, y + h - 4)], 5), shade(col, 0.65), {"rough": False}),
            (L([(x0 - 30, y - up + 4), (x0 + 60, y + 3), (x1 - 60, y + 3), (x1 + 30, y - up + 4)], 7), shade(col, 1.25))]


def lattice_window(x, y, w, h, frame, glass):
    out = [(R(x, y, x + w, y + h, 4), frame), (R(x + 8, y + 8, x + w - 8, y + h - 8, 3), glass)]
    for k in range(1, 4):
        out.append((L([(x + 8 + (w - 16) * k / 4, y + 8), (x + 8 + (w - 16) * k / 4, y + h - 8)], 3), frame, {"rough": False, "shadow": 0}))
    out.append((L([(x + 8, y + h / 2), (x + w - 8, y + h / 2)], 3), frame, {"rough": False, "shadow": 0}))
    return out


def bamboo(x, base, h, seed, col=(92, 140, 76)):
    rng = np.random.default_rng(seed)
    items = []
    for k in range(4):
        bx = x + k * 34 + rng.integers(-8, 8)
        top = base - h * (0.75 + 0.25 * rng.random())
        lean = (rng.random() - 0.5) * 50
        items.append((L([(bx, base), (bx + lean * 0.5, (base + top) / 2), (bx + lean, top)], 15), shade(col, 0.9 + 0.2 * rng.random())))
        for j in range(1, 6):
            t = j / 6
            yy = base + (top - base) * t
            xx = bx + lean * t
            items.append((L([(xx - 9, yy), (xx + 9, yy)], 3), shade(col, 0.6), {"rough": False, "shadow": 0}))
        for j in range(5):
            t = 0.45 + 0.55 * rng.random()
            yy = base + (top - base) * t
            xx = bx + lean * t
            d = 1 if rng.random() > 0.5 else -1
            items.append((S([(xx, yy), (xx + d * 50, yy - 18), (xx + d * 96, yy + 6), (xx + d * 50, yy + 4)]), shade((110, 170, 86), 0.85 + 0.3 * rng.random())))
    return items


def banana(x, base, s, seed, col=(96, 160, 84)):
    rng = np.random.default_rng(seed)
    items = [(L([(x, base), (x + 6, base - 200 * s)], 26 * s), (122, 140, 80))]
    for k in range(5):
        a = -2.6 + k * 0.55 + (rng.random() - 0.5) * 0.2
        cx, cy = x + 6, base - 190 * s
        tx, ty = cx + math.cos(a) * 230 * s, cy + math.sin(a) * 200 * s
        mx, my = (cx + tx) / 2, (cy + ty) / 2
        nx, ny = -(ty - cy), (tx - cx)
        nn = math.hypot(nx, ny)
        nx, ny = nx / nn * 40 * s, ny / nn * 40 * s
        c = shade(col, 0.85 + 0.3 * rng.random())
        items.append((S([(cx, cy), (mx + nx, my + ny), (tx, ty), (mx - nx * 0.6, my - ny * 0.6)]), c))
        items.append((L([(cx, cy), (mx, my), (tx, ty)], 2.5), shade(c, 0.7), {"rough": False, "shadow": 0}))
    return items


def grass(y, x0, x1, seed, col=(104, 150, 80), hmax=60):
    rng = np.random.default_rng(seed)
    items = []
    x = x0
    while x < x1:
        w = 30 + rng.random() * 50
        hh = hmax * (0.5 + 0.5 * rng.random())
        pts = [(x, y)]
        for k in range(4):
            pts.append((x + w * (k + 0.5) / 4, y - hh * (0.6 + 0.4 * rng.random())))
            pts.append((x + w * (k + 1) / 4, y - hh * 0.15))
        pts.append((x + w, y))
        items.append((P(pts), shade(col, 0.85 + 0.3 * rng.random())))
        x += w * 0.7
    return items


def tree_blob(cx, cy, r, col, seed, trunk=(96, 70, 52), th=200):
    rng = np.random.default_rng(seed)
    items = [(R(cx - r * 0.12, cy, cx + r * 0.12, cy + th, 10), trunk)]
    blobs = []
    for k in range(6):
        a = k / 6 * 2 * math.pi
        rr = r * (0.5 + 0.2 * rng.random())
        bx, by = cx + math.cos(a) * r * 0.5, cy - r * 0.2 + math.sin(a) * r * 0.35
        blobs.append(E(bx - rr, by - rr, bx + rr, by + rr))
    items.append((G(*blobs), col))
    items.append((G(*[E(cx + math.cos(a) * r * 0.3 - r * 0.3, cy - r * 0.4 + math.sin(a) * r * 0.2 - r * 0.3, cx + math.cos(a) * r * 0.3 + r * 0.3, cy - r * 0.4 + math.sin(a) * r * 0.2 + r * 0.3) for a in (0.5, 2.2, 4.0)]), shade(col, 1.18)))
    return items


def couplet(x, y, w, h, text, seed):
    """红对联：毛毡红底 + 金字（用字体剪出来）。"""
    img = build(w, h, [(R(0, 0, w, h, 4), (196, 40, 36)),
                       (R(6, 6, w - 6, h - 6, 3), (184, 34, 32)),
                       stitch_line([(8, 8), (w - 8, 8), (w - 8, h - 8), (8, h - 8), (8, 8)], (238, 190, 90), 1.6, 8, 6)],
                seed, ss=1)
    n = len(text)
    vertical = h > w
    fs = int((h - 20) / n * 0.86) if vertical else int(h * 0.62)
    f = font(FONT_SERIF, fs)
    d = ImageDraw.Draw(img)
    for i, ch in enumerate(text):
        if vertical:
            cx, cy = w / 2, 10 + (h - 20) * (i + 0.5) / n
        else:
            cx, cy = 10 + (w - 20) * (i + 0.5) / n, h / 2
        d.text((cx, cy), ch, font=f, fill=(240, 200, 100), anchor="mm")
    return img, (x, y)


def lantern(cx, top, s, glow=True):
    items = [(L([(cx, top - 60), (cx, top)], 3), (60, 40, 30), {"rough": False}),
             (E(cx - 46 * s, top, cx + 46 * s, top + 84 * s), (214, 46, 40)),
             (R(cx - 24 * s, top - 6, cx + 24 * s, top + 10 * s, 3), (230, 180, 70)),
             (R(cx - 24 * s, top + 76 * s, cx + 24 * s, top + 92 * s, 3), (230, 180, 70)),
             (L([(cx - 30 * s, top + 20 * s), (cx - 34 * s, top + 64 * s)], 2), (170, 30, 30), {"rough": False, "shadow": 0}),
             (L([(cx + 30 * s, top + 20 * s), (cx + 34 * s, top + 64 * s)], 2), (170, 30, 30), {"rough": False, "shadow": 0}),
             (L([(cx, top + 92 * s), (cx, top + 130 * s)], 5), (230, 180, 70), {"rough": False})]
    return items


def glow_layer(cx, cy, r, col, strength=0.55, w=CW, h=CH):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** 2 * strength
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = col
    out[..., 3] = a * 255
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def cached(name, fn):
    path = os.path.join(CACHE, name + ".png")
    if os.path.exists(path):
        return Image.open(path).convert("RGBA")
    im = fn()
    im.save(path)
    return im


def multiply(im, col):
    """整体着色（夜色/晨光）。"""
    a = np.asarray(im, np.float32)
    a[..., :3] *= np.array(col, np.float32) / 255
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


# ====================================================== 围龙屋（黄昏 / 清晨）
GROUND_V = 960


def _village_far(pal):
    items = [(sky(pal["sky0"], pal["sky1"], sd("vsky" + pal["n"])), (0, 0))]
    items.append(piece_at(260, 260, [(E(10, 10, 250, 250), pal["sun"]), (E(40, 40, 220, 220), shade(pal["sun"], 1.06))], sd("sun"), pal["sunx"], pal["suny"], fringe=0))
    for k, (cx, cy, s) in enumerate([(380, 220, 1.1), (1250, 170, 0.9), (1800, 300, 0.7)]):
        im = build(CW, 420, cloud(cx, 160, s, pal["cloud"], sd("cl%d" % k)), sd("cloud%d" % k), ss=1)
        items.append((im, (0, cy - 160)))
    for k, (y0, amp, col) in enumerate([(520, 200, pal["m0"]), (600, 150, pal["m1"]), (690, 110, pal["m2"])]):
        pts = ridge(y0, amp, 7 + k * 2, sd("ridge%d" % k), bottom=CH)
        im = build(CW, CH, [(S(pts[1:-1] + [(CW + 40, CH), (-40, CH)]), col),
                            stitch_line([(p[0], p[1] + 26) for p in pts[2:-2]], shade(col, 1.25), 2.2)], sd("mtn%d" % k), ss=1)
        items.append((im, (0, 0)))
    # 东江：远处一条河
    items.append(piece_at(CW, 120, [(S([(-20, 40), (700, 20), (1400, 46), (2140, 26), (2140, 100), (1400, 112), (700, 90), (-20, 104)]), pal["river"]),
                                     stitch_line([(100, 60), (500, 52)], (240, 246, 250), 2), stitch_line([(1300, 74), (1800, 66)], (240, 246, 250), 2)],
                          sd("river"), 0, 720))
    return stack(CW, CH, items, shadow=0.25)


def _village_main(pal):
    wall, wall_d = pal["wall"], shade(pal["wall"], 0.86)
    tile = pal["tile"]
    items = []
    # 围龙：后排弧形屋顶
    for k, (ry, y0, col) in enumerate([(520, 520, shade(tile, 0.88)), (400, 560, tile)]):
        pts = []
        for i in range(41):
            a = math.pi + math.pi * i / 40
            pts.append((1056 + math.cos(a) * 860, y0 + 140 + math.sin(a) * ry * 0.55))
        band = pts + [(x, y + 46) for x, y in reversed(pts)]
        im = build(CW, CH, [(P(band), col, {"clip": False}),
                            (P(pts[::-1] and [(x, y + 46) for x, y in pts] + [(x, y + 110) for x, y in reversed(pts)]), wall_d),
                            *[(L([pts[i], (pts[i][0], pts[i][1] + 44)], 2), shade(col, 0.75), {"rough": False, "shadow": 0}) for i in range(0, 41, 1)]],
                   sd("weilong%d" % k), ss=1)
        items.append((im, (0, 0)))
    # 前排横屋 + 两侧
    items.append(piece_at(CW, CH, [
        (R(250, 650, 1862, GROUND_V, 6), wall),
        (P([(250, GROUND_V - 40), (1862, GROUND_V - 40), (1862, GROUND_V), (250, GROUND_V)]), shade(wall, 0.78)),
        *roof(250, 1862, 610, 50, tile, sd("roofa")),
        *[x for wx in (360, 520, 680, 1360, 1520, 1680) for x in lattice_window(wx, 730, 74, 84, (92, 64, 48), pal["glass"])],
        stitch_line([(260, 664), (1850, 664)], shade(wall, 0.8), 2),
    ], sd("frontrow"), 0, 0))
    # 门楼（正中）
    items.append(piece_at(CW, CH, [
        (R(820, 560, 1292, GROUND_V, 6), shade(wall, 1.02)),
        *roof(820, 1292, 500, 64, shade(tile, 0.92), sd("roofb"), up=30),
        (R(900, 660, 1212, GROUND_V, 10), (88, 58, 44)),
        (R(916, 676, 1052, GROUND_V - 6, 6), (122, 80, 56)),
        (R(1060, 676, 1196, GROUND_V - 6, 6), (122, 80, 56)),
        stitch_line([(1056, 680), (1056, GROUND_V - 8)], (70, 46, 34), 2.5),
        (E(1024, 800, 1044, 820), (214, 170, 80)), (E(1068, 800, 1088, 820), (214, 170, 80)),
        (R(940, 590, 1172, 640, 4), (60, 50, 50)),
    ], sd("gate"), 0, 0))
    hb = couplet(954, 594, 204, 42, "四季平安", sd("hengpi"))
    items.append(hb)
    items.append(couplet(842, 680, 46, 270, "天增岁月人增寿", sd("cl1")))
    items.append(couplet(1224, 680, 46, 270, "春满乾坤福满门", sd("cl2")))
    items.append(piece_at(CW, 400, lantern(860, 120, 0.8) + lantern(1252, 120, 0.8), sd("lanternsv"), 0, 450))
    # 禾坪（晒谷场）
    items.append(piece_at(CW, 240, [(R(-20, 0, CW + 20, 240, 0), pal["yard"]),
                                     stitch_line([(0, 14), (CW, 14)], shade(pal["yard"], 1.15), 2)], sd("yard"), 0, GROUND_V - 4))
    return stack(CW, CH, items, shadow=0.3)


def _village_fore(pal):
    items = []
    items += [piece_at(420, 700, bamboo(60, 700, 650, sd("bam1")), sd("bamboo1"), -20, GROUND_V - 640)]
    items += [piece_at(560, 520, banana(280, 520, 1.15, sd("ban")), sd("banana"), CW - 520, GROUND_V - 470)]
    pond = [(S([(560, 0), (1556, 0), (1500, 110), (1300, 190), (1056, 214), (812, 190), (612, 110)]), pal["pond"]),
            stitch_line([(600, 30), (1056, 50), (1520, 30)], (226, 240, 246), 2.2),
            *[(E(x - 36, y - 16, x + 36, y + 16), (96, 150, 90)) for x, y in [(760, 80), (1320, 96), (1100, 150)]],
            (E(1290, 60, 1312, 82), (236, 150, 170))]
    items.append(piece_at(2112, 240, pond, sd("pond"), 0, 1024))
    items.append(piece_at(CW, 140, grass(140, -20, 520, sd("g1"), pal["grass"]) + grass(140, 1600, CW + 20, sd("g2"), pal["grass"]), sd("grassv"), 0, CH - 150))
    return stack(CW, CH, items, shadow=0.3)


PAL_DUSK = dict(n="dusk", sky0=(246, 176, 120), sky1=(252, 222, 170), sun=(246, 120, 70), sunx=1560, suny=340,
                cloud=(252, 214, 190), m0=(150, 140, 170), m1=(110, 140, 130), m2=(84, 126, 96), river=(110, 160, 190),
                wall=(240, 232, 214), tile=(104, 106, 116), glass=(250, 214, 140), yard=(214, 184, 132), pond=(104, 156, 184),
                grass=(96, 146, 76))
PAL_DAWN = dict(n="dawn", sky0=(250, 196, 196), sky1=(254, 236, 206), sun=(254, 214, 120), sunx=360, suny=470,
                cloud=(255, 236, 236), m0=(176, 168, 196), m1=(130, 164, 150), m2=(98, 146, 110), river=(140, 186, 210),
                wall=(246, 240, 226), tile=(112, 116, 128), glass=(236, 226, 200), yard=(222, 196, 146), pond=(124, 176, 200),
                grass=(110, 160, 88))


def village(pal):
    n = pal["n"]
    return dict(far=cached("village_far_" + n, lambda: _village_far(pal)),
                main=cached("village_main_" + n, lambda: _village_main(pal)),
                fore=cached("village_fore_" + n, lambda: _village_fore(pal)))


# ====================================================== 老林（夜）
def _forest_far():
    items = [(sky((22, 30, 62), (50, 62, 104), sd("fsky")), (0, 0))]
    items.append(piece_at(260, 260, [(E(10, 10, 250, 250), (246, 236, 196)),
                                     (E(60, 60, 110, 100), (226, 214, 172)), (E(150, 120, 190, 150), (226, 214, 172)),
                                     stitch_line([(60, 190), (130, 214), (200, 190)], (220, 206, 160), 2)], sd("moon"), 1560, 110, fringe=0))
    rng = np.random.default_rng(sd("stars"))
    stars = [(P([(x, y - 10), (x + 3, y - 3), (x + 10, y), (x + 3, y + 3), (x, y + 10), (x - 3, y + 3), (x - 10, y), (x - 3, y - 3)]), (240, 230, 190)) for x, y in zip(rng.integers(40, 2080, 26), rng.integers(30, 420, 26))]
    items.append(piece_at(CW, 480, stars, sd("starsp"), 0, 0, fringe=0))
    for k, (y0, amp, col) in enumerate([(560, 180, (40, 56, 84)), (660, 140, (32, 50, 64))]):
        pts = ridge(y0, amp, 8 + k * 3, sd("fridge%d" % k))
        items.append(piece_at(CW, CH, [(S(pts[1:-1] + [(CW + 40, CH), (-40, CH)]), col)], sd("fmtn%d" % k), 0, 0))
    return stack(CW, CH, items, shadow=0.25)


def _pine(cx, base, h, col, seed):
    rng = np.random.default_rng(seed)
    items = [(R(cx - 14, base - h * 0.3, cx + 14, base, 6), (60, 46, 40))]
    for k in range(4):
        y = base - h * 0.25 - k * h * 0.2
        wdt = h * (0.36 - k * 0.07)
        items.append((P([(cx - wdt, y), (cx - wdt * 0.5, y - 20), (cx, y - h * 0.3), (cx + wdt * 0.5, y - 20), (cx + wdt, y)]), shade(col, 0.9 + 0.2 * rng.random())))
    return items


def _forest_main():
    items = []
    for k, (cx, h, col) in enumerate([(160, 620, (38, 70, 70)), (520, 520, (34, 62, 64)), (1700, 600, (40, 72, 72)), (2000, 480, (34, 62, 64))]):
        items.append(piece_at(CW, CH, _pine(cx, 930, h, col, sd("pine%d" % k)), sd("pinep%d" % k), 0, 0))
    # 山间小屋灶台与翻倒的铁镬
    items.append(piece_at(CW, CH, [
        (R(1180, 720, 1520, 930, 6), (112, 92, 80)),
        (P([(1150, 730), (1350, 610), (1550, 730)]), (86, 76, 72)),
        *[(L([(x, 640 + abs(x - 1350) * 0.45), (x, 726)], 2), (64, 56, 54), {"rough": False, "shadow": 0}) for x in range(1190, 1520, 18)],
        (R(1236, 780, 1336, 930, 4), (40, 30, 30)),
        (R(1380, 770, 1470, 840, 4), (60, 48, 46)),
        stitch_line([(1190, 740), (1510, 740)], (150, 130, 116), 2),
    ], sd("hut"), 0, 0))
    items.append(piece_at(CW, 240, [(R(-20, 30, CW + 20, 240, 0), (52, 64, 54)),
                                     stitch_line([(0, 44), (CW, 44)], (80, 96, 80), 2)], sd("fground"), 0, 900))
    items.append(piece_at(320, 160, [(E(20, 40, 300, 150), (32, 30, 34)), (E(60, 50, 260, 100), (54, 50, 54)),
                                     (E(30, 118, 70, 150), (110, 100, 96)), (E(240, 118, 290, 150), (110, 100, 96))], sd("wok"), 880, 820))
    return stack(CW, CH, items, shadow=0.3)


def _forest_fore():
    items = [piece_at(CW, 300, grass(300, -20, CW + 20, sd("fg"), (30, 60, 48), hmax=110), sd("fgrass"), 0, CH - 290)]
    items.append(piece_at(500, 900, [(R(160, 0, 330, 900, 30), (54, 42, 40)),
                                     *[(L([(190 + k * 30, 40), (186 + k * 30, 860)], 2.4), (40, 30, 30), {"rough": False, "shadow": 0}) for k in range(5)],
                                     (S([(330, 300), (450, 250), (480, 300), (340, 340)]), (54, 42, 40))], sd("ftrunk"), -150, 0))
    return stack(CW, CH, items, shadow=0.3)


def forest():
    return dict(far=cached("forest_far", _forest_far), main=cached("forest_main", _forest_main), fore=cached("forest_fore", _forest_fore))


# ====================================================== 剖面：左屋外夜 / 右屋内灯（敲门、开门、吹灯）
DOOR_X = 1000   # 墙的中线


def _cut_far():
    left = sky((24, 32, 66), (54, 66, 108), sd("csky"), w=DOOR_X, h=CH)
    items = [(left, (0, 0))]
    items.append(piece_at(220, 220, [(E(10, 10, 210, 210), (246, 236, 196))], sd("cmoon"), 140, 90, fringe=0))
    items.append(piece_at(DOOR_X, CH, [(S(ridge(700, 120, 5, sd("cr"), w=DOOR_X)[1:-1] + [(DOOR_X + 40, CH), (-40, CH)]), (36, 52, 72))], sd("cmtn"), 0, 0))
    # 屋内墙面（夯土墙）
    inner = build(CW - DOOR_X, CH, [(R(0, 0, CW - DOOR_X, CH, 0), (214, 180, 132)),
                                     *[(L([(0, y), (CW - DOOR_X, y + 6)], 2.4), (196, 160, 114), {"rough": False, "shadow": 0}) for y in range(80, 900, 90)]],
                  sd("innerwall"), ss=1, fringe=0)
    items.append((inner, (DOOR_X, 0)))
    return stack(CW, CH, items, shadow=0.2)


def _cut_main():
    items = []
    # 屋内：八仙桌、油灯、竹篮、窗花
    items.append(piece_at(CW, CH, [
        *lattice_window(1640, 260, 240, 220, (110, 74, 52), (250, 226, 170)),
        (P([(1760, 300), (1810, 370), (1760, 440), (1710, 370)]), (210, 60, 50)),
        (R(1450, 700, 1950, 730, 6), (120, 78, 54)),
        (R(1480, 730, 1510, 930, 4), (104, 66, 46)), (R(1890, 730, 1920, 930, 4), (104, 66, 46)),
        (R(1720, 590, 1760, 700, 6), (170, 130, 60)),
        (E(1690, 650, 1790, 700), (150, 110, 50)),
        (R(1500, 620, 1620, 700, 14), (196, 160, 96)),
        *[(L([(x, 624), (x, 696)], 2), (160, 124, 70), {"rough": False, "shadow": 0}) for x in range(1508, 1620, 12)],
        (S([(1500, 630), (1560, 560), (1620, 630)]), (170, 130, 76), {"clip": False}),
    ], sd("interior"), 0, 0))
    # 地面：左泥地夜色，右屋内地面
    items.append(piece_at(CW, 260, [(R(-20, 0, DOOR_X, 260, 0), (54, 60, 64)), (R(DOOR_X, 0, CW + 20, 260, 0), (168, 132, 98)),
                                     stitch_line([(DOOR_X + 10, 14), (CW, 14)], (196, 160, 120), 2)], sd("cground"), 0, 930))
    # 墙体剖面（中间），门洞在 y 520-930
    wall = (236, 228, 210)
    items.append(piece_at(220, CH, [
        (R(40, 0, 180, CH, 0), wall),
        (R(40, 0, 180, 60, 0), (104, 106, 116)),
        stitch_line([(60, 70), (60, 1100)], (210, 200, 184), 2),
    ], sd("wallcut"), DOOR_X - 110, -10))
    items.append(couplet(DOOR_X - 200, 530, 46, 300, "天增岁月人增寿", sd("ccl")))
    items.append(piece_at(300, 400, lantern(150, 100, 0.8), sd("clantern"), DOOR_X - 440, 300))
    return stack(CW, CH, items, shadow=0.3)


def door_piece():
    """可开合的门板（独立纸片）。"""
    w, h = 150, 420
    return build(w, h, [
        (R(0, 0, w, h, 6), (112, 72, 50)),
        (R(12, 14, w - 12, h / 2 - 8, 4), (134, 88, 60)),
        (R(12, h / 2 + 8, w - 12, h - 14, 4), (134, 88, 60)),
        stitch_line([(8, 8), (w - 8, 8), (w - 8, h - 8), (8, h - 8), (8, 8)], (86, 54, 38), 2),
        (E(w - 40, h / 2 - 12, w - 18, h / 2 + 10), (214, 170, 80)),
        (P([(30, 120), (60, 90), (90, 120), (60, 150)]), (200, 50, 44)),
    ], sd("door"), ss=2)


def bolt_piece():
    return build(110, 30, [(R(0, 6, 110, 24, 6), (150, 110, 70)), (E(80, 0, 110, 30), (120, 86, 56))], sd("bolt"), ss=2)


def cutaway():
    return dict(far=cached("cut_far", _cut_far), main=cached("cut_main", _cut_main), fore=None)


# ====================================================== 卧房（夜）
def _bed_far():
    items = [(sky((34, 40, 78), (48, 56, 96), sd("bsky")), (0, 0))]
    items.append(piece_at(CW, CH, [
        *lattice_window(300, 200, 300, 300, (40, 36, 60), (120, 140, 190)),
        (E(470, 240, 560, 330), (230, 230, 200)),
        *[(L([(x, 120), (x, 1000)], 3), (40, 46, 84), {"rough": False, "shadow": 0}) for x in range(700, 2100, 160)],
    ], sd("bedroomwall"), 0, 0, fringe=0.5))
    return stack(CW, CH, items, shadow=0.25)


def _bed_main():
    quilt = (40, 66, 126)
    items = [piece_at(CW, CH, [
        (R(240, 560, 1880, 760, 10), (82, 56, 50)),                 # 床架
        (R(220, 760, 260, 1000, 6), (70, 46, 42)), (R(1860, 760, 1900, 1000, 6), (70, 46, 42)),
        (R(220, 220, 260, 760, 6), (70, 46, 42)), (R(1860, 220, 1900, 760, 6), (70, 46, 42)),
        (R(220, 200, 1900, 240, 6), (82, 56, 50)),
    ], sd("bedframe"), 0, 0)]
    # 枕头
    items.append(piece_at(CW, CH, [(R(300, 520, 560, 600, 30), (214, 206, 224))], sd("pillow"), 0, 0))
    return stack(CW, CH, items, shadow=0.3)


def quilt_piece():
    """蓝印花布被子（客家常见的蓝靛扎染/印花纹样）。"""
    w, h = 1560, 300
    rng = np.random.default_rng(sd("quiltpat"))
    flowers = []
    for y in range(40, 280, 70):
        for x in range(40, 1540, 90):
            xx = x + (35 if (y // 70) % 2 else 0)
            for k in range(5):
                a = k * 2 * math.pi / 5
                flowers.append(E(xx + math.cos(a) * 12 - 7, y + math.sin(a) * 12 - 7, xx + math.cos(a) * 12 + 7, y + math.sin(a) * 12 + 7))
    return build(w, h, [
        (S([(0, 60), (400, 20), (900, 40), (1300, 10), (1560, 40), (1560, 300), (0, 300)]), (38, 62, 120)),
        (G(*flowers), (212, 220, 236), {"rough": False, "shadow": 0.15}),
        stitch_line([(10, 80), (400, 42), (900, 62), (1300, 32), (1550, 60)], (200, 210, 230), 2.4),
    ], sd("quilt"), ss=1)


def net_layer():
    """蚊帐：半透明纱。"""
    w, h = CW, CH
    arr = np.zeros((h, w, 4), np.float32)
    arr[..., :3] = (200, 210, 230)
    a = np.zeros((h, w), np.float32)
    a[230:760, 250:1870] = 0.10
    for x in range(250, 1870, 6):
        a[230:760, x] += 0.04
    arr[..., 3] = a * 255
    im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    for x in (250, 1866):
        d.line([(x, 230), (x + (40 if x < 1000 else -40), 760)], fill=(220, 226, 240, 90), width=8)
    return im


def bedroom():
    return dict(far=cached("bed_far", _bed_far), main=cached("bed_main", _bed_main), fore=None)


# ====================================================== 屋外院子（夜）+ 村口大樟树
TREE_X = 1560


def _yard_far():
    items = [(sky((26, 34, 70), (60, 72, 114), sd("ysky")), (0, 0))]
    items.append(piece_at(240, 240, [(E(10, 10, 230, 230), (246, 236, 196))], sd("ymoon"), 860, 80, fringe=0))
    for k, (y0, amp, col) in enumerate([(560, 160, (44, 58, 88)), (640, 120, (36, 54, 70))]):
        pts = ridge(y0, amp, 8 + k * 3, sd("yridge%d" % k))
        items.append(piece_at(CW, CH, [(S(pts[1:-1] + [(CW + 40, CH), (-40, CH)]), col)], sd("ymtn%d" % k), 0, 0))
    return stack(CW, CH, items, shadow=0.25)


def _yard_main():
    wall, tile = (170, 170, 186), (62, 64, 80)
    items = [piece_at(CW, CH, [
        (R(-40, 520, 700, 930, 6), wall),
        *roof(-40, 700, 480, 50, tile, sd("yroof")),
        (R(340, 600, 560, 930, 8), (60, 42, 36)),
        (R(356, 616, 450, 924, 4), (84, 58, 44)), (R(456, 616, 548, 924, 4), (84, 58, 44)),
        *lattice_window(80, 640, 120, 120, (50, 40, 40), (250, 200, 120)),
    ], sd("yhouse"), 0, 0)]
    items.append(couplet(290, 620, 40, 250, "天增岁月人增寿", sd("ycl1")))
    items.append(couplet(574, 620, 40, 250, "春满乾坤福满门", sd("ycl2")))
    # 大樟树（风水树，树干系红布）
    trunk_col = (88, 66, 56)
    items.append(piece_at(CW, CH, [
        (S([(TREE_X - 110, 940), (TREE_X - 70, 700), (TREE_X - 80, 420), (TREE_X - 30, 260), (TREE_X + 50, 260), (TREE_X + 80, 420), (TREE_X + 70, 700), (TREE_X + 130, 940)]), trunk_col),
        (S([(TREE_X + 40, 470), (TREE_X + 260, 400), (TREE_X + 470, 380), (TREE_X + 480, 420), (TREE_X + 260, 450), (TREE_X + 60, 520)]), trunk_col),   # 横枝
        (S([(TREE_X - 50, 430), (TREE_X - 260, 330), (TREE_X - 300, 350), (TREE_X - 60, 480)]), trunk_col),
        *[(L([(TREE_X - 40 + k * 26, 300), (TREE_X - 50 + k * 30, 920)], 2.4), (70, 52, 44), {"rough": False, "shadow": 0}) for k in range(4)],
        (R(TREE_X - 84, 720, TREE_X + 84, 760, 6), (200, 44, 40)),
        (S([(TREE_X + 60, 740), (TREE_X + 120, 790), (TREE_X + 96, 820), (TREE_X + 50, 770)]), (200, 44, 40)),
    ], sd("camphor"), 0, 0))
    items.append(piece_at(CW, 280, [(R(-20, 0, CW + 20, 280, 0), (70, 76, 70)),
                                     stitch_line([(0, 14), (CW, 14)], (96, 104, 96), 2)], sd("yground"), 0, 924))
    return stack(CW, CH, items, shadow=0.3)


def _yard_canopy():
    """樟树树冠（单独一层，盖在阿姊身后但在天空前）"""
    items = []
    rng = np.random.default_rng(sd("canopy"))
    blobs = []
    for k in range(14):
        cx = TREE_X + rng.integers(-520, 560)
        cy = 240 + rng.integers(-150, 140)
        r = 120 + rng.integers(0, 90)
        blobs.append(E(cx - r, cy - r * 0.8, cx + r, cy + r * 0.8))
    items.append(piece_at(CW, CH, [(G(*blobs), (34, 70, 56))], sd("canopy1"), 0, -60))
    blobs2 = []
    for k in range(9):
        cx = TREE_X + rng.integers(-420, 460)
        cy = 200 + rng.integers(-120, 100)
        r = 80 + rng.integers(0, 60)
        blobs2.append(E(cx - r, cy - r * 0.8, cx + r, cy + r * 0.8))
    items.append(piece_at(CW, CH, [(G(*blobs2), (46, 88, 68))], sd("canopy2"), 0, -60))
    return stack(CW, CH, items, shadow=0.3)


def _yard_fore():
    return stack(CW, CH, [piece_at(CW, 260, grass(260, -20, CW + 20, sd("yg"), (40, 70, 56), hmax=90), sd("ygrass"), 0, CH - 250)], shadow=0.3)


def jar_piece():
    w, h = 220, 240
    return build(w, h, [
        (S([(40, 20), (180, 20), (214, 110), (190, 220), (30, 220), (6, 110)]), (122, 74, 46)),
        (R(30, 6, 190, 34, 10), (96, 58, 38)),
        (S([(60, 60), (100, 50), (92, 170), (56, 160)]), (150, 98, 64)),
        stitch_line([(20, 120), (110, 132), (200, 120)], (170, 120, 80), 2),
    ], sd("jar"), ss=2)


def pot_piece():
    w, h = 210, 120
    return build(w, h, [
        (S([(10, 30), (200, 30), (180, 90), (105, 112), (30, 90)]), (40, 38, 42)),
        (E(4, 20, 206, 46), (64, 60, 64)),
        (E(20, 24, 190, 42), (236, 176, 60)),
        (L([(0, 34), (-6, 20)], 6), (40, 38, 42), {"clip": False}),
    ], sd("pot"), ss=2)


def yard():
    return dict(far=cached("yard_far", _yard_far), main=cached("yard_main", _yard_main),
                canopy=cached("yard_canopy", _yard_canopy), fore=cached("yard_fore", _yard_fore))


# ====================================================== 放射纸背景（反转瞬间）
def burst_layer(cx, cy):
    def mk():
        im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        n = 18
        cols = [(246, 196, 64), (232, 92, 52)]
        items = []
        for k in range(n):
            a0 = 2 * math.pi * k / n
            a1 = 2 * math.pi * (k + 0.5) / n
            items.append((P([(cx, cy), (cx + math.cos(a0) * 2600, cy + math.sin(a0) * 2600), (cx + math.cos(a1) * 2600, cy + math.sin(a1) * 2600)]), cols[k % 2]))
        base = [(R(0, 0, CW, CH, 0), (236, 130, 60))] + items + [(E(cx - 260, cy - 260, cx + 260, cy + 260), (252, 230, 150))]
        return build(CW, CH, base, sd("burst"), ss=1, fringe=0)
    return cached("burst", mk)
