"""The Widez face print (0.2.0): the flat artwork that tools/render_pedal.py lays on the 3D box.

    python tools/face_paint.py
writes, into tools/chassis/:
    face.png         the colour (keys' number boxes unlit)
    face_down.png    the same with all four number boxes lit (for the pushed-in key patches)
    face_metal.png   white where the paint has chipped to the die-cast metal
    face_height.png  the rubber pad's relief (its lip and the moulded Greasy.wtf mark) and the chips

The same face as 0.1.x, after the reference photo (briefs/Widez-ref, never shipped): satin pale lilac, the black
control panel (CHECK, numbered boxes, MODE SELECTOR, OUTPUT B), OUTPUT A (MONO), INPUT, the Widez wordmark in our own
drawn letterforms, WZ-2, and the rubber pad with the Greasy.wtf mark where the maker's logo would sit. No maker name,
logo or product name. Everything is drawn from code with fixed seeds. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 6                                        # texture pixels per face unit
SS = 4
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")          # OFL
FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")                # OFL
OUT = os.path.join(HERE, "chassis")

LILAC = (155, 135, 188)                      # the body paint (the 3D walls use the same colour)
PANEL = (10, 10, 10)
PRINT_W = (232, 228, 218)
PRINT_K = (7, 5, 12)
RUBBER = (23, 23, 24)


def var_font(path, size, weight):
    f = ImageFont.truetype(path, int(round(size * K)))
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def mont(size, weight=800):
    return var_font(FONT_MONT, size, weight)


def jura(size, weight=700):
    return var_font(FONT_JURA, size, weight)


def P(*v):
    return [a * K for a in v]


def text(im, xy, s, fnt, fill, track=0.2, anchor="mm", xs=0.88, stroke=0.0):
    """Tracked text in face units, set a little narrow (xs); returns its width in face units."""
    tmp = ImageDraw.Draw(Image.new("L", (4, 4)))
    st = int(round(stroke * K))
    widths = [tmp.textlength(ch, font=fnt) + 2 * st for ch in s]
    total = sum(widths) + track * K / xs * (len(s) - 1)
    asc, desc = fnt.getmetrics()
    th = asc + desc
    pad = 4 * K
    m = Image.new("L", (int(total) + 2 * pad, th + 2 * pad), 0)
    d = ImageDraw.Draw(m)
    x = pad
    for ch, w_ in zip(s, widths):
        d.text((x + st, pad), ch, font=fnt, fill=255, stroke_width=st, stroke_fill=255)
        x += w_ + track * K / xs
    out_w = total * xs
    m = m.resize((int(round(m.width * xs)), m.height), Image.LANCZOS)
    x0 = xy[0] * K - out_w / 2 if anchor[0] == "m" else (xy[0] * K - out_w if anchor[0] == "r" else xy[0] * K)
    y0 = xy[1] * K - th / 2
    ink = Image.new("RGBA", m.size, tuple(fill) + (255,))
    ink.putalpha(m)
    im.alpha_composite(ink, (int(round(x0 - pad * xs)), int(round(y0 - pad))))
    return out_w / K


def arrow_left(im, x, y, s=1.0, col=PRINT_K):
    """The pedal's jack arrow: a heavy shaft and a chevron head with round ends."""
    d = ImageDraw.Draw(im)
    L, hh = 26 * s, 9.5 * s
    ws, wh = 4.6 * s, 5.6 * s
    d.line(P(x + 2, y, x + L, y), fill=col, width=int(round(ws * K)))
    d.line(P(x + hh, y - hh, x, y, x + hh, y + hh), fill=col, width=int(round(wh * K)), joint="curve")
    for ex, ey in ((x + hh, y - hh), (x + hh, y + hh), (x, y)):
        d.ellipse(P(ex - wh / 2, ey - wh / 2, ex + wh / 2, ey + wh / 2), fill=col)


def boxed(im, x, y, ch, light, size, hw, hh):
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(P(x - hw, y - hh, x + hw, y + hh), radius=4 * K, fill=PRINT_W if light else PRINT_K)
    text(im, (x, y), ch, mont(size), PANEL if light else LILAC, 0, xs=1.0)


