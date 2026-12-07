#!/usr/bin/env python3
"""Skullcrushz skin (0.3.0, freak lab hardware): the Freakshow wave's shared kit (tools/fs_lab.py + tools/fs_art.py)
and its BENT page kit (tools/fs_bent.py), fed this plugin's SPEC.

PEDAL  the main unit on the left (cream box, blood-red panel, the skull-and-hammer picture window), the side module on
       the right (the crush meter on its monitor, bar faders, a bone chain hanging out). Q-Link columns, top to bottom:
         A  SMASH (hero dial), BODY, WEAPON (3-way slide switch), ENGAGE (key)
         B  TONE, GATE
         C  MIX, LEVEL
         D  BIAS, METER live switch               (side module)
BENT   the mod bay (tools/fs_bent.py): the lid off, six bend knobs with label-maker notes, and the patch module.
       Q-Link columns, top to bottom:
         A  RECTIFY, CHATTER, BLOCK
         B  CAW, FINGER, MUD
         C  RAILS (3-way slide switch), PATCH (the cable: NORM / PRE / CROSS), BEND (the master, bottom right)

Older skin scripts are kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--screenshot <png>]
"""
import fs_lab

SPEC = dict(
    product="Skullcrushz",
    params=["Level", "Smash", "Body", "Tone", "Gate", "Mix", "Weapon", "Bias", "Live Meter", "Meter",
            "Rectify", "Chatter", "Block", "Caw", "Finger", "Mud", "Rails", "Bend", "Engage", "Patch"],
    choices={"Weapon": ["Club", "Blade", "Hammer"], "Rails": ["15V", "9V", "4V"], "Patch": ["Norm", "Pre", "Cross"]},
    bools=["Live Meter", "Bend", "Engage"],
    theme=dict(body=(230, 224, 206), bezel=(38, 36, 38), panel=(208, 50, 42), module=(60, 58, 62), hood=(24, 24, 26),
               lcd=(255, 96, 64), streaks=[(255, 50, 44), (255, 236, 220)], lamp=(255, 60, 44), icons="faces",
               knobs=[((40, 36, 38), (232, 226, 208)), ((40, 36, 38), (232, 226, 208)), ((232, 226, 208), (40, 36, 38))],
               hero=((236, 230, 212), (34, 32, 34)), crt=(255, 176, 96),
               creature=("spine", [(226, 212, 176), (170, 20, 24)])),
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
    bent=dict(
        rev="GC-31",
        cols=[["Rectify", "Chatter", "Block"], ["Caw", "Finger", "Mud"]],
        notes={"Rectify": "FLIP THE SIGN", "Chatter": "NOBODY GATES ME", "Block": "CHOKE IT", "Caw": "OUT BACK TO IN", "Finger": "LICK HERE", "Mud": "BOOM"},
        switch=dict(param="Rails", options=["15V", "9V", "4V"], note="KILL THE JUICE"),
        patch=dict(param="Patch", options=["NORM", "PRE", "CROSS"], jacks=[("TONE", "CLIP"), ("L OUT", "R IN")], note="REWIRE IT",
                   screens=[
                       dict(chain=["IN", "SMASH", "CLIP", "TONE", "GATE", "OUT"], text=["STOCK", "WIRING"]),
                       dict(chain=["IN", "SMASH", "TONE*", "CLIP", "GATE", "OUT"], text=["TONE", "BEFORE", "THE CLIP"]),
                       dict(chain=["IN", "SMASH", "CLIP", "TONE", "GATE", "OUT"], arcs=[("GATE", "SMASH", "L/R", "hot")], text=["EACH SIDE", "DRIVES", "THE OTHER"])]),
        bend="Bend", bend_note="FLIP IT", tank="DO NOT FEED"),
    rev="GC-31",
    status_l="GC-31 // CRATE-DUG FILTH",
    demo={"Level": (0.667, "+0.0 dB"), "Smash": (0.62, "37 dB"), "Body": (0.4, "40 %"), "Tone": (0.5, "50 %"),
          "Gate": (0.2, "20 %"), "Mix": (1.0, "100 %"), "Bias": (0.0, "Off"), "Weapon": 1, "Live Meter": 1,
          "Meter": 0.78, "Engage": 1},
)

if __name__ == "__main__":
    fs_lab.run(SPEC)
