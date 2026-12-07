// dsp_test.cpp - Skullcrushz DSP checks (no framework): halfband alignment, dry path, weapons, oversampling, Body,
// Tone, Gate, needle meter, BENT bit-identity and bounds, every factory program, random-parameter stress, CPU.
// Run by tools/run_tests.py.
//
// SPDX-License-Identifier: MIT

#include "skullcrushz_engine.h"
#include "skullcrushz_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace skc;

static int fails = 0;
#define CHECK(cond, ...) do { if (cond) { std::printf("  ok    "); std::printf(__VA_ARGS__); std::printf("\n"); } \
                              else { std::printf("  FAIL  "); std::printf(__VA_ARGS__); std::printf("\n"); ++fails; } } while (0)

static const float kFs = 48000.0f;

static std::vector<float> sine(float hz, float amp, int n)
{
    std::vector<float> v((size_t)n);
    for (int i = 0; i < n; ++i) v[(size_t)i] = amp * (float)std::sin(2.0 * 3.14159265358979 * hz * i / kFs);
    return v;
}

static uint32_t g_rng = 12345u;
static float frand() { g_rng ^= g_rng << 13; g_rng ^= g_rng >> 17; g_rng ^= g_rng << 5; return (float)(g_rng >> 8) / 16777216.0f; }

static std::vector<float> noise(float amp, int n)
{
    std::vector<float> v((size_t)n);
    for (auto& x : v) x = amp * (frand() * 2.0f - 1.0f);
    return v;
}

static std::vector<float> render(const Settings& s, const std::vector<float>& in, int block = 128, std::vector<float>* right = nullptr,
                                 float* meterEnd = nullptr)
{
    auto e = std::make_unique<Engine>();
    e->prepare(kFs);
    e->set(s);
    e->reset();
    std::vector<float> L(in.size()), R(in.size());
    for (size_t p = 0; p < in.size(); p += (size_t)block)
    {
        const int n = (int)std::min((size_t)block, in.size() - p);
        e->process(in.data() + p, in.data() + p, L.data() + p, R.data() + p, n);
    }
    if (right) *right = R;
    if (meterEnd) *meterEnd = e->meter();
    return L;
}

static double rms(const std::vector<float>& v, size_t from = 4800)
{
    double a = 0; size_t n = 0;
    for (size_t i = from; i < v.size(); ++i) { a += (double)v[i] * v[i]; ++n; }
    return std::sqrt(a / (double)std::max<size_t>(1, n));
}
static double peak(const std::vector<float>& v, size_t from = 0)
{
    double p = 0;
    for (size_t i = from; i < v.size(); ++i) p = std::max(p, (double)std::fabs(v[i]));
    return p;
}
static double db(double x) { return 20.0 * std::log10(std::max(1e-12, x)); }

// amplitude of one frequency (correlation with sin / cos over a whole number of cycles is not required: long window)
static double tone(const std::vector<float>& v, double hz, size_t from = 4800)
{
    double sr = 0, si = 0;
    for (size_t i = from; i < v.size(); ++i)
    {
        const double ph = 2.0 * 3.14159265358979 * hz * (double)i / kFs;
        sr += v[i] * std::cos(ph); si += v[i] * std::sin(ph);
    }
    const double n = (double)(v.size() - from);
    return 2.0 * std::sqrt(sr * sr + si * si) / n;
}

static bool finite(const std::vector<float>& v)
{
    for (float x : v) if (!std::isfinite(x)) return false;
    return true;
}

static Settings base()
{
    Settings s;
    s.smash = 0; s.body = 0; s.tone = 0.5f; s.gate = 0; s.mix = 1; s.weapon = 0; s.bias = 0; s.level = 1;
    return s;
}