def _arc(cx, cy, r, a0, a1, n=18):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def wordmark(scale=1.0):
    """'Widez' as an L mask plus the baseline's y inside it: a heavy rounded geometric like the pedal's own, stroked
    from centre lines (no font has it)."""
    s = SS
    A, X, t, g = 60.0 * scale, 44.0 * scale, 8.5 * scale, 11.5 * scale
    r = 13.0 * scale
    top, xt, base = t / 2, A - X + t / 2, A - t / 2
    paths, dots = [], []
    x = t / 2
    cw = 64.0 * scale
    paths.append([(x, top), (x + cw * 0.235, base), (x + cw * 0.5, top + (base - top) * 0.30), (x + cw * 0.765, base), (x + cw, top)])
    x += cw + t + g * 0.75
    paths.append([(x, xt), (x, base)])
    dots.append((x, t * 0.60, t * 0.60))
    x += t + g
    bw = 39.0 * scale
    xa, xb = x, x + bw
    paths.append([(xb, xt + r)] + _arc(xb - r, xt + r, r, 0, -90) + _arc(xa + r, xt + r, r, -90, -180)
                 + _arc(xa + r, base - r, r, 180, 90) + _arc(xb - r, base - r, r, 90, 0) + [(xb, xt + r)])
    paths.append([(xb, top), (xb, base)])
    x = xb + t + g
    bw = 41.0 * scale
    xa, xb = x, x + bw
    ym = (xt + base) / 2
    paths.append([(xa, ym), (xb, ym), (xb, xt + r)] + _arc(xb - r, xt + r, r, 0, -90) + _arc(xa + r, xt + r, r, -90, -180)
                 + _arc(xa + r, base - r, r, 180, 90) + [(xb - 1.0 * scale, base)])
    x = xb + t + g
    zw = 36.0 * scale
    paths.append([(x, xt), (x + zw, xt), (x, base), (x + zw, base)])
    x += zw + t / 2
    w, h = int(math.ceil(x)) + 2, int(math.ceil(A)) + 2
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    rr = t * s / 2
    for pts in paths:
        q = [(px * s, py * s) for (px, py) in pts]
        d.line(q, fill=255, width=int(round(t * s)), joint="curve")
        for (px, py) in q:
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=255)
    for (px, py, pr) in dots:
        d.ellipse([(px - pr) * s, (py - pr) * s, (px + pr) * s, (py + pr) * s], fill=255)
    return m.resize((w, h), Image.LANCZOS), A


