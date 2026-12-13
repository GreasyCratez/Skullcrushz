// Skullcrushz.cpp - Skullcrushz: a brutal three-flavour distortion (Club / Blade / Hammer) with a needle meter that
// pegs, for standalone MPCs. Inspired by Freakshow Industries' DICKSMASHER concept; our own design.
//
// SPDX-License-Identifier: MIT
//
// Signal flow and the DSP are in src/skullcrushz_engine.h; the parameter list, mapping and programs are in
// src/skullcrushz_params.h (both shared with tests/dsp_test.cpp).
//
// Parameters (order is permanent):
//   Level (0)  output trim.             Smash     drive 0..60 dB.            Body    low thump into the drive.
//   Tone       tilt EQ after the clip.  Gate      noise gate keyed by input. Mix     dry / wet.
//   Weapon     Club / Blade / Hammer.   Bias      asymmetry (even harmonics).
//   Live Meter lets the needle follow the sound (off = needle rests).         Meter   read-only needle value.
//   Engage     the footswitch (appended last in 0.2.0): Off = true bypass.
//   BENT: Rectify, Chatter, Block, Caw, Finger, Mud, Rails, Bend.
//
// Threads: the audio thread never calls the host, except to report the knobs after a preset pick
// (gc_preset_report.h). A low-priority screen thread (the Loopsy pattern) copies the
// engine's meter into the read-only Meter parameter about 16 times a second and tells the host, only when the
// needle moved. "Live Meter" off stops those notifications. prepare()/reset() only raise a flag; the engine is reset
// at the start of the next block on the audio thread.
//
// MIDI: effects get no MIDI on the MPC, so there is none.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "skullcrushz_engine.h"
#include "skullcrushz_params.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#if defined(__linux__)
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>
#endif

using namespace skcp;

class Skullcrushz : public mpc::Plugin
{
public:
    Skullcrushz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 100.0f, def, "%", 0)); };
        addParam(floatParam("level", "Level", -24.0f, 12.0f, -8.5f, "dB", 1));
        addParam(floatParam("smash", "Smash", 0.0f, 60.0f, 30.0f, "dB", 1));
        knob("body", "Body", 40);
        knob("tone", "Tone", 50);
        knob("gate", "Gate", 20);
        knob("mix", "Mix", 100);
        addParam(choiceParam("weapon", "Weapon", { "Club", "Blade", "Hammer" }, 0));
        knob("bias", "Bias", 0);
        addParam(boolParam("live", "Live Meter", false));
        { Param p = floatParam("meter", "Meter", 0.0f, 1.0f, 0.0f, "", 2); p.automatable = false; addParam(p); }
        knob("b_rectify", "Rectify", 0);
        knob("b_chatter", "Chatter", 0);
        knob("b_block", "Block", 0);
        knob("b_caw", "Caw", 0);
        knob("b_finger", "Finger", 0);
        knob("b_mud", "Mud", 0);
        addParam(choiceParam("b_rails", "Rails", { "15V", "9V", "4V" }, 0));
        addParam(boolParam("b_bend", "Bend", false));
        addParam(boolParam("engage", "Engage", true));   // the footswitch: Off = true bypass (5 ms ramp)
        addParam(choiceParam("b_patch", "Patch", { "Norm", "Pre", "Cross" }, 0));   // BENT re-patch (appended 0.3.0)
        if (numParams() != kNumParams) mpc::log("Skullcrushz: parameter count mismatch");
        addPrograms();
        start_ = std::chrono::steady_clock::now();
        worker_ = std::thread([this] { screenLoop(); });
    }

    ~Skullcrushz() override
    {
        { std::lock_guard<std::mutex> lk(wm_); quit_ = true; }
        wcv_.notify_all();
        if (worker_.joinable()) worker_.join();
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
        if (newFs > 0.0) { engine_.prepare((float)newFs); bypass_.setRate((float)newFs); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = get(i);
        engine_.set(toSettings(v));

        const int n = ctx.numFrames;
        const float* inL = ctx.numInputs > 0 ? ctx.inputs[0] : nullptr;
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : inL;
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (inL == nullptr)
        {
            std::fill(outL, outL + n, 0.0f);
            if (outR != outL) std::fill(outR, outR + n, 0.0f);
            return;
        }
        // Engage: the footswitch. On leaves the engine's output untouched; Off is the plain input, with a ~5 ms ramp.
        const float target = getBool(kEngage) ? 1.0f : 0.0f;
        for (int p = 0; p < n;)
        {
            const int m = std::min(n - p, kChunk);
            if (bypass_.idleOn(target)) { engine_.process(inL + p, inR + p, outL + p, outR + p, m); p += m; continue; }
            std::copy(inL + p, inL + p + m, dryL_);
            std::copy(inR + p, inR + p + m, dryR_);
            engine_.process(inL + p, inR + p, outL + p, outR + p, m);
            bypass_.run(target, dryL_, dryR_, outL + p, outR + p, m);
            p += m;
        }
        pubMeter_.store(engine_.meter(), std::memory_order_relaxed);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[32];
        switch (index)
        {
            case kLevel: std::snprintf(buf, sizeof buf, "%+.1f dB", (double)v); out = buf; return true;
            case kSmash: std::snprintf(buf, sizeof buf, "%.0f dB", (double)v); out = buf; return true;
            case kGate: case kBias:
                if (v < 0.5f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%.0f %%", (double)v); out = buf; return true;
            case kBody: case kTone: case kMix:
                std::snprintf(buf, sizeof buf, "%.0f %%", (double)v); out = buf; return true;
            case kBRectify: case kBChatter: case kBBlock: case kBCaw: case kBFinger: case kBMud:
                if (v < 0.5f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%.0f %%", (double)v); out = buf; return true;
            case kMeter: out = ""; return true;
            default: break;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Skullcrushz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('S', 'k', 'C', 'r');   // == "uid" in plugin.json
        i.version = 3020;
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
        for (const Prog& pr : kPrograms)
        {
            std::vector<float> v(kDefaults, kDefaults + kNumParams);
            for (int k = 0; k < pr.n; ++k) v[(size_t)pr.kv[k].p] = pr.kv[k].v;
            addProgram(pr.name, v);
        }
    }

    void screenLoop()
    {
#if defined(__linux__)
        setpriority(PRIO_PROCESS, (id_t)syscall(SYS_gettid), 10);
#endif
        std::unique_lock<std::mutex> lk(wm_);
        while (!quit_)
        {
            wcv_.wait_for(lk, std::chrono::milliseconds(60));
            if (quit_) break;
            lk.unlock();
            screenTick();
            lk.lock();
        }
    }

    void screenTick()
    {
        const auto age = std::chrono::steady_clock::now() - start_;
        if (age < std::chrono::milliseconds(1500) || !getBool(kLive)) return;
        const float m = pubMeter_.load(std::memory_order_relaxed);
        if (std::fabs(get(kMeter) - m) < 0.02f && !(m == 0.0f && get(kMeter) != 0.0f)) return;
        set(kMeter, m);
        notifyHostParameterChanged(kMeter);
    }

    static constexpr int kChunk = 4096;
    skc::Engine engine_;
    float dryL_[kChunk] = {}, dryR_[kChunk] = {};
    skc::Bypass bypass_;                        // the footswitch
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    std::atomic<float> pubMeter_{ 0.0f };
    std::chrono::steady_clock::time_point start_;
    std::thread worker_;
    std::mutex wm_;
    std::condition_variable wcv_;
    bool quit_ = false;
};

GC_PLUGIN_ENTRY(Skullcrushz)
