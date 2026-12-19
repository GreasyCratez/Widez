# Widez: design notes

## What it recreates

The DC-2 Dimension C (1985), the compact "dimension" pedal: a mono input, two bucket-brigade delay lines swept by slow
triangle LFOs in antiphase, each line sent to the two outputs with opposite polarity, four push buttons (1 to 4,
one active at a time) that raise the width and the motion, a CHECK lamp, a pedal switch, no knobs. Sources (read
2026-12-10): reviews and descriptions of the DC-2 / DC-2W, and the maker's panel legends in the photo
(`briefs/Widez-ref/photo_front.jpg`, reference only, never shipped). No schematic, firmware, text or art was copied.
Every number below that the sources do not give is **our reading**.

## Engine (src/widez_engine.h)

- Mid M = (L+R)/2 and side S = (L-R)/2. M feeds two delay lines (A and B); their delay times are swung by one triangle
  LFO in antiphase (A = base + swing, B = base - swing). Cubic (Hermite) read; no per-sample transcendentals.
- Each line gets a touch of compander softness (x * (1 - 0.09 x^2)) and a one-pole low-pass: the BBD's bandwidth.
  Pedal voicing 8.5 kHz, Rack 15 kHz (0.1.4) (our reading).
- wet = K * MIX * (A - B): the two lines into the two outputs with opposite polarity (our reading of the pedal's
  mixing). It is added to the **side only**, so the mono sum of the output is the mid signal untouched: the dimension
  cannot comb in mono (measured: 0.00 dB deviation, every 1/3 octave, every mode). The real pedal's own mono sum combs
  a little; ours does not, on purpose ("mono compatibility is the point").
- Side chain: SIDE level, BASS MONO (two one-pole high-passes, 40..400 Hz, Off at the bottom), SIDE TONE (a tilt around
  1.2 kHz, +-8 dB), then WIDTH (0..200 %).
- MONO CHECK sums the output; LEVEL +-12 dB; the footswitch crossfades over 6 ms and is bit-exact dry once off.
- Level: the wet adds a little energy, so the output is trimmed by 1 / (1 + 0.22 K Width). Init: +0.7 dB plucked saw,
  +1.3 dB pad against bypass.
- BENT bends run only while Bend is up, with their own random generator, so Bend Off is bit-identical (tested).

### The modes (our reading; the maker gives no numbers)

| Mode | Pedal: rate, swing, K | Rack: rate, swing, K |
|---|---|---|
| 1 | 0.28 Hz, 0.22 ms, 0.45 | 0.38 Hz, 0.20 ms, 0.42 |
| 2 | 0.42 Hz, 0.38 ms, 0.58 | 0.56 Hz, 0.32 ms, 0.54 |
| 3 | 0.60 Hz, 0.58 ms, 0.70 | 0.76 Hz, 0.48 ms, 0.66 |
| 4 | 0.85 Hz, 0.84 ms, 0.82 | 1.10 Hz, 0.70 ms, 0.78 |

Base delays: Pedal 2.0 / 3.1 ms, Rack 2.6 / 4.0 ms (the 1979 studio rack unit, our reading: a little slower, a little
shallower, brighter). Measured on a mono noise source (`tests/dsp_test.cpp`): L/R correlation Pedal 0.69 / 0.54 / 0.40 /
0.26, Rack 0.83 / 0.73 / 0.62 / 0.51 (0.1.4); mono-sum deviation 0.00 dB.

## 3D face (0.2.0, 2026-12-18, skin only)

The same face made 3D (handbook pedal-3d-process.md and desk-and-margins.md, the Prismz route; Slicez is the sister
pedal). `tools/face_geom.py` holds the positions (the 0.1.x face units, 344 x 590), `face_paint.py` paints the flat
print, chip metal mask and relief, `render_pedal.py` bakes `chassis/desk.png`, `pedal.png` + `anchors.json` and
`pedal_down.png` (keys pushed in, number boxes lit; the touch keys are cut from the two renders), `render_deck.py` the
deck knob. `build_all.py` never calls Blender. To re-bake, from the plugin folder:
`python tools/face_paint.py`, `python tools/desk_wood.py --out build/desk`, then
`blender -b -P tools/render_pedal.py -- --desk`, `-- ` (nothing), `-- --down`, and
`blender -b -P tools/render_deck.py`.