def noise(w, h, seed, cell):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (max(2, int(h / cell) + 1), max(2, int(w / cell) + 1))).astype(np.float32)
    im = Image.fromarray(np.clip(n * 40 + 128, 0, 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    return (np.asarray(im, np.float32) - 128) / 40


def chips(seed=69):
    """The flakes where the paint has worn to the metal: (polygon, rim polygon, pale rim or not) in texture pixels."""
    rng = random.Random(seed)
    out = []
    for (cx_, cy_, r, rim) in G.CHIPS:
        cx, cy, r = cx_ * G.FW * K, cy_ * G.FH * K, r * K * 1.8
        n = rng.randint(11, 15)
        a0 = rng.uniform(0, 6.28)
        sq = rng.uniform(0.55, 0.9)
        poly = [(math.cos(a0 + 6.283 * k / n) * r * rng.uniform(0.50, 1.0),
                 math.sin(a0 + 6.283 * k / n) * r * sq * rng.uniform(0.50, 1.0)) for k in range(n)]
        out.append(([(cx + x, cy + y) for x, y in poly],
                    [(cx + x * 1.28 + K * 0.3, cy + y * 1.28 + K * 0.3) for x, y in poly] if rim
                    else [(cx + x - K * 0.7, cy + y - K * 0.7) for x, y in poly], rim))
    return out


def key_box(u, lit, im):
    """One numbered box above a key; lit = that mode is selected."""
    v, h = G.BOX_V, G.BOX_HALF
    idx = G.KEY_CX.index(u)
    cream = (246, 240, 222)
    if lit:
        glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(P(u - h - 1, v - h - 1, u + h + 1, v + h + 1), radius=5 * K,
                                               fill=(255, 236, 188, 190))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(2.6 * K)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(P(u - h, v - h, u + h, v + h), radius=4 * K, fill=cream if lit else None,
                        outline=cream if lit else PRINT_W, width=int(2.0 * K))
    text(im, (u, v), str(idx + 1), mont(16), PANEL if lit else PRINT_W, 0, xs=1.0)


def paint(lit):
    W_, H_ = G.FW * K, G.FH * K
    arr = np.zeros((H_, W_, 3), np.float32) + np.array(LILAC, np.float32)
    arr += noise(W_, H_, 70, 1.5 * K)[:, :, None] * 1.2
    arr += noise(W_, H_, 71, 34 * K)[:, :, None] * 3.4          # blotchy satin, like aged paint
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    metal = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(metal)
    d = ImageDraw.Draw(im)
    for poly, rimpoly, rim in chips():
        d.polygon(rimpoly, fill=(202, 194, 218) if rim else (96, 84, 124))
        d.polygon(poly, fill=(104, 101, 100))
        md.polygon(poly, fill=255)

    # --- the black control panel -------------------------------------------------------------------------------
    x0, y0, x1, y1 = G.PANEL
    pm = Image.new("L", im.size, 0)
    ImageDraw.Draw(pm).rounded_rectangle(P(x0, y0, x1, y1), radius=6 * K, fill=255)
    pa = np.zeros((H_, W_, 3), np.float32) + np.array(PANEL, np.float32)
    pa += noise(W_, H_, 3, 1.2 * K)[:, :, None] * 1.2
    im.paste(Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), pm)

    text(im, (G.LED[0], 0.0295 * G.FH), "CHECK", mont(16.5), PRINT_W, 0.5)
    for u in G.KEY_CX:
        key_box(u, lit, im)
    by, bh, mcx = 0.2205 * G.FH, 7, 0.4975 * G.FW
    tw = text(im, (mcx, by), "MODE SELECTOR", mont(15.5), PRINT_W, 0.2, xs=0.80)
    d = ImageDraw.Draw(im)
    for a, b in ((0.196 * G.FW, mcx - tw / 2 - 5), (mcx + tw / 2 + 5, 0.799 * G.FW)):
        d.rectangle(P(a, by - bh, b, by + bh), fill=(228, 224, 214))
    yb = 0.2610 * G.FH
    arrow_left(im, 0.104 * G.FW, yb, 1.0, PRINT_W)
    w = text(im, (0.196 * G.FW, yb), "OUTPUT", mont(21), PRINT_W, 0.2, "lm")
    boxed(im, 0.196 * G.FW + w + 19, yb, "B", True, 19, 12, 13)

    # --- lower body print (black on the paint) -----------------------------------------------------------------
    ya = 0.413 * G.FH
    arrow_left(im, 0.050 * G.FW, ya, 1.1)
    wa = text(im, (0.147 * G.FW, ya), "OUTPUT", mont(23), PRINT_K, 0.2, "lm")
    boxed(im, 0.147 * G.FW + wa + 21, ya, "A", False, 20, 13, 14)
    ar = 0.950 * G.FW
    arrow_left(im, ar - 27, ya, 1.1)
    text(im, (ar - 36, ya), "INPUT", mont(23), PRINT_K, 0.2, "rm")
    text(im, (0.147 * G.FW + wa / 2, 0.453 * G.FH), "(MONO)", mont(16), PRINT_K, 0.3)

    wm, cap = wordmark(float(K))
    wx0 = int(round(0.5 * G.FW * K - wm.width / 2))
    base_y = 0.594 * G.FH
    ink = Image.new("RGBA", wm.size, PRINT_K + (255,))
    ink.putalpha(wm)
    im.alpha_composite(ink, (wx0, int(round(base_y * K - cap))))
    text(im, ((wx0 + wm.width) / K + 1, base_y + 20), "WZ-2", jura(27), PRINT_K, 0.8, "rm", xs=1.0, stroke=0.66)

    # --- the rubber pad: charcoal, a raised lip, the Greasy.wtf mark moulded in --------------------------------
    px0, py0, px1, py1 = G.PAD
    pm = Image.new("L", im.size, 0)
    ImageDraw.Draw(pm).rounded_rectangle(P(px0, py0, px1, py1), radius=15 * K, fill=255)
    ra = np.zeros((H_, W_, 3), np.float32) + np.array(RUBBER, np.float32)
    ra += noise(W_, H_, 5, 1.1 * K)[:, :, None] * 2.6
    mk = gc_mark.mask(int(0.68 * (px1 - px0) * K))
    lm = Image.new("L", im.size, 0)
    lm.paste(mk, (int((px0 + px1) / 2 * K - mk.width / 2), int((py0 + 0.32 * (py1 - py0)) * K - mk.height / 2)))
    ma = np.asarray(lm, np.float32)[:, :, None] / 255.0
    ra = ra * (1 - ma) + (ra + 20.0) * ma                        # the moulding's top is rubbed a little paler
    halo = np.asarray(ImageChops.offset(lm, K, int(1.6 * K)).filter(ImageFilter.GaussianBlur(1.6 * K)), np.float32)[:, :, None] / 255.0
    ra -= halo * (1 - ma) * 13.0
    im.paste(Image.fromarray(np.clip(ra, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), pm)

    # relief: 128 = flat
    h = Image.new("L", im.size, 128)
    hd = ImageDraw.Draw(h)
    hd.rounded_rectangle(P(px0 + 5, py0 + 5, px1 - 5, py1 - 5), radius=11 * K, outline=178, width=int(3.0 * K))
    h.paste(255, (0, 0), lm)
    for poly, _, _ in chips():
        hd.polygon(poly, fill=84)
    h = h.filter(ImageFilter.GaussianBlur(0.8 * K))
    return im.convert("RGB"), metal.filter(ImageFilter.GaussianBlur(0.3 * K)), h


def main():
    os.makedirs(OUT, exist_ok=True)
    face, metal, height = paint(False)
    face.save(os.path.join(OUT, "face.png"), optimize=True)
    metal.save(os.path.join(OUT, "face_metal.png"), optimize=True)
    height.save(os.path.join(OUT, "face_height.png"), optimize=True)
    paint(True)[0].save(os.path.join(OUT, "face_down.png"), optimize=True)
    print("face.png %dx%d" % face.size)


if __name__ == "__main__":
    main()
