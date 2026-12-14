#!/usr/bin/env python3
"""Widez skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page: on the left the pedal upright, drawn from the DC-2's straight-on photo (briefs/Widez-ref/): a satin
pale-lilac compact enclosure, slightly worn, the black control panel with four square push buttons numbered 1 to 4
(the mode selector, one down at a time, touchable), the CHECK lamp, the MODE SELECTOR bar, jack legends, the wordmark
and the rubber pedal pad. Our spin: the maker's logo on the pad becomes our record crate and GREASYCRATEZ moulded in
the rubber, and the wordmark reads Widez in letterforms drawn here (a heavy rounded geometric like the pedal's own),
with WZ-2 where the model code sits. No brand, logo or product name of the real pedal anywhere. The hammerhead
mascot lives on the BENT page only.

Everything solid is drawn as lit hardware (2026-12-10 reskin): one light from the top left; the two castings have
rounded, lit edges and the lower body a rolled shoulder; the keys are chamfered and speckled, the selected one pushed
in with its number box lit; the paint is chipped to the metal along the shoulder and the sides.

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
import gc_mark     # noqa: E402  the Greasy.wtf mark

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")          # OFL
FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")                # OFL: a squarish rounded face like the pedal's print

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
def clock_angle_deg(v, frames, start, step):
    """Pointer angle in clock degrees (0 = 12 o'clock, clockwise positive)."""
    return start + step * v


def knurled_cap(big, r, cx, cy, ridges=40, top_frac=0.78):
    """A black knurled knob seen from above: ridged skirt, a smooth slightly domed top; one top-left light."""
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r * 0.98 + r * 0.10, cy - r * 0.98 + r * 0.16, cx + r * 0.98 + r * 0.10, cy + r * 0.98 + r * 0.16],
                               fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(r * 0.10)))
    skirt = linear(big, big, (66, 68, 72), (8, 8, 10), 55)
    im.paste(skirt, (0, 0), circle_mask(big, r, cx, cy))
    d = ImageDraw.Draw(im)
    for k in range(ridges):
        a = 2 * math.pi * (k + 0.5) / ridges
        lit = math.cos(a + 2.35)                  # light from the top left
        col = (150, 152, 158, int(40 + 90 * max(0, lit))) if lit > -0.2 else (0, 0, 0, 120)
        r0, r1 = r * top_frac, r * 0.985
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=col, width=max(1, int(SS * 0.9)))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(96, 98, 104, 210), width=max(1, int(SS * 0.8)))
    tr = r * top_frac
    top = radial(big, (46, 47, 50), (12, 12, 14), centre=(0.5 - 0.10 * tr / (big / 2), 0.5 - 0.14 * tr / (big / 2)), power=1.1)
    m = circle_mask(big, tr, cx, cy)
    im.paste(top, (0, 0), m)
    d = ImageDraw.Draw(im)
    d.ellipse([cx - tr, cy - tr, cx + tr, cy + tr], outline=(4, 4, 5, 255), width=max(1, int(SS * 0.9)))
    d.arc([cx - tr + SS * 2, cy - tr + SS * 2, cx + tr - SS * 2, cy + tr - SS * 2], 200, 290, fill=(255, 255, 255, 60), width=SS)
    return im


def pointer_bar(d, cx, cy, ang_deg, r0, r1, w, col=(246, 246, 244, 255)):
    a = math.radians(ang_deg - 90)
    ux, uy = math.cos(a), math.sin(a)
    nx, ny = -uy, ux
    p = [(cx + ux * r0 + nx * w / 2, cy + uy * r0 + ny * w / 2), (cx + ux * r1 + nx * w / 2, cy + uy * r1 + ny * w / 2),
         (cx + ux * r1 - nx * w / 2, cy + uy * r1 - ny * w / 2), (cx + ux * r0 - nx * w / 2, cy + uy * r0 - ny * w / 2)]
    d.polygon(p, fill=col)
    d.ellipse([cx + ux * r1 - w / 2, cy + uy * r1 - w / 2, cx + ux * r1 + w / 2, cy + uy * r1 + w / 2], fill=col)
    d.ellipse([cx + ux * r0 - w / 2, cy + uy * r0 - w / 2, cx + ux * r0 + w / 2, cy + uy * r0 + w / 2], fill=col)


def cap_strip(r, frames, start, sweep, pad=6, bar=(0.30, 0.78), bar_w=0.17, ridges=36):
    """A knob film strip (the knob only, transparent round it). Pointer: a white bar."""
    size = 2 * (r + pad)
    big = size * SS
    c = big / 2
    base = knurled_cap(big, r * SS, c, c, ridges=ridges)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / max(1, frames - 1)
        im = base.copy()
        pointer_bar(ImageDraw.Draw(im), c, c, start + sweep * v, r * SS * bar[0], r * SS * bar[1], r * SS * bar_w)
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def ring_strip(r_out, r_in, frames, start, sweep, pad=6):
    """The outer ring of a concentric pair (TEMPO, DUTY): a black ribbed ring with a white tick, hollow middle."""
    size = 2 * (r_out + pad)
    big = size * SS
    c = big / 2
    R, Ri = r_out * SS, r_in * SS
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - R + R * 0.08, c - R + R * 0.12, c + R + R * 0.08, c + R + R * 0.12], fill=(0, 0, 0, 150))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(R * 0.08)))
    body = linear(big, big, (58, 60, 64), (6, 6, 8), 55)
    m = circle_mask(big, R, c, c)
    ImageDraw.Draw(m).ellipse([c - Ri, c - Ri, c + Ri, c + Ri], fill=0)
    base.paste(body, (0, 0), m)
    d = ImageDraw.Draw(base)
    ridges = 56
    for k in range(ridges):
        a = 2 * math.pi * (k + 0.5) / ridges
        lit = math.cos(a + 2.35)
        col = (150, 152, 158, int(40 + 100 * max(0, lit))) if lit > -0.2 else (0, 0, 0, 130)
        d.line([(c + math.cos(a) * R * 0.86, c + math.sin(a) * R * 0.86), (c + math.cos(a) * R * 0.99, c + math.sin(a) * R * 0.99)],
               fill=col, width=max(1, int(SS * 0.9)))
    d.ellipse([c - R, c - R, c + R, c + R], outline=(96, 98, 104, 200), width=max(1, int(SS * 0.8)))
    d.ellipse([c - Ri, c - Ri, c + Ri, c + Ri], outline=(0, 0, 0, 255), width=int(SS * 1.6))
    # the ring's flat top band
    d.ellipse([c - R * 0.84, c - R * 0.84, c + R * 0.84, c + R * 0.84], outline=(30, 31, 34, 255), width=int(SS * 0.8))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / max(1, frames - 1)
        im = base.copy()
        pointer_bar(ImageDraw.Draw(im), c, c, start + sweep * v, R * 0.74, R * 0.95, SS * 2.6)
        strip.paste(downsample(im, size, size), (0, fi * size))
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


