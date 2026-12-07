#!/usr/bin/env python3
"""Skullcrushz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Two tabs:
  PEDAL  the face: an upright stompbox (see Pass 2). Graphite panel, bone print, red as the one accent, smooth black knobs with a red arc.
           left column (Q-Link bank 1)   SMASH, BODY, TONE, GATE
           right column (bank 2)         MIX, LEVEL, BIAS, WEAPON (three drawn buttons: Club / Blade / Hammer)
           centre                        the needle meter (a film strip bound to the read-only Meter parameter)
  BENT   the circuit-bent board (tools/bent_board.py + tools/bent_spec.py), Q-Links in two columns.

One layout table per tab drives both the TUI.json and the preview renders.

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import argparse
import json
import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
import bent_board  # noqa: E402
import bent_spec   # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

PARAMS = ["Level", "Smash", "Body", "Tone", "Gate", "Mix", "Weapon", "Bias", "Live Meter", "Meter",
          "Rectify", "Chatter", "Block", "Caw", "Finger", "Mud", "Rails", "Bend", "Engage"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Weapon": ["Club", "Blade", "Hammer"], "Rails": ["15V", "9V", "4V"]}
BOOLS = ["Live Meter", "Bend", "Engage"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette: graphite, bone, one red
# ------------------------------------------------------------------------------------------------------------------
BONE = (238, 236, 230)
BONE_DIM = (150, 148, 144)
RED = (226, 38, 43)
GRAPH_HI = (36, 36, 40)
GRAPH = (26, 26, 29)
GRAPH_LO = (16, 16, 18)
CARD = (32, 32, 36)
BG_DARK = (14, 14, 16)

W, HT = 1280, 628
SS = 4
KNOB = 72
PILL_DY, VAL_H, NAME_DY = 20, 22, 8
CELL_W = 140
METER_FRAMES = 33
NEEDLE_LEN, NEEDLE_SWEEP = 180, 48        # px, degrees each side of vertical
MPIV = (212, 480)                         # needle pivot on the page
NW, NH = 2 * int(NEEDLE_LEN * math.sin(math.radians(NEEDLE_SWEEP))) + 16, NEEDLE_LEN + 14


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def layer(size=(W, HT)):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def gradient_v(w, h, c1, c2):
    col = Image.new("RGB", (1, h))
    for y in range(h):
        col.putpixel((0, y), mix(c1, c2, y / max(1, h - 1)))
    return col.resize((w, h))


def circle_mask(size, r, cx, cy):
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127):
    """A smooth black knob with a bone pointer, inside a red arc that fills with the value."""
    big = size * SS
    c = big / 2
    r_body, r_arc = big * 0.33, big * 0.445
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = layer((big, big))
    ImageDraw.Draw(sh).ellipse([c - r_body, c - r_body + big * 0.04, c + r_body, c + r_body + big * 0.05], fill=(0, 0, 0, 170))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    yy, xx = Image.new("L", (big, big)), None
    body = Image.new("RGB", (big, big))
    px = body.load()
    for y in range(big):
        for x in range(big):
            t = min(1.0, math.hypot(x - c * 0.86, y - c * 0.8) / (r_body * 1.5))
            px[x, y] = mix((54, 54, 60), (8, 8, 10), t ** 0.9)
    base.paste(body, (0, 0), circle_mask(big, r_body, c, c))
    d = ImageDraw.Draw(base)
    d.ellipse([c - r_body, c - r_body, c + r_body, c + r_body], outline=(0, 0, 0, 255), width=int(SS * 1.4))
    hl = layer((big, big))
    ImageDraw.Draw(hl).arc([c - r_body * 0.86, c - r_body * 0.86, c + r_body * 0.86, c + r_body * 0.86], 200, 290,
                           fill=(255, 255, 255, 60), width=SS * 2)
    base = Image.alpha_composite(base, hl)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    start, sweep = 135.0, 270.0
    for fi in range(frames):
        v = fi / (frames - 1)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        box = [c - r_arc, c - r_arc, c + r_arc, c + r_arc]
        dd.arc(box, start, start + sweep, fill=(70, 70, 76, 255), width=int(SS * 3.2))
        if v > 0.003:
            dd.arc(box, start, start + sweep * v, fill=rgba(RED), width=int(SS * 3.2))
        ang = math.radians(start + sweep * v)
        p0 = (c + math.cos(ang) * r_body * 0.30, c + math.sin(ang) * r_body * 0.30)
        p1 = (c + math.cos(ang) * r_body * 0.88, c + math.sin(ang) * r_body * 0.88)
        dd.line([p0, p1], fill=rgba(BONE), width=int(SS * 2.6))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def needle_strip():
    """The meter needle: a red line with a short dark tail, frames sweeping -SWEEP..+SWEEP degrees about the pivot."""
    sc = 3
    strip = Image.new("RGBA", (NW, NH * METER_FRAMES), (0, 0, 0, 0))
    px, py = NW // 2, NEEDLE_LEN + 4
    for fi in range(METER_FRAMES):
        v = fi / (METER_FRAMES - 1)
        ang = math.radians(-NEEDLE_SWEEP + 2 * NEEDLE_SWEEP * v)
        im = Image.new("RGBA", (NW * sc, NH * sc), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        tip = ((px + math.sin(ang) * NEEDLE_LEN) * sc, (py - math.cos(ang) * NEEDLE_LEN) * sc)
        tail = ((px - math.sin(ang) * 14) * sc, (py + math.cos(ang) * 14) * sc)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).line([(tail[0] + 3 * sc, tail[1] + 3 * sc), (tip[0] + 3 * sc, tip[1] + 3 * sc)], fill=(0, 0, 0, 120), width=int(3.2 * sc))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(2 * sc)))
        d = ImageDraw.Draw(im)
        d.line([tail, tip], fill=rgba(RED), width=int(2.6 * sc))
        d.ellipse([(px - 8) * sc, (py - 8) * sc, (px + 8) * sc, (py + 8) * sc], fill=(10, 10, 12, 255), outline=(60, 60, 66, 255), width=sc)
        strip.paste(downsample(im, NW, NH), (0, fi * NH))
    return strip


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    if abs(dx) < 1e-6:                      # vertical: build one column and stretch it (fast)
        col = Image.new("RGB", (1, h))
        for y in range(h):
            col.putpixel((0, y), mix(c1, c2, (y * dy - lo) / (hi - lo)))
        return col.resize((w, h))
    if abs(dy) < 1e-6:
        row = Image.new("RGB", (w, 1))
        for x in range(w):
            row.putpixel((x, 0), mix(c1, c2, (x * dx - lo) / (hi - lo)))
        return row.resize((w, h))
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im



def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    lyr = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    g = linear(big, big, light, dark, 60)
    lyr.paste(g, (0, 0), circle_mask(big, r, cx, cy))
    return lyr


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]




def toggle_strip(size, positions):
    """Mini bat toggle seen from above. positions: lever direction per frame: -1 left, 0 centre, 1 right."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = layer((big, big))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 4, big * 0.34, 30), fill=(20, 0, 14, 120))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    nut = linear(big, big, (232, 232, 236), (122, 120, 128), 50)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hex_points(c, c, big * 0.34, 30), fill=255)
    base.paste(nut, (0, 0), m)
    d = ImageDraw.Draw(base)
    d.polygon(hex_points(c, c, big * 0.34, 30), outline=(90, 88, 96, 255), width=SS)
    base = Image.alpha_composite(base, chrome(big, big * 0.21, c, c, (210, 210, 216), (90, 88, 96)))
    d = ImageDraw.Draw(base)
    d.ellipse([c - big * 0.13, c - big * 0.13, c + big * 0.13, c + big * 0.13], fill=(40, 36, 44, 255))
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        dd = ImageDraw.Draw(im)
        tip = (c + pos * big * 0.30, c)
        if pos:
            for k in range(14, 0, -1):
                t = k / 14
                w_ = big * (0.075 + 0.04 * (1 - t))
                px_ = c + (tip[0] - c) * t
                col = mix((250, 250, 252), (130, 128, 136), 0.25 + 0.5 * (1 - t))
                dd.ellipse([px_ - w_, c - w_, px_ + w_, c + w_], fill=rgba(col))
            dd.ellipse([tip[0] - big * 0.10, tip[1] - big * 0.10, tip[0] + big * 0.10, tip[1] + big * 0.10], fill=(236, 236, 240, 255),
                       outline=(110, 108, 116, 255), width=SS)
            dd.ellipse([tip[0] - big * 0.05, tip[1] - big * 0.07, tip[0] + big * 0.02, tip[1] - big * 0.01], fill=(255, 255, 255, 200))
        else:
            im = Image.alpha_composite(im, chrome(big, big * 0.12, c, c, (255, 255, 255), (130, 128, 136)))
            dd = ImageDraw.Draw(im)
            dd.ellipse([c - big * 0.12, c - big * 0.12, c + big * 0.12, c + big * 0.12], outline=(100, 98, 106, 255), width=SS)
            dd.ellipse([c - big * 0.06, c - big * 0.08, c + big * 0.01, c - big * 0.02], fill=(255, 255, 255, 220))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip




