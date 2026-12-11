"""Night Hop: ground tiles, cell items, houses / containers and the fox.

Everything is painted at daylight brightness; the game multiplies the scene
with a dark-blue light map and adds glows on top. Light comes from the
top-left (the moon), shadows fall down-right (finish() adds them).

tiles()  -> {style: [540x60 Surface, ...]}
items()  -> {name: [Spr, ...]}            anchor = top-left of the 60x60 cell
bigs()   -> {"house": {2: [...], 3: [...]}, "container": {2: [...], 3: [...]}}
fox()    -> {"frames": {(facing, blink, tail): Surface}, "pancake": Surface, "shadow": Surface}
All four build once and keep the result in CACHE.
"""
import math
import random

import pygame

from nh_const import W, CELL, CACHE, Pen, finish, shade, mix

ADD = pygame.BLEND_RGB_ADD
SUB = pygame.BLEND_RGB_SUB
TAU = math.pi * 2


def _has_display():
    return pygame.display.get_surface() is not None


def _opaque(surf):
    return surf.convert() if _has_display() else surf


def _alpha(surf):
    return surf.convert_alpha() if _has_display() else surf


def _done(spr):
    spr.img = _alpha(spr.img)
    spr.lights = [(n, int(round(x)), int(round(y))) for n, x, y in spr.lights]
    spr.emits = [(n, int(round(x)), int(round(y))) for n, x, y in spr.emits]
    return spr


# ======================================================================
# GROUND TILES
# ======================================================================
def _blotch(t, rnd, cell, amp, tint=(1.0, 1.0, 1.0)):
    """Soft large light/dark patches. The rows at the top and bottom edge get
    the same value in every tile, so stacked tiles meet without a seam."""
    gw, gh = W // cell + 4, CELL // cell + 4
    off = cell + cell // 2
    for flag in (ADD, SUB):
        g = pygame.Surface((gw, gh))
        for gx in range(gw):
            for gy in range(gh):
                y = (gy - 1) * cell
                v = amp * 0.3 if (y <= 0 or y >= CELL) else rnd.random() ** 1.4 * amp
                g.set_at((gx, gy), (int(v * tint[0]), int(v * tint[1]), int(v * tint[2])))
        t.blit(pygame.transform.smoothscale(g, (gw * cell, gh * cell)), (-off, -off), special_flags=flag)


def _grain(t, rnd, n, amp, y0=0, y1=CELL, tall=False, tint=(1, 1, 1)):
    """Fine speckle (lighter and darker dots) that keeps the colour underneath."""
    for _ in range(n):
        v = rnd.randint(2, amp)
        c = (int(v * tint[0]), int(v * tint[1]), int(v * tint[2]))
        r = (rnd.randrange(W), rnd.randrange(y0, y1), rnd.choice((1, 1, 2)), rnd.choice((1, 2)) if tall else 1)
        t.fill(c, r, special_flags=ADD if rnd.random() < 0.5 else SUB)


