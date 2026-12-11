"""Night Hop: everything that moves along a lane.

vehicles()  -> {kind: [(spr_right, spr_left), ...]}      cars, vans, trucks, buses ...
trains()    -> {"train_front": (r, l), "train_mid": (r, l), "freight": [(r, l), ...],
                "tram_front": (r, l), "tram_mid": (r, l)}
floaters()  -> {"log": {n: Spr}, "pad": [(up, low, under), ...], "boat": {n: [(r, l), ...]},
                "crate": [Spr, ...], "barge": {n: [(r, l), ...]}}

All made once and kept in CACHE. Drawn facing RIGHT, seen from above with a
slight slant: we look at the roof and a thin strip of the near (lower) side.
The moon is top-left, so the top edges catch a little light.
ANCHOR of every sprite = top-left of its BODY box (length x height).
"""
import math
import random

import pygame

from nh_const import (CACHE, CELL, VEH_SIZE, TRAIN_CAR, TRAM_CAR, TRAIN_H, TRAM_H,
                      Pen, shade, mix, finish, finish_pair)

WHITE = (255, 255, 255)
GLASS = (26, 38, 66)
GLASS_LO = (18, 26, 46)
GLASS_HI = (52, 74, 116)
SKY = (132, 166, 214)
TYRE = (22, 22, 28)
HUB = (128, 132, 144)
HEAD = (255, 248, 214)
TAIL = (228, 34, 50)
STEEL = (150, 156, 168)
DARK = (44, 46, 56)

WATER_SHADOW = (2, 4, 90, 3)
RIM = (190, 222, 255, 70)


def lift(c, t):
    """A colour a bit closer to white (moonlit edge)."""
    return mix(c, WHITE, t)


# ----------------------------------------------------------------------
# shapes
# ----------------------------------------------------------------------
def _se(c, n):
    return math.copysign(abs(c) ** (2.0 / n), c)


def pill(x0, y0, x1, y1, brx, frx, bn=2.0, fn=2.0, steps=14):
    """Outline of a long shape: back end (left) rounded with x-radius brx, front
    end (right) with x-radius frx; n = superellipse power (1 = pointed, 2 = round,
    4+ = boxy)."""
    cy, hh = (y0 + y1) / 2.0, (y1 - y0) / 2.0
    pts = []
    for i in range(steps + 1):
        t = -math.pi / 2 + math.pi * i / steps
        pts.append((x1 - frx + frx * _se(math.cos(t), fn), cy + hh * _se(math.sin(t), fn)))
    for i in range(steps + 1):
        t = math.pi / 2 + math.pi * i / steps
        pts.append((x0 + brx + brx * _se(math.cos(t), bn), cy + hh * _se(math.sin(t), bn)))
    return pts


def moved(pts, dx, dy):
    return [(x + dx, y + dy) for x, y in pts]


def extrude(p, col, pts, depth, step=0.5):
    """Draw the shape and copies of it pushed down: the visible near side."""
    k = 0.0
    while k <= depth:
        p.poly(col, moved(pts, 0, k))
        k += step


def wheel(p, x, y, w, h, arch=None):
    if arch:
        p.ell(arch, x - 1.2, y - 2.5, w + 2.4, h + 4)
    p.rect(TYRE, x, y, w, h, r=min(3, h / 2))
    p.rect(HUB, x + w * 0.3, y + h - 3.2, w * 0.4, 1.6, r=1)


def lamps(p, L, ys, front=True, back=True, w=3.2, hh=4.6):
    for y in ys:
        if front:
            p.rect(shade(HEAD, 0.55), L - w - 0.8, y - hh / 2 - 0.5, w + 0.8, hh + 1, r=1.5)
            p.rect(HEAD, L - w - 0.3, y - hh / 2, w, hh, r=1.5)
        if back:
            p.rect(shade(TAIL, 0.5), 0, y - hh / 2 - 0.5, w + 0.6, hh + 1, r=1.5)
            p.rect(TAIL, 0.3, y - hh / 2, w, hh, r=1.5)


def road_lights(L, h, ys, head=True, tail=True):
    """beam + tail lights, head/tail bulbs as emits."""
    lights, emits = [], []
    if head:
        lights.append(("beam_r", L, h / 2.0))
        emits += [("head", L - 1.8, y) for y in ys]
    if tail:
        lights.append(("tail", 0, h / 2.0))
        emits += [("tailbulb", 1.8, y) for y in ys]
    return lights, emits


def glass_box(p, x0, y0, x1, y1, roof, rx0, rx1, inset=1.8, r=5, pillars=()):
    """Car greenhouse seen from above: wide windscreen at the front (right),
    smaller rear window, thin side windows, roof panel on top."""
    mid = (y0 + y1) / 2.0
    pts = [(x0, y0 + 2.6), (x0 + 2, y0 + 0.9), (rx0, y0 + 0.2), (rx1, y0),
           (x1 - 2.2, y0 - 0.6), (x1 - 0.4, y0 + 1.6), (x1 + 0.6, mid),
           (x1 - 0.4, y1 - 1.6), (x1 - 2.2, y1 + 0.6), (rx1, y1), (rx0, y1 - 0.2),
           (x0 + 2, y1 - 0.9), (x0, y1 - 2.6), (x0 - 0.5, mid)]
    p.poly(shade(roof, 0.45), moved(pts, 0, 0.6))
    p.poly(GLASS, pts)
    # sky in the windscreen (front = right)
    p.poly(GLASS_HI, [(rx1 + 1.2, y0 + 1.6), (rx1 + 3.4, y0 + 1.2), (x1 - 2.0, y0 + 3.6), (x1 - 3.2, y0 + 5.6)])
    p.line(SKY, (rx1 + 1.8, y0 + 1.8), (rx1 + 3.4, y0 + 2.2), 0.9)
    p.rect(roof, rx0, y0 + inset, rx1 - rx0, y1 - y0 - inset * 2, r=max(1, r - 2))
    for x in pillars:
        p.rect(roof, x - 0.7, y0 + 0.2, 1.4, y1 - y0 - 0.4, r=0)
    # moon on the roof edge
    p.rect(lift(roof, 0.4), rx0 + 1.2, y0 + inset + 0.5, rx1 - rx0 - 2.4, 1.1, r=1)
    p.rect(shade(roof, 0.85), rx0 + 1.2, y1 - inset - 1.5, rx1 - rx0 - 2.4, 1.0, r=1)


# ----------------------------------------------------------------------
# road vehicles
# ----------------------------------------------------------------------
CAR_PAINTS = [(226, 54, 70), (52, 136, 236), (248, 190, 44), (148, 88, 226),
              (34, 186, 158), (234, 236, 242), (250, 122, 40), (70, 84, 108)]
CAR_SHAPES = ["sedan", "hatch", "estate", "coupe", "sedan", "hatch", "estate", "coupe"]


def car_shell(p, L, h, paint, band=8, r=8, wf=(0.13, 0.66), ww=11, wh=None):
    """Lower side band, wheels, upper body. Returns y of the body's lower edge."""
    top = h - band
    wh = wh or band - 1.5
    p.rect(shade(paint, 0.48), 0, 2, L, h - 3, r=r)
    for f in wf:
        wheel(p, L * f, h - wh, ww, wh, arch=shade(paint, 0.26))
    p.rect(shade(paint, 0.62), 1, top - 1, L - 2, 3, r=2)          # sill shadow
    p.rect(paint, 0, 1, L, top - 1, r=r)
    p.rect(shade(paint, 0.88), 2, top - 4.5, L - 4, 3.2, r=2)      # lower shoulder
    p.rect(lift(paint, 0.4), r * 0.7, 1.4, L - r * 1.6, 1.6, r=1)  # moonlit top edge
    return top


