// widez_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "widez_engine.h"
#include "widez_params.h"

#include <cmath>
#include <initializer_list>

namespace wzp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                       // Level: 0 dB
    1, 1,                     // Mode 2, Engage on
    0, 64, 64, 64, 64, 64,    // Voice Pedal, Depth 100 %, Width 100 %, Mid 0 dB, Side 0 dB, Side Tone flat
    0, 127, 0,                // Bass Mono Off, Mix 100 %, Mono Check off
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline wz::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    wz::Settings s;
    s.level = v[kLevel]; s.depth = v[kDepth]; s.width = v[kWidth]; s.mid = v[kMid]; s.side = v[kSide];
    s.sideTone = v[kSideTone]; s.bassMono = v[kBassMono]; s.mix = v[kMix];
    s.mode = std::clamp(i(kMode), 0, 3);
    s.voice = std::clamp(i(kVoice), 0, 1);
    s.engage = b(kEngage);
    s.monoCheck = b(kMonoCheck);
    s.bend = b(kBend);
    s.bClock = v[kBClock]; s.bHiss = v[kBHiss]; s.bSqueeze = v[kBSqueeze]; s.bFlip = v[kBFlip];
    s.bRust = v[kBRust]; s.bFeed = v[kBFeed];
    s.bChip = std::clamp(i(kBChip), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The last four carry bends.
// Mode is an index (0 = button 1), Voice 0 = Pedal, 1 = Rack.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Subtle Glue", { { kMode, 0 }, { kWidth, 58 }, { kMix, 100 } } },
        { "Studio Sheen", { { kMode, 1 }, { kVoice, 1 } } },
        { "Wide Guitar", { { kMode, 2 }, { kDepth, 60 }, { kWidth, 64 } } },
        { "Full Spread", { { kMode, 3 }, { kWidth, 64 }, { kDepth, 56 } } },
        { "Bass Safe", { { kMode, 1 }, { kBassMono, 62 }, { kWidth, 80 } } },
        { "Mid Focus", { { kMode, 0 }, { kMid, 78 }, { kSide, 50 }, { kWidth, 64 } } },
        { "Side Air", { { kMode, 1 }, { kSide, 80 }, { kSideTone, 96 }, { kWidth, 74 }, { kMid, 58 } } },
        { "Rack Pad", { { kMode, 2 }, { kVoice, 1 }, { kDepth, 64 }, { kWidth, 60 }, { kMid, 60 } } },
        { "Mono Fold", { { kMode, 1 }, { kWidth, 22 }, { kMix, 70 } } },
        { "Vocal Space", { { kMode, 0 }, { kVoice, 1 }, { kWidth, 70 }, { kSideTone, 80 }, { kBassMono, 70 } } },
        { "Synth Spread", { { kMode, 3 }, { kVoice, 1 }, { kWidth, 64 }, { kDepth, 56 }, { kBassMono, 50 }, { kSideTone, 52 }, { kMid, 52 } } },
        { "Drum Room", { { kMode, 2 }, { kMid, 70 }, { kWidth, 76 }, { kMix, 90 }, { kBassMono, 66 } } },
        { "Mono Check Max", { { kMode, 3 }, { kMonoCheck, 1 }, { kWidth, 80 } } },
        { "Bent: Hissy Tape", { { kBend, 1 }, { kBHiss, 70 }, { kBRust, 60 }, { kMode, 2 } } },
        { "Bent: Flipped Phase", { { kBend, 1 }, { kBFlip, 80 }, { kMode, 1 } } },
        { "Bent: Pumping Shark", { { kBend, 1 }, { kBSqueeze, 80 }, { kBClock, 40 }, { kBChip, 1 } } },
        { "Bent: Feedback Fin", { { kBend, 1 }, { kBFeed, 70 }, { kBChip, 2 }, { kMode, 3 } } },
    };
    return p;
}

}  // namespace wzp
