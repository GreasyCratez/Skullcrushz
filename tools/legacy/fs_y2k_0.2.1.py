#!/usr/bin/env python3
"""fs_y2k.py - the Freakshow wave's shared skin kit: "gothic Y2K" stompboxes (GreasyCratez, 2026-12-06).

The same file is copied into the tools/ folder of every Freakshow tribute plugin (Skullcrushz, Night Terrorz, Weepz,
Riftz, Tapewormz, Hidden Messagez, Tire Firez). Keep the copies identical. Each plugin's make_skin.py is only a
SPEC (parameters, the pedal's columns, the outboard window, colours, mascot) handed to run().

The layout is the family's Chase Bliss-style PEDAL page (MoodRing, Netherworld): the pedal stands upright on the left,
its hidden / outboard controls sit in a panel on the right of the same screen, and the Q-Links are vertical columns
(one per pedal strip, then one for the outboard window; at most four columns, at most four controls each).

The look is ours: Y2K futurism (icy blue chrome, liquid metal, clear gadget plastic, HUD linework) with a gothic,
cybersigil edge: what a goth pedal maker would have shipped in 2001, drawn the way 2001 drew it.
  * Blue-sky chrome everywhere: an environment-mapped bevel (the Eye Candy chrome recipe) reflecting a pale sky,
    a navy horizon and a ground tinted with the pedal's colour; liquid-chrome metaball blobs.
  * Translucent tinted plastic shells (the 1999 iMac / clear Game Boy idea): pinstripes, a gloss band, the board faintly
    visible inside. Thorny "cybersigil" chrome tendrils flank the wordmark.
  * Each pedal strip sits in a pointed lancet window (cathedral glass, chrome edge).
  * Chrome blackletter wordmark (Pirata One) with a black stroke and a glow in the pedal's colour.
  * Pixel labels (Silkscreen, a 2001 pixel font) drawn with no anti-aliasing and a hard 1 px drop shadow.
  * Chrome knobs with a glossy black cap and a ring of LED dots; gel jewels for LEDs; chrome footswitches.
  * The outboard panel is a light silver-blue media-player skin: an aqua gel title bar, chrome orb buttons, a CRT with
    HUD rings showing the mascot as glowing pixel art (or Skullcrushz's needle meter), frosted group panels,
    katakana micro-text, a barcode, liquid-chrome blobs and a cybersigil watermark.
  * Gradients are ordered-dithered (4x4 Bayer) like a 2000-era 16-bit screen.

Fonts (tools/fonts, all SIL Open Font License 1.1): Pirata One, Jacquard 24, Silkscreen (Regular, Bold), and DotGothic16
(subset to kana, ASCII and the few kanji used).
The MPC draws live values itself in Titillium Web; they sit in small LCD windows.

Entry point: run(SPEC) parses the usual make_skin.py arguments (params.json, out dir, --preview, --screenshot,
--marker-font) and writes TUI.json, Q-Links.json, every PNG and the offline previews (PEDAL + BENT).
"""
import argparse
import json
import re
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
import bent_board  # noqa: E402
import bent_spec   # noqa: E402

FONTS = os.path.join(HERE, "fonts")
F_WORD = os.path.join(FONTS, "PirataOne-Regular.ttf")
F_GOTH = os.path.join(FONTS, "Jacquard24-Regular.ttf")
F_PIX = os.path.join(FONTS, "Silkscreen-Regular.ttf")
F_PIXB = os.path.join(FONTS, "Silkscreen-Bold.ttf")
F_JP = os.path.join(FONTS, "DotGothic16-Subset.ttf")

W, HT = 1280, 628
SS = 4                                  # supersampling for round hardware
BONE = (238, 236, 230)
BONE_DIM = (160, 156, 150)
INK = (6, 5, 8)
NAVY = (14, 30, 72)
ICE_HI = (232, 242, 255)
ICE = (176, 204, 242)
ICE_LO = (104, 140, 204)
CYBER = (46, 132, 255)
JP_LINES = ["システム起動", "音響回路 // 信号処理", "未来 2001", "悪夢モード", "幽霊回路", "デジタル ノイズ"]
FONT_NAME = "Titillium Web"

# ---------------------------------------------------------------------------------------------------------------------
# Page geometry
# ---------------------------------------------------------------------------------------------------------------------
PED = (18, 8, 598, 612)                 # enclosure x, y, w, h
STRIP_W = 192
STRIP_X = [PED[0] + 15 + STRIP_W // 2 + STRIP_W * c for c in range(3)]   # 129, 321, 513
KNOB = 92                               # face knob film strip (cap, chrome skirt, LED ring)
CELL_W = 176
NAME_DY, NAME_H = 2, 16                 # pixel name under the knob
LCD_W, LCD_H = 92, 24
CELL_H = KNOB + NAME_DY + NAME_H + 4 + LCD_H
ROW_TOP = [26, 170]                     # knob rows
TOG_Y = 346                             # toggle centre (a vertical bat lever, legends stacked beside it: MoodRing)
TOG = 58
LEG_W, LEG_H = 84, 20
BAND_Y = 420                            # wordmark band centre
LED_Y, FOOT_Y, FOOT = 500, 562, 84      # LED centre, footswitch centre, footswitch size
LED = 34

WIN = (636, 8, 628, 612)                # outboard window x, y, w, h
TITLE_H = 30
CRT = [WIN[0] + 20, WIN[1] + TITLE_H + 18, WIN[2] - 40, 196]
OKNOB = 72                              # outboard knob film strip
OCELL_W, OCELL_H = 196, 76
OROW0 = CRT[1] + CRT[3] + 40            # first outboard row top (moves up with a shorter CRT)
PILL_W, PILL_H = 150, 40
STATUS_H = 24


# ---------------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------------
def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(int(v) for v in rgb[:3]) + (int(a),)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def scale(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def layer(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def strip_of(images):
    w, h = images[0].size
    s = Image.new("RGBA", (w, h * len(images)), (0, 0, 0, 0))
    for k, im in enumerate(images):
        s.paste(im, (0, k * h))
    return s


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], float) + 0.5) / 16.0


def dither(im, levels=40):
    """Ordered 4x4 Bayer dither to `levels` steps per channel: the 16-bit-screen gradient of a 2001 skin."""
    a = np.asarray(im.convert("RGB"), float) / 255.0
    h, w = a.shape[:2]
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w][..., None]
    q = np.floor(a * (levels - 1) + t) / (levels - 1)
    return Image.fromarray(np.clip(q * 255, 0, 255).astype(np.uint8), "RGB")


def pixel_text(img, xy, text, size=16, fill=BONE, anchor="mm", bold=False, shadow=True, track=0, shadow_col=INK):
    """Silkscreen with no anti-aliasing and a hard 1 px shadow, drawn at 1x straight onto `img` (RGBA)."""
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    f = font(F_PIXB if bold else F_PIX, size)
    if track:
        widths = [d.textlength(ch, font=f) for ch in text]
        total = sum(widths) + track * (len(text) - 1)
        x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
        for ch, w_ in zip(text, widths):
            if shadow:
                d.text((round(x) + 1, xy[1] + 1), ch, font=f, fill=rgba(shadow_col), anchor="l" + anchor[1])
            d.text((round(x), xy[1]), ch, font=f, fill=rgba(fill), anchor="l" + anchor[1])
            x += w_ + track
        return
    if shadow:
        d.text((xy[0] + 1, xy[1] + 1), text, font=f, fill=rgba(shadow_col), anchor=anchor)
    d.text(xy, text, font=f, fill=rgba(fill), anchor=anchor)


