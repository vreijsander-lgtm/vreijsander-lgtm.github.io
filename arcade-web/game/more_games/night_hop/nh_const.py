"""Night Hop: shared sizes, colour helpers, the drawing pen, shadows and lights.

Every other nh_*.py file imports from here. Nothing in this file draws on the
screen by itself; the pictures are made once and kept in CACHE (this module
stays loaded between rounds, so a new round starts instantly).
"""
import math

import pygame

W, H = 540, 960
CELL = 60
COLS = 9
SS = 2                      # sprites are drawn SS times bigger, then scaled down

CACHE = {}                  # made-once pictures and sounds, kept between rounds
MEMORY = {"best_points": 0, "best_row": 0}   # best of this arcade session

SHADOW = (10, 10, 30)       # night shadows are dark blue, not black

# body size (length, height) of every vehicle, facing right
VEH_SIZE = {
    "car": (52, 36), "taxi": (52, 36), "police": (56, 36), "van": (66, 38),
    "truck": (112, 42), "bus": (150, 44), "scooter": (30, 16), "bike": (30, 12),
    "forklift": (42, 30),
}
TRAIN_CAR = 120             # one train car is 116 long, cars are 120 apart
TRAM_CAR = 132              # one tram car is 128 long, cars are 132 apart
TRAIN_H = 48
TRAM_H = 46


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def down(surf, w=None, h=None):
    """A picture drawn SS times too big -> its real size, with smooth edges."""
    sw, sh = surf.get_size()
    return pygame.transform.smoothscale(surf, (max(1, int(w or sw // SS)), max(1, int(h or sh // SS))))


class Pen:
    """Draw in real pixels on a surface SS times bigger. done() gives the real-size picture."""

    def __init__(self, w, h):
        self.w, self.h = int(math.ceil(w)), int(math.ceil(h))
        self.s = pygame.Surface((self.w * SS, self.h * SS), pygame.SRCALPHA)

    def _r(self, x, y, w, h):
        return pygame.Rect(round(x * SS), round(y * SS), max(1, round(w * SS)), max(1, round(h * SS)))

    def rect(self, col, x, y, w, h, r=0, width=0):
        pygame.draw.rect(self.s, col, self._r(x, y, w, h), int(width * SS), border_radius=int(r * SS))

    def ell(self, col, x, y, w, h, width=0):
        pygame.draw.ellipse(self.s, col, self._r(x, y, w, h), int(width * SS))

    def circ(self, col, x, y, r, width=0):
        pygame.draw.circle(self.s, col, (round(x * SS), round(y * SS)), max(1, round(r * SS)), int(width * SS))

    def poly(self, col, pts, width=0):
        pygame.draw.polygon(self.s, col, [(round(x * SS), round(y * SS)) for x, y in pts], int(width * SS))

    def line(self, col, a, b, width=1.0):
        pygame.draw.line(self.s, col, (round(a[0] * SS), round(a[1] * SS)),
                         (round(b[0] * SS), round(b[1] * SS)), max(1, round(width * SS)))

    def arc(self, col, x, y, w, h, a0, a1, width=1.0):
        pygame.draw.arc(self.s, col, self._r(x, y, w, h), a0, a1, max(1, round(width * SS)))

    def done(self):
        return down(self.s, self.w, self.h)


def with_shadow(img, dx=3, dy=6, alpha=120, soft=3):
    """Picture + its own soft silhouette as a shadow, offset down-right.
    Returns (surface, pad_x, pad_y): the original picture sits at (pad_x, pad_y)
    in the new surface (only > 0 when dx/dy are negative or soft > 0)."""
    w, h = img.get_size()
    pad = soft
    out = pygame.Surface((w + abs(dx) + pad * 2, h + abs(dy) + pad * 2), pygame.SRCALPHA)
    sh = img.copy()
    sh.fill((SHADOW[0], SHADOW[1], SHADOW[2], 255), special_flags=pygame.BLEND_RGBA_MIN)
    sh.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    if soft:
        big = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
        big.blit(sh, (pad, pad))
        k = max(1, soft)
        small = pygame.transform.smoothscale(big, (max(1, (w + pad * 2) // (k + 1)), max(1, (h + pad * 2) // (k + 1))))
        sh = pygame.transform.smoothscale(small, (w + pad * 2, h + pad * 2))
        out.blit(sh, (max(0, dx), max(0, dy)))
    else:
        out.blit(sh, (pad + max(0, dx), pad + max(0, dy)))
    px, py = pad + max(0, -dx), pad + max(0, -dy)
    out.blit(img, (px, py))
    return out, px, py


class Spr:
    """A finished sprite.

    img:    the picture (with its shadow)
    ox, oy: where img's top-left goes, relative to the sprite's ANCHOR
            (cell items: the cell's top-left; vehicles/floaters: the body's top-left)
    lights: [(glow name, dx, dy)]  light-map lights, (dx, dy) = light CENTRE from the anchor
    emits:  [(glow name, dx, dy)]  shining bits added after lighting, centre from the anchor
    flash:  [(dx, dy)]             blinking beacons the game animates (police, forklift)
    """

    def __init__(self, img, ox=0, oy=0, lights=None, emits=None, flash=None):
        self.img, self.ox, self.oy = img, ox, oy
        self.lights = lights or []
        self.emits = emits or []
        self.flash = flash or []


def finish(pen_or_img, ox=0, oy=0, lights=None, emits=None, flash=None, shadow=(3, 6, 120, 3)):
    """Pen (or picture) -> Spr with a soft shadow. ox/oy = where the BODY's top-left
    sits relative to the anchor (usually 0, 0, or negative oy for tall things)."""
    img = pen_or_img.done() if isinstance(pen_or_img, Pen) else pen_or_img
    if shadow:
        img, px, py = with_shadow(img, *shadow)
    else:
        px = py = 0
    return Spr(img, ox - px, oy - py, lights, emits, flash)


_MIRROR = {"beam_r": "beam_l", "beam_l": "beam_r"}


def finish_pair(pen_or_img, ox=0, oy=0, lights=None, emits=None, flash=None, shadow=(3, 6, 120, 3)):
    """For things drawn FACING RIGHT that also drive/float left.
    Returns (spr_right, spr_left). The left one is the mirrored body with its
    shadow still falling down-right; light/emit/flash spots are mirrored too
    (beam_r becomes beam_l)."""
    body = pen_or_img.done() if isinstance(pen_or_img, Pen) else pen_or_img
    bw = body.get_width()
    right = finish(body, ox, oy, lights, emits, flash, shadow)
    m = lambda lst: [(_MIRROR.get(n, n), bw - dx, dy) for n, dx, dy in (lst or [])]
    left = finish(pygame.transform.flip(body, True, False), ox, oy, m(lights), m(emits),
                  [(bw - dx, dy) for dx, dy in (flash or [])], shadow)
    return right, left


# ----------------------------------------------------------------------
# LIGHTS: soft round glows, made once. Used by name.
#   light-map lights (big, coloured): lamp cool neon_pink neon_cyan police_r police_b
#       beam_r beam_l tail red train fox fly gold window boat amber spark
#   emits (small, bright, added on top): bulb head tailbulb redbulb e_fly e_gold e_win
#       e_neon_pink e_neon_cyan e_blue e_amber e_star e_eye e_spark e_white
# get_glow(name) -> (surface, cx, cy): blit at (x - cx, y - cy) with BLEND_RGB_ADD
# so the light's centre lands on (x, y).
# ----------------------------------------------------------------------
GLOW_SPECS = {
    # name: (radius, colour, power, stretch (w, h) or None, centre fraction (fx, fy))
    "lamp": (170, (255, 196, 120), 1.6, None, (0.5, 0.5)),
    "cool": (190, (190, 215, 255), 1.5, None, (0.5, 0.5)),
    "neon_pink": (130, (255, 60, 170), 1.5, None, (0.5, 0.5)),
    "neon_cyan": (130, (40, 210, 255), 1.5, None, (0.5, 0.5)),
    "police_r": (120, (255, 30, 40), 1.5, None, (0.5, 0.5)),
    "police_b": (120, (40, 80, 255), 1.5, None, (0.5, 0.5)),
    "beam_r": (130, (255, 245, 215), 1.1, (250, 96), (0.08, 0.5)),
    "beam_l": (130, (255, 245, 215), 1.1, (250, 96), (0.92, 0.5)),
    "tail": (26, (255, 40, 50), 1.6, None, (0.5, 0.5)),
    "red": (110, (255, 40, 40), 1.6, None, (0.5, 0.5)),
    "train": (120, (255, 220, 160), 1.4, (140, 110), (0.5, 0.5)),
    "fox": (120, (175, 150, 115), 1.5, None, (0.5, 0.5)),
    "fly": (60, (120, 255, 80), 1.6, None, (0.5, 0.5)),
    "gold": (80, (255, 200, 60), 1.6, None, (0.5, 0.5)),
    "window": (50, (255, 180, 100), 1.6, None, (0.5, 0.5)),
    "boat": (90, (255, 200, 130), 1.5, None, (0.5, 0.5)),
    "amber": (100, (255, 150, 30), 1.5, None, (0.5, 0.5)),
    "spark": (70, (160, 200, 255), 1.4, None, (0.5, 0.5)),
    "bulb": (22, (255, 230, 170), 2.0, None, (0.5, 0.5)),
    "head": (12, (255, 250, 220), 1.8, None, (0.5, 0.5)),
    "tailbulb": (10, (255, 60, 70), 1.8, None, (0.5, 0.5)),
    "redbulb": (18, (255, 50, 50), 1.6, None, (0.5, 0.5)),
    "e_fly": (9, (200, 255, 120), 2.0, None, (0.5, 0.5)),
    "e_gold": (13, (255, 220, 110), 2.0, None, (0.5, 0.5)),
    "e_win": (8, (230, 170, 90), 1.4, (16, 10), (0.5, 0.5)),
    "e_neon_pink": (14, (255, 90, 190), 1.6, None, (0.5, 0.5)),
    "e_neon_cyan": (14, (80, 230, 255), 1.6, None, (0.5, 0.5)),
    "e_blue": (16, (80, 120, 255), 1.6, None, (0.5, 0.5)),
    "e_amber": (14, (255, 170, 60), 1.6, None, (0.5, 0.5)),
    "e_star": (8, (255, 255, 230), 2.2, None, (0.5, 0.5)),
    "e_eye": (7, (255, 220, 90), 2.0, None, (0.5, 0.5)),
    "e_spark": (12, (200, 230, 255), 2.0, None, (0.5, 0.5)),
    "e_white": (10, (255, 255, 255), 2.0, None, (0.5, 0.5)),
}


def _make_glow(radius, color, power):
    size = radius * 2
    surf = pygame.Surface((size, size))
    surf.fill((0, 0, 0))
    steps = 40
    for i in range(steps):
        f = i / float(steps - 1)
        k = f ** power
        pygame.draw.circle(surf, (int(color[0] * k), int(color[1] * k), int(color[2] * k)),
                           (radius, radius), max(1, int(radius * (1 - f) + 1)))
    return surf


def get_glow(name):
    """(surface, cx, cy) for a named glow; blit at (x - cx, y - cy) with BLEND_RGB_ADD."""
    key = "glow:" + name
    g = CACHE.get(key)
    if g is None:
        radius, color, power, stretch, (fx, fy) = GLOW_SPECS[name]
        surf = _make_glow(radius, color, power)
        if stretch:
            surf = pygame.transform.smoothscale(surf, stretch)
        surf = surf.convert()
        w, h = surf.get_size()
        g = (surf, int(w * fx), int(h * fy))
        CACHE[key] = g
    return g