def emboss_text(im, xy, text, fnt, track=2.0, anchor="mm", depth=1, outline=True):
    """Tone-on-tone moulded letters (outlined, like the logo moulded into the pedal's rubber)."""
    w, h = im.size
    m = Image.new("L", (w, h), 0)
    tracked(ImageDraw.Draw(m), xy, text, fnt, 255, track=track, anchor=anchor)
    emboss_mask(im, m, depth, outline)


def emboss_mask(im, m, depth=1, outline=True):
    if outline:
        edge = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(5)), m.filter(ImageFilter.MinFilter(3)))
    else:
        edge = m
    dark = Image.new("RGBA", im.size, (8, 9, 11, 0))
    dark.putalpha(edge.point(lambda v: int(v * 0.85)))
    lite = Image.new("RGBA", im.size, (92, 96, 104, 0))
    lite.putalpha(ImageChops.offset(edge, -depth, -depth).point(lambda v: int(v * 0.55)))
    im.alpha_composite(lite)
    im.alpha_composite(dark)


def crate_mask(w, h, x, y, s):
    """Our record crate icon as a mask: a slatted crate with two record sleeves sticking out."""
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rectangle([x + 2 * s, y + 6 * s, x + 30 * s, y + 12 * s], fill=255)               # sleeves
    d.rectangle([x + 6 * s, y + 2 * s, x + 26 * s, y + 8 * s], fill=255)
    d.rectangle([x, y + 11 * s, x + 32 * s, y + 32 * s], fill=255)                     # the crate
    for k in range(3):
        d.rectangle([x + 3 * s, y + (15 + k * 6) * s, x + 29 * s, y + (16.5 + k * 6) * s], fill=0)   # slats
    d.rounded_rectangle([x + 11 * s, y + 13 * s, x + 21 * s, y + 16 * s], radius=s, fill=0)          # hand hole
    return m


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

# the pedal (the photo's body is 0.58 : 1); fractions below are of the body, measured on the photo
PX, PY, PW, PH = 34, 12, 344, 590


def fx(f):
    return PX + f * PW


def fy(f):
    return PY + f * PH


UPPER_X = (0.058, 0.942)                       # the upper housing, narrower than the lower body
PANEL_BOX = (0.088, 0.012, 0.912, 0.317)       # the black panel
HOOD_Y = 0.343                                 # the top edge of the lower body
KEY_CX = (0.279, 0.424, 0.570, 0.715)          # the four push keys
BOX_Y = 0.085                                  # the numbered boxes' centre
LED_C = (fx(0.497), fy(0.0565))                # midway between boxes 2 and 3, above their centre line, under CHECK
LED_S = 20
BOX_HALF = 10                                  # half a number box's side
PAD_BOX = (0.052, 0.662, 0.948, 0.972)         # the rubber pedal pad (the pedal switch)
BTN_W, BTN_H = 44, 90                          # one mode key's image and touch area (number box + key in its slot)
BOX_IN = 17                                    # the number box's centre, from the top of that image
SLOT = (31, 54)                                # the black slot a key sits in (w, h)
KEY = (25, 48)                                 # a key's top (w, h): tall, as on the photo

# the deck
DX0, DX1 = 402, 1270
COL_CX = (490, 666, 842)
ROW_CY = (116, 248, 380, 512)
DKNOB = 72
NAME_DY = 13                  # knob name centre below the knob
PILL_DY = 26                  # value pill top below the knob
VAL_H = 22
CELL_W = 140
CARD_X0, CARD_X1 = 930, 1258
DISP = (942, 58, 304, 206)    # the field display (x, y, w, h)
STOMP_BOX = (946, 470, 296, 112)
WIDTH_BOX = (946, 404, 296, 44)


# ------------------------------------------------------------------------------------------------------------------
# The pedal
# ------------------------------------------------------------------------------------------------------------------
def jura(size, weight=700):
    f = ImageFont.truetype(FONT_JURA, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def jack(im, x, y, side, kind):
    """A jack on the enclosure's side, seen from above: a hex nut and barrel."""
    d = ImageDraw.Draw(im, "RGBA")
    sg = -1 if side == "L" else 1

    def block(o0, o1, hh, c1, c2, rad):
        xa, xb = sorted((x + sg * o0, x + sg * o1))
        g = linear(int(xb - xa) + 1, int(hh), c1, c2, 90).convert("RGBA")
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, g.width - 1, g.height - 1], radius=rad, fill=255)
        im.paste(g, (int(xa), int(y - hh / 2)), m)
        d.rounded_rectangle([xa, y - hh / 2, xb, y + hh / 2], radius=rad, outline=(40, 38, 44, 255), width=1)
        return xa, xb

    if kind == "chrome":
        xa, xb = block(-3, 9, 32, (232, 230, 234), (104, 100, 108), 3)
        d.line([(xa + 1, y - 9), (xb - 1, y - 9)], fill=(255, 255, 255, 230), width=2)      # the bright band
        d.line([(xa + 1, y + 6), (xb - 1, y + 6)], fill=(60, 58, 66, 230), width=2)         # the dark band
        xa, xb = block(9, 18, 22, (206, 204, 208), (96, 92, 100), 3)
        for k in range(3):
            xx = xa + 2 + k * (xb - xa - 4) / 2
            d.line([(xx, y - 10), (xx, y + 10)], fill=(120, 118, 126, 200), width=1)
    else:
        xa, xb = block(-3, 12, 30, (104, 92, 86), (34, 30, 32), 4)           # the dark bronze nut of the photo
        for yy in (y - 8, y + 8):
            d.line([(xa + 1, yy), (xb - 1, yy)], fill=(128, 114, 104, 200), width=1)
        xa, xb = block(12, 19, 20, (84, 76, 76), (30, 28, 30), 3)