| Part | 0.1.x (2D) | 0.2.0 |
|---|---|---|
| Enclosure | Height-map shading | Two bevelled castings, the lower one standing higher; print on the tops, chips as bare metal |
| Keys | Drawn chamfer | Rounded blocks in slots cut into the panel; the selected one sits low, its box lit |
| Pad | Drawn moulding | Gridded top displaced by the relief: raised lip and Greasy.wtf mark with real shadows |
| Jacks, lamp, thumbscrew | Flat blocks | Turned parts: chrome jack, two dark knurled studs, lamp bezel, knurled screw |
| Deck knobs | Drawn cap (C-rated) | Rendered knurled knob, lilac ring, engraved line (`knob_indent_line.py`) |
| Backdrop | Grey gradient | Butcher-block desk (`desk_wood.py`), 26 px margins, the deck lying on it |

Also: value text 19 -> 22 px, mode keys 44 -> 48 px wide, BENT Chip buttons 40 -> 48 px touch height (drawn as before).
Parameters, DSP and Q-Links are unchanged. The sections below on the 2D face describe 0.1.x. Not installed; not seen on
an MPC.

## The face (tools/make_skin.py)

Reference: `briefs/Widez-ref/photo_front.jpg` (straight-on, a worn unit). Body measured about 0.60 : 1 (ours 0.58 so the
jacks clear the deck).

