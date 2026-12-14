"""bent_spec.py - Widez's BENT page: the dimension pedal's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Widez's board).

The board: a clock generator (U1) that runs two bucket-brigade delay lines (U2, U3), a triangle LFO (U4) that sweeps them
in antiphase, a compander (U5) round the lines and the mixing amp (U6) that sends them to the two outputs with opposite
polarity. The bends:
  CLOCK    a pot spliced into the clock generator's timing   -> the sweep runs fast and wanders
  HISS     a bodge wire from the clock into the line output  -> clock noise leaks into the wet
  SQUEEZE  a fat electrolytic across the compander's cap     -> the wet ducks and pumps while you play
  FLIP     a swapped lead on the mixing amp                  -> the right wet slides back in phase with the left (mono comb)
  RUST     kapton over the second line's pins                -> fewer stages: darker, held samples
  FEED     a resistor from line A's output back to its input -> the line feeds itself: flanging
  CHIP     three jumpers on the LFO's shape pins             -> Stock (triangle) / Steps (six steps) / Dice (random)
  BEND     the toggle that switches all of it in (down = the stock pedal)
Glacier mask (icy pale blue), a hammerhead shark in the copper, REV GC-69.

Q-Links in COLUMNS (the house direction): left column (bank 1) Clock, Hiss, Squeeze, Flip; right column (bank 2)
Rust, Feed, Chip, BEND. The two-column layout is registered here at import (the Lost Hertz / Puddlez way), so
bent_board.py stays identical to MoodRing's master. The glacier mask and the shark are registered here too.
"""

import bent_board as bb

# ---- Widez's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("glacier", dict(sub=(24, 70, 112), pour=(70, 138, 188), hi=(92, 160, 208), hi2=(130, 190, 228),
                                    hatch=(110, 176, 216), panel=(8, 28, 48), line=(236, 248, 255),
                                    dim=(196, 224, 240), edge=(12, 42, 72), bevel=(96, 164, 210)))

_mascot_mask = bb.mascot_mask


def _shark_mask(kind, x, y, s=1.0):
    """A hammerhead from above: the T-shaped head with an eye at each end, a tapering body, swept pectoral fins, a
    dorsal fin's shadow line and a forked tail. Swims to the right."""
    if kind != "hammerhead":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    def ell(cx, cy, rx, ry, fill=255):
        a, b = T(cx - rx, cy - ry), T(cx + rx, cy + ry)
        d.ellipse([bb.P(a[0]), bb.P(a[1]), bb.P(b[0]), bb.P(b[1])], fill=fill)

    # the hammer: a wide cross-bar at the nose, thick in the middle, tapering to rounded tips (the shark swims left)
    poly([(26, 70), (40, 52), (58, 44), (58, 150), (40, 142), (26, 124)])
    poly([(0, 10), (14, 4), (40, 20), (56, 44), (56, 150), (40, 174), (14, 190), (0, 184), (6, 150), (10, 97), (6, 44)])
    ell(10, 6, 14, 12)
    ell(10, 188, 14, 12)
    # the body: a long torpedo, tapering to the tail
    poly([(52, 66), (120, 56), (200, 66), (270, 82), (336, 94), (270, 106), (200, 126), (120, 138), (52, 128)])
    # the pectoral fins: short, swept back
    poly([(112, 58), (146, 20), (186, 4), (170, 50), (156, 62)])
    poly([(112, 136), (146, 174), (186, 190), (170, 144), (156, 132)])
    # the tail: a tall upper lobe and a short lower one
    poly([(318, 90), (352, 50), (394, 12), (376, 80), (356, 100)])
    poly([(330, 98), (352, 120), (376, 150), (352, 106)])
    # the eyes, cut out of the hammer's tips
    ell(10, 6, 4.5, 4.5, 0)
    ell(10, 188, 4.5, 4.5, 0)
    # gill slits
    for k in range(4):
        gx = 76 + k * 11
        poly([(gx, 76), (gx + 3, 76), (gx + 5, 118), (gx + 2, 118)], 0)
    # the line along the back
    extras.append((bb.bezier(T(70, 97), T(150, 95), T(230, 99), T(320, 94), 30), 2.0))
    # a bubble trail
    for k, (cx, cy) in enumerate(((-18, 70), (-34, 56), (-46, 76))):
        dots.append((T(cx, cy)[0], T(cx, cy)[1], (6 - k * 1.2) * s))
    return m, extras, dots


