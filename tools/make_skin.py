#!/usr/bin/env python3
"""Widez skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page (0.2.0): a path-traced 3D plate of the pedal (tools/render_pedal.py, face_paint.py, face_geom.py; after
the reference photo, briefs/Widez-ref/) standing on a butcher-block desk, with room round it: a satin pale-lilac compact
enclosure with chipped paint, the black control panel, four cream push keys in real slots (one pushed in, its number box
lit; touch keys), the CHECK lamp, jacks, thumbscrew, and the raised rubber pad with the Greasy.wtf mark moulded in. The
checked-in results are in tools/chassis/, so the build never needs Blender. The hammerhead mascot lives on BENT only.

On the right, the deck (ours, labelled so): three Q-Link columns in the pedal's own black-panel style,
  A  WIDEN      Mode, Voice, Depth, Mix
  B  MID / SIDE Width, Mid, Side, Side Tone
  C  OUTPUT     Bass Mono, Level, Mono Check, Effect
and a field card (THE FIELD: a goniometer cloud per mode), a width readout and a stomp key. The face's keys turn the
modes (touch), and the whole rubber pad is the pedal switch.

BENT: the circuit-bent BBD board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link
columns: Clock, Hiss, Squeeze, Flip | Rust, Feed, Chip, BEND.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws live values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402
from knob_indent_line import indent_line_strip  # noqa: E402  house asset (handbook shared/)

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")          # OFL
CHASSIS = os.path.join(HERE, "chassis")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/widez_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Mode", "Engage", "Voice", "Depth", "Width", "Mid", "Side", "Side Tone", "Bass Mono", "Mix",
          "Mono Check", "Clock", "Hiss", "Squeeze", "Flip", "Rust", "Feed", "Chip", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Mode": ["1", "2", "3", "4"], "Voice": ["Pedal", "Rack"], "Chip": ["Stock", "Steps", "Dice"]}
BOOLS = ["Engage", "Mono Check", "Bend"]
RANGES = {}


def H(name):
    return "Parameter %d" % P[name]


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight=800):
    f = ImageFont.truetype(FONT_MONT, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm", stroke=0):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' = left, 'rm' = right."""
    widths = [d.textlength(ch, font=fnt) + 2 * stroke for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = xx * dx + yy * dy
    lo, hi = proj.min(), proj.max()
    t = ((proj - lo) / max(1e-6, hi - lo))[:, :, None]
    c1a, c2a = np.array(c1, np.float32), np.array(c2, np.float32)
    return Image.fromarray(np.clip(c1a + (c2a - c1a) * t, 0, 255).astype(np.uint8), "RGB")


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    r = np.hypot(xx - centre[0] * size, yy - centre[1] * size) / (size / 2)
    t = (np.clip(r, 0, 1) ** power)[:, :, None]
    a, b = np.array(inner, np.float32), np.array(outer, np.float32)
    return Image.fromarray(np.clip(a + (b - a) * t, 0, 255).astype(np.uint8), "RGB")


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def noise(w, h, seed, blur=0.0, amp=1.0):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (h, w)).astype(np.float32)
    if blur > 0:
        im = Image.fromarray(np.clip(n * 40 + 128, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(blur))
        n = (np.asarray(im, np.float32) - 128) / 40
    return n * amp


# ------------------------------------------------------------------------------------------------------------------
# Hardware: the pedal's knobs (black knurled caps with a white line), the CHECK lamp, the rubber pad
# ------------------------------------------------------------------------------------------------------------------
def deck_knob_strip(size, frames, sweep):
    """The deck knob: the Blender part (render_deck.py) with an engraved white line turned on it."""
    base = Image.open(os.path.join(CHASSIS, "deck_knob.png")).convert("RGBA")
    a = np.asarray(base, np.float32).copy()
    n = base.width
    # the soft shadow fades out before the frame's edge, so no square shows on the deck
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.hypot(xx - n / 2, yy - n / 2) / (n / 2)
    solid = np.clip((a[:, :, 3] - 150.0) / 80.0, 0.0, 1.0)
    fade = np.clip((1.0 - r) / 0.16, 0.0, 1.0)
    a[:, :, 3] *= fade + (1 - fade) * solid
    base = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)
    ppi = size / 2.48                                             # render_deck.py's SCALE and TILT
    tilt = math.radians(14)
    centre = (size / 2, size / 2 - 0.586 * math.sin(tilt) * ppi)
    lines = indent_line_strip(size, frames, centre, (0.755 * ppi, 0), (0, -0.755 * ppi * math.cos(tilt)),
                              sweep=sweep, rho=(0.34, 0.92), width=0.15, depth=1.0)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        im = base.copy()
        im.alpha_composite(lines.crop((0, fi * size, size, (fi + 1) * size)))
        strip.paste(im, (0, fi * size))
    return strip


