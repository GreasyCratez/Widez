// widez_engine.h - Widez DSP: a stereo "dimension"-style widener plus a mid / side utility, modelled on the behaviour of the
// DC-2 Dimension C pedal as reviews and its manual describe it.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per sample):
//   in L/R -> mid M = (L+R)/2, side S = (L-R)/2
//   M -> two BBD-style delay lines (A, B), their delay times swung by two triangle LFOs in antiphase;
//        each line gets a gentle low-pass (the BBD's bandwidth) and a touch of compander softness;
//        [BENT: clock rate and wander, feedback, rust (darker + held samples), hiss, squeeze (pumping), LFO chip]
//   wet = MODE gain * MIX * (A - B)                      the two lines go into the two outputs with opposite polarity
//        [BENT: flip pulls the polarity of the right output's wet back towards the left's]
//   side total = S * SIDE + wet side part -> bass mono (high-pass) -> side tone (tilt) -> WIDTH
//   out L = M * MID + wet mid part + side total, out R = M * MID + wet mid part - side total
//   -> MONO CHECK (sum) -> LEVEL (+-12 dB) -> the footswitch (crossfaded, bit-exact dry once it is off).
//
// Because the dimension is added only to the side, the mono sum of the output is the mid signal, untouched: the
// effect cannot comb in mono (with BENT Flip down). Our reading: the pedal's own mono sum combs a little.
//
// BENT: all bends are gated by the Bend master and use their own random generator, so the stock path is bit-identical
// while Bend is Off.
//
// Realtime: nothing is allocated in process(); the delay lines are sized once in prepare(). No transcendental
// functions per sample: pow / exp / tan are per block.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace wz {

constexpr float kPi = 3.14159265358979f;
constexpr int kBlk = 32;                // control-rate step
constexpr int kLineBits = 13;           // 8192 samples: 42 ms at 192 kHz, far more than the 6 ms needed
constexpr int kLine = 1 << kLineBits;
constexpr int kLineMask = kLine - 1;

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

// --- parameter laws ----------------------------------------------------------------------------------------------
inline float levelDb(float v) { v = clamp127(v); return v <= 64.0f ? (v - 64.0f) / 64.0f * 12.0f : (v - 64.0f) / 63.0f * 12.0f; }
inline float levelGain(float v) { return std::pow(10.0f, levelDb(v) / 20.0f); }
// Depth and Width: 0..200 %, noon (64) = 100 %
inline float pct200(float v) { v = clamp127(v); return v <= 64.0f ? v / 64.0f : 1.0f + (v - 64.0f) / 63.0f; }
inline float mixFrac(float v) { return clamp127(v) / 127.0f; }
// bass mono: 0 = off, 1..127 = 40 .. 400 Hz (exponential)
inline float bassHz(float v) { v = clamp127(v); return v < 0.5f ? 0.0f : 40.0f * std::pow(10.0f, (v - 1.0f) / 126.0f); }
inline float toneT(float v) { return (clamp127(v) - 64.0f) / 64.0f; }                   // -1 .. +1

// --- the four modes of the two voicings (our reading of the pedal's description) ---------------------------------
//   rate Hz, depth ms (peak swing of each line), wet gain, base delay of line A / B in ms, wet low-pass Hz
struct Voice
{
    float rate[4];
    float depthMs[4];
    float k[4];
    float baseA, baseB;
    float lpHz;
};
inline const Voice& voice(int v)
{
    static const Voice pedal = { { 0.28f, 0.42f, 0.60f, 0.85f }, { 0.22f, 0.38f, 0.58f, 0.84f }, { 0.45f, 0.58f, 0.70f, 0.82f },
                                 2.0f, 3.1f, 8500.0f };
    // Rack (the 1979 studio unit, our reading): clearly slower, shallower and more open than the pedal: ~0.6x rate,
    // ~0.6x swing, ~0.65x wet gain (a subtler, more even widening), longer base delays, 15 kHz bandwidth against the
    // pedal's 8.5 kHz BBD. The mono sum is untouched either way, so the level stays matched.
    static const Voice rack = { { 0.23f, 0.34f, 0.46f, 0.66f }, { 0.13f, 0.21f, 0.31f, 0.45f }, { 0.27f, 0.35f, 0.43f, 0.51f },
                                3.2f, 5.2f, 15000.0f };
    return v ? rack : pedal;
}