bb.mascot_mask = _shark_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)

# ---- the parts -------------------------------------------------------------------------------------------------
U1 = (470, 108)          # clock generator
RV1 = (410, 188)         # CLOCK pot in the timing line
U2 = (700, 122)          # BBD line A
U3 = (700, 318)          # BBD line B
U4 = (470, 300)          # triangle LFO
U5 = (880, 238)          # compander
C9 = (860, 336)          # SQUEEZE cap
U6 = (880, 430)          # mixing amp
R12 = (600, 820, 206)    # FEED resistor (x0, x1, y)
JMP = (478, 388)         # CHIP jumpers


def parts(d, lyr):
    _ = lyr
    bb.crystal(d, 420, 60, "4.000")
    bb.silk_text(d, (398, 36), "Y1", 13)
    bb.dip(d, U1[0], U1[1], 8, 120, 44, ["CLOCK GEN", "2-PHASE"], print_size=13)
    bb.silk_text(d, (U1[0] - 90, U1[1] + 30), "U1", 14)
    bb.trimpot(d, RV1[0], RV1[1], 28, 60)
    bb.silk_text(d, (RV1[0] - 14, RV1[1] + 24), "RV1", 13)
    bb.dip(d, U2[0], U2[1], 16, 190, 58, ["BBD  A", "1024 STAGE"], print_size=14)
    bb.silk_text(d, (U2[0] - 138, U2[1] + 36), "U2", 14)
    bb.dip(d, U3[0], U3[1], 16, 190, 58, ["BBD  B", "1024 STAGE"], print_size=14)
    bb.silk_text(d, (U3[0] - 138, U3[1] + 36), "U3", 14)
    bb.dip(d, U4[0], U4[1], 8, 120, 42, ["LFO TRI", "DUAL OP"], print_size=13)
    bb.silk_text(d, (U4[0] - 86, U4[1] - 34), "U4", 14)
    bb.dip(d, U5[0], U5[1], 8, 100, 40, ["COMPAND", "2-CH"], print_size=13)
    bb.silk_text(d, (U5[0] + 66, U5[1] - 30), "U5", 14)
    bb.electrolytic(d, C9[0], C9[1], 22, "470u")
    bb.silk_text(d, (C9[0] + 28, C9[1] + 24), "C9", 12)
    bb.dip(d, U6[0], U6[1], 8, 96, 40, ["MIX AMP", "A - B"], print_size=13)
    bb.silk_text(d, (U6[0] + 66, U6[1] + 6), "U6", 14)
    bb.resistor(d, R12[0], R12[1], R12[2])
    bb.silk_text(d, (R12[0] + 40, R12[2] - 30), "R12", 13)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 34 + k * 34 - 12, JMP[1] - 10, JMP[0] - 34 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 52, JMP[1] + 16), "JP1  STOCK STEPS DICE", 12)
    bb.ceramic(d, 590, 238, 9, "10n")
    bb.led(d, 1160, 380, 9, (222, 30, 38))
    bb.silk_text(d, (1140, 398), "CHECK", 12)