def stomp(size, pressed=False, ring=None):
    """3PDT footswitch from above: dark nut, chrome ring, domed chrome cap. ring: a coloured halo (momentary mode)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = layer((big, big))
    ImageDraw.Draw(sh).ellipse([big * 0.04, big * 0.08, big * 0.98, big * 1.0], fill=(20, 0, 14, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=(28, 26, 30, 255))
    if ring:
        d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], outline=rgba(ring), width=int(SS * 3))
    im = Image.alpha_composite(im, chrome(big, big * 0.40, c, c, (238, 238, 242), (96, 94, 102)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.40, c - big * 0.40, c + big * 0.40, c + big * 0.40], outline=(70, 68, 76, 255), width=SS)
    capr = big * (0.27 if not pressed else 0.255)
    im = Image.alpha_composite(im, chrome(big, capr, c, c + (SS * 2 if pressed else 0), (252, 252, 254), (140, 138, 146)))
    d = ImageDraw.Draw(im)
    for k, a in enumerate((0.22, 0.16)):
        d.ellipse([c - big * a, c - big * a, c + big * a, c + big * a], outline=(150, 148, 156, 160 - 40 * k), width=SS)
    d.ellipse([c - big * 0.15, c - big * 0.20, c - big * 0.02, c - big * 0.10], fill=(255, 255, 255, 170))
    return downsample(im, size, size)




def led_img(size, col):
    """LED: chrome bezel and a lens (None = dark)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if col:
        glow = layer((big, big))
        ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 150))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
    im = Image.alpha_composite(im, chrome(big, big * 0.27, c, c, (240, 240, 244), (100, 98, 106)))
    d = ImageDraw.Draw(im)
    lens = col if col else (70, 30, 50)
    d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
    if col:
        d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
    d.ellipse([c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], fill=(255, 255, 255, 150))
    return downsample(im, size, size)


