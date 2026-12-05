"""纸艺质感库：纸纤维纹理、撕纸毛边、浅色毛口、层间内投影、关节纸片。"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
from timeline import SEED

import os as _os


def _find_font(env, cands):
    """字体：先看环境变量，再按常见路径找（Linux / macOS / Windows）。"""
    if _os.environ.get(env):
        return _os.environ[env]
    for c in cands:
        c = _os.path.expanduser(c)
        if _os.path.exists(c):
            return c
    raise FileNotFoundError("找不到中文字体，请设置环境变量 %s 指向一个 .ttc/.ttf/.otf" % env)


FONT_SANS = _find_font("BG_FONT_SANS", ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "~/Library/Fonts/NotoSansCJKsc-Regular.otf",
                                         "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc", "C:/Windows/Fonts/msyh.ttc"])
FONT_BLACK = _find_font("BG_FONT_BLACK", ["/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", "~/Library/Fonts/NotoSansCJKsc-Black.otf",
                                           "/System/Library/Fonts/PingFang.ttc", "C:/Windows/Fonts/msyhbd.ttc"])
FONT_SERIF = _find_font("BG_FONT_SERIF", ["/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", "~/Library/Fonts/NotoSerifCJKsc-Bold.otf",
                                           "/System/Library/Fonts/Supplemental/Songti.ttc", "C:/Windows/Fonts/simsun.ttc"])


def _ttc_index(path, want="SC"):
    for i in range(10):
        try:
            f = ImageFont.truetype(path, 20, index=i)
        except Exception:
            break
        if want in " ".join(f.getname()):
            return i
    return 0


_IDX = {}


def font(path, size):
    if path not in _IDX:
        _IDX[path] = _ttc_index(path)
    return ImageFont.truetype(path, size, index=_IDX[path])


# ------------------------------------------------------------------ noise
def value_noise(w, h, cell, rng):
    gw, gh = max(2, w // cell + 3), max(2, h // cell + 3)
    g = rng.random((gh, gw)).astype(np.float32)
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((gw * cell, gh * cell), Image.BICUBIC)
    ox, oy = rng.integers(0, cell), rng.integers(0, cell)
    return np.asarray(im, np.float32)[oy:oy + h, ox:ox + w] / 255.0


def fbm(w, h, rng, cells=(64, 24, 8, 3), amps=(0.45, 0.3, 0.17, 0.08)):
    out = np.zeros((h, w), np.float32)
    for c, a in zip(cells, amps):
        out += a * value_noise(w, h, c, rng)
    return out


# ------------------------------------------------------------------ 纸纤维纹理（全片共用一张）
_TEX = None


def paper_tex():
    """2048² 灰度纹理，均值≈1，用于乘到颜色上。"""
    global _TEX
    if _TEX is None:
        rng = np.random.default_rng(SEED)
        n = 2048
        t = fbm(n, n, rng, cells=(160, 40, 9, 2), amps=(0.35, 0.3, 0.2, 0.15))
        t = (t - t.mean()) / (t.std() + 1e-6)
        fib = Image.new("L", (n, n), 0)
        d = ImageDraw.Draw(fib)
        for _ in range(9000):
            x, y = rng.random() * n, rng.random() * n
            a = rng.random() * math.pi
            L = 6 + rng.random() * 26
            pts = [(x, y)]
            for k in range(3):
                a += (rng.random() - 0.5) * 0.8
                x += math.cos(a) * L / 3
                y += math.sin(a) * L / 3
                pts.append((x, y))
            d.line(pts, fill=int(60 + rng.random() * 120), width=1)
        fib = np.asarray(fib.filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255
        speck = rng.random((n, n)).astype(np.float32)
        speck = np.asarray(Image.fromarray((speck * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255
        mott = fbm(n, n, rng, cells=(60, 18), amps=(0.6, 0.4))
        _TEX = 1.0 + 0.04 * t + 0.07 * (mott - 0.5) + 0.09 * (speck - 0.5) + 0.07 * fib
    return _TEX


def tex_patch(w, h, seed):
    T = paper_tex()
    rng = np.random.default_rng(seed)
    n = T.shape[0]
    if w > n or h > n:
        reps = (h // n + 1, w // n + 1)
        T = np.tile(T, reps)
        n0, n1 = T.shape
        ox, oy = rng.integers(0, n1 - w + 1), rng.integers(0, n0 - h + 1)
    else:
        ox, oy = rng.integers(0, n - w + 1), rng.integers(0, n - h + 1)
    return T[oy:oy + h, ox:ox + w]


# ------------------------------------------------------------------ 平滑曲线
def smooth(pts, closed=True, n=10):
    """Catmull-Rom 样条把控制点变成平滑轮廓。"""
    P = [tuple(p) for p in pts]
    out = []
    m = len(P)
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        p0 = P[(i - 1) % m] if closed else P[max(i - 1, 0)]
        p1 = P[i]
        p2 = P[(i + 1) % m] if closed else P[i + 1]
        p3 = P[(i + 2) % m] if closed else P[min(i + 2, m - 1)]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(P[-1])
    return out


# ------------------------------------------------------------------ 形状描述（用 1x 坐标，内部按 ss 放大）
def E(x0, y0, x1, y1):
    return ("ellipse", (x0, y0, x1, y1))


def P(pts):
    return ("poly", list(pts))


def S(pts):
    """平滑闭合曲线"""
    return ("poly", smooth(pts))


def R(x0, y0, x1, y1, r):
    return ("rrect", (x0, y0, x1, y1, r))


def L(pts, w, closed=False):
    """粗线（例如发丝、睫毛、褶线）"""
    return ("line", (smooth(pts, closed=False, n=8) if len(pts) > 2 else list(pts), w))


def G(*shapes):
    return ("group", shapes)


def _draw_shape(d, sh, s, fill=255):
    kind, a = sh
    if kind == "ellipse":
        d.ellipse([v * s for v in a], fill=fill)
    elif kind == "poly":
        d.polygon([(x * s, y * s) for x, y in a], fill=fill)
    elif kind == "rrect":
        x0, y0, x1, y1, r = a
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], r * s, fill=fill)
    elif kind == "line":
        pts, w = a
        d.line([(x * s, y * s) for x, y in pts], fill=fill, width=max(1, int(w * s)), joint="curve")
        r = w * s / 2
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x * s - r, y * s - r, x * s + r, y * s + r], fill=fill)
    elif kind == "group":
        for sub in a:
            _draw_shape(d, sub, s, fill)


def shape_mask(w, h, shape, ss):
    m = Image.new("L", (w * ss, h * ss), 0)
    _draw_shape(ImageDraw.Draw(m), shape, ss)
    return m


def roughen(mask_ss, rng, ss, amp=1.0, fine=True):
    """撕纸毛边：轻微模糊 + 噪声 + 阈值；amp 为 1x 像素下的毛边幅度。"""
    if amp <= 0:
        return mask_ss
    w, h = mask_ss.size
    m = np.asarray(mask_ss.filter(ImageFilter.GaussianBlur(amp * ss * 0.9)), np.float32) / 255
    nz = value_noise(w, h, max(2, int(1.4 * ss)), rng) * 0.55 + value_noise(w, h, max(3, int(6 * ss)), rng) * 0.45
    m = m + (nz - 0.5) * 0.7
    return Image.fromarray(((m > 0.5) * 255).astype(np.uint8))


def down(im_ss, ss):
    if ss == 1:
        return im_ss
    return im_ss.resize((im_ss.width // ss, im_ss.height // ss), Image.LANCZOS)


# ------------------------------------------------------------------ 纸片构建
def build(w, h, layers, seed, ss=2, edge=1.1, fringe=0.9, fringe_col=None,
          inner=0.22, layer_shadow=0.32, tex=True, clip_default=True):
    """layers: [(shape, color, opts)]；第一层为底形，其余层叠在其上并被底形裁切。
    opts: rough(默认True), clip(默认True), shadow(层投影强度), alpha, tex
    返回 RGBA（1x）。"""
    rng = np.random.default_rng(seed)
    W2, H2 = w * ss, h * ss
    canvas = np.zeros((H2, W2, 4), np.float32)
    base_alpha = None
    for i, layer in enumerate(layers):
        shape, col = layer[0], layer[1]
        o = layer[2] if len(layer) > 2 else {}
        if o.get("ghost"):
            base_alpha = np.ones((H2, W2), np.float32)
            continue
        m = shape_mask(w, h, shape, ss)
        if o.get("rough", True):
            m = roughen(m, rng, ss, amp=o.get("edge", edge))
        a = np.asarray(m, np.float32) / 255 * o.get("alpha", 1.0)
        if base_alpha is None:
            base_alpha = a.copy()
            if fringe > 0 and i == 0:   # 浅色撕边毛口：底形外圈多一层更大的浅纸
                fm = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(int(fringe * ss) * 2 + 1))
                fm = roughen(fm, rng, ss, amp=edge * 1.3)
                fa = np.asarray(fm, np.float32) / 255
                fcol = fringe_col if fringe_col is not None else tuple(int(c * 0.55 + 255 * 0.45) for c in layers[0][1])
                fc = np.array(fcol, np.float32) / 255
                canvas[..., :3] = fc * fa[..., None]
                canvas[..., 3] = fa
                base_alpha = np.maximum(base_alpha, fa)
        else:
            if o.get("clip", clip_default):
                a = a * (base_alpha > 0.5)
            sh = o.get("shadow", layer_shadow)
            if sh > 0:   # 本层在下层上的内投影
                sm = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6 * ss))
                sm = np.asarray(sm, np.float32) / 255
                sm = np.roll(np.roll(sm, int(1.5 * ss), 0), int(1.0 * ss), 1) * sh
                sm = sm * canvas[..., 3]
                canvas[..., :3] *= (1 - sm[..., None])
        c = np.array(col, np.float32) / 255
        ca = canvas[..., 3]
        out_a = a + ca * (1 - a)
        canvas[..., :3] = (c * a[..., None] + canvas[..., :3] * ca[..., None] * (1 - a[..., None])) / np.maximum(out_a, 1e-6)[..., None]
        canvas[..., 3] = out_a
    im = Image.fromarray((np.clip(canvas, 0, 1) * 255).astype(np.uint8), "RGBA")
    im = down(im, ss)
    arr = np.asarray(im, np.float32)
    A = arr[..., 3] / 255
    if inner > 0:   # 纸片边缘内侧略暗（纸厚度）
        b = np.asarray(Image.fromarray((A * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
        dark = np.clip((A - b) * 2.2, 0, 1) * inner
        arr[..., :3] *= (1 - 0.5 * dark[..., None])
        b2 = np.asarray(Image.fromarray((A * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)), np.float32) / 255
        arr[..., :3] *= (0.93 + 0.1 * np.clip(b2, 0, 1))[..., None]   # 毛毡中心略鼓、边缘略暗
    if tex:
        arr[..., :3] *= tex_patch(w, h, seed)[..., None]
    arr = np.clip(arr, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def drop_shadow(im, blur=6, opacity=0.35, grow=0):
    a = im.getchannel("A")
    if grow:
        a = a.filter(ImageFilter.MaxFilter(grow * 2 + 1))
    pad = int(blur * 3)
    big = Image.new("L", (im.width + 2 * pad, im.height + 2 * pad), 0)
    big.paste(a, (pad, pad))
    big = big.filter(ImageFilter.GaussianBlur(blur))
    big = big.point(lambda v: int(v * opacity))
    sh = Image.new("RGBA", big.size, (25, 15, 10, 0))
    sh.putalpha(big)
    return sh, pad


class Piece:
    """一张可动纸片：图像 + 关节点 + 预计算投影。"""

    def __init__(self, img, pivot, name=""):
        self.img = img
        self.pivot = pivot
        self.name = name
        self.sh_small, self.pad_small = drop_shadow(img, blur=2.5, opacity=0.38)
        self.sh_big, self.pad_big = drop_shadow(img, blur=9, opacity=0.33, grow=2)

    def scaled(self, k):
        if abs(k - 1) < 1e-3:
            return self
        im = self.img.resize((max(1, int(self.img.width * k)), max(1, int(self.img.height * k))), Image.LANCZOS)
        return Piece(im, (self.pivot[0] * k, self.pivot[1] * k), self.name)

    def flipped(self):
        im = self.img.transpose(Image.FLIP_LEFT_RIGHT)
        return Piece(im, (self.img.width - self.pivot[0], self.pivot[1]), self.name)


def rot_vec(dx, dy, deg):
    """图像坐标(y向下)中，逆时针(视觉)旋转 deg 度。"""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return dx * c + dy * s, -dx * s + dy * c


def place(dst, im, pivot, at, deg, alpha=1.0):
    """把 im 绕其 pivot 旋转 deg 后，使 pivot 落在 dst 的 at 处。"""
    if abs(deg) > 0.05:
        cx, cy = im.width / 2, im.height / 2
        r = im.rotate(deg, resample=Image.BICUBIC, expand=True)
        dx, dy = rot_vec(pivot[0] - cx, pivot[1] - cy, deg)
        px, py = r.width / 2 + dx, r.height / 2 + dy
    else:
        r, px, py = im, pivot[0], pivot[1]
    if alpha < 0.999:
        r = r.copy()
        r.putalpha(r.getchannel("A").point(lambda v: int(v * alpha)))
    x, y = int(round(at[0] - px)), int(round(at[1] - py))
    sx, sy = max(-x, 0), max(-y, 0)
    ex, ey = min(r.width, dst.width - x), min(r.height, dst.height - y)
    if ex <= sx or ey <= sy:
        return
    dst.alpha_composite(r.crop((sx, sy, ex, ey)), (max(x, 0), max(y, 0)))


# ------------------------------------------------------------------ 文字纸片
def text_piece(text, size, col, back, seed, path=FONT_BLACK, pad=34, stroke=0):
    f = font(path, size)
    bb = f.getbbox(text)
    w, h = bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2
    rng = np.random.default_rng(seed)
    # 背衬：不规则撕纸
    pts = []
    n = 14
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = 0.92 + rng.random() * 0.12
        pts.append((w / 2 + math.cos(a) * w / 2 * rr * 0.98, h / 2 + math.sin(a) * h / 2 * rr * 0.98))
    back_im = build(w, h, [(S(pts), back)], seed, ss=2, fringe=2.0)
    tm = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(tm).text(((pad - bb[0]) * 2, (pad - bb[1]) * 2), text, font=font(path, size * 2), fill=255)
    tm = roughen(tm, rng, 2, amp=0.8)
    txt = Image.new("RGBA", tm.size, col + (255,))
    txt.putalpha(tm)
    txt = down(txt, 2)
    sh, p = drop_shadow(txt, blur=2, opacity=0.45)
    back_im.alpha_composite(sh.crop((p - 2, p - 3, p - 2 + w, p - 3 + h)))
    back_im.alpha_composite(txt)
    arr = np.asarray(back_im, np.float32)
    arr[..., :3] *= tex_patch(w, h, seed + 7)[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
