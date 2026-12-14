// dsp_test.cpp - Widez engine tests. Built and run by tools/run_tests.py (exit code = number of failures).
//
// SPDX-License-Identifier: MIT

#include "widez_engine.h"
#include "widez_map.h"
#include "widez_params.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>

using namespace wzp;

static int gFail = 0;
static void check(bool ok, const char* what)
{
    std::printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) ++gFail;
}

constexpr float FS = 48000.0f;

static std::vector<float> defaults()
{
    std::vector<float> v(kNumParams);
    for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = kDef[i];
    return v;
}

// a plucked-saw chord, slightly different left and right (a stereo source)
static void sawIn(std::vector<float>& L, std::vector<float>& R, int n, float amp = 0.5f, float rside = 0.9f)
{
    L.resize((size_t)n); R.resize((size_t)n);
    for (int i = 0; i < n; ++i)
    {
        const double t = i / (double)FS;
        double s = 0.0;
        for (double f : { 110.0, 138.6, 164.8 }) s += 2.0 * std::fmod(t * f, 1.0) - 1.0;
        L[(size_t)i] = (float)(amp * s / 3.0);
        R[(size_t)i] = (float)(amp * s / 3.0 * rside);
    }
}

static void noiseIn(std::vector<float>& L, std::vector<float>& R, int n, unsigned seed, bool mono)
{
    std::mt19937 g(seed);
    std::uniform_real_distribution<float> d(-0.3f, 0.3f);
    L.resize((size_t)n); R.resize((size_t)n);
    for (int i = 0; i < n; ++i) { L[(size_t)i] = d(g); R[(size_t)i] = mono ? L[(size_t)i] : d(g); }
}

static void render(const std::vector<float>& v, const std::vector<float>& inL, const std::vector<float>& inR,
                   std::vector<float>& oL, std::vector<float>& oR, int block = 128)
{
    auto e = std::make_unique<wz::Engine>();
    e->prepare(FS);
    const int n = (int)inL.size();
    oL.assign((size_t)n, 0.0f); oR.assign((size_t)n, 0.0f);
    e->set(toSettings(v.data()));
    for (int i = 0; i < n; i += block)
    {
        const int m = std::min(block, n - i);
        e->process(inL.data() + i, inR.data() + i, oL.data() + i, oR.data() + i, m);
    }
}

static double rms(const std::vector<float>& x, size_t a, size_t b)
{
    double s = 0.0;
    for (size_t i = a; i < b && i < x.size(); ++i) s += (double)x[i] * x[i];
    return std::sqrt(s / std::max<size_t>(1, b - a));
}
static double peak(const std::vector<float>& x)
{
    double p = 0.0;
    for (float s : x) p = std::max(p, (double)std::fabs(s));
    return p;
}
static bool finite(const std::vector<float>& x)
{
    for (float s : x) if (!std::isfinite(s)) return false;
    return true;
}
static double db(double x) { return 20.0 * std::log10(std::max(1e-12, x)); }

// correlation of L and R over a window
static double corr(const std::vector<float>& L, const std::vector<float>& R, size_t a)
{
    double ll = 0, rr = 0, lr = 0;
    for (size_t i = a; i < L.size(); ++i) { ll += (double)L[i] * L[i]; rr += (double)R[i] * R[i]; lr += (double)L[i] * R[i]; }
    return lr / std::sqrt(std::max(1e-18, ll * rr));
}

// magnitude of one frequency (Goertzel)
static double goertzel(const std::vector<float>& x, size_t a, size_t b, double f)
{
    const double w = 2.0 * 3.14159265358979 * f / FS, c = 2.0 * std::cos(w);
    double s1 = 0, s2 = 0;
    for (size_t i = a; i < b; ++i) { const double s = x[i] + c * s1 - s2; s2 = s1; s1 = s; }
    return std::sqrt(s1 * s1 + s2 * s2 - c * s1 * s2) / (double)(b - a);
}

static void testBypass()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000);
    auto v = defaults();
    v[kEngage] = 0; v[kWidth] = 127; v[kLevel] = 100; v[kMonoCheck] = 1;
    render(v, L, R, oL, oR);
    check(oL == L && oR == R, "bypass is bit-exact (whatever the other settings)");
}