| Real pedal | Ours |
|---|---|
| Satin pale lilac (about 158, 142, 187), worn through to bare metal in small chips | Same colour, soft sheen, edge bevels, scattered chips |
| Upper housing a little narrower than the lower body, black panel | Same, drawn with a lit step between them |
| Four square cream push keys, speckled, numbered 1..4 in boxes | Four keys in a black slot; the active key sits lower and darker and its number box fills in; each is a touch key (radio group on Mode) |
| Red CHECK lamp between 2 and 3 | Film strip bound to Engage: dull red dome off, red with a halo on (led_glow.py) |
| "MODE SELECTOR" white bar with pale end bars | Same |
| OUTPUT B (chrome jack on the upper left), OUTPUT A (MONO), INPUT, bronze jack nuts | Same legends in Jura (OFL) drawn at 3x and scaled for weight |
| Wordmark and model code in a black rounded face | "Widez" (0.1.0: a tiny hammerhead for the i's dot; 0.1.1: drawn letterforms, plain dot); "WZ-2"; same black ink |
| Black rubber pad with the maker's logo moulded in | Our crate and GREASYCRATEZ moulded there; the whole pad is the pedal switch |

What still differed at 0.1.0: the real keys are shinier with a faceted edge and the paint chips are larger; the panel
print is a little bigger than the real one (15 px minimum on the MPC screen); the lower body's shoulders were drawn
flatter. The 0.1.1 pass below closes these.

## Reskin 2026-12-10 (0.1.1, skin only)

A second design pass on the face, against the same photo (`briefs/Widez-ref/photo_front.jpg`), following the Slicez
page and `pedal-face-process.md`. No parameter, uid, Q-Link slot or DSP changed: `skins/Q-Links.json` is byte-identical
to 0.1.0 and the three column frames did not move. Five look-and-fix rounds against `compare.png` and
`compare-crop.png` (key row, lower body), then a sixth after the coordinator's review (see "Review" below).

| Part | Real pedal (photo) | 0.1.0 | 0.1.1 |
|---|---|---|---|
| Castings | Two die-cast pieces with rounded edges; the lower body has a rolled, lit shoulder and stands in front of the upper housing | Flat fill with a side bevel, a thick dark band at the step | Each casting lit from the top left (height-map shading): bright top and left edges, shaded right and bottom, a 13 px lit shoulder, a thin shaded gap where the housing meets the body |
| Finish | Satin pale lilac, about (158, 142, 187) | Same colour, flat | Same colour, satin sheen from the left, slightly muted; no sparkle (the real one has none) |
| Wear | Chips to bare metal along the shoulder, down both sides, at the corners | 56 small round dots | 19 placed flakes, dark bare metal (about 84, 81, 82), angular, a few large ones with a paler rim of lifted paint, in clusters: the shoulder line, the right edge, the lower-left corner, two on the upper housing's edge, one on the face. None touches lettering, none rings the pad |
| Push keys | Tall cream keys (about 1 : 2), speckled grey-green, standing in black slots | Short flat keys, a hairline on top, the selected one dark grey | 25 x 48 px keys with a four-facet chamfer, a gloss band, fine speckle (key 4 the most flecked, as on the photo), standing towards the light in a 31 x 54 slot. Selected = pushed in (shifted into the slot's shade, still cream) **and** its number box lit, so the mode reads at a glance |
| Panel print | Bold grotesque, cream | Jura with a stroke | Montserrat ExtraBold set a little narrow (OFL), heavy chevron arrows drawn at 4x, anti-aliased A / B boxes |
| Wordmark | Heavy rounded geometric, one stroke weight, black | Jura with a stroke; a hammerhead for the i-dot | Letterforms drawn here from centre lines (stroke 8.5 px, cap 60 px, wide squared bowls, round ends, 11.5 px between letters): medium weight like the real one, still the hero of the lower body. Plain round i-dot |
| Model code | Lighter weight under the wordmark's right end | WZ-2 | WZ-2, lighter, tucked under the z |
| Rubber pad | Charcoal rubber, lit lip, the maker's logo raised | Outline emboss | Lit rim; our crate and GREASYCRATEZ are a raised moulding (lit flank, shaded flank, short cast shadow) |
| CHECK lamp | Midway between boxes 2 and 3, a little above their centre line, under CHECK | 22 px lens image; its halo reached the lit number box | 20 px image, 0.0565 down the body, boxes 20 px and 3.5 px lower with a tighter glow of their own: the halo (led_glow pads 6 px) clears both boxes |
| Top margin | - | Panel 11 px from the page top | Pedal starts at y = 12 (panel at 19) |

The shark i-dot is gone: at 1x it read as a "T" on the i, not as a shark (the handoff's doubt was right). The hammerhead
stays on the BENT board, where it has room.

Deck: the EFFECT pill no longer says "EFFECT ON" in both states (it reads EFFECT, captioned THE PEDAL SWITCH when on,
BYPASSED when off); MONO CHECK is captioned AUDITION IN MONO / HEARING MONO; the foot line says what Mono Check does
("MONO CHECK SUMS LEFT + RIGHT TO ONE": the old "HEAR THE MID ALONE" was a second name for the same thing); the legend
is two rows (MID, SIDE) so nothing crowds; the stomp key's ON / OFF is moulded like the pad's logo.

What still differs from the photo, and why:
- The print is larger than the real one (15 px minimum on the MPC screen), so MODE SELECTOR's bars are a little shorter.
- The number boxes are bigger and bolder than the real hairline boxes: they are the selected-mode cue.
- The wordmark is five letters, not eleven, so it is set larger than the real one; the real face's stencil cuts are
  not copied.
- The real grotesque is not shipped; Montserrat stands in.
- The chips are fewer than the photo's (kept calm on purpose).
- The side jack nuts are drawn as blocks, the photo's are round studs seen at an angle.
- BENT's mask reads as a mid blue rather than an icy pale blue (not touched in this pass).

Review (2026-12-10, the coordinator, after round five), all fixed in round six:
1. The chips read as an even grey speckle round the whole edge (58 of them). Now 19, darker, clustered as on the photo.
2. The wordmark was much heavier than the real one (stroke 11 px). Now 8.5 px with more air between letters.
3. The lamp's halo touched the lit "2" box. Lamp, boxes and their glow re-set as in the table.
4. BENT: the "bent" tag ran into its own arrow. `tools/bent_spec.py`: tag 8 px left, the arrow starts right of the T.
   Mask colour and the note tucked behind the Chip card are family details and stay.

Not installed on any MPC; not seen on the MPC screen.

## Why the Q-Links are on the deck

The pedal has no knobs, so there is nothing to put Q-Links on. The face is touch only (the four keys, the pad) and the
deck carries three columns of four: WIDEN (Mode, Voice, Depth, Mix), MID + SIDE (Width, Mid, Side, Side Tone),
OUTPUT (Bass Mono, Level, Mono Check, Effect On). The two switches are drawn the height of a knob cell with a caption,
so all three frames are the same size. The far-right picture panel is THE FIELD: a goniometer-style cloud (mid
vertical, side across) per mode and voicing, drawn from the measured side / mid ratios; the stomp key under it is a
second touch for Engage.

## MPC Sample (Knob FX)

Normal: Mode, Width, Mix. SHIFT: Voice, Depth, Bass Mono. Program 0 is engaged, Mode 2, Width 100 %, Mix 100 %, so it
sounds wide with no touch.

## Reviews

2026-12-10: five look-and-fix rounds against `briefs/Widez-ref/compare.png`, framed and clean previews opened after
every build. Round 1 (first render): wordmark too thin and colliding with the model code, keys dark, jacks lost in the
shadow, body too dark. Round 2: wordmark and panel print weight (3x drawing with a fractional stroke), body colour
matched to the photo. Round 3: the BENT shark read as a jet (fixed: wide hammer, short pectoral fins), notes off the
parts, keys lighter. Round 4: pad and chips, model code position. Round 5: BENT notes, field cloud ratios from the
measured correlations.