def aa_mask(w, h, shapes, s=4):
    """An anti-aliased mask of rounded rectangles (x0, y0, x1, y1, radius), drawn at s times size and scaled down."""
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    for (x0, y0, x1, y1, r) in shapes:
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], radius=r * s, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def lit_shade(mask, blur):
    """Light from the top left on a raised shape: +1 on the flanks that face the light, -1 on those turned away."""
    hmap = np.asarray(mask.filter(ImageFilter.GaussianBlur(blur)), np.float32) / 255.0
    gy, gx = np.gradient(hmap)
    return np.clip((gx + gy) * blur * 1.9, -1, 1)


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


def paint_piece(im, origin, tex, mask, shoulder=None):
    """One painted casting: the satin texture inside the mask, its rounded edges lit from the top left. shoulder =
    (y, height): a broad lit band along that top edge (the lower body's rolled shoulder)."""
    arr = tex.copy()
    h, w = arr.shape[:2]
    s = lit_shade(mask, 3.2)
    hi, sh = np.array(LILAC_HI, np.float32), np.array(LILAC_SH, np.float32)
    yy = np.arange(h, dtype=np.float32)[:, None]
    xx = np.arange(w, dtype=np.float32)[None, :]
    ys, xs = np.nonzero(np.asarray(mask) > 128)
    x0, x1, y1 = xs.min(), xs.max(), ys.max()
    # the casting rolls away from the light down its right side and along the bottom
    roll = 0.16 * np.clip((xx - (x1 - 20)) / 20.0, 0, 1) ** 1.6 + 0.16 * np.clip((yy - (y1 - 24)) / 24.0, 0, 1) ** 1.6
    arr += (sh - arr) * np.clip(roll, 0, 1)[:, :, None]
    arr += (hi - arr) * (0.20 * np.clip(1 - (xx - x0) / 16.0, 0, 1) ** 1.6)[:, :, None]
    if shoulder:
        y0, hh = shoulder
        band = np.clip(1 - (yy - y0) / hh, 0, 1) ** 1.1 * (yy >= y0)
        arr += (hi - arr) * (band[:, :, None] * 0.72)
    arr += (hi - arr) * (np.clip(s, 0, 1)[:, :, None] * 0.80)
    arr += (sh - arr) * (np.clip(-s, 0, 1)[:, :, None] * 0.78)
    piece = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    piece.putalpha(mask)
    im.alpha_composite(piece, origin)


# paint chips: (x, y) as fractions of the body, radius in px, pale rim or not. Few and clustered where the photo's unit
# is worn: along the shoulder line, down the right edge, at the lower-left corner, two on the upper housing's left
# edge, one out on the face. None touches lettering and none rings the pad.
CHIPS = ((0.024, 0.367, 4.6, 1), (0.072, 0.359, 2.0, 0), (0.270, 0.354, 2.6, 0), (0.800, 0.352, 3.2, 1),   # the shoulder
         (0.958, 0.362, 3.6, 0), (0.986, 0.384, 2.0, 0),
         (0.984, 0.442, 2.4, 0), (0.988, 0.502, 3.0, 1), (0.976, 0.526, 1.5, 0), (0.982, 0.630, 2.8, 0),   # the right edge
         (0.988, 0.664, 1.6, 0), (0.980, 0.912, 2.4, 0),
         (0.024, 0.968, 3.8, 1), (0.058, 0.990, 2.0, 0), (0.014, 0.930, 1.8, 0),                           # lower-left corner
         (0.066, 0.030, 3.0, 0), (0.063, 0.152, 1.8, 0),                                                   # upper housing
         (0.016, 0.618, 3.2, 0), (0.584, 0.419, 2.2, 0))                                                   # left side, face


