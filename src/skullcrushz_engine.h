// skullcrushz_engine.h - Skullcrushz DSP: a brutal three-flavour distortion with a pegging needle meter.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (stereo, two identical channels):
//
//   in -> [bend: finger hum, caw feedback] -> BODY (low-shelf thump, pre-drive) -> SMASH (0..60 dB drive)
//      -> [bend: rectify, block] -> 2x oversample (halfband) -> WEAPON (Club / Blade / Hammer) + BIAS (asymmetry)
//      -> [bend: rails] -> 2x decimate (halfband) -> DC blocker -> TONE (tilt EQ) -> GATE (keyed from the input)
//      -> [bend: chatter] -> wet limiter -> MIX with the dry path (delayed to match the halfband) -> LEVEL
//
//   Club    soft clip, a Pade tanh: round, thick, forgiving
//   Blade   hard clip: sharp, spitty, square
//   Hammer  triangle wavefolder: the signal folds back on itself, metallic and unstable
//
// The METER is the needle's reading: how far over the clip threshold the drive stage is being pushed, with a VU's
// ballistics (slow-ish rise, slower fall). It pins hard right when smashed. The plugin publishes it from a screen
// thread; the engine only stores it (atomic, once per block).
//
// BENT Patch (reroutes, only while Bend is on; 0 Norm = the flow above):
//   Pre    the TONE tilt EQ moves in front of the drive / clipper (Tone now decides which frequencies get crushed);
//          the post-clip tone position is skipped.
//   Cross  each channel's drive stage is also fed from the OTHER channel's clipped output (previous sample, half
//          gain): the two channels fight. The clipper and the wet limiter bound it.
//
// BENT: every bend is gated by Settings::bend. While it is false none of the bend code runs and the output is
// bit-identical to the stock engine (tests/dsp_test.cpp proves it). Bends use their own RNG.
//
// Realtime: no allocation, no locks, no transcendental functions per sample (coefficients are made in set() /
// prepare()); all state is fixed-size.