def text_mask(text, path, size, pad=24):
    f = font(path, size)
    w = int(f.getlength(text)) + 2 * pad
    h = int(size * 1.7) + 2 * pad
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text((pad, h // 2), text, font=f, fill=255, anchor="lm")
    bb = m.getbbox()
    return m.crop((bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad))


# ---------------------------------------------------------------------------------------------------------------------
# Liquid chrome: an environment-mapped bevel (the Eye Candy 4000 chrome recipe, done with numpy)
# ---------------------------------------------------------------------------------------------------------------------
def _env(t, accent):
    """Y2K chrome reflects a pale sky, a hard navy horizon and a ground tinted with the pedal's colour."""
    stops = [(0.00, (255, 255, 255)), (0.22, (214, 232, 255)), (0.40, (122, 166, 228)), (0.48, (40, 66, 124)),
             (0.50, (8, 14, 38)), (0.56, mix((36, 52, 96), accent, 0.30)), (0.70, mix((150, 178, 218), accent, 0.30)),
             (0.86, (236, 244, 255)), (1.00, (255, 255, 255))]
    ts = np.array([s_[0] for s_ in stops])
    cs = np.array([s_[1] for s_ in stops], float)
    out = np.empty(t.shape + (3,))
    for k in range(3):
        out[..., k] = np.interp(t, ts, cs[:, k])
    return out


def chrome(mask, bevel, accent, flat=0.9, spec_pow=36, horizon=True):
    """mask: L image (255 = metal). Returns RGBA chrome with that alpha. bevel in pixels of `mask`."""
    m = np.asarray(mask, float) / 255.0
    d = ndimage.distance_transform_edt(m > 0.5)
    h = np.sin(np.clip(d / max(1.0, bevel), 0, 1) * np.pi / 2)
    h = ndimage.gaussian_filter(h, max(0.6, bevel * 0.22))
    gy, gx = np.gradient(h)
    s = bevel * 1.7
    n = np.dstack([-gx * s, -gy * s, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rows = np.where(m.any(1))[0]
    y0, y1 = (rows.min(), rows.max()) if len(rows) else (0, m.shape[0])
    yn = (np.arange(m.shape[0])[:, None] - y0) / max(1, y1 - y0)
    t = np.clip(0.5 + ((yn - 0.5) * flat if horizon else 0.0) - n[..., 1] * 0.95 - n[..., 0] * 0.18, 0, 1)
    col = _env(t, accent)
    L = np.array([-0.45, -0.7, 0.55])
    L /= np.linalg.norm(L)
    spec = np.clip((n * L).sum(2), 0, 1) ** spec_pow
    col = np.clip(col + spec[..., None] * 255, 0, 255)
    return Image.fromarray(np.dstack([col, m * 255]).astype(np.uint8), "RGBA")


def chrome_emblem(mask, bevel, accent, stroke=7, glow=10, glow_gain=1.4):
    """Chrome + black stroke + coloured outer glow, on a transparent layer the size of the mask."""
    st = mask.filter(ImageFilter.MaxFilter(stroke | 1))
    out = layer(mask.size)
    if glow:
        g = Image.new("RGBA", mask.size, rgba(accent, 0))
        g.putalpha(st.filter(ImageFilter.GaussianBlur(glow)).point(lambda v: min(255, int(v * glow_gain))))
        out = Image.alpha_composite(out, g)
    blk = Image.new("RGBA", mask.size, rgba(INK))
    blk.putalpha(st)
    out = Image.alpha_composite(out, blk)
    return Image.alpha_composite(out, chrome(mask, bevel, accent))


def liquid_chrome(size, balls, accent, gloss=1.0):
    """Liquid-metal metaballs: balls = [(cx, cy, r)] in the layer's pixels. The height is a smooth union of hemispheres,
    so the blobs read as round mercury, then the blue-sky environment map. Rendered at 3x and scaled down."""
    k = 3
    w, h = size[0] * k, size[1] * k
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    acc = np.zeros((h, w))
    sharp = 0.16
    for cx, cy, r in balls:
        R = r * k
        hemi = np.sqrt(np.clip(R * R - (xx - cx * k) ** 2 - (yy - cy * k) ** 2, 0, None)) / R
        acc += np.exp(hemi / sharp) - 1.0
    hgt = sharp * np.log1p(acc)
    mask = np.clip(hgt * 18, 0, 1)
    gy, gx = np.gradient(hgt * max(b[2] for b in balls) * k * 0.9)
    n = np.dstack([-gx, -gy, np.ones_like(hgt)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    t = np.clip(0.5 - n[..., 1] * 0.95 - n[..., 0] * 0.25 + (yy / h - 0.5) * 0.25, 0, 1)
    col = _env(t, accent)
    L = np.array([-0.45, -0.7, 0.55])
    L /= np.linalg.norm(L)
    spec = np.clip((n * L).sum(2), 0, 1) ** 30 * gloss
    col = np.clip(col + spec[..., None] * 255, 0, 255)
    img = Image.fromarray(np.dstack([col, mask * 255]).astype(np.uint8), "RGBA")
    return down(img, size[0], size[1])


def _taper(d, pts, w0, w1, fill=255):
    """A tapered stroke along a polyline: width w0 at the start, w1 at the end."""
    n = len(pts)
    left, right = [], []
    for i in range(n):
        p = pts[i]
        q = pts[min(n - 1, i + 1)] if i < n - 1 else pts[i]
        o = pts[max(0, i - 1)]
        dx, dy = (q[0] - o[0]), (q[1] - o[1])
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        w = (w0 + (w1 - w0) * i / max(1, n - 1)) / 2
        left.append((p[0] + nx * w, p[1] + ny * w))
        right.append((p[0] - nx * w, p[1] - ny * w))
    d.polygon(left + right[::-1], fill=fill)


def _bez(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in [i / (n - 1) for i in range(n)]]


def thorn_vine(w, h, k=4, seed=1):
    """A cybersigil tendril, left to right: thick at the left, a needle point at the right, curved thorns both sides.
    Returns an L mask (w*k x h*k)."""
    rng = np.random.default_rng(seed)
    m = Image.new("L", (w * k, h * k), 0)
    d = ImageDraw.Draw(m)
    cy = h * k / 2
    main = [(x, cy + math.sin(x / (w * k) * math.pi * 2.2 + 0.6) * h * k * 0.16) for x in np.linspace(0, w * k, 60)]
    _taper(d, main, h * k * 0.16, 1.0)
    for j, t in enumerate(np.linspace(0.08, 0.86, 7)):
        i = int(t * (len(main) - 1))
        x, y = main[i]
        up = -1 if j % 2 == 0 else 1
        ln = h * k * (0.42 - 0.22 * t) * (0.8 + 0.4 * rng.random())
        p2 = (x + ln * 0.9, y + up * ln)
        p1 = (x + ln * 0.15, y + up * ln * 0.75)
        _taper(d, _bez((x, y), p1, p2), h * k * (0.10 - 0.06 * t), 1.0)
    return m


def sigil_mask(w, h, k=2):
    """A symmetric cybersigil: a needle spine with curved spikes in pairs (a watermark)."""
    m = Image.new("L", (w * k, h * k), 0)
    d = ImageDraw.Draw(m)
    cx = w * k / 2
    _taper(d, [(cx, h * k * 0.02), (cx, h * k * 0.5)], 1.0, w * k * 0.05)
    _taper(d, [(cx, h * k * 0.5), (cx, h * k * 0.98)], w * k * 0.05, 1.0)
    for j, (t, ln, bend) in enumerate(((0.22, 0.30, -0.25), (0.40, 0.46, 0.10), (0.58, 0.40, 0.32), (0.76, 0.24, 0.45))):
        y = h * k * t
        for sgn in (-1, 1):
            p2 = (cx + sgn * w * k * ln, y + h * k * bend * 0.5)
            p1 = (cx + sgn * w * k * ln * 0.45, y - h * k * 0.10)
            _taper(d, _bez((cx, y), p1, p2), w * k * 0.04, 1.0)
            q2 = (cx + sgn * w * k * ln * 0.55, y - h * k * 0.16)
            _taper(d, _bez((cx + sgn * w * k * ln * 0.35, y - h * k * 0.05), (cx + sgn * w * k * ln * 0.42, y - h * k * 0.12), q2),
                   w * k * 0.02, 1.0)
    return m


def hud_rings(d, cx, cy, r, col, k=1, ticks=48):
    """Cybercore HUD linework: thin concentric rings, a tick ring, a broken ring and a crosshair."""
    def C(rr, width=1, start=0, end=360):
        d.arc([(cx - rr) * k, (cy - rr) * k, (cx + rr) * k, (cy + rr) * k], start, end, fill=col, width=width * k)
    C(r)
    C(r * 0.82, 1, 20, 160)
    C(r * 0.82, 1, 200, 340)
    C(r * 0.62, 2, 300, 60)
    C(r * 0.45)
    for i in range(ticks):
        a = math.radians(i * 360 / ticks)
        r0 = r * (0.92 if i % 4 else 0.86)
        d.line([((cx + math.cos(a) * r0) * k, (cy + math.sin(a) * r0) * k),
                ((cx + math.cos(a) * r) * k, (cy + math.sin(a) * r) * k)], fill=col, width=k)
    d.line([((cx - r * 1.15) * k, cy * k), ((cx - r * 0.5) * k, cy * k)], fill=col, width=k)
    d.line([((cx + r * 0.5) * k, cy * k), ((cx + r * 1.15) * k, cy * k)], fill=col, width=k)
    d.line([(cx * k, (cy - r * 1.15) * k), (cx * k, (cy - r * 0.5) * k)], fill=col, width=k)
    d.line([(cx * k, (cy + r * 0.5) * k), (cx * k, (cy + r * 1.15) * k)], fill=col, width=k)


def jp_text(img, xy, text, size, fill, anchor="la", alpha=255):
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    d.text(xy, text, font=font(F_JP, size), fill=rgba(fill, alpha), anchor=anchor)


def barcode(img, x, y, w, h, col, seed=3):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img)
    xx = x
    while xx < x + w - 2:
        bw = int(rng.integers(1, 4))
        if rng.random() > 0.35:
            d.rectangle([xx, y, xx + bw - 1, y + h], fill=rgba(col))
        xx += bw + int(rng.integers(1, 3))


def ring_mask(size, r_out, r_in, cx=None, cy=None):
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=255)
    if r_in > 0:
        d.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=0)
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Mascots: silhouettes drawn white on an L image (s = scale, about 1.0 = 100 px tall)
# ---------------------------------------------------------------------------------------------------------------------
def _T(cx, cy, s):
    return lambda x, y: (cx + x * s, cy + y * s)


def mascot_skull(d, cx, cy, s):          # crow skull in profile, beak to the right
    T = _T(cx, cy, s)
    d.ellipse([*T(-52, -34), *T(2, 20)], fill=255)                       # braincase
    d.polygon([T(-14, -30), T(20, -20), T(50, -6), T(70, 6), T(48, 4), T(14, 2), T(-12, 8)], fill=255)   # upper beak
    d.polygon([T(-14, 12), T(18, 8), T(54, 10), T(20, 18), T(-12, 24)], fill=255)                         # mandible
    d.line([T(-8, 9), T(44, 6)], fill=0, width=max(1, int(3 * s)))      # gape
    d.ellipse([*T(-34, -20), *T(-10, 4)], fill=0)                        # eye socket
    d.ellipse([*T(14, -12), *T(28, -6)], fill=0)                         # nostril
    d.polygon([T(-50, 2), T(-40, 18), T(-30, 30), T(-22, 18)], fill=255) # occiput / neck


def mascot_baku(d, cx, cy, s):           # dream-eating tapir (long drooping snout) under a crescent moon
    T = _T(cx, cy, s)
    d.ellipse([*T(-44, -14), *T(22, 30)], fill=255)                      # body
    d.ellipse([*T(6, -28), *T(42, 6)], fill=255)                         # head
    d.polygon([T(34, -18), T(54, -10), T(62, 4), T(60, 20), T(52, 22), T(50, 8), T(40, 2)], fill=255)   # snout
    d.ellipse([*T(10, -38), *T(22, -22)], fill=255)                      # ear
    d.ellipse([*T(24, -18), *T(31, -11)], fill=0)                        # eye
    for x in (-38, -24, 0, 12):
        d.rectangle([*T(x, 22), *T(x + 9, 40)], fill=255)                # legs
    d.polygon([T(-44, 2), T(-54, -4), T(-50, 8)], fill=255)              # tail
    d.ellipse([*T(-52, -56), *T(-26, -30)], fill=255)                    # moon
    d.ellipse([*T(-46, -60), *T(-20, -34)], fill=0)


def mascot_mask(d, cx, cy, s):           # weeping theatre mask
    T = _T(cx, cy, s)
    d.chord([*T(-38, -44), *T(38, 48)], 0, 360, fill=255)
    d.polygon([T(-38, -8), T(-30, -50), T(0, -40), T(30, -50), T(38, -8)], fill=255)
    d.polygon([T(-26, -14), T(-8, -10), T(-12, -2), T(-26, -4)], fill=0)
    d.polygon([T(26, -14), T(8, -10), T(12, -2), T(26, -4)], fill=0)
    d.arc([*T(-18, 14), *T(18, 40)], 200, 340, fill=0, width=max(1, int(6 * s)))
    for x, y0, y1 in ((-18, 0, 30), (18, 0, 22)):
        d.polygon([T(x - 3, y0), T(x + 3, y0), T(x + 5, y1), T(x, y1 + 6), T(x - 5, y1)], fill=0)


def mascot_watch(d, cx, cy, s):          # pocket watch with a hole through it
    T = _T(cx, cy, s)
    d.ellipse([*T(-38, -32), *T(38, 44)], fill=255)
    d.ellipse([*T(-8, -50), *T(8, -32)], fill=255)
    d.ellipse([*T(-4, -46), *T(4, -38)], fill=0)
    d.rectangle([*T(-5, -36), *T(5, -28)], fill=255)
    d.ellipse([*T(-30, -24), *T(30, 36)], fill=0)
    d.ellipse([*T(-26, -20), *T(26, 32)], fill=255)
    d.ellipse([*T(-12, -6), *T(14, 20)], fill=0)
    for a in range(0, 360, 30):
        r0, r1 = 20, 24
        aa = math.radians(a)
        d.line([T(math.cos(aa) * r0, 6 + math.sin(aa) * r0), T(math.cos(aa) * r1, 6 + math.sin(aa) * r1)], fill=0,
               width=max(1, int(3 * s)))


def mascot_worm(d, cx, cy, s):           # tapeworm curled round a reel
    T = _T(cx, cy, s)
    d.ellipse([*T(-36, -36), *T(36, 36)], fill=255)
    d.ellipse([*T(-28, -28), *T(28, 28)], fill=0)
    d.ellipse([*T(-10, -10), *T(10, 10)], fill=255)
    for a in (90, 210, 330):
        aa = math.radians(a)
        d.line([T(math.cos(aa) * 8, math.sin(aa) * 8), T(math.cos(aa) * 28, math.sin(aa) * 28)], fill=255,
               width=max(1, int(7 * s)))
    pts = []
    for k in range(60):
        a = math.radians(-60 + k * 6.5)
        r = 44 + 6 * math.sin(k * 0.9)
        pts.append(T(math.cos(a) * r, math.sin(a) * r))
    d.line(pts, fill=255, width=max(1, int(9 * s)), joint="curve")
    hx, hy = pts[-1]
    d.ellipse([hx - 9 * s, hy - 9 * s, hx + 9 * s, hy + 9 * s], fill=255)


def mascot_planchette(d, cx, cy, s):     # ouija planchette
    T = _T(cx, cy, s)
    d.polygon([T(0, -50), T(34, 8), T(30, 34), T(0, 46), T(-30, 34), T(-34, 8)], fill=255)
    d.ellipse([*T(-34, -8), *T(34, 46)], fill=255)
    d.ellipse([*T(-14, -6), *T(14, 22)], fill=0)
    d.ellipse([*T(-8, 0), *T(8, 16)], fill=255)
    d.ellipse([*T(-4, 4), *T(4, 12)], fill=0)


def mascot_tyre(d, cx, cy, s):           # burning tyre
    T = _T(cx, cy, s)
    for k, (x, h, w) in enumerate(((-22, 56, 16), (0, 70, 20), (22, 54, 16), (-36, 36, 12), (36, 38, 12))):
        d.polygon([T(x - w, 0), T(x, -h), T(x + w, 0)], fill=255)
    d.ellipse([*T(-40, -14), *T(40, 50)], fill=255)
    d.ellipse([*T(-22, 4), *T(22, 32)], fill=0)
    d.ellipse([*T(-12, 10), *T(12, 26)], fill=255)
    for a in range(0, 360, 24):
        aa = math.radians(a)
        d.line([T(math.cos(aa) * 32, 18 + math.sin(aa) * 26), T(math.cos(aa) * 40, 18 + math.sin(aa) * 32)], fill=0,
               width=max(1, int(4 * s)))


MASCOTS = {"skull": mascot_skull, "baku": mascot_baku, "mask": mascot_mask, "watch": mascot_watch,
           "worm": mascot_worm, "planchette": mascot_planchette, "tyre": mascot_tyre}


def mascot_mask_img(kind, size, s):
    m = Image.new("L", (size, size), 0)
    MASCOTS[kind](ImageDraw.Draw(m), size / 2, size / 2, s)
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Hardware: knobs, stepped rotaries, levers, footswitches, jewels, gel pills, legends
# ---------------------------------------------------------------------------------------------------------------------
START, SWEEP = 135.0, 270.0


def _knob_base(size, accent, cap=0.27, skirt=0.355):
    big = size * SS
    c = big / 2
    im = layer((big, big))
    sh = layer((big, big))
    ImageDraw.Draw(sh).ellipse([c - big * skirt, c - big * skirt + big * 0.05, c + big * skirt, c + big * skirt + big * 0.06],
                               fill=(0, 0, 0, 200))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    # chrome skirt with knurling (dark notches cut into the bevel)
    sk = ring_mask(big, big * skirt, 0)
    knurl = ImageDraw.Draw(sk)
    for k in range(36):
        a = math.radians(k * 10)
        p0 = (c + math.cos(a) * big * (skirt - 0.035), c + math.sin(a) * big * (skirt - 0.035))
        p1 = (c + math.cos(a) * big * (skirt + 0.01), c + math.sin(a) * big * (skirt + 0.01))
        knurl.line([p0, p1], fill=120, width=int(SS * 1.6))
    im = Image.alpha_composite(im, chrome(sk, big * 0.05, accent, flat=0.5, horizon=True))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * skirt, c - big * skirt, c + big * skirt, c + big * skirt], outline=rgba(INK), width=int(SS * 1.2))
    # glossy black cap
    capm = ring_mask(big, big * cap, 0)
    capim = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:big, 0:big]
    r = np.hypot(xx - c * 0.9, yy - c * 0.86) / (big * cap * 1.6)
    g = np.clip(r, 0, 1) ** 0.8
    body = np.dstack([46 * (1 - g) + 6 * g, 44 * (1 - g) + 5 * g, 52 * (1 - g) + 8 * g, np.asarray(capm, float)])
    capim = Image.fromarray(body.astype(np.uint8), "RGBA")
    im = Image.alpha_composite(im, capim)
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * cap, c - big * cap, c + big * cap, c + big * cap], outline=(0, 0, 0, 255), width=int(SS * 1.4))
    hl = layer((big, big))
    ImageDraw.Draw(hl).ellipse([c - big * cap * 0.72, c - big * cap * 0.86, c + big * cap * 0.32, c - big * cap * 0.18],
                               fill=(255, 255, 255, 70))
    im = Image.alpha_composite(im, hl.filter(ImageFilter.GaussianBlur(big * 0.012)))
    return im