def strip_of(images):
    w, h = images[0].size
    s = Image.new("RGBA", (w, h * len(images)), (0, 0, 0, 0))
    for k, im in enumerate(images):
        s.paste(im, (0, k * h))
    return s




def legend_button(text, on, w, h):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS // 2 - SS, fill=rgba(RED))
        col = rgba((18, 8, 8))
    else:
        col = rgba(BONE)
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, 13 * SS), col, track=SS * 1.1)
    return downsample(big, w, h)


def pill_button(text, on, w, h):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([SS, SS, bw - SS, bh - SS], radius=bh // 2 - SS, fill=rgba(RED, 255) if on else (255, 255, 255, 18),
                        outline=rgba(RED if on else BONE_DIM), width=int(SS * 1.6))
    tracked(d, (bw / 2, bh / 2), text, font(FONT_SEMI, int(h * SS * 0.46)), rgba((18, 8, 8)) if on else rgba(BONE_DIM), track=SS * 1.2)
    return downsample(big, w, h)


def skull_motif(d, cx, cy, s, col):
    """A small crow skull in profile: braincase, long beak, an eye hole."""
    def T(x, y):
        return (cx + x * s, cy + y * s)
    d.ellipse([T(-18, -14)[0], T(-18, -14)[1], T(14, 16)[0], T(14, 16)[1]], fill=col)
    d.polygon([T(2, -12), T(30, -6), T(46, 4), T(44, 8), T(30, 8), T(4, 12)], fill=col)
    d.polygon([T(2, 12), T(30, 10), T(40, 12), T(30, 15), T(4, 17)], fill=col)
    d.ellipse([T(-5, -6)[0], T(-5, -6)[1], T(3, 2)[0], T(3, 2)[1]], fill=BG_DARK)
    d.ellipse([T(26, -2)[0], T(26, -2)[1], T(31, 0)[0], T(31, 0)[1]], fill=BG_DARK)