static void testBendOff()
{
    std::vector<float> L, R, a1, a2, b1, b2;
    sawIn(L, R, 96000);
    auto v = defaults();
    render(v, L, R, a1, a2);
    v[kBClock] = 90; v[kBHiss] = 90; v[kBSqueeze] = 90; v[kBFlip] = 90; v[kBRust] = 90; v[kBFeed] = 90; v[kBChip] = 2;
    v[kBend] = 0;
    render(v, L, R, b1, b2);
    check(a1 == b1 && a2 == b2, "Bend Off is bit-identical to stock, whatever the bend knobs say");
    v[kBend] = 1;
    render(v, L, R, b1, b2);
    check(a1 != b1, "Bend On with the knobs up changes the sound");
    v[kBClock] = v[kBHiss] = v[kBSqueeze] = v[kBFlip] = v[kBRust] = v[kBFeed] = 0; v[kBChip] = 0;
    render(v, L, R, b1, b2);
    check(a1 == b1 && a2 == b2, "Bend On with every bend at zero is bit-identical too");
}

static void testIdentity()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000);
    auto v = defaults();
    v[kMix] = 0;
    render(v, L, R, oL, oR);
    double e = 0;
    for (size_t i = 0; i < L.size(); ++i) e = std::max(e, (double)std::fabs(oL[i] - L[i]) + std::fabs(oR[i] - R[i]));
    check(e < 2e-5, "engaged with Mix 0 and a flat M/S section is transparent");
}

static void testModes()
{
    std::vector<float> L, R, oL, oR;
    noiseIn(L, R, 96000, 5, true);                // a mono source: the pedal's own case
    for (int voice = 0; voice < 2; ++voice)
    {
        double last = 2.0;
        for (int m = 0; m < 4; ++m)
        {
            auto v = defaults();
            v[kMode] = (float)m; v[kVoice] = (float)voice;
            render(v, L, R, oL, oR);
            const double c = corr(oL, oR, 24000);
            // mono sum deviation: 1/3-octave Goertzel of (L+R)/2 against the input, worst band
            std::vector<float> sum(oL.size());
            for (size_t i = 0; i < sum.size(); ++i) sum[i] = 0.5f * (oL[i] + oR[i]);
            std::vector<double> rs;                    // the mono sum against the input, per 1/3 octave
            for (int k = -10; k <= 10; ++k)
            {
                const double f = 1000.0 * std::pow(2.0, k / 3.0);
                if (f < 50.0 || f > 16000.0) continue;
                rs.push_back(db(goertzel(sum, 24000, 96000, f)) - db(goertzel(L, 24000, 96000, f)));
            }
            std::vector<double> sorted = rs;
            std::sort(sorted.begin(), sorted.end());
            const double med = sorted[sorted.size() / 2];       // the overall level trim is not a comb
            double worst = 0.0;
            for (double r : rs) worst = std::max(worst, std::fabs(r - med));
            char buf[160];
            std::snprintf(buf, sizeof buf, "%s mode %d: L/R correlation %.2f, mono-sum deviation %.2f dB worst 1/3 octave",
                          voice ? "Rack " : "Pedal", m + 1, c, worst);
            check(c < 0.995 && worst < 0.2 && c < last + 1e-9, buf);
            last = c;
        }
    }
}

static void testWidth()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000, 0.5f, 0.3f);               // a wide-ish source
    std::vector<float> sL(48000), sR(48000);       // a 110 Hz sine in the side only
    for (int i = 0; i < 48000; ++i) { const float x = 0.3f * (float)std::sin(2.0 * 3.14159265358979 * 110.0 * i / FS); sL[(size_t)i] = x; sR[(size_t)i] = -x; }
    auto v = defaults();
    v[kMix] = 0;
    v[kWidth] = 0;
    render(v, L, R, oL, oR);
    double e = 0;
    for (size_t i = 24000; i < L.size(); ++i) e = std::max(e, (double)std::fabs(oL[i] - oR[i]));
    check(e < 1e-5, "Width 0 % is mono (L == R)");
    v[kWidth] = 127;
    render(v, L, R, oL, oR);
    double sIn = 0, sOut = 0;
    for (size_t i = 24000; i < L.size(); ++i) { sIn += std::pow(0.5 * (L[i] - R[i]), 2); sOut += std::pow(0.5 * (oL[i] - oR[i]), 2); }
    check(std::fabs(db(std::sqrt(sOut / sIn)) - 6.02) < 0.1, "Width 200 % doubles the side signal (+6 dB)");
    v = defaults();
    v[kMonoCheck] = 1;
    render(v, L, R, oL, oR);
    e = 0;
    for (size_t i = 0; i < L.size(); ++i) e = std::max(e, (double)std::fabs(oL[i] - oR[i]));
    check(e == 0.0, "Mono Check sums to mono");
    v = defaults();
    v[kBassMono] = 127;                            // 400 Hz: a 110 Hz side signal must go
    v[kMix] = 0;
    render(v, sL, sR, oL, oR);
    double sOut2 = 0, sIn2 = 0;
    for (size_t i = 24000; i < sL.size(); ++i) { sOut2 += std::pow(0.5 * (oL[i] - oR[i]), 2); sIn2 += std::pow(0.5 * (sL[i] - sR[i]), 2); }
    check(db(std::sqrt(sOut2 / sIn2)) < -9.0, "Bass Mono removes the low side signal");
}