def draw_chips(im, body_mask, seed=69):
    """Paint worn through to the bare metal: a few angular flakes, dark grey, some with a paler rim where the paint
    has lifted. Kept calm: nineteen of them, in clusters, as on the photo."""
    s = 4
    rng = random.Random(seed)
    lay = Image.new("RGBA", (PW * s, PH * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (cx_, cy_, r, rim) in CHIPS:
        cx, cy, r = cx_ * PW * s, cy_ * PH * s, r * s * 1.4
        col = tuple(int(c * rng.uniform(0.92, 1.08)) for c in METAL)
        n = rng.randint(6, 9)
        a0 = rng.uniform(0, 6.28)
        sq = rng.uniform(0.55, 0.9)                              # flakes are a little wider than tall
        poly = [(math.cos(a0 + 6.283 * k / n) * r * rng.uniform(0.50, 1.0),
                 math.sin(a0 + 6.283 * k / n) * r * sq * rng.uniform(0.50, 1.0)) for k in range(n)]
        if rim:                                                   # lifted paint round the flake: paler than the body
            d.polygon([(cx + px * 1.28 + s * 0.3, cy + py * 1.28 + s * 0.3) for (px, py) in poly], fill=(198, 190, 214, 255))
        else:                                                     # the paint's step, in shade on the side towards the light
            d.polygon([(cx + px - s * 0.7, cy + py - s * 0.7) for (px, py) in poly], fill=(92, 80, 120, 255))
        d.polygon([(cx + px, cy + py) for (px, py) in poly], fill=col + (255,))
        if r > 2.8 * s:                                           # a worn-bright patch in the middle of the big ones
            q = r * 0.30
            ox, oy = rng.uniform(-r * 0.25, r * 0.25), rng.uniform(-r * 0.15, r * 0.15)
            d.ellipse([cx + ox - q, cy + oy - q * 0.7, cx + ox + q, cy + oy + q * 0.7], fill=(118, 114, 112, 255))
    out = lay.resize((PW, PH), Image.LANCZOS)
    a = np.asarray(out, np.uint8).copy()
    a[:, :, 3] = (a[:, :, 3].astype(np.float32) * (np.asarray(body_mask, np.float32) / 255.0) * 0.96).astype(np.uint8)
    im.alpha_composite(Image.fromarray(a, "RGBA"), (PX, PY))


def hi_text(im, xy, text, size, fill, track=0.4, anchor="mm", weight=600, stroke3=0, face="jura", chars=False, xs=1.0):
    """Text drawn at 3x and scaled down, so a fractional weight (stroke3 / 3 px) reads as a medium-bold face. Returns the
    width (and, with chars=True, the x centre of each character)."""
    f3 = jura(size * 3, weight) if face == "jura" else mont(size * 3, weight)
    tmp = ImageDraw.Draw(Image.new("L", (4, 4)))
    widths = [(tmp.textlength(ch, font=f3) + 2 * stroke3) / 3 * xs for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    asc, desc = f3.getmetrics()
    th = (asc + desc) / 3
    x0 = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    y0 = xy[1] - th / 2 if anchor[1] == "m" else xy[1]
    pad = 6
    bx, by = int(x0) - pad, int(y0) - pad
    bw, bh = int(total) + 2 * pad + 2, int(th) + 2 * pad + 2
    mw = int(bw * 3 / xs) + 3
    m = Image.new("L", (mw, bh * 3), 0)
    md = ImageDraw.Draw(m)
    x = (x0 - bx) * 3 / xs
    centres = []
    for ch, w_ in zip(text, widths):
        md.text((x + stroke3, (y0 - by) * 3), ch, font=f3, fill=255, stroke_width=stroke3, stroke_fill=255)
        centres.append(bx + (x * xs + w_ * 3 / 2) / 3)
        x += (w_ + track) * 3 / xs
    m = m.resize((bw, bh), Image.LANCZOS)
    ink = Image.new("RGBA", (bw, bh), tuple(fill[:3]) + (255,))
    a = m if len(fill) < 4 else m.point(lambda v: v * fill[3] // 255)
    ink.putalpha(a)
    im.alpha_composite(ink, (bx, by))
    return (total, centres) if chars else total


def panel_text(im, xy, text, size, fill, track=0.3, anchor="mm", xs=0.88):
    """The pedal's own print: a bold grotesque (Montserrat Bold, OFL, stands in for the real one)."""
    return hi_text(im, xy, text, size, fill, track, anchor, weight=800, stroke3=0, face="mont", xs=xs)


def arrow_left(im, x, y, s=1.0, col=PRINT_K):
    """The pedal's jack arrow: a heavy shaft and a heavier chevron head with round ends, as printed (drawn at 4x)."""
    k = 4
    L, hh = 26 * s, 9.5 * s
    bw, bh = int(L + 12), int(2 * hh + 12)
    ox, oy = 6, bh / 2
    m = Image.new("L", (bw * k, bh * k), 0)
    d = ImageDraw.Draw(m)
    ws, wh = 4.6 * s * k, 5.6 * s * k

    def P(px, py):
        return ((ox + px) * k, (oy + py) * k)

    d.line([P(2, 0), P(L, 0)], fill=255, width=int(round(ws)))
    d.line([P(hh, -hh), P(0, 0), P(hh, hh)], fill=255, width=int(round(wh)), joint="curve")
    for (ex, ey), r in ((P(hh, -hh), wh / 2), (P(hh, hh), wh / 2), (P(0, 0), wh / 2)):
        d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=255)
    m = m.resize((bw, bh), Image.LANCZOS)
    ink = Image.new("RGBA", (bw, bh), rgba(col))
    ink.putalpha(m)
    im.alpha_composite(ink, (int(round(x - ox)), int(round(y - oy))))


def boxed(im, x, y, ch, light, size=17, hw=11, hh=12):
    """A jack's letter in its filled box (anti-aliased: the box is drawn at 4x)."""
    k = 4
    bw, bh = int(2 * hw) + 4, int(2 * hh) + 4
    m = Image.new("L", (bw * k, bh * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([2 * k, 2 * k, (bw - 2) * k - 1, (bh - 2) * k - 1], radius=4 * k, fill=255)
    box = Image.new("RGBA", (bw, bh), rgba(PRINT_W if light else PRINT_K))
    box.putalpha(m.resize((bw, bh), Image.LANCZOS))
    im.alpha_composite(box, (int(round(x - bw / 2)), int(round(y - bh / 2))))
    hi_text(im, (x, y), ch, size, rgba(PANEL if light else LILAC_MID), 0, "mm", weight=800, face="mont")


# --- the wordmark: drawn letterforms, a heavy rounded geometric like the pedal's own (one stroke weight, round ends,
# squared-off bowls). No font has it, so the five letters are stroked from centre lines.
def _arc(cx, cy, r, a0, a1, n=18):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def wordmark(scale=1.0):
    """'Widez' as an L mask (cropped to its ink) plus the baseline's y inside it. Sizes in px at scale 1."""
    s = SS
    A, X, t, g = 60.0 * scale, 44.0 * scale, 8.5 * scale, 11.5 * scale   # cap height, x-height, stroke, letter gap
    r = 13.0 * scale                                                      # bowl corner radius (centre line)
    top, xt, base = t / 2, A - X + t / 2, A - t / 2                       # centre lines: cap top, x-height top, baseline
    paths, dots = [], []
    x = t / 2
    # W
    cw = 64.0 * scale
    paths.append([(x, top), (x + cw * 0.235, base), (x + cw * 0.5, top + (base - top) * 0.30), (x + cw * 0.765, base), (x + cw, top)])
    x += cw + t + g * 0.75
    # i (a plain round dot: the hammerhead lives on the BENT page)
    paths.append([(x, xt), (x, base)])
    dots.append((x, t * 0.60, t * 0.60))
    x += t + g
    # d: a squared-off bowl, the stem up its right side
    bw = 39.0 * scale
    xa, xb = x, x + bw
    loop = ([(xb, xt + r)] + _arc(xb - r, xt + r, r, 0, -90) + _arc(xa + r, xt + r, r, -90, -180)
            + _arc(xa + r, base - r, r, 180, 90) + _arc(xb - r, base - r, r, 90, 0) + [(xb, xt + r)])
    paths.append(loop)
    paths.append([(xb, top), (xb, base)])
    x = xb + t + g
    # e: the bar, then round the bowl, open at the lower right
    bw = 41.0 * scale
    xa, xb = x, x + bw
    ym = (xt + base) / 2
    paths.append([(xa, ym), (xb, ym), (xb, xt + r)] + _arc(xb - r, xt + r, r, 0, -90) + _arc(xa + r, xt + r, r, -90, -180)
                 + _arc(xa + r, base - r, r, 180, 90) + [(xb - 1.0 * scale, base)])
    x = xb + t + g
    # z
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
        for (px, py) in (q[0], q[-1]):
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=255)
        for (px, py) in q[1:-1]:
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=255)
    for (px, py, pr) in dots:
        d.ellipse([(px - pr) * s, (py - pr) * s, (px + pr) * s, (py + pr) * s], fill=255)
    return m.resize((w, h), Image.LANCZOS), A


def key_image(idx, on):
    """One mode key as the pedal has it: the numbered box above a tall cream push key standing in a black slot. The key
    is hardware: a speckled top with a chamfer all round, lit from the top left, standing proud of its slot. The
    selected key is pushed in (it sits low in the slot, the slot's wall shading its top and left) and its number box
    lights up, so the mode reads at a glance."""
    w, h, s = BTN_W, BTN_H, SS
    big = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    cx = w * s / 2
    cream = (236, 232, 220)
    # the number box
    bx0, by0, bx1, by1 = cx - BOX_HALF * s, (BOX_IN - BOX_HALF) * s, cx + BOX_HALF * s, (BOX_IN + BOX_HALF) * s
    if on:
        glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([bx0, by0, bx1, by1], radius=4 * s, fill=(255, 244, 214, 170))
        big = Image.alpha_composite(big, glow.filter(ImageFilter.GaussianBlur(1.9 * s)))
    d = ImageDraw.Draw(big, "RGBA")
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=4 * s, fill=rgba(cream) if on else (0, 0, 0, 0),
                        outline=rgba(cream) if on else rgba(PRINT_W), width=int(2.0 * s))
    nf = mont(16 * s, 800)
    bb = nf.getbbox(str(idx + 1))
    d.text((cx - (bb[0] + bb[2]) / 2, BOX_IN * s - (bb[1] + bb[3]) / 2), str(idx + 1), font=nf, fill=rgba(PANEL) if on else rgba(PRINT_W))
    # the slot
    sw, sh_ = SLOT[0] * s, SLOT[1] * s
    sy0 = (BOX_IN + BOX_HALF + 5) * s
    sx0, sx1, sy1 = cx - sw / 2, cx + sw / 2, sy0 + sh_
    d.rounded_rectangle([sx0, sy0, sx1, sy1], radius=3 * s, fill=(3, 3, 4, 255))
    d.line([(sx0 + 3 * s, sy1), (sx1 - 3 * s, sy1)], fill=(255, 255, 255, 34), width=s)        # the slot's lit lower lip
    d.line([(sx1, sy0 + 3 * s), (sx1, sy1 - 3 * s)], fill=(255, 255, 255, 22), width=s)
    # the key: up = towards the light (top left of its slot, its shadow filling the rest); down = sunk, lower right
    kw, kh = KEY[0] * s, KEY[1] * s
    dx, dy = (0.8 * s, 1.6 * s) if on else (-1.4 * s, -1.8 * s)
    kcx, kcy = cx + dx, (sy0 + sy1) / 2 + dy
    k0x, k0y, k1x, k1y = kcx - kw / 2, kcy - kh / 2, kcx + kw / 2, kcy + kh / 2
    yy = np.linspace(0, 1, h * s, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w * s, dtype=np.float32)[None, :]
    t = np.clip((yy * h * s - k0y) / kh, 0, 1)
    face = np.array(KEY_TOP, np.float32) + (np.array(KEY_BOT, np.float32) - np.array(KEY_TOP, np.float32)) * t[:, :, None]
    face = face + np.zeros((h * s, w * s, 3), np.float32)
    face += noise(w * s, h * s, 7 + idx * 3, blur=0.9, amp=3.5)[:, :, None]
    # the shine: a soft gloss band running down the key from the light
    u = (xx * w * s - k0x) / kw * 0.9 + (yy * h * s - k0y) / kh * 0.35
    face += (np.exp(-((u - 0.34) / 0.17) ** 2) * 22.0)[:, :, None]
    key = Image.fromarray(np.clip(face, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    kd = ImageDraw.Draw(key, "RGBA")
    rng = random.Random(31 + idx)
    for _ in range((70, 54, 80, 150)[idx]):                               # speckle (the fourth key is the most flecked)
        px, py = rng.uniform(k0x, k1x), rng.uniform(k0y, k1y)
        q = rng.uniform(0.18, 0.50) * s
        kd.ellipse([px - q, py - q * rng.uniform(0.6, 1.0), px + q, py + q], fill=KEY_FLECK + (rng.randint(24, 78),))
    # the chamfer: four facets, the top and left towards the light, the right and bottom away from it
    c = 2.6 * s
    kd.polygon([(k0x, k0y), (k1x, k0y), (k1x - c, k0y + c), (k0x + c, k0y + c)], fill=(250, 248, 240, 255))
    kd.polygon([(k0x, k0y), (k0x + c, k0y + c), (k0x + c, k1y - c), (k0x, k1y)], fill=(240, 237, 226, 255))
    kd.polygon([(k1x, k0y), (k1x, k1y), (k1x - c, k1y - c), (k1x - c, k0y + c)], fill=(158, 154, 142, 255))
    kd.polygon([(k0x, k1y), (k0x + c, k1y - c), (k1x - c, k1y - c), (k1x, k1y)], fill=(132, 128, 116, 255))
    kd.line([(k0x + c, k0y + c), (k1x - c, k0y + c)], fill=(255, 255, 255, 150), width=max(1, int(0.6 * s)))   # facet edges
    kd.line([(k0x + c, k0y + c), (k0x + c, k1y - c)], fill=(255, 255, 255, 110), width=max(1, int(0.6 * s)))
    kd.line([(k1x - c, k0y + c), (k1x - c, k1y - c)], fill=(110, 106, 96, 120), width=max(1, int(0.6 * s)))
    kd.line([(k0x + c, k1y - c), (k1x - c, k1y - c)], fill=(100, 96, 86, 140), width=max(1, int(0.6 * s)))
    if on:
        # pushed in: the whole key drops into the slot's shade, deepest along the top and the left wall
        sh = np.zeros((h * s, w * s), np.float32) + 0.17
        sh += 0.62 * np.clip(1 - (yy * h * s - k0y) / (11 * s), 0, 1) ** 1.3
        sh += 0.46 * np.clip(1 - (xx * w * s - k0x) / (7 * s), 0, 1) ** 1.3
        sa = np.zeros((h * s, w * s, 4), np.uint8)
        sa[:, :, 3] = (np.clip(sh, 0, 0.86) * 255).astype(np.uint8)
        key = Image.alpha_composite(key, Image.fromarray(sa, "RGBA"))
    km = Image.new("L", big.size, 0)
    ImageDraw.Draw(km).rounded_rectangle([k0x, k0y, k1x, k1y], radius=1.6 * s, fill=255)
    big.paste(key, (0, 0), km)
    d = ImageDraw.Draw(big, "RGBA")
    d.rounded_rectangle([k0x, k0y, k1x, k1y], radius=1.6 * s, outline=(22, 20, 18, 220), width=max(1, int(0.5 * s)))
    return downsample(big, w, h)


def key_origin(idx):
    return int(round(fx(KEY_CX[idx]) - BTN_W / 2)), int(round(fy(BOX_Y) - BOX_IN))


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


def draw_pedal(im):
    # contact shadow, then the jacks (they sit behind the body's sides)
    hood = int(round(HOOD_Y * PH))
    ux0, ux1 = int(round(UPPER_X[0] * PW)), int(round(UPPER_X[1] * PW))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle([PX + 5, PY + hood + 6, PX + PW + 6, PY + PH + 12], radius=22, fill=(0, 0, 0, 185))
    sd.rounded_rectangle([PX + ux0 + 5, PY + 8, PX + ux1 + 6, PY + hood + 20], radius=14, fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    jack(im, fx(UPPER_X[0]) + 2, fy(0.262), "L", "chrome")
    jack(im, PX + 1, fy(0.394), "L", "dark")
    jack(im, PX + PW - 1, fy(0.394), "R", "dark")
    tex = satin(PW, PH)
    # the upper housing (round the panel), then the lower body in front of it with its rolled shoulder
    up_m = aa_mask(PW, PH, [(ux0, 0, ux1, hood + 8, 13)])
    lo_m = aa_mask(PW, PH, [(0, hood, PW, hood + 80, 16), (0, hood + 40, PW, PH, 18)])
    paint_piece(im, (PX, PY), tex, up_m)
    gap = np.zeros((PH, PW, 4), np.uint8)                                  # the shade where the housing meets the body
    gap[:, :, :3] = LILAC_HOOD
    yy = np.arange(PH, dtype=np.float32)[:, None]
    ga = np.clip(1 - (hood - yy) / 9.0, 0, 1) ** 1.6 * (yy <= hood + 2) * 235
    gap[:, :, 3] = (ga * (np.asarray(up_m, np.float32) / 255.0)).astype(np.uint8)
    im.alpha_composite(Image.fromarray(gap, "RGBA"), (PX, PY))
    paint_piece(im, (PX, PY), tex, lo_m, shoulder=(hood, 13.0))
    body_m = ImageChops.lighter(up_m, lo_m)
    draw_chips(im, body_m)
    edge = body_m.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(0.6)).point(lambda v: min(255, v * 2))
    ek = Image.new("RGBA", (PW, PH), (50, 42, 72, 255))
    ek.putalpha(edge.point(lambda v: int(v * 0.55)))
    im.alpha_composite(ek, (PX, PY))
    d = ImageDraw.Draw(im, "RGBA")
    # the black control panel: a plate let into the housing, its lower lip catching the light
    x0, y0, x1, y1 = int(fx(PANEL_BOX[0])), int(fy(PANEL_BOX[1])), int(fx(PANEL_BOX[2])), int(fy(PANEL_BOX[3]))
    pw_, ph_ = x1 - x0, y1 - y0
    pa = np.zeros((ph_, pw_, 3), np.float32) + np.array(PANEL, np.float32)
    pa += noise(pw_, ph_, 3, blur=0.8, amp=1.4)[:, :, None]
    py_ = np.linspace(0, 1, ph_, dtype=np.float32)[:, None]
    px_ = np.linspace(0, 1, pw_, dtype=np.float32)[None, :]
    pa += (np.exp(-(((px_ * 0.8 + py_ * 0.5) - 0.30) / 0.22) ** 2) * 5.0)[:, :, None]     # a faint sheen on the black
    pnl = Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    pm = aa_mask(pw_, ph_, [(0, 0, pw_, ph_, 6)])
    im.paste(pnl, (x0, y0), pm)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0 - 1, y0 - 1, x1, y1], radius=7, outline=(70, 60, 96, 200), width=1)
    d.line([(x0 + 7, y1), (x1 - 7, y1)], fill=rgba(LILAC_HI, 170), width=1)

    # --- panel print (cream) ---
    panel_text(im, (LED_C[0], fy(0.0295)), "CHECK", 16, rgba(PRINT_W), track=0.5)
    # MODE SELECTOR: a pale bar each side of the legend
    by = fy(0.2205)
    bh = 7
    mcx = fx(0.4975)
    lx0, rx1 = fx(0.196), fx(0.799)
    tw = panel_text(im, (mcx, by), "MODE SELECTOR", 15, rgba(PRINT_W), track=0.2, xs=0.80)
    for (a, b) in ((lx0, mcx - tw / 2 - 5), (mcx + tw / 2 + 5, rx1)):
        g = linear(int(b - a), 2 * bh, (238, 236, 228), (190, 186, 178), 0).convert("RGBA")
        im.paste(g, (int(a), int(by - bh)))
    # OUTPUT B
    yb = fy(0.2610)
    d = ImageDraw.Draw(im, "RGBA")
    arrow_left(im, fx(0.104), yb, 1.0, PRINT_W)
    wout = panel_text(im, (fx(0.196), yb), "OUTPUT", 21, rgba(PRINT_W), track=0.2, anchor="lm")
    boxed(im, fx(0.196) + wout + 19, yb, "B", True, size=19, hw=12, hh=13)

    # --- lower body print (black) ---
    ya = fy(0.413)
    d = ImageDraw.Draw(im, "RGBA")
    arrow_left(im, fx(0.044), ya, 1.1)
    wa = panel_text(im, (fx(0.142), ya), "OUTPUT", 23, rgba(PRINT_K), track=0.2, anchor="lm")
    boxed(im, fx(0.142) + wa + 21, ya, "A", False, size=20, hw=13, hh=14)
    ar = fx(0.956)
    d = ImageDraw.Draw(im, "RGBA")
    arrow_left(im, ar - 27, ya, 1.1)
    panel_text(im, (ar - 36, ya), "INPUT", 23, rgba(PRINT_K), track=0.2, anchor="rm")
    panel_text(im, (fx(0.142) + wa / 2, fy(0.452)), "(MONO)", 15, rgba(PRINT_K), track=0.2)

    # the wordmark and the model code, in the pedal's black ink
    wm, cap = wordmark(1.0)
    wx0 = int(round(fx(0.500) - wm.width / 2))
    base_y = fy(0.594)
    ink = Image.new("RGBA", wm.size, rgba(PRINT_K))
    ink.putalpha(wm)
    im.alpha_composite(ink, (wx0, int(round(base_y - cap))))
    hi_text(im, (wx0 + wm.width + 1, base_y + 20), "WZ-2", 27, rgba(PRINT_K), 0.8, "rm", weight=700, stroke3=2)

    # the rubber pad, with our crate and GREASYCRATEZ moulded where the maker's logo sits on the real pedal
    px0, py0, px1, py1 = int(fx(PAD_BOX[0])), int(fy(PAD_BOX[1])), int(fx(PAD_BOX[2])), int(fy(PAD_BOX[3]))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([px0 - 2, py0 - 2, px1 + 2, py1 + 4], radius=16, fill=(34, 24, 50, 200))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    pad = rubber_pad(px1 - px0, py1 - py0, seed=5, radius=15)
    lw = int(0.66 * (px1 - px0))                      # the Greasy.wtf mark (tools/gc_mark.py), moulded whole
    mk = gc_mark.mask(lw)
    lx = (px1 - px0 - mk.width) // 2
    ly = int(0.30 * (py1 - py0) - mk.height / 2)
    lm = Image.new("L", pad.size, 0)
    lm.paste(mk, (lx, ly))
    pad = mould(pad, lm)
    im.alpha_composite(pad, (px0, py0))
    # the thumbscrew under the pad
    d = ImageDraw.Draw(im, "RGBA")
    tsx, tsy = PX + PW / 2, PY + PH
    d.rounded_rectangle([tsx - 13, tsy - 5, tsx + 13, tsy + 12], radius=4, fill=(20, 20, 22, 255), outline=(8, 8, 9, 255))
    for k in range(7):
        xk = tsx - 10 + k * 3.4
        d.line([(xk, tsy - 3), (xk, tsy + 10)], fill=(70, 72, 78, 220), width=1)


# ------------------------------------------------------------------------------------------------------------------
# The deck (ours) and the field card
# ------------------------------------------------------------------------------------------------------------------
DECK_COLS = (("WIDEN", ("Mode", "Voice", "Depth", "Mix")),
             ("MID + SIDE", ("Width", "Mid", "Side", "Side Tone")),
             ("OUTPUT", ("Bass Mono", "Level", "Mono Check", "Engage")))
DECK_NAMES = {"Mode": "MODE", "Voice": "VOICE", "Depth": "DEPTH", "Mix": "MIX", "Width": "WIDTH", "Mid": "MID",
              "Side": "SIDE", "Side Tone": "SIDE TONE", "Bass Mono": "BASS MONO", "Level": "LEVEL"}


def draw_deck(im):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([DX0 + 3, 12, DX1 + 3, 622], radius=18, fill=(0, 0, 0, 160))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    frame = Image.fromarray(np.clip(satin(DX1 - DX0, 612, seed=71), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    fm = Image.new("L", frame.size, 0)
    ImageDraw.Draw(fm).rounded_rectangle([0, 0, frame.width - 1, frame.height - 1], radius=18, fill=255)
    im.paste(frame, (DX0, 8), fm)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([DX0, 8, DX1 - 1, 619], radius=18, outline=(60, 50, 84, 255), width=2)
    inner = Image.new("RGBA", (DX1 - DX0 - 16, 596), rgba(DECK))
    arr = np.asarray(inner, np.float32)
    arr[:, :, :3] += noise(inner.width, inner.height, 11, blur=0.8, amp=1.5)[:, :, None]
    inner = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    im_ = Image.new("L", inner.size, 0)
    ImageDraw.Draw(im_).rounded_rectangle([0, 0, inner.width - 1, inner.height - 1], radius=12, fill=255)
    im.paste(inner, (DX0 + 8, 16), im_)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([DX0 + 8, 16, DX1 - 9, 611], radius=12, outline=(0, 0, 0, 255), width=1)
    tracked(d, (DX0 + 26, 32), "WIDE DECK", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0, anchor="lm")
    tracked(d, (CARD_X0 - 16, 32), "OURS: NOT ON THE PEDAL", font(FONT_MED, 14), rgba(DECK_LINE), track=2.0, anchor="rm")
    d.line([(DX0 + 26, 45), (CARD_X0 - 16, 45)], fill=rgba(PRINT_W, 90), width=1)
    for (title, params), cx in zip(DECK_COLS, COL_CX):
        tracked(d, (cx, 60), title, font(FONT_SEMI, 15), rgba(DECK_LINE), track=2.4)
        for r, p in enumerate(params):
            if p in DECK_NAMES:
                tracked(d, (cx, ROW_CY[r] + DKNOB // 2 + NAME_DY), DECK_NAMES[p], font(FONT_SEMI, 17), rgba(PRINT_W), track=1.2)
    # the field card
    d.line([(CARD_X0 - 6, 24), (CARD_X0 - 6, 604)], fill=rgba(PRINT_W, 50), width=1)
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 32), "THE FIELD", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0)
    x, y, w, h = DISP
    d.rounded_rectangle([x - 4, y - 4, x + w + 4, y + h + 4], radius=8, fill=(6, 6, 8, 255), outline=(60, 62, 72, 255), width=1)
    leg = font(FONT_MED, 15)
    rows = (("MID", DECK_LINE, "what both sides share: stays centred"), ("SIDE", ICE, "what differs: spreads left and right"))
    for k, (t, col, note) in enumerate(rows):
        lx, ly = CARD_X0 + 14, 291 + k * 24
        d.rounded_rectangle([lx, ly - 7, lx + 14, ly + 7], radius=3, fill=rgba(col))
        d.text((lx + 22, ly - 10), t, font=font(FONT_SEMI, 15), fill=rgba(PRINT_W, 235))
        d.text((lx + 66, ly - 10), note, font=leg, fill=rgba(PRINT_W, 165))
    d.text((CARD_X0 + 14, 343), "wider cloud = wider sound", font=leg, fill=rgba(PRINT_W, 165))
    d.text((CARD_X0 + 14, 365), "one dot = one instant, left against right", font=leg, fill=rgba(PRINT_W, 165))
    tracked(d, (CARD_X0 + 20, WIDTH_BOX[1] + WIDTH_BOX[3] / 2), "WIDTH", font(FONT_SEMI, 17), rgba(PRINT_W), track=1.5, anchor="lm")
    d.rounded_rectangle([WIDTH_BOX[0] + 96, WIDTH_BOX[1] + 6, WIDTH_BOX[0] + WIDTH_BOX[2] - 6, WIDTH_BOX[1] + WIDTH_BOX[3] - 6],
                        radius=6, fill=(4, 4, 6, 255), outline=(60, 62, 72, 255))
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 598), "MONO CHECK SUMS LEFT + RIGHT TO ONE", font(FONT_MED, 15),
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
                entry("value", "Label", label("Value", argb(VAL_COL), 19.0), "%d %d %d %d" % ((w - 118) // 2, size + PILL_DY - 1, 118, VAL_H),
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
        wg.append(dict(kind="mode", param="Mode", idx=k, x=x, y=y, w=BTN_W, h=BTN_H, img="key_%d" % k))
    wg.append(dict(kind="led", param="Engage", x=int(LED_C[0] - LED_S / 2), y=int(LED_C[1] - LED_S / 2), size=LED_S,
                   strip="led_check.png", frames=2))
    px0, py0, px1, py1 = fx(PAD_BOX[0]), fy(PAD_BOX[1]), fx(PAD_BOX[2]), fy(PAD_BOX[3])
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
    vf = font(FONT_SEMI, 17)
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
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_pedal(im)
    draw_deck(im)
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
    pad_w = int(fx(PAD_BOX[2]) - fx(PAD_BOX[0]))
    pad_h = int(fy(PAD_BOX[3]) - fy(PAD_BOX[1]))
    save("pad_on.png", blank(pad_w, pad_h))
    save("pad_off.png", blank(pad_w, pad_h))
    r = DKNOB // 2 - 6
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        if fr == 127:
            save("deck_knob_127.png", cap_strip(r, 127, -150, 300, bar=(0.36, 0.82), bar_w=0.15, ridges=44))
        else:
            sweep = 300 if fr > 3 else 120
            save("deck_knob_%d.png" % fr, cap_strip(r, fr, -sweep / 2, sweep, bar=(0.36, 0.82), bar_w=0.15, ridges=44))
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
            x0 = wd["cx"] - 59
            y0 = wd["cy"] - wd["size"] // 2 + wd["size"] + PILL_DY
            dd.rounded_rectangle([x0, y0, x0 + 118, y0 + VAL_H], radius=5, fill=(4, 4, 6, 255), outline=(60, 62, 72, 255))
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