def led_strip(size, colours):
    """The CHECK lamp: a small domed lens set in the black panel. Frame 0 = off (unlit), 1 = on (red).
    A colour of None draws the unlit lens (2026-12-10: off used to be a lit green, so the lamp read "on" both ways)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        unlit = col is None
        if unlit:
            col = LED_UNLIT
        else:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.46, c - big * 0.46, c + big * 0.46, c + big * 0.46], fill=rgba(col, 120))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.09)))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.25, c - big * 0.25, c + big * 0.25, c + big * 0.25], fill=(10, 10, 10, 255))
        lens = radial(big, mix(col, (255, 255, 255), 0.18 if unlit else 0.55), mix(col, (0, 0, 0), 0.45 if unlit else 0.25),
                      centre=(0.44, 0.40), power=0.9)
        im.paste(lens, (0, 0), circle_mask(big, big * 0.21, c, c))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.11, c - big * 0.14, c - big * 0.02, c - big * 0.06], fill=(255, 255, 255, 110 if unlit else 190))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def blank(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def rubber_pad(w, h, seed, radius=16, ridge=True):
    """A rubber pad seen from above: charcoal rubber with a fine stipple, its rounded rim lit from the top left and a
    soft fall-off towards the bottom."""
    k = 2
    bw, bh = w * k, h * k
    base = np.zeros((bh, bw, 3), np.float32) + np.array(RUBBER, np.float32)
    yy = np.linspace(0, 1, bh, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, bw, dtype=np.float32)[None, :]
    base += (7 - 13 * yy - 4 * xx)[:, :, None]                            # a little lighter towards the light
    base += noise(bw, bh, seed, blur=0.7, amp=3.0)[:, :, None]
    m = Image.new("L", (bw * 2, bh * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bw * 2 - 1, bh * 2 - 1], radius=radius * k * 2, fill=255)
    m = m.resize((bw, bh), Image.LANCZOS)
    hmap = np.asarray(m.filter(ImageFilter.GaussianBlur(2.6 * k)), np.float32) / 255.0
    gy, gx = np.gradient(hmap)
    s = np.clip((gx + gy) * 2.6 * k * 1.9, -1, 1)
    base += (np.clip(s, 0, 1) * 46.0)[:, :, None] * np.array([1.0, 1.02, 1.08], np.float32)
    base -= (np.clip(-s, 0, 1) * 20.0)[:, :, None]
    out = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    out.putalpha(m)
    d = ImageDraw.Draw(out, "RGBA")
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=radius * k, outline=(6, 6, 8, 230), width=2)
    if ridge:                                                            # the pad's raised lip, just inside the rim
        d.rounded_rectangle([5 * k, 5 * k, bw - 1 - 5 * k, bh - 1 - 5 * k], radius=(radius - 4) * k, outline=(14, 14, 16, 190), width=k)
        d.rounded_rectangle([5 * k + 2, 5 * k + 2, bw + 1 - 5 * k, bh + 1 - 5 * k], radius=(radius - 4) * k, outline=(84, 86, 92, 70), width=1)
    return downsample(out, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Palette (sampled from the photo) and geometry
# ------------------------------------------------------------------------------------------------------------------
LILAC = (158, 142, 187)          # the photo's flat body colour
LILAC_HI = (212, 202, 236)       # a lit bevel
LILAC_MID = (172, 157, 203)
LILAC_LO = (146, 131, 176)
LILAC_SH = (98, 86, 128)         # a bevel turned away from the light
LILAC_HOOD = (52, 44, 72)        # the gap where the upper housing meets the lower body
PANEL = (17, 16, 14)
PRINT_W = (226, 222, 214)        # cream print on the black panel
PRINT_K = (16, 13, 22)           # black print on the lilac
RUBBER = (42, 42, 41)
LED_RED = (255, 24, 48)
LED_UNLIT = (96, 16, 12)       # the CHECK lens with no light behind it (the photo's dull red dome)
KEY_TOP = (210, 207, 192)        # the cream push keys (lit end / far end of the top face)
KEY_BOT = (190, 187, 172)
KEY_FLECK = (92, 108, 98)        # the grey-green speckle in the keys' plastic
METAL = (84, 81, 82)          # bare die-cast metal where the paint has chipped
BG_TOP, BG_BOT = (44, 42, 52), (14, 14, 18)
DECK = (16, 15, 20)
DECK_LINE = (186, 168, 236)
VAL_COL = (240, 238, 246)
ICE = (122, 204, 240)
W, HT = 1280, 628
SS = 4

# ---- the plate (tools/chassis, from render_pedal.py): where the pedal's live parts landed on the screen ----------------
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCHORS = json.load(_f)
LED_C = tuple(ANCHORS["led"])
LED_S = 20
BTN_W = 48                     # one mode key's touch area: the number box and the key in its slot


def _pedal_right():
    """The pedal's right-most solid pixel on the screen (its side stud), read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


