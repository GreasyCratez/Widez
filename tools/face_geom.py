"""Widez face geometry, shared by the painter (face_paint.py), the 3D bake (render_pedal.py) and make_skin.py.
No dependencies.

Face units: 344 wide x 590 tall, origin top left, measured on the reference photo (briefs/Widez-ref, never shipped):
the compact four-key "dimension" pedal seen straight down (the 0.1.x 2D face used the same units as pixels).
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 344, 590
PED_W = 2.75                                 # inches across
PED_L = PED_W * FH / FW                      # 4.72 long
UNIT = PED_W / FW                            # inches per face unit

H = 1.06                                     # the lower body (it stands in front of the upper housing)
H_UP = 0.96                                  # the upper housing round the black panel

UPPER = (0.058 * FW, 0.942 * FW)             # the upper housing is a little narrower than the lower body
HOOD_V = 0.343 * FH                          # the lower body's back edge (its rolled shoulder)
PANEL = (0.088 * FW, 0.012 * FH, 0.912 * FW, 0.317 * FH)      # the black control panel
PAD = (0.052 * FW, 0.662 * FH, 0.948 * FW, 0.972 * FH)        # the rubber pedal pad (the pedal switch)

KEY_CX = tuple(f * FW for f in (0.279, 0.424, 0.570, 0.715))  # the four push keys
BOX_V = 0.085 * FH                           # the numbered boxes' centre
BOX_HALF = 10.5
SLOT_W, SLOT_H = 31, 54                      # the black slot a key stands in
SLOT_V0 = BOX_V + BOX_HALF + 5               # the slot's far end
KEY_W, KEY_H = 25, 48
KEY_V = SLOT_V0 + SLOT_H / 2                 # the key's centre
KEY_UP, KEY_DOWN = 0.150, -0.050              # key tops above the housing: standing / pushed in

LED = (0.497 * FW, 0.0565 * FH)              # the CHECK lamp, between boxes 2 and 3
LED_R = 6.6

JACK_UP_V = 0.262 * FH                       # OUTPUT B: chrome, left side of the upper housing
JACK_LO_V = 0.394 * FH                       # the two dark studs on the lower body's sides

# paint chips: (x, y) as fractions of the face, radius in face units, pale rim or not
CHIPS = ((0.028, 0.368, 4.6, 1), (0.074, 0.358, 2.0, 0), (0.270, 0.355, 2.6, 0), (0.800, 0.354, 3.2, 1),
         (0.952, 0.364, 3.6, 0), (0.978, 0.386, 2.0, 0),
         (0.975, 0.442, 2.4, 0), (0.978, 0.502, 3.0, 1), (0.968, 0.526, 1.5, 0), (0.972, 0.630, 2.8, 0),
         (0.978, 0.664, 1.6, 0), (0.970, 0.912, 2.4, 0),
         (0.030, 0.966, 3.8, 1), (0.062, 0.985, 2.0, 0), (0.022, 0.930, 1.8, 0),
         (0.074, 0.030, 3.0, 0), (0.071, 0.152, 1.8, 0),
         (0.022, 0.618, 3.2, 0), (0.584, 0.419, 2.2, 0))


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