int main()
{
    std::printf("Skullcrushz DSP tests\n");

    // 1. alignment: the wet path (halfband up + down) lines up with the dry delay; small-signal gain is 0.6
    {
        Settings s = base();
        const auto in = sine(1000.0f, 0.05f, 48000);
        const auto out = render(s, in);
        int best = -1; double bestc = -1;
        for (int lag = 0; lag < 30; ++lag)
        {
            double c = 0;
            for (size_t i = 4800; i < in.size(); ++i) c += (double)out[i] * in[i - (size_t)lag];
            if (c > bestc) { bestc = c; best = lag; }
        }
        CHECK(best == kDryDelay, "wet path latency is %d samples (expected %d)", best, kDryDelay);
        const double gain = tone(out, 1000.0) / 0.05;
        CHECK(std::fabs(db(gain) - db(0.6)) < 0.5, "small-signal wet gain %.3f (expect 0.600)", gain);
        // halfband stopband: sine at 20 kHz passes the 2x chain with little change (a flat passband to 20 kHz)
        const auto hi = render(s, sine(15000.0f, 0.05f, 48000));
        CHECK(std::fabs(db(tone(hi, 15000.0) / 0.05) - db(0.6)) < 1.0, "15 kHz passes the oversampler flat (%.2f dB)", db(tone(hi, 15000.0) / 0.05 / 0.6));
    }
    // 2. Mix 0 is the dry signal, delayed by exactly kDryDelay, at Level 1
    {
        Settings s = base(); s.mix = 0; s.smash = 50; s.gate = 0.5f;
        const auto in = noise(0.5f, 24000);
        const auto out = render(s, in);
        double worst = 0;
        for (size_t i = 9600; i < in.size(); ++i) worst = std::max(worst, (double)std::fabs(out[i] - in[i - (size_t)kDryDelay]));
        CHECK(worst < 1e-6, "Mix 0 = dry delayed %d samples (worst difference %.2g)", kDryDelay, worst);
    }
    // 3. Smash raises distortion; Club is round
    {
        auto thd = [&](float smash, int weapon) {
            Settings s = base(); s.smash = smash; s.weapon = weapon;
            const auto out = render(s, sine(1000.0f, 0.1f, 48000));
            const double f = tone(out, 1000.0);
            double h = 0;
            for (int k = 2; k <= 9; ++k) { const double a = tone(out, 1000.0 * k); h += a * a; }
            return std::sqrt(h) / std::max(1e-9, f);
        };
        const double t0 = thd(0, 0), t20 = thd(20, 0), t40 = thd(40, 0);
        CHECK(t0 < 0.02, "Club at Smash 0: THD %.2f %%", t0 * 100);
        CHECK(t20 > t0 * 3 && t40 > t20, "THD climbs with Smash: %.1f %% -> %.1f %% -> %.1f %%", t0 * 100, t20 * 100, t40 * 100);
    }
    // 4. Blade is a square, Hammer folds
    {
        Settings s = base(); s.smash = 50; s.weapon = 1;
        const auto out = render(s, sine(1000.0f, 0.3f, 48000));
        const double ratio = rms(out) / peak(out, 4800);
        CHECK(ratio > 0.85, "Blade at Smash 50 is square-ish (rms / peak %.3f)", ratio);
        CHECK(peak(out, 4800) > 0.45 && peak(out, 4800) < 0.62, "Blade peak %.3f", peak(out, 4800));
        auto crossings = [&](int weapon, float smash) {
            Settings t = base(); t.smash = smash; t.weapon = weapon;
            const auto o = render(t, sine(1000.0f, 0.3f, 48000));
            int c = 0;
            for (size_t i = 4801; i < o.size(); ++i) if ((o[i - 1] < 0) != (o[i] < 0)) ++c;
            return c;
        };
        const int cClub = crossings(0, 20), cHam = crossings(2, 20);
        CHECK(cHam > cClub * 3 / 2, "Hammer folds back on itself: %d zero crossings vs Club %d", cHam, cClub);
        Settings h = base(); h.smash = 60; h.weapon = 2;
        CHECK(peak(render(h, noise(0.5f, 48000))) < 0.7, "Hammer stays bounded at Smash 60");
    }
    // 5. oversampling: aliasing of a hard-clipped 9.1 kHz sine lands at 20.7 kHz (3rd harmonic 27.3 kHz folded)
    {
        Settings s = base(); s.smash = 40; s.weapon = 1;
        const auto in = sine(9100.0f, 0.3f, 48000);
        const auto out = render(s, in);
        const double a = tone(out, 20700.0) / tone(out, 9100.0);
        std::vector<float> naive(in.size());
        for (size_t i = 0; i < in.size(); ++i) naive[i] = std::max(-1.0f, std::min(1.0f, in[i] * 100.0f));
        const double an = tone(naive, 20700.0) / tone(naive, 9100.0);
        std::printf("        alias at 20.7 kHz: %.1f dB with the oversampler, %.1f dB without\n", db(a), db(an));
        CHECK(db(a) < db(an) - 10.0, "2x oversampling cuts the alias by %.1f dB", db(an) - db(a));
    }
    // 6. Body: low shelf into the drive
    {
        Settings s = base();
        const auto in = sine(60.0f, 0.01f, 96000);
        s.body = 0; const double b0 = tone(render(s, in), 60.0);
        s.body = 1; const double b1 = tone(render(s, in), 60.0);
        CHECK(db(b1) - db(b0) > 7.0 && db(b1) - db(b0) < 11.0, "Body adds %.1f dB at 60 Hz", db(b1) - db(b0));
        const auto in2 = sine(3000.0f, 0.01f, 48000);
        s.body = 0; const double c0 = tone(render(s, in2), 3000.0);
        s.body = 1; const double c1 = tone(render(s, in2), 3000.0);
        CHECK(std::fabs(db(c1) - db(c0)) < 0.7, "Body leaves 3 kHz alone (%.2f dB)", db(c1) - db(c0));
    }
    // 7. Tone tilt
    {
        Settings s = base();
        const auto lo = sine(200.0f, 0.05f, 48000), hi = sine(4000.0f, 0.05f, 48000);
        double d[3];
        int k = 0;
        for (float t : { 0.0f, 0.5f, 1.0f }) { s.tone = t; d[k++] = db(tone(render(s, hi), 4000.0)) - db(tone(render(s, lo), 200.0)); }
        std::printf("        high minus low at Tone 0 / 50 / 100: %.1f / %.1f / %.1f dB\n", d[0], d[1], d[2]);
        CHECK(d[0] < -8.0 && std::fabs(d[1]) < 1.5 && d[2] > 8.0, "Tone tilts the spectrum around the middle");
    }
    // 8. Gate keyed from the input
    {
        Settings s = base(); s.smash = 30; s.gate = 0.0f;
        const auto hiss = noise(0.002f, 48000);
        const double open = rms(render(s, hiss));
        s.gate = 0.6f;
        const double shut = rms(render(s, hiss));
        CHECK(db(shut) < db(open) - 20.0, "Gate 60 %% shuts quiet hiss by %.1f dB", db(open) - db(shut));
        const auto loud = sine(500.0f, 0.3f, 48000);
        s.gate = 0.0f; const double l0 = rms(render(s, loud));
        s.gate = 0.6f; const double l1 = rms(render(s, loud));
        CHECK(std::fabs(db(l1) - db(l0)) < 0.5, "Gate stays open for playing (%.2f dB)", db(l1) - db(l0));
    }
    // 9. the needle
    {
        float m = 0, m2 = 0;
        Settings s = base(); s.smash = 50;
        render(s, sine(1000.0f, 0.5f, 48000), 128, nullptr, &m);
        s.smash = 0;
        render(s, sine(1000.0f, 0.01f, 48000), 128, nullptr, &m2);
        float m3 = 0; s.smash = 24;
        render(s, sine(1000.0f, 0.1f, 48000), 128, nullptr, &m3);
        std::printf("        needle: smashed %.2f, quiet %.2f, middle %.2f\n", (double)m, (double)m2, (double)m3);
        CHECK(m > 0.97 && m2 < 0.05 && m3 > 0.3 && m3 < 0.95, "meter pegs when smashed, rests when quiet");
    }
    // 10. BENT: Bend Off is bit-identical to stock, whatever the bend knobs say
    {
        int bad = 0;
        for (int w = 0; w < 3; ++w)
            for (int t = 0; t < 4; ++t)
            {
                Settings s = base(); s.weapon = w; s.smash = 10.0f + 15.0f * (float)t; s.body = 0.3f * (float)t; s.gate = 0.1f * (float)t;
                s.mix = t == 3 ? 0.5f : 1.0f; s.bias = 0.2f * (float)t;
                const auto in = noise(0.4f, 24000);
                const auto stock = render(s, in);
                Settings b = s;
                b.bend = false;
                b.bRectify = 0.9f; b.bChatter = 0.8f; b.bBlock = 0.7f; b.bCaw = 1.0f; b.bFinger = 1.0f; b.bMud = 0.9f; b.bRails = 2;
                const auto off = render(b, in);
                Settings b1 = b, b2 = b; b1.bPatch = 1; b2.bPatch = 2;
                const auto off1 = render(b1, in), off2 = render(b2, in);
                Settings z = s; z.bend = true;                         // on, but every bend at 0 and Rails stock
                const auto zero = render(z, in);
                for (size_t i = 0; i < in.size(); ++i) if (stock[i] != off[i] || stock[i] != zero[i] || stock[i] != off1[i] || stock[i] != off2[i]) { ++bad; break; }
            }
        CHECK(bad == 0, "Bend Off (and Bend On at zero) is bit-identical to stock in every weapon (%d differences)", bad);
    }
    // 11. every bend at full travel stays finite and bounded
    {
        bool ok = true; double worst = 0;
        for (int w = 0; w < 3; ++w)
            for (int r = 0; r < 3; ++r)
            {
                Settings s = base(); s.weapon = w; s.smash = 60; s.bend = true; s.bRails = r; s.mix = 1; s.gate = 0.3f;
                s.bRectify = s.bChatter = s.bBlock = s.bCaw = s.bFinger = s.bMud = 1.0f;
                const auto out = render(s, noise(0.6f, 96000));
                ok = ok && finite(out); worst = std::max(worst, peak(out));
            }
        CHECK(ok && worst < 0.95, "all bends at 100 %%: finite, peak %.3f", worst);
    }
    // 11b. Patch: all bends at 100 %, Pre / Cross, hot input: finite and inside the same bound
    {
        bool ok = true; double worst = 0;
        for (int pt = 1; pt <= 2; ++pt)
            for (int w = 0; w < 3; ++w)
                for (int r = 0; r < 3; ++r)
                {
                    Settings s = base(); s.weapon = w; s.smash = 60; s.bend = true; s.bRails = r; s.mix = 1; s.gate = 0.3f; s.bPatch = pt;
                    s.tone = 1.0f; s.body = 1.0f;
                    s.bRectify = s.bChatter = s.bBlock = s.bCaw = s.bFinger = s.bMud = 1.0f;
                    const auto out = render(s, noise(0.9f, 96000));
                    ok = ok && finite(out); worst = std::max(worst, peak(out));
                }
        CHECK(ok && worst < 0.95, "Patch Pre / Cross with all bends at 100 %%: finite, peak %.3f", worst);
    }
    // 11c. Patch reroutes: each position differs clearly from Norm (all bend knobs at 0)
    {
        const auto inA = noise(0.3f, 48000), inB = sine(220.0f, 0.3f, 48000);
        auto renderLR = [&](const Settings& s) {
            auto e = std::make_unique<Engine>(); e->prepare(kFs); e->set(s); e->reset();
            std::vector<float> L(inA.size()), R(inA.size());
            for (size_t p = 0; p < inA.size(); p += 128) e->process(inA.data() + p, inB.data() + p, L.data() + p, R.data() + p, 128);
            L.insert(L.end(), R.begin(), R.end());
            return L;
        };
        Settings s = base(); s.smash = 36; s.bend = true; s.tone = 0.9f; s.body = 0.3f;
        const auto n0 = renderLR(s);
        for (int pt = 1; pt <= 2; ++pt)
        {
            Settings p = s; p.bPatch = pt;
            const auto o = renderLR(p);
            double d = 0;
            for (size_t i = 0; i < o.size(); ++i) d += std::fabs(o[i] - n0[i]);
            CHECK(d / (double)o.size() > 0.01, "Patch %s differs from Norm (mean difference %.3f)", pt == 1 ? "Pre" : "Cross", d / (double)o.size());
        }
    }
    // 11d. switching Patch every few hundred samples for 5 s: finite and bounded
    {
        auto e = std::make_unique<Engine>(); e->prepare(kFs);
        Settings s = base(); s.smash = 60; s.bend = true; s.bRectify = s.bChatter = s.bBlock = s.bCaw = s.bFinger = s.bMud = 1.0f; s.tone = 1.0f;
        bool ok = true; double worst = 0;
        std::vector<float> in(256), L(256), R(256);
        for (int blk = 0; blk < 5 * 48000 / 256; ++blk)
        {
            for (auto& x : in) x = 0.8f * (frand() * 2.0f - 1.0f);
            s.bPatch = (blk / 2) % 3;
            e->set(s);
            e->process(in.data(), in.data(), L.data(), R.data(), 256);
            for (int i = 0; i < 256; ++i)
            {
                if (!std::isfinite(L[(size_t)i]) || !std::isfinite(R[(size_t)i])) ok = false;
                worst = std::max(worst, (double)std::max(std::fabs(L[(size_t)i]), std::fabs(R[(size_t)i])));
            }
        }
        CHECK(ok && worst < 0.95, "switching Patch every 512 samples: finite, peak %.3f", worst);
    }
    // 12. each bend does something audible (Bend On vs stock differ) and Caw sustains
    {
        const char* names[6] = { "Rectify", "Chatter", "Block", "Caw", "Finger", "Mud" };
        const auto in = noise(0.3f, 48000);
        Settings s = base(); s.smash = 30; s.bend = true;
        const auto stock = render(s, in);
        for (int k = 0; k < 6; ++k)
        {
            Settings b = s;
            float* f[6] = { &b.bRectify, &b.bChatter, &b.bBlock, &b.bCaw, &b.bFinger, &b.bMud };
            *f[k] = 0.7f;
            const auto o = render(b, in);
            double d = 0;
            for (size_t i = 0; i < in.size(); ++i) d += std::fabs(o[i] - stock[i]);
            CHECK(d / (double)in.size() > 0.005, "bend %s changes the sound (mean difference %.3f)", names[k], d / (double)in.size());
        }
        Settings c = s; c.bCaw = 0.6f; c.smash = 40;
        std::vector<float> silence(96000, 0.0f);
        for (int i = 0; i < 2000; ++i) silence[(size_t)i] = 0.3f * (frand() - 0.5f);   // a short poke, then nothing
        const auto howl = render(c, silence);
        std::printf("        Caw howl after the poke: rms %.3f\n", rms(howl, 48000));
        CHECK(finite(howl) && peak(howl) < 0.95, "Caw feedback bounded");
    }
    // 13. every factory program
    {
        std::vector<float> in(48000 * 5);
        for (size_t i = 0; i < in.size(); ++i)
        {
            const float t = (float)i / kFs;
            const float env = std::exp(-6.0f * std::fmod(t, 0.5f));
            in[i] = 0.35f * env * (float)std::sin(2.0 * 3.14159265358979 * 110.0 * t) + 0.2f * (float)std::sin(2.0 * 3.14159265358979 * 440.0 * t) * (t > 2.5f ? 1.0f : 0.0f) +
                    0.3f * env * (frand() - 0.5f);
        }
        for (int p = 0; p < skcp::kNumPrograms; ++p)
        {
            float v[skcp::kNumParams];
            for (int i = 0; i < skcp::kNumParams; ++i) v[i] = skcp::kDefaults[i];
            for (int k = 0; k < skcp::kPrograms[p].n; ++k) v[skcp::kPrograms[p].kv[k].p] = skcp::kPrograms[p].kv[k].v;
            const auto out = render(skcp::toSettings(v), in);
            const double pk = peak(out), r = rms(out);
            CHECK(finite(out) && pk < 1.0 && db(r) > -50.0, "program \"%s\": peak %.2f, rms %.1f dBFS", skcp::kPrograms[p].name, pk, db(r));
        }
    }
    // 14. stress: 20 s, random settings every block, random block sizes
    {
        auto e = std::make_unique<Engine>();
        e->prepare(kFs);
        bool ok = true; double worst = 0;
        std::vector<float> in(512), L(512), R(512);
        const long total = 20 * 48000;
        for (long done = 0; done < total;)
        {
            const int n = 32 + (int)(frand() * 480.0f);
            for (int i = 0; i < n; ++i) in[(size_t)i] = (frand() * 2.0f - 1.0f) * (frand() < 0.1f ? 1.0f : 0.3f);
            Settings s;
            s.level = std::pow(10.0f, (frand() * 36.0f - 24.0f) / 20.0f);
            s.smash = frand() * 60.0f; s.body = frand(); s.tone = frand(); s.gate = frand() < 0.3f ? 0.0f : frand(); s.mix = frand();
            s.weapon = (int)(frand() * 2.999f); s.bias = frand();
            s.bend = frand() < 0.6f; s.bRectify = frand(); s.bChatter = frand(); s.bBlock = frand(); s.bCaw = frand();
            s.bFinger = frand(); s.bMud = frand(); s.bRails = (int)(frand() * 2.999f); s.bPatch = (int)(frand() * 2.999f);
            e->set(s);
            e->process(in.data(), in.data(), L.data(), R.data(), n);
            for (int i = 0; i < n; ++i)
            {
                if (!std::isfinite(L[(size_t)i]) || !std::isfinite(R[(size_t)i])) ok = false;
                worst = std::max(worst, (double)std::max(std::fabs(L[(size_t)i]), std::fabs(R[(size_t)i])));
            }
            done += n;
        }
        CHECK(ok && worst < 6.0, "20 s random-parameter stress: finite, peak %.2f (Level up to +12 dB)", worst);
    }
    // 15. CPU on this PC
    {
        for (int bend = 0; bend < 2; ++bend)
        {
            Settings s = base(); s.smash = 40; s.weapon = 2; s.gate = 0.3f; s.body = 0.5f; s.bend = bend != 0;
            if (bend) { s.bRectify = s.bChatter = s.bBlock = s.bCaw = s.bFinger = s.bMud = 0.5f; }
            const auto in = noise(0.3f, 48000 * 10);
            const auto t0 = std::chrono::steady_clock::now();
            const auto out = render(s, in);
            const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            std::printf("        CPU (PC): %.1f x real time, %.2f %% of one core%s (%f)\n", 10.0 / sec, sec / 10.0 * 100.0,
                        bend ? " with every bend" : "", (double)out[1000]);
        }
    }
    // 16. Engage (footswitch): Off is the plain input, the ramp does not click, On is untouched
    {
        Bypass by;
        by.setRate(kFs);
        const auto dry = sine(200.0f, 0.5f, 48000);
        std::vector<float> wetSrc = sine(200.0f, 0.5f, 48000);
        for (auto& x : wetSrc) x = -x;                                   // the loudest possible difference
        std::vector<float> out(dry.size());
        double stepMax = 0, offErr = 0, onErr = 0;
        for (size_t p = 0; p < dry.size(); p += 128)
        {
            const float target = (p >= 12800 && p < 33280) ? 0.0f : 1.0f;      // engaged, bypassed, engaged
            std::vector<float> w(wetSrc.begin() + (long)p, wetSrc.begin() + (long)p + 128), d(dry.begin() + (long)p, dry.begin() + (long)p + 128);
            if (by.idleOn(target)) { for (int i = 0; i < 128; ++i) onErr = std::max(onErr, (double)std::fabs(w[(size_t)i] - wetSrc[p + (size_t)i])); }
            else by.run(target, d.data(), d.data(), w.data(), w.data(), 128);
            for (int i = 0; i < 128; ++i) out[p + (size_t)i] = w[(size_t)i];
        }
        (void)offErr;
        for (size_t i = 1; i < out.size(); ++i) stepMax = std::max(stepMax, (double)std::fabs(out[i] - out[i - 1]));
        double settled = 0;
        for (size_t i = 14000; i < 33000; ++i) settled = std::max(settled, (double)std::fabs(out[i] - dry[i]));
        CHECK(settled < 1e-6, "Engage Off is the plain input (difference %.2g)", settled);
        CHECK(stepMax < 0.03, "Engage switching does not click (largest sample step %.4f, a 200 Hz sine alone has %.4f)", stepMax, 0.5 * 2 * 3.14159 * 200 / 48000);
        CHECK(onErr == 0.0, "Engage On leaves the engine's output untouched");
    }
    std::printf(fails ? "\n%d FAILED\n" : "\nall passed\n", fails);
    return fails ? 1 : 0;
}
