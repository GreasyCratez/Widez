// Widez.cpp - Widez: a "dimension" stereo widener with a mid / side utility, an insert effect for standalone MPCs,
// modelled on the DC-2 Dimension C pedal.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/widez_engine.h (signal flow in its header), the parameter list in src/widez_params.h, the
// defaults / settings map / factory programs in src/widez_map.h (shared with the tests). This file feeds the engine
// and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Widez never calls the host, never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread. The CHECK lamp is drawn by the
// skin straight from the Engage parameter.
//
// MIDI: effects get none on the MPC.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "widez_engine.h"
#include "widez_map.h"
#include "widez_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace wzp;

class Widez : public mpc::Plugin
{
public:
    Widez() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        // the pedal face
        addParam(choiceParam("mode", "Mode", { "1", "2", "3", "4" }, (int)kDef[kMode]));
        sw("engage", "Engage", kEngage);
        // ours, on the deck
        addParam(choiceParam("voice", "Voice", { "Pedal", "Rack" }, (int)kDef[kVoice]));
        knob("depth", "Depth", kDepth);
        knob("width", "Width", kWidth);
        knob("mid", "Mid", kMid);
        knob("side", "Side", kSide);
        knob("sidetone", "Side Tone", kSideTone);
        knob("bassmono", "Bass Mono", kBassMono);
        knob("mix", "Mix", kMix);
        sw("monocheck", "Mono Check", kMonoCheck);
        // BENT page: circuit bends on the BBD board. Plugin-only; inert while Bend is down.
        knob("b_clock", "Clock", kBClock);        // the BBD clock runs fast and wanders: the sweep speeds up and drifts
        knob("b_hiss", "Hiss", kBHiss);           // clock noise leaks into the wet
        knob("b_squeeze", "Squeeze", kBSqueeze);  // the compander misfires: the wet ducks while you play
        knob("b_flip", "Flip", kBFlip);           // a polarity swap: the right wet is pulled in phase with the left (mono comb)
        knob("b_rust", "Rust", kBRust);           // fewer BBD stages: darker, held samples
        knob("b_feed", "Feed", kBFeed);           // the lines feed back into themselves: flanging
        addParam(choiceParam("b_chip", "Chip", { "Stock", "Steps", "Dice" }, 0));   // the LFO chip: triangle, six steps, random
        addParam(boolParam("b_bend", "Bend", false));                              // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Widez: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        engine_.set(toSettings(v));

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        switch (index)
        {
            case kLevel: case kMid: case kSide:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)wz::levelDb(v)); out = buf; return true;
            case kDepth: case kWidth:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(wz::pct200(v) * 100.0f)); out = buf; return true;
            case kMix:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(wz::mixFrac(v) * 100.0f)); out = buf; return true;
            case kSideTone:
            {
                const int t = (int)std::lround((wz::clamp127(v) - 64.0f) / 64.0f * 100.0f);
                if (t == 0) out = "Flat"; else { std::snprintf(buf, sizeof buf, t < 0 ? "Dark %d" : "Bright %d", std::abs(t)); out = buf; }
                return true;
            }
            case kBassMono:
            {
                const float f = wz::bassHz(v);
                if (f <= 0.0f) out = "Off"; else { std::snprintf(buf, sizeof buf, "< %d Hz", (int)std::lround(f)); out = buf; }
                return true;
            }
            case kBClock: case kBHiss: case kBSqueeze: case kBFlip: case kBRust: case kBFeed:
                if (iv <= 0) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(wz::clamp127(v) / 127.0f * 100.0f)); out = buf; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Widez";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('W', 'i', 'd', 'z');   // == "uid" in plugin.json
        i.version = 1020;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    wz::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Widez)
