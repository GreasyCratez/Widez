// widez_params.h - Widez parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal's face: four square push buttons numbered 1..4 (the mode selector, one active at a time), the CHECK
// lamp and the pedal switch. It has no knobs. Everything else (voicing, mid / side balance, bass mono, mix, mono
// check) is ours and lives on the deck. Knobs are 0..127 like the rest of the family.

#pragma once

namespace wzp {

enum P
{
    kLevel,                                     // output trim, +-12 dB. Parameter 0 is nudged by the host on load.
    // --- the pedal face --------------------------------------------------------------------------------------------
    kMode,                                      // MODE SELECTOR 1..4: how wide and how moving
    kEngage,                                    // the pedal switch (CHECK lamp)
    // --- ours, on the deck -----------------------------------------------------------------------------------------
    kVoice,                                     // Pedal / Rack: the compact unit's voicing or the 1979 studio rack's
    kDepth,                                     // how far the delay lines move: 0..200 %, noon = the pedal's own
    kWidth,                                     // side signal gain 0..200 % (noon = 100 %)
    kMid,                                       // mid level, +-12 dB
    kSide,                                      // side level, +-12 dB (before Width)
    kSideTone,                                  // side tilt: dark .. bright, noon = flat
    kBassMono,                                  // below this frequency the side is removed (Off .. 400 Hz)
    kMix,                                       // how much of the dimension is added: 0..100 %
    kMonoCheck,                                 // sum the output to mono to audition it
    // --- BENT page: circuit bends on the BBD board, all inert while Bend is down ----------------------------------
    kBClock, kBHiss, kBSqueeze, kBFlip, kBRust, kBFeed, kBChip, kBend,
    kNumParams
};

}  // namespace wzp