# ------------------------------------------------------------------------------------------------------------------
# Layout: the pedal stands upright in the middle, the needle meter on its left, an outboard column on its right
# ------------------------------------------------------------------------------------------------------------------
BOX = (440, 40, 400, 580)                  # enclosure x, y, w, h
STRIP_X = [540, 740]                       # pedal strip centres (Q-Link columns A and B)
OUT_X = 1010                               # outboard column centre (Q-Link column C)
KNOB_TOP = [126, 242, 358, 474]
KNOB_BELOW = 104 + 0                       # unused
TOG_Y, LEG_Y, LED_Y, FS_Y, FS = 418, 456, 506, 564, 70
COLS = [["Smash", "Body", "Weapon", "Engage"], ["Tone", "Gate", "Mix", "Level"], ["Bias", "Live Meter"]]
NAMES = {"Smash": "SMASH", "Body": "BODY", "Tone": "TONE", "Gate": "GATE", "Mix": "MIX", "Level": "LEVEL", "Bias": "BIAS"}
TOG = 66
LEG_W, LEG_H = 62, 26


def face_widgets():
    wg = []
    for n, cx, top in (("Smash", STRIP_X[0], KNOB_TOP[0]), ("Body", STRIP_X[0], KNOB_TOP[1]),
                       ("Tone", STRIP_X[1], KNOB_TOP[0]), ("Gate", STRIP_X[1], KNOB_TOP[1]),
                       ("Mix", STRIP_X[1], KNOB_TOP[2]), ("Level", STRIP_X[1], KNOB_TOP[3]),
                       ("Bias", OUT_X, KNOB_TOP[0])):
        wg.append(dict(kind="knob", param=n, cx=cx, top=top, size=KNOB))
    cx = STRIP_X[0]
    wg.append(dict(kind="lever", param="Weapon", x=cx - TOG // 2, y=TOG_Y - TOG // 2, w=TOG, h=TOG))
    for k, t in enumerate(("CLUB", "BLADE", "HAMMER")):
        wg.append(dict(kind="legend", param="Weapon", idx=k, n=3, x=cx - 95 + k * 64, y=LEG_Y, w=LEG_W, h=LEG_H, img="wp_%d" % k, text=t))
    wg.append(dict(kind="led", param="Engage", x=cx - 17, y=LED_Y - 17, w=34, h=34))
    wg.append(dict(kind="stomp", param="Engage", x=cx - FS // 2, y=FS_Y - FS // 2, w=FS, h=FS))
    wg.append(dict(kind="pill", param="Live Meter", idx=0, n=1, x=OUT_X - 56, y=KNOB_TOP[1] + 20, w=112, h=30, img="live", text="METER LIVE"))
    wg.append(dict(kind="meter", param="Meter", x=MPIV[0] - NW // 2, y=MPIV[1] - NEEDLE_LEN - 4, w=NW, h=NH))
    return wg


def box_of(wd):
    if wd["kind"] == "knob":
        return (wd["cx"] - CELL_W // 2, wd["top"], CELL_W, KNOB + PILL_DY + VAL_H)
    return (wd["x"], wd["y"], wd["w"], wd["h"])


def qrects():
    """One tall frame per Q-Link column, fitted round that column's controls (10 px gap), symmetric about its centre."""
    out = []
    centres = [STRIP_X[0], STRIP_X[1], OUT_X]
    for names, cx in zip(COLS, centres):
        bx = [box_of(w) for w in face_widgets() if w["param"] in names and w["kind"] in ("knob", "lever", "legend", "stomp", "led", "pill")]
        y0 = min(b[1] for b in bx); y1 = max(b[1] + b[3] for b in bx)
        half = max(max(cx - b[0], b[0] + b[2] - cx) for b in bx) + 10
        out.append("%d %d %d %d" % (cx - half, y0 - 10, 2 * half, y1 - y0 + 20))
    return out


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def pill_img():
    big = Image.new("RGBA", (96 * SS, VAL_H * SS), (0, 0, 0, 0))
    ImageDraw.Draw(big).rounded_rectangle([0, 0, 96 * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=(0, 0, 0, 120))
    return downsample(big, 96, VAL_H)


def screw(d, x, y, r=9):
    d.ellipse([x - r, y - r, x + r, y + r], fill=(70, 70, 76, 255), outline=(18, 18, 20, 255), width=2)
    d.ellipse([x - r + 3, y - r + 3, x + r - 3, y + r - 3], fill=(118, 118, 124, 255))
    d.line([(x - r + 4, y + 2), (x + r - 4, y - 2)], fill=(30, 30, 34, 255), width=3)


def jack(d, x, y, label, f):
    d.rectangle([x - 20, y - 26, x + 20, y], fill=(150, 150, 156, 255), outline=(40, 40, 44, 255), width=2)
    d.rectangle([x - 14, y - 22, x + 14, y - 4], fill=(96, 96, 102, 255))
    tracked(d, (x, y + 30), label, f, rgba(BONE), track=3)


def draw_face():
    im = gradient_v(W, HT, (22, 22, 25), (10, 10, 12)).convert("RGBA")
    big = Image.new("RGBA", (W * 2, HT * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bx, by, bw, bh = BOX
    # jacks on the top edge, behind the enclosure
    jf = font(FONT_SEMI, 12 * 2)
    for x, t in ((bx + 70, "INPUT"), (bx + bw // 2, "9V DC"), (bx + bw - 70, "OUTPUT")):
        jack(d, x * 2, (by + 4) * 2, t, jf)
    # enclosure
    d.rounded_rectangle([(bx - 3) * 2, (by - 3) * 2, (bx + bw + 3) * 2, (by + bh + 3) * 2], radius=72, fill=(8, 8, 9, 255))
    box = gradient_v(bw * 2, bh * 2, (50, 50, 55), (24, 24, 27)).convert("RGBA")
    m = Image.new("L", (bw * 2, bh * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bw * 2 - 1, bh * 2 - 1], radius=68, fill=255)
    big.paste(box, (bx * 2, by * 2), m)
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([(bx + 5) * 2, (by + 5) * 2, (bx + bw - 5) * 2, (by + bh - 5) * 2], radius=62, outline=(74, 74, 80, 255), width=2)
    for sx, sy in ((bx + 24, by + 24), (bx + bw - 24, by + 24), (bx + 24, by + bh - 24), (bx + bw - 24, by + bh - 24)):
        screw(d, sx * 2, sy * 2, 16)
    # printed logo: the crow skull and the name
    skull_motif(d, (bx + bw // 2 - 6) * 2, (by + 30) * 2, 1.5 * 2, rgba(BONE))
    tracked(d, ((bx + bw // 2) * 2, (by + 62) * 2), "SKULLCRUSHZ", font(FONT_SEMI, 28 * 2), rgba(BONE), track=7)
    d.rectangle([(bx + 70) * 2, (by + 78) * 2, (bx + bw - 70) * 2, (by + 80) * 2], fill=rgba(RED))
    # knob names
    nf = font(FONT_SEMI, 17 * 2)
    for wd in face_widgets():
        if wd["kind"] == "knob":
            tracked(d, (wd["cx"] * 2, (wd["top"] + KNOB + NAME_DY) * 2), NAMES[wd["param"]], nf, rgba(BONE), track=4)
    tracked(d, (STRIP_X[0] * 2, (TOG_Y - 40) * 2), "WEAPON", nf, rgba(BONE), track=4)
    tracked(d, ((bx + bw // 2) * 2, (by + bh - 12) * 2), "CRATE-DUG FILTH • MADE FOR MPC", font(FONT_MED, 12 * 2), rgba(BONE_DIM), track=3)
    # the outboard column
    ox = OUT_X
    d.rounded_rectangle([(ox - 100) * 2, 40 * 2, (ox + 100) * 2, 600 * 2], radius=28, outline=(48, 48, 54, 255), width=2)
    tracked(d, (ox * 2, 62 * 2), "OUTBOARD", font(FONT_SEMI, 16 * 2), rgba(BONE_DIM), track=5)
    tracked(d, (ox * 2, (KNOB_TOP[1] + 78) * 2), "needle on / off", font(FONT_MED, 13 * 2), rgba(BONE_DIM), track=2)
    # the meter plate on the left
    px, py = MPIV
    plate = [24, 150, 400, 560]
    d.rounded_rectangle([v * 2 for v in plate], radius=36, fill=(12, 12, 14, 255), outline=(58, 58, 64, 255), width=3)
    r_out, r_in = NEEDLE_LEN + 22, NEEDLE_LEN + 8
    for i in range(0, 41):
        f = i / 40.0
        a = math.radians(-NEEDLE_SWEEP + 2 * NEEDLE_SWEEP * f)
        major = i % 4 == 0
        col = rgba(RED) if f >= 0.7 else rgba(BONE)
        r1 = r_in - (6 if major else 0)
        d.line([((px + math.sin(a) * r1) * 2, (py - math.cos(a) * r1) * 2), ((px + math.sin(a) * r_out) * 2, (py - math.cos(a) * r_out) * 2)],
               fill=col, width=4 if major else 2)
        if major:
            tracked(d, ((px + math.sin(a) * (r_out + 18)) * 2, (py - math.cos(a) * (r_out + 18)) * 2), str(i // 4), font(FONT_SEMI, 16 * 2), col, track=0)
    arc_r = r_in - 12
    d.arc([(px - arc_r) * 2, (py - arc_r) * 2, (px + arc_r) * 2, (py + arc_r) * 2], 270 - NEEDLE_SWEEP + 2 * NEEDLE_SWEEP * 0.7,
          270 + NEEDLE_SWEEP, fill=rgba(RED), width=7)
    tracked(d, (px * 2, (py - 70) * 2), "SMASH", font(FONT_SEMI, 24 * 2), rgba(BONE), track=9)
    tracked(d, (px * 2, (py - 44) * 2), "HOW HARD IT IS PUSHED", font(FONT_MED, 12 * 2), rgba(BONE_DIM), track=3)
    im.alpha_composite(downsample(big, W, HT))
    pill = pill_img()
    for wd in face_widgets():
        if wd["kind"] == "knob":
            im.alpha_composite(pill, (wd["cx"] - 48, wd["top"] + KNOB + PILL_DY))
    return im.convert("RGB")


# ------------------------------------------------------------------------------------------------------------------
# TUI.json
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def value_label(colour, height):
    return Obj([("version", 1),
                ("textStyle", obj(("version", 1),
                                  ("font", obj(("version", 1), ("name", FONT_NAME), ("style", "SemiBold"), ("height", float(height)))),
                                  ("colour", colour), ("justification", "horizontallyCentred verticallyCentred"),
                                  ("case", "Original"))),
                ("type", "Value"), ("handleName", "Data")])


def focus_child(w, h):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", "ffffffff"),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def knob_acts():
    return [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", "knob overlay"),
            action("Enter Pressed", "Show Overlay", "Data", "knob overlay")]


CELL = "knob_skc"


def knob_cell_def():
    w, h = CELL_W, KNOB + PILL_DY + VAL_H
    kx = (w - KNOB) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data("knob_skc.png", 127), "%d 0 %d %d" % (kx, KNOB, KNOB), "No", "Show", "Always"),
                entry("value", "Label", value_label(argb(BONE), 20.0), "%d %d %d %d" % ((w - 96) // 2, KNOB + PILL_DY - 1, 96, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000")


def lever_def():
    children = [focus_child(TOG, TOG),
                entry("lever", "Knob", knob_filmstrip_data("tog3.png", 3, drag="Horizontal"), "0 0 %d %d" % (TOG, TOG), "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000")


def children_for(widgets):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        rect = "%d %d %d %d" % box_of(wd)
        if k == "knob":
            ch.append(entry(p, CELL, obj(("version", 1), ("handleName", "Data")), rect, "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            ch.append(entry(p + " lever", "lever_tog3", obj(("version", 1), ("handleName", "Data")), rect, "Yes", "Hide", "Always", remap=remap))
        elif k in ("legend", "pill"):
            bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                            rect, "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1), rect, "No", "Hide", "Always", remap=remap))
        elif k == "led":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", "led.png"), ("numFrames", 2), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, rect, "No", "Hide", "Always", remap=remap))
        elif k == "meter":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", "needle.png"),
                        ("numFrames", METER_FRAMES), ("handleName", "Data"))
            ch.append(entry(p + " needle", "Image", strip, rect, "No", "Hide", "Always", remap=remap))
    return ch


def build_tui():
    bgc = argb(BG_DARK)
    defs = [(CELL, knob_cell_def()), ("lever_tog3", lever_def()),
            ("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc))]
    face = obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
               ("componentDefinition", component_definition([], children_for(face_widgets()), bgc, bg_image="bg_skull.png")),
               ("qlinkBoundsData", qrects()))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    bent = obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
               ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
               ("qlinkBoundsData", brects))
    replacements = [obj(("key", H(n)), ("value", list(c))) for n, c in CHOICES.items()]
    replacements += [obj(("key", H(n)), ("value", ["Off", "On"])) for n in BOOLS]
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", [face, bent]))
    return obj(("pageData", page))


def qmap_cols(cols):
    """Column c, top to bottom, is Q-Links 13+c, 9+c, 5+c, 1+c (the Key 61's four knobs per bank)."""
    m = {}
    for c, params in enumerate(cols):
        for r, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def build_qlinks():
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC))))]
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", qmap_cols(COLS)))


# ------------------------------------------------------------------------------------------------------------------
# Layout check and previews
# ------------------------------------------------------------------------------------------------------------------
def check_layout():
    errors = []
    bx = [(w["param"], w["kind"]) + box_of(w) for w in face_widgets()]
    for (p, k, x, y, w, h) in bx:
        if x < 0 or y < 0 or x + w > W or y + h > HT:
            errors.append("%s (%s) is off the page" % (p, k))
    for i in range(len(bx)):
        for j in range(i + 1, len(bx)):
            a, b = bx[i], bx[j]
            if "meter" in (a[1], b[1]) or "led" in (a[1], b[1]):
                continue
            if a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]:
                errors.append("%s (%s) overlaps %s (%s)" % (a[0], a[1], b[0], b[1]))
    for rect, names in zip(qrects(), COLS):
        rx, ry, rw, rh = map(int, rect.split())
        for (p, k, x, y, w, h) in bx:
            inside = rx <= x and x + w <= rx + rw and ry <= y and y + h <= ry + rh
            touches = x < rx + rw and rx < x + w and y < ry + rh and ry < y + h
            if p in names and k in ("knob", "lever", "stomp", "pill") and not inside:
                errors.append("%s is not inside its Q-Link frame" % p)
            if p not in names and touches and not inside and k != "meter":
                errors.append("the Q-Link frame of %s cuts %s (%s)" % (names[0], p, k))
    if errors:
        sys.exit("make_skin: layout check failed:\n  " + "\n  ".join(errors))


DEMO = {"Level": (0.667, "+0.0 dB"), "Smash": (0.62, "37 dB"), "Body": (0.4, "40 %"), "Tone": (0.5, "50 %"), "Gate": (0.2, "20 %"),
        "Mix": (1.0, "100 %"), "Bias": (0.0, "Off"), "Weapon": 1, "Live Meter": 1, "Meter": 0.78, "Engage": 1}


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, assets, rects):
    im = bg.copy().convert("RGBA")
    ov = layer()
    d = ImageDraw.Draw(ov)
    vf = font(FONT_SEMI, 17)
    for wd in face_widgets():
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            norm, text = DEMO[p]
            im.alpha_composite(frame(assets["knob_skc.png"], int(round(norm * 126)), 127), (wd["cx"] - KNOB // 2, wd["top"]))
            tracked(d, (wd["cx"], wd["top"] + KNOB + PILL_DY + VAL_H / 2), text, vf, rgba(BONE), track=0.5)
        elif k == "lever":
            im.alpha_composite(frame(assets["tog3.png"], DEMO["Weapon"], 3), (wd["x"], wd["y"]))
        elif k == "legend":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if DEMO["Weapon"] == wd["idx"] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "pill":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if DEMO["Live Meter"] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            im.alpha_composite(assets["stomp_on.png" if DEMO["Engage"] else "stomp_off.png"], (wd["x"], wd["y"]))
        elif k == "led":
            im.alpha_composite(frame(assets["led.png"], DEMO["Engage"], 2), (wd["x"], wd["y"]))
        elif k == "meter":
            im.alpha_composite(frame(assets["needle.png"], int(round(DEMO["Meter"] * (METER_FRAMES - 1))), METER_FRAMES), (wd["x"], wd["y"]))
    for qr in rects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    im.alpha_composite(ov)
    return im


def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    check_layout()
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_skc.png", knob_strip(KNOB))
    save("needle.png", needle_strip())
    save("tog3.png", toggle_strip(TOG, [-1, 0, 1]))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led.png", strip_of([led_img(34, None), led_img(34, RED)]))
    for wd in face_widgets():
        if wd["kind"] == "legend":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"), legend_button(wd["text"], on, wd["w"], wd["h"]))
        if wd["kind"] == "pill":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"), pill_button(wd["text"], on, wd["w"], wd["h"]))
    bg = draw_face()
    bg.save(os.path.join(a.out, "bg_skull.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui()) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg, assets, qrects()).convert("RGB").save(os.path.join(a.preview, "Skullcrushz - PEDAL.png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Skullcrushz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