SPEC = dict(
    mask="glacier",
    title="WIDEZ",
    rev="REV GC-69",
    mascot=("hammerhead", 470, 440, 0.60),
    seed=69,
    top=[
        dict(kind="knob", param="Clock", name="Clock", pad_dx=LPAD, to=(RV1[0] - 14, RV1[1] + 8),
             path=bb.route_hv(lpad(0), (RV1[0] - 14, RV1[1] + 8))),
        dict(kind="knob", param="Hiss", name="Hiss", pad_dx=LPAD, to=(U2[0] + 100, U2[1] + 18),
             path=bb.route_hv(lpad(1), (U2[0] + 100, U2[1] + 18))),
        dict(kind="knob", param="Squeeze", name="Squeeze", pad_dx=LPAD, to=(C9[0] - 20, C9[1] + 14),
             path=bb.route_hv(lpad(2), (C9[0] - 20, C9[1] + 14))),
        dict(kind="knob", param="Flip", name="Flip", pad_dx=LPAD, to=(U6[0] - 56, U6[1] + 10),
             path=bb.route_hv(lpad(3), (U6[0] - 56, U6[1] + 10))),
    ],
    bottom=[
        dict(kind="knob", param="Rust", name="Rust", pad_dx=RPAD, to=(U3[0] + 100, U3[1] - 20),
             path=bb.route_hv(rpad(0), (U3[0] + 100, U3[1] - 20))),
        dict(kind="knob", param="Feed", name="Feed", pad_dx=RPAD, to=(R12[1] - 6, R12[2]),
             path=bb.route_hv(rpad(1), (R12[1] - 6, R12[2]))),
        dict(kind="seg", param="Chip", name="Chip", options=["Stock", "Steps", "Dice"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U1[0] + 62, U1[1]), (U2[0] - 96, U2[1] - 14)],                               # clock -> line A
        [(U1[0] + 40, U1[1] + 26), (U1[0] + 40, 244), (U3[0] - 96, U3[1] - 14)],       # clock -> line B
        [(U4[0] + 40, U4[1] - 26), (U4[0] + 40, 250), (580, 250), (580, U2[1] + 20)],  # LFO -> line A delay
        [(U2[0] + 96, U2[1]), (U5[0] - 52, U5[1] - 12)],                               # line A -> compander
        [(U3[0] + 96, U3[1]), (U5[0] - 52, U5[1] + 12)],                               # line B -> compander
        [(U5[0], U5[1] + 22), (U6[0], U6[1] - 22)],                                    # compander -> mix amp
        [(C9[0], C9[1] - 22), (U5[0] + 20, U5[1] + 22)],                               # control cap
    ],
    parts=parts,
    tape=[(620, 400, 70, 20, -8, 69)],
    wires=[
        ((U1[0] + 50, U1[1] - 22), (560, 70), (780, 60), (U2[0] + 80, U2[1] - 28), (226, 60, 60)),             # HISS
        ((U6[0] - 40, U6[1] - 22), (800, 380), (760, 400), (U6[0] - 60, U6[1] + 22), (60, 160, 236)),          # FLIP
        ((RV1[0] + 12, RV1[1] - 10), (420, 150), (430, 132), (U1[0] - 50, U1[1] + 20), (240, 200, 40)),        # CLOCK
    ],
    leads=[((R12[0] - 6, R12[2]), (U2[0] - 60, U2[1] + 30), 20, 160, (220, 40, 40), 50)],                      # FEED
    glue=[(C9[0], C9[1], 36, 28)],
    kapton=[(U3[0] - 20, U3[1] + 34, 80, 14, 6, 69)],
    sticker=(1190, 396),
    notes=[
        (360, 232, "wobble the clock", 19, -3),
        (560, 40, "leak some hiss", 19, 3),
        (790, 372, "fat cap", 19, 3),
        (738, 508, "flip a lead", 19, -3),
        (322, 376, "pick a chip", 19, 4),
        (690, 226, "feed the fin", 19, -4),
        (580, 380, "rust the stages", 19, 3),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(920, 557), (933, 550), (948, 540)]],       # starts clear of the tag's T
    skulls=[(1150, 120, 10)],
    stars=[(352, 128), (930, 300)],
    tag=(832, 530),
    legend=(360, 566),
)

PRODUCT = "Widez"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Clock": (0.35, "35 %"), "Hiss": (0.2, "20 %"), "Squeeze": (0.0, "Off"), "Flip": (0.4, "40 %"),
        "Rust": (0.5, "50 %"), "Feed": (0.15, "15 %"), "Chip": (1, ""), "Bend": (1, "")}