struct Settings
{
    float level = 64, depth = 64, width = 64, mid = 64, side = 64, sideTone = 64, bassMono = 0, mix = 127;
    int mode = 1, voice = 0;
    bool engage = true, monoCheck = false;
    bool bend = false;
    float bClock = 0, bHiss = 0, bSqueeze = 0, bFlip = 0, bRust = 0, bFeed = 0;
    int bChip = 0;
};

class Engine
{
public:
    Engine() : lineA_((size_t)kLine, 0.0f), lineB_((size_t)kLine, 0.0f) { prepare(48000.0f); }

    void prepare(float fs)
    {
        fs_ = fs > 8000.0f ? fs : 48000.0f;
        reset();
    }

    void reset()
    {
        std::fill(lineA_.begin(), lineA_.end(), 0.0f);
        std::fill(lineB_.begin(), lineB_.end(), 0.0f);
        w_ = 0;
        phase_ = 0.0f;
        lpA_ = lpB_ = holdA_ = holdB_ = 0.0f;
        sLo1_ = sLo2_ = sTilt_ = 0.0f;
        env_ = 0.0f;
        eng_ = s_.engage ? 1.0f : 0.0f;
        fbA_ = fbB_ = 0.0f;
        rng_ = 0x2545F491u;
        diceNow_ = diceTarget_ = 0.0f;
        diceCount_ = 0;
        wander_ = 0.0f;
        tick_ = false;
        outG_ = levelGain(s_.level);
        fresh_ = true;
    }

    void set(const Settings& s)
    {
        s_ = s;
        if (fresh_)                                  // first settings after a reset: no ramps, no pop
        {
            fresh_ = false;
            eng_ = s.engage ? 1.0f : 0.0f;
            outG_ = levelGain(s.level);
        }
    }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kBlk, n - i);
            control();
            run(inL + i, inR + i, outL + i, outR + i, m);
            i += m;
        }
    }