# the deck: a sheet lying on the desk beside the pedal (desk-and-margins.md)
MARGIN = 26                    # wood showing round the deck
GAP = 22                       # wood between the pedal and the deck
DX0, DX1 = _pedal_right() + GAP, W - MARGIN
DY0, DY1 = MARGIN, HT - MARGIN
CARD_X1 = DX1 - 12
CARD_X0 = CARD_X1 - 316
_A0, _A1 = DX0 + 10, CARD_X0 - 14
COL_CX = tuple(int(round(_A0 + (_A1 - _A0) / 3 * (i + 0.5))) for i in range(3))
DKNOB = 72
ROW_CY = tuple(88 + DKNOB // 2 + 125 * r for r in range(4))
NAME_DY = 11                  # knob name centre below the knob
PILL_DY = 22                  # value window top below the knob
VAL_H = 28
VAL_W = 120
CELL_W = 134
DISP = (CARD_X0 + 6, 70, 304, 206)                  # the field display (x, y, w, h)
WIDTH_BOX = (CARD_X0 + 10, 394, 296, 46)
STOMP_BOX = (CARD_X0 + 10, 452, 296, 110)


# ------------------------------------------------------------------------------------------------------------------
# The pedal
# ------------------------------------------------------------------------------------------------------------------
def plate(name):
    im = Image.open(os.path.join(CHASSIS, name)).convert("RGBA")
    if im.size != (W, HT):
        sys.exit("make_skin: tools/chassis/%s must be %dx%d" % (name, W, HT))
    return im


def mould(im, m, lift=13.0, hi=74.0, lo=30.0):
    """A raised moulding in rubber (im: RGBA, m: L mask of the raised shape): the top of the shape catches a little more
    light, the flank towards the light is bright, the far flank dark, and the shape drops a short soft shadow."""
    hmap = np.asarray(m.filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255.0
    gy, gx = np.gradient(hmap)
    s = np.clip((gx + gy) * 2.0, -1, 1)
    cast = np.asarray(ImageChops.offset(m, 2, 3).filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255.0
    arr = np.asarray(im, np.float32).copy()
    rgb = arr[:, :, :3]
    rgb -= (cast * (1 - hmap) * 20.0)[:, :, None]
    rgb += (hmap * lift)[:, :, None]
    rgb += (np.clip(s, 0, 1) * hi)[:, :, None]
    rgb -= (np.clip(-s, 0, 1) * lo)[:, :, None]
    arr[:, :, :3] = np.clip(rgb, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def key_origin(idx):
    k = ANCHORS["keys"][idx]
    xs = [p[0] for p in k["box"] + k["slot"]]
    top = min(p[1] for p in k["box"]) - 8
    return int(round((min(xs) + max(xs)) / 2 - BTN_W / 2)), int(round(top))


def key_height():
    bottom = max(p[1] for k in ANCHORS["keys"] for p in k["slot"])
    return int(round(bottom + 6)) - key_origin(0)[1]


def key_image(idx, on):
    """One mode key, cut from the plate: standing (pedal.png) or pushed in with its box lit (pedal_down.png). Only the
    number box and the slot are opaque, so the CHECK lamp beside them stays visible."""
    k = ANCHORS["keys"][idx]
    x, y = key_origin(idx)
    w, h = BTN_W, key_height()
    im = plate("pedal_down.png" if on else "pedal.png").crop((x, y, x + w, y + h))
    s = SS
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    bx = [p[0] - x for p in k["box"]]
    by = [p[1] - y for p in k["box"]]
    d.rounded_rectangle([(min(bx) - 5) * s, (min(by) - 5) * s, (max(bx) + 5) * s, (max(by) + 4) * s], radius=6 * s, fill=255)
    px = [p[0] - x for p in k["slot"] + k["key"]]
    py = [p[1] - y for p in k["slot"] + k["key"]]
    d.rounded_rectangle([(min(px) - 3) * s, (min(py) - 3) * s, (max(px) + 3) * s, (max(py) + 3) * s], radius=4 * s, fill=255)
    m = m.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
    im.putalpha(ImageChops.multiply(im.getchannel("A"), m))
    return im


# ------------------------------------------------------------------------------------------------------------------
# The deck (ours) and the field card
# ------------------------------------------------------------------------------------------------------------------
DECK_COLS = (("WIDEN", ("Mode", "Voice", "Depth", "Mix")),
             ("MID + SIDE", ("Width", "Mid", "Side", "Side Tone")),
             ("OUTPUT", ("Bass Mono", "Level", "Mono Check", "Engage")))
DECK_NAMES = {"Mode": "MODE", "Voice": "VOICE", "Depth": "DEPTH", "Mix": "MIX", "Width": "WIDTH", "Mid": "MID",
              "Side": "SIDE", "Side Tone": "SIDE TONE", "Bass Mono": "BASS MONO", "Level": "LEVEL"}


def aa_mask(w, h, shapes, s=4):
    """An anti-aliased mask of rounded rectangles (x0, y0, x1, y1, radius), drawn at s times size and scaled down."""
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    for (x0, y0, x1, y1, r) in shapes:
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], radius=r * s, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def satin(w, h, seed=69):
    """Satin pale-lilac paint, flat as in the photo (body ~ (158, 142, 187)): a soft sheen from the left, faint blotches
    like aged paint, a fine tooth. No sparkle: this finish is a plain satin enamel."""
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    t = np.clip(0.60 + 0.16 * np.cos((xx - 0.30) * 2.6) - 0.10 * yy, 0, 1)
    lo, hi = np.array(LILAC_LO, np.float32), np.array(LILAC_MID, np.float32)
    base = lo + (hi - lo) * t[:, :, None]
    base += noise(w, h, seed + 1, blur=0.6, amp=2.2)[:, :, None]
    base += noise(w, h, seed + 2, blur=22.0, amp=5.5)[:, :, None]            # blotchy satin, like worn paint
    sheen = np.exp(-(((xx * 0.85 + yy * 0.15) - 0.24) / 0.13) ** 2)
    base += (sheen * 11.0)[:, :, None] * np.array([0.8, 0.8, 1.0], np.float32)
    return base


def lay_panel(im, pan, x, y):
    """Lay the deck on the desk: a tight contact shadow and a wider soft one, thrown right and down like the pedal's
    (the key light is up and to the left)."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def draw_deck(im):
    frame = Image.fromarray(np.clip(satin(DX1 - DX0, DY1 - DY0, seed=71), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    frame.putalpha(aa_mask(frame.width, frame.height, [(0, 0, frame.width, frame.height, 18)]))
    lay_panel(im, frame, DX0, DY0)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([DX0, DY0, DX1 - 1, DY1 - 1], radius=18, outline=(212, 202, 236, 150), width=1)
    d.line([(DX0 + 16, DY1 - 1), (DX1 - 16, DY1 - 1)], fill=(60, 50, 84, 255), width=2)
    inner = Image.new("RGBA", (DX1 - DX0 - 14, DY1 - DY0 - 14), rgba(DECK))
    arr = np.asarray(inner, np.float32)
    arr[:, :, :3] += noise(inner.width, inner.height, 11, blur=0.8, amp=1.5)[:, :, None]
    inner = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    im_ = Image.new("L", inner.size, 0)
    ImageDraw.Draw(im_).rounded_rectangle([0, 0, inner.width - 1, inner.height - 1], radius=12, fill=255)
    im.paste(inner, (DX0 + 7, DY0 + 7), im_)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([DX0 + 7, DY0 + 7, DX1 - 8, DY1 - 8], radius=12, outline=(0, 0, 0, 255), width=1)
    tracked(d, (DX0 + 22, 44), "WIDE DECK", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0, anchor="lm")
    tracked(d, (CARD_X0 - 16, 44), "OURS: NOT ON THE PEDAL", font(FONT_MED, 14), rgba(DECK_LINE), track=2.0, anchor="rm")
    d.line([(DX0 + 22, 56), (CARD_X0 - 16, 56)], fill=rgba(PRINT_W, 90), width=1)
    for (title, params), cx in zip(DECK_COLS, COL_CX):
        tracked(d, (cx, 70), title, font(FONT_SEMI, 15), rgba(DECK_LINE), track=2.4)
        for r, p in enumerate(params):
            if p in DECK_NAMES:
                tracked(d, (cx, ROW_CY[r] + DKNOB // 2 + NAME_DY), DECK_NAMES[p], font(FONT_SEMI, 17), rgba(PRINT_W), track=1.2)
    # the field card
    d.line([(CARD_X0 - 6, DY0 + 14), (CARD_X0 - 6, DY1 - 14)], fill=rgba(PRINT_W, 50), width=1)
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 46), "THE FIELD", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0)
    x, y, w, h = DISP
    d.rounded_rectangle([x - 4, y - 4, x + w + 4, y + h + 4], radius=8, fill=(6, 6, 8, 255), outline=(60, 62, 72, 255), width=1)
    leg = font(FONT_MED, 15)
    rows = (("MID", DECK_LINE, "what both sides share: stays centred"), ("SIDE", ICE, "what differs: spreads left and right"))
    for k, (t, col, note) in enumerate(rows):
        lx, ly = CARD_X0 + 14, 296 + k * 24
        d.rounded_rectangle([lx, ly - 7, lx + 14, ly + 7], radius=3, fill=rgba(col))
        d.text((lx + 22, ly - 10), t, font=font(FONT_SEMI, 15), fill=rgba(PRINT_W, 235))
        d.text((lx + 66, ly - 10), note, font=leg, fill=rgba(PRINT_W, 165))
    d.text((CARD_X0 + 14, 345), "wider cloud = wider sound", font=leg, fill=rgba(PRINT_W, 165))
    d.text((CARD_X0 + 14, 367), "one dot = one instant, left against right", font=leg, fill=rgba(PRINT_W, 165))
    tracked(d, (CARD_X0 + 20, WIDTH_BOX[1] + WIDTH_BOX[3] / 2), "WIDTH", font(FONT_SEMI, 17), rgba(PRINT_W), track=1.5, anchor="lm")
    d.rounded_rectangle([WIDTH_BOX[0] + 96, WIDTH_BOX[1] + 6, WIDTH_BOX[0] + WIDTH_BOX[2] - 6, WIDTH_BOX[1] + WIDTH_BOX[3] - 6],
                        radius=6, fill=(4, 4, 6, 255), outline=(60, 62, 72, 255))
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 581), "MONO CHECK SUMS LEFT + RIGHT TO ONE", font(FONT_MED, 15),
            rgba(DECK_LINE, 215), track=0.6)


def stomp_image(on):
    """The stomp key: a rubber pad like the pedal's, with a lit rim and ON when the effect is on."""
    tw, th = STOMP_BOX[2], STOMP_BOX[3]
    base = Image.new("RGBA", (tw + 16, th + 16), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([8, 8, tw + 8, th + 8], radius=12, fill=rgba(DECK_LINE, 120))
        base = Image.alpha_composite(base, glow.filter(ImageFilter.GaussianBlur(6)))
    pad = rubber_pad(tw, th, seed=9, radius=12)
    base.alpha_composite(pad, (8, 8))
    d = ImageDraw.Draw(base, "RGBA")
    if on:
        d.rounded_rectangle([8, 8, tw + 8, th + 8], radius=12, outline=rgba(DECK_LINE), width=3)
    base = base.crop((8, 8, tw + 8, th + 8)) if not on else base.crop((8, 8, tw + 8, th + 8))
    d = ImageDraw.Draw(base, "RGBA")
    tm = Image.new("L", base.size, 0)                         # the word is moulded in the rubber, lit lilac when on
    tracked(ImageDraw.Draw(tm), (tw / 2, th / 2 - 8), "ON" if on else "OFF", mont(40, 900), 255, track=5.0)
    base = mould(base, tm, lift=8.0, hi=60.0, lo=30.0)
    d = ImageDraw.Draw(base, "RGBA")
    tracked(d, (tw / 2, th / 2 - 8), "ON" if on else "OFF", mont(40, 900), rgba(DECK_LINE, 235) if on else (104, 106, 116, 200), track=5.0)
    tracked(d, (tw / 2, th - 20), "STOMP: TOUCH TO SWITCH THE EFFECT", font(FONT_MED, 15), (150, 152, 164, 255), track=1.0)
    return base


# --- the field display: one film strip per voicing, one frame per mode ---------------------------------------------
SIDE_MID = {0: (0.43, 0.55, 0.65, 0.77), 1: (0.43, 0.55, 0.68, 0.80)}      # measured by tests/dsp_test.cpp (L/R correlation)


def field_strip(voice):
    x, y, w, h = DISP
    strip = Image.new("RGBA", (w, h * 4), (0, 0, 0, 0))
    for mode in range(4):
        S = 2
        im = Image.new("RGBA", (w * S, h * S), (6, 6, 8, 255))
        d = ImageDraw.Draw(im, "RGBA")
        tracked(d, (14 * S, 18 * S), "MODE %d" % (mode + 1), font(FONT_SEMI, 19 * S), rgba(PRINT_W), track=2.0 * S, anchor="lm")
        tracked(d, (w * S - 14 * S, 18 * S), CHOICES["Voice"][voice].upper(), font(FONT_SEMI, 19 * S), rgba(DECK_LINE), track=2.0 * S, anchor="rm")
        cx, cy, R = w * S / 2, 122 * S, 74 * S
        # the goniometer frame: a circle, the L / R diagonals, the mid axis
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(52, 54, 64, 255), width=S)
        d.ellipse([cx - R * 0.5, cy - R * 0.5, cx + R * 0.5, cy + R * 0.5], outline=(34, 36, 44, 255), width=S)
        for ang in (45, 135):
            a = math.radians(ang)
            d.line([(cx - math.cos(a) * R, cy + math.sin(a) * R), (cx + math.cos(a) * R, cy - math.sin(a) * R)], fill=(40, 42, 52, 255), width=S)
        d.line([(cx, cy - R), (cx, cy + R)], fill=rgba(DECK_LINE, 110), width=S)
        d.line([(cx - R, cy), (cx + R, cy)], fill=(40, 42, 52, 255), width=S)
        f = font(FONT_SEMI, 15 * S)
        tracked(d, (cx - R * 0.80, cy - R * 0.90), "L", f, rgba(PRINT_W, 170), track=0)
        tracked(d, (cx + R * 0.80, cy - R * 0.90), "R", f, rgba(PRINT_W, 170), track=0)
        tracked(d, (cx, cy - R - 9 * S), "M", f, rgba(DECK_LINE), track=0)
        tracked(d, (cx + R + 12 * S, cy), "S", f, rgba(ICE), track=0)
        ratio = SIDE_MID[voice][mode]
        rng = np.random.default_rng(100 + mode)
        n = 900
        m = np.clip(rng.laplace(0.0, 0.22, n), -0.95, 0.95)
        s = rng.normal(0.0, 1.0, n) * ratio * np.abs(m) ** 0.35 * 0.30 + rng.normal(0, 0.01, n)
        # a note's mid and side: a vertical line widening into a cloud
        px = cx + s * R * 1.05
        py = cy - m * R * 0.95
        dots = Image.new("RGBA", im.size, (0, 0, 0, 0))
        dd = ImageDraw.Draw(dots, "RGBA")
        for a_, b_ in zip(px, py):
            r = 1.6 * S
            dd.ellipse([a_ - r, b_ - r, a_ + r, b_ + r], fill=rgba(ICE, 150))
        im.alpha_composite(dots)
        # the mid line over the cloud and a bracket showing the side spread
        sd = np.std(s) * R * 1.05
        d = ImageDraw.Draw(im, "RGBA")
        by_ = cy + R * 0.86
        d.line([(cx - sd * 2, by_), (cx + sd * 2, by_)], fill=rgba(ICE), width=2 * S)
        d.line([(cx - sd * 2, by_ - 4 * S), (cx - sd * 2, by_ + 4 * S)], fill=rgba(ICE), width=2 * S)
        d.line([(cx + sd * 2, by_ - 4 * S), (cx + sd * 2, by_ + 4 * S)], fill=rgba(ICE), width=2 * S)
        tracked(d, (14 * S, 186 * S), "SIDE / MID  %.2f" % ratio, font(FONT_MED, 15 * S), rgba(PRINT_W, 200), track=1.0 * S, anchor="lm")
        strip.paste(downsample(im, w, h), (0, mode * h))
    return strip


# ------------------------------------------------------------------------------------------------------------------
# Buttons on the deck
# ------------------------------------------------------------------------------------------------------------------
PILL_H = 52


def deck_pill(text, on, w, h, caption):
    """A deck switch: a pill the height of a knob, with its caption under it where a knob has its name, so the button
    fills the same cell as a knob (and the Q-Link frame sits evenly round the column)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    y0, y1 = (DKNOB - PILL_H) / 2 * SS, (DKNOB + PILL_H) / 2 * SS
    r = PILL_H * SS / 2 - SS
    if on:
        glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([SS * 2, y0, w * SS - SS * 2, y1], radius=r, fill=rgba(DECK_LINE, 140))
        big = Image.alpha_composite(big, glow.filter(ImageFilter.GaussianBlur(SS * 3)))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS * 2, y0, w * SS - SS * 2, y1], radius=r,
                        fill=rgba(DECK_LINE) if on else (28, 28, 34, 255), outline=rgba(DECK_LINE) if on else (90, 92, 104, 255),
                        width=int(SS * 1.6))
    tracked(d, (w * SS / 2, (y0 + y1) / 2), text, font(FONT_SEMI, int(PILL_H * SS * 0.38)), (16, 12, 30, 255) if on else rgba(PRINT_W),
            track=SS * 1.2)
    cf = font(FONT_MED, 15 * SS)
    ctrack = 1.0
    while d.textlength(caption, font=cf) / SS + ctrack * (len(caption) - 1) > w - 6 and ctrack > 0:   # keep inside the cell
        ctrack -= 0.1
    tracked(d, (w * SS / 2, (DKNOB + NAME_DY + 4) * SS), caption, cf, rgba(DECK_LINE if on else PRINT_W, 230), track=SS * max(0, ctrack))
    if d.textlength(caption, font=cf) / SS > w - 4:
        sys.exit("make_skin: pill caption too wide for its cell: " + caption)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# TUI helpers
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(strip, size, frames):
    """Deck knob + value readout (the name is printed in the background between them)."""
    w, h = CELL_W, size + PILL_DY + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VAL_COL), 22.0), "%d %d %d %d" % ((w - VAL_W) // 2, size + PILL_DY, VAL_W, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def face_knob_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "0 0 %d %d" % (size, size), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def readout_def(w, h):
    children = [entry("value", "Label", label("Value", argb(VAL_COL), 24.0), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition([action("Mouse Down", "Q-Link", "Data", "")], children, "00000000")



# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def frames_of(p):
    return len(CHOICES[p]) if p in CHOICES else 127


def face_widgets():
    wg = []
    for k in range(4):
        x, y = key_origin(k)
        wg.append(dict(kind="mode", param="Mode", idx=k, x=x, y=y, w=BTN_W, h=key_height(), img="key_%d" % k))
    wg.append(dict(kind="led", param="Engage", x=int(LED_C[0] - LED_S / 2), y=int(LED_C[1] - LED_S / 2), size=LED_S,
                   strip="led_check.png", frames=2))
    px0, py0, px1, py1 = ANCHORS["pad"]
    wg.append(dict(kind="button", param="Engage", x=int(px0), y=int(py0), w=int(px1 - px0), h=int(py1 - py0), on="pad_on.png", off="pad_off.png"))
    return wg


def deck_widgets():
    wg = []
    for c, ((title, params), cx) in enumerate(zip(DECK_COLS, COL_CX)):
        for r, p in enumerate(params):
            cy = ROW_CY[r]
            if p in ("Mono Check", "Engage"):
                pw, ph = CELL_W, DKNOB + PILL_DY + VAL_H
                wg.append(dict(kind="pill", param=p, x=cx - pw // 2, y=cy - DKNOB // 2, w=pw, h=ph,
                               img="pill_" + p.lower().replace(" ", "_"),
                               text="MONO CHECK" if p == "Mono Check" else "EFFECT",
                               caption=("AUDITION IN MONO", "HEARING MONO") if p == "Mono Check"
                               else ("BYPASSED", "THE PEDAL SWITCH"), col=c))
            else:
                wg.append(dict(kind="knob", param=p, cx=cx, cy=cy, size=DKNOB, frames=frames_of(p),
                               strip="deck_knob_%d.png" % frames_of(p), col=c))
    tx, ty, tw, th = STOMP_BOX
    wg.append(dict(kind="button", param="Engage", x=tx, y=ty, w=tw, h=th, on="stomp_on.png", off="stomp_off.png"))
    x, y, w, h = WIDTH_BOX
    wg.append(dict(kind="readout", param="Width", x=x + 96, y=y + 6, w=w - 102, h=h - 12))
    for v in range(2):
        wg.append(dict(kind="display", param="Mode", voice=v, x=DISP[0], y=DISP[1], w=DISP[2], h=DISP[3], strip="field_%d.png" % v))
    return wg


def pedal_widgets():
    return face_widgets() + deck_widgets()


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + PILL_DY + VAL_H
    if k in ("face", "led"):
        return wd["x"], wd["y"], wd["size"], wd["size"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col, gap=8):
    """A column's Q-Link frame: fitted round its own cells sideways, the same top and bottom for every column."""
    boxes = [widget_box(wd) for wd in deck_widgets() if wd.get("col") == col]
    every = [widget_box(wd) for wd in deck_widgets() if wd.get("col") is not None]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in every) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in every) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    return [column_qrect(c) for c in range(3)]


def build_tui(widgets, defs_extra):
    defs = list(defs_extra.items())
    bgc = "ff101214"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = "deck_knob_%d" % wd["frames"]
            x, y, w, h = widget_box(wd)
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")), "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always",
                            remap=remap))
        elif k == "mode":
            ch.append(entry("Mode %d" % wd["idx"], "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], 4),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "pill":
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "button":
            ch.append(entry(p + " button " + wd["on"].split("_")[0], "Button", button_data(wd["on"], wd["off"], 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], s, s), "No", "Hide", "Always", remap=remap))
        elif k == "readout":
            ch.append(entry(p + " readout", "width readout", obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "display":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", 4), ("handleName", "Data"))
            ch.append(entry("field %d" % wd["voice"], "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]),
                            "No", "Hide", "Always", remap=remap,
                            invalidating=["IndexedEnabling/%d/%d/%s" % (wd["voice"], 2, H("Voice"))]))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, "ff101214", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff101214", bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    face = [list(DECK_COLS[0][1]), list(DECK_COLS[1][1]), list(DECK_COLS[2][1]), [None] * 4]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap([list(DECK_COLS[0][1]), list(DECK_COLS[1][1]), list(DECK_COLS[2][1]), [None] * 4])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 64, "Mode": 1, "Engage": 1, "Voice": 0, "Depth": 64, "Width": 64, "Mid": 64, "Side": 64, "Side Tone": 64,
        "Bass Mono": 0, "Mix": 127, "Mono Check": 0}
DEMO_TEXT = {"Level": "+0.0 dB", "Mode": "2", "Voice": "Pedal", "Depth": "100 %", "Width": "100 %", "Mid": "+0.0 dB",
             "Side": "+0.0 dB", "Side Tone": "Flat", "Bass Mono": "Off", "Mix": "100 %"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 21)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], wd["cy"] - s // 2 + s + PILL_DY + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(VAL_COL), track=0.5)
        elif k == "mode":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if DEMO["Mode"] == wd["idx"] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "pill":
            on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "button":
            im.alpha_composite(assets[wd["on"] if norm_of(p) >= 0.5 else wd["off"]], (wd["x"], wd["y"]))
        elif k == "led":
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["x"], wd["y"]))
        elif k == "readout":
            tracked(d, (wd["x"] + wd["w"] / 2, wd["y"] + wd["h"] / 2), DEMO_TEXT.get(p, ""), font(FONT_SEMI, 22), rgba(VAL_COL), track=0.5)
        elif k == "display":
            if wd["voice"] == DEMO["Voice"]:
                im.alpha_composite(frame(assets[wd["strip"]], DEMO["Mode"], 4), (wd["x"], wd["y"]))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def draw_pedal_tab():
    """Desk, the deck's shadows and the deck, then the pedal plate on top (so its shadow falls across the deck)."""
    im = plate("desk.png")
    draw_deck(im)
    im.alpha_composite(plate("pedal.png"))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("led_check.png", led_strip(LED_S, [None, LED_RED]))
    for k in range(4):
        save("key_%d_on.png" % k, key_image(k, True))
        save("key_%d_off.png" % k, key_image(k, False))
    px0, py0, px1, py1 = ANCHORS["pad"]
    pad_w, pad_h = int(px1 - px0), int(py1 - py0)
    save("pad_on.png", blank(pad_w, pad_h))
    save("pad_off.png", blank(pad_w, pad_h))
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        sweep = 300 if fr > 3 else 120
        save("deck_knob_%d.png" % fr, deck_knob_strip(DKNOB, fr, sweep))
    for wd in deck_widgets():
        if wd["kind"] == "pill":
            save(wd["img"] + "_on.png", deck_pill(wd["text"], True, wd["w"], wd["h"], wd["caption"][1]))
            save(wd["img"] + "_off.png", deck_pill(wd["text"], False, wd["w"], wd["h"], wd["caption"][0]))
    save("stomp_on.png", stomp_image(True))
    save("stomp_off.png", stomp_image(False))
    for v in range(2):
        save("field_%d.png" % v, field_strip(v))

    bg_pedal = draw_pedal_tab()
    dd = ImageDraw.Draw(bg_pedal, "RGBA")
    for wd in deck_widgets():
        if wd["kind"] == "knob":
            x0 = wd["cx"] - VAL_W // 2
            y0 = wd["cy"] - wd["size"] // 2 + wd["size"] + PILL_DY
            dd.rounded_rectangle([x0, y0, x0 + VAL_W - 1, y0 + VAL_H - 1], radius=6, fill=(4, 4, 6, 255), outline=(60, 62, 72, 255))
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    defs = {}
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        defs["deck_knob_%d" % fr] = knob_cell_def("deck_knob_%d.png" % fr, DKNOB, fr)
    defs["width readout"] = readout_def(WIDTH_BOX[2] - 102, WIDTH_BOX[3] - 12)
    tui = build_tui(pedal_widgets(), defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, pedal_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Widez - PEDAL.png"))
        render_preview(bg_pedal, pedal_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Widez - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Widez - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
