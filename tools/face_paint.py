"""The Skullcrushz face print (0.4.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Our own design, not a copy of any product: the freak-lab hardware of the earlier skins as a blood-red enamel box under a
bone-cream screen print.
- the Greasy.wtf mark in a banner at the top, the SKULLCRUSHZ wordmark with dark blood dripping off the letters;
- six knobs in two rows (bone caps: SMASH and BODY, black: the rest), a printed scale round every knob and the name under
  it (a standing knob hides what is behind it, never what is under it);
- WEAPON, a 3-way toggle: club, blade, hammer;
- a picture window with the skull and the hammer, a lamp and the ENGAGE footswitch with its BYPASS / CRUSH caption.
Everything is drawn from code with fixed seeds. Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

PINK = (208, 50, 42)
CREAM = (246, 238, 220)
PLUM = (58, 14, 16)
TEAL = (120, 12, 18)
PURPLE = (230, 222, 200)
SKY = (255, 120, 90)
INK = (28, 10, 12)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def font(path, size):
    return ImageFont.truetype(path, int(round(size * K)))


def P(pts):
    return [(x * K, y * K) for x, y in pts]


class Canvas:
    def __init__(self, base):
        self.im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def refresh(self):
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def text(self, xy, s, size, fill=CREAM, path=FONT_ARCHIVO, track=0.0, anchor="mm"):
        """Tracked text centred (or left / right anchored) on xy, in face units."""
        f = font(path, size)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        x = xy[0] * K - (total / 2 if anchor[0] == "m" else (total if anchor[0] == "r" else 0))
        for ch, w_ in zip(s, ws):
            self.d.text((x, xy[1] * K), ch, font=f, fill=tuple(fill) + (255,), anchor="l" + anchor[1])
            x += w_ + track * K
        return total / K

    def line(self, pts, w=1.0, fill=CREAM, alpha=255):
        self.d.line(P(pts), fill=tuple(fill) + (alpha,), width=max(1, int(round(w * K))), joint="curve")

    def disc(self, cx, cy, r, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=tuple(fill) + (alpha,))

    def ring(self, cx, cy, r, w, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], outline=tuple(fill) + (alpha,),
                       width=max(1, int(round(w * K))))

    def rrect(self, box, r, fill=None, outline=None, w=1.0, alpha=255):
        self.d.rounded_rectangle([v * K for v in box], radius=r * K, fill=None if fill is None else tuple(fill) + (alpha,),
                                 outline=None if outline is None else tuple(outline) + (alpha,), width=max(1, int(round(w * K))))

    def paste_mask(self, mask, xy, fill, alpha=255):
        layer = Image.new("RGBA", mask.size, tuple(fill) + (255,))
        layer.putalpha(mask.point(lambda v: v * alpha // 255))
        self.im.alpha_composite(layer, (int(round(xy[0])), int(round(xy[1]))))
        self.refresh()


# ----------------------------------------------------------------------------------------------------------------
# The ground: enamel with a faint orange peel
# ----------------------------------------------------------------------------------------------------------------
def ground():
    w, h = G.FW * K, G.FH * K
    rng = np.random.default_rng(3)
    peel = (value_noise(w, h, 3, rng) - 0.5) * 0.030 + (value_noise(w, h, 40 * K // 5 * 5 // 5, rng) - 0.5) * 0.05
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + peel - 0.05 * v
    return np.array(PINK, np.float32)[None, None, :] * lum[..., None]


# ----------------------------------------------------------------------------------------------------------------
# Parts of the print
# ----------------------------------------------------------------------------------------------------------------
def banner(c):
    mw = 84
    m = gc_mark.mask(int(mw * K))
    c.paste_mask(m, ((G.FW / 2 - mw / 2) * K, (33 - m.height / K / 2) * K), CREAM)
    for side in (-1, 1):
        x0 = G.FW / 2 + side * 54
        x1 = G.FW / 2 + side * 128
        c.line([(x0, 33), (x1, 33)], w=0.7, fill=CREAM, alpha=210)
        c.disc(x1, 33, 1.8, CREAM, 230)
        c.line([(x0, 29), (x0 + side * 10, 29)], w=0.5, fill=CREAM, alpha=140)
        c.line([(x0, 37), (x0 + side * 10, 37)], w=0.5, fill=CREAM, alpha=140)


def pinstripe(c):
    c.rrect([19, 19, G.FW - 19, G.FH - 19], 15, outline=CREAM, w=0.9, alpha=230)


def teardrop(c, x, y, r, fill, alpha=255):
    """A tear: round at the bottom, pointed at the top, centre (x, y) of the round part."""
    c.disc(x, y, r, fill, alpha)
    c.d.polygon(P([(x - r * 0.93, y - r * 0.35), (x, y - r * 2.3), (x + r * 0.93, y - r * 0.35)]), fill=tuple(fill) + (alpha,))


def wordmark(c):
    word = "SKULLCRUSHZ"
    size, track = 33, 1.4
    f = font(FONT_ARCHIVO, size)
    ws = [c.d.textlength(ch, font=f) for ch in word]
    total = sum(ws) + track * K * (len(word) - 1)
    x = G.FW * K / 2 - total / 2
    y = G.WORD_BASE * K
    sh = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    xx = x
    pos = []
    for ch, w_ in zip(word, ws):
        pos.append((xx, w_))
        sd.text((xx + 1.8 * K, y + 2.2 * K), ch, font=f, fill=(30, 4, 6, 170), anchor="ls", stroke_width=int(1.4 * K))
        xx += w_ + track * K
    c.im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(K * 1.0)))
    c.refresh()
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=PLUM + (255,), anchor="ls", stroke_width=int(1.8 * K))
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=CREAM + (255,), anchor="ls")
    rng = np.random.default_rng(11)
    base = G.WORD_BASE
    for i, (px_, w_) in enumerate(pos):
        if i % 3 == 1:
            continue
        cx = (px_ + w_ * (0.30 + 0.4 * rng.random())) / K
        ln = 6 + 9 * rng.random() if i % 2 == 0 else 2 + 3 * rng.random()
        c.line([(cx, base - 4), (cx, base + ln)], w=2.0, fill=TEAL)
        c.line([(cx - 0.4, base - 4), (cx - 0.4, base + ln)], w=0.6, fill=SKY, alpha=170)
        teardrop(c, cx, base + ln + 3.0, 3.0, TEAL)
        c.disc(cx - 0.9, base + ln + 2.3, 0.8, (255, 170, 150), 200)
    c.text((G.FW / 2, G.WORD_BASE + 21), "BONE-BREAKING  DRIVE", 11, CREAM, track=3.0, path=FONT_SEMI)


def scale_ticks(c, u, v, ink, kind):
    r0 = G.KNOB_R + 6.0
    n = {"dots": 9, "bolts": 7}.get(kind, 11)
    for i in range(n):
        a = math.radians(-150 + 300 * i / (n - 1))
        end = i in (0, n - 1)
        x, y = u + r0 * math.sin(a), v - r0 * math.cos(a)
        if kind == "dots":
            c.disc(x, y, 1.5 if end else 1.15, ink, 235)
        elif kind == "bolts":
            c.disc(x, y, 1.0 + 1.5 * i / (n - 1), ink, 235)
        else:
            rr = r0 + (4.4 if end else 2.6 if i == n // 2 else 1.6)
            c.line([(x, y), (u + rr * math.sin(a), v - rr * math.cos(a))], w=1.05 if end else 0.8, fill=ink, alpha=235)


SCALES = {"Smash": ("SMASH", "bolts"), "Body": ("BODY", "ticks"), "Tone": ("TONE", "ticks"), "Gate": ("GATE", "dots"),
          "Mix": ("MIX", "ticks"), "Level": ("LEVEL", "ticks")}


def knob_scales(c):
    for name, (u, v) in G.KNOBS.items():
        label, kind = SCALES[name]
        scale_ticks(c, u, v, CREAM, kind)
        c.text((u, v + 42), label, 12.5, CREAM, path=FONT_ARCHIVO, track=1.2)


def weapon_labels(c):
    tx, ty = G.TOGGLE
    c.ring(tx, ty, 15.5, 0.9, CREAM, 200)
    for k, t in enumerate(("CLUB", "BLADE", "HAMMER")):
        c.text((tx + 28, ty - 21 + 21 * k), t, 9.5, CREAM, path=FONT_ARCHIVO, track=0.8, anchor="lm")
    c.text((tx, ty + 42), "WEAPON", 12.5, CREAM, track=1.2)


def plaque(c):
    u, v = G.PLAQUE
    c.rrect([u - 40, v - 26, u + 40, v + 20], 6, fill=PLUM)
    c.rrect([u - 37, v - 23, u + 37, v + 17], 4, outline=CREAM, w=0.6, alpha=210)
    c.text((u, v - 11), "GC-31", 13, CREAM, track=1.6)
    c.line([(u - 30, v + 1), (u + 30, v + 1)], w=0.5, fill=CREAM, alpha=150)
    c.text((u, v + 9), "CRATE-DUG FILTH", 5.6, CREAM, path=FONT_SEMI, track=0.9)


def bolt(c, cx, cy, s, fill=(255, 214, 40)):
    pts = [(0.15, -1.0), (-0.65, 0.12), (-0.05, 0.12), (-0.3, 1.0), (0.7, -0.22), (0.08, -0.22), (0.42, -1.0)]
    c.d.polygon(P([(cx + x * s, cy + y * s) for x, y in pts]), fill=fill + (255,), outline=INK + (255,))


def skull(c, cx, cy, s):
    """A cartoon skull, about 2.0 s wide: cranium, cheek bones, jaw with teeth, red eye sockets."""
    bone = (246, 240, 224)
    c.disc(cx, cy - 0.15 * s, 0.98 * s, INK)
    c.d.rounded_rectangle([(cx - 0.55 * s - 0.06 * s) * K, (cy + 0.55 * s) * K, (cx + 0.55 * s + 0.06 * s) * K, (cy + 1.14 * s + 0.06 * s) * K],
                          radius=0.2 * s * K, fill=INK + (255,))
    c.disc(cx, cy - 0.15 * s, 0.90 * s, bone)
    c.d.rounded_rectangle([(cx - 0.55 * s) * K, (cy + 0.5 * s) * K, (cx + 0.55 * s) * K, (cy + 1.1 * s) * K], radius=0.18 * s * K,
                          fill=bone + (255,))
    for sx in (-1, 1):                                                   # eye sockets, red pupils
        c.disc(cx + sx * 0.38 * s, cy - 0.05 * s, 0.30 * s, INK)
        c.disc(cx + sx * 0.38 * s, cy - 0.05 * s, 0.14 * s, (230, 40, 36))
    c.d.polygon(P([(cx, cy + 0.25 * s), (cx - 0.12 * s, cy + 0.50 * s), (cx + 0.12 * s, cy + 0.50 * s)]), fill=INK + (255,))
    for k in range(-2, 3):                                               # teeth
        c.line([(cx + k * 0.2 * s, cy + 0.74 * s), (cx + k * 0.2 * s, cy + 1.1 * s)], w=0.7, fill=INK)
    c.line([(cx - 0.5 * s, cy + 0.74 * s), (cx + 0.5 * s, cy + 0.74 * s)], w=0.7, fill=INK)
    c.d.arc([(cx - 0.9 * s) * K, (cy - 1.05 * s) * K, (cx + 0.9 * s) * K, (cy + 0.75 * s) * K], 200, 250, fill=(255, 255, 255, 200), width=int(0.9 * K))


def picture(c):
    x0, y0, x1, y1 = G.WINDOW
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c.rrect([x0, y0, x1, y1], 9, fill=(236, 70, 54))
    mask = Image.new("L", c.im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=9 * K, fill=255)
    lay = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for k in range(0, 36):                                               # the sunburst
        a0, a1 = 2 * math.pi * k / 36, 2 * math.pi * (k + 0.5) / 36
        R = 400
        ld.polygon([(cx * K, cy * K), ((cx + R * math.cos(a0)) * K, (cy + R * math.sin(a0)) * K),
                    ((cx + R * math.cos(a1)) * K, (cy + R * math.sin(a1)) * K)], fill=(150, 20, 20, 255))
    for yy in np.arange(y0 + 3, y1, 5.0):                                # a halftone on the right half
        for xx in np.arange(cx + 3 + (int((yy - y0) / 5) % 2) * 2.5, x1, 5.0):
            ld.ellipse([(xx - 0.8) * K, (yy - 0.8) * K, (xx + 0.8) * K, (yy + 0.8) * K], fill=(110, 10, 12, 140))
    lay.putalpha(ImageChops.multiply(lay.getchannel("A"), mask))
    c.im.alpha_composite(lay)
    c.refresh()
    skull(c, cx - 8, cy + 2, 22)
    bolt(c, x0 + 40, cy + 2, 18)
    bolt(c, x1 - 40, cy + 2, 18)
    # the hammer coming down on the skull
    hx, hy = cx + 40, cy - 16
    c.line([(hx + 6, hy - 4), (hx + 62, hy - 26)], w=5.0, fill=(204, 148, 84))
    c.line([(hx + 6, hy - 6), (hx + 62, hy - 28)], w=1.0, fill=(240, 196, 130), alpha=200)
    c.d.polygon(P([(hx - 6, hy - 18), (hx + 20, hy - 10), (hx + 14, hy + 8), (hx - 12, hy)]), fill=(70, 72, 80, 255), outline=INK + (255,))
    c.d.polygon(P([(hx - 6, hy - 18), (hx + 8, hy - 13), (hx - 4, hy - 4), (hx - 12, hy)]), fill=(120, 122, 132, 255))
    for ang in range(0, 360, 60):                                        # the impact star
        a = math.radians(ang + 10)
        c.line([(hx - 12, hy + 2), (hx - 12 + 9 * math.cos(a), hy + 2 + 9 * math.sin(a))], w=1.4, fill=(255, 214, 40))
    c.rrect([x0, y0, x1, y1], 9, outline=PLUM, w=2.6)
    c.rrect([x0 - 3.5, y0 - 3.5, x1 + 3.5, y1 + 3.5], 12, outline=CREAM, w=0.7, alpha=200)


def footswitch_marks(c):
    u, v = G.FS
    c.ring(u, v, 40, 0.9, CREAM, 200)
    lu, lv = G.LED
    c.disc(lu, lv, G.LED_R + 2.6, (24, 10, 12), 255)
    c.ring(lu, lv, G.LED_R + 2.6, 0.7, CREAM, 230)
    c.text((lu - 30, lv), "BYPASS", 9.5, CREAM, track=1.4, anchor="rm", path=FONT_ARCHIVO)
    c.text((lu + 30, lv), "CRUSH", 9.5, CREAM, track=1.4, anchor="lm", path=FONT_ARCHIVO)
    c.text((u - 52, v), "ENGAGE", 11, CREAM, track=1.8, anchor="rm", path=FONT_ARCHIVO)
    c.text((u + 52, v), "TAP TO", 8, CREAM, track=1.4, anchor="lm", path=FONT_SEMI)
    c.text((u + 52, v + 10), "CRUSH", 8, CREAM, track=1.4, anchor="lm", path=FONT_SEMI)


def paint():
    c = Canvas(ground())
    picture(c)
    wordmark(c)
    knob_scales(c)
    weapon_labels(c)
    plaque(c)
    footswitch_marks(c)
    pinstripe(c)
    c.rrect([108, 15, G.FW - 108, 24], 0, fill=PINK)       # the stripe stops for the mark
    banner(c)
    return c.im.convert("RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
