"""bent_spec.py - Skullcrushz's BENT page: the distortion board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Skullcrushz's board).

The board: U1 the input op-amp, the clipping diodes, U2 the hex inverter that is the "weapon" selector, U3 the gate's
analog switch, a coupling cap, the 9 V battery. The bends:
  RECTIFY   two diodes bodged across the clipper               -> a full-wave rectifier: octave-up, clanking fuzz
  CHATTER   the gate comparator's hysteresis cut               -> the gate flutters and stutters open and shut
  BLOCK     the coupling cap swapped for a big electrolytic    -> blocking distortion: loud hits bias the stage and choke it
  CAW       a bodge wire from the output back to the input     -> it howls (a crow with a mouthful of feedback)
  FINGER    brass body contacts on the input                   -> hum and hiss that wander under your fingertip
  MUD       a cap bodged across the Body shelf                 -> the low shelf drops and swells: boom
  RAILS     the supply switched: 15 V (stock) / 9 V / 4 V      -> the clip level sags, the sound thins and spits
  BEND      the toggle that switches all of it in (down = the stock pedal)
Oxblood solder mask, a crow skull in the copper, REV GC-31.

Q-Links in COLUMNS (the house direction): left column (bank 1) Rectify, Chatter, Block, Caw; right column (bank 2)
Finger, Mud, Rails, BEND. The two-column layout is registered here at import (the Lost Hertz way), so bent_board.py
stays identical to MoodRing's master. The oxblood mask and the crow skull are registered here too.
"""

import bent_board as bb

# ---- Skullcrushz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("oxblood", dict(sub=(30, 6, 8), pour=(84, 14, 18), hi=(104, 22, 26), hi2=(134, 40, 42),
                                    hatch=(128, 36, 38), panel=(20, 5, 6), line=(226, 204, 198),
                                    dim=(200, 176, 170), edge=(18, 4, 5), bevel=(120, 42, 44)))

_mascot_mask = bb.mascot_mask


def _crow_skull_mask(kind, x, y, s=1.0):
    """A crow's skull in profile: round braincase, long hooked beak, an empty eye socket and a nostril slit."""
    if kind != "crowskull":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    ell(80, 84, 66, 60)                                                          # braincase
    poly([(96, 40), (160, 52), (236, 92), (240, 108), (228, 112), (170, 104), (100, 118)])   # upper beak, hooked tip
    poly([(110, 112), (170, 112), (214, 122), (170, 128), (112, 132)])           # lower mandible
    poly([(40, 120), (80, 150), (112, 132), (96, 116)])                          # cheek / jaw joint
    ell(86, 72, 17, 18, 0)                                                       # eye socket
    ell(150, 66, 15, 5, 0)                                                       # nostril
    ell(40, 70, 8, 10, 0)                                                        # ear hole
    extras.append((bb.bezier(T(20, 96), T(30, 140), T(80, 156), T(116, 138), 20), 1.8))     # gold rims
    extras.append((bb.bezier(T(100, 40), T(170, 50), T(230, 84), T(240, 108), 20), 1.8))
    return m, extras, dots


bb.mascot_mask = _crow_skull_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    """row 0 = the left column (spec "top"), row 1 = the right column (spec "bottom"); col = place, top to bottom."""
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    """One tall rectangle per Q-Link bank (each column of four panels)."""
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14             # left column: gold pads at x = 332, 14 px under each panel
RPAD = -14                        # right column: gold pads at x = 948, 14 px over each panel


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U1 = (470, 112)          # input op-amp
U2 = (790, 112)          # weapon selector (hex inverter)
U3 = (790, 214)          # the gate's analog switch
DIODES = (610, 214)      # the clipper's diodes (and the rectify bodge)
C3 = (440, 440)          # coupling cap
BATT = (580, 456)        # 9 V battery
CONTACTS = ((868, 330), (916, 330))   # body contacts (FINGER)
MUD_BOX = (846, 400)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U1[0], U1[1], 8, 112, 58, ["TL072", "IN"], print_size=14)
    bb.silk_text(d, (U1[0] - 90, U1[1] + 20), "U1", 14)
    bb.dip(d, U2[0], U2[1], 8, 112, 58, ["4049", "WEAPON"], print_size=14)
    bb.silk_text(d, (U2[0] - 90, U2[1] + 20), "U2", 14)
    bb.dip(d, U3[0], U3[1], 8, 112, 58, ["4066", "GATE"], print_size=14)
    bb.silk_text(d, (U3[0] - 90, U3[1] + 20), "U3", 14)
    bb.glass_diode(d, DIODES[0], DIODES[1] - 12, (200, 96, 70), (30, 30, 30))
    bb.glass_diode(d, DIODES[0], DIODES[1] + 12, (200, 96, 70), (30, 30, 30))
    bb.silk_rect(d, (DIODES[0] - 30, DIODES[1] - 28, DIODES[0] + 30, DIODES[1] + 28), r=4)
    bb.silk_text(d, (DIODES[0] + 36, DIODES[1] - 8), "D1 D2", 12)
    bb.electrolytic(d, C3[0], C3[1], 20, "C3 1u")
    bb.battery_9v(d, BATT[0], BATT[1], 150, 84)
    bb.silk_text(d, (BATT[0] + 40, BATT[1] - 22), "BT1  9V", 14, bold=True)
    for c in CONTACTS:
        bb.body_contact(d, c[0], c[1])
    bb.film_box(d, MUD_BOX[0], MUD_BOX[1], 34, 18, "47n")
    bb.silk_text(d, (MUD_BOX[0] - 4, MUD_BOX[1] + 22), "C7", 12)
    bb.resistor(d, 600, 680, 400)
    bb.silk_text(d, (620, 376), "R9", 13)
    bb.ceramic(d, 700, 320, 10, "100p")
    bb.resistor(d, 380, 450, 300)