def make_car(kind, paint, shape, extra=()):
    L, h = VEH_SIZE[kind]
    p = Pen(L, h)
    top = car_shell(p, L, h, paint)
    yc0, yc1 = 4.2, top - 3.4
    roofc = lift(paint, 0.12) if "white_roof" not in extra else (238, 240, 246)
    if shape == "sedan":
        gx0, gx1, rx0, rx1 = 0.25, 0.74, 0.33, 0.58
    elif shape == "hatch":
        gx0, gx1, rx0, rx1 = 0.08, 0.71, 0.14, 0.53
    elif shape == "estate":
        gx0, gx1, rx0, rx1 = 0.07, 0.73, 0.11, 0.57
    else:  # coupe
        gx0, gx1, rx0, rx1 = 0.29, 0.72, 0.39, 0.57
    gx0, gx1, rx0, rx1 = gx0 * L, gx1 * L, rx0 * L, rx1 * L
    # hood creases + trunk seam
    p.line(shade(paint, 0.84), (gx1 + 3, yc0 + 3), (L - 5, yc0 + 4.5), 0.8)
    p.line(shade(paint, 0.84), (gx1 + 3, yc1 - 3), (L - 5, yc1 - 4.5), 0.8)
    if gx0 > 8:
        p.line(shade(paint, 0.7), (gx0 - 3.5, yc0 + 1), (gx0 - 3.5, yc1 - 1), 0.8)
    if "stripes" in extra:
        for dy in (-3.2, 1.2):
            cy = (yc0 + yc1) / 2 + dy
            p.rect((246, 246, 250), 2, cy, L - 4, 2.0, r=1)
    if "livery" in extra:                           # blue band + orange hood chevrons
        p.rect((30, 70, 190), 1, top + 0.4, L - 2, 3.6, r=1)
        p.rect((250, 130, 30), 1, top + 4.0, L - 2, 1.4, r=0)
        for k in range(3):
            x = gx1 + 2 + k * 3.4
            p.poly((30, 70, 190), [(x, yc0 + 1), (x + 2, yc0 + 1), (x + 5.6, (yc0 + yc1) / 2),
                                   (x + 2, yc1 - 1), (x, yc1 - 1), (x + 3.6, (yc0 + yc1) / 2)])
    if kind == "taxi":                              # checker band on the side
        for k in range(int((L - 6) // 3)):
            if k % 2 == 0:
                p.rect((28, 28, 32), 3 + k * 3, top + 1.0, 3, 1.6, r=0)
            else:
                p.rect((28, 28, 32), 3 + k * 3, top + 2.6, 3, 1.6, r=0)
    glass_box(p, gx0, yc0, gx1, yc1, roofc, rx0, rx1)
    if "stripes" in extra:
        for dy in (-3.2, 1.2):
            cy = (yc0 + yc1) / 2 + dy
            p.rect((246, 246, 250), rx0, cy, rx1 - rx0, 2.0, r=1)
    if "rack" in extra:                             # roof rails + cross bars
        for y in (yc0 + 2.6, yc1 - 3.6):
            p.rect((40, 42, 50), rx0 - 1, y, rx1 - rx0 + 2, 1.2, r=1)
        for x in (rx0 + 3, rx1 - 4):
            p.rect((60, 62, 72), x, yc0 + 2.6, 1.3, yc1 - yc0 - 5, r=0)
    if "box" in extra:                              # roof box
        p.rect((30, 32, 40), rx0 + 1, yc0 + 3.5, rx1 - rx0 - 2, yc1 - yc0 - 7, r=4)
        p.rect((62, 66, 80), rx0 + 2.5, yc0 + 4.5, rx1 - rx0 - 6, 2, r=1)
    if "sunroof" in extra:
        p.rect(GLASS, rx0 + 3, yc0 + 5, rx1 - rx0 - 6, yc1 - yc0 - 10, r=2)
        p.line(SKY, (rx0 + 5, yc0 + 6.2), (rx0 + 8, yc0 + 6.2), 0.8)
    # mirrors
    mx = gx1 - 4
    p.rect(shade(paint, 0.7), mx, 0, 3.2, 3.2, r=1)
    p.rect(shade(paint, 0.7), mx, top - 2.5, 3.2, 3.2, r=1)
    # door seams + handles on the near side
    dx = (rx0 + rx1) / 2
    p.line(shade(paint, 0.3), (dx, top + 0.5), (dx, h - 3), 0.8)
    p.line(shade(paint, 0.3), (gx1 - 1, top + 0.5), (gx1 - 1, h - 3.5), 0.8)
    for x in (dx - 6, gx1 - 7):
        p.rect(lift(paint, 0.2), x, top + 1.6, 3, 1, r=0)
    ys = (yc0 + 1.2, yc1 - 1.2)
    p.rect(shade(paint, 0.55), L - 1.6, ys[0] + 3, 1.4, ys[1] - ys[0] - 6, r=1)   # grille
    lamps(p, L, ys)
    lights, emits = road_lights(L, h, ys)
    flash = []
    cx, cy = (rx0 + rx1) / 2, (yc0 + yc1) / 2
    if kind == "taxi":
        p.rect((40, 34, 20), cx - 3.6, cy - 5.6, 7.2, 11.2, r=2)
        p.rect((255, 212, 90), cx - 2.8, cy - 4.8, 5.6, 9.6, r=2)
        p.rect((255, 240, 170), cx - 1.6, cy - 3.6, 1.6, 7.2, r=1)
        emits.append(("e_amber", cx, cy))
    if kind == "police":
        bx = cx + 1
        p.rect((30, 30, 38), bx - 3.2, yc0 + 1.2, 6.4, yc1 - yc0 - 2.4, r=2)
        mid = (yc0 + yc1) / 2
        p.rect((236, 42, 54), bx - 2.4, yc0 + 2, 4.8, mid - yc0 - 2.6, r=1.5)
        p.rect((44, 96, 246), bx - 2.4, mid + 0.6, 4.8, yc1 - mid - 2.6, r=1.5)
        p.rect((255, 170, 170), bx - 1.4, yc0 + 3, 1.2, 3, r=0)
        p.rect((170, 200, 255), bx - 1.4, mid + 1.6, 1.2, 3, r=0)
        flash = [(bx, (yc0 + mid) / 2 + 0.5), (bx, (mid + yc1) / 2 - 0.5)]
    return finish_pair(p, 0, 0, lights, emits, flash)


def cars():
    out = []
    extras = [(), ("rack",), ("sunroof",), ("stripes",), ("white_roof",), ("box",), ("rack",), ()]
    for i, paint in enumerate(CAR_PAINTS):
        out.append(make_car("car", paint, CAR_SHAPES[i], extras[i]))
    return out


def taxis():
    out = []
    for paint, ex in (((250, 200, 40), ()), ((50, 54, 64), ("sunroof",))):
        out.append(make_car("taxi", paint, "sedan" if not ex else "hatch", ex))
    return out


# --- vans --------------------------------------------------------------
VANS = [
    {"paint": (236, 238, 242), "stripe": (250, 120, 30), "roof": "ladder"},
    {"paint": (40, 88, 170), "stripe": (250, 206, 60), "roof": "ribs"},
    {"paint": (56, 150, 90), "stripe": (246, 238, 214), "roof": "rack"},
    {"paint": (214, 60, 58), "stripe": (246, 246, 250), "roof": "ribs"},
]


def make_van(spec):
    L, h = VEH_SIZE["van"]
    paint = spec["paint"]
    p = Pen(L, h)
    top = car_shell(p, L, h, paint, band=10, r=6, wf=(0.12, 0.72), ww=12)
    y0, y1 = 3.5, top - 3.5
    # cargo roof (back) and cab
    cab0 = L - 17
    p.rect(lift(paint, 0.1), 2.5, y0, cab0 - 3, y1 - y0, r=3)
    p.rect(GLASS, cab0, y0 + 0.5, 9.5, y1 - y0 - 1, r=4)
    p.rect(lift(paint, 0.12), cab0 - 1, y0 + 2.2, 5, y1 - y0 - 4.4, r=2)
    p.line(SKY, (cab0 + 5, y0 + 2.2), (cab0 + 8.4, y0 + 4), 1.1)
    p.line(shade(paint, 0.8), (cab0 + 10.5, y0 + 3), (L - 3, y0 + 4.2), 0.8)
    p.line(shade(paint, 0.8), (cab0 + 10.5, y1 - 3), (L - 3, y1 - 4.2), 0.8)
    if spec["roof"] == "ribs":
        for i in range(1, 8):
            x = 3 + (cab0 - 6) * i / 8.0
            p.line(shade(paint, 0.84), (x, y0 + 1.5), (x, y1 - 1.5), 0.9)
            p.line(lift(paint, 0.3), (x + 1, y0 + 1.5), (x + 1, y1 - 1.5), 0.6)
        p.rect((60, 64, 74), 12, (y0 + y1) / 2 - 3, 6, 6, r=1)      # roof vent
        p.rect((96, 100, 112), 13, (y0 + y1) / 2 - 2, 4, 2, r=0)
    elif spec["roof"] == "ladder":
        for y in (y0 + 3, y1 - 4.5):
            p.rect((54, 58, 68), 4, y, cab0 - 9, 1.5, r=0)
        lx0, ly0 = 6, y0 + 6.2
        p.rect((180, 184, 192), lx0, ly0, cab0 - 14, 1.4, r=0)
        p.rect((180, 184, 192), lx0, y1 - 7.6, cab0 - 14, 1.4, r=0)
        for i in range(10):
            x = lx0 + 1 + i * (cab0 - 16) / 9.0
            p.rect((160, 164, 172), x, ly0, 1.2, y1 - 6.2 - ly0, r=0)
    else:                                           # rack with a crate on it
        for y in (y0 + 2.5, y1 - 4):
            p.rect((44, 46, 56), 4, y, cab0 - 9, 1.5, r=0)
        for i in range(4):
            x = 6 + i * (cab0 - 14) / 3.0
            p.rect((64, 66, 76), x, y0 + 2.5, 1.4, y1 - y0 - 5, r=0)
        p.rect((160, 112, 62), 13, y0 + 5, 14, y1 - y0 - 10, r=1)
        p.rect((196, 146, 86), 14, y0 + 6, 12, 2, r=0)
        p.line((120, 80, 44), (20, y0 + 5), (20, y1 - 5), 0.8)
    # side band: logo stripe + door seams
    p.rect(spec["stripe"], 3, top + 1.2, cab0 - 6, 2.2, r=1)
    p.line(shade(paint, 0.28), (cab0 - 14, top + 0.5), (cab0 - 14, h - 3), 0.8)
    p.line(shade(paint, 0.28), (cab0 - 1, top + 0.5), (cab0 - 1, h - 3), 0.8)
    p.line(shade(paint, 0.28), (2.6, top + 0.5), (2.6, h - 3), 0.8)
    p.rect(GLASS, cab0 + 1, top + 0.8, 7, 3.2, r=1)                   # cab side window
    p.rect(shade(paint, 0.7), cab0 + 4, 0, 3.4, 3.4, r=1)
    p.rect(shade(paint, 0.7), cab0 + 4, top - 2.6, 3.4, 3.4, r=1)
    ys = (y0 + 1.5, y1 - 1.5)
    lamps(p, L, ys)
    lights, emits = road_lights(L, h, ys)
    return finish_pair(p, 0, 0, lights, emits)


# --- trucks ------------------------------------------------------------
TRUCKS = [
    {"cab": (214, 52, 52), "load": "box", "box": (232, 234, 240), "stripe": (214, 52, 52)},
    {"cab": (40, 104, 200), "load": "reefer", "box": (186, 224, 246), "stripe": (40, 104, 200)},
    {"cab": (250, 176, 40), "load": "flat", "box": (90, 72, 60), "stripe": (60, 60, 60)},
    {"cab": (60, 150, 92), "load": "tank", "box": (196, 202, 212), "stripe": (60, 150, 92)},
    {"cab": (236, 236, 242), "load": "container", "box": (36, 120, 170), "stripe": (36, 120, 170)},
]


def make_truck(spec):
    L, h = VEH_SIZE["truck"]
    p = Pen(L, h)
    band = 10
    top = h - band
    cabL = 26
    bx1 = L - cabL - 3                      # end of the load area
    cab, box = spec["cab"], spec["box"]
    # chassis band under everything
    p.rect((40, 40, 48), 2, top - 2, L - 4, band + 1, r=3)
    # load
    load = spec["load"]
    if load == "tank":
        p.rect(shade(box, 0.55), 1, 2, bx1 - 1, h - 4, r=12)
        p.rect(box, 1, 1.5, bx1 - 1, top - 2, r=12)
        p.rect(lift(box, 0.55), 6, 6, bx1 - 12, 3, r=2)
        p.rect(shade(box, 0.82), 6, top - 9, bx1 - 12, 3.5, r=2)
        p.rect((120, 124, 134), 8, (1.5 + top) / 2 - 2.5, bx1 - 16, 5, r=1)   # walkway
        for i in range(10):
            x = 9 + i * (bx1 - 18) / 9.0
            p.line((88, 92, 102), (x, (1.5 + top) / 2 - 2.5), (x, (1.5 + top) / 2 + 2.5), 0.7)
        for x in (18, bx1 / 2, bx1 - 18):
            p.circ((88, 92, 102), x, (1.5 + top) / 2, 3.6)
            p.circ((176, 180, 190), x, (1.5 + top) / 2, 2.4)
        p.rect(spec["stripe"], 8, top + 0.2, bx1 - 16, 2.4, r=1)
    elif load == "flat":
        p.rect((70, 56, 46), 1, 2, bx1 - 1, h - 4, r=3)
        p.rect((132, 98, 66), 1, 1.5, bx1 - 1, top - 2, r=3)
        for i in range(1, 9):
            x = 1 + (bx1 - 1) * i / 9.0
            p.line((104, 76, 50), (x, 2), (x, top - 1), 0.7)
        # pallets of bricks + sacks
        cols = [(184, 84, 60), (196, 98, 70), (170, 76, 54)]
        for k, x in enumerate((5, 30, 55)):
            p.rect((96, 70, 44), x - 1, 5, 23, top - 9, r=1)
            p.rect(cols[k % 3], x, 6, 21, top - 11, r=1)
            for j in range(1, 4):
                yy = 6 + (top - 11) * j / 4.0
                p.line(shade(cols[k % 3], 0.75), (x, yy), (x + 21, yy), 0.7)
            for j in range(1, 3):
                p.line(shade(cols[k % 3], 0.75), (x + 7 * j, 6), (x + 7 * j, top - 5), 0.6)
            p.rect(lift(cols[k % 3], 0.3), x + 1, 6.5, 19, 1.2, r=0)
            p.rect((250, 190, 40), x + 9.5, 4, 2, top - 7, r=0)          # strap
        p.rect((60, 60, 70), 1, top + 0.5, bx1 - 1, 2.6, r=1)
    else:
        p.rect(shade(box, 0.5), 1, 2, bx1 - 1, h - 4, r=4)
        p.rect(box, 1, 1.5, bx1 - 1, top - 2, r=4)
        p.rect(lift(box, 0.5), 3, 2.2, bx1 - 6, 1.6, r=1)
        if load == "container":
            for i in range(1, 28):
                x = 1 + (bx1 - 1) * i / 28.0
                p.line(shade(box, 0.78), (x, 4), (x, top - 3), 0.8)
            p.rect(shade(box, 0.5), 1, top + 0.4, bx1 - 1, 2.8, r=1)
            for i in range(1, 14):
                x = 1 + (bx1 - 1) * i / 14.0
                p.line(shade(box, 0.32), (x, top + 0.4), (x, h - 4), 0.7)
            p.rect((246, 246, 246), bx1 / 2 - 10, top + 1, 20, 1.4, r=0)
        else:
            for i in range(1, 9):
                x = 1 + (bx1 - 1) * i / 9.0
                p.line(shade(box, 0.86), (x, 3.5), (x, top - 3), 0.8)
            # side band: logo stripe
            p.rect(spec["stripe"], 3, top + 0.8, bx1 - 6, 3, r=1)
            p.rect(lift(spec["stripe"], 0.5), bx1 * 0.55, top + 0.8, 10, 3, r=1)
            if load == "reefer":                    # cooling unit at the front of the box
                p.rect((90, 96, 108), bx1 - 12, 6, 9, top - 12, r=2)
                p.circ((40, 44, 54), bx1 - 7.5, (top) / 2 - 3, 3)
                p.circ((40, 44, 54), bx1 - 7.5, (top) / 2 + 4, 3)
                p.circ((130, 136, 150), bx1 - 7.5, (top) / 2 - 3, 1.2)
                p.circ((130, 136, 150), bx1 - 7.5, (top) / 2 + 4, 1.2)
        # rear doors seam
        p.line(shade(box, 0.4), (3.5, top + 0.5), (3.5, h - 3.5), 0.8)
    # rear wheels (tandem)
    for x in (6, 19):
        wheel(p, x, top + 2, 10, band - 2, arch=(30, 30, 36))
    # cab
    cx0 = L - cabL
    p.rect(shade(cab, 0.48), cx0, 2.5, cabL, h - 4, r=7)
    wheel(p, L - 20, top + 2, 10, band - 2, arch=shade(cab, 0.25))
    p.rect(shade(cab, 0.62), cx0 + 1, top - 1, cabL - 2, 3, r=2)
    p.rect(cab, cx0, 1.5, cabL, top - 1.5, r=7)
    p.rect(lift(cab, 0.4), cx0 + 4, 2, cabL - 10, 1.6, r=1)
    p.rect(shade(cab, 0.86), cx0 + 2, top - 4.5, cabL - 4, 3, r=2)
    # windscreen + roof spoiler
    p.rect(GLASS, L - 10, 4.5, 6.5, top - 8, r=3)
    p.line(SKY, (L - 8.6, 6.8), (L - 5.2, 8.6), 1.1)
    p.rect(lift(cab, 0.15), cx0 + 3, 5, 12, top - 9, r=3)
    p.rect(shade(cab, 0.82), cx0 + 5, 7, 8, top - 13, r=2)
    for y in (8.5, top - 9.5):
        p.rect((40, 42, 50), cx0 + 6, y, 6, 1.2, r=0)     # roof beacons bar / horns
    p.rect(GLASS, L - 11, top + 0.6, 6, 3.4, r=1)          # side window
    p.line(shade(cab, 0.25), (L - 13, top + 0.5), (L - 13, h - 4), 0.8)
    # mirrors on arms
    for y, hy in ((0, 1.2), (top - 2.2, top - 1)):
        p.line((40, 40, 48), (L - 7, hy + 1), (L - 7, y + 1.4), 1)
        p.rect((40, 40, 48), L - 9, y, 3, 3, r=1)
    ys = (5.0, top - 5.0)
    lamps(p, L, ys, back=False)
    lamps(p, L, ys, front=False)
    lights, emits = road_lights(L, h, ys)
    return finish_pair(p, 0, 0, lights, emits)


# --- buses ---------------------------------------------------------------
BUSES = [
    {"paint": (232, 236, 242), "band": (30, 120, 214), "art": False},
    {"paint": (222, 60, 60), "band": (250, 210, 70), "art": True},
]


def make_bus(spec):
    L, h = VEH_SIZE["bus"]
    p = Pen(L, h)
    paint = spec["paint"]
    band = 14
    top = car_shell(p, L, h, paint, band=band, r=6, wf=(0.1, 0.62, 0.8), ww=12, wh=5.5)
    # window strip on the near side, panes every 18 px
    wy, wh = top + 0.8, 7.0
    p.rect(GLASS_LO, 6, wy - 0.4, L - 18, wh + 0.8, r=2)
    emits = []
    x = 8.0
    while x + 14 <= L - 14:
        p.rect(GLASS, x, wy, 14, wh, r=1.5)
        p.line(shade(SKY, 0.7), (x + 1.5, wy + 1), (x + 5, wy + 1), 0.8)
        emits.append(("e_win", x + 7, wy + wh / 2))
        x += 18
    p.rect(spec["band"], 2, h - 5.4, L - 4, 1.4, r=1)
    # roof
    y0, y1 = 3.5, top - 3.5
    p.rect(lift(paint, 0.1), 4, y0, L - 22, y1 - y0, r=4)
    if spec["art"]:
        ax = L * 0.48
        p.rect((50, 52, 62), ax - 5, 1, 10, top - 1, r=2)
        for i in range(6):
            p.line((90, 94, 106), (ax - 4 + i * 1.6, 2), (ax - 4 + i * 1.6, top - 1), 0.7)
        p.rect((50, 52, 62), ax - 5, top, 10, h - top - 3, r=1)
        for i in range(6):
            p.line((90, 94, 106), (ax - 4 + i * 1.6, top), (ax - 4 + i * 1.6, h - 3), 0.7)
    # roof units
    for ux in (12, L * 0.62):
        p.rect((150, 156, 168), ux, y0 + 3, 22, y1 - y0 - 6, r=3)
        p.rect((186, 192, 204), ux + 1, y0 + 3.6, 20, 1.6, r=1)
        for i in range(4):
            p.circ((96, 100, 112), ux + 3.5 + i * 5, (y0 + y1) / 2 + 0.5, 1.6)
    for hx in (44, L * 0.36 + (12 if spec["art"] else 0), L * 0.79):
        p.rect((60, 66, 80), hx, (y0 + y1) / 2 - 3, 7, 6, r=1)
        p.rect((100, 110, 130), hx + 1, (y0 + y1) / 2 - 2, 5, 1.4, r=0)
    # roof stripe + front screen
    p.rect(spec["band"], 4, y0 + 1, L - 26, 1.4, r=1)
    p.rect(GLASS, L - 14, 3, 10.5, top - 6, r=4)
    p.line(SKY, (L - 10, 5.4), (L - 6, 7.4), 1.1)
    p.rect(lift(paint, 0.1), L - 16, 5, 3.5, top - 10, r=1)
    p.rect((255, 176, 60), L - 15.2, 8, 1.6, top - 16, r=0)           # route sign edge
    p.rect(GLASS, L - 13, wy, 9, wh, r=1.5)                            # door glass
    p.line(shade(paint, 0.28), (L * 0.55, top + 0.5), (L * 0.55, h - 3), 0.8)
    for y in (0, top - 2.6):
        p.rect((40, 40, 48), L - 6, y, 3.4, 3.4, r=1)
    ys = (5.5, top - 5.5)
    lamps(p, L, ys)
    lights, em = road_lights(L, h, ys)
    return finish_pair(p, 0, 0, lights, em + emits)


# --- two-wheelers + forklift -------------------------------------------
SCOOTERS = [
    {"paint": (226, 54, 70), "jacket": (40, 44, 60), "helmet": (240, 240, 246), "box": None},
    {"paint": (110, 210, 196), "jacket": (180, 110, 70), "helmet": (250, 200, 60), "box": None},
    {"paint": (40, 42, 50), "jacket": (52, 180, 120), "helmet": (52, 180, 120), "box": (60, 190, 130)},
    {"paint": (250, 150, 40), "jacket": (70, 80, 160), "helmet": (30, 30, 36), "box": (240, 90, 60)},
]


def make_scooter(spec):
    L, h = VEH_SIZE["scooter"]
    p = Pen(L, h)
    cy = h / 2.0
    paint = spec["paint"]
    p.rect(TYRE, 0.5, cy - 1.6, 7, 3.2, r=1.5)                     # wheels
    p.rect(TYRE, L - 7, cy - 1.6, 6.5, 3.2, r=1.5)
    p.ell(shade(paint, 0.5), 3, cy - 4.4, 22, 9.6)                # body
    p.ell(paint, 3, cy - 4.8, 22, 8.6)
    p.ell(lift(paint, 0.45), 8, cy - 4.1, 12, 2)
    p.poly(paint, [(L - 9, cy - 4.4), (L - 4, cy - 2.6), (L - 4, cy + 2.6), (L - 9, cy + 4.4)])
    p.rect(DARK, L - 7.4, cy - 5.8, 1.6, 11.6, r=1)               # handlebar
    p.rect((30, 30, 34), L - 7.8, cy - 6.6, 2.2, 2.2, r=1)
    p.rect((30, 30, 34), L - 7.8, cy + 4.4, 2.2, 2.2, r=1)
    if spec["box"]:
        p.rect(shade(spec["box"], 0.6), 0, cy - 5.6, 9, 11.6, r=1.5)
        p.rect(spec["box"], 0.3, cy - 5.8, 8.4, 10.4, r=1.5)
        p.rect(lift(spec["box"], 0.4), 1.2, cy - 5, 6.6, 1.2, r=0)
    else:
        p.rect((24, 24, 30), 5, cy - 2.4, 7, 4.8, r=2)            # seat
    jk = spec["jacket"]
    p.ell(shade(jk, 0.6), 9, cy - 6.2, 9, 13)                     # shoulders
    p.ell(jk, 9, cy - 6.6, 8.4, 12)
    p.line(jk, (15, cy - 5), (L - 7, cy - 5.2), 1.6)              # arms
    p.line(shade(jk, 0.8), (15, cy + 4.6), (L - 7, cy + 4.8), 1.6)
    hm = spec["helmet"]
    p.circ(shade(hm, 0.55), 15, cy + 0.4, 3.9)
    p.circ(hm, 14.8, cy, 3.6)
    p.ell(GLASS, 16.4, cy - 2.4, 2.4, 4.8)
    p.circ(lift(hm, 0.6), 13.6, cy - 1.4, 1.1)
    p.rect(HEAD, L - 2.6, cy - 1.4, 2.4, 2.8, r=1)
    p.rect(TAIL, 0, cy - 1.2, 1.4, 2.4, r=0.6)
    return finish_pair(p, 0, 0, [("tail", 0, cy)], [("head", L - 1.4, cy)], None, (2, 4, 110, 2))


BIKES = [(250, 206, 40), (220, 56, 64), (40, 170, 170), (140, 84, 210), (240, 240, 244)]
HAIR = [(70, 46, 30), (226, 190, 110), (30, 28, 32), (150, 70, 40), (40, 40, 50)]


def make_bike(jacket, hair, extra):
    L, h = VEH_SIZE["bike"]
    p = Pen(L, h)
    cy = h / 2.0
    p.rect(TYRE, 0.5, cy - 1.3, 10, 2.6, r=1.2)                   # wheels from above
    p.rect(TYRE, L - 10.5, cy - 1.3, 10, 2.6, r=1.2)
    p.rect((150, 154, 166), 3, cy - 0.3, 2.4, 0.6, r=0)
    p.rect((150, 154, 166), L - 8, cy - 0.3, 2.4, 0.6, r=0)
    p.rect((70, 74, 84), 5, cy - 0.6, L - 10, 1.2, r=0)            # frame
    if extra == "crate":
        p.rect((120, 80, 40), L - 7.5, cy - 3.6, 7, 7.2, r=0.8)
        p.rect((200, 150, 88), L - 7, cy - 3.1, 6, 5.8, r=0.6)
        p.line((140, 96, 52), (L - 7, cy), (L - 1, cy), 0.6)
    if extra == "bag":
        for y in (cy - 4.6, cy + 1.6):
            p.rect((40, 60, 110), 0.5, y, 7.5, 3, r=0.8)
    p.rect(DARK, L - 10.2, cy - 5.2, 1.4, 10.4, r=0.6)            # handlebar
    p.rect((30, 30, 34), L - 10.4, cy - 5.8, 1.8, 2, r=0.6)
    p.rect((30, 30, 34), L - 10.4, cy + 3.8, 1.8, 2, r=0.6)
    dj = shade(jacket, 0.62)
    p.line(dj, (14, cy - 4), (L - 9.6, cy - 4.6), 1.7)            # arms
    p.line(dj, (14, cy + 4), (L - 9.6, cy + 4.6), 1.7)
    p.ell(dj, 8.4, cy - 5.6, 9.6, 11.6)                           # back + shoulders
    p.ell(jacket, 8.4, cy - 5.9, 9, 10.6)
    p.ell(lift(jacket, 0.4), 9.6, cy - 5.0, 5, 2.4)
    p.circ(shade(hair, 0.55), 15.2, cy + 0.3, 2.9)                # head
    p.circ(hair, 15.0, cy, 2.7)
    p.circ(lift(hair, 0.45), 14.3, cy - 0.9, 0.9)
    p.rect(HEAD, L - 1.6, cy - 1, 1.5, 2, r=0.6)
    return finish_pair(p, 0, 0, [], [("head", L - 1, cy)], None, (2, 4, 100, 2))


def make_forklift(paint, pallet):
    L, h = VEH_SIZE["forklift"]
    p = Pen(L, h)
    band = 7
    top = h - band
    bodyL = 30
    # forks + mast
    for y in (6.5, top - 8.5):
        p.rect((70, 72, 80), bodyL + 1, y + 1, L - bodyL - 1, 3, r=0.8)
        p.rect((132, 136, 146), bodyL + 1, y, L - bodyL - 1, 2.6, r=0.8)
    if pallet:
        p.rect((120, 86, 50), bodyL + 2, 2, L - bodyL - 2, h - 5, r=1)
        p.rect((170, 124, 74), bodyL + 2, 1.5, L - bodyL - 2, top - 2, r=1)
        for bx, by, bw, bh in ((bodyL + 3, 2.5, 8, 10), (bodyL + 3, 13.5, 8, 9)):
            p.rect((150, 108, 62), bx, by, bw, bh, r=0.8)
            p.rect((208, 160, 104), bx + 0.4, by + 0.4, bw - 0.8, bh - 1.6, r=0.8)
            p.rect((236, 222, 190), bx + bw / 2 - 0.6, by + 0.4, 1.2, bh - 1.6, r=0)
    p.rect((40, 42, 50), bodyL - 1, 0, 4.5, h - 2, r=1)            # mast
    p.rect((96, 100, 112), bodyL - 0.4, 0.6, 1.4, h - 3.5, r=0)
    # body
    p.rect(shade(paint, 0.48), 0, 2, bodyL, h - 3, r=5)
    wheel(p, 3, top + 1, 8, band - 1, arch=shade(paint, 0.25))
    wheel(p, bodyL - 12, top + 1, 9, band - 1, arch=shade(paint, 0.25))
    p.rect(paint, 0, 1, bodyL, top - 1, r=5)
    p.rect(lift(paint, 0.4), 3, 1.6, bodyL - 8, 1.4, r=1)
    p.rect((56, 58, 66), 0, 3, 8, top - 5, r=4)                   # counterweight
    p.rect((80, 82, 92), 1, 4, 5, 1.4, r=1)
    # cab under the overhead guard: seat, driver in a vest, steering wheel
    gx0, gx1, gy0, gy1 = 9, bodyL - 4, 3.5, top - 3.5
    gm = (gy0 + gy1) / 2
    p.rect((58, 60, 68), gx0, gy0, gx1 - gx0, gy1 - gy0, r=2)
    p.rect((30, 30, 36), gx0 + 1.5, gm - 5, 6, 10, r=2)
    p.circ((30, 30, 36), gx1 - 3.5, gm, 3, width=1)
    vest = (40, 60, 120)
    p.ell(shade(vest, 0.6), gx0 + 3, gm - 5.6, 8, 11.2)
    p.ell(vest, gx0 + 3, gm - 5.8, 7.6, 10.4)
    p.circ((150, 154, 160), gx0 + 8, gm + 0.3, 3.0)
    p.circ((246, 246, 250), gx0 + 7.8, gm, 2.8)
    # guard frame (thin bars, the driver shows through)
    p.rect((34, 34, 40), gx0, gy0, gx1 - gx0, gy1 - gy0, r=2, width=1.3)
    for i in range(1, 4):
        x = gx0 + (gx1 - gx0) * i / 4.0
        p.line((128, 132, 142), (x, gy0 + 0.5), (x, gy1 - 0.5), 0.9)
    bx, by = gx0 + 1.4, gy0 + 1.4
    p.circ((110, 60, 10), bx, by, 2.5)
    p.circ((255, 170, 50), bx, by, 1.9)
    p.circ((255, 232, 170), bx - 0.5, by - 0.5, 0.7)
    ys = (gy0 + 0.5, gy1 - 0.5)
    for y in ys:
        p.rect(HEAD, bodyL - 3.2, y - 1.3, 2.2, 2.6, r=1)
    emits = [("head", bodyL - 2.0, y) for y in ys]
    return finish_pair(p, 0, 0, [], emits, [(bx, by)])


def vehicles():
    got = CACHE.get("nh_vehicles")
    if got:
        return got
    out = {
        "car": cars(),
        "taxi": taxis(),
        "police": [make_police_car()],
        "van": [make_van(s) for s in VANS],
        "truck": [make_truck(s) for s in TRUCKS],
        "bus": [make_bus(s) for s in BUSES],
        "scooter": [make_scooter(s) for s in SCOOTERS],
        "bike": [make_bike(j, HAIR[i], (None, "crate", None, "bag", None)[i]) for i, j in enumerate(BIKES)],
        "forklift": [make_forklift((250, 190, 30), False), make_forklift((246, 120, 30), True)],
    }
    CACHE["nh_vehicles"] = out
    return out


def make_police_car():
    return make_car("police", (238, 240, 246), "estate", ("livery",))


def pill_hw(x, x0, x1, hh, brx, frx, bn=2.0, fn=2.0):
    """Half-height of a pill() shape at x."""
    if x < x0 or x > x1:
        return 0.0
    if x > x1 - frx:
        u = (x - (x1 - frx)) / max(0.01, frx)
        return hh * max(0.0, 1 - u ** fn) ** (1.0 / fn)
    if x < x0 + brx:
        u = ((x0 + brx) - x) / max(0.01, brx)
        return hh * max(0.0, 1 - u ** bn) ** (1.0 / bn)
    return hh


# ----------------------------------------------------------------------
# trains + trams
# ----------------------------------------------------------------------
def rail_side(p, L, top, h, wall, stripe, skirt, x0, x1, door_xs=(), pane=13, step=17):
    """Near side wall of a train/tram car: lit window panes, doors, stripe, skirt.
    Returns the e_win emits."""
    emits = []
    wy, wh = top + 1.0, h - top - 7.2
    doors = [(dx - 4.5, dx + 4.5) for dx in door_xs]
    x = x0
    while x + pane <= x1:
        hit = [d for d in doors if x < d[1] + 1 and x + pane > d[0] - 1]
        if hit:
            x = hit[0][1] + 2.5
            continue
        p.rect(GLASS, x, wy, pane, wh, r=1.5)
        p.line(shade(SKY, 0.7), (x + 1.2, wy + 1.1), (x + 4.5, wy + 1.1), 0.8)
        emits.append(("e_win", x + pane / 2.0, wy + wh / 2.0))
        x += step
    for d0, d1 in doors:
        p.rect(shade(wall, 0.55), d0, top + 0.4, d1 - d0, h - top - 2.8, r=1)
        p.rect(shade(wall, 0.85), d0 + 0.6, top + 0.8, d1 - d0 - 1.2, h - top - 3.6, r=1)
        p.rect(GLASS, d0 + 2.0, wy, d1 - d0 - 4.0, wh + 1, r=0.8)
        p.line(shade(wall, 0.55), ((d0 + d1) / 2.0, top + 0.6), ((d0 + d1) / 2.0, h - 3), 0.6)
        emits.append(("e_win", (d0 + d1) / 2.0, wy + wh / 2.0))
    p.rect(stripe, 2, wy + wh + 0.9, L - 4, 1.8, r=0)
    for d0, d1 in doors:
        p.rect(shade(wall, 0.55), d0, wy + wh + 0.8, 0.8, 2.2, r=0)
        p.rect(shade(wall, 0.55), d1 - 0.8, wy + wh + 0.8, 0.8, 2.2, r=0)
    return emits


def pantograph(p, px, mid, span=9):
    """Folded pantograph on a roof: dark arms, two insulators, a bright head bar."""
    for y in (mid - span + 1, mid + span - 1):
        p.circ((60, 64, 76), px - span - 1, y, 1.6)
        p.circ((60, 64, 76), px + span + 1, y, 1.6)
    p.rect((70, 74, 86), px - span - 1, mid - 1.6, 2 * span + 2, 3.2, r=1)
    for a, b in (((px - span, mid - 1), (px, mid - span + 1.5)), ((px, mid - span + 1.5), (px + span, mid - 1)),
                 ((px - span, mid + 1), (px, mid + span - 1.5)), ((px, mid + span - 1.5), (px + span, mid + 1))):
        p.line((50, 54, 64), a, b, 1.1)
    p.rect((40, 42, 50), px - 1.4, mid - span - 1, 2.8, 2 * span + 2, r=1)
    p.rect((150, 154, 166), px - 0.5, mid - span - 0.6, 1.0, 2 * span + 1.2, r=0)


def bogies(p, L, h, xs, w=16):
    for x in xs:
        p.rect((30, 30, 36), x, h - 4.2, w, 4.2, r=1.5)
        for k in (0.22, 0.78):
            p.circ((70, 72, 80), x + w * k, h - 2.0, 1.4)


TRAIN = {"wall": (232, 234, 240), "roof": (170, 176, 190), "stripe": (214, 40, 52),
         "nose": (214, 40, 52), "skirt": (52, 56, 70)}


def make_train(front):
    L, h = TRAIN_CAR - 4, TRAIN_H
    p = Pen(L, h)
    band = 15
    top = h - band
    T = TRAIN
    frx = 22 if front else 3
    pts = pill(0, 1, L, top, 3, frx, 6, 2.3 if front else 6)
    extrude(p, T["skirt"], pts, band - 1)
    extrude(p, T["wall"], pts, band - 4)
    bogies(p, L, h, (8, L - 34 if front else L - 24))
    if not front:
        for x in (0, L - 2.2):                              # gangways
            p.rect((40, 42, 50), x, top * 0.5 - 6, 2.2, 12, r=0.5)
    p.poly(T["roof"], pts)
    # roof gutters, moonlit edge
    rp = pill(1.5, 3.5, L - 1.5, top - 2.5, 3, max(2, frx - 2), 6, 2.3 if front else 6)
    p.poly(lift(T["roof"], 0.2), rp)
    p.line(lift(T["roof"], 0.55), (4, 2.2), (L - frx - 2, 2.2), 1.0)
    p.line(shade(T["roof"], 0.8), (4, top - 1.4), (L - frx - 2, top - 1.4), 1.0)
    mid = (1 + top) / 2.0
    emits = rail_side(p, L, top, h, T["wall"], T["stripe"], T["skirt"], 6,
                      L - (frx + 10 if front else 6), door_xs=(L * 0.27, L * 0.73) if not front else (L * 0.36,))
    if front:
        # red nose with wrap-round windscreen
        nx = L - frx - 6
        nose = [(x, y) for x, y in pts if x >= nx]
        nose = [(nx, 1)] + nose + [(nx, top)]
        p.poly(T["nose"], nose)
        extrude(p, shade(T["nose"], 0.6), [(x, y) for x, y in pill(0, top - 0.5, L, top + 0.5, 3, frx, 6, 2.3) if x >= nx], 0)
        p.poly(T["nose"], [(x, y + band - 4) for x, y in nose if y > mid] + [(nx, top)])
        wx0, wx1 = L - frx + 1, L - 6
        ws = []
        for i in range(9):
            x = wx0 + (wx1 - wx0) * i / 8.0
            ws.append((x, mid - pill_hw(x, 0, L, mid - 1, 3, frx, 6, 2.3) + 3.2))
        for i in range(9):
            x = wx1 - (wx1 - wx0) * i / 8.0
            ws.append((x, mid + pill_hw(x, 0, L, mid - 1, 3, frx, 6, 2.3) - 3.2))
        p.poly(GLASS, ws)
        p.line(SKY, (wx0 + 2, ws[1][1] + 1.6), (wx0 + 7, ws[3][1] + 1.6), 1.1)
        p.rect(T["nose"], wx0 - 1, mid - 0.8, wx1 - wx0, 1.6, r=0)          # wiper / pillar
        # roof: horn + AC unit
        p.rect((140, 146, 160), L * 0.28, mid - 7, 26, 14, r=3)
        p.rect((190, 196, 208), L * 0.28 + 1, mid - 6.4, 24, 1.6, r=1)
        for i in range(4):
            p.circ((96, 100, 114), L * 0.28 + 4 + i * 6, mid + 0.6, 2.0)
        p.rect((80, 84, 96), L * 0.62, mid - 2, 7, 4, r=1)
        ys = (mid - 9, mid + 9)
        hx = [L - frx + frx * (1 - (abs(y - mid) / (mid - 1)) ** 2.3) ** (1 / 2.3) - 2.6 for y in ys]
        for x, y in zip(hx, ys):
            p.circ((120, 110, 90), x, y, 2.6)
            p.circ(HEAD, x, y, 2.0)
        # under-lamps on the near side of the nose
        lights = [("beam_r", L, h / 2.0)]
        emits += [("head", x, y) for x, y in zip(hx, ys)]
    else:
        # roof: pantograph + vents
        pantograph(p, L * 0.5, mid, 10)
        for vx in (14, L - 28):
            p.rect((140, 146, 160), vx, mid - 5, 14, 10, r=2)
            for i in range(3):
                p.line((104, 108, 120), (vx + 3 + i * 4, mid - 3.5), (vx + 3 + i * 4, mid + 3.5), 1.0)
        lights = []
    return finish_pair(p, 0, 0, lights, emits)


FREIGHT = [
    {"load": "box2", "cols": ((206, 62, 44), (36, 112, 176))},
    {"load": "box1", "cols": ((52, 140, 84),)},
    {"load": "tank", "cols": ((70, 80, 98),)},
    {"load": "tank", "cols": ((222, 224, 230),)},
    {"load": "hopper", "cols": ((150, 92, 56),)},
    {"load": "box2", "cols": ((240, 178, 40), (226, 228, 232))},
]


def container(p, x, y, w, hgt, col, band):
    p.rect(shade(col, 0.5), x, y + 1, w, hgt + band - 1, r=1.5)
    p.rect(col, x, y, w, hgt, r=1.5)
    for i in range(1, int(w // 2.6)):
        xx = x + i * 2.6
        p.line(shade(col, 0.8), (xx, y + 1.5), (xx, y + hgt - 1.5), 0.7)
        p.line(shade(col, 0.32), (xx, y + hgt + 0.5), (xx, y + hgt + band - 1), 0.6)
    p.rect(lift(col, 0.45), x + 1, y + 0.6, w - 2, 1.2, r=0)
    p.rect(shade(col, 0.62), x, y + 1, 1.6, hgt - 2, r=0)
    p.rect(shade(col, 0.62), x + w - 1.6, y + 1, 1.6, hgt - 2, r=0)


def make_freight(spec):
    L, h = TRAIN_CAR - 4, TRAIN_H
    p = Pen(L, h)
    band = 12
    top = h - band
    # flat frame + buffers
    p.rect((40, 40, 46), 1, top - 3, L - 2, band + 1, r=2)
    p.rect((70, 64, 58), 0, top - 4, L, 3, r=1)
    for x in (0, L - 1.6):
        for y in (top - 10, top - 1):
            p.rect((90, 92, 100), x, y, 1.6, 3, r=0.5)
    bogies(p, L, h, (8, L - 24))
    load, cols = spec["load"], spec["cols"]
    if load == "box2":
        container(p, 2, 2, L / 2 - 3, top - 6, cols[0], band - 5)
        container(p, L / 2 + 1, 2, L / 2 - 3, top - 6, cols[1], band - 5)
    elif load == "box1":
        container(p, 2, 2, L - 4, top - 6, cols[0], band - 5)
        p.rect((246, 246, 246), L * 0.3, top - 4 + 2.6, L * 0.4, 1.6, r=0)
    elif load == "tank":
        c = cols[0]
        p.rect(shade(c, 0.6), 4, 3, L - 8, h - 9, r=14)
        p.rect(c, 4, 2, L - 8, top - 3, r=14)
        p.rect((96, 100, 112), 10, 6, L - 20, 3, r=1.5)
        p.rect((70, 74, 86), 10, top - 10, L - 20, 4, r=2)
        p.rect((120, 124, 136), 14, (2 + top) / 2 - 2.5, L - 28, 5, r=1)
        for i in range(12):
            x = 15 + i * (L - 30) / 11.0
            p.line((80, 84, 96), (x, (2 + top) / 2 - 2.5), (x, (2 + top) / 2 + 2.5), 0.7)
        p.circ((80, 84, 96), L / 2, (2 + top) / 2, 5)
        p.circ((150, 156, 168), L / 2, (2 + top) / 2, 3.6)
        p.rect((250, 140, 30), L * 0.2, top - 2, L * 0.6, 2, r=0)        # hazard band on the side
    else:  # hopper with gravel / coal
        c = cols[0]
        p.rect(shade(c, 0.45), 2, 2, L - 4, h - 6, r=2)
        p.rect(c, 2, 1.5, L - 4, top - 4, r=2)
        for i in range(1, 6):
            x = 2 + (L - 4) * i / 6.0
            p.line(shade(c, 0.35), (x, top - 2), (x, h - 5), 0.8)
        rnd = random.Random(7)
        y0, y1 = 4.5, top - 5.5
        ym = (y0 + y1) / 2
        p.rect((40, 38, 44), 5, y0, L - 10, y1 - y0, r=3)
        for k, col in ((1.0, (60, 58, 66)), (3.6, (78, 76, 86)), (6.4, (96, 94, 106))):
            p.poly(col, pill(5 + k, y0 + k * 0.9, L - 5 - k, y1 - k * 1.1, 10, 10, 2, 2))
        p.line((126, 124, 136), (18, ym - 2.6), (L - 18, ym - 2.6), 1.0)
        for _ in range(70):
            x = rnd.uniform(9, L - 11)
            y = rnd.uniform(y0 + 2, y1 - 2)
            p.circ((30, 28, 34) if rnd.random() < 0.55 else (132, 130, 142), x, y, rnd.uniform(0.5, 1.0))
    return finish_pair(p, 0, 0, [], [])


TRAM = {"wall": (240, 232, 210), "roof": (188, 192, 200), "stripe": (20, 140, 150),
        "skirt": (24, 92, 104)}


def make_tram(front):
    L, h = TRAM_CAR - 4, TRAM_H
    p = Pen(L, h)
    band = 14
    top = h - band
    T = TRAM
    frx = 16 if front else 4
    fn = 2.6 if front else 6
    pts = pill(0, 1, L, top, 4, frx, 6, fn)
    extrude(p, T["skirt"], pts, band - 1)
    extrude(p, T["wall"], pts, band - 4.5)
    if not front:
        p.rect((40, 42, 50), L - 3.5, top * 0.5 - 8, 3.5, 16, r=1)      # bellows to the next car
        for i in range(3):
            p.line((80, 82, 92), (L - 3 + i, top * 0.5 - 7), (L - 3 + i, top * 0.5 + 7), 0.6)
    p.poly(T["roof"], pts)
    rp = pill(1.5, 3.5, L - 1.5, top - 2.5, 4, max(2, frx - 2), 6, fn)
    p.poly(lift(T["roof"], 0.22), rp)
    p.line(lift(T["roof"], 0.6), (5, 2.2), (L - frx - 2, 2.2), 1.0)
    p.rect(T["stripe"], 5, 3.6, L - frx - 8, 1.6, r=0)
    p.rect(T["stripe"], 5, top - 5.0, L - frx - 8, 1.6, r=0)
    mid = (1 + top) / 2.0
    emits = rail_side(p, L, top, h, T["wall"], T["stripe"], T["skirt"], 7,
                      L - (frx + 10 if front else 8), door_xs=(L * 0.3, L * 0.68), pane=12, step=16)
    p.rect(T["skirt"], 2, h - 4.4, L - 4, 1.2, r=0)
    lights = []
    if front:
        nx = L - frx - 4
        wx0, wx1 = L - frx + 1, L - 4
        ws = []
        for i in range(9):
            x = wx0 + (wx1 - wx0) * i / 8.0
            ws.append((x, mid - pill_hw(x, 0, L, mid - 1, 4, frx, 6, fn) + 2.6))
        for i in range(9):
            x = wx1 - (wx1 - wx0) * i / 8.0
            ws.append((x, mid + pill_hw(x, 0, L, mid - 1, 4, frx, 6, fn) - 2.6))
        p.poly(GLASS, ws)
        p.line(SKY, (wx0 + 1.5, ws[1][1] + 1.6), (wx0 + 6, ws[3][1] + 1.4), 1.1)
        # front of the near side: stripe up to the nose
        p.rect(T["stripe"], nx, top + 8.4, frx - 2, 1.8, r=0)
        # pantograph
        pantograph(p, L * 0.42, mid, 9)
        p.rect((150, 156, 168), L * 0.12, mid - 5, 18, 10, r=2)
        p.rect((196, 200, 210), L * 0.12 + 1, mid - 4.4, 16, 1.4, r=1)
        # route sign + lamps
        ys = (mid - 8, mid + 8)
        hx = [L - frx + frx * (1 - (abs(y - mid) / (mid - 1)) ** fn) ** (1 / fn) - 2.4 for y in ys]
        for x, y in zip(hx, ys):
            p.circ((120, 110, 90), x, y, 2.4)
            p.circ(HEAD, x, y, 1.8)
        emits += [("head", x, y) for x, y in zip(hx, ys)]
        lights = [("beam_r", L, h / 2.0)]
    else:
        for vx in (L * 0.2, L * 0.62):
            p.rect((150, 156, 168), vx, mid - 5, 20, 10, r=2)
            p.rect((196, 200, 210), vx + 1, mid - 4.4, 18, 1.4, r=1)
            for i in range(3):
                p.circ((104, 108, 120), vx + 5 + i * 5, mid + 0.8, 1.6)
    return finish_pair(p, 0, 0, lights, emits)


def trains():
    got = CACHE.get("nh_trains")
    if got:
        return got
    out = {
        "train_front": make_train(True),
        "train_mid": make_train(False),
        "freight": [make_freight(s) for s in FREIGHT],
        "tram_front": make_tram(True),
        "tram_mid": make_tram(False),
    }
    CACHE["nh_trains"] = out
    return out


# ----------------------------------------------------------------------
# floaters
# ----------------------------------------------------------------------
BARK_TOP = (146, 96, 56)
BARK_SIDE = (84, 52, 30)
BARK_LINE = (100, 62, 36)
WOOD = (224, 180, 122)
RING = (186, 136, 84)


def ripple_rim(p, pts, m=2.0):
    """A faint light line on the water around a floating shape."""
    xs = [x for x, _ in pts]
    ys = [y for _, y in pts]
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    out = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) or 1.0
        out.append((x + dx / d * m, y + dy / d * m + 0.8))
    p.poly(RIM, out, width=1.2)


def make_log(n):
    L = n * CELL - 6
    h = 40
    m = 4
    p = Pen(L + 2 * m, h + 2 * m)
    band = 7
    top = h - band
    rnd = random.Random(40 + n)
    outline = pill(m, m + 1, m + L, m + top, 10, 7, 2.0, 2.0)
    ripple_rim(p, moved(outline, 0, band * 0.6), 2.4)
    extrude(p, BARK_SIDE, outline, band)
    p.poly(BARK_TOP, outline)
    p.poly(lift(BARK_TOP, 0.18), pill(m + 6, m + 3, m + L - 10, m + top * 0.55, 6, 4))
    # bark grooves
    for i in range(int(L / 7)):
        y = m + rnd.uniform(4, top - 2)
        x0 = m + rnd.uniform(8, L - 30)
        ln = rnd.uniform(12, 38)
        x1 = min(m + L - 16, x0 + ln)
        if x1 - x0 < 6:
            continue
        mid = (x0 + x1) / 2 + rnd.uniform(-3, 3)
        wob = rnd.uniform(-1.0, 1.0)
        col = BARK_LINE if y < m + top * 0.55 else shade(BARK_LINE, 0.85)
        p.line(col, (x0, y), (mid, y + wob), 1.0)
        p.line(col, (mid, y + wob), (x1, y), 1.0)
        if rnd.random() < 0.4:
            p.line(lift(BARK_TOP, 0.35), (x0 + 2, y - 1.2), (mid, y - 1.2 + wob), 0.7)
    # side band grain
    for i in range(int(L / 12)):
        x = m + rnd.uniform(10, L - 14)
        p.line(shade(BARK_SIDE, 0.75), (x, m + top + 1.5), (x + rnd.uniform(6, 14), m + top + 2.5 + rnd.uniform(0, 2)), 0.8)
    # knots
    for i in range(n):
        x = m + rnd.uniform(16, L - 26)
        y = m + rnd.uniform(9, top - 8)
        p.ell(shade(BARK_TOP, 0.6), x - 3.4, y - 2.2, 6.8, 4.4)
        p.ell((176, 124, 76), x - 2, y - 1.2, 4, 2.4)
        p.ell(shade(BARK_TOP, 0.55), x - 0.8, y - 0.5, 1.6, 1.0)
    # moss
    for i in range(n + 1):
        x = m + rnd.uniform(12, L - 30)
        y = m + rnd.uniform(top * 0.55, top - 3)
        for k in range(4):
            p.circ((86, 124, 58) if k % 2 else (104, 146, 66), x + k * 2.2, y + rnd.uniform(-1, 1), rnd.uniform(1.4, 2.4))
    # a broken branch stub on the top edge
    bx = m + L * rnd.uniform(0.3, 0.6)
    p.poly(BARK_SIDE, [(bx, m + 3), (bx + 6, m + 3), (bx + 9, m - 2.5), (bx + 5, m - 3.4)])
    p.poly(BARK_TOP, [(bx + 1, m + 3), (bx + 5, m + 3), (bx + 7.6, m - 2), (bx + 5, m - 2.6)])
    p.ell(WOOD, bx + 5.4, m - 3.6, 3.6, 2.2)
    # cut end (right): pale face with growth rings and a crack
    ex = m + L - 13
    fy0, fy1 = m + 1.5, m + h - 1.5
    p.ell(shade(BARK_SIDE, 0.8), ex - 0.6, fy0 - 0.6, 13.6, fy1 - fy0 + 1.2)
    p.ell(WOOD, ex + 0.8, fy0 + 0.8, 11, fy1 - fy0 - 1.6)
    for k in range(1, 4):
        p.ell(RING, ex + 0.8 + k * 1.6, fy0 + 0.8 + k * 3.6, 11 - k * 3.2, fy1 - fy0 - 1.6 - k * 7.2, width=0.7)
    p.ell((160, 110, 66), ex + 5.4, (fy0 + fy1) / 2 - 1.2, 1.8, 2.4)
    p.line((150, 104, 62), (ex + 6.2, (fy0 + fy1) / 2), (ex + 9, fy0 + 4), 0.8)
    p.line(lift(WOOD, 0.4), (ex + 3, fy0 + 4), (ex + 3, fy0 + 10), 0.8)
    # back end: rough bark cap
    p.ell(shade(BARK_SIDE, 0.9), m - 0.5, m + 2, 7, h - 6)
    p.ell(BARK_TOP, m + 0.6, m + 2.4, 6, top - 3)
    return finish(p, -m, -m, None, None, None, WATER_SHADOW)


PADS = [(74, 152, 70), (98, 164, 62), (58, 134, 98), (84, 146, 64)]


def pad_pen(col, flower, seed):
    W_, h = CELL - 6, 48
    m = 3
    p = Pen(W_ + 2 * m, h + 2 * m)
    cx, cy = m + W_ / 2.0, m + h / 2.0
    rx, ry = 23.5, 21.5
    p.ell(RIM, cx - rx - 2, cy - ry - 1, 2 * rx + 4, 2 * ry + 4, width=1.1)
    p.ell(shade(col, 0.55), cx - rx, cy - ry + 1.6, 2 * rx, 2 * ry)
    p.ell(col, cx - rx, cy - ry, 2 * rx, 2 * ry)
    p.ell(lift(col, 0.14), cx - rx + 3, cy - ry + 2, 2 * rx - 10, 2 * ry - 10)
    p.arc(lift(col, 0.45), cx - rx + 1, cy - ry + 1, 2 * rx - 2, 2 * ry - 2, math.radians(95), math.radians(200), 1.2)
    rnd = random.Random(seed)
    notch = rnd.uniform(0, math.pi * 2)
    vc = shade(col, 0.78)
    for i in range(14):
        a = notch + 0.35 + i * (math.pi * 2 - 0.7) / 13.0
        x1, y1 = cx + math.cos(a) * (rx - 2.5), cy + math.sin(a) * (ry - 2.5)
        p.line(vc, (cx, cy), (x1, y1), 0.8)
        if i % 2 == 0:
            xm, ym = cx + math.cos(a) * rx * 0.6, cy + math.sin(a) * ry * 0.6
            p.line(vc, (xm, ym), (cx + math.cos(a + 0.12) * (rx - 4), cy + math.sin(a + 0.12) * (ry - 4)), 0.6)
    # the notch: a wedge cut out to the centre
    p.poly((0, 0, 0, 0), [(cx, cy), (cx + math.cos(notch - 0.2) * (rx + 4), cy + math.sin(notch - 0.2) * (ry + 4)),
                          (cx + math.cos(notch + 0.2) * (rx + 4), cy + math.sin(notch + 0.2) * (ry + 4))])
    p.circ(shade(col, 0.7), cx, cy, 1.4)
    # water drops
    for _ in range(3):
        a = rnd.uniform(0, 6.28)
        d = rnd.uniform(0.3, 0.7)
        x, y = cx + math.cos(a) * rx * d, cy + math.sin(a) * ry * d
        p.circ((210, 236, 240), x, y, 0.9)
    if flower:
        fx, fy = cx + 4, cy - 3
        for i in range(8):
            a = i * math.pi / 4
            px, py = fx + math.cos(a) * 4.6, fy + math.sin(a) * 4.2
            p.circ((200, 70, 130), px + 0.4, py + 0.8, 3.2)
        for i in range(8):
            a = i * math.pi / 4
            px, py = fx + math.cos(a) * 4.4, fy + math.sin(a) * 4.0
            p.circ((246, 128, 182), px, py, 3.0)
            p.circ((255, 196, 222), px - 0.6, py - 0.8, 1.2)
        for i in range(6):
            a = i * math.pi / 3 + 0.4
            p.circ((255, 170, 206), fx + math.cos(a) * 2.2, fy + math.sin(a) * 2.0, 2.2)
        p.circ((250, 206, 70), fx, fy, 2.0)
        p.circ((255, 240, 150), fx - 0.5, fy - 0.5, 0.8)
    return p, m


def make_pads():
    out = []
    for i, col in enumerate(PADS[:4]):
        p, m = pad_pen(col, i == 1, 90 + i)
        img = p.done()
        up = finish(img, -m, -m, None, None, None, (2, 3, 80, 2))
        low = img.copy()
        low.fill((150, 200, 206, 150), special_flags=pygame.BLEND_RGBA_MULT)
        q = Pen(img.get_width(), img.get_height())
        cx, cy = img.get_width() / 2.0, img.get_height() / 2.0
        q.ell((200, 230, 255, 120), cx - 22, cy - 19, 44, 38, width=1.0)
        q.ell((200, 230, 255, 70), cx - 26, cy - 23, 52, 46, width=1.0)
        low.blit(q.done(), (0, 0))
        low = finish(low, -m, -m, None, None, None, (1, 2, 50, 2))
        under = img.copy()
        under.fill((120, 170, 180, 46), special_flags=pygame.BLEND_RGBA_MULT)
        q = Pen(img.get_width(), img.get_height())
        q.ell((200, 230, 255, 90), cx - 18, cy - 15, 36, 30, width=1.0)
        q.ell((200, 230, 255, 50), cx - 25, cy - 21, 50, 42, width=1.0)
        rnd = random.Random(200 + i)
        for _ in range(4):
            bx, by = cx + rnd.uniform(-10, 10), cy + rnd.uniform(-8, 8)
            r = rnd.uniform(1.2, 2.4)
            q.circ((225, 242, 255, 220), bx, by, r, width=0.9)
            q.circ((255, 255, 255, 240), bx - r * 0.4, by - r * 0.4, 0.7)
        under.blit(q.done(), (0, 0))
        under = finish(under, -m, -m, None, None, None, None)
        out.append((up, low, under))
    return out


BOATS = {
    2: [{"hull": (40, 110, 70), "rim": (226, 214, 180), "cabin": (238, 230, 206), "roof": (196, 60, 50), "kind": "cabin"},
        {"hull": (30, 60, 120), "rim": (240, 240, 244), "cabin": (240, 240, 244), "roof": (60, 140, 200), "kind": "sloep"}],
    3: [{"hull": (130, 40, 40), "rim": (230, 214, 170), "cabin": (60, 120, 80), "roof": (232, 224, 200), "kind": "cabin"},
        {"hull": (34, 44, 70), "rim": (220, 224, 232), "cabin": (226, 230, 238), "roof": (26, 38, 66), "kind": "tour"}],
}
DECK = (186, 132, 80)
DECK_LINE = (150, 102, 60)


def fenders(p, xs, y):
    for x in xs:
        p.ell(TYRE, x - 2.6, y - 2.4, 5.2, 5.6)
        p.ell((70, 72, 80), x - 1.3, y - 1.1, 2.6, 2.6)
        p.ell((30, 30, 36), x - 0.8, y - 0.6, 1.6, 1.6)


def make_boat(n, spec):
    L = n * CELL - 6
    h = 40
    m = 4
    band = 7
    top = h - band
    p = Pen(L, h + 2 * m)
    y0, y1 = m + 1, m + top
    mid = (y0 + y1) / 2.0
    frx = 30 if n == 2 else 38
    hull = pill(1.5, y0, L - 1, y1, 9, frx, 2.4, 1.45, 18)
    # bow wave + rim
    ripple_rim(p, moved(hull, 0, band * 0.6), 2.2)
    for k in (1, -1):
        p.line((200, 230, 255, 110), (L - 2, mid + band * 0.6), (L - frx * 0.9, mid + band * 0.6 + k * (top / 2 + 4)), 1.0)
    extrude(p, shade(spec["hull"], 0.75), hull, band)
    p.poly(spec["hull"], moved(hull, 0, band))
    p.poly(shade(spec["hull"], 0.75), moved(hull, 0, band - 1.6))
    # rubbing strake + waterline
    extrude(p, spec["hull"], moved(hull, 0, 1.6), band - 3.4)
    p.poly(spec["rim"], hull)
    deck = pill(4.2, y0 + 2.6, L - 4.5, y1 - 2.6, 7, frx - 3.5, 2.4, 1.45, 18)
    p.poly(DECK, deck)
    # planks follow the hull
    hh = (y1 - y0) / 2.0 - 2.6
    for k in range(-3, 4):
        dy = k * 3.4
        xs = [x for x in range(5, int(L - 5)) if pill_hw(x, 4.2, L - 4.5, hh, 7, frx - 3.5, 2.4, 1.45) > abs(dy) + 1.2]
        if xs:
            p.line(DECK_LINE, (xs[0] + 1, mid + dy + 1.7), (xs[-1] - 1, mid + dy + 1.7), 0.6)
    p.line(lift(spec["rim"], 0.5), (12, y0 + 0.7), (L - frx, y0 + 0.7), 0.9)
    # tyre fenders on the near side, small bumps on the far side
    fx = [L * f for f in (0.16, 0.36, 0.56)] + ([L * 0.7] if n == 3 else [])
    fenders(p, fx, y1 + band * 0.55)
    for x in fx:
        p.rect(TYRE, x - 2.4, y0 - 1.2, 4.8, 2.2, r=1)
    emits, lights = [], []
    kind = spec["kind"]
    if kind == "tour":
        cx0, cx1 = L * 0.1, L - frx - 4
        cy0, cy1 = y0 + 3.4, y1 - 3.4
        p.rect(shade(spec["cabin"], 0.55), cx0, cy0 + 1, cx1 - cx0, cy1 - cy0 + band - 1.5, r=4)
        p.rect(spec["cabin"], cx0, cy1 - 1, cx1 - cx0, band - 1.6, r=2)
        p.rect(GLASS, cx0 + 0.6, cy0, cx1 - cx0 - 1.2, cy1 - cy0, r=4)          # glass roof
        for i in range(1, 12):
            x = cx0 + (cx1 - cx0) * i / 12.0
            p.line((70, 86, 120), (x, cy0 + 0.5), (x, cy1 - 0.5), 0.9)
        p.line((70, 86, 120), (cx0 + 2, mid), (cx1 - 2, mid), 0.9)
        p.line(SKY, (cx0 + 6, cy0 + 2.4), (cx0 + 40, cy0 + 2.4), 1.0)
        p.line(shade(SKY, 0.7), (cx0 + 50, cy0 + 2.4), (cx0 + 70, cy0 + 2.4), 0.8)
        x = cx0 + 4
        while x + 8 < cx1 - 2:
            p.rect(GLASS, x, cy1 + 0.2, 8, band - 3.2, r=1)
            emits.append(("e_win", x + 4, cy1 + 0.2 + (band - 3.2) / 2))
            x += 12
        for k in range(4):                                       # warm light inside the roof
            emits.append(("e_win", cx0 + (cx1 - cx0) * (k + 0.5) / 4.0, mid))
        lights.append(("boat", (cx0 + cx1) / 2.0, mid + m))
    else:
        if kind == "sloep":
            cx0, cx1 = L * 0.34, L * 0.6
        else:
            cx0, cx1 = L * 0.2, L * (0.55 if n == 2 else 0.6)
        cy0, cy1 = y0 + 4.2, y1 - 4.2
        cabh = 4.0
        p.rect(shade(spec["cabin"], 0.55), cx0, cy0 + 1, cx1 - cx0, cy1 - cy0 + cabh, r=3)
        p.rect(spec["cabin"], cx0, cy1 - 2, cx1 - cx0, cabh + 1.2, r=1.5)
        x = cx0 + 3
        wins = []
        while x + 6 <= cx1 - 2:
            wins.append(x)
            x += 9
        for x in wins:
            p.rect(GLASS, x, cy1 - 0.6, 6, cabh - 0.6, r=1)
            emits.append(("e_win", x + 3, cy1 - 0.6 + (cabh - 0.6) / 2))
        p.rect(spec["roof"], cx0, cy0, cx1 - cx0, cy1 - cy0, r=3)
        p.rect(lift(spec["roof"], 0.35), cx0 + 1.5, cy0 + 0.7, cx1 - cx0 - 3, 1.2, r=1)
        p.rect(shade(spec["roof"], 0.8), cx0 + 1.5, cy1 - 1.8, cx1 - cx0 - 3, 1.0, r=1)
        # front windows of the cabin (facing the bow)
        p.rect(GLASS, cx1 - 2.4, cy0 + 2, 2.4, cy1 - cy0 - 4, r=1)
        emits.append(("e_win", cx1 - 1.2, mid))
        if kind == "cabin":
            # plant pots + a bike on the roof
            for k, col in enumerate(((60, 150, 70), (210, 80, 120), (70, 160, 80))):
                px = cx0 + 4 + k * 4.6
                p.circ((170, 90, 50), px, cy0 + 4, 2.0)
                p.circ(col, px, cy0 + 3.6, 1.6)
            lx, ly = cx0 + (cx1 - cx0) * 0.62, mid + 0.6
            p.circ((150, 40, 40), lx + 0.3, ly + 0.5, 3.6)
            p.circ((246, 246, 246), lx, ly, 3.5)
            for k in range(4):
                a0 = k * math.pi / 2 + 0.4
                p.arc((226, 50, 50), lx - 3.5, ly - 3.5, 7, 7, a0, a0 + 0.75, 1.8)
            p.circ(spec["roof"], lx, ly, 1.6)
        else:
            # open sloep: cushions in the back, a bench at the bow
            p.rect((230, 226, 214), 8, y0 + 3.6, cx0 - 12, y1 - y0 - 7.2, r=3)
            p.rect((60, 140, 200), 9.5, y0 + 4.8, cx0 - 15, 4.2, r=1.5)
            p.rect((60, 140, 200), 9.5, y1 - 9.0, cx0 - 15, 4.2, r=1.5)
            p.rect(DECK_LINE, cx1 + 6, y0 + 5, 3, y1 - y0 - 10, r=1)
        lights.append(("boat", (cx0 + cx1) / 2.0, mid + m))
    # bow: rope coil; stern: lantern
    bx = L - frx * 0.55
    p.circ((214, 196, 150), bx, mid, 2.6, width=0.9)
    p.circ((214, 196, 150), bx, mid, 1.2, width=0.7)
    p.rect(DARK, 4.5, mid - 1.6, 3.2, 3.2, r=1)
    p.circ((255, 236, 180), 6.1, mid, 1.2)
    emits.append(("head", 6.1, mid))
    lights = [(nm, x, y - m) for nm, x, y in lights]
    emits = [(nm, x, y - m) for nm, x, y in emits]
    return finish_pair(p, 0, -m, lights, emits, None, WATER_SHADOW)


BARGES = {
    4: [{"hull": (36, 40, 50), "hatch": (138, 144, 156), "house": (232, 232, 226), "car": True},
        {"hull": (40, 60, 52), "hatch": (176, 120, 60), "house": (226, 220, 200), "car": False}],
    5: [{"hull": (34, 36, 44), "hatch": (124, 132, 146), "house": (236, 236, 232), "car": True},
        {"hull": (70, 36, 34), "hatch": (150, 156, 166), "house": (230, 226, 212), "car": False}],
}


def make_barge(n, spec):
    L = n * CELL - 6
    h = 46
    m = 4
    band = 8
    top = h - band
    p = Pen(L, h + 2 * m)
    y0, y1 = m + 1, m + top
    mid = (y0 + y1) / 2.0
    hull = pill(1, y0, L - 1, y1, 7, 30, 3.6, 2.2, 18)
    hc = spec["hull"]
    ripple_rim(p, moved(hull, 0, band * 0.6), 2.4)
    for k in (1, -1):
        p.line((200, 230, 255, 90), (L - 2, mid + band * 0.6), (L - 40, mid + band * 0.6 + k * (top / 2 + 4)), 1.0)
    extrude(p, (176, 40, 36), moved(hull, 0, 1), band - 1)                   # red waterline
    extrude(p, shade(hc, 0.75), hull, band - 2.4)
    extrude(p, lift(hc, 0.12), moved(hull, 0, 1.8), 0.8)                     # rubbing strake
    p.poly(shade(hc, 1.1), hull)
    deck = pill(4, y0 + 3, L - 4, y1 - 3, 5, 27, 3.6, 2.2, 18)
    p.poly((70, 74, 82), deck)
    p.line(lift(hc, 0.4), (10, y0 + 0.8), (L - 24, y0 + 0.8), 0.9)
    # hold with hatch covers
    hx0 = L * (0.26 if n == 4 else 0.22)
    hx1 = L - 30
    hy0, hy1 = y0 + 5, y1 - 5
    p.rect((30, 32, 38), hx0 - 1.5, hy0 - 1.5, hx1 - hx0 + 3, hy1 - hy0 + 3, r=2)
    seg = (hx1 - hx0) / max(1, round((hx1 - hx0) / 26.0))
    x = hx0
    hcol = spec["hatch"]
    while x < hx1 - 1:
        p.rect(shade(hcol, 0.7), x + 0.6, hy0, seg - 1.2, hy1 - hy0, r=2)
        p.rect(hcol, x + 0.6, hy0, seg - 1.2, hy1 - hy0 - 1.6, r=2)
        p.rect(lift(hcol, 0.35), x + 1.2, hy0 + 0.5, seg - 2.4, 1.2, r=1)
        for k in range(1, 4):
            yy = hy0 + (hy1 - hy0) * k / 4.0
            p.line(shade(hcol, 0.82), (x + 1.4, yy), (x + seg - 1.4, yy), 0.8)
        x += seg
    # bow: winch + foremast with a white light
    wx = L - 24
    p.rect((50, 52, 60), wx - 4, mid - 5, 8, 10, r=1.5)
    p.circ((150, 40, 36), wx, mid - 3.5, 1.6)
    p.circ((150, 40, 36), wx, mid + 3.5, 1.6)
    p.circ((220, 210, 120), wx + 7, mid, 1.6)
    emits = [("e_star", wx + 7, mid)]
    # stern: wheelhouse block (living quarters + raised wheelhouse) and maybe a car
    house = spec["house"]
    bx0, bx1 = (24 if spec["car"] else 8), hx0 - 6
    by0, by1 = y0 + 3.5, y1 - 3.5
    blk = 5.0
    p.rect(shade(house, 0.55), bx0, by0 + 1, bx1 - bx0, by1 - by0 + blk, r=2)
    p.rect(house, bx0, by1 - 1, bx1 - bx0, blk + 0.6, r=1)
    wins = []
    x = bx0 + 2.5
    while x + 5 <= bx1 - 2:
        wins.append(x)
        x += 8
    for x in wins:
        p.rect(GLASS, x, by1 + 0.2, 5, blk - 1.8, r=0.8)
        emits.append(("e_win", x + 2.5, by1 + 0.2 + (blk - 1.8) / 2))
    p.rect(shade(house, 0.92), bx0, by0, bx1 - bx0, by1 - by0, r=2)
    p.rect(lift(house, 0.5), bx0 + 1.2, by0 + 0.6, bx1 - bx0 - 2.4, 1.0, r=0)
    # wheelhouse on top, windows all round
    wx0, wx1 = bx1 - 15, bx1 - 2
    wy0, wy1 = mid - 9, mid + 9
    p.rect((40, 42, 50), wx0 - 0.6, wy0 - 0.6, wx1 - wx0 + 1.2, wy1 - wy0 + 3, r=2)
    p.rect((255, 206, 130), wx0 + 0.8, wy0 + 0.8, wx1 - wx0 - 1.6, wy1 - wy0 + 1.2, r=1.5)
    p.rect((48, 50, 60), wx0 + 2.2, wy0 + 2.2, wx1 - wx0 - 4.4, wy1 - wy0 - 4.4, r=1.5)   # roof
    p.rect((90, 94, 106), wx0 + 3.2, wy0 + 3, wx1 - wx0 - 6.4, 1.0, r=0)
    p.circ((200, 204, 214), (wx0 + wx1) / 2, mid, 1.4)                     # radar post
    emits += [("e_win", wx1 - 0.6, mid), ("e_win", (wx0 + wx1) / 2, wy1 + 1.6)]
    lights = [("window", (wx0 + wx1) / 2, wy1 + 2)]
    # chimney + a plant pot
    p.circ((30, 30, 36), bx0 + 6, by0 + 5, 2.2)
    p.circ((60, 60, 66), bx0 + 6, by0 + 5, 1.3)
    if spec["car"]:
        cx0, cy0 = 6, mid - 5.5
        p.rect((24, 24, 30), cx0 + 2, cy0 - 0.6, 4, 12.2, r=1)
        p.rect((24, 24, 30), cx0 + 10, cy0 - 0.6, 4, 12.2, r=1)
        p.rect((40, 120, 200), cx0, cy0, 16, 11, r=3)
        p.rect(GLASS, cx0 + 4, cy0 + 1.5, 8.5, 8, r=2)
        p.rect(lift((40, 120, 200), 0.1), cx0 + 5.5, cy0 + 2.6, 4.5, 5.8, r=1)
    else:
        p.rect((70, 74, 82), 8, mid - 5, 9, 10, r=1)
        p.circ((60, 150, 70), 12.5, mid, 3)
    # name board on the bow side (light letters suggestion)
    p.rect((230, 230, 232), L - 56, y1 + 2.2, 14, 1.4, r=0)
    lights = [(nm, x, y - m) for nm, x, y in lights]
    emits = [(nm, x, y - m) for nm, x, y in emits]
    return finish_pair(p, 0, -m, lights, emits, None, WATER_SHADOW)


def make_crate(kind):
    W_, h = CELL - 6, 46
    m = 3
    p = Pen(W_ + 2 * m, h + 2 * m)
    band = 6
    x0, x1 = m + 5, m + W_ - 5
    y0, y1 = m + 3, m + h - 3 - band
    outline = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    ripple_rim(p, moved(outline, 0, band), 2.4)
    if kind == "wood":
        c = (176, 128, 74)
        p.rect(shade(c, 0.55), x0, y0 + 1, x1 - x0, y1 - y0 + band - 1, r=1.5)
        p.rect(c, x0, y0, x1 - x0, y1 - y0, r=1.5)
        for k in range(1, 4):
            yy = y0 + (y1 - y0) * k / 4.0
            p.line(shade(c, 0.6), (x0 + 1, yy), (x1 - 1, yy), 1.0)
            p.line(lift(c, 0.3), (x0 + 1, yy + 1), (x1 - 1, yy + 1), 0.6)
        p.rect(shade(c, 0.78), x0, y0, 4, y1 - y0, r=1)
        p.rect(shade(c, 0.78), x1 - 4, y0, 4, y1 - y0, r=1)
        p.line(shade(c, 0.78), (x0 + 4, y1 - 2), (x1 - 4, y0 + 2), 3.2)
        for x in (x0 + 2, x1 - 2):
            for y in (y0 + 3, y1 - 3):
                p.circ((70, 70, 76), x, y, 0.7)
        for k in range(1, 6):
            x = x0 + (x1 - x0) * k / 6.0
            p.line(shade(c, 0.4), (x, y1 + 0.5), (x, y1 + band - 1), 0.7)
        p.rect(lift(c, 0.4), x0 + 1, y0 + 0.5, x1 - x0 - 2, 1.0, r=0)
        p.rect((40, 34, 30), x0 + 8, y0 + 6, 12, 1.4, r=0)                  # stencil
    else:
        c = (40, 120, 200) if kind == "fish" else (230, 120, 40)
        p.rect(shade(c, 0.5), x0, y0 + 1, x1 - x0, y1 - y0 + band - 1, r=3)
        p.rect(c, x0, y0, x1 - x0, y1 - y0, r=3)
        p.rect(shade(c, 0.7), x0 + 3, y0 + 3, x1 - x0 - 6, y1 - y0 - 6, r=2)
        if kind == "fish":
            # ice and a couple of fish inside
            p.rect((206, 226, 236), x0 + 4, y0 + 4, x1 - x0 - 8, y1 - y0 - 8, r=2)
            for fy, fx, fl in ((y0 + 9, x0 + 8, 18), (y0 + 16, x0 + 14, 16), (y0 + 23, x0 + 7, 20)):
                p.ell((150, 166, 180), fx, fy - 2.4, fl, 4.8)
                p.ell((196, 210, 222), fx + 1, fy - 2.2, fl - 3, 2.0)
                p.poly((150, 166, 180), [(fx + fl - 1, fy), (fx + fl + 3.5, fy - 2.6), (fx + fl + 3.5, fy + 2.6)])
                p.circ((30, 30, 36), fx + 2.6, fy - 0.4, 0.6)
        else:
            for k in range(4):
                p.rect(shade(c, 0.85), x0 + 5, y0 + 5 + k * 6, x1 - x0 - 10, 3.2, r=1)
        for x in ((x0 + x1) / 2 - 5,):
            p.rect(shade(c, 0.35), x, y1 + 1.2, 10, 2.4, r=1)                 # handle slot
        p.rect(lift(c, 0.4), x0 + 2, y0 + 0.6, x1 - x0 - 4, 1.0, r=0)
    return finish(p, -m, -m, None, None, None, WATER_SHADOW)


def floaters():
    got = CACHE.get("nh_floaters")
    if got:
        return got
    out = {
        "log": {n: make_log(n) for n in (2, 3, 4)},
        "pad": make_pads(),
        "boat": {n: [make_boat(n, s) for s in BOATS[n]] for n in (2, 3)},
        "crate": [make_crate(k) for k in ("wood", "fish", "orange")],
        "barge": {n: [make_barge(n, s) for s in BARGES[n]] for n in (4, 5)},
    }
    CACHE["nh_floaters"] = out
    return out