def _dot(d, x, y, r, col, a=255):
    d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(col, a))


def knob_strip(size, accent, frames=101, dots=17, ring=0.445, cap=0.27, skirt=0.355):
    """Chrome knob, glossy black cap with a bone pointer, inside a ring of LED dots that fill with the value."""
    big = size * SS
    c = big / 2
    base = _knob_base(size, accent, cap, skirt)
    lit_hi = mix(accent, (255, 255, 255), 0.55)
    out = []
    for fi in range(frames):
        v = fi / (frames - 1)
        im = base.copy()
        glow = layer((big, big))
        gd = ImageDraw.Draw(glow)
        d = ImageDraw.Draw(im)
        lit = v * (dots - 1)
        for k in range(dots):
            a = math.radians(START + SWEEP * k / (dots - 1))
            x, y = c + math.cos(a) * big * ring, c + math.sin(a) * big * ring
            on = 1.0 if k <= lit else max(0.0, 1.0 - (k - lit))
            _dot(d, x, y, big * 0.032, (8, 6, 10))
            _dot(d, x, y, big * 0.024, mix((44, 40, 48), accent, on * 0.85))
            if on > 0.05:
                _dot(gd, x, y, big * 0.05, accent, int(150 * on))
                _dot(d, x, y, big * 0.011, mix(accent, lit_hi, on))
        im = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(big * 0.02)), im)
        d = ImageDraw.Draw(im)
        a = math.radians(START + SWEEP * v)
        p0 = (c + math.cos(a) * big * cap * 0.25, c + math.sin(a) * big * cap * 0.25)
        p1 = (c + math.cos(a) * big * cap * 0.92, c + math.sin(a) * big * cap * 0.92)
        d.line([p0, p1], fill=rgba(BONE), width=int(SS * 2.6))
        tip = (c + math.cos(a) * big * (skirt - 0.02), c + math.sin(a) * big * (skirt - 0.02))
        _dot(d, tip[0], tip[1], big * 0.022, accent)
        out.append(down(im, size, size))
    return strip_of(out)


def stepped_strip(size, accent, n):
    """A chunky stepped rotary: the same chrome knob, n frames, a jewel at the pointer (positions printed on the panel)."""
    big = size * SS
    c = big / 2
    base = _knob_base(size, accent, cap=0.30, skirt=0.40)
    out = []
    for k in range(n):
        im = base.copy()
        d = ImageDraw.Draw(im)
        a = math.radians(START + SWEEP * k / max(1, n - 1))
        p0 = (c + math.cos(a) * big * 0.06, c + math.sin(a) * big * 0.06)
        p1 = (c + math.cos(a) * big * 0.28, c + math.sin(a) * big * 0.28)
        d.line([p0, p1], fill=rgba(BONE), width=int(SS * 3.2))
        tip = (c + math.cos(a) * big * 0.37, c + math.sin(a) * big * 0.37)
        g = layer((big, big))
        _dot(ImageDraw.Draw(g), tip[0], tip[1], big * 0.06, accent, 170)
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(big * 0.02)))
        d = ImageDraw.Draw(im)
        _dot(d, tip[0], tip[1], big * 0.028, mix(accent, (255, 255, 255), 0.4))
        out.append(down(im, size, size))
    return strip_of(out)


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def lever_strip(size, accent, positions):
    """Chrome bat toggle on a hex nut, seen from above. positions: -1 up, 0 centre, 1 down (one frame each)."""
    big = size * SS
    c = big / 2
    base = layer((big, big))
    sh = layer((big, big))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 4, big * 0.36, 30), fill=(0, 0, 0, 160))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    nut = Image.new("L", (big, big), 0)
    ImageDraw.Draw(nut).polygon(hex_points(c, c, big * 0.36, 30), fill=255)
    base = Image.alpha_composite(base, chrome(nut, big * 0.06, accent, flat=0.6))
    d = ImageDraw.Draw(base)
    d.polygon(hex_points(c, c, big * 0.36, 30), outline=rgba(INK), width=SS)
    d.ellipse([c - big * 0.15, c - big * 0.15, c + big * 0.15, c + big * 0.15], fill=(14, 12, 16, 255))
    out = []
    for pos in positions:
        im = base.copy()
        tipy = c + pos * big * 0.34
        lev = Image.new("L", (big, big), 0)
        ld = ImageDraw.Draw(lev)
        if pos:
            ld.line([(c, c), (c, tipy)], fill=255, width=int(big * 0.13))
            ld.ellipse([c - big * 0.11, tipy - big * 0.11, c + big * 0.11, tipy + big * 0.11], fill=255)
        else:
            ld.ellipse([c - big * 0.13, c - big * 0.13, c + big * 0.13, c + big * 0.13], fill=255)
        sh2 = layer((big, big))
        sh2.putalpha(lev.filter(ImageFilter.GaussianBlur(SS * 3)).point(lambda v: v * 0.6))
        im = Image.alpha_composite(im, sh2.transform(sh2.size, Image.AFFINE, (1, 0, -SS * 3, 0, 1, -SS * 4)))
        im = Image.alpha_composite(im, chrome(lev, big * 0.05, accent, flat=0.4))
        out.append(down(im, size, size))
    return strip_of(out)


def stomp_img(size, accent, pressed=False):
    """Chrome 3PDT footswitch from above: a gothic hex nut, a chrome ring and a domed chrome cap."""
    big = size * SS
    c = big / 2
    im = layer((big, big))
    sh = layer((big, big))
    ImageDraw.Draw(sh).ellipse([big * 0.05, big * 0.09, big * 0.99, big * 1.0], fill=(0, 0, 0, 190))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    nut = Image.new("L", (big, big), 0)
    ImageDraw.Draw(nut).polygon(hex_points(c, c, big * 0.47, 0), fill=255)
    im = Image.alpha_composite(im, chrome(nut, big * 0.05, accent, flat=0.7))
    ImageDraw.Draw(im).polygon(hex_points(c, c, big * 0.47, 0), outline=rgba(INK), width=SS)
    ImageDraw.Draw(im).ellipse([c - big * 0.37, c - big * 0.37, c + big * 0.37, c + big * 0.37], fill=rgba(INK))
    capr = big * (0.31 if not pressed else 0.295)
    capm = ring_mask(big, capr, 0, c, c + (SS * 2 if pressed else 0))
    im = Image.alpha_composite(im, chrome(capm, capr * 0.55, accent, flat=0.8))
    d = ImageDraw.Draw(im)
    for k, r in enumerate((0.22, 0.14)):
        d.ellipse([c - big * r, c - big * r + (SS * 2 if pressed else 0), c + big * r, c + big * r + (SS * 2 if pressed else 0)],
                  outline=(40, 38, 46, 110 - 30 * k), width=SS)
    return down(im, size, size)


