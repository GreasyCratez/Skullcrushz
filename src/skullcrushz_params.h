// skullcrushz_params.h - Skullcrushz parameter list, plain-value to engine mapping and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the Knob FX map depend on it).
// Only ever append.

#pragma once

#include "skullcrushz_engine.h"

#include <cmath>

namespace skcp {

enum P
{
    kLevel,                                   // output trim (dB). Parameter 0: the MPC nudges it on load
    // --- face -------------------------------------------------------------------------------------------------
    kSmash, kBody, kTone, kGate, kMix, kWeapon,
    // --- secondary ----------------------------------------------------------------------------------------------
    kBias, kLive,
    // --- read-only status -------------------------------------------------------------------------------------
    kMeter,
    // --- BENT page: circuit bends, all inert while Bend is down -----------------------------------------------
    kBRectify, kBChatter, kBBlock, kBCaw, kBFinger, kBMud, kBRails, kBend,
    // --- the footswitch (appended in 0.2.0): Off = true bypass -------------------------------------------------
    kEngage,
    // --- BENT re-patch (appended in 0.3.0): Norm / Pre / Cross ---------------------------------------------------
    kBPatch,
    kNumParams
};

// Plain values (the numbers the host shows): levels in dB, knobs 0..100, choices by index.
inline skc::Settings toSettings(const float* v)
{
    skc::Settings s;
    s.level = std::pow(10.0f, v[kLevel] / 20.0f);
    s.smash = v[kSmash];
    s.body = v[kBody] * 0.01f;
    s.tone = v[kTone] * 0.01f;
    s.gate = v[kGate] * 0.01f;
    s.mix = v[kMix] * 0.01f;
    s.weapon = (int)std::lround(v[kWeapon]);
    s.weapon = s.weapon < 0 ? 0 : (s.weapon > 2 ? 2 : s.weapon);
    s.bias = v[kBias] * 0.01f;
    s.bend = v[kBend] >= 0.5f;
    s.bRectify = v[kBRectify] * 0.01f; s.bChatter = v[kBChatter] * 0.01f; s.bBlock = v[kBBlock] * 0.01f;
    s.bCaw = v[kBCaw] * 0.01f; s.bFinger = v[kBFinger] * 0.01f; s.bMud = v[kBMud] * 0.01f;
    s.bRails = (int)std::lround(v[kBRails]);
    s.bRails = s.bRails < 0 ? 0 : (s.bRails > 2 ? 2 : s.bRails);
    s.bPatch = (int)std::lround(v[kBPatch]);
    s.bPatch = s.bPatch < 0 ? 0 : (s.bPatch > 2 ? 2 : s.bPatch);
    return s;
}

constexpr float kDefaults[kNumParams] = {
    -8.5f,                                     // level (level-matched, 2026-12-06: the clipper output is fixed-height, so a hot wet needs ~-8 dB to sit at bypass)
    30.0f, 40.0f, 50.0f, 20.0f, 100.0f, 0.0f, // smash body tone gate mix weapon
    0.0f, 0.0f,                                // bias, live meter (off by default: no host calls from the screen thread unless the player opts in)
    0.0f,                                      // meter
    0, 0, 0, 0, 0, 0, 0, 0,                    // bends
    1.0f,                                      // engage
    0,                                         // patch
};

struct KV { int p; float v; };
struct Prog { const char* name; int n; KV kv[10]; };

// 8-12 mood programs and three Bent ones (every Bent program has Bend on).
constexpr Prog kPrograms[] = {
    { "Init", 0, {} },
    { "Crow Bar", 4, { { kSmash, 26 }, { kBody, 45 }, { kTone, 55 }, { kGate, 15 } } },
    { "Bone Saw", 5, { { kWeapon, 1 }, { kSmash, 38 }, { kBody, 20 }, { kTone, 62 }, { kGate, 30 } } },
    { "Folded Ravens", 5, { { kWeapon, 2 }, { kSmash, 22 }, { kBody, 30 }, { kTone, 58 }, { kBias, 20 } } },
    { "Pegged", 4, { { kSmash, 56 }, { kBody, 55 }, { kTone, 45 }, { kGate, 40 } } },
    { "Gravel Road", 4, { { kSmash, 34 }, { kBody, 25 }, { kTone, 40 }, { kMix, 70 } } },
    { "Funeral Bass", 5, { { kSmash, 30 }, { kBody, 90 }, { kTone, 30 }, { kGate, 25 }, { kLevel, -11 } } },
    { "Quiet Menace", 5, { { kSmash, 14 }, { kBody, 35 }, { kTone, 50 }, { kGate, 55 }, { kMix, 60 } } },
    { "Tin Crow", 5, { { kWeapon, 1 }, { kSmash, 30 }, { kBody, 5 }, { kTone, 85 }, { kMix, 80 } } },
    { "Parallel Pummel", 4, { { kSmash, 48 }, { kBody, 50 }, { kTone, 50 }, { kMix, 35 } } },
    { "Wall of Bone", 6, { { kWeapon, 2 }, { kSmash, 40 }, { kBody, 40 }, { kTone, 35 }, { kBias, 35 }, { kGate, 30 } } },
    { "Bent: Dead Rails", 6, { { kSmash, 36 }, { kBend, 1 }, { kBRails, 2 }, { kBBlock, 60 }, { kBMud, 40 }, { kLevel, -4 } } },
    { "Bent: Caw Caw", 6, { { kSmash, 28 }, { kBend, 1 }, { kBCaw, 55 }, { kBFinger, 30 }, { kBChatter, 20 }, { kGate, 10 } } },
    { "Bent: Rectified Rot", 7, { { kWeapon, 1 }, { kSmash, 34 }, { kBend, 1 }, { kBRectify, 70 }, { kBChatter, 45 }, { kBRails, 1 }, { kLevel, -2 } } },
    { "Bent: Crossed Skulls", 6, { { kSmash, 32 }, { kBend, 1 }, { kBPatch, 2 }, { kBFinger, 20 }, { kTone, 65 }, { kGate, 10 } } },
};
constexpr int kNumPrograms = (int)(sizeof(kPrograms) / sizeof(kPrograms[0]));

}  // namespace skcp