SPEC = dict(
    mask="oxblood",
    title="SKULLCRUSHZ",
    rev="REV GC-31",
    mascot=("crowskull", 585, 262, 1.0),
    seed=31,
    top=[
        dict(kind="knob", param="Rectify", name="Rectify", pad_dx=LPAD, to=(DIODES[0] - 20, DIODES[1] + 12),
             path=bb.route_hv(lpad(0), (DIODES[0] - 20, DIODES[1] + 12))),
        dict(kind="knob", param="Chatter", name="Chatter", pad_dx=LPAD, to=(U3[0] - 60, U3[1] + 40),
             path=bb.route_hv(lpad(1), (U3[0] - 60, U3[1] + 40))),
        dict(kind="knob", param="Block", name="Block", pad_dx=LPAD, to=(C3[0] + 22, C3[1]),
             path=bb.route_hv(lpad(2), (C3[0] + 22, C3[1]))),
        dict(kind="knob", param="Caw", name="Caw", pad_dx=LPAD, to=(BATT[0] + 140, BATT[1] + 70),
             path=bb.route_hv(lpad(3), (BATT[0] + 140, BATT[1] + 70))),
    ],
    bottom=[
        dict(kind="knob", param="Finger", name="Finger", pad_dx=RPAD, to=(CONTACTS[1][0], CONTACTS[1][1] - 12),
             path=bb.route_hv(rpad(0), (CONTACTS[1][0], CONTACTS[1][1] - 12))),
        dict(kind="knob", param="Mud", name="Mud", pad_dx=RPAD, to=(MUD_BOX[0] + 34, MUD_BOX[1] + 9),
             path=bb.route_hv(rpad(1), (MUD_BOX[0] + 34, MUD_BOX[1] + 9))),
        dict(kind="seg", param="Rails", name="Rails", options=["15V", "9V", "4V"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U1[0] + 64, U1[1]), (U2[0] - 64, U2[1])],                              # op-amp -> weapon
        [(U2[0], U2[1] + 36), (U2[0], U3[1] - 36)],                              # weapon -> gate
        [(DIODES[0] + 30, DIODES[1]), (U3[0] - 64, U3[1])],                      # clip -> gate
        [(U1[0], U1[1] + 36), (U1[0], 300), (DIODES[0] - 30, DIODES[1])],        # op-amp -> clip
        [(BATT[0] + 70, BATT[1]), (BATT[0] + 70, 380), (U1[0], 380)],          # supply
    ],
    parts=parts,
    tape=[(520, 330, 70, 20, -8, 41)],
    wires=[
        ((DIODES[0] - 12, DIODES[1] - 14), (DIODES[0] + 4, DIODES[1] - 60), (DIODES[0] + 40, DIODES[1] - 60),
         (DIODES[0] + 22, DIODES[1] + 14), (240, 200, 40)),                                 # RECTIFY bodge
        ((U3[0] + 66, U3[1] + 10), (U3[0] + 100, U3[1] + 80), (U1[0] - 140, 70), (U1[0] - 70, U1[1] - 10),
         (60, 160, 236)),                                                                   # CAW: out -> in
    ],
    leads=[((C3[0] + 22, C3[1]), (360, 400), -60, 120, (220, 40, 40), 50)],                 # BLOCK
    glue=[(DIODES[0] + 22, DIODES[1] + 14, 18, 12)],
    kapton=[(MUD_BOX[0] + 18, MUD_BOX[1] - 24, 40, 14, 8, 21)],
    sticker=(1190, 396),
    notes=[
        (404, 168, "flip the sign", 19, -3),
        (600, 160, "nobody gates me", 19, 3),
        (400, 480, "choke it", 19, -4),
        (370, 360, "caw!", 20, 5),
        (860, 290, "lick here", 19, -3),
        (880, 440, "boom", 19, 4),
        (752, 480, "kill the juice", 19, -3),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(560, 160, 10)],
    stars=[(360, 250), (944, 500)],
    tag=(770, 410),
    legend=(360, 560),
)

PRODUCT = "Skullcrushz"
TABS = ["SKULL", "BENT"]
DEMO = {"Rectify": (0.4, "40 %"), "Chatter": (0.25, "25 %"), "Block": (0.0, "Off"), "Caw": (0.35, "35 %"),
        "Finger": (0.5, "50 %"), "Mud": (0.15, "15 %"), "Rails": (1, ""), "Bend": (1, "")}