def jewel_img(size, accent, on):
    """A faceted gel jewel in a chrome bezel (the LED)."""
    big = size * SS
    c = big / 2
    im = layer((big, big))
    if on:
        g = layer((big, big))
        _dot(ImageDraw.Draw(g), c, c, big * 0.48, accent, 170)
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(big * 0.09)))
    im = Image.alpha_composite(im, chrome(ring_mask(big, big * 0.30, big * 0.20), big * 0.04, accent, flat=0.5))
    d = ImageDraw.Draw(im)
    lens = mix(accent, (255, 255, 255), 0.15) if on else scale(accent, 0.22)
    pts = hex_points(c, c, big * 0.21, 30)
    d.polygon(pts, fill=rgba(lens))
    for k in range(6):
        p, q = pts[k], pts[(k + 1) % 6]
        shade = 0.55 + 0.45 * math.cos(math.radians(60 * k - 120))
        d.polygon([p, q, (c, c)], fill=rgba(scale(lens, 0.55 + 0.6 * shade)))
    if on:
        _dot(d, c, c, big * 0.07, mix(accent, (255, 255, 255), 0.7))
    _dot(d, c - big * 0.07, c - big * 0.08, big * 0.035, (255, 255, 255), 190 if on else 90)
    return down(im, size, size)


