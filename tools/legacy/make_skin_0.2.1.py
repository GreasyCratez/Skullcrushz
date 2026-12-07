#!/usr/bin/env python3
"""Skullcrushz skin (0.2.1, gothic Y2K futurism): the Freakshow wave's shared kit (tools/fs_y2k.py) fed this plugin's SPEC.

PEDAL  the pedal upright on the left (oxblood translucent plastic, blue chrome rim, three lancet strips), the OUTBOARD window on
       the right with the needle meter on its CRT. Q-Link columns, top to bottom:
         A  SMASH, BODY, WEAPON (3-way lever), ENGAGE (footswitch)
         B  TONE, GATE
         C  MIX, LEVEL
         D  BIAS, METER LIVE                      (outboard window)
BENT   the circuit-bent board (tools/bent_board.py + tools/bent_spec.py), unchanged.

The 0.2.0 skin script is kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import fs_y2k

SPEC = dict(
    product="Skullcrushz",
    params=["Level", "Smash", "Body", "Tone", "Gate", "Mix", "Weapon", "Bias", "Live Meter", "Meter",
            "Rectify", "Chatter", "Block", "Caw", "Finger", "Mud", "Rails", "Bend", "Engage"],
    choices={"Weapon": ["Club", "Blade", "Hammer"], "Rails": ["15V", "9V", "4V"]},
    bools=["Live Meter", "Bend", "Engage"],
    paint=(92, 10, 18),                 # oxblood
    accent=(238, 34, 44),               # blood red
    mascot="skull",
    wordmark="Skullcrushz",
    tagline="BONE-BREAKING DRIVE",
    face=[dict(knobs=["Smash", "Body"], toggle="Weapon", foot="Engage"),
          dict(knobs=["Tone", "Gate"]),
          dict(knobs=["Mix", "Level"])],
    legends={"Weapon": ["CLUB", "BLADE", "HAMMER"]},
    labels={"Live Meter": "METER", "Engage": "ENGAGE"},
    pills={"Live Meter": "LIVE"},
    outboard=dict(title="OUTBOARD.EXE",
                  display=dict(kind="meter", param="Meter", label="SMASH"),
                  columns=[dict(label="SKULL", items=["Bias", "Live Meter"])],
                  notes=["LIVE = THE NEEDLE MOVES"]),
    rev="GC-31",
    status_l="GC-31 // CRATE-DUG FILTH",
    demo={"Level": (0.667, "+0.0 dB"), "Smash": (0.62, "37 dB"), "Body": (0.4, "40 %"), "Tone": (0.5, "50 %"),
          "Gate": (0.2, "20 %"), "Mix": (1.0, "100 %"), "Bias": (0.0, "Off"), "Weapon": 1, "Live Meter": 1,
          "Meter": 0.78, "Engage": 1},
)

if __name__ == "__main__":
    fs_y2k.run(SPEC)
