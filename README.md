# Widez

A stereo widener for Akai MPC standalones, modelled on the DC-2 Dimension C pedal (a GreasyCratez recreation: our own
code, no brand, logo or text of the original anywhere in the plugin). The mono sum feeds two BBD-style delay lines
swept slowly in antiphase, each line goes into the two outputs with opposite polarity: the sound grows wide and
deep without a wobble you can hear as vibrato. Four modes (the pedal's four buttons) in a Pedal and a Rack voicing,
plus a mid / side utility (width, mid, side, side tone, bass mono, mix, mono check) and a BENT page of circuit bends.
The dimension is added to the side only, so the mono sum of the output is the mid signal untouched.

- uid `Widz`, version 0.2.0, effect (stereo in / stereo out), BENT rev GC-69 (glacier-blue board, a hammerhead in the
  copper).
- Needs MPC OS 3.10.1 or later with External Plugin Support on (Preferences > Enhancements (Beta)). On the MPC Sample
  it runs as Knob FX (see below). Effects only: there is no MIDI in or out.

## Controls

The pedal's own (on the face, all touchable):

- **The four keys 1..4** pick the mode, one down at a time: 1 subtle, 4 widest and most moving.
- **The rubber pad** (touch it) switches the effect on and off; the CHECK lamp is lit when on (true bypass, bit-exact dry).

The deck (ours, not on the pedal): **VOICE** Pedal or Rack (the 1979 studio unit's slightly slower, shallower, brighter
voicing, our reading); **DEPTH** how far the delay lines swing, 0..200 % (noon = the pedal's own); **MIX** how much
dimension is added; **WIDTH** the side signal, 0..200 %; **MID** and **SIDE** +-12 dB; **SIDE TONE** a dark to bright
tilt on the side; **BASS MONO** removes the side below 40..400 Hz (Off at the bottom) so the low end stays centred;
**LEVEL** +-12 dB (parameter 0, unity at noon); **MONO CHECK** sums the output to mono to audition it; **EFFECT ON** and
the stomp key. THE FIELD draws the stereo picture of the selected mode (a goniometer-style cloud: mid vertical, side
across).

## Pages and Q-Links (MPC Key 61)

Function keys: **PEDAL**, **BENT**. Q-Links are vertical columns of four, read top to bottom:

| Column | Q-Links | Controls |
|---|---|---|
| A WIDEN | 13, 9, 5, 1 | Mode, Voice, Depth, Mix |
| B MID + SIDE | 14, 10, 6, 2 | Width, Mid, Side, Side Tone |
| C OUTPUT | 15, 11, 7, 3 | Bass Mono, Level, Mono Check, Effect On |

The pedal has no knobs, so the Q-Link columns live on the deck. Program Mode Q-Links: the same three columns.

BENT: two columns, 13 / 9 / 5 / 1 = Clock, Hiss, Squeeze, Flip; 14 / 10 / 6 / 2 = Rust, Feed, Chip, BEND.

## BENT (REV GC-69)

All inert while BEND is down (bit-identical to the stock pedal, tested). Clock: the sweep runs fast and wanders. Hiss:
clock noise leaks into the wet. Squeeze: the compander misfires, the wet ducks and pumps while you play. Flip: a swapped
lead pulls the right wet back in phase with the left (mono comb, on purpose). Rust: fewer BBD stages, darker with held
samples. Feed: the lines feed back into themselves (flanging). Chip: Stock (triangle) / Steps (six steps) / Dice
(random).

## Programs (18)

Init, Subtle Glue, Studio Sheen, Wide Guitar, Full Spread, Bass Safe, Mid Focus, Side Air, Rack Pad, Mono Fold,
Vocal Space, Synth Spread, Drum Room, Mono Check Max, and four "Bent:" programs (Hissy Tape, Flipped Phase, Pumping
Shark, Feedback Fin).

## MPC Sample (Knob FX)

shortName `WIDEZ`. On the MPC Sample there is no screen: these six are the whole pedal; everything else stays at
program 0's value (engaged, Mode 2, Pedal voicing, Depth / Width / Mix 100 %, flat mid / side, Bass Mono off). Init
widens the sound with no touch.

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Mode (1-4) | Voice (Pedal / Rack) |
| 2 | Width (0-200 %) | Depth |
| 3 | Mix | Bass Mono |

## How it works, and what is measured

See `docs/DESIGN.md`. Measured offline by `tests/dsp_test.cpp` (all pass): bypass bit-exact; Bend Off bit-identical; a
flat M/S section with Mix 0 is transparent; L/R correlation on a mono source Pedal 0.69 / 0.54 / 0.40 / 0.26 and Rack
0.83 / 0.73 / 0.62 / 0.51 for modes 1..4; mono-sum deviation 0.00 dB in every 1/3 octave; Width 0 % is mono, 200 %
doubles the side; Bass Mono removes a low side signal; no clicks switching on and off; every program finite; 20 s of
random settings and block sizes stay bounded.

Levels (house level check, plucked saw and pad against bypass): Init +0.7 / +1.3 dB, peak 0.71; all 18 programs between
-1.8 and +2.8 dB, peaks at most 0.91. The mid is trimmed by up to 1 dB when the dimension is up, so the mono sum is
that much below the input (a level trim, not a comb).

## CPU and memory

About 0.2 % of one PC core on average in the host simulator (about 460 x real time with every bend up); the MPC is
slower and has not been measured. Memory: two 8192-sample delay lines per instance, allocated once in the constructor.
Nothing is allocated, locked, logged or read from disk in `process()`; no threads.

## Not implemented / our reading

- The mode rates, swings and gains, the delay bases, the BBD bandwidth and the Rack voicing are our reading: the maker
  publishes no numbers.
- The pedal's own mono sum combs a little; ours does not (the dimension is side-only).
- A mono input has no side signal: Widez builds it from the two delay lines, as the pedal does. A stereo input keeps
  its own side, and Width / Side shape it.
- No MIDI, no expression input.

## Look

0.2.0 (skin only): the same pedal as a 3D object, path-traced, standing on a butcher-block desk. A satin pale-lilac
compact enclosure in two castings with rolled edges and paint chipped to the metal in a few places; the black panel
with four numbered cream push keys standing in real slots (the selected one is pushed in and its number box lights
up), the CHECK lamp, the MODE SELECTOR bar, OUTPUT B / OUTPUT A / INPUT legends, side jacks, the thumbscrew and the
raised rubber pad with the Greasy.wtf mark moulded in it where the maker's logo sits on the real pedal. "Widez" is in
letterforms drawn for it, "WZ-2" where the model code sits. The deck beside it is ours and labelled so; it lies on the
desk and its knobs are rendered ones with an engraved white line.

## Status

0.2.0 (skin only): built and tested offline (build_all clean, validator 0 errors / 0 warnings, host_sim PASS); tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-19.

0.1.1: a skin-only pass (2026-12-10); built and tested offline; not installed on any MPC; not seen on the MPC screen;
not heard on hardware. (python tools/build_all.py: DSP tests, validator 0 errors / 0 warnings, native + arm32 + arm64,
host_sim PASS. Q-Links.json is byte-identical to 0.1.0.)

0.1.2 (2026-12-13): the knobs follow a preset pick; built and checked offline 2026-12-14 (build_all clean, host_sim PASS, preset report PASS); no device test recorded for this version.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Montserrat, Jura and
Sedgwick Ave (OFL) are used for the skin art (licences in tools/fonts).

## Changes

* **0.2.0** (2026-12-18): Skin only: a new 3D pedal skin (a rendered pedal with real keys and pad, on a butcher-block desk with the deck beside it), larger value text, 48 px touch areas for the mode keys and the BENT Chip switch. No parameter, Q-Link or sound change. Built and tested offline; tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-19.
* **0.1.4** (2026-12-16): VOICE Rack vs Pedal was nearly inaudible (width 0.901 vs 0.909). Rack is now clearly slower, shallower and brighter (about 0.6x rate and swing, 0.65x wet gain, longer delays, 15 kHz bandwidth). The mono sum is unchanged, so levels stay matched. Built and tested offline; tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-17.
* **0.1.3** (2026-12-14): Skin only: the pedal pad now carries the Greasy.wtf mark in place of the old crate icon and GREASYCRATEZ lettering. No parameter, Q-Link or sound change.
* **0.1.2** (2026-12-13): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-10): Skin only: the face redrawn as lit hardware (castings, chamfered keys, chips, drawn
  wordmark, moulded pad logo), clearer deck captions. No parameter, Q-Link or sound change.
* **0.1.0** (2026-12-10): First build: pedal face, four modes in two voicings, mid / side utility, field display, BENT
  page, 18 programs.