def gel_pill(text, on, w, h, accent):
    """A Y2K gel button: glossy capsule, lit in the pedal's colour when on, smoked glass when off."""
    bw, bh = w * SS, h * SS
    im = layer((bw, bh))
    d = ImageDraw.Draw(im)
    body = scale(accent, 0.95) if on else (34, 32, 40)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=bh // 2, fill=rgba(INK))
    inner = [SS * 2, SS * 2, bw - SS * 2, bh - SS * 2]
    m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(m).rounded_rectangle(inner, radius=bh // 2 - SS * 2, fill=255)
    yy = np.linspace(0, 1, bh)[:, None] * np.ones((1, bw))
    top, bot = (scale(body, 0.55), mix(body, (255, 255, 255), 0.25)) if on else ((18, 16, 22), (54, 50, 62))
    grad = np.dstack([top[k] + (bot[k] - top[k]) * yy for k in range(3)] + [np.asarray(m, float)])
    im = Image.alpha_composite(im, Image.fromarray(grad.astype(np.uint8), "RGBA"))
    gl = layer((bw, bh))
    ImageDraw.Draw(gl).rounded_rectangle([SS * 6, SS * 4, bw - SS * 6, bh * 0.48], radius=bh // 4, fill=(255, 255, 255, 120 if on else 46))
    im = Image.alpha_composite(im, gl.filter(ImageFilter.GaussianBlur(SS)))
    small = down(im, w, h)
    pixel_text(small, (w // 2, h // 2 + 1), text, 16, (16, 8, 10) if on else BONE_DIM, bold=True, shadow=on is False)
    if on:
        pixel_text(small, (w // 2, h // 2 + 1), text, 16, (255, 255, 255), bold=True, shadow=True)
    return small


def legend_img(text, on, w, h, accent, row=False):
    """Toggle position legend: pixel text; the selected one sits in a lit gel bar. row=True: gel buttons, off = smoked."""
    if on or row:
        return gel_pill(text, bool(on), w, h, accent)
    im = layer((w, h))
    pixel_text(im, (w // 2, h // 2 + 1), text, 16, BONE_DIM, bold=True)
    return im


# ---------------------------------------------------------------------------------------------------------------------
# Layout: SPEC -> widgets
# ---------------------------------------------------------------------------------------------------------------------
class Layout:
    def __init__(self, spec):
        self.spec = spec
        self.P = {n: i for i, n in enumerate(spec["params"])}
        self.w = []          # widget dicts
        self.qcols = []      # Q-Link columns: lists of params, top to bottom
        self._face()
        self._outboard()

    def add(self, **wd):
        self.w.append(wd)
        return wd

    def _face(self):
        sp = self.spec
        for ci, col in enumerate(sp["face"]):
            cx = STRIP_X[ci]
            q = []
            for ri, p in enumerate(col.get("knobs", [])):
                kind = "step" if p in sp.get("stepped", {}) else "knob"
                self.add(kind=kind, param=p, cx=cx, top=ROW_TOP[ri], size=KNOB, where="face")
                q.append(p)
            b = col.get("buttons")
            if b:
                legs = sp["legends"][b]
                bw, gap = (156 - 4 * (len(legs) - 1)) // len(legs), 4
                total = bw * len(legs) + gap * (len(legs) - 1)
                for k, txt in enumerate(legs):
                    self.add(kind="legend", param=b, idx=k, n=len(legs), x=cx - total // 2 + k * (bw + gap), y=TOG_Y - 6,
                             w=bw, h=26, img="leg_%s_%d" % (slug(b), k), text=txt, row=True)
                q.append(b)
            t = col.get("toggle")
            if t:
                legs = sp["legends"][t]
                lx = cx - (TOG + 4 + LEG_W) // 2
                self.add(kind="lever", param=t, x=lx, y=TOG_Y - TOG // 2, w=TOG, h=TOG, n=len(legs))
                y0 = TOG_Y - (len(legs) * LEG_H) // 2
                for k, txt in enumerate(legs):
                    self.add(kind="legend", param=t, idx=k, n=len(legs), x=lx + TOG + 4, y=y0 + k * LEG_H,
                             w=LEG_W, h=LEG_H, img="leg_%s_%d" % (slug(t), k), text=txt)
                q.append(t)
            f = col.get("foot")
            if f:
                self.add(kind="led", param=f, x=cx - LED // 2, y=LED_Y - LED // 2, w=LED, h=LED)
                self.add(kind="stomp", param=f, x=cx - FOOT // 2, y=FOOT_Y - FOOT // 2, w=FOOT, h=FOOT)
                q.append(f)
            self.qcols.append(q)

    def _outboard(self):
        ob = self.spec["outboard"]
        cols = ob["columns"]
        n = len(cols)
        x0 = WIN[0] + 20
        span = WIN[2] - 40
        q = []
        for ci, col in enumerate(cols):
            cx = x0 + span * (2 * ci + 1) // (2 * n)
            y = CRT[1] + CRT[3] + 40
            q = []
            for p in col["items"]:
                if p in self.spec.get("pills", {}):
                    self.add(kind="pill", param=p, x=cx - PILL_W // 2, y=y + (OCELL_H - PILL_H) // 2, w=PILL_W, h=PILL_H,
                             img="pill_%s" % slug(p), text=self.spec["pills"][p])
                else:
                    self.add(kind="oknob", param=p, x=cx - OCELL_W // 2, y=y, w=OCELL_W, h=OCELL_H, cx=cx)
                q.append(p)
                y += OCELL_H + self.spec["outboard"].get("gap", 8)
            self.qcols.append(q)
        disp = ob.get("display")
        if disp and disp.get("kind") == "meter":
            self.add(kind="meter", param=disp["param"], x=CRT[0] + CRT[2] // 2 - NEEDLE_W // 2,
                     y=CRT[1] + CRT[3] - 26 - NEEDLE_H + 14, w=NEEDLE_W, h=NEEDLE_H)

    def box(self, wd):
        if wd["kind"] in ("knob", "step"):
            return (wd["cx"] - CELL_W // 2, wd["top"], CELL_W, CELL_H)
        return (wd["x"], wd["y"], wd["w"], wd["h"])

    def qrects(self):
        out = []
        for names in self.qcols:
            bx = [self.box(w) for w in self.w if w["param"] in names and w["kind"] not in ("meter",)]
            x0 = min(b[0] for b in bx) - 8
            y0 = min(b[1] for b in bx) - 8
            x1 = max(b[0] + b[2] for b in bx) + 8
            y1 = max(b[1] + b[3] for b in bx) + 8
            out.append("%d %d %d %d" % (x0, y0, x1 - x0, y1 - y0))
        return out


def slug(name):
    return name.lower().replace(" ", "_")


# ---------------------------------------------------------------------------------------------------------------------
# Skullcrushz's needle meter (any plugin may use it: outboard display kind "meter")
# ---------------------------------------------------------------------------------------------------------------------
METER_FRAMES = 33
NEEDLE_LEN, NEEDLE_SWEEP = 128, 50
NEEDLE_W = 2 * int(NEEDLE_LEN * math.sin(math.radians(NEEDLE_SWEEP))) + 20
NEEDLE_H = NEEDLE_LEN + 18


def needle_strip(accent):
    sc = 3
    px, py = NEEDLE_W // 2, NEEDLE_LEN + 6
    out = []
    for fi in range(METER_FRAMES):
        v = fi / (METER_FRAMES - 1)
        a = math.radians(-NEEDLE_SWEEP + 2 * NEEDLE_SWEEP * v)
        im = layer((NEEDLE_W * sc, NEEDLE_H * sc))
        tip = ((px + math.sin(a) * NEEDLE_LEN) * sc, (py - math.cos(a) * NEEDLE_LEN) * sc)
        tail = ((px - math.sin(a) * 12) * sc, (py + math.cos(a) * 12) * sc)
        g = layer(im.size)
        ImageDraw.Draw(g).line([tail, tip], fill=rgba(accent, 200), width=int(7 * sc))
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(3 * sc)))
        d = ImageDraw.Draw(im)
        d.line([tail, tip], fill=rgba(mix(accent, (255, 255, 255), 0.45)), width=int(2.4 * sc))
        d.ellipse([(px - 8) * sc, (py - 8) * sc, (px + 8) * sc, (py + 8) * sc], fill=(10, 10, 12, 255), outline=(120, 118, 130, 255),
                  width=sc)
        out.append(down(im, NEEDLE_W, NEEDLE_H))
    return strip_of(out)


# ---------------------------------------------------------------------------------------------------------------------
# Background art
# ---------------------------------------------------------------------------------------------------------------------
def lancet_mask(size, box, k=2):
    """A pointed gothic lancet window: a rectangle under a two-centred pointed arch."""
    x, y, w, h = [v * k for v in box]
    r = w * 0.62                                    # arch radius (> w/2 gives the point)
    ah = math.sqrt(r * r - (r - w / 2) ** 2)        # arch height
    cy = y + ah
    pts = []
    th = math.atan2(-ah, w / 2 - r) + 2 * math.pi   # left arc: centre (x + r, cy), from angle pi up to the apex
    for i in range(49):
        a = math.pi + (th - math.pi) * i / 48
        pts.append((x + r + r * math.cos(a), cy + r * math.sin(a)))
    ph = math.atan2(-ah, r - w / 2)                 # right arc: centre (x + w - r, cy), from the apex down to 0
    for i in range(49):
        a = ph * (1 - i / 48)
        pts.append((x + w - r + r * math.cos(a), cy + r * math.sin(a)))
    pts += [(x + w, y + h), (x, y + h)]
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


def spider_web(d, cx, cy, r, col, k, a0=0, a1=90, spokes=6, rings=5, width=1):
    angs = [math.radians(a0 + (a1 - a0) * i / (spokes - 1)) for i in range(spokes)]
    for a in angs:
        d.line([(cx * k, cy * k), ((cx + math.cos(a) * r) * k, (cy + math.sin(a) * r) * k)], fill=col, width=width * k)
    for j in range(1, rings + 1):
        rr = r * j / rings
        pts = []
        for i, a in enumerate(angs):
            sag = 0.86 if 0 < i < len(angs) else 1.0
            pts.append(((cx + math.cos(a) * rr) * k, (cy + math.sin(a) * rr) * k))
            if i < len(angs) - 1:
                am = (a + angs[i + 1]) / 2
                pts.append(((cx + math.cos(am) * rr * sag) * k, (cy + math.sin(am) * rr * sag) * k))
        d.line(pts, fill=col, width=width * k, joint="curve")


def barbed_line(d, x0, x1, y, col, k, step=34):
    """Twisted two-strand wire with four-point barbs."""
    for ph in (0.0, math.pi):
        pts = [((x0 + t) * k, (y + 2.2 * math.sin(t * 0.42 + ph)) * k) for t in range(0, int(x1 - x0) + 1, 2)]
        d.line(pts, fill=col, width=int(1.6 * k), joint="curve")
    x = x0 + step / 2
    while x < x1 - 6:
        for dx, dy in ((-6, -6), (6, -6), (-6, 6), (6, 6)):
            d.line([(x * k, y * k), ((x + dx) * k, (y + dy) * k)], fill=col, width=int(1.6 * k))
        d.ellipse([(x - 2.5) * k, (y - 2.5) * k, (x + 2.5) * k, (y + 2.5) * k], fill=col)
        x += step


def cross_screw(im, x, y, accent, r=11):
    big = r * 2 * SS
    m = ring_mask(big, big * 0.48, 0)
    s = chrome(m, big * 0.12, accent, flat=0.6)
    d = ImageDraw.Draw(s)
    c = big / 2
    w = big * 0.1
    d.rectangle([c - w, c - big * 0.32, c + w, c + big * 0.32], fill=rgba(INK))
    d.rectangle([c - big * 0.22, c - big * 0.14 - w, c + big * 0.22, c - big * 0.14 + w], fill=rgba(INK))
    im.alpha_composite(down(s, r * 2, r * 2), (int(x - r), int(y - r)))


def side_jack(im, x, y, accent, flip=False):
    """A 1/4" jack peeking out of the side: a dark nut with a grey collar (no chrome: it should sit back)."""
    w, h = 16, 44
    big = layer((w * SS, h * SS))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=SS * 3, fill=(52, 50, 58, 255), outline=rgba(INK), width=SS)
    for k in range(4):
        yy = h * SS * (0.2 + 0.2 * k)
        d.line([(SS * 2, yy), (w * SS - SS * 2, yy)], fill=(30, 28, 34, 255), width=SS)
    d.line([(SS * 3, SS * 3), (SS * 3, h * SS - SS * 3)], fill=(110, 106, 120, 255), width=SS)
    im.alpha_composite(down(big, w, h), (int(x), int(y)))


def lcd(im, x, y, w, h, accent):
    """An inset LCD window for a live value: dark glass tinted with the pedal colour, scanlines, a bevelled edge."""
    d = ImageDraw.Draw(im)
    d.rectangle([x - 1, y - 1, x + w, y + h], fill=rgba(INK))
    d.line([(x - 1, y + h), (x + w, y + h)], fill=(120, 116, 128, 255))
    d.line([(x + w, y - 1), (x + w, y + h)], fill=(120, 116, 128, 255))
    glass = Image.new("RGBA", (w, h), rgba(mix((6, 6, 8), accent, 0.16)))
    gd = ImageDraw.Draw(glass)
    for yy in range(0, h, 2):
        gd.line([(0, yy), (w, yy)], fill=(0, 0, 0, 70))
    gd.line([(0, 0), (w, 0)], fill=rgba(scale(accent, 0.6), 160))
    im.alpha_composite(glass, (x, y))


def crt(im, box, accent, mascot, caption):
    """The outboard window's CRT: bevelled bezel, curved-glass glow, scanlines, the mascot as glowing pixel art."""
    x, y, w, h = box
    k = 2
    bz = Image.new("L", ((w + 16) * k, (h + 16) * k), 0)
    ImageDraw.Draw(bz).rounded_rectangle([0, 0, (w + 16) * k - 1, (h + 16) * k - 1], radius=22 * k, fill=255)
    ImageDraw.Draw(bz).rounded_rectangle([7 * k, 7 * k, (w + 9) * k, (h + 9) * k], radius=16 * k, fill=0)
    im.alpha_composite(down(chrome(bz, 4 * k, accent, flat=0.3), w + 16, h + 16), (x - 8, y - 8))
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    base = np.clip(1.0 - r * 0.75, 0, 1)[..., None]
    tint = np.array(mix((4, 8, 22), accent, 0.20), float)
    scr = np.clip(tint * (0.35 + 0.9 * base), 0, 255)
    screen = Image.fromarray(scr.astype(np.uint8), "RGB").convert("RGBA")
    if mascot:
        # pixel art: the mascot at 1/5 scale, nearest-neighbour up, glowing
        sm = mascot_mask_img(mascot, 40, 0.36).point(lambda v: 255 if v > 110 else 0)
        art = min(200, h - 44)
        px = sm.resize((art, art), Image.NEAREST)
        glow = Image.new("RGBA", px.size, rgba(accent, 0))
        glow.putalpha(px.filter(ImageFilter.GaussianBlur(8)))
        lit = Image.new("RGBA", px.size, rgba(mix(accent, (255, 255, 255), 0.35)))
        lit.putalpha(px)
        ox, oy = w // 2 - art // 2, (h - art) // 2 + 6
        screen.alpha_composite(glow, (ox, oy))
        screen.alpha_composite(glow, (ox, oy))
        screen.alpha_composite(lit, (ox, oy))
    lit = mix(accent, (255, 255, 255), 0.45)
    hd = layer((w * 2, h * 2))
    hud_rings(ImageDraw.Draw(hd), w / 2, h / 2 - 4, min(h * 0.46, 110), rgba(lit, 60), 2)
    screen.alpha_composite(down(hd, w, h))
    if mascot:
        jp_text(screen, (w - 14, 12), JP_LINES[1], 16, lit, anchor="ra", alpha=150)
        jp_text(screen, (14, 12), "SYS.2001 // " + JP_LINES[0], 16, lit, anchor="la", alpha=150)
    else:
        jp_text(screen, (w - 14, h - 26), JP_LINES[1], 16, lit, anchor="ra", alpha=130)
    sd = ImageDraw.Draw(screen)
    for k in range(0, h, 3):
        sd.line([(0, k), (w, k)], fill=(0, 0, 0, 90))
    hl = layer((w, h))
    ImageDraw.Draw(hl).ellipse([-w * 0.1, -h * 0.9, w * 0.8, h * 0.35], fill=(255, 255, 255, 18))
    screen = Image.alpha_composite(screen, hl.filter(ImageFilter.GaussianBlur(6)))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
    im.paste(screen, (x, y), m)
    if caption:
        pixel_text(im, (x + 12, y + h - 14), caption, 16, mix(accent, (255, 255, 255), 0.5), anchor="lm")


def crt_list(im, box, accent, title, lines):
    """Text on the CRT, a 2001 terminal menu: a pixel-blackletter title and numbered lines in two columns."""
    x, y, w, h = box
    lit = mix(accent, (255, 255, 255), 0.5)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((x + w - 18, y + 14), title, font=font(F_GOTH, 48), fill=rgba(lit), anchor="ra")
    half = (len(lines) + 1) // 2
    for i, t in enumerate(lines):
        cx = x + 18 + (i // half) * 170
        cy = y + 30 + (i % half) * 26
        pixel_text(im, (cx, cy), t, 16, lit, anchor="lm")


def meter_scale(im, accent, label):
    """Skullcrushz's needle dial printed on the CRT glass."""
    k = 2
    big = layer((W * k, HT * k))
    d = ImageDraw.Draw(big)
    px, py = CRT[0] + CRT[2] // 2, CRT[1] + CRT[3] - 26 + 6 - 4
    lit = mix(accent, (255, 255, 255), 0.4)
    r_out, r_in = NEEDLE_LEN + 18, NEEDLE_LEN + 6
    for i in range(41):
        f = i / 40.0
        a = math.radians(-NEEDLE_SWEEP + 2 * NEEDLE_SWEEP * f)
        major = i % 4 == 0
        col = rgba(accent) if f >= 0.7 else rgba(BONE, 220)
        r1 = r_in - (6 if major else 0)
        d.line([((px + math.sin(a) * r1) * k, (py - math.cos(a) * r1) * k), ((px + math.sin(a) * r_out) * k, (py - math.cos(a) * r_out) * k)],
               fill=col, width=4 if major else 2)
    big = down(big, W, HT)
    im.alpha_composite(big)
    for i in range(0, 41, 8):
        f = i / 40.0
        a = math.radians(-NEEDLE_SWEEP + 2 * NEEDLE_SWEEP * f)
        col = accent if f >= 0.7 else BONE
        pixel_text(im, (px + math.sin(a) * (r_out + 14), py - math.cos(a) * (r_out + 14)), str(i // 4), 16, col)
    pixel_text(im, (px, py - 52), label, 16, lit, bold=True, track=2)


def window_chrome(im, accent, title, status, seed=0):
    """The outboard panel as a 2001 media-player skin: blue-chrome frame, frosted silver-blue body with HUD linework,
    a cybersigil watermark, liquid-chrome blobs, katakana micro-text, an aqua gel title bar and a silver status bar."""
    x, y, w, h = WIN
    k = 2
    big = layer((W * k, HT * k))
    m = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=26 * k, fill=255)
    ImageDraw.Draw(m).rounded_rectangle([7 * k, 7 * k, (w - 7) * k, (h - 7) * k], radius=20 * k, fill=0)
    big.alpha_composite(chrome(m, 6 * k, accent, flat=0.25), (x * k, y * k))
    im.alpha_composite(down(big, W, HT))
    bw_, bh_ = w - 14, h - 14
    yy, xx = np.mgrid[0:bh_, 0:bw_]
    u, v = xx / bw_, yy / bh_
    c0, c1 = np.array(ICE_HI, float), np.array(mix(ICE_LO, accent, 0.10), float)
    t = np.clip(v * 0.85 + 0.15 * u, 0, 1)
    bd = c0 + (c1 - c0) * t[..., None]
    bd += (7 * np.sin(u * 7 - v * 5))[..., None] * np.array([0.8, -0.3, 0.5])    # foil sheen
    bd *= (1.0 - 0.025 * (yy % 2 == 0))[..., None]                              # brushed plastic
    body = Image.fromarray(np.clip(bd, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    # watermark sigil, HUD rings, blobs, micro-text, barcode
    sg = sigil_mask(300, 420, 2)
    wm = Image.new("RGBA", sg.size, (255, 255, 255, 0))
    wm.putalpha(sg.point(lambda a: int(a * 0.55)))
    wm = down(wm, 300, 420)
    body.alpha_composite(wm, (bw_ - 250, bh_ - 430))
    hud = layer((bw_ * 2, bh_ * 2))
    hud_rings(ImageDraw.Draw(hud), bw_ - 70, bh_ - 120, 86, rgba(NAVY, 70), 2)
    hud_rings(ImageDraw.Draw(hud), 64, bh_ - 150, 44, rgba(NAVY, 55), 2, ticks=32)
    body.alpha_composite(down(hud, bw_, bh_))
    blobs = liquid_chrome((150, 110), [(52, 56, 30), (92, 44, 20), (116, 70, 13), (34, 86, 10)], accent)
    body.alpha_composite(blobs, (4, bh_ - 146))
    blobs2 = liquid_chrome((110, 90), [(62, 40, 19), (36, 58, 11), (86, 64, 8)], accent)
    body.alpha_composite(blobs2, (bw_ - 116, bh_ - 340))
    for i, t_ in enumerate(JP_LINES[:3]):
        jp_text(body, (bw_ - 18, bh_ - 222 + 18 * i), t_, 16, NAVY, anchor="ra", alpha=120)
    barcode(body, bw_ - 120, TITLE_H + 6 + 196 + 14, 96, 10, mix(NAVY, ICE_LO, 0.2), seed=seed)
    mm = Image.new("L", body.size, 0)
    ImageDraw.Draw(mm).rounded_rectangle([0, 0, body.width - 1, body.height - 1], radius=20, fill=255)
    im.paste(body, (x + 7, y + 7), mm)
    d = ImageDraw.Draw(im)
    # aqua gel title bar
    tb = (x + 11, y + 10, w - 22, TITLE_H - 4)
    tw_, th_ = tb[2], tb[3]
    gy = np.linspace(0, 1, th_)[:, None] * np.ones((1, tw_))
    top_c, bot_c = np.array(mix((150, 204, 255), accent, 0.12), float), np.array(mix((22, 86, 206), accent, 0.15), float)
    grad = top_c + (bot_c - top_c) * gy[..., None] ** 0.8
    grad[: th_ // 2] = np.clip(grad[: th_ // 2] * 0.55 + 255 * 0.45, 0, 255)
    tbm = Image.new("L", (tw_, th_), 0)
    ImageDraw.Draw(tbm).rounded_rectangle([0, 0, tw_ - 1, th_ - 1], radius=th_ // 2, fill=255)
    im.paste(Image.fromarray(grad.astype(np.uint8), "RGB"), (tb[0], tb[1]), tbm)
    d.rounded_rectangle([tb[0], tb[1], tb[0] + tw_ - 1, tb[1] + th_ - 1], radius=th_ // 2, outline=rgba(NAVY), width=1)
    orb = down(chrome(ring_mask(18 * SS, 8 * SS, 0), 6 * SS, accent, flat=0.5), 18, 18)
    im.alpha_composite(orb, (tb[0] + 6, tb[1] + th_ // 2 - 9))
    pixel_text(im, (tb[0] + 30, tb[1] + th_ // 2 + 1), title, 16, (255, 255, 255), anchor="lm", bold=True, shadow_col=NAVY)
    for j, glyph in enumerate(("_", "o", "x")):
        bx = tb[0] + tw_ - 24 * (3 - j) - 2
        by = tb[1] + th_ // 2 - 10
        o = down(chrome(ring_mask(20 * SS, 9.5 * SS, 0), 7 * SS, accent if glyph == "x" else CYBER, flat=0.5), 20, 20)
        im.alpha_composite(o, (bx, by))
        cxg, cyg = bx + 10, by + 10
        if glyph == "_":
            d.rectangle([cxg - 4, cyg + 2, cxg + 4, cyg + 3], fill=rgba(NAVY))
        elif glyph == "o":
            d.rectangle([cxg - 4, cyg - 4, cxg + 4, cyg + 4], outline=rgba(NAVY), width=2)
        else:
            d.line([(cxg - 4, cyg - 4), (cxg + 4, cyg + 4)], fill=rgba(NAVY), width=2)
            d.line([(cxg + 4, cyg - 4), (cxg - 4, cyg + 4)], fill=rgba(NAVY), width=2)
    # silver status bar
    sy = y + h - 10 - STATUS_H
    sg2 = np.linspace(0, 1, STATUS_H - 2)[:, None] * np.ones((1, w - 22))
    sgrad = np.array((246, 250, 255), float) + (np.array((176, 196, 226), float) - np.array((246, 250, 255), float)) * sg2[..., None]
    sbm = Image.new("L", (w - 22, STATUS_H - 2), 0)
    ImageDraw.Draw(sbm).rounded_rectangle([0, 0, w - 23, STATUS_H - 3], radius=8, fill=255)
    im.paste(Image.fromarray(sgrad.astype(np.uint8), "RGB"), (x + 11, sy), sbm)
    d.rounded_rectangle([x + 11, sy, x + w - 12, sy + STATUS_H - 3], radius=8, outline=rgba(ICE_LO), width=1)
    pixel_text(im, (x + 22, sy + STATUS_H // 2 - 1), status[0], 16, NAVY, anchor="lm", shadow_col=(255, 255, 255))
    pixel_text(im, (x + w - 22, sy + STATUS_H // 2 - 1), status[1], 16, mix(accent, NAVY, 0.45), anchor="rm",
               shadow_col=(255, 255, 255), bold=True)


def badge(im, x, y, left, right, accent, w=88, h=31):
    """An 88 x 31 web button, 2001: a bevelled two-tone box, pixel text."""
    d = ImageDraw.Draw(im)
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgba(INK))
    d.rectangle([x + 1, y + 1, x + w - 2, y + h - 2], outline=(120, 116, 130, 255))
    lw = 8 + int(ImageDraw.Draw(im).textlength(left, font=font(F_PIXB, 8))) + 2
    d.rectangle([x + 2, y + 2, x + 2 + lw, y + h - 3], fill=rgba(scale(accent, 0.8)))
    d.rectangle([x + 3 + lw, y + 2, x + w - 3, y + h - 3], fill=(26, 24, 30, 255))
    d.fontmode = "1"
    d.text((x + 2 + lw // 2 + 1, y + h // 2), left, font=font(F_PIXB, 8), fill=(255, 255, 255, 255), anchor="mm")
    d.text((x + 3 + lw + (w - 5 - lw) // 2, y + h // 2), right, font=font(F_PIX, 8), fill=rgba(BONE), anchor="mm")


def group_box(im, box, label, accent):
    """A frosted translucent panel (white glass, navy hairline, a white top highlight) with a gel caption tab."""
    x, y, w, h = box
    pan = layer((w + 1, h + 1))
    pd = ImageDraw.Draw(pan)
    pd.rounded_rectangle([0, 0, w, h], radius=12, fill=(255, 255, 255, 92), outline=rgba(NAVY, 150), width=1)
    pd.rounded_rectangle([2, 2, w - 2, 14], radius=8, fill=(255, 255, 255, 70))
    im.alpha_composite(pan, (x, y))
    f = font(F_PIXB, 16)
    tw = int(ImageDraw.Draw(im).textlength(label, font=f)) + 24
    im.alpha_composite(gel_pill(label, True, tw, 22, mix(CYBER, accent, 0.25)), (x + 14, y - 11))


def enclosure(im, spec):
    """Translucent tinted plastic shell (1999 gadget plastic) in a blue-chrome rim: pinstripes, a gloss band, the board
    faintly visible inside; side jacks and chrome screws."""
    accent, paint = spec["accent"], spec["paint"]
    x, y, w, h = PED
    k = 2
    sh = layer((W, HT))
    ImageDraw.Draw(sh).rounded_rectangle([x + 6, y + 10, x + w + 6, y + h + 4], radius=36, fill=(0, 0, 0, 200))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    for jy in (140, 300):
        side_jack(im, x - 10, jy, accent)
        side_jack(im, x + w - 6, jy, accent, flip=True)
    m = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=40 * k, fill=255)
    rim = chrome(m, 9 * k, accent, flat=0.15)
    im.alpha_composite(down(rim, w, h), (x, y))
    iw, ih = w - 20, h - 20
    yy, xx = np.mgrid[0:ih, 0:iw]
    u, v = xx / iw, yy / ih
    deep = np.array(mix(paint, (6, 8, 20), 0.35), float)
    lite = np.array(mix(paint, accent, 0.55), float)
    t = np.clip(0.15 + 0.65 * np.exp(-((u - 0.30) / 0.30) ** 2) * (1 - 0.55 * v) + 0.25 * (1 - v) ** 3, 0, 1)
    col = deep[None, None, :] + (lite - deep)[None, None, :] * t[..., None]
    col *= (1.0 + 0.05 * ((xx // 3) % 2 == 0))[..., None]                     # moulded pinstripes
    col += (12 * np.sin(u * 9 + v * 4))[..., None] * np.array([0.6, -0.2, 0.9])  # faint holographic drift
    col = np.clip(col, 0, 255)
    shell = Image.fromarray(col.astype(np.uint8), "RGB").convert("RGBA")
    # the board seen through the plastic: dark traces and parts, very faint
    guts = layer((iw * k, ih * k))
    gd = ImageDraw.Draw(guts)
    rng = np.random.default_rng(11)
    gcol = rgba(mix(paint, (0, 0, 0), 0.6), 70)
    for i in range(16):
        x0 = int(rng.integers(20, iw - 20)) * k
        y0 = int(rng.integers(300, ih - 20)) * k
        x1 = x0 + int(rng.integers(-160, 160)) * k
        y1 = y0 + int(rng.integers(-60, 60)) * k
        gd.line([(x0, y0), (x1, y0), (x1, y1)], fill=gcol, width=3 * k)
        gd.ellipse([x1 - 5 * k, y1 - 5 * k, x1 + 5 * k, y1 + 5 * k], fill=gcol)
    for i in range(5):
        cx_, cy_ = int(rng.integers(60, iw - 60)) * k, int(rng.integers(330, ih - 40)) * k
        gd.rectangle([cx_ - 26 * k, cy_ - 12 * k, cx_ + 26 * k, cy_ + 12 * k], fill=gcol)
    shell.alpha_composite(down(guts, iw, ih))
    # gloss: a bright band across the top and a soft diagonal reflection
    gl = layer((iw, ih))
    gld = ImageDraw.Draw(gl)
    gld.rounded_rectangle([14, 6, iw - 14, int(ih * 0.10)], radius=24, fill=(255, 255, 255, 60))
    gld.polygon([(int(iw * 0.62), 0), (int(iw * 0.80), 0), (int(iw * 0.42), ih), (int(iw * 0.30), ih)], fill=(255, 255, 255, 16))
    shell.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5)))
    pm = Image.new("L", (iw * k, ih * k), 0)
    ImageDraw.Draw(pm).rounded_rectangle([0, 0, iw * k - 1, ih * k - 1], radius=31 * k, fill=255)
    im.paste(shell, (x + 10, y + 10), down(pm.convert("RGBA"), iw, ih).getchannel("R"))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x + 10, y + 10, x + w - 11, y + h - 11], radius=31, outline=rgba(NAVY), width=2)
    for sx, sy in ((x + 25, y + 25), (x + w - 25, y + 25), (x + 25, y + h - 25), (x + w - 25, y + h - 25)):
        cross_screw(im, sx, sy, accent)


def lancets(im, spec, lay):
    """A pointed lancet window behind each pedal strip's knobs: smoked cathedral glass, chrome edge, an accent glow up
    in the arch."""
    accent = spec["accent"]
    k = 2
    for ci, col in enumerate(spec["face"]):
        if not col.get("knobs"):
            continue
        cx = STRIP_X[ci]
        bw = 172
        top = 14
        bot = ROW_TOP[len(col["knobs"]) - 1] + CELL_H + 10
        box = (cx - bw // 2, top, bw, bot - top)
        m = lancet_mask((W * k, HT * k), box, k)
        ed = chrome(m, 4 * k, accent, flat=0.2)
        inner = m.filter(ImageFilter.MinFilter(9))
        yy = np.linspace(0, 1, HT * k)[:, None] * np.ones((1, W * k))
        g0 = np.array(mix(NAVY, accent, 0.32), float)
        g1 = np.array((4, 6, 16), float)
        t = np.clip((yy - top * k / (HT * k)) / ((bot - top) * k / (HT * k)), 0, 1) ** 0.5
        glass = np.dstack([g0[c] + (g1[c] - g0[c]) * t for c in range(3)] + [np.asarray(inner, float) * 0.92])
        lyr = Image.alpha_composite(ed, Image.fromarray(glass.astype(np.uint8), "RGBA"))
        gloss = layer((W * k, HT * k))
        ImageDraw.Draw(gloss).ellipse([(cx - bw * 0.36) * k, (top + 8) * k, (cx + bw * 0.36) * k, (top + 70) * k],
                                      fill=(255, 255, 255, 46))
        gl = Image.fromarray(np.minimum(np.asarray(gloss.getchannel("A")), np.asarray(inner)), "L")
        gloss.putalpha(gl)
        lyr = Image.alpha_composite(lyr, gloss.filter(ImageFilter.GaussianBlur(3 * k)))
        im.alpha_composite(down(lyr, W, HT))


def wordmark(im, spec):
    accent = spec["accent"]
    m = text_mask(spec["wordmark"], F_WORD, spec.get("word_size", 150), pad=30)
    em = chrome_emblem(m, 7, accent, stroke=11, glow=14)
    tw = min(spec.get("word_w", 430), em.width // 2)
    em = down(em, tw, int(em.height * tw / em.width))
    cx = PED[0] + PED[2] // 2
    im.alpha_composite(em, (cx - em.width // 2, BAND_Y - em.height // 2 - 4))
    vw = (cx - tw // 2 + 14) - (PED[0] + 20)
    if vw > 40:
        k = 4
        vm = thorn_vine(vw, 34, k, seed=len(spec["wordmark"]))
        vine = chrome_emblem(vm, 2.2 * k, accent, stroke=2 * k + 1, glow=4 * k, glow_gain=1.2)
        vine = down(vine, vw, 34)
        im.alpha_composite(vine.transpose(Image.FLIP_LEFT_RIGHT), (PED[0] + 20, BAND_Y - 17))
        im.alpha_composite(vine, (cx + tw // 2 - 14, BAND_Y - 17))
    im.alpha_composite(em, (cx - em.width // 2, BAND_Y - em.height // 2 - 4))
    pixel_text(im, (cx, BAND_Y + 38), spec["tagline"], 16, mix(accent, BONE, 0.55), track=2)


def medallion(im, spec, cx, cy, r=46):
    """The mascot in chrome inside a gothic quatrefoil, between the footswitches."""
    accent = spec["accent"]
    size = int(r * 2.6) * SS
    c = size / 2
    q = Image.new("L", (size, size), 0)
    qd = ImageDraw.Draw(q)
    lob = r * SS * 0.62
    for a in (0, 90, 180, 270):
        aa = math.radians(a)
        ox, oy = c + math.cos(aa) * r * SS * 0.55, c + math.sin(aa) * r * SS * 0.55
        qd.ellipse([ox - lob, oy - lob, ox + lob, oy + lob], fill=255)
    qd.ellipse([c - r * SS * 0.8, c - r * SS * 0.8, c + r * SS * 0.8, c + r * SS * 0.8], fill=255)
    hole = q.filter(ImageFilter.MinFilter(4 * SS + 1))
    rim = Image.fromarray(np.minimum(np.asarray(q), 255 - np.asarray(hole)), "L")
    out = layer((size, size))
    sh = layer((size, size))
    sh.putalpha(q.filter(ImageFilter.GaussianBlur(SS * 4)).point(lambda v: int(v * 0.7)))
    out = Image.alpha_composite(out, sh)
    inside = Image.new("RGBA", (size, size), rgba(mix(NAVY, accent, 0.22)))
    inside.putalpha(hole)
    out = Image.alpha_composite(out, inside)
    out = Image.alpha_composite(out, chrome(rim, SS * 3, accent, flat=0.4))
    mm = mascot_mask_img(spec["mascot"], size, r * SS / 64.0)
    bone = mix(accent, (190, 186, 200), 0.65)
    st = mm.filter(ImageFilter.MaxFilter(SS * 2 + 1))
    g = Image.new("RGBA", mm.size, rgba(accent, 0))
    g.putalpha(st.filter(ImageFilter.GaussianBlur(SS * 4)))
    out = Image.alpha_composite(out, g)
    blk = Image.new("RGBA", mm.size, rgba(INK))
    blk.putalpha(st)
    out = Image.alpha_composite(out, blk)
    out = Image.alpha_composite(out, chrome(mm, SS * 3.2, bone))
    out = down(out, size // SS, size // SS)
    im.alpha_composite(out, (int(cx - out.width / 2), int(cy - out.height / 2)))


def draw_background(spec, lay):
    accent = spec["accent"]
    # page: black with a faint glow of the pedal colour behind the pedal, dithered
    yy, xx = np.mgrid[0:HT, 0:W]
    g = np.exp(-(((xx - 320) / 520.0) ** 2 + ((yy - 300) / 420.0) ** 2))
    vy = np.linspace(0, 1, HT)[:, None] * np.ones((1, W))
    base = np.array((30, 62, 132), float)[None, None, :] * (1 - vy[..., None]) + np.array((6, 12, 34), float)[None, None, :] * vy[..., None]
    base += np.array(scale(accent, 0.12), float)[None, None, :] * g[..., None]
    im = dither(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB"), 48).convert("RGBA")
    enclosure(im, spec)
    lancets(im, spec, lay)
    # knob names, LCDs and stepped positions
    for wd in lay.w:
        p = wd["param"]
        if wd["kind"] in ("knob", "step"):
            cx, top = wd["cx"], wd["top"]
            pixel_text(im, (cx, top + KNOB + NAME_DY + NAME_H // 2), spec["labels"].get(p, p.upper()), 16, BONE, bold=True,
                       track=1, shadow_col=NAVY)
            lcd(im, cx - LCD_W // 2, top + KNOB + NAME_DY + NAME_H + 4, LCD_W, LCD_H, accent)
            marks = spec.get("stepped", {}).get(p) or spec.get("marks", {}).get(p)
            if marks:
                n = len(marks)
                kcy = top + KNOB / 2
                for i, t in enumerate(marks):
                    a = math.radians(START + SWEEP * i / max(1, n - 1))
                    rr = KNOB * 0.5 + 2
                    tx, ty = cx + math.cos(a) * rr, kcy + math.sin(a) * rr
                    anchor = "rm" if math.cos(a) < -0.3 else ("lm" if math.cos(a) > 0.3 else "mm")
                    if anchor == "mm":
                        ty -= 6
                    pixel_text(im, (tx, ty), t, 16, mix(accent, BONE, 0.6), anchor=anchor)
        elif wd["kind"] == "stomp":
            cx = wd["x"] + wd["w"] // 2
            pixel_text(im, (cx, LED_Y - LED // 2 - 10), spec["labels"].get(p, p.upper()), 16, BONE, bold=True, track=1)
        elif wd["kind"] == "legend" and wd.get("row") and wd["idx"] == 0:
            cx = wd["x"] + (wd["w"] * wd["n"] + 4 * (wd["n"] - 1)) // 2
            pixel_text(im, (cx, wd["y"] - 12), spec["labels"].get(p, p.upper()), 16, BONE, bold=True, track=1)
    wordmark(im, spec)
    feet = [i for i, c in enumerate(spec["face"]) if c.get("foot")]
    free = [i for i in range(3) if i not in feet]
    if feet == [0]:
        mcx, r = (STRIP_X[1] + STRIP_X[2]) // 2, 50
    elif feet == [2]:
        mcx, r = (STRIP_X[0] + STRIP_X[1]) // 2, 50
    else:
        mcx, r = STRIP_X[1], 44
    medallion(im, spec, mcx, FOOT_Y - 6, r)
    # the outboard window
    ob = spec["outboard"]
    window_chrome(im, accent, ob.get("title", "OUTBOARD"), (spec.get("status_l", "CRATE-DUG FILTH - MADE FOR MPC"),
                                                                spec.get("status_r", "GreasyCratez")), seed=len(spec["product"]))
    disp = ob.get("display") or {}
    crt(im, CRT, accent, None if disp.get("kind") in ("meter", "list") else spec["mascot"], disp.get("caption", ""))
    if disp.get("kind") == "list":
        crt_list(im, CRT, accent, disp.get("title", ""), disp["lines"])
    if disp.get("kind") == "meter":
        meter_scale(im, accent, disp.get("label", ""))
    for ci, col in enumerate(ob["columns"]):
        names = col["items"]
        bx = [lay.box(w) for w in lay.w if w["param"] in names]
        x0 = min(b[0] for b in bx) - 2
        x1 = max(b[0] + b[2] for b in bx) + 2
        y0 = min(b[1] for b in bx) - 18
        y1 = max(b[1] + b[3] for b in bx) + 6
        group_box(im, (x0, y0, x1 - x0, y1 - y0), col.get("label", ""), accent)
    for wd in lay.w:
        if wd["kind"] == "oknob":
            kx = wd["x"] + 6
            ty = wd["y"] + 14
            pixel_text(im, (kx + OKNOB + 10, ty + 8), spec["labels"].get(wd["param"], wd["param"].upper()), 16, NAVY, anchor="lm",
                       bold=True, shadow_col=(255, 255, 255))
            lcd(im, kx + OKNOB + 10, ty + 22, 92, 24, accent)
    badges = spec.get("badges", [("MPC", "POWERED"), (spec.get("rev", "GC"), "BENT"), ("Y2K", "COMPLIANT"), ("HITS", "000666")])
    bx0 = WIN[0] + (WIN[2] - (88 * len(badges) + 10 * (len(badges) - 1))) // 2
    by = WIN[1] + WIN[3] - 9 - STATUS_H - 12 - 31
    lowest = max(lay.box(w)[1] + lay.box(w)[3] for w in lay.w if w["kind"] in ("oknob", "pill"))
    if lowest + 16 > by:
        badges = []
    for i, (l, r) in enumerate(badges):
        badge(im, bx0 + i * 98, by, l, r, accent)
    notes = ob.get("notes") if badges else None
    if notes:
        ny = WIN[1] + WIN[3] - 9 - STATUS_H - 12 - 31 - 22 - 18 * (len(notes) - 1)
        for i, t in enumerate(notes):
            pixel_text(im, (WIN[0] + WIN[2] // 2, ny + 18 * i), t, 16, NAVY, shadow_col=(255, 255, 255))
    return im.convert("RGB")


# ---------------------------------------------------------------------------------------------------------------------
# TUI.json and Q-Links.json
# ---------------------------------------------------------------------------------------------------------------------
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


def cell_def(strip, frames, vcol):
    w, h = CELL_W, CELL_H
    kx = (w - KNOB) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "%d 0 %d %d" % (kx, KNOB, KNOB), "No", "Show", "Always"),
                entry("value", "Label", value_label(vcol, 19.0),
                      "%d %d %d %d" % ((w - LCD_W) // 2, KNOB + NAME_DY + NAME_H + 4, LCD_W, LCD_H), "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000")


def ocell_def(vcol):
    kx, ky = 6, (OCELL_H - OKNOB) // 2
    children = [focus_child(OCELL_W, OCELL_H),
                entry("knob", "Knob", knob_filmstrip_data("oknob.png", 101), "%d %d %d %d" % (kx, ky, OKNOB, OKNOB), "No", "Show", "Always"),
                entry("value", "Label", value_label(vcol, 19.0), "%d %d %d %d" % (kx + OKNOB + 10, 14 + 22, 92, 24),
                      "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000")


def lever_def(img, n):
    children = [focus_child(TOG, TOG),
                entry("lever", "Knob", knob_filmstrip_data(img, n, drag="Vertical"), "0 0 %d %d" % (TOG, TOG), "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000")


def build_tui(spec, lay):
    P = lay.P

    def H(name):
        return "Parameter %d" % P[name]

    vcol = argb(mix(spec["accent"], (255, 255, 255), 0.62))
    bgc = "ff08070a"
    defs = [("knob_fs", cell_def("knob.png", 101, vcol)), ("ocell_fs", ocell_def(vcol)),
            ("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc))]
    for p, marks in spec.get("stepped", {}).items():
        defs.append(("step_%s" % slug(p), cell_def("step%d.png" % len(marks), len(marks), vcol)))
    for wd in lay.w:
        if wd["kind"] == "lever" and ("lever_%d" % wd["n"]) not in [d_[0] for d_ in defs]:
            defs.append(("lever_%d" % wd["n"], lever_def("lever%d.png" % wd["n"], wd["n"])))
    ch = []
    for wd in lay.w:
        p, k = wd["param"], wd["kind"]
        remap = [("Data", H(p))]
        rect = "%d %d %d %d" % lay.box(wd)
        if k == "knob":
            ch.append(entry(p, "knob_fs", obj(("version", 1), ("handleName", "Data")), rect, "Yes", "Hide", "Always", remap=remap))
        elif k == "step":
            ch.append(entry(p, "step_%s" % slug(p), obj(("version", 1), ("handleName", "Data")), rect, "Yes", "Hide", "Always", remap=remap))
        elif k == "oknob":
            ch.append(entry(p, "ocell_fs", obj(("version", 1), ("handleName", "Data")), rect, "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            ch.append(entry(p + " lever", "lever_%d" % wd["n"], obj(("version", 1), ("handleName", "Data")), rect, "Yes", "Hide", "Always",
                            remap=remap))
        elif k == "legend":
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            rect, "No", "Hide", "Always", remap=remap))
        elif k == "pill":
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1), rect, "Yes", "Hide", "Always",
                            remap=remap))
        elif k == "stomp":
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1), rect, "No", "Hide", "Always", remap=remap))
        elif k == "led":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", "jewel.png"), ("numFrames", 2), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, rect, "No", "Hide", "Always", remap=remap))
        elif k == "meter":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", "needle.png"),
                        ("numFrames", METER_FRAMES), ("handleName", "Data"))
            ch.append(entry(p + " needle", "Image", strip, rect, "No", "Hide", "Always", remap=remap))
    face = obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
               ("componentDefinition", component_definition([], ch, bgc, bg_image="bg_pedal.png")),
               ("qlinkBoundsData", lay.qrects()))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    bent = obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
               ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
               ("qlinkBoundsData", brects))
    replacements = [obj(("key", H(n)), ("value", list(c))) for n, c in spec.get("choices", {}).items()]
    replacements += [obj(("key", H(n)), ("value", ["Off", "On"])) for n in spec.get("bools", [])]
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", [face, bent]))
    return obj(("pageData", page))


def qmap_cols(P, cols):
    """Column c, top to bottom, is Q-Links 13+c, 9+c, 5+c, 1+c (the Key 61's four knobs per bank)."""
    m = {}
    for c, params in enumerate(cols):
        for r, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def build_qlinks(lay):
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(lay.P, lay.qcols))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols(lay.P, bent_spec.qlink_columns(bent_spec.SPEC))))]
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", qmap_cols(lay.P, lay.qcols)))


# ---------------------------------------------------------------------------------------------------------------------
# Checks and previews
# ---------------------------------------------------------------------------------------------------------------------
def check_layout(lay):
    errors = []
    if len(lay.qcols) > 4:
        errors.append("%d Q-Link columns (the MPC has four)" % len(lay.qcols))
    for q in lay.qcols:
        if len(q) > 4:
            errors.append("Q-Link column %s has more than four controls" % q)
    seen = [p for q in lay.qcols for p in q]
    if len(seen) != len(set(seen)):
        errors.append("a parameter is in two Q-Link columns")
    bx = [(w["param"], w["kind"]) + lay.box(w) for w in lay.w]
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
    for rect, names in zip(lay.qrects(), lay.qcols):
        rx, ry, rw, rh = map(int, rect.split())
        for (p, k, x, y, w, h) in bx:
            inside = rx <= x and x + w <= rx + rw and ry <= y and y + h <= ry + rh
            touches = x < rx + rw and rx < x + w and y < ry + rh and ry < y + h
            if p in names and k not in ("meter",) and not inside:
                errors.append("%s (%s) is not inside its Q-Link frame" % (p, k))
            if p not in names and touches and k != "meter":
                errors.append("the Q-Link frame of %s cuts %s (%s)" % (names[0], p, k))
    if errors:
        sys.exit("make_skin: layout check failed:\n  " + "\n  ".join(errors))


def check_params(spec, params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    want = spec["params"]
    if names != want:
        for i, (a, b) in enumerate(zip(names, want)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(want)))
    for p in params:
        c = spec.get("choices", {}).get(p["name"])
        if c and p.get("choices") and p["choices"] != c:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def auto_demo(params_json):
    """Preview values from the plugin's own defaults: (norm, text) for knobs, an index for switches."""
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    out = {}
    for p in params:
        v = float(p.get("default", 0.0))
        if p["kind"] in ("bool", "choice") and p.get("choices"):
            out[p["name"]] = int(round(v * (len(p["choices"]) - 1)))
            if p["kind"] == "choice" and len(p["choices"]) > 6:
                out[p["name"]] = (v, p.get("display", ""))
            continue
        text = p.get("display", "")
        lab = p.get("label", "")
        if lab.strip() and re.fullmatch(r"[-+]?[\d.]+", text.strip()):
            text = text + (lab if lab.startswith(" ") else " " + lab)
        out[p["name"]] = (v, text)
    return out


def render_preview(spec, lay, bg, assets, rects):
    im = bg.copy().convert("RGBA")
    demo = spec["demo"]
    vcol = mix(spec["accent"], (255, 255, 255), 0.62)
    ov = layer((W, HT))
    d = ImageDraw.Draw(ov)
    vf = ImageFont.truetype(os.path.join(FONTS, "BarlowSemiCondensed-SemiBold.ttf"), 18)
    for wd in lay.w:
        p, k = wd["param"], wd["kind"]
        if k in ("knob", "step"):
            norm, text = demo[p]
            if k == "knob":
                fr = frame(assets["knob.png"], int(round(norm * 100)), 101)
            else:
                n = len(spec["stepped"][p])
                fr = frame(assets["step%d.png" % n], int(round(norm * (n - 1))), n)
            im.alpha_composite(fr, (wd["cx"] - KNOB // 2, wd["top"]))
            d.text((wd["cx"], wd["top"] + KNOB + NAME_DY + NAME_H + 4 + LCD_H / 2), text, font=vf, fill=rgba(vcol), anchor="mm")
        elif k == "oknob":
            norm, text = demo[p]
            im.alpha_composite(frame(assets["oknob.png"], int(round(norm * 100)), 101), (wd["x"] + 6, wd["y"] + (OCELL_H - OKNOB) // 2))
            d.text((wd["x"] + 6 + OKNOB + 10 + 46, wd["y"] + 14 + 22 + 12), text, font=vf, fill=rgba(vcol), anchor="mm")
        elif k == "lever":
            im.alpha_composite(frame(assets["lever%d.png" % wd["n"]], demo[p], wd["n"]), (wd["x"], wd["y"]))
        elif k == "legend":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if demo[p] == wd["idx"] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "pill":
            im.alpha_composite(assets[wd["img"] + ("_on.png" if demo[p] else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            im.alpha_composite(assets["stomp_on.png" if demo[p] else "stomp_off.png"], (wd["x"], wd["y"]))
        elif k == "led":
            im.alpha_composite(frame(assets["jewel.png"], demo[p], 2), (wd["x"], wd["y"]))
        elif k == "meter":
            im.alpha_composite(frame(assets["needle.png"], int(round(demo[p] * (METER_FRAMES - 1))), METER_FRAMES), (wd["x"], wd["y"]))
    im.alpha_composite(ov)
    if rects:
        ov = layer((W, HT))
        d = ImageDraw.Draw(ov)
        for qr in rects:
            x, y, w, h = map(int, qr.split())
            d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
        im.alpha_composite(ov)
    return im


def run(spec):
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--screenshot", help="1280 x 640 catalog screenshot of the PEDAL page")
    ap.add_argument("--marker-font", default="sedgwick")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(spec, a.params)
    CRT[3] = spec["outboard"].get("crt_h", 196)
    spec["demo"] = dict(auto_demo(a.params), **spec.get("demo", {}))
    lay = Layout(spec)
    for wd in lay.w:                                   # switches preview as an index
        if wd["kind"] in ("lever", "legend", "stomp", "led", "pill") and isinstance(spec["demo"].get(wd["param"]), tuple):
            n = wd.get("n", 2)
            spec["demo"][wd["param"]] = int(round(spec["demo"][wd["param"]][0] * (n - 1)))
    check_layout(lay)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}
    accent = spec["accent"]

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob.png", knob_strip(KNOB, accent))
    save("oknob.png", knob_strip(OKNOB, accent, dots=15))
    for p, marks in spec.get("stepped", {}).items():
        if "step%d.png" % len(marks) not in assets:
            save("step%d.png" % len(marks), stepped_strip(KNOB, accent, len(marks)))
    for wd in lay.w:
        if wd["kind"] == "lever" and "lever%d.png" % wd["n"] not in assets:
            save("lever%d.png" % wd["n"], lever_strip(TOG, accent, [-1, 1] if wd["n"] == 2 else [-1, 0, 1]))
        if wd["kind"] == "legend":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"), legend_img(wd["text"], on, wd["w"], wd["h"], accent, wd.get("row", False)))
        if wd["kind"] == "pill":
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"), gel_pill(wd["text"], bool(on), wd["w"], wd["h"], accent))
        if wd["kind"] == "meter" and "needle.png" not in assets:
            save("needle.png", needle_strip(accent))
    save("stomp_off.png", stomp_img(FOOT, accent))
    save("stomp_on.png", stomp_img(FOOT, accent, pressed=True))
    save("jewel.png", strip_of([jewel_img(LED, accent, False), jewel_img(LED, accent, True)]))
    bg = draw_background(spec, lay)
    bg.save(os.path.join(a.out, "bg_pedal.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui(spec, lay)) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks(lay)) + "\n")
    product = spec["product"]
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for n in os.listdir(a.preview):
            if n.lower().endswith(".png"):
                os.remove(os.path.join(a.preview, n))
        render_preview(spec, lay, bg, assets, lay.qrects()).convert("RGB").save(os.path.join(a.preview, "%s - PEDAL.png" % product))
        render_preview(spec, lay, bg, assets, None).convert("RGB").save(os.path.join(a.preview, "%s - PEDAL (clean).png" % product))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "%s - BENT.png" % product))
    if a.screenshot:
        shot = Image.new("RGB", (1280, 640), (8, 7, 10))
        shot.paste(render_preview(spec, lay, bg, assets, None).convert("RGB"), (0, 6))
        shot.save(a.screenshot)
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))