static void testClicks()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000);
    auto e = std::make_unique<wz::Engine>();
    e->prepare(FS);
    auto v = defaults();
    oL.assign(L.size(), 0.0f); oR.assign(L.size(), 0.0f);
    double worst = 0.0, inJump = 0.0;
    for (size_t i = 1; i < L.size(); ++i) inJump = std::max(inJump, (double)std::fabs(L[i] - L[i - 1]));
    for (int i = 0; i < 48000; i += 128)
    {
        if (i == 16384) v[kEngage] = 0;
        if (i == 32000) v[kEngage] = 1;
        e->set(toSettings(v.data()));
        e->process(L.data() + i, R.data() + i, oL.data() + i, oR.data() + i, std::min(128, 48000 - i));
    }
    for (size_t i = 1; i < L.size(); ++i) worst = std::max(worst, (double)std::fabs(oL[i] - oL[i - 1]));
    check(worst < 3.0 * inJump, "engaging and bypassing do not click");
}

static void testPrograms()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 96000, 0.35f);
    bool ok = true, quiet = false;
    double worstPeak = 0;
    for (const ProgDef& pd : programs())
    {
        auto v = defaults();
        for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
        render(v, L, R, oL, oR);
        const double p = std::max(peak(oL), peak(oR));
        worstPeak = std::max(worstPeak, p);
        if (!finite(oL) || !finite(oR) || p > 0.95) { ok = false; std::printf("   program %s: peak %.3f\n", pd.name, p); }
        if (rms(oL, 24000, 96000) < 0.02) quiet = true;
    }
    char buf[100];
    std::snprintf(buf, sizeof buf, "every factory program is finite and under full scale (peak %.2f)", worstPeak);
    check(ok, buf);
    check(!quiet, "no factory program is silent");
}

static void testStress()
{
    std::mt19937 g(7);
    std::uniform_real_distribution<float> u(0.0f, 127.0f);
    auto e = std::make_unique<wz::Engine>();
    e->prepare(FS);
    std::vector<float> L, R, oL(512), oR(512);
    sawIn(L, R, 48000 * 20);
    bool ok = true;
    size_t pos = 0;
    const int blocks[] = { 32, 64, 128, 256, 512, 37, 480 };
    int bi = 0;
    while (pos + 512 < L.size())
    {
        auto v = defaults();
        for (int k = 0; k < kNumParams; ++k) v[(size_t)k] = u(g);
        v[kMode] = (float)(g() % 4); v[kVoice] = (float)(g() % 2); v[kEngage] = (g() % 8) ? 1.0f : 0.0f;
        v[kBChip] = (float)(g() % 3); v[kBend] = (float)(g() % 2); v[kMonoCheck] = (float)(g() % 2);
        const int m = blocks[bi++ % 7];
        e->set(toSettings(v.data()));
        e->process(L.data() + pos, R.data() + pos, oL.data(), oR.data(), m);
        for (int i = 0; i < m; ++i) if (!std::isfinite(oL[(size_t)i]) || !std::isfinite(oR[(size_t)i]) || std::fabs(oL[(size_t)i]) > 20.0f) ok = false;
        pos += (size_t)m;
    }
    check(ok, "20 s of random settings and block sizes stay finite and bounded");
}

static void testCpu()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000 * 10);
    auto v = defaults();
    v[kBend] = 1; v[kBFeed] = 80; v[kBHiss] = 50; v[kBChip] = 2; v[kBassMono] = 40;
    const auto t0 = std::chrono::steady_clock::now();
    render(v, L, R, oL, oR, 128);
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    char buf[100];
    std::snprintf(buf, sizeof buf, "CPU: %.0f x real time with every bend up (%.2f %% of one PC core)", 10.0 / s, s / 10.0 * 100.0);
    check(10.0 / s > 100.0, buf);
}

int main()
{
    testBypass();
    testBendOff();
    testIdentity();
    testModes();
    testWidth();
    testClicks();
    testPrograms();
    testStress();
    testCpu();
    std::printf("%s (%d failures)\n", gFail ? "FAILED" : "ALL PASSED", gFail);
    return gFail;
}