private:
    // --- per-block coefficients ------------------------------------------------------------------------------------
    void control()
    {
        const Voice& v = voice(s_.voice);
        const int md = std::clamp(s_.mode, 0, 3);
        const bool bend = s_.bend;
        const float bClock = bend ? clamp127(s_.bClock) / 127.0f : 0.0f;
        const float bRust = bend ? clamp127(s_.bRust) / 127.0f : 0.0f;
        bHiss_ = bend ? clamp127(s_.bHiss) / 127.0f : 0.0f;
        bSq_ = bend ? clamp127(s_.bSqueeze) / 127.0f : 0.0f;
        bFlip_ = bend ? clamp127(s_.bFlip) / 127.0f : 0.0f;
        bFeed_ = bend ? clamp127(s_.bFeed) / 127.0f * 0.55f : 0.0f;
        chip_ = bend ? std::clamp(s_.bChip, 0, 2) : 0;
        bRust_ = bRust;

        // clock wander: a slow random walk on the LFO rate, only while the Clock bend is up
        if (bClock > 0.0f)
        {
            wander_ += (rnd() - 0.5f) * 0.08f - wander_ * 0.02f;
            wander_ = clampf(wander_, -1.0f, 1.0f);
        }
        const float rate = v.rate[md] * (1.0f + bClock * 7.0f) * (1.0f + bClock * 0.6f * wander_);
        rate_ = rate;
        dPhase_ = rate * kBlk / fs_;
        const float ms = fs_ * 0.001f;
        baseA_ = v.baseA * ms;
        baseB_ = v.baseB * ms;
        depthSmp_ = v.depthMs[md] * pct200(s_.depth) * ms;
        k_ = v.k[md] * mixFrac(s_.mix);
        const float lpHz = v.lpHz + (1500.0f - v.lpHz) * bRust;
        lpC_ = 1.0f - std::exp(-2.0f * kPi * std::min(lpHz, fs_ * 0.45f) / fs_);
        // side chain
        const float f = bassHz(s_.bassMono);
        hpOn_ = f > 0.0f;
        hpC_ = hpOn_ ? 1.0f - std::exp(-2.0f * kPi * f / fs_) : 0.0f;
        tiltC_ = 1.0f - std::exp(-2.0f * kPi * 1200.0f / fs_);
        const float t = toneT(s_.sideTone);
        gLo_ = std::pow(10.0f, -8.0f * t / 20.0f);
        gHi_ = std::pow(10.0f, 8.0f * t / 20.0f);
        midG_ = levelGain(s_.mid);
        sideG_ = levelGain(s_.side);
        widthG_ = pct200(s_.width);
        outTarget_ = levelGain(s_.level) / (1.0f + 0.22f * k_ * widthG_);   // the wet adds energy: take most of it back
        engTarget_ = s_.engage ? 1.0f : 0.0f;
        engStep_ = kBlk / (0.006f * fs_);
        envA_ = 1.0f - std::exp(-1.0f / (0.004f * fs_));
        envR_ = 1.0f - std::exp(-1.0f / (0.120f * fs_));
    }

    float rnd()
    {
        rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5;
        return (rng_ >> 8) * (1.0f / 16777216.0f);
    }

    float lfo()
    {
        // triangle -1..1 from the phase (0..1)
        float tri;
        if (phase_ < 0.5f) tri = 4.0f * phase_ - 1.0f; else tri = 3.0f - 4.0f * phase_;
        if (chip_ == 1) tri = clampf(std::floor((tri * 0.5f + 0.5f) * 6.0f) / 5.0f * 2.0f - 1.0f, -1.0f, 1.0f);   // six steps
        if (chip_ == 2)
        {
            if (diceCount_ <= 0)
            {
                diceTarget_ = rnd() * 2.0f - 1.0f;
                diceCount_ = std::max(1, (int)(fs_ / std::max(0.05f, rate_) * 0.5f));
            }
            --diceCount_;
            diceNow_ += (diceTarget_ - diceNow_) * 0.0008f;
            tri = diceNow_;
        }
        return tri;
    }

    static float hermite(const float* buf, float pos)
    {
        const int i = (int)pos;
        const float f = pos - (float)i;
        const float y0 = buf[(i - 1) & kLineMask], y1 = buf[i & kLineMask], y2 = buf[(i + 1) & kLineMask], y3 = buf[(i + 2) & kLineMask];
        const float c0 = y1, c1 = 0.5f * (y2 - y0), c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3, c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
        return ((c3 * f + c2) * f + c1) * f + c0;
    }

    static float soft(float x)
    {
        x = clampf(x, -1.6f, 1.6f);
        return x * (1.0f - 0.09f * x * x);          // a touch of compander softness
    }

    void run(const float* inL, const float* inR, float* oL, float* oR, int n)
    {
        const bool bendOn = s_.bend;
        for (int i = 0; i < n; ++i)
        {
            const float L = inL[i], R = inR[i];
            const float M = 0.5f * (L + R), S = 0.5f * (L - R);
            // LFO (antiphase for the two lines)
            phase_ += dPhase_ / kBlk;
            if (phase_ >= 1.0f) phase_ -= 1.0f;
            const float l = lfo();
            const float dA = clampf(baseA_ + depthSmp_ * l, 2.0f, (float)(kLine - 8));
            const float dB = clampf(baseB_ - depthSmp_ * l, 2.0f, (float)(kLine - 8));
            // write (with BENT feedback)
            lineA_[(size_t)(w_ & kLineMask)] = M + bFeed_ * fbA_;
            lineB_[(size_t)(w_ & kLineMask)] = M + bFeed_ * fbB_;
            const float a = hermite(lineA_.data(), (float)w_ - dA);
            const float b = hermite(lineB_.data(), (float)w_ - dB);
            ++w_;
            // BBD colour: softness, low-pass, BENT rust (held samples at half rate)
            lpA_ += lpC_ * (soft(a) - lpA_);
            lpB_ += lpC_ * (soft(b) - lpB_);
            tick_ = !tick_;
            if (tick_) { holdA_ = lpA_; holdB_ = lpB_; }
            const float ra = (1.0f - bRust_) * lpA_ + bRust_ * holdA_;
            const float rb = (1.0f - bRust_) * lpB_ + bRust_ * holdB_;
            fbA_ = ra; fbB_ = rb;
            float diff = ra - rb;
            // BENT: hiss and squeeze
            const float ab = std::fabs(M);
            env_ += (ab > env_ ? envA_ : envR_) * (ab - env_);
            float hiss = 0.0f;
            if (bendOn) hiss = bHiss_ * 0.03f * (rnd() - 0.5f);
            const float sqz = 1.0f - bSq_ * 0.9f * std::min(1.0f, env_ * 3.0f);
            const float wet = (k_ * diff + hiss) * sqz;
            const float wetL = wet;
            const float wetR = -wet * (1.0f - 2.0f * bFlip_);
            const float wetM = 0.5f * (wetL + wetR), wetS = 0.5f * (wetL - wetR);
            // side chain: bass mono, tilt, width
            float sd = S * sideG_ + wetS;
            if (hpOn_)
            {
                sLo1_ += hpC_ * (sd - sLo1_);          // two one-pole high-passes in a row: 12 dB / octave
                const float h1 = sd - sLo1_;
                sLo2_ += hpC_ * (h1 - sLo2_);
                sd = h1 - sLo2_;
            }
            sTilt_ += tiltC_ * (sd - sTilt_);
            sd = sTilt_ * gLo_ + (sd - sTilt_) * gHi_;
            sd *= widthG_;
            const float mid = M * midG_ + wetM;
            float yl = mid + sd, yr = mid - sd;
            if (s_.monoCheck) { yl = yr = 0.5f * (yl + yr); }
            // level, footswitch
            outG_ += (outTarget_ - outG_) * 0.02f;
            yl *= outG_; yr *= outG_;
            eng_ += clampf(engTarget_ - eng_, -engStep_ / kBlk, engStep_ / kBlk);
            if (eng_ <= 0.0f) { oL[i] = L; oR[i] = R; }
            else if (eng_ >= 1.0f) { oL[i] = yl; oR[i] = yr; }
            else { oL[i] = L + eng_ * (yl - L); oR[i] = R + eng_ * (yr - R); }
        }
    }

    std::vector<float> lineA_, lineB_;
    Settings s_;
    float fs_ = 48000.0f;
    int w_ = 0;
    float phase_ = 0.0f, dPhase_ = 0.0f, rate_ = 0.3f;
    float lpA_ = 0, lpB_ = 0, holdA_ = 0, holdB_ = 0, lpC_ = 0.5f;
    float baseA_ = 100, baseB_ = 150, depthSmp_ = 10, k_ = 0.7f;
    float sLo1_ = 0, sLo2_ = 0, sTilt_ = 0, hpC_ = 0, tiltC_ = 0, gLo_ = 1, gHi_ = 1;
    bool hpOn_ = false;
    float midG_ = 1, sideG_ = 1, widthG_ = 1, outG_ = 1, outTarget_ = 1;
    float eng_ = 1, engTarget_ = 1, engStep_ = 0.1f;
    float env_ = 0, envA_ = 0.01f, envR_ = 0.001f;
    float bHiss_ = 0, bSq_ = 0, bFlip_ = 0, bFeed_ = 0, bRust_ = 0, fbA_ = 0, fbB_ = 0, wander_ = 0;
    int chip_ = 0;
    uint32_t rng_ = 0x2545F491u;
    float diceNow_ = 0, diceTarget_ = 0;
    int diceCount_ = 0;
    bool tick_ = false;
    bool fresh_ = true;
};

}  // namespace wz