#pragma once

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace skc {

constexpr float kPi = 3.14159265358979f;
constexpr int kDryDelay = 11;      // the two halfband filters together delay the wet path by this many samples

struct Settings
{
    float level = 1.0f;            // linear output trim
    float smash = 30.0f;           // drive, dB 0..60
    float body = 0.4f;             // 0..1
    float tone = 0.5f;             // 0..1, 0.5 = flat
    float gate = 0.2f;             // 0..1, 0 = off
    float mix = 1.0f;              // 0..1
    int weapon = 0;                // 0 Club, 1 Blade, 2 Hammer
    float bias = 0.0f;             // 0..1 asymmetry
    // BENT
    bool bend = false;
    float bRectify = 0, bChatter = 0, bBlock = 0, bCaw = 0, bFinger = 0, bMud = 0;   // 0..1
    int bRails = 0;                // 0 = 15V (stock), 1 = 9V, 2 = 4V
    int bPatch = 0;                // 0 Norm, 1 Pre (tone before drive), 2 Cross (channels feed each other)
};

// ----------------------------------------------------------------------------------------------------------------
// A linear-phase halfband (23 taps) used both to interpolate and to decimate by 2. The wet path through both
// filters is delayed by kDryDelay samples.
// ----------------------------------------------------------------------------------------------------------------
struct Halfband
{
    static constexpr int kHalf = 11;                    // taps k = -11..11, only odd k and k = 0 are nonzero
    float h[kHalf + 1];                                 // h[k], k = 0..11 (h[0] = 0.5, even k > 0 are zero)

    void init()
    {
        for (int k = 0; k <= kHalf; ++k) h[k] = 0.0f;
        h[0] = 0.5f;
        double sum = 0.0;
        for (int k = 1; k <= kHalf; k += 2)
        {
            const double ideal = std::sin(3.14159265358979 * k / 2.0) / (3.14159265358979 * k);
            const double win = 0.42 + 0.5 * std::cos(3.14159265358979 * k / 12.0) + 0.08 * std::cos(2.0 * 3.14159265358979 * k / 12.0);
            h[k] = (float)(ideal * win);
            sum += h[k];
        }
        const float norm = (float)(0.25 / sum);         // the odd taps on each side must add to 0.25: unity at DC
        for (int k = 1; k <= kHalf; k += 2) h[k] *= norm;
    }
};

// Interpolator: x[n] -> two samples (even = x delayed 6, odd = the filtered in-between), 2x gain folded in.
struct Up
{
    float b[64] = {};
    int pos = 0;
    void reset() { std::memset(b, 0, sizeof b); pos = 0; }
    inline void push(float v, const Halfband& hb, float& even, float& odd)
    {
        pos = (pos + 1) & 31;
        b[pos] = v; b[pos + 32] = v;
        // age a = 0 is the newest. Odd output = 2 * sum_k h[k] * x[age 6 + (k-1)/2]; k = 2*(a-6)+1, a = 0..11
        const float* p = b + pos + 32;
        float acc = 0.0f;
        for (int a = 0; a <= 11; ++a)
        {
            const int k = 2 * (a - 6) + 1;
            acc += hb.h[k < 0 ? -k : k] * p[-a];
        }
        even = p[-6];
        odd = 2.0f * acc;
    }
};

// Decimator: two 2x-rate samples in, one out (the filter is centred 11 samples back at the 2x rate).
struct Down
{
    float b[64] = {};
    int pos = 0;
    void reset() { std::memset(b, 0, sizeof b); pos = 0; }
    inline float push(float z0, float z1, const Halfband& hb)
    {
        pos = (pos + 1) & 31; b[pos] = z0; b[pos + 32] = z0;
        pos = (pos + 1) & 31; b[pos] = z1; b[pos + 32] = z1;
        const float* p = b + pos + 32;                  // p[-a] = age a
        float acc = hb.h[0] * p[-11];
        for (int j = 1; j <= Halfband::kHalf; j += 2) acc += hb.h[j] * (p[-(11 - j)] + p[-(11 + j)]);
        return acc;
    }
};

// ----------------------------------------------------------------------------------------------------------------
inline float padeTanh(float x)                          // tanh-like, exactly bounded to +-1 once x is clamped
{
    x = std::max(-3.0f, std::min(3.0f, x));
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}

inline float fold(float x)                              // triangle wavefolder: identity inside +-1, then folds back
{
    float p = x * 0.25f + 0.25f;
    p -= std::floor(p);
    return 1.0f - 4.0f * std::fabs(p - 0.5f);
}

class Engine
{
public:
    Engine() { prepare(48000.0f); }

    void prepare(float fs)
    {
        fs_ = fs > 8000.0f ? fs : 48000.0f;
        hb_.init();
        const float f = fs_;
        smoothC_ = 1.0f - std::exp(-1.0f / (0.004f * f));
        bodyA_ = 1.0f - std::exp(-2.0f * kPi * 160.0f / f);
        mudA_ = 1.0f - std::exp(-2.0f * kPi * 55.0f / f);
        toneA_ = 1.0f - std::exp(-2.0f * kPi * 900.0f / f);
        dcR_ = 1.0f - 2.0f * kPi * 20.0f / f;
        envAtt_ = 1.0f - std::exp(-1.0f / (0.001f * f));
        envRel_ = 1.0f - std::exp(-1.0f / (0.060f * f));
        gateOpen_ = 1.0f - std::exp(-1.0f / (0.002f * f));
        gateClose_ = 1.0f - std::exp(-1.0f / (0.040f * f));
        holdSamples_ = (int)(0.020f * f);
        vuAtt_ = 1.0f - std::exp(-1.0f / (0.050f * f));
        vuRel_ = 1.0f - std::exp(-1.0f / (0.220f * f));
        humInc_ = 60.0f / f;
        cawA_ = std::exp(-2.0f * kPi * 300.0f / f);
        blkAtt_ = 1.0f - std::exp(-1.0f / (0.005f * f));
        blkRel_ = 1.0f - std::exp(-1.0f / (0.400f * f));
        reset();
    }

    void reset()
    {
        for (int c = 0; c < 2; ++c) { up_[c].reset(); down_[c].reset(); }
        std::memset(dry_, 0, sizeof dry_);
        dryPos_ = 0;
        for (int c = 0; c < 2; ++c) { bodyLp_[c] = 0; dcX_[c] = 0; dcY_[c] = 0; toneLp_[c] = 0; cawHp_[c] = 0; cawPrev_[c] = 0; }
        std::memset(caw_, 0, sizeof caw_);
        xPrev_[0] = xPrev_[1] = 0.0f;
        cawPos_ = 0;
        env_ = 0; gateOpenState_ = false; gateGain_ = 1.0f; hold_ = 0;
        vu_ = 0; meter_.store(0.0f, std::memory_order_relaxed);
        gS_ = gT_; mixS_ = s_.mix; lvS_ = s_.level;
        rng_ = 0x2545F491u; humPh_ = 0; wander_ = 0.5f; wanderT_ = 0.5f; wanderCnt_ = 0;
        blk_ = 0; blkEnv_ = 0; chatCnt_ = 0; chatGain_ = 1.0f;
    }

    void set(const Settings& s)
    {
        s_ = s;
        s_.smash = std::max(0.0f, std::min(60.0f, s.smash));
        gT_ = std::pow(10.0f, s_.smash / 20.0f);
        const float t = (std::max(0.0f, std::min(1.0f, s.tone)) - 0.5f) * 2.0f;
        tGl_ = std::exp2(-t); tGh_ = std::exp2(t);
        bodyK_ = std::max(0.0f, std::min(1.0f, s.body)) * 2.0f;
        thr_ = std::pow(10.0f, (-75.0f + 45.0f * std::max(0.0f, std::min(1.0f, s.gate))) / 20.0f);
        gateOn_ = s.gate > 0.001f;
    }

    // The needle: 0..1, VU ballistics. Written once per block, read by the plugin's screen thread.
    float meter() const { return meter_.load(std::memory_order_relaxed); }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const Settings& s = s_;
        const bool bend = s.bend;
        const float rectify = bend ? s.bRectify * 0.8f : 0.0f;
        const float chatter = bend ? s.bChatter : 0.0f;
        const float block = bend ? s.bBlock : 0.0f;
        const float caw = bend ? s.bCaw * s.bCaw * 0.3f : 0.0f;
        const float finger = bend ? s.bFinger * 0.012f : 0.0f;
        const float mud = bend ? s.bMud : 0.0f;
        const float rails = bend ? (s.bRails == 1 ? 0.6f : (s.bRails == 2 ? 0.3f : 1.0f)) : 1.0f;
        const float bodyA = mud > 0.0f ? mudA_ : bodyA_;
        const float bodyK = bodyK_ * (1.0f + 2.5f * mud) + 2.0f * mud;
        const float posScale = 1.0f - 0.45f * std::max(0.0f, std::min(1.0f, s.bias));
        const int weapon = s.weapon;
        const int patch = bend ? std::max(0, std::min(2, s.bPatch)) : 0;
        const bool patchPre = patch == 1, patchCross = patch == 2;
        float vuPeak = 0.0f;

        for (int i = 0; i < n; ++i)
        {
            gS_ += (gT_ - gS_) * smoothC_;
            mixS_ += (s.mix - mixS_) * smoothC_;
            lvS_ += (s.level - lvS_) * smoothC_;
            float x[2] = { inL[i], inR[i] };
            // the dry path, delayed to line up with the oversampled wet path
            dry_[0][dryPos_] = x[0]; dry_[1][dryPos_] = x[1];
            const int dp = (dryPos_ - kDryDelay) & 31;
            const float dryD[2] = { dry_[0][dp], dry_[1][dp] };
            dryPos_ = (dryPos_ + 1) & 31;

            // gate key: the input's own level (before any bend, before the drive)
            const float a = std::max(std::fabs(x[0]), std::fabs(x[1]));
            env_ += (a - env_) * (a > env_ ? envAtt_ : envRel_);

            if (bend)
            {
                if (finger > 0.0f)
                {
                    humPh_ += humInc_; if (humPh_ >= 1.0f) humPh_ -= 1.0f;
                    const float hum = 4.0f * std::fabs(humPh_ - 0.5f) - 1.0f;
                    if (--wanderCnt_ <= 0) { wanderCnt_ = (int)(fs_ * 0.15f); wanderT_ = 0.2f + 0.8f * rand01(); }
                    wander_ += (wanderT_ - wander_) * 0.0008f;
                    const float h = finger * wander_ * 0.6f * hum;
                    x[0] += h + finger * wander_ * 0.4f * rand11();
                    x[1] += h + finger * wander_ * 0.4f * rand11();
                }
                if (caw > 0.0f)
                {
                    const int rp = (cawPos_ - 127) & 255;
                    for (int c = 0; c < 2; ++c)
                    {
                        const float d = caw_[c][rp];
                        cawHp_[c] = cawA_ * (cawHp_[c] + d - cawPrev_[c]);   // one-pole high-pass (~300 Hz)
                        cawPrev_[c] = d;
                        x[c] += caw * cawHp_[c];
                    }
                }
            }

            if (patchCross)       // Cross: the other channel's last clipped output (one sample old) feeds this drive stage
            {
                const float x0 = x[0] + 0.5f * xPrev_[1], x1 = x[1] + 0.5f * xPrev_[0];
                x[0] = x0; x[1] = x1;
            }
            float v[2];
            for (int c = 0; c < 2; ++c)
            {
                bodyLp_[c] += bodyA * (x[c] - bodyLp_[c]);
                v[c] = (x[c] + bodyK * bodyLp_[c]) * gS_;
                if (patchPre)     // Pre: TONE tilt in front of the clipper
                {
                    toneLp_[c] += toneA_ * (v[c] - toneLp_[c]);
                    v[c] = toneLp_[c] * tGl_ + (v[c] - toneLp_[c]) * tGh_;
                }
            }
            if (bend)
            {
                if (rectify > 0.0f) for (int c = 0; c < 2; ++c) v[c] = (1.0f - rectify) * v[c] + rectify * std::fabs(v[c]);
                if (block > 0.0f)
                {
                    const float m = std::min(1.5f, std::max(std::fabs(v[0]), std::fabs(v[1])) * 0.05f);
                    blkEnv_ += (m - blkEnv_) * (m > blkEnv_ ? blkAtt_ : blkRel_);
                    blk_ = blkEnv_ * block * 1.2f;                       // the coupling cap charges and biases the stage
                    v[0] += blk_; v[1] += blk_;
                }
            }
            // the meter reads the drive stage (before the clipper)
            const float vm = std::max(std::fabs(v[0]), std::fabs(v[1]));
            vu_ += (vm - vu_) * (vm > vu_ ? vuAtt_ : vuRel_);
            vuPeak = vu_;

            float w[2];
            for (int c = 0; c < 2; ++c)
            {
                float e, o;
                up_[c].push(v[c], hb_, e, o);
                float z0, z1;
                shape(weapon, e, posScale, rails, z0);
                shape(weapon, o, posScale, rails, z1);
                w[c] = down_[c].push(z0, z1, hb_);
                // DC blocker (bias and the bends move the centre)
                const float dcOut = w[c] - dcX_[c] + dcR_ * dcY_[c];
                dcX_[c] = w[c]; dcY_[c] = dcOut;
                // TONE: tilt around 900 Hz
                if (patchPre) w[c] = dcOut;      // Pre: the tilt already sat in front of the clipper
                else
                {
                    toneLp_[c] += toneA_ * (dcOut - toneLp_[c]);
                    w[c] = toneLp_[c] * tGl_ + (dcOut - toneLp_[c]) * tGh_;
                }
            }

            // GATE (keyed from the input; exactly off when Gate is 0)
            if (gateOn_)
            {
                if (env_ > thr_) { gateOpenState_ = true; hold_ = holdSamples_; }
                else if (env_ < thr_ * 0.6f)
                {
                    if (hold_ > 0) --hold_; else gateOpenState_ = false;
                }
                const float target = gateOpenState_ ? 1.0f : 0.0f;
                gateGain_ += (target - gateGain_) * (target > gateGain_ ? gateOpen_ : gateClose_);
                w[0] *= gateGain_; w[1] *= gateGain_;
            }
            else gateGain_ = 1.0f;
            if (chatter > 0.0f)                          // bend: the gate's comparator flutters
            {
                if (--chatCnt_ <= 0)
                {
                    chatCnt_ = (int)(fs_ * (0.004f + 0.05f * rand01()));
                    chatGain_ = rand01() < chatter * 0.6f ? 1.0f - chatter * (0.6f + 0.4f * rand01()) : 1.0f;
                }
                w[0] *= chatGain_; w[1] *= chatGain_;
            }

            const float outs[2] = { dryD[0], dryD[1] };
            float* dst[2] = { outL, outR };
            for (int c = 0; c < 2; ++c)
            {
                const float wet = 0.9f * padeTanh(w[c] * kWet / 0.9f);
                dst[c][i] = (outs[c] * (1.0f - mixS_) + wet * mixS_) * lvS_;
                // feed the caw loop with what we just made
                if (bend && caw > 0.0f) caw_[c][cawPos_] = wet;
                xPrev_[c] = patchCross ? wet : 0.0f;
            }
            if (bend && caw > 0.0f) cawPos_ = (cawPos_ + 1) & 255;
        }
        // needle position: 18 dB under the clip threshold (0) to 24 dB over it (1)
        const float m = 20.0f * std::log10(std::max(vuPeak, 1e-6f));
        meter_.store(std::max(0.0f, std::min(1.0f, (m + 18.0f) / 42.0f)), std::memory_order_relaxed);
    }

private:
    static constexpr float kWet = 0.6f;

    static inline void shape(int weapon, float v, float posScale, float rails, float& out)
    {
        float y;
        if (weapon == 0) y = padeTanh(v);
        else if (weapon == 1) y = std::max(-1.0f, std::min(1.0f, v));
        else y = fold(v * 0.7f);
        if (y > 0.0f) y *= posScale;
        out = y * rails;
    }

    float rand01() { return (float)(nextRng() >> 8) * (1.0f / 16777216.0f); }
    float rand11() { return rand01() * 2.0f - 1.0f; }
    uint32_t nextRng() { rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5; return rng_; }

    float fs_ = 48000.0f;
    Settings s_;
    Halfband hb_;
    Up up_[2];
    Down down_[2];
    float dry_[2][32] = {};
    int dryPos_ = 0;
    // coefficients
    float smoothC_ = 0.01f, bodyA_ = 0.02f, mudA_ = 0.007f, toneA_ = 0.1f, dcR_ = 0.997f, envAtt_ = 0.02f, envRel_ = 0.0003f;
    float gateOpen_ = 0.01f, gateClose_ = 0.0005f, vuAtt_ = 0.0004f, vuRel_ = 0.0001f, humInc_ = 0.00125f, cawA_ = 0.96f;
    float blkAtt_ = 0.004f, blkRel_ = 0.00005f;
    int holdSamples_ = 960;
    float gT_ = 31.6f, tGl_ = 1.0f, tGh_ = 1.0f, bodyK_ = 0.8f, thr_ = 0.01f;
    bool gateOn_ = true;
    // state
    float gS_ = 31.6f, mixS_ = 1.0f, lvS_ = 1.0f;
    float bodyLp_[2] = {}, dcX_[2] = {}, dcY_[2] = {}, toneLp_[2] = {};
    float env_ = 0, gateGain_ = 1.0f, vu_ = 0;
    bool gateOpenState_ = false;
    int hold_ = 0;
    std::atomic<float> meter_{ 0.0f };
    // bend state (own RNG)
    uint32_t rng_ = 0x2545F491u;
    float humPh_ = 0, wander_ = 0.5f, wanderT_ = 0.5f;
    int wanderCnt_ = 0;
    float blk_ = 0, blkEnv_ = 0;
    int chatCnt_ = 0;
    float chatGain_ = 1.0f;
    float caw_[2][256] = {};
    int cawPos_ = 0;
    float cawHp_[2] = {}, cawPrev_[2] = {};
    float xPrev_[2] = {};        // Patch Cross: each channel's last clipped (wet) output
};

// The footswitch: a ~5 ms ramp between the plain input (Off, true bypass) and the engine's output (On). While settled
// On it does nothing at all, so Engage On is exactly the engine's own output.
struct Bypass
{
    float g = 1.0f, step = 1.0f / 240.0f;
    void setRate(float fs) { step = 1.0f / (0.005f * (fs > 8000.0f ? fs : 48000.0f)); }
    bool idleOn(float target) const { return g == 1.0f && target == 1.0f; }
    // wet buffers hold the engine's output on entry and the result on exit; dry buffers hold the plain input.
    void run(float target, const float* dryL, const float* dryR, float* wetL, float* wetR, int n)
    {
        for (int i = 0; i < n; ++i)
        {
            g += std::max(-step, std::min(step, target - g));
            wetL[i] = g * wetL[i] + (1.0f - g) * dryL[i];
            if (wetR != wetL) wetR[i] = g * wetR[i] + (1.0f - g) * dryR[i];
        }
    }
};

}  // namespace skc