def _soft_stain(t, rnd, x, y, w, h, col, flag=SUB, blobs=5):
    """A soft irregular stain (oil, rust, wet patch) made of a few ellipses, blurred."""
    pad = 6
    s = pygame.Surface((w + pad * 2, h + pad * 2))
    s.fill((0, 0, 0))
    for i in range(blobs):
        k = 1.0 if i == 0 else rnd.uniform(0.35, 0.75)
        bw, bh = max(2, int(w * k)), max(2, int(h * k))
        bx = pad + (w - bw) // 2 + (0 if i == 0 else rnd.randint(-w // 3, w // 3))
        by = pad + (h - bh) // 2 + (0 if i == 0 else rnd.randint(-h // 3, h // 3))
        f = 0.55 if i == 0 else 0.45
        pygame.draw.ellipse(s, (int(col[0] * f), int(col[1] * f), int(col[2] * f)), (bx, by, bw, bh))
    sw, sh = s.get_size()
    small = pygame.transform.smoothscale(s, (max(1, sw // 3), max(1, sh // 3)))
    s = pygame.transform.smoothscale(small, (sw, sh))
    t.blit(s, (x - pad, y - pad), special_flags=flag)


def _supersampled(fill):
    big = pygame.Surface((W * 2, CELL * 2))
    big.fill(fill)
    return big


def _shrink(big):
    return pygame.transform.smoothscale(big, (W, CELL))


# ---------------------------------------------------------------- grass
def _grass(seed):
    rnd = random.Random(seed)
    base = (84, 158, 84)
    t = pygame.Surface((W, CELL))
    t.fill(base)
    _blotch(t, rnd, 20, 22, (0.55, 1.0, 0.5))
    _grain(t, rnd, 2200, 14, tint=(0.7, 1.0, 0.6))
    dark, mid, light, pale = (50, 118, 58), (100, 178, 88), (132, 200, 106), (162, 214, 120)
    for _ in range(330):                  # blades
        x, y = rnd.randrange(W), rnd.randrange(5, CELL - 1)
        c = rnd.choice((dark, dark, mid, light, light, pale))
        pygame.draw.line(t, c, (x, y), (x + rnd.randint(-2, 2), y - rnd.randint(2, 5)))
    for _ in range(rnd.randint(4, 8)):    # clover clumps
        x, y = rnd.randrange(10, W - 10), rnd.randrange(10, CELL - 10)
        for i in range(3):
            a = i * TAU / 3 + 0.4
            pygame.draw.circle(t, (66, 140, 70), (int(x + math.cos(a) * 2.5), int(y + math.sin(a) * 2.5)), 2)
        pygame.draw.circle(t, (110, 186, 100), (x - 1, y - 1), 1)
    cols = ((255, 255, 250), (255, 226, 92), (250, 150, 196), (196, 170, 255))
    for _ in range(rnd.randint(3, 7)):    # tiny flowers
        x, y = rnd.randrange(8, W - 8), rnd.randrange(9, CELL - 9)
        c = rnd.choice(cols)
        pygame.draw.line(t, (50, 118, 58), (x, y + 1), (x + 1, y + 4))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            t.fill(c, (x + dx * 2, y + dy * 2, 2, 2))
        t.fill((255, 196, 60), (x, y, 2, 2))
    for _ in range(rnd.randint(4, 10)):   # single dandelion dots
        t.fill((255, 222, 80), (rnd.randrange(W), rnd.randrange(6, CELL - 6), 2, 2))
    return t


# ---------------------------------------------------------------- bricks
_BRICK = [(170, 86, 66), (156, 76, 62), (182, 100, 74), (146, 78, 70), (164, 92, 80), (176, 82, 60)]


def _brick_one(b, x, y, w, h, col, k=2):
    """One paver on a 2x surface: x,y,w,h in real px."""
    X, Y, Wd, Hd = round(x * k), round(y * k), round(w * k), round(h * k)
    pygame.draw.rect(b, shade(col, 0.78), (X + 1, Y + 1, Wd - 1, Hd - 1), border_radius=2)
    pygame.draw.rect(b, shade(col, 1.12), (X + 1, Y + 1, Wd - 3, Hd - 3), border_radius=2)
    pygame.draw.rect(b, col, (X + 2, Y + 2, Wd - 4, Hd - 4), border_radius=1)


def _brick(seed, kind, palette_k=1.0):
    rnd = random.Random(seed)
    joint = (96, 70, 68)
    b = _supersampled(joint)
    pal = [shade(c, palette_k) for c in _BRICK]
    if kind == "herring":
        u = 7.5
        for k in range(-3, 11):
            for m in range(-6, 22):
                hx, hy = k + 4 * m, k
                _brick_one(b, hx * u, hy * u, 2 * u, u, mix(rnd.choice(pal), (150, 120, 110), rnd.uniform(0, 0.15)))
                vx, vy = k + 2 + 4 * m, k - 1
                _brick_one(b, vx * u, vy * u, u, 2 * u, mix(rnd.choice(pal), (150, 120, 110), rnd.uniform(0, 0.15)))
    else:   # stretcher bond, 20x10
        for row in range(6):
            off = -10 if row % 2 else 0
            for i in range(29):
                _brick_one(b, off + i * 20, row * 10, 20, 10, mix(rnd.choice(pal), (150, 120, 110), rnd.uniform(0, 0.15)))
    t = _shrink(b)
    _grain(t, rnd, 900, 10)
    _blotch(t, rnd, 30, 10)
    return t


# ---------------------------------------------------------------- gravel / ballast
def _stones(b, rnd, n, pal, smin=2.0, smax=5.0, y0=0.0, y1=CELL):
    for _ in range(n):
        w = rnd.uniform(smin, smax)
        h = w * rnd.uniform(0.6, 0.9)
        x, y = rnd.uniform(-3, W), rnd.uniform(y0 - 1, y1 - h + 1)
        c = rnd.choice(pal)
        X, Y, Wd, Hd = int(x * 2), int(y * 2), max(2, int(w * 2)), max(2, int(h * 2))
        pygame.draw.ellipse(b, shade(c, 0.7), (X + 1, Y + 1, Wd, Hd))
        pygame.draw.ellipse(b, c, (X, Y, Wd, Hd))
        pygame.draw.ellipse(b, shade(c, 1.2), (X + 1, Y + 1, max(1, Wd // 2), max(1, Hd // 2)))


def _gravel(seed):
    rnd = random.Random(seed)
    b = _supersampled((100, 94, 90))
    pal = [(150, 142, 134), (134, 124, 116), (168, 158, 146), (124, 120, 124), (156, 138, 120), (112, 106, 106)]
    _stones(b, rnd, 4200, pal, 2.4, 5.0)
    t = _shrink(b)
    _blotch(t, rnd, 30, 14, (1.0, 0.95, 0.85))
    for _ in range(rnd.randint(1, 3)):   # the odd weed tuft
        x, y = rnd.randrange(10, W - 10), rnd.randrange(12, CELL - 12)
        for i in range(5):
            pygame.draw.line(t, (86, 140, 70), (x, y), (x + rnd.randint(-4, 4), y - rnd.randint(2, 5)))
    return t


# ---------------------------------------------------------------- plaza
def _plaza(seed, kind):
    rnd = random.Random(seed)
    base = (176, 172, 180)
    t = pygame.Surface((W, CELL))
    t.fill(shade(base, 0.72))
    if kind == 0:     # 60x30 slabs, rows offset by 30
        slabs = [(x + (30 if r else 0), r * 30, 60, 30) for r in range(2) for x in range(-60, W + 60, 60)]
    elif kind == 1:   # 30x30 squares, two tones in a loose pattern
        slabs = [(x, y, 30, 30) for y in (0, 30) for x in range(0, W, 30)]
    else:             # 90x30 long slabs
        slabs = [(x + (45 if r else 0), r * 30, 90, 30) for r in range(2) for x in range(-90, W + 90, 90)]
    for i, (x, y, w, h) in enumerate(slabs):
        c = mix(base, (196, 190, 196), rnd.uniform(0, 0.6))
        c = shade(c, rnd.uniform(0.95, 1.04))
        if kind == 1 and (x // 30 + y // 30) % 2 == 0:
            c = shade(mix(c, (150, 150, 170), 0.5), 0.92)
        if kind == 0 and (x // 60) % 4 == 1 and y == 0:
            c = shade(c, 0.9)
        t.fill(c, (x + 1, y + 1, w - 1, h - 1))
        t.fill(shade(c, 1.07), (x + 1, y + 1, w - 1, 1))
        t.fill(shade(c, 1.05), (x + 1, y + 1, 1, h - 1))
        t.fill(shade(c, 0.92), (x + 1, y + h - 1, w - 1, 1))
    _grain(t, rnd, 2600, 12)
    for _ in range(140):                  # terrazzo flecks
        c = rnd.choice(((210, 206, 214), (120, 118, 130), (186, 170, 170)))
        t.fill(c, (rnd.randrange(W), rnd.randrange(1, CELL - 1), 1, 1))
    _blotch(t, rnd, 30, 8)
    for _ in range(rnd.randint(1, 2)):    # a gum spot or wet mark
        _soft_stain(t, rnd, rnd.randrange(20, W - 40), rnd.randrange(10, 40), rnd.randint(8, 18),
                    rnd.randint(5, 9), (24, 24, 24))
    return t


# ---------------------------------------------------------------- quay
def _quay(seed):
    rnd = random.Random(seed)
    base = (152, 150, 144)
    t = pygame.Surface((W, CELL))
    t.fill(base)
    _blotch(t, rnd, 20, 16, (1.0, 1.0, 0.95))
    _grain(t, rnd, 3200, 16, tall=True)
    for _ in range(260):                  # little pits in the concrete
        x, y = rnd.randrange(W), rnd.randrange(2, CELL - 2)
        t.fill((112, 110, 106), (x, y, 1, 1))
        t.fill((176, 174, 168), (x - 1, y - 1, 1, 1))
    x = rnd.randint(-80, -10)
    while x < W:                          # slab joints (tar-filled)
        t.fill((70, 68, 70), (x, 0, 2, CELL))
        t.fill((180, 178, 172), (x + 2, 0, 1, CELL))
        x += rnd.choice((90, 108, 120))
    t.fill((74, 72, 74), (0, 0, W, 1))
    t.fill((176, 174, 168), (0, 1, W, 1))
    for _ in range(rnd.randint(2, 4)):    # oil stains
        w = rnd.randint(14, 34)
        _soft_stain(t, rnd, rnd.randrange(0, W - w), rnd.randrange(6, 40), w, rnd.randint(8, 16), (70, 70, 68))
    for _ in range(rnd.randint(2, 4)):    # rust marks
        w = rnd.randint(4, 10)
        _soft_stain(t, rnd, rnd.randrange(0, W - w), rnd.randrange(6, 36), w, rnd.randint(10, 20),
                    (12, 50, 76), blobs=3)
    for _ in range(rnd.randint(1, 2)):    # a rusty iron plate with bolts
        x, y = rnd.randrange(20, W - 40), rnd.randrange(14, 34)
        t.fill((96, 84, 76), (x, y, 16, 12))
        t.fill((140, 96, 70), (x + 1, y + 1, 14, 10))
        t.fill((118, 80, 60), (x + 2, y + 6, 12, 4))
        for bx, by in ((x + 2, y + 2), (x + 12, y + 2), (x + 2, y + 8), (x + 12, y + 8)):
            t.fill((186, 140, 104), (bx, by, 2, 2))
    if rnd.random() < 0.6:                # faded yellow paint dashes
        y = rnd.choice((8, 48))
        for x in range(rnd.randint(0, 40), W, 60):
            t.fill((214, 186, 90), (x, y, 26, 3))
        _grain(t, rnd, 600, 30, y, y + 3)
    return t


# ---------------------------------------------------------------- asphalt and friends
def _asphalt_base(rnd, base, tracks=True, n=3800):
    t = pygame.Surface((W, CELL))
    t.fill(base)
    _blotch(t, rnd, 20, 12)
    _grain(t, rnd, n, 18)
    for _ in range(420):                  # light chips of stone in the mix
        t.fill((22, 22, 22), (rnd.randrange(W), rnd.randrange(CELL), 1, 1), special_flags=ADD)
    if tracks:                            # tyre-worn bands
        for y in (13, 37):
            t.fill((5, 5, 5), (0, y, W, 10), special_flags=SUB)
            t.fill((3, 3, 3), (0, y + 2, W, 6), special_flags=SUB)
    return t


def _crack(t, rnd, col):
    x, y = rnd.randrange(20, W - 20), rnd.randrange(8, CELL - 8)
    pts = [(x, y)]
    a = rnd.uniform(0, TAU)
    for _ in range(rnd.randint(6, 14)):
        a += rnd.uniform(-0.9, 0.9)
        x += math.cos(a) * rnd.uniform(3, 7)
        y = max(5, min(CELL - 5, y + math.sin(a) * rnd.uniform(2, 5)))
        pts.append((x, y))
    pygame.draw.lines(t, col, False, pts)
    if len(pts) > 5 and rnd.random() < 0.7:     # a side branch
        i = rnd.randrange(2, len(pts) - 2)
        x, y = pts[i]
        b = [(x, y)]
        for _ in range(rnd.randint(2, 5)):
            x += rnd.uniform(-5, 5)
            y = max(5, min(CELL - 5, y + rnd.uniform(-4, 4)))
            b.append((x, y))
        pygame.draw.lines(t, col, False, b)


def _manhole(t, rnd, x, y, base):
    pygame.draw.circle(t, shade(base, 0.62), (x + 1, y + 1), 11)
    pygame.draw.circle(t, shade(base, 1.2), (x, y), 11)
    pygame.draw.circle(t, (112, 108, 112), (x, y), 9)
    for i in range(-6, 7, 3):             # raised grid pattern
        pygame.draw.line(t, (92, 90, 96), (x + i, y - 7), (x + i, y + 7))
        pygame.draw.line(t, (92, 90, 96), (x - 7, y + i), (x + 7, y + i))
    pygame.draw.arc(t, (156, 154, 160), (x - 9, y - 9, 18, 18), 1.4, 3.3, 1)
    pygame.draw.circle(t, (80, 78, 84), (x, y), 9, 1)


def _asphalt(seed, variant):
    rnd = random.Random(seed)
    base = (104, 106, 122)
    t = _asphalt_base(rnd, base)
    for _ in range(variant + 1):          # cut-in repair patches
        w, h = rnd.randint(40, 110), rnd.randint(16, 34)
        x, y = rnd.randrange(0, W - w), rnd.randrange(6, CELL - 6 - h)
        t.fill((7, 7, 8), (x, y, w, h), special_flags=SUB)
        pygame.draw.rect(t, shade(base, 0.84), (x, y, w, h), 1)
        pygame.draw.line(t, shade(base, 1.06), (x + 1, y + h), (x + w, y + h))
    for _ in range(2 + variant):
        _crack(t, rnd, shade(base, 0.55))
    if variant == 1:
        _manhole(t, rnd, rnd.randrange(60, W - 60), 30, base)
    if variant == 2:                      # a dark tar seal snake
        x, y = rnd.randrange(40, 200), rnd.randrange(14, 46)
        pts = [(x + i * 6, y + math.sin(i * 0.7) * 3 + rnd.uniform(-1, 1)) for i in range(30)]
        pygame.draw.lines(t, shade(base, 0.5), False, pts, 2)
    for _ in range(rnd.randint(1, 3)):
        _soft_stain(t, rnd, rnd.randrange(0, W - 30), rnd.randrange(12, 36), rnd.randint(12, 26),
                    rnd.randint(6, 12), (40, 41, 47))
    return t


def _cobble(seed, tint=1.0):
    rnd = random.Random(seed)
    gap = (62, 58, 64)
    b = _supersampled(gap)
    pal = [(140, 134, 140), (152, 142, 134), (126, 124, 138), (162, 152, 146), (120, 114, 122), (146, 140, 150)]
    pal = [shade(c, tint) for c in pal]
    for row in range(6):
        y = row * 10
        x = -rnd.uniform(0, 12)
        while x < W:
            w = rnd.uniform(9, 13.5)
            c = shade(rnd.choice(pal), rnd.uniform(0.92, 1.06))
            jx, jy = rnd.uniform(-0.4, 0.4), rnd.uniform(-0.5, 0.5)
            X, Y = int((x + 0.6 + jx) * 2), int((y + 0.7 + jy) * 2)
            Wd, Hd = int((w - 1.4) * 2), int(8.6 * 2)
            pygame.draw.rect(b, shade(c, 0.66), (X + 2, Y + 2, Wd, Hd), border_radius=7)
            pygame.draw.rect(b, c, (X, Y, Wd, Hd), border_radius=7)
            pygame.draw.rect(b, shade(c, 1.16), (X + 2, Y + 2, Wd - 8, Hd - 9), border_radius=5)
            pygame.draw.rect(b, c, (X + 4, Y + 4, Wd - 9, Hd - 9), border_radius=5)
            x += w
    t = _shrink(b)
    _grain(t, rnd, 1200, 10)
    _blotch(t, rnd, 30, 10)
    return t


def _bike_symbol(col=(236, 234, 228)):
    """A painted bicycle (side view) facing right, ~34x20, with worn paint."""
    p = Pen(36, 22)
    for cx in (8, 27):
        p.circ(col, cx, 13, 7, width=1.6)
    p.line(col, (8, 13), (15, 13), 1.6)
    p.line(col, (15, 13), (23, 6), 1.6)
    p.line(col, (12, 6), (23, 6), 1.6)
    p.line(col, (12, 6), (15, 13), 1.6)
    p.line(col, (8, 13), (12, 6), 1.6)
    p.line(col, (23, 6), (27, 13), 1.6)
    p.line(col, (22, 3), (23, 6), 1.6)
    p.line(col, (20, 3), (25, 2.5), 1.6)
    p.line(col, (10, 4.5), (15, 4.5), 2.0)
    return p.done()


def _bike(seed):
    rnd = random.Random(seed)
    base = (178, 82, 72)
    t = pygame.Surface((W, CELL))
    t.fill(base)
    _blotch(t, rnd, 20, 14, (1.0, 0.7, 0.65))
    _grain(t, rnd, 3800, 18, tint=(1.0, 0.8, 0.78))
    for _ in range(300):
        t.fill((20, 14, 12), (rnd.randrange(W), rnd.randrange(CELL), 1, 1), special_flags=ADD)
    for y in (14, 38):
        t.fill((6, 4, 4), (0, y, W, 8), special_flags=SUB)
    sym = _bike_symbol()
    flip = pygame.transform.flip(sym, True, False)
    start = rnd.choice((70, 100, 130))
    for i, x in enumerate(range(start, W, 180)):
        img = (sym if (i + seed) % 2 == 0 else flip).copy()
        for _ in range(26):               # worn paint
            img.fill((0, 0, 0, 0), (rnd.randrange(36), rnd.randrange(22), rnd.randint(1, 3), rnd.randint(1, 2)))
        img.set_alpha(215)
        t.blit(img, (x - 18, 30 - 12))
    for _ in range(2):
        _crack(t, rnd, shade(base, 0.62))
    return t


def _tram(seed):
    rnd = random.Random(seed)
    base = (104, 106, 120)
    t = _asphalt_base(rnd, base, tracks=False)
    for y in (17, 43):
        t.fill((6, 6, 4), (0, y - 6, W, 13), special_flags=SUB)      # re-laid strip around the rail
        pygame.draw.line(t, shade(base, 0.62), (0, y - 6), (W, y - 6))
        pygame.draw.line(t, shade(base, 0.62), (0, y + 7), (W, y + 7))
        t.fill((74, 76, 88), (0, y - 2, W, 1))                       # rail: outer edge
        t.fill((206, 210, 222), (0, y - 1, W, 2))                    # running head
        t.fill((240, 244, 252), (0, y - 1, W, 1))
        t.fill((34, 34, 44), (0, y + 1, W, 2))                       # the groove
        t.fill((160, 164, 178), (0, y + 3, W, 1))                    # guard lip
        t.fill((70, 72, 84), (0, y + 4, W, 1))
        for x in range(rnd.randint(20, 160), W, 180):                # weld joints
            t.fill((150, 152, 164), (x, y - 1, 2, 2))
    for _ in range(3):
        _crack(t, rnd, shade(base, 0.58))
    return t


def _rail(seed, rusty=False):
    rnd = random.Random(seed)
    b = _supersampled((96, 86, 82))
    pal = [(140, 128, 120), (124, 114, 108), (158, 146, 134), (112, 106, 108), (132, 118, 104)]
    _stones(b, rnd, 1700, pal, 2.2, 5.0)
    t = _shrink(b)
    _blotch(t, rnd, 30, 12)
    x = rnd.randint(2, 10)
    wood = (118, 86, 64) if not rusty else (104, 80, 66)
    while x < W:                          # sleepers
        w = 10
        top, bot = 7 + rnd.randint(-1, 1), 53 + rnd.randint(-1, 1)
        c = shade(wood, rnd.uniform(0.88, 1.08))
        t.fill((58, 50, 50), (x + 2, top + 2, w, bot - top))                # shade in the ballast
        t.fill(c, (x, top, w, bot - top))
        t.fill(shade(c, 1.2), (x, top, 2, bot - top))
        t.fill(shade(c, 0.78), (x + w - 2, top, 2, bot - top))
        for _ in range(3):                                                    # wood grain
            gx = x + rnd.randint(2, w - 3)
            pygame.draw.line(t, shade(c, 0.82), (gx, top + rnd.randint(2, 10)), (gx, bot - rnd.randint(2, 10)))
        t.fill(shade(c, 0.7), (x, bot - 2, w, 2))
        for y in (19, 41):                                                    # tie plates + bolts
            t.fill((70, 66, 70), (x - 1, y - 4, w + 2, 9))
            t.fill((110, 104, 108), (x - 1, y - 4, w + 2, 1))
            t.fill((150, 146, 150), (x + 1, y - 3, 2, 2))
            t.fill((150, 146, 150), (x + w - 3, y + 2, 2, 2))
        x += 22
    for y in (19, 41):                    # the rails
        t.fill((40, 36, 44), (0, y + 3, W, 2))
        t.fill((86, 88, 100) if not rusty else (120, 84, 66), (0, y - 3, W, 6))
        t.fill((120, 122, 136) if not rusty else (146, 104, 80), (0, y - 3, W, 1))
        t.fill((204, 210, 224), (0, y - 1, W, 2))
        t.fill((244, 248, 255), (0, y - 1, W, 1))
        for jx in range(rnd.randint(30, 200), W, 240):                        # fishplates
            t.fill((70, 70, 80), (jx, y - 3, 12, 6))
            t.fill((40, 40, 48), (jx + 6, y - 1, 1, 2))
    return t


# ---------------------------------------------------------------- water
def _water(seed, base, streak, extra=None):
    rnd = random.Random(seed)
    t = pygame.Surface((W, CELL))
    t.fill(base)
    _blotch(t, rnd, 30, 12, (0.6, 0.9, 1.0))
    for _ in range(110):                  # long calm streaks
        x, y = rnd.randrange(-40, W), rnd.randrange(3, CELL - 3)
        w = rnd.randint(14, 70)
        t.fill(streak, (x, y, w, 1), special_flags=ADD if rnd.random() < 0.55 else SUB)
    _grain(t, rnd, 900, 6, tint=(0.6, 0.9, 1.0))
    if extra:
        extra(t, rnd)
    return t


def _duckweed(t, rnd):
    for _ in range(rnd.randint(4, 8)):
        x, y = rnd.randrange(10, W - 10), rnd.randrange(8, CELL - 8)
        for _ in range(rnd.randint(4, 12)):
            t.fill((88, 150, 70), (x + rnd.randint(-8, 8), y + rnd.randint(-3, 3), 2, 1))
    for _ in range(rnd.randint(1, 3)):    # a floating leaf
        x, y = rnd.randrange(10, W - 10), rnd.randrange(10, CELL - 10)
        pygame.draw.ellipse(t, (150, 120, 60), (x, y, 5, 3))


def _oil(t, rnd):
    for _ in range(rnd.randint(3, 5)):    # faint oily sheen bands
        x, y = rnd.randrange(-20, W - 60), rnd.randrange(10, 44)
        w, h = rnd.randint(40, 110), rnd.randint(6, 12)
        s = pygame.Surface((w, h))
        s.fill((0, 0, 0))
        for i, c in enumerate(((10, 0, 12), (0, 8, 8), (8, 8, 0))):
            pygame.draw.ellipse(s, c, (i * 3, i * 2, w - i * 6, max(2, h - i * 4)), 2)
        s = pygame.transform.smoothscale(pygame.transform.smoothscale(s, (max(1, w // 2), max(1, h // 2))), (w, h))
        t.blit(s, (x, y), special_flags=ADD)


def tiles():
    got = CACHE.get("art:tiles")
    if got is not None:
        return got
    out = {
        "grass": [_grass(11), _grass(12), _grass(13)],
        "brick": [_brick(21, "herring"), _brick(22, "stretch"), _brick(23, "herring", 0.92)],
        "gravel": [_gravel(31), _gravel(32)],
        "plaza": [_plaza(41, 0), _plaza(42, 1), _plaza(43, 2)],
        "quay": [_quay(51), _quay(52), _quay(53)],
        "asphalt": [_asphalt(61, 0), _asphalt(62, 1), _asphalt(63, 2)],
        "cobble": [_cobble(71), _cobble(72, 0.95), _cobble(73, 1.04)],
        "bike": [_bike(81), _bike(82)],
        "tram": [_tram(91), _tram(92)],
        "rail": [_rail(101), _rail(102, True)],
        "creek": [_water(111, (44, 112, 100), (8, 12, 10), _duckweed), _water(112, (44, 112, 100), (8, 12, 10), _duckweed)],
        "canal": [_water(121, (36, 88, 128), (7, 10, 12)), _water(122, (36, 88, 128), (7, 10, 12))],
        "harbour": [_water(131, (24, 42, 70), (6, 7, 10), _oil), _water(132, (24, 42, 70), (6, 7, 10), _oil)],
    }
    out = {k: [_opaque(s) for s in v] for k, v in out.items()}
    CACHE["art:tiles"] = out
    return out


# ======================================================================
# CELL ITEMS
# ======================================================================
def _put(p, bx, by, gx=30, gy=50, lights=(), emits=(), shadow=(3, 6, 120, 3)):
    """Finish a Pen whose ground point (bx, by) should land on cell point (gx, gy).
    lights / emits are given in PEN coordinates and moved to cell coordinates."""
    ox, oy = gx - bx, gy - by
    li = [(n, x + ox, y + oy) for n, x, y in lights]
    em = [(n, x + ox, y + oy) for n, x, y in emits]
    return _done(finish(p, ox, oy, li, em, None, shadow))


def _canopy(p, rnd, blobs, cols, dabs=44, dab_r=(1.3, 2.3), sprinkle=None):
    d0, c1, c2, c3 = cols
    for bx, by, r in blobs:
        p.circ(d0, bx + 1.0, by + 1.6, r + 0.8)
    for bx, by, r in blobs:
        p.circ(c1, bx, by, r)
    for bx, by, r in blobs:
        p.circ(c2, bx - r * 0.2, by - r * 0.26, r * 0.7)
    for bx, by, r in blobs:
        p.circ(c3, bx - r * 0.36, by - r * 0.44, r * 0.32)
    for _ in range(dabs):                 # leaf clumps: lit on the moon side, dark on the other
        bx, by, r = rnd.choice(blobs)
        a = rnd.uniform(0, TAU)
        d = rnd.uniform(0.15, 0.85) * (r - 2)
        x, y = bx + math.cos(a) * d, by + math.sin(a) * d
        lit = -(math.cos(a) * 0.6 + math.sin(a) * 0.8) * d / r
        col = c3 if lit > 0.35 else (d0 if lit < -0.3 else (c2 if lit > 0 else c1))
        p.circ(col, x, y, rnd.uniform(*dab_r))
    if sprinkle:
        cs, n = sprinkle
        for _ in range(n):
            bx, by, r = rnd.choice(blobs)
            a = rnd.uniform(0, TAU)
            d = rnd.uniform(0, r - 2.5)
            x, y = bx + math.cos(a) * d, by + math.sin(a) * d
            c = rnd.choice(cs)
            p.circ(shade(c, 0.8), x + 0.4, y + 0.5, 1.4)
            p.circ(c, x, y, 1.2)


def _trunk(p, x, top, bot, w=8, col=(96, 64, 44)):
    p.ell(shade(col, 0.7), x - w * 0.9, bot - 3, w * 1.8, 6)           # root flare
    p.rect(col, x - w / 2, top, w, bot - top, r=2)
    p.rect(shade(col, 1.3), x - w / 2 + 1, top, 2, bot - top - 1)
    p.rect(shade(col, 0.72), x + w / 2 - 2, top, 2, bot - top)


_GREENS = {
    "oak": ((28, 84, 52), (46, 124, 66), (74, 160, 80), (128, 200, 104)),
    "lime": ((44, 104, 50), (80, 156, 66), (118, 190, 78), (176, 224, 112)),
    "deep": ((22, 70, 62), (36, 106, 82), (60, 142, 96), (106, 186, 120)),
    "blossom": ((150, 72, 112), (214, 118, 160), (240, 160, 196), (255, 214, 232)),
    "pine": ((18, 64, 52), (30, 96, 68), (50, 128, 80), (92, 166, 102)),
}


def _tree(seed, kind):
    rnd = random.Random(seed)
    p = Pen(78, 108)
    cx, base = 39, 98
    if kind == "pine":
        _trunk(p, cx, 80, base, 7)
        d0, c1, c2, c3 = _GREENS["pine"]
        for i in range(5):                # stacked star-shaped tiers
            ty = 76 - i * 12
            r = 27 - i * 5
            n = 11 - i
            for col, dx, dy, k in ((d0, 1.2, 2.0, 1.0), (c1, 0, 0, 0.94), (c2, -r * 0.16, -r * 0.2, 0.62),
                                   (c3, -r * 0.3, -r * 0.34, 0.28)):
                pts = []
                for j in range(n * 2):
                    a = j * math.pi / n + i * 0.3
                    rr = r * k * (1.0 if j % 2 == 0 else 0.72)
                    pts.append((cx + dx + math.cos(a) * rr, ty + dy + math.sin(a) * rr * 0.78))
                p.poly(col, pts)
        return _put(p, cx, base, 30, 52, shadow=(6, 10, 110, 4))
    _trunk(p, cx, 66, base, 8 if kind != "blossom" else 7, (96, 64, 44) if kind != "blossom" else (86, 58, 52))
    cy = 46
    blobs = [(cx, cy, 21)]
    for i in range(6):
        a = i * TAU / 6 + rnd.uniform(-0.3, 0.3)
        d = rnd.uniform(14, 18)
        blobs.append((cx + math.cos(a) * d, cy + math.sin(a) * d * 0.82, rnd.uniform(11, 14.5)))
    blobs.sort(key=lambda b: b[1])
    sprinkle = None
    if kind == "blossom":
        sprinkle = (((255, 255, 255), (255, 236, 246)), 34)
    elif kind == "lime":
        sprinkle = (((210, 236, 140),), 10)
    _canopy(p, rnd, blobs, _GREENS[kind], 50, sprinkle=sprinkle)
    return _put(p, cx, base, 30, 52, shadow=(6, 10, 110, 4))


def _bush(seed, kind):
    rnd = random.Random(seed)
    p = Pen(66, 54)
    cx, base = 33, 46
    blobs = [(cx - 12, base - 14, 13), (cx + 12, base - 14, 13), (cx, base - 22, 15), (cx - 3, base - 11, 12)]
    blobs = [(x + rnd.uniform(-1.5, 1.5), y + rnd.uniform(-1.5, 1.5), r) for x, y, r in blobs]
    cols = _GREENS["oak"] if kind != "flower" else _GREENS["deep"]
    sprinkle = None
    if kind == "berry":
        sprinkle = (((236, 64, 96), (220, 40, 80)), 10)
    elif kind == "flower":
        sprinkle = (((255, 255, 250), (255, 240, 200)), 18)
    _canopy(p, rnd, blobs, cols, 30, (1.1, 1.9), sprinkle=sprinkle)
    return _put(p, cx, base, 30, 50, shadow=(4, 7, 110, 3))


def _rock(seed, mossy):
    rnd = random.Random(seed)
    p = Pen(56, 44)
    cx, base = 28, 38
    side, top, lit = (88, 92, 112), (132, 136, 156), (170, 174, 192)
    outline = [(cx - 22, base - 2), (cx - 19, base - 18), (cx - 6, base - 28), (cx + 10, base - 26),
               (cx + 21, base - 14), (cx + 22, base - 2), (cx + 6, base + 2)]
    p.poly(shade(side, 0.8), [(x + 0.6, y + 0.8) for x, y in outline])
    p.poly(side, outline)
    upper = [(cx - 19, base - 18), (cx - 6, base - 28), (cx + 10, base - 26), (cx + 21, base - 14),
             (cx + 8, base - 9), (cx - 12, base - 10)]
    p.poly(top, upper)
    p.poly(lit, [(cx - 19, base - 18), (cx - 6, base - 28), (cx + 2, base - 24), (cx - 10, base - 13)])
    p.line(shade(side, 0.75), (cx + 8, base - 9), (cx + 6, base + 1), 1)
    p.line(shade(top, 0.8), (cx + 2, base - 24), (cx + 8, base - 9), 0.8)
    for _ in range(14):
        x, y = cx + rnd.uniform(-16, 16), base + rnd.uniform(-20, -4)
        p.circ(shade(top, rnd.uniform(0.86, 1.1)), x, y, 0.8)
    if mossy:
        for _ in range(22):
            x, y = cx + rnd.uniform(-16, 4), base + rnd.uniform(-26, -14)
            p.circ(rnd.choice(((86, 150, 70), (110, 172, 80), (70, 128, 62))), x, y, rnd.uniform(1.2, 2.4))
    else:                                 # a smaller pebble next to it
        p.ell(shade(side, 0.8), cx + 15, base - 3, 10, 7)
        p.ell(top, cx + 15, base - 4, 9, 6)
        p.ell(lit, cx + 16, base - 4, 4, 3)
    return _put(p, cx, base, 30, 46)


def _flowers(seed, kind):
    rnd = random.Random(seed)
    p = Pen(58, 46)
    leaf, leaf2 = (46, 120, 62), (78, 160, 76)
    for _ in range(26):                   # leaves
        x, y = rnd.uniform(6, 52), rnd.uniform(14, 40)
        p.ell(shade(leaf, 0.8), x - 2 + 0.6, y - 4 + 0.8, 4, 8)
        p.ell(rnd.choice((leaf, leaf2)), x - 2, y - 4, 4, 8)
    spots = [(rnd.uniform(8, 50), rnd.uniform(10, 36)) for _ in range(16)]
    spots.sort(key=lambda s: s[1])
    for x, y in spots:
        if kind == 0:                     # tulips
            c = rnd.choice(((236, 52, 70), (255, 196, 40), (250, 110, 150), (255, 140, 40)))
            p.line(leaf, (x, y), (x, y + 6), 1)
            p.ell(shade(c, 0.72), x - 3, y - 3.4, 6.4, 7)
            p.ell(c, x - 3.2, y - 4, 6, 6.4)
            p.poly(shade(c, 1.25), [(x - 2.4, y - 3.6), (x - 0.4, y - 1), (x - 1.6, y + 1)])
            p.circ(shade(c, 0.6), x, y - 3.8, 0.8)
        else:                             # daisies and lavender
            if rnd.random() < 0.5:
                for i in range(6):
                    a = i * TAU / 6
                    p.circ((250, 250, 255), x + math.cos(a) * 2.4, y + math.sin(a) * 2.0, 1.4)
                p.circ((255, 200, 50), x, y, 1.3)
            else:
                for i in range(5):
                    p.circ((150, 110, 220) if i % 2 else (176, 140, 240), x, y - i * 1.6, 1.5 - i * 0.15)
    return _put(p, 29, 42, 30, 50, shadow=(2, 3, 90, 2))


def _bench(seed, kind):
    p = Pen(60, 44)
    if kind == 0:
        wood, iron = (176, 118, 70), (50, 54, 64)
    else:
        wood, iron = (56, 120, 86), (40, 44, 52)
    x0, x1 = 4, 56
    p.rect(iron, x0 + 3, 34, 3, 9)          # legs
    p.rect(iron, x1 - 6, 34, 3, 9)
    p.rect(shade(iron, 0.8), x0 + 5, 31, 2, 6)
    p.rect(shade(iron, 0.8), x1 - 4, 31, 2, 6)
    for i, y in enumerate((4, 9)):          # backrest slats
        p.rect(shade(wood, 0.68), x0, y + 1.2, x1 - x0, 4.2, r=1)
        p.rect(wood, x0, y, x1 - x0, 4, r=1)
        p.rect(shade(wood, 1.18), x0 + 1, y, x1 - x0 - 2, 1)
    p.rect(iron, x0 + 2, 3, 3, 14)          # backrest uprights
    p.rect(iron, x1 - 5, 3, 3, 14)
    for y in (17, 22.5, 28):                 # seat slats
        p.rect(shade(wood, 0.66), x0, y + 1.4, x1 - x0, 5, r=1)
        p.rect(wood, x0, y, x1 - x0, 4.8, r=1)
        p.rect(shade(wood, 1.2), x0 + 1, y, x1 - x0 - 2, 1.2)
        p.line(shade(wood, 0.82), (x0 + 18, y + 2.4), (x0 + 30, y + 2.4), 0.5)
    for x in (x0 - 1, x1 - 3):               # armrests
        p.rect(shade(iron, 0.7), x + 0.5, 13, 4, 21, r=2)
        p.rect(iron, x, 12, 4, 20, r=2)
        p.rect(shade(iron, 1.8), x + 0.6, 13, 1, 17)
    return _put(p, 30, 42, 30, 48, shadow=(3, 6, 110, 3))


def _lamp():
    p = Pen(34, 124)
    cx, base = 17, 116
    iron, hi = (44, 60, 62), (96, 124, 124)
    p.ell(shade(iron, 0.7), cx - 8, base - 4, 16, 7)
    p.rect(iron, cx - 6, base - 12, 12, 10, r=2)          # foot
    p.rect(hi, cx - 5, base - 12, 2, 9)
    p.rect(iron, cx - 4, base - 18, 8, 7, r=1)
    p.rect(iron, cx - 2.2, 36, 4.4, base - 52)            # pole
    p.rect(hi, cx - 1.8, 36, 1.3, base - 54)
    p.rect(iron, cx - 3.5, 34, 7, 4, r=1)
    p.poly(iron, [(cx - 3, 34), (cx + 3, 34), (cx + 7, 27), (cx - 7, 27)])   # lantern bottom
    p.poly((255, 236, 176), [(cx - 7, 27), (cx + 7, 27), (cx + 9, 13), (cx - 9, 13)])   # glass
    p.poly((255, 250, 224), [(cx - 4, 26), (cx + 4, 26), (cx + 5, 15), (cx - 5, 15)])
    p.line(iron, (cx, 27), (cx, 13), 1)
    p.line(iron, (cx - 7, 27), (cx - 9, 13), 1)
    p.line(iron, (cx + 7, 27), (cx + 9, 13), 1)
    p.poly(iron, [(cx - 11, 13), (cx + 11, 13), (cx + 5, 6), (cx - 5, 6)])   # cap
    p.poly(hi, [(cx - 11, 13), (cx - 5, 6), (cx - 3, 6), (cx - 8, 13)])
    p.circ(iron, cx, 4.5, 2.2)
    p.circ(hi, cx - 0.6, 3.8, 0.8)
    return _put(p, cx, base, 30, 50, lights=[("lamp", cx, base - 12)], emits=[("bulb", cx, 20)],
                shadow=(4, 7, 110, 3))


def _wheel_bike(p, x, y, frame, ln=38):
    """A parked bike seen from above at a slant, facing right, back wheel at x."""
    tyre = (34, 34, 40)
    for wx in (x, x + ln - 14):
        p.ell(tyre, wx, y - 4.5, 14, 9, width=1.7)
        p.ell((150, 154, 166), wx + 1.8, y - 3, 10.4, 6, width=0.6)
    a, b = (x + 7, y), (x + ln - 7, y)
    p.line(shade(frame, 0.7), (a[0] + 0.5, a[1] + 0.8), (b[0] + 0.5, b[1] + 0.8), 2.2)
    p.line(frame, a, (x + 13, y - 5), 2)
    p.line(frame, (x + 13, y - 5), (x + ln - 9, y - 5), 2)
    p.line(frame, (x + 13, y - 5), (x + 16, y), 2)
    p.line(frame, (x + ln - 9, y - 5), b, 2)
    p.line(shade(frame, 1.35), (x + 13.5, y - 5.6), (x + ln - 9.5, y - 5.6), 0.7)
    p.ell((40, 34, 32), x + 10, y - 9, 7, 4)                 # saddle
    p.line((60, 62, 70), (x + ln - 9, y - 5), (x + ln - 8, y - 10), 1.2)
    p.line((70, 72, 82), (x + ln - 9, y - 13), (x + ln - 7, y - 7), 1.6)   # handlebar across
    p.circ((200, 200, 200), x + ln - 6, y - 9, 0.8)


def _bikes(seed, kind):
    rnd = random.Random(seed)
    p = Pen(62, 52)
    if kind == 0:
        frames = [(30, 34, 40), (46, 160, 160)]
        ys = [24, 38]
    else:
        frames = [(196, 52, 56), (40, 44, 56), (236, 220, 196)]
        ys = [20, 31, 42]
    for i, (y, f) in enumerate(zip(ys, frames)):
        x = 4 + rnd.uniform(-2, 3) + (i % 2) * 3
        if kind == 0:                    # steel rack under the bikes
            p.line((150, 156, 170), (x + 17, y + 2), (x + 17, y - 10), 1.3)
        _wheel_bike(p, x, y, f)
        if kind == 1 and i == 0:         # a crate on the front carrier
            p.rect((120, 82, 52), x + 28, y - 14, 11, 8)
            p.rect((176, 128, 80), x + 28, y - 14, 11, 2.4)
            p.line((96, 64, 40), (x + 28, y - 9), (x + 39, y - 9), 0.6)
    if kind == 0:
        p.line((170, 176, 190), (8, 30), (56, 30), 1.4)
        p.line((70, 74, 86), (8, 31.2), (56, 31.2), 0.7)
    return _put(p, 31, 46, 30, 50, shadow=(2, 4, 100, 2))


def _planter(seed, kind):
    rnd = random.Random(seed)
    p = Pen(56, 60)
    if kind == 0:                        # wooden box with a clipped shrub
        wood = (150, 104, 66)
        p.rect(shade(wood, 0.62), 7, 32, 42, 18, r=1)
        for i in range(4):
            p.rect(shade(wood, 0.8 + 0.06 * (i % 2)), 8, 33 + i * 4, 40, 3.4)
        p.rect(shade(wood, 1.18), 6, 26, 44, 7, r=1)
        p.rect((70, 50, 40), 9, 27.5, 38, 4)
        _canopy(p, rnd, [(19, 22, 10), (36, 22, 10), (28, 16, 11)], _GREENS["lime"], 22, (1, 1.7))
    else:                                # round concrete bowl with flowers
        con = (166, 162, 170)
        p.ell(shade(con, 0.7), 6, 26, 44, 26)
        p.rect(shade(con, 0.82), 8, 34, 40, 12)
        p.ell(shade(con, 0.72), 8, 38, 40, 12)
        p.ell(con, 6, 22, 44, 20)
        p.ell(shade(con, 1.15), 7, 22, 30, 12)
        p.ell((76, 56, 46), 10, 24, 36, 14)
        for _ in range(22):
            x, y = rnd.uniform(14, 42), rnd.uniform(22, 34)
            p.ell(rnd.choice(((46, 120, 62), (78, 160, 76))), x - 2, y - 3, 4, 6)
        for _ in range(12):
            x, y = rnd.uniform(15, 41), rnd.uniform(20, 33)
            c = rnd.choice(((255, 90, 120), (255, 200, 60), (250, 250, 255), (190, 120, 255)))
            p.circ(shade(c, 0.7), x + 0.5, y + 0.6, 1.9)
            p.circ(c, x, y, 1.7)
            p.circ((255, 230, 120), x, y, 0.6)
    return _put(p, 28, 50, 30, 52)


def _bin(kind):
    p = Pen(40, 56)
    if kind == 0:                        # green Dutch street bin
        g = (52, 124, 80)
        p.rect(shade(g, 0.7), 9, 18, 22, 30, r=4)
        p.rect(g, 9, 18, 21, 29, r=4)
        p.rect(shade(g, 1.25), 11, 19, 4, 26, r=2)
        p.rect(shade(g, 0.8), 26, 19, 3, 26, r=1)
        p.ell(shade(g, 0.7), 8, 11, 24, 12)
        p.ell(shade(g, 1.15), 8, 10, 24, 11)
        p.ell((34, 40, 44), 13, 12.5, 14, 6)
        p.ell((20, 24, 28), 14, 13.5, 12, 3)
        p.rect((236, 236, 220), 14, 29, 12, 4, r=1)
        p.rect((60, 60, 60), 16, 30.3, 8, 1.4)
        return _put(p, 20, 47, 30, 50)
    st = (110, 116, 130)                 # steel city bin with an orange band
    p.rect(shade(st, 0.65), 8, 20, 24, 28, r=2)
    p.rect(st, 8, 20, 23, 27, r=2)
    for x in range(10, 30, 3):
        p.line(shade(st, 1.25), (x, 22), (x, 45), 0.7)
    p.rect((234, 128, 40), 8, 30, 23, 5)
    p.rect((255, 170, 80), 8, 30, 23, 1.2)
    p.rect(shade(st, 0.75), 6, 13, 28, 9, r=2)
    p.rect(shade(st, 1.3), 6, 12, 28, 8, r=2)
    p.rect((30, 32, 40), 11, 14, 18, 3, r=1)
    p.line((220, 224, 236), (8, 12.6), (24, 12.6), 0.7)
    return _put(p, 20, 47, 30, 50)


def _bollard(kind):
    if kind == 0:                        # two cast-iron town posts (red-brown with three crosses)
        p = Pen(56, 60)
        c = (142, 52, 40)
        for x in (14, 40):
            p.ell((60, 30, 30), x - 5, 46, 11, 5)
            p.rect(shade(c, 0.7), x - 4, 16, 8.6, 32, r=3)
            p.rect(c, x - 4, 16, 8, 31, r=3)
            p.rect(shade(c, 1.35), x - 3, 18, 2, 27, r=1)
            p.ell(shade(c, 1.1), x - 4.4, 11, 8.8, 8)
            p.ell(shade(c, 1.45), x - 3.4, 11.6, 4, 3.4)
            for i in range(3):
                y = 22 + i * 7
                p.line((236, 226, 210), (x - 2, y - 2), (x + 2, y + 2), 0.9)
                p.line((236, 226, 210), (x + 2, y - 2), (x - 2, y + 2), 0.9)
        return _put(p, 28, 48, 30, 50)
    p = Pen(54, 50)                      # iron mooring bollard (double head)
    iron, hi = (46, 48, 58), (110, 114, 130)
    p.ell(shade(iron, 0.7), 6, 30, 42, 16)
    p.rect(iron, 10, 22, 34, 16, r=4)
    p.rect(hi, 11, 23, 3, 13, r=1)
    for x in (17, 37):
        p.rect(iron, x - 6, 12, 12, 20, r=3)
        p.ell(shade(iron, 1.2), x - 8, 6, 16, 12)
        p.ell(hi, x - 6, 7, 7, 5)
        p.ell(shade(iron, 0.8), x - 4, 9, 8, 6)
    p.line((210, 190, 140), (10, 28), (44, 25), 1.8)   # a rope loop
    p.line((170, 150, 104), (10, 29.5), (44, 26.5), 0.8)
    p.line((210, 190, 140), (44, 25), (52, 34), 1.8)
    return _put(p, 27, 40, 30, 48)


def _hydrant():
    p = Pen(34, 52)
    r, hi, dk = (220, 50, 46), (255, 120, 100), (150, 30, 34)
    p.ell((60, 40, 40), 6, 40, 22, 8)
    p.rect(dk, 10, 18, 14, 26, r=3)
    p.rect(r, 10, 18, 13, 25, r=3)
    p.rect(hi, 11.5, 20, 3, 20, r=1)
    p.rect(r, 6, 24, 22, 6, r=2)              # side outlets
    p.rect(dk, 6, 28, 22, 2)
    p.circ((200, 200, 210), 6.5, 27, 2.2)
    p.circ((200, 200, 210), 27.5, 27, 2.2)
    p.ell(dk, 8, 12, 18, 10)
    p.ell((240, 240, 236), 8.5, 11, 17, 9)       # white cap
    p.ell((255, 255, 255), 10, 12, 7, 4)
    p.circ((160, 160, 170), 17, 13, 2)
    return _put(p, 17, 44, 30, 50)


def _kiosk(kind):
    p = Pen(60, 86)
    if kind == 0:
        wall, roof, neon, glow = (226, 214, 222), (120, 58, 96), (255, 120, 200), "pink"
    else:
        wall, roof, neon, glow = (200, 222, 230), (40, 92, 120), (110, 236, 255), "cyan"
    x0, x1 = 3, 57
    p.rect(shade(roof, 0.6), x0 + 1, 2, x1 - x0, 46, r=3)         # roof (top face)
    p.rect(roof, x0, 1, x1 - x0, 44, r=3)
    p.rect(shade(roof, 1.22), x0 + 2, 3, x1 - x0 - 4, 12, r=2)
    for x in range(x0 + 6, x1 - 2, 6):                             # roof seams
        p.line(shade(roof, 0.82), (x, 4), (x, 42), 0.7)
    p.rect(shade(roof, 0.55), x0, 42, x1 - x0, 4)                 # eave
    p.rect(wall, x0 + 2, 46, x1 - x0 - 4, 30)                     # front wall
    p.rect(shade(wall, 0.8), x0 + 2, 46, x1 - x0 - 4, 2)
    p.rect((90, 64, 46), x0 + 7, 52, x1 - x0 - 14, 16)            # counter hatch, lit inside
    p.rect((255, 214, 140), x0 + 8, 53, x1 - x0 - 16, 14)
    p.rect((255, 236, 186), x0 + 8, 53, x1 - x0 - 16, 4)
    p.rect(shade(wall, 0.65), x0 + 5, 67, x1 - x0 - 10, 3)        # counter shelf
    if kind == 0:                                                 # little cups on the shelf
        for x in (18, 25, 40):
            p.rect((255, 255, 255), x, 63, 4, 4, r=1)
    else:                                                         # newspapers
        for x in (16, 34):
            p.rect((236, 236, 236), x, 60, 9, 7)
            p.line((90, 90, 100), (x + 1, 62), (x + 8, 62), 0.6)
    p.rect((50, 52, 66), x0 + 2, 74, x1 - x0 - 4, 2)
    # neon sign on the roof front edge: a tube shape
    sy = 32
    p.rect((40, 30, 40), 14, sy - 6, 32, 12, r=2)
    if kind == 0:                                                 # heart + wave
        p.circ(neon, 20, sy - 1.5, 2.6, width=1.2)
        p.circ(neon, 24, sy - 1.5, 2.6, width=1.2)
        p.poly(neon, [(17.6, sy - 0.2), (22, sy + 4.4), (26.4, sy - 0.2)], width=1.2)
        for i in range(7):
            p.line(neon, (30 + i * 2, sy + math.sin(i * 1.4) * 2), (32 + i * 2, sy + math.sin((i + 1) * 1.4) * 2), 1.2)
    else:                                                         # coffee cup with steam
        p.rect(neon, 18, sy - 2, 8, 6, width=1.2)
        p.circ(neon, 27, sy + 0.5, 2, width=1.0)
        for i in range(2):
            p.line(neon, (20 + i * 3, sy - 5), (21 + i * 3, sy - 3), 1.0)
        for i in range(3):
            p.rect(neon, 31 + i * 4.4, sy - 2, 3, 5, width=1.0)
    emits = [("e_neon_" + glow, 22, sy), ("e_neon_" + glow, 38, sy), ("e_win", 22, 60), ("e_win", 38, 60)]
    return _put(p, 30, 76, 30, 56, lights=[("neon_" + glow, 30, 82)], emits=emits, shadow=(4, 7, 120, 3))


def _citytree(seed, kind):
    rnd = random.Random(seed)
    p = Pen(60, 104)
    cx, base = 30, 92
    p.rect((60, 62, 74), cx - 13, base - 6, 26, 12)        # iron tree grate
    p.rect((96, 98, 112), cx - 12, base - 5, 24, 10)
    for i in range(-10, 11, 3):
        p.line((50, 52, 62), (cx + i, base - 5), (cx + i, base + 5), 0.8)
    p.ell((70, 54, 44), cx - 6, base - 3, 12, 6)
    _trunk(p, cx, base - 36, base, 6, (104, 80, 62))
    if kind == 0:
        blobs = [(cx, 40, 18), (cx - 11, 46, 11), (cx + 11, 45, 12), (cx - 6, 30, 11), (cx + 7, 31, 10)]
        _canopy(p, rnd, blobs, _GREENS["lime"], 34)
    else:                                                # narrow column tree
        blobs = [(cx, 56, 12), (cx - 2, 44, 12), (cx + 1, 32, 11), (cx - 1, 21, 9), (cx, 12, 6)]
        _canopy(p, rnd, blobs, _GREENS["deep"], 34, (1.1, 1.9))
    return _put(p, cx, base, 30, 48, shadow=(6, 10, 110, 4))


def _crate(seed, kind):
    rnd = random.Random(seed)
    p = Pen(56, 56)
    wood = (186, 140, 86) if kind == 0 else (150, 110, 74)
    x0, x1, y0, ym, y1 = 7, 49, 6, 34, 50
    p.rect(shade(wood, 0.6), x0, ym, x1 - x0, y1 - ym)                 # front face
    for i in range(3):
        p.rect(shade(wood, 0.72 + 0.05 * i), x0 + 1, ym + 1 + i * 5, x1 - x0 - 2, 4.2)
    p.rect(wood, x0, y0, x1 - x0, ym - y0)                            # top
    for i in range(5):
        y = y0 + 1 + i * 5.6
        p.rect(shade(wood, rnd.uniform(0.95, 1.1)), x0 + 1, y, x1 - x0 - 2, 4.6)
        p.line(shade(wood, 0.8), (x0 + 6, y + 2.3), (x0 + 16, y + 2.3), 0.5)
    frame = shade(wood, 0.78)
    p.rect(frame, x0, y0, x1 - x0, 3)
    p.rect(frame, x0, ym - 3, x1 - x0, 3)
    p.rect(frame, x0, y0, 3, ym - y0)
    p.rect(frame, x1 - 3, y0, 3, ym - y0)
    p.line(frame, (x0 + 2, ym - 2), (x1 - 2, y0 + 2), 2.6)
    p.rect(shade(wood, 1.25), x0, y0, x1 - x0, 1)
    if kind == 1:                                                     # steel corners + stencil
        for x, y in ((x0, y0), (x1 - 5, y0), (x0, ym - 5), (x1 - 5, ym - 5)):
            p.rect((120, 124, 136), x, y, 5, 5)
        p.rect((40, 36, 36), x0 + 10, ym + 6, 4, 4)
        p.rect((40, 36, 36), x0 + 16, ym + 6, 10, 2)
        p.rect((40, 36, 36), x0 + 16, ym + 9, 6, 1.5)
    else:
        for x in (x0 + 3, x1 - 6):
            p.rect(shade(wood, 0.5), x, ym + 1, 3, y1 - ym - 1)
    return _put(p, 28, y1, 30, 52)


def _crates(seed, kind):
    rnd = random.Random(seed)
    p = Pen(60, 72)
    if kind == 0:                         # stacked wooden crates
        wood = (176, 132, 82)
        for x, y, w, h, d in ((3, 30, 28, 18, 12), (30, 32, 27, 16, 12), (10, 8, 30, 18, 12)):
            p.rect(shade(wood, 0.58), x, y + h, w, d)
            p.rect(shade(wood, 0.7), x + 1, y + h + 1, w - 2, d - 2)
            p.rect(wood, x, y, w, h)
            for i in range(3):
                p.line(shade(wood, 0.8), (x + 1, y + 4.5 + i * 4.5), (x + w - 1, y + 4.5 + i * 4.5), 0.6)
            p.rect(shade(wood, 1.22), x, y, w, 1.2)
            p.rect(shade(wood, 0.7), x, y, 2, h)
            p.rect(shade(wood, 0.7), x + w - 2, y, 2, h)
            wood = shade(wood, rnd.uniform(0.86, 1.08))
        return _put(p, 30, 60, 30, 54)
    cols = [(52, 110, 190), (236, 128, 40), (52, 110, 190)]   # plastic fish crates
    for i, (x, y) in enumerate(((4, 26), (31, 26), (16, 6))):
        c = cols[i]
        w, h, d = 25, 20, 13
        p.rect(shade(c, 0.6), x, y + h, w, d, r=1)
        for j in range(4):
            p.rect(shade(c, 0.42), x + 3 + j * 5.4, y + h + 3, 3, d - 6, r=1)
        p.rect(c, x, y, w, h, r=2)
        p.rect(shade(c, 0.6), x + 3, y + 3, w - 6, h - 6, r=1)
        p.rect(shade(c, 0.8), x + 4, y + 4, w - 8, h - 8)
        p.rect(shade(c, 1.3), x + 1, y + 0.5, w - 2, 1.4)
    return _put(p, 30, 59, 30, 54)


def _barrel(col):
    p = Pen(40, 54)
    x0, x1 = 8, 32
    p.rect(shade(col, 0.62), x0, 14, x1 - x0, 32, r=3)
    p.rect(col, x0, 14, x1 - x0 - 1, 31, r=3)
    p.rect(shade(col, 1.3), x0 + 2, 15, 3, 28, r=1)
    p.rect(shade(col, 0.78), x1 - 6, 15, 4, 29, r=1)
    for y in (24, 35):                          # rolling hoops
        p.rect(shade(col, 0.7), x0, y, x1 - x0, 2)
        p.rect(shade(col, 1.15), x0, y - 0.8, x1 - x0, 0.8)
    p.ell(shade(col, 0.7), x0 - 0.5, 6, x1 - x0 + 1, 15)
    p.ell(shade(col, 1.12), x0, 5.5, x1 - x0, 14)
    p.ell(shade(col, 0.92), x0 + 2.4, 7.6, x1 - x0 - 4.8, 10)
    p.circ((60, 60, 66), x0 + 8, 11.5, 1.9)
    p.circ((180, 180, 190), x0 + 15, 10, 1.2)
    p.rect((80, 60, 50), x0 + 10, 38, 5, 2)
    return _put(p, 20, 46, 30, 50)


def _relay():
    p = Pen(44, 66)
    g, hi = (156, 164, 160), (200, 208, 204)
    x0, x1 = 6, 38
    p.rect(shade(g, 0.6), x0, 26, x1 - x0, 32)                 # front face
    p.rect(shade(g, 0.76), x0 + 1, 27, x1 - x0 - 2, 30)
    p.line(shade(g, 0.55), ((x0 + x1) / 2, 27), ((x0 + x1) / 2, 57), 0.8)
    for y in range(31, 41, 3):                                 # vents
        p.rect(shade(g, 0.5), x0 + 4, y, 9, 1.4)
    p.rect((220, 190, 50), x1 - 13, 44, 8, 7)                  # warning sticker
    p.poly((40, 40, 40), [(x1 - 9, 45), (x1 - 11.5, 50), (x1 - 6.5, 50)], width=0.6)
    p.circ((40, 46, 40), x1 - 9, 32, 2)                        # status LED
    p.circ((120, 255, 120), x1 - 9, 32, 1.2)
    p.rect(g, x0 - 1, 6, x1 - x0 + 2, 21, r=2)                 # top (lid)
    p.rect(hi, x0, 7, x1 - x0, 6, r=2)
    p.rect(shade(g, 0.55), x0 - 1, 25, x1 - x0 + 2, 2)
    p.rect((60, 60, 60), x0 + 2, 58, x1 - x0 - 4, 3)
    return _put(p, 22, 58, 30, 50, emits=[("e_fly", x1 - 9, 32)])


def _flood():
    p = Pen(52, 128)
    cx, base = 26, 120
    st, hi = (120, 126, 140), (186, 192, 206)
    p.rect((90, 92, 100), cx - 9, base - 8, 18, 10, r=2)          # concrete foot
    p.rect((150, 152, 158), cx - 9, base - 8, 18, 3, r=2)
    p.line(st, (cx - 4, base - 8), (cx - 2, 30), 1.6)            # lattice mast
    p.line(st, (cx + 4, base - 8), (cx + 2, 30), 1.6)
    y, i = base - 8, 0
    while y > 34:
        w = 4 - (base - 8 - y) / (base - 38) * 2
        y2 = y - 8
        a = (cx - w, y) if i % 2 == 0 else (cx + w, y)
        b = (cx + w - 0.3, y2) if i % 2 == 0 else (cx - w + 0.3, y2)
        p.line(shade(st, 0.85), a, b, 0.9)
        y, i = y2, i + 1
    p.line(hi, (cx - 3.5, base - 10), (cx - 1.8, 32), 0.6)
    p.rect(st, cx - 3, 26, 6, 8)
    p.rect((46, 50, 62), cx - 21, 5, 42, 23, r=3)                 # lamp frame
    p.rect((96, 102, 118), cx - 21, 5, 42, 3, r=2)
    for lx in (cx - 19, cx + 1):
        for ly in (9, 17.5):
            p.rect((230, 236, 248), lx, ly, 18, 7.5, r=1)
            p.rect((255, 255, 255), lx + 1, ly + 1, 16, 3)
    p.line((40, 44, 52), (cx, 7), (cx, 27), 1.2)
    return _put(p, cx, base - 2, 30, 50, lights=[("cool", cx, base - 14)],
                emits=[("e_white", cx - 10, 16), ("e_white", cx + 10, 16)],
                shadow=(5, 9, 110, 3))


def items():
    got = CACHE.get("art:items")
    if got is not None:
        return got
    out = {
        "tree": [_tree(1, "oak"), _tree(2, "lime"), _tree(3, "pine"), _tree(4, "deep"), _tree(5, "blossom")],
        "bush": [_bush(11, "plain"), _bush(12, "berry"), _bush(13, "flower")],
        "rock": [_rock(21, False), _rock(22, True)],
        "flowers": [_flowers(31, 0), _flowers(32, 1)],
        "bench": [_bench(41, 0), _bench(42, 1)],
        "lamp": [_lamp()],
        "bikes": [_bikes(51, 0), _bikes(52, 1)],
        "planter": [_planter(61, 0), _planter(62, 1)],
        "bin": [_bin(0), _bin(1)],
        "bollard": [_bollard(0), _bollard(1)],
        "hydrant": [_hydrant()],
        "kiosk": [_kiosk(0), _kiosk(1)],
        "citytree": [_citytree(71, 0), _citytree(72, 1)],
        "crate": [_crate(81, 0), _crate(82, 1)],
        "crates": [_crates(91, 0), _crates(92, 1)],
        "barrel": [_barrel((52, 104, 188)), _barrel((206, 56, 50)), _barrel((236, 186, 44))],
        "relay": [_relay()],
        "flood": [_flood()],
    }
    CACHE["art:items"] = out
    return out


# ======================================================================
# BIG ITEMS: canal houses and shipping containers
# ======================================================================
_ROOFS = [(158, 74, 58), (98, 108, 130), (92, 116, 104), (140, 84, 70)]
_WALLS = [(170, 84, 64), (126, 78, 62), (204, 170, 112), (224, 218, 204), (150, 70, 58)]
_DOORS = [(40, 84, 62), (70, 40, 34), (40, 60, 110), (30, 30, 36)]


def _house_part(p, rnd, x0, x1, roof, wall, door, ridge, emits, lit_spots, dormers, chimney=True):
    """One canal house between x0 and x1 (pen coords; anchor y = pen y - 32)."""
    eave, ftop, fbot = 70, 73, 91
    w = x1 - x0
    up, lo = shade(roof, 1.2), shade(roof, 0.88)
    top = 2 + max(0, ridge - 26)
    # upper slope (moonlit)
    p.rect(up, x0, top, w, ridge - top, r=1)
    for i, y in enumerate(range(int(top) + 1, ridge - 1, 4)):
        x = x0 + (0 if i % 2 else 3.5)
        while x < x1 - 1:
            tw = min(7, x1 - 1 - x)
            p.rect(shade(up, rnd.uniform(0.94, 1.05)), x, y, tw - 0.6, 3.2)
            x += 7
        p.rect(shade(up, 0.86), x0, y + 3.2, w, 0.8)
    p.rect(shade(up, 1.1), x0, top, w, 1.2)
    # lower slope (darker)
    p.rect(lo, x0, ridge, w, eave - ridge)
    for i, y in enumerate(range(ridge + 2, eave - 1, 5)):
        x = x0 + (0 if i % 2 else 4)
        while x < x1 - 1:
            tw = min(8, x1 - 1 - x)
            c = shade(lo, rnd.uniform(0.92, 1.06))
            p.rect(c, x, y, tw - 0.7, 4.2)
            p.rect(shade(c, 1.08), x, y, tw - 0.7, 1)
            x += 8
        p.rect(shade(lo, 0.74), x0, y + 4.2, w, 0.8)
    p.rect(shade(lo, 0.7), x0, ridge, w, 3)                           # shade under the ridge
    p.rect(shade(roof, 0.75), x0, ridge - 2.5, w, 4)                  # ridge cap
    for x in range(int(x0), int(x1) - 2, 6):
        p.rect(shade(roof, 1.05), x + 0.5, ridge - 2.4, 5, 2, r=1)
    for x in (x0, x1 - 2.2):                                          # verges
        p.rect(shade(roof, 0.6), x, top, 2.2, eave - top)
    p.rect(shade(roof, 1.4), x0, top, 1, ridge - top)
    left_chimney = rnd.random() < 0.5
    if rnd.random() < 0.55 and w > 50:                                # roof light, dark glass
        rx = x1 - rnd.uniform(18, 30) if left_chimney else x0 + rnd.uniform(8, 18)
        p.rect((50, 54, 66), rx, top + 6, 12, 10, r=1)
        p.rect((70, 84, 118), rx + 1.2, top + 7, 9.6, 8)
        p.line((150, 170, 210), (rx + 2, top + 8), (rx + 7, top + 8), 0.6)
    if chimney:                                                        # chimney over the ridge
        cx = x0 + rnd.uniform(5, 12) if left_chimney else x1 - rnd.uniform(16, 22)
        bc = (150, 72, 58)
        p.rect(shade(bc, 0.8), cx + 1, ridge - 13, 11, 18)
        p.rect(bc, cx, ridge - 14, 10, 17)
        for yy in range(int(ridge - 10), int(ridge + 2), 3):
            p.line(shade(bc, 0.78), (cx, yy), (cx + 10, yy), 0.5)
        p.rect(shade(bc, 1.25), cx, ridge - 14, 2, 17)
        p.rect((180, 176, 170), cx - 1, ridge - 18, 12, 5)            # cap
        p.rect((40, 34, 34), cx + 2, ridge - 17, 6, 2.5)
        p.rect((210, 206, 200), cx - 1, ridge - 18, 12, 1)
    trim = (238, 234, 224)
    for k in range(dormers):                                          # dormers on the lower slope
        sx = x0 + w * (k + 1) / (dormers + 1)
        dw, dh = 20, 26
        dx = sx - dw / 2 + rnd.uniform(-4, 4)
        dy = ridge + 9
        p.poly(shade(roof, 1.1), [(dx - 2, dy + 13), (dx + dw / 2, dy + 5), (dx + dw / 2, dy - 2), (dx - 2, dy + 2)])
        p.poly(shade(roof, 0.66), [(dx + dw + 2, dy + 13), (dx + dw / 2, dy + 5), (dx + dw / 2, dy - 2),
                                   (dx + dw + 2, dy + 2)])
        p.line(shade(roof, 1.3), (dx + dw / 2, dy - 2), (dx + dw / 2, dy + 5), 1)
        p.poly(trim, [(dx, dy + dh), (dx, dy + 13), (dx + dw / 2, dy + 7), (dx + dw, dy + 13), (dx + dw, dy + dh)])
        p.poly(wall, [(dx + 1.2, dy + dh - 0.5), (dx + 1.2, dy + 13.6), (dx + dw / 2, dy + 8.4),
                      (dx + dw - 1.2, dy + 13.6), (dx + dw - 1.2, dy + dh - 0.5)])
        lit = rnd.random() < 0.6
        wx, wy = dx + 5, dy + 13
        p.rect(trim, wx - 1, wy - 1, 12, 11)
        p.rect((255, 210, 120) if lit else (46, 54, 88), wx, wy, 10, 9)
        if lit:
            p.rect((255, 236, 170), wx, wy, 10, 3)
            emits.append(("e_win", wx + 5, wy + 4.5 - 32))
        else:
            p.line((96, 112, 160), (wx + 1, wy + 1), (wx + 4, wy + 1), 0.7)
        p.line(trim, (wx + 5, wy), (wx + 5, wy + 9), 0.8)
        p.line(trim, (wx, wy + 4.5), (wx + 10, wy + 4.5), 0.8)
        p.rect(shade(roof, 0.55), dx - 1, dy + dh, dw + 2, 1.4)
    p.rect((60, 62, 72), x0, eave, w, 3)                              # gutter
    p.rect((150, 152, 164), x0, eave, w, 1)
    fx0, fx1 = x0 + 1.2, x1 - 1.2                                     # facade strip
    p.rect(wall, fx0, ftop, fx1 - fx0, fbot - ftop)
    for yy in range(ftop + 3, fbot, 3):
        p.line(shade(wall, 0.9), (fx0, yy), (fx1, yy), 0.5)
    p.rect(trim, fx0, ftop, fx1 - fx0, 1.6)                           # cornice
    p.rect(shade(wall, 0.62), fx0, fbot - 1.6, fx1 - fx0, 1.6)        # plinth
    n = max(2, int((fx1 - fx0) // 18))
    step = (fx1 - fx0) / n
    door_i = rnd.randrange(n)
    shutters = rnd.random() < 0.4
    for i in range(n):
        cx = fx0 + step * (i + 0.5)
        if i == door_i:
            p.rect(trim, cx - 5, ftop + 2.4, 10, fbot - ftop - 3)
            p.rect(door, cx - 4, ftop + 6, 8, fbot - ftop - 7.2)
            p.rect(shade(door, 1.4), cx - 3.4, ftop + 7, 1, fbot - ftop - 9)
            tl = rnd.random() < 0.7
            p.rect((255, 206, 120) if tl else (50, 58, 90), cx - 4, ftop + 3.2, 8, 2.2)
            if tl:
                emits.append(("e_win", cx, ftop + 4.3 - 32))
            p.circ((230, 200, 110), cx + 2.4, ftop + 12, 0.7)
            p.rect((150, 148, 150), cx - 6, fbot - 1.2, 12, 1.6)
            continue
        lit = rnd.random() < 0.55
        wx, wy, ww, wh = cx - 4, ftop + 3, 8, 12.5
        if shutters:
            sc = (40, 92, 66)
            p.rect(sc, wx - 3.6, wy - 0.4, 2.6, wh + 0.8)
            p.rect(sc, wx + ww + 1, wy - 0.4, 2.6, wh + 0.8)
        p.rect(trim, wx - 1, wy - 1, ww + 2, wh + 2)
        if lit:
            p.rect((255, 204, 112), wx, wy, ww, wh)
            p.rect((255, 232, 168), wx, wy, ww, 4)
            emits.append(("e_win", cx, wy + wh / 2 - 32))
            lit_spots.append(cx)
        else:
            p.rect((44, 52, 86), wx, wy, ww, wh)
            p.line((96, 110, 160), (wx + 1, wy + 1.4), (wx + 3.4, wy + 1.4), 0.7)
        p.line(trim, (cx, wy), (cx, wy + wh), 0.7)
        p.line(trim, (wx, wy + 5), (wx + ww, wy + 5), 0.7)
        p.rect((196, 192, 186), wx - 1.6, wy + wh + 0.8, ww + 3.2, 1.2)


def _house(span, v):
    """span 2: one house; span 3: one wide house (v 0, 2) or two narrow ones (v 1, 3)."""
    rnd = random.Random(1000 + span * 10 + v)
    w = span * CELL
    p = Pen(w, 92)
    emits, lit_spots = [], []
    k = v + span
    if span == 3 and v % 2 == 1:
        cut = round(w * rnd.uniform(0.42, 0.56))
        parts = [(1.5, cut, 0), (cut, w - 1.5, 1)]
    else:
        parts = [(1.5, w - 1.5, 0)]
    for x0, x1, j in parts:
        roof = _ROOFS[(k + j * 2) % len(_ROOFS)]
        wall = _WALLS[(k * 2 + j * 3) % len(_WALLS)]
        door = _DOORS[(k + j) % len(_DOORS)]
        ridge = 26 + (rnd.choice((-3, 3)) if j else 0)
        dorm = 1 if (x1 - x0) < 140 else 2
        _house_part(p, rnd, x0, x1, roof, wall, door, ridge, emits, lit_spots, dorm, chimney=(j == 0 or rnd.random() < 0.6))
    if len(parts) == 2:     # the party wall between the two houses
        p.rect((50, 44, 50), parts[1][0] - 0.5, 2, 1.2, 89)
    if not lit_spots:
        lit_spots.append(w / 2)
    rnd.shuffle(lit_spots)
    lights = [("window", cx, 62) for cx in lit_spots[:2]]
    return _done(finish(p, 0, -32, lights, emits, None, (4, 7, 120, 3)))


_CONT = [(186, 72, 52), (46, 100, 170), (52, 132, 92), (226, 146, 50)]


def _container(span, v):
    rnd = random.Random(2000 + span * 10 + v)
    w = span * CELL
    p = Pen(w, 64)
    col = _CONT[(v + span * 2) % len(_CONT)]
    x0, x1 = 2, w - 2
    top0, top1, f1 = 2, 34, 58
    # top (roof): shallow ribs across
    p.rect(shade(col, 1.12), x0, top0, x1 - x0, top1 - top0)
    for x in range(int(x0) + 3, int(x1) - 2, 5):
        p.rect(shade(col, 1.24), x, top0 + 2, 2, top1 - top0 - 4)
        p.rect(shade(col, 0.98), x + 2, top0 + 2, 1, top1 - top0 - 4)
    p.rect(shade(col, 0.86), x0, top0, x1 - x0, 2)
    p.rect(shade(col, 0.9), x0, top1 - 2, x1 - x0, 2)
    p.rect(shade(col, 1.3), x0, top0, x1 - x0, 0.8)
    # front long side: vertical corrugation
    p.rect(shade(col, 0.72), x0, top1, x1 - x0, f1 - top1)
    door_x = x1 - 28
    for x in range(int(x0) + 3, int(door_x) - 1, 4):
        p.rect(shade(col, 0.84), x, top1 + 2, 2, f1 - top1 - 4)
        p.rect(shade(col, 0.6), x + 2, top1 + 2, 1, f1 - top1 - 4)
    # faded logo stripe
    ly = top1 + 7
    fade = mix(col, (236, 236, 230), 0.45)
    p.rect(fade, x0 + 10, ly, min(70, door_x - x0 - 20), 9)
    for i in range(3):
        p.rect(mix(col, (236, 236, 230), 0.15), x0 + 14 + i * 9, ly + 2, 6, 5)
    p.circ(mix(col, (240, 240, 236), 0.25), x0 + 46, ly + 4.5, 3.4)
    p.rect(shade(col, 0.72), x0 + 30, ly, 4, 9)
    # door end with locking bars
    p.rect(shade(col, 0.66), door_x, top1 + 1, x1 - door_x, f1 - top1 - 1)
    p.line(shade(col, 0.45), (door_x + 13, top1 + 1), (door_x + 13, f1), 0.8)
    for bx in (door_x + 4, door_x + 9, door_x + 17, door_x + 22):
        p.line((70, 72, 80), (bx, top1 + 2), (bx, f1 - 1), 1.1)
        p.line((200, 200, 206), (bx - 0.6, top1 + 2), (bx - 0.6, f1 - 1), 0.4)
        p.rect((60, 60, 66), bx - 1.6, top1 + 11 + (bx % 3), 3.2, 3)
    p.rect(shade(col, 0.5), door_x, top1, 1, f1 - top1)
    # corner castings
    for cx, cy in ((x0, top0), (x1 - 4, top0), (x0, top1 - 3), (x1 - 4, top1 - 3), (x0, f1 - 4), (x1 - 4, f1 - 4)):
        p.rect((70, 70, 76), cx, cy, 4, 4)
        p.rect((40, 40, 46), cx + 1.2, cy + 1.2, 1.6, 1.6)
    # rust and dents
    for _ in range(4 + span):
        rx = rnd.uniform(x0 + 6, door_x - 6)
        p.rect(mix(col, (120, 64, 36), 0.6), rx, top1 + 1, rnd.uniform(1, 2.4), rnd.uniform(5, 14))
    for _ in range(3 + span):
        rx, ry = rnd.uniform(x0 + 6, x1 - 10), rnd.uniform(top0 + 4, top1 - 8)
        p.ell(mix(col, (110, 70, 50), 0.4), rx, ry, rnd.uniform(4, 9), rnd.uniform(2, 4))
    p.rect((40, 40, 48), x0, f1, x1 - x0, 2)
    return _done(finish(p, 0, -4, None, None, None, (4, 7, 120, 3)))


def bigs():
    got = CACHE.get("art:bigs")
    if got is not None:
        return got
    out = {
        "house": {2: [_house(2, v) for v in range(4)], 3: [_house(3, v) for v in range(4)]},
        "container": {2: [_container(2, v) for v in range(4)], 3: [_container(3, v) for v in range(4)]},
    }
    CACHE["art:bigs"] = out
    return out


# ======================================================================
# THE FOX
# ======================================================================
F_W, F_H = 84, 82            # every frame has this size
F_CX, F_CY, F_K = 42, 52, 1.25

ORANGE = (242, 130, 46)
DEEP = (186, 80, 30)
RIM = (252, 166, 86)
SADDLE = (214, 104, 36)
CREAM = (255, 242, 224)
CREAM_SH = (226, 204, 190)
BLACK = (36, 26, 34)
PINK = (250, 178, 168)


class _FP:
    """Pen in fox units (origin at body centre, scaled by F_K)."""

    def __init__(self):
        self.p = Pen(F_W, F_H)

    def P(self, x, y):
        return (F_CX + x * F_K, F_CY + y * F_K)

    def ell(self, col, x, y, w, h):
        self.p.ell(col, F_CX + (x - w / 2.0) * F_K, F_CY + (y - h / 2.0) * F_K, w * F_K, h * F_K)

    def circ(self, col, x, y, r):
        X, Y = self.P(x, y)
        self.p.circ(col, X, Y, r * F_K)

    def poly(self, col, pts):
        self.p.poly(col, [self.P(x, y) for x, y in pts])

    def line(self, col, a, b, w=1.0):
        self.p.line(col, self.P(*a), self.P(*b), w)

    def lines(self, col, pts, w=1.0):
        for a, b in zip(pts, pts[1:]):
            self.line(col, a, b, w)


def _tail(fp, p0, p1, p2, rmax=6.0, tip=0.7):
    """A bushy tail along a curve p0 -> p2, with a fluffy edge and a cream tip."""
    n = 24
    pts = []
    for i in range(n + 1):
        t = i / float(n)
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        r = 2.4 + (rmax - 2.4) * math.sin(min(1.0, t * 1.45) * math.pi * 0.5)
        if t > 0.74:
            r *= 1 - ((t - 0.74) / 0.26) ** 1.5 * 0.9
        pts.append((x, y, max(0.6, r), t))
    left, right = [], []
    for i, (x, y, r, t) in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(n, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        d = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / d, tx / d
        fl = 1.0 + (0.16 if i % 2 else 0.0) * min(1.0, t * 3)     # fluffy zig-zag edge
        left.append((x + nx * r * fl, y + ny * r * fl))
        right.append((x - nx * r * fl, y - ny * r * fl))
    ex, ey = pts[-1][0], pts[-1][1]
    tx, ty = ex - pts[-2][0], ey - pts[-2][1]
    d = math.hypot(tx, ty) or 1.0
    end = (ex + tx / d * 1.6, ey + ty / d * 1.6)
    ti = int(tip * n)
    outline = left + [end] + right[::-1]
    fp.poly(DEEP, [(x + 0.5, y + 0.7) for x, y in outline])
    fp.poly(ORANGE, outline)
    tipline = left[ti:] + [end] + right[ti:][::-1]
    fp.poly(CREAM_SH, [(x + 0.4, y + 0.5) for x, y in tipline])
    fp.poly(CREAM, tipline)
    # soft light along the moon side of the tail
    hl = []
    for x, y, r, t in pts[1:ti]:
        hl.append((x - r * 0.42, y - r * 0.5))
    for x, y, r, t in pts[ti - 1:0:-1]:
        hl.append((x - r * 0.1, y - r * 0.1))
    if len(hl) > 2:
        fp.poly(RIM, hl)
    hl2 = [(x - r * 0.4, y - r * 0.45) for x, y, r, t in pts[ti + 1:n - 1]]
    hl2 += [(x - r * 0.05, y - r * 0.05) for x, y, r, t in pts[n - 2:ti:-1]]
    if len(hl2) > 2:
        fp.poly((255, 253, 248), hl2)
    for i in range(3, ti - 1, 3):                                   # a few fur strokes
        x, y, r, t = pts[i]
        x2, y2, r2, t2 = pts[i + 2]
        fp.line(DEEP, (x + (x2 - x) * 0.2 + r * 0.3, y + r * 0.35), (x2 + r * 0.25, y2 + r * 0.3), 0.6)


def _eye(fp, x, y, blink, w=4.4, h=5.0):
    if blink:
        fp.lines(BLACK, [(x - w / 2, y - 0.2), (x, y + 1.0), (x + w / 2, y - 0.2)], 1.0)
        return
    fp.ell(BLACK, x, y, w, h)
    fp.ell((120, 64, 30), x + 0.2, y + 1.0, w * 0.55, h * 0.4)
    fp.circ((255, 255, 255), x - w * 0.18, y - h * 0.2, 0.75)


def _ear(fp, s, front):
    """Ear on side s (-1 left / 1 right), seen from the front (inner pink) or the back."""
    base_in, tipp, base_out = (s * 4.5, -20.5), (s * 13.6, -35.0), (s * 15.2, -14.5)
    fp.poly(DEEP, [(base_in[0] + s * 0.3, base_in[1] + 0.6), (tipp[0] + s * 0.5, tipp[1] + 0.6),
                   (base_out[0] + s * 0.6, base_out[1] + 0.6)])
    fp.poly(ORANGE, [base_in, tipp, base_out])
    if front:
        fp.poly(PINK, [(s * 7.4, -19.5), (s * 12.9, -31.0), (s * 13.4, -17.0)])
        fp.poly(CREAM, [(s * 8.2, -18.6), (s * 11.4, -25.0), (s * 12.0, -17.4)])
    else:
        fp.poly(DEEP, [(s * 8.0, -19.0), (s * 13.0, -31.5), (s * 13.6, -17.0)])
    fp.poly(BLACK, [(s * 11.3, -28.6), tipp, (s * 14.2, -27.0)])
    if s < 0:   # rim light on the moon side
        fp.line(RIM, (base_in[0] - 0.4, base_in[1] - 1.5), (tipp[0] + 1.2, tipp[1] + 4.4), 0.8)


def _head_round(fp, y=-10.6, r=13.8):
    fp.circ(DEEP, 0.7, y + 0.8, r + 0.4)
    fp.circ(RIM, -0.9, y - 1.0, r)
    fp.circ(ORANGE, 0.3, y + 0.1, r - 0.3)


def _fox_down(blink, tail):
    fp = _FP()
    if tail == 0:
        _tail(fp, (2, 6), (12, 18), (2, 21.5), 5.4)
    else:
        _tail(fp, (0, 6), (tail * 15, 18), (tail * 21, 9), 6.0)
    for s in (-1, 1):                                # haunches peeking out at the sides
        fp.ell(DEEP, s * 10.4 + 0.5, 11.5, 10, 13)
        fp.ell(ORANGE if s > 0 else RIM, s * 10.4, 10.8, 9.2, 12)
        fp.ell(BLACK, s * 12, 18.6, 6.6, 4.0)
    fp.ell(DEEP, 0.6, 7.0, 27, 24)                   # body
    fp.ell(RIM, -0.6, 5.4, 26, 22)
    fp.ell(ORANGE, 0.4, 6.4, 25.4, 21.4)
    fp.ell(CREAM_SH, 0.5, 7.2, 14.6, 16)             # chest bib
    fp.ell(CREAM, 0, 6, 13.6, 14.6)
    fp.poly(CREAM, [(-4.5, 11), (-2.6, 15.6), (-0.6, 12.2), (1.2, 15.8), (3.2, 12), (5, 14.6), (5.6, 10)])
    for s in (-1, 1):                                # front legs, black socks
        fp.ell(DEEP, s * 5.4 + 0.4, 13.8, 6.2, 10)
        fp.ell(ORANGE, s * 5.4, 13.2, 5.6, 9)
        fp.ell(BLACK, s * 5.4, 17.6, 6.4, 6.2)
        fp.ell((70, 58, 66), s * 5.4 - 0.8, 16.6, 2.4, 1.6)
    for s in (-1, 1):
        _ear(fp, s, True)
    _head_round(fp)
    for s in (-1, 1):                                # cheek fluff
        fp.poly(CREAM_SH, [(s * 5, -9), (s * 13.6, -11.2), (s * 17.4, -5.0), (s * 13.4, -4.4), (s * 15.6, 0.6),
                           (s * 9.0, -0.6), (s * 2.5, -2.5)])
        fp.poly(CREAM, [(s * 5, -9.4), (s * 13.2, -11.4), (s * 16.6, -5.6), (s * 12.8, -5.0), (s * 14.6, -0.2),
                        (s * 8.6, -1.4), (s * 2.5, -3.2)])
    fp.ell(CREAM, 0, -4.4, 12, 9)                    # muzzle
    fp.ell(CREAM_SH, 0.4, -0.8, 8, 3)
    fp.ell(BLACK, 0, -6.6, 4.8, 3.4)                 # nose
    fp.circ((150, 130, 140), -0.8, -7.3, 0.6)
    fp.lines(shade(CREAM_SH, 0.7), [(-2, -3.4), (0, -4.6), (2, -3.4)], 0.6)
    for s in (-1, 1):
        _eye(fp, s * 5.6, -12.6, blink)
    return fp.p.done()


def _fox_up(tail):
    fp = _FP()
    for s in (-1, 1):                                # hind paws (soles)
        fp.ell(BLACK, s * 7.6, 18.8, 7.2, 4.6)
        fp.ell((76, 62, 70), s * 7.6, 19.4, 3.6, 1.6)
    for s in (-1, 1):                                # haunches
        fp.ell(DEEP, s * 10.6 + 0.5, 11.4, 10, 13)
        fp.ell(ORANGE if s > 0 else RIM, s * 10.6, 10.8, 9.2, 12)
    fp.ell(DEEP, 0.6, 7.4, 28, 25)                   # body from behind
    fp.ell(RIM, -0.6, 5.6, 27, 23)
    fp.ell(ORANGE, 0.4, 6.8, 26.4, 22.4)
    fp.ell(SADDLE, 0.4, 5, 10, 14)                   # darker saddle along the spine
    fp.ell(ORANGE, -1.6, 4.4, 5, 10)
    for s in (-1, 1):                                # cheek fluff seen from behind
        fp.poly(CREAM_SH, [(s * 10, -7.4), (s * 17, -4.4), (s * 13, -2.8), (s * 14.4, 0.6), (s * 8, -1.4)])
        fp.poly(CREAM, [(s * 10, -8), (s * 16.6, -5), (s * 12.6, -3.4), (s * 14, 0), (s * 8, -2)])
    for s in (-1, 1):
        _ear(fp, s, False)
    _head_round(fp, -11, 13.6)
    fp.ell(SADDLE, 0.4, -3.4, 21, 8.4)              # shade at the nape
    fp.ell(ORANGE, 0, -5.4, 24, 9)
    for i in range(5):                               # neck fur tufts
        x = -7 + i * 3.5
        fp.poly(SADDLE, [(x - 1.6, -1.6), (x, 0.8), (x + 1.6, -1.6)])
    fp.ell(mix(ORANGE, RIM, 0.6), -4.6, -17.4, 8, 5)  # moonlit crown
    fp.ell(ORANGE, -3.4, -16.4, 7, 4)
    _tail(fp, (0, 10), (tail * 7, 17), (tail * 13, 20), 5.8)
    return fp.p.done()


def _fox_right(blink, tail):
    fp = _FP()
    tip_y = {-1: -9.0, 0: 3.0, 1: 14.0}[tail]
    _tail(fp, (-11, 6), (-24, (6 + tip_y) / 2 + 4), (-32, tip_y), 6.2)
    for x in (-9.5, 7.6):                            # far legs (behind)
        fp.ell(shade(DEEP, 0.8), x + 2.4, 14.6, 5, 9)
        fp.ell(shade(BLACK, 1.0), x + 2.4, 18.4, 6, 4.4)
    fp.ell(DEEP, 0.6, 8.4, 32, 19)                   # body
    fp.ell(RIM, -0.6, 6.8, 31, 17.4)
    fp.ell(ORANGE, 0.3, 7.9, 30.4, 17.2)
    fp.ell(DEEP, -7.4, 9.6, 14.6, 14)                # haunch
    fp.ell(ORANGE, -8, 8.8, 13.4, 12.6)
    fp.ell(RIM, -10, 5.6, 6, 4)
    fp.ell(CREAM_SH, 3.4, 14, 18, 5)                 # belly
    fp.ell(CREAM, 10.4, 9.6, 11, 12)                 # chest
    for x in (-9.5, 7.6):                            # near legs
        fp.ell(DEEP, x + 0.4, 14.6, 5.6, 9.4)
        fp.ell(ORANGE, x, 14.0, 5, 8.6)
        fp.ell(BLACK, x + 0.5, 18.4, 6.6, 4.6)
        fp.ell((70, 58, 66), x - 0.6, 17.4, 2.4, 1.4)
    hx, hy = 11.4, -6.4
    fp.poly(DEEP, [(hx - 4.6, hy - 6), (hx - 2.6, hy - 22), (hx + 2.4, hy - 8)])   # far ear
    fp.poly(BLACK, [(hx - 3.4, hy - 17), (hx - 2.6, hy - 22), (hx - 1.0, hy - 16.6)])
    fp.circ(DEEP, hx + 0.6, hy + 0.8, 11.8)          # head
    fp.circ(RIM, hx - 0.8, hy - 0.8, 11.4)
    fp.circ(ORANGE, hx + 0.2, hy + 0.2, 11.2)
    fp.poly(DEEP, [(hx + 0.3, hy - 7), (hx + 4.8, hy - 24.6), (hx + 9.6, hy - 6.6)])   # near ear
    fp.poly(ORANGE, [(hx + 0.6, hy - 7.4), (hx + 4.8, hy - 24), (hx + 9.0, hy - 7)])
    fp.poly(PINK, [(hx + 3.0, hy - 8), (hx + 5.0, hy - 19), (hx + 7.4, hy - 8)])
    fp.poly(BLACK, [(hx + 3.6, hy - 19.4), (hx + 4.8, hy - 24), (hx + 6.6, hy - 19.2)])
    fp.line(RIM, (hx + 1, hy - 8), (hx + 4.4, hy - 22), 0.8)
    fp.poly(DEEP, [(hx + 3, hy - 5), (hx + 17.4, hy + 0.4), (hx + 17, hy + 3.4), (hx + 4, hy + 6.6)])   # snout
    fp.poly(ORANGE, [(hx + 3, hy - 5.4), (hx + 17, hy + 0), (hx + 16.4, hy + 2.6), (hx + 4, hy + 5.4)])
    fp.poly(RIM, [(hx + 4, hy - 5.2), (hx + 16.6, hy - 0.2), (hx + 12, hy - 1.4)])
    fp.poly(CREAM, [(hx + 3, hy + 2.6), (hx + 16.4, hy + 2.4), (hx + 14, hy + 4.6), (hx + 4, hy + 7.4)])
    fp.poly(CREAM_SH, [(hx - 7.6, hy + 2.4), (hx - 2, hy + 9.6), (hx + 1.6, hy + 7.2), (hx + 6, hy + 10), (hx + 7, hy + 5)])
    fp.poly(CREAM, [(hx - 7, hy + 1.4), (hx - 6.4, hy + 6.4), (hx - 2.4, hy + 5.4), (hx - 0.8, hy + 9.0),
                    (hx + 2.4, hy + 6.2), (hx + 6.6, hy + 8.6), (hx + 7, hy + 3), (hx + 1, hy + 0.4)])
    fp.circ(BLACK, hx + 17.4, hy + 1.2, 2.3)          # nose
    fp.circ((150, 130, 140), hx + 16.8, hy + 0.4, 0.6)
    _eye(fp, hx + 5.6, hy - 2.6, blink, 3.6, 4.4)
    return fp.p.done()


def _pancake():
    p = Pen(84, 30)
    cx, cy = 42, 15
    for x, y in ((14, 6), (14, 24), (70, 5), (70, 25)):        # splayed paws
        p.ell(BLACK, x - 5, y - 3, 10, 6)
    p.poly(ORANGE, [(10, 16), (2, 10), (1, 15), (2, 21)])     # tail flattened out
    p.ell(ORANGE, 2, 10, 18, 11)
    p.ell(CREAM, 0, 11, 8, 9)
    p.ell(DEEP, 12, 4, 62, 23)
    p.ell(ORANGE, 12, 3, 61, 22)
    p.ell(RIM, 16, 4, 30, 6)
    p.ell(CREAM, 26, 9, 22, 11)
    p.poly(ORANGE, [(66, 7), (80, 1), (74, 11)])              # flat ears
    p.poly(ORANGE, [(66, 23), (80, 29), (74, 19)])
    p.poly(BLACK, [(77, 2.2), (80, 1), (78.6, 4)])
    p.poly(BLACK, [(77, 27.8), (80, 29), (78.6, 26)])
    p.ell(DEEP, 56, 4, 24, 22)
    p.ell(ORANGE, 56, 3.4, 23, 21)
    p.ell(CREAM, 60, 9, 18, 12)
    p.circ(BLACK, 77, cy, 2)
    for ex, ey in ((66, 10), (66, 20)):                       # x eyes
        p.line(BLACK, (ex - 2, ey - 2), (ex + 2, ey + 2), 1.1)
        p.line(BLACK, (ex + 2, ey - 2), (ex - 2, ey + 2), 1.1)
    return p.done()


def _fox_shadow():
    s = pygame.Surface((40, 14), pygame.SRCALPHA)
    for i in range(6):
        a = 18 + i * 17
        pygame.draw.ellipse(s, (10, 10, 30, a), (i * 2, i * 0.9, 40 - i * 4, 14 - i * 1.8))
    return s


def fox():
    got = CACHE.get("art:fox")
    if got is not None:
        return got
    frames = {}
    for tail in (-1, 0, 1):
        up = _alpha(_fox_up(tail))
        for blink in (0, 1):
            frames[("up", blink, tail)] = up
            frames[("down", blink, tail)] = _alpha(_fox_down(blink, tail))
            r = _alpha(_fox_right(blink, tail))
            frames[("right", blink, tail)] = r
            frames[("left", blink, tail)] = pygame.transform.flip(r, True, False)
    out = {"frames": frames, "pancake": _alpha(_pancake()), "shadow": _alpha(_fox_shadow())}
    CACHE["art:fox"] = out
    return out
