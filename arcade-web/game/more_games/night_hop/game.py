"""
NIGHT HOP - a little fox hops up through a city at night.

HOW TO PLAY
    Push the stick to hop (UP / DOWN / LEFT / RIGHT). BUTTON 2 also hops forward.
    Climb through five parts of town: the park, the old town, the rail yard,
    downtown and the docks. Dodge cars, bikes, trams and trains, ride logs,
    lily pads, canal boats and barges, and watch the signals.
    The dark creeps up from below: stand still too long and it catches you.

POINTS
    +1 for every new row, +5 for a firefly (+25 for a golden one),
    +2 for a close call, +10 for every new part of town.

HOW IT LOOKS THE WAY IT DOES
    Everything is drawn in code (no picture or sound files). The scene is painted
    in full colour, then multiplied with a "light map": a dark night colour
    everywhere, plus warm pools from street lamps, headlight beams, lit windows,
    neon signs and a small glow around the fox. Bright things (bulbs, windows,
    fireflies) are added on top afterwards so they really shine.

FILES
    game.py            the game itself (this file)
    nh_const.py        sizes, colour helpers, the drawing pen, lights
    nh_world.py        how the town is built row by row (districts, lanes, traffic)
    nh_art_world.py    ground, trees, houses, lamps... and the fox
    nh_art_vehicles.py cars, bikes, trams, trains, logs, boats, barges
    nh_sound.py        all sounds, made from maths when the game starts
"""
import math
import random

import pygame

from nh_const import (W, H, CELL, COLS, CACHE, MEMORY, VEH_SIZE, TRAIN_CAR, TRAM_CAR, TRAIN_H, TRAM_H,
                      shade, mix, get_glow)
import nh_world
import nh_art_world
import nh_art_vehicles
import nh_sound

# ======================================================================
# INFO FOR THE ARCADE LIST                         >>> ARCADE NEEDS THIS
# ======================================================================
TITLE = "NIGHT HOP"
AUTHOR = "JOHAN"
DESCRIPTION = "HOP ACROSS TOWN BEFORE THE DARK GETS YOU"
SCORE_NAME = "POINTS"

# ======================================================================
# SETTINGS
# ======================================================================
BASE_Y = H - 3 * CELL       # top of row 0 before the camera moves
PLAYER_LINE = 560           # the camera keeps the fox at or below this height
HOP_TIME = 0.12
REPEAT = 0.19               # holding the stick hops again after this long
DEATH_LINE = H - 46         # the dark catches the fox below this
FOX_HIT = 14                # half width of the fox for collisions

PTS_FLY, PTS_GOLD, PTS_CLOSE, PTS_DISTRICT = 5, 25, 2, 10

ROADS = ("road", "tram")
HONKERS = ("car", "taxi", "van", "truck", "bus", "police")
WORDS = {"car": "SQUASHED!", "train": "FLATTENED!", "tram": "TRAM'D!", "water": "SPLASH!",
         "sink": "SUNK!", "swept": "SWEPT AWAY!", "dark": "TOO SLOW!"}
TIPS = ["CATCH FIREFLIES FOR POINTS", "RIDE LOGS, PADS AND BOATS", "RED LIGHTS MEAN A TRAIN",
        "LILY PADS SINK NOW AND THEN", "DON'T STAND STILL TOO LONG"]


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def ease_out(t):
    t = clamp(t, 0.0, 1.0)
    return 1 - (1 - t) ** 3


# ======================================================================
# THE GAME                                             >>> ARCADE NEEDS THIS
# ======================================================================
class Game:
    def __init__(self):
        self.score = 0              # >>> ARCADE NEEDS THIS
        self.game_over = False      # >>> ARCADE NEEDS THIS
        self.rng = random.Random()
        self.t = 0.0

        self.load_art()
        self.snd = nh_sound.sounds()
        self.world = nh_world.World(random.Random())   # its own dice: effects never change the town

        # the fox
        self.row = 0
        self.px = 4 * CELL + CELL / 2.0
        self.hop = None             # [from_x, from_row, to_x, to_row, time]
        self.queued = None
        self.facing = "up"
        self.since_hop = 9.0
        self.land_t = 9.0
        self.idle_t = 0.0
        self.blink_at = 2.5
        self.best_row = 0
        self.bonus = 0

        # camera, effects, state
        self.scroll = 0.0
        self.started = False
        self.start_t = 0.0
        self.dying = None
        self.die_t = 0.0
        self.fling = None           # [x, screen y, vx, vy, angle, spin] when a train hits
        self.swept_at = None
        self.pending_close = None
        self.hitstop = 0.0
        self.trauma = 0.0
        self.flash = 0.0
        self.particles = []         # [x, world y, vx, vy, age, life, colour, size, glows, gravity]
        self.rings = []             # [x, world y, age, life]
        self.popups = []            # [surface, x, world y, age, life]
        self.banner = None          # [district, lap, age]
        self.banner_row = 0
        self.last_fly_t = -9.0
        self.fly_step = 0
        self.close_done = set()
        self.honked = {}
        self.sound_t = {}
        self.new_best_said = False
        self.dark_level = 0.0
        self.score_pop = 0.0
        self.score_for = -1
        self.score_img = None

        d0 = nh_world.DISTRICTS[0]
        self.amb = [float(c) for c in d0["ambient"]]
        self.weather = {"fireflies": 1.0, "rain": 0.0, "fog": 0.0}
        self.fireflies = [[self.rng.uniform(0, W), self.rng.uniform(0, H), self.rng.uniform(0, math.tau)]
                          for _ in range(18)]
        self.rain = [[self.rng.uniform(0, W), self.rng.uniform(-H, H), self.rng.uniform(820, 1100),
                      self.rng.uniform(12, 22)] for _ in range(90)]
        self.eyes = [[self.rng.uniform(40, W - 40), self.rng.uniform(0.25, 0.8), self.rng.uniform(0, 5)]
                     for _ in range(6)]
        self.tip_i = self.rng.randrange(len(TIPS))

    # ------------------------------------------------------------------
    # pictures (made once per arcade session, kept in CACHE)
    # ------------------------------------------------------------------
    def load_art(self):
        self.tiles = nh_art_world.tiles()
        self.items = nh_art_world.items()
        self.bigs = nh_art_world.bigs()
        fox = nh_art_world.fox()
        self.fox_frames, self.pancake, self.fox_shadow = fox["frames"], fox["pancake"], fox["shadow"]
        self.veh = nh_art_vehicles.vehicles()
        self.trains = nh_art_vehicles.trains()
        self.floaters = nh_art_vehicles.floaters()
        self.glows = {name: get_glow(name) for name in
                      ("lamp", "fox", "fly", "gold", "e_fly", "e_gold", "e_star", "e_eye", "red", "redbulb",
                       "police_r", "police_b", "e_blue", "redbulb", "amber", "e_amber", "spark", "e_spark",
                       "train", "e_win", "head", "e_white")}

        fx = CACHE.get("game_fx")
        if fx is None:
            fx = {}
            fx["scene"] = pygame.Surface((W, H)).convert()
            fx["light"] = pygame.Surface((W, H)).convert()
            fx["fog_top"] = self.vgradient(W, 230, (6, 8, 26, 235), (6, 8, 26, 0))
            vig = pygame.Surface((W, H), pygame.SRCALPHA)
            for i in range(44):
                a = int(120 * (1 - i / 44.0) ** 2)
                pygame.draw.rect(vig, (0, 0, 10, a), (i, i, W - 2 * i, H - 2 * i), 1)
            e = 44
            fx["vig"] = [(vig.subsurface((0, 0, W, e)).copy(), (0, 0)),
                         (vig.subsurface((0, H - e, W, e)).copy(), (0, H - e)),
                         (vig.subsurface((0, e, e, H - 2 * e)).copy(), (0, e)),
                         (vig.subsurface((W - e, e, e, H - 2 * e)).copy(), (W - e, e))]
            fx["dark"] = self.vgradient(W, 520, (3, 3, 12, 0), (3, 3, 12, 255), curve=0.55)
            blob = pygame.Surface((180, 180), pygame.SRCALPHA)
            for i in range(30):
                f = i / 29.0
                pygame.draw.circle(blob, (3, 3, 12, int(14 + 60 * f)), (90, 90), int(90 * (1 - f) + 2))
            fx["blob"] = blob
            fx["danger"] = self.vgradient(W, 260, (255, 30, 60, 0), (255, 30, 60, 120))
            fog = pygame.Surface((W * 2, 150), pygame.SRCALPHA)
            frng = random.Random(5)
            for _ in range(70):
                r = frng.randint(30, 70)
                x, y = frng.randint(0, W * 2), frng.randint(r // 2, 150 - r // 2)
                s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                for i in range(12):
                    pygame.draw.circle(s, (150, 170, 200, 5), (r, r), int(r * (1 - i / 12.0)) + 1)
                fog.blit(s, (x - r, y - r))
                if x - r < 0:
                    fog.blit(s, (x - r + W * 2, y - r))
                if x + r > W * 2:
                    fog.blit(s, (x - r - W * 2, y - r))
            fx["fog"] = fog
            fx["f_huge"] = pygame.font.Font(None, 120)
            fx["f_big"] = pygame.font.Font(None, 100)
            fx["f_med"] = pygame.font.Font(None, 46)
            fx["f_small"] = pygame.font.Font(None, 30)
            fx["f_tiny"] = pygame.font.Font(None, 24)
            fx["title"] = self.glow_text("NIGHT HOP", fx["f_huge"], (255, 170, 70))
            fx["texts"] = {}
            CACHE["game_fx"] = fx
        self.fx = fx
        self.scene, self.light = fx["scene"], fx["light"]

    @staticmethod
    def vgradient(w, h, top, bottom, curve=1.0):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = (y / float(max(1, h - 1))) ** curve
            surf.fill(tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(4)), (0, y, w, 1))
        return surf

    @staticmethod
    def glow_text(text, font, color):
        core = font.render(text, True, color)
        w, h = core.get_size()
        pad = 24
        out = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
        halo = font.render(text, True, shade(color, 0.9))
        for r in (10, 6, 3):
            small = pygame.transform.smoothscale(halo, (max(1, w // r), max(1, h // r)))
            blur = pygame.transform.smoothscale(small, (w, h))
            blur.set_alpha(90)
            out.blit(blur, (pad, pad))
        out.blit(font.render(text, True, (20, 10, 30)), (pad + 3, pad + 4))
        out.blit(core, (pad, pad))
        return out

    def text(self, txt, size, color, outline=(12, 6, 26)):
        """Outlined text, cached."""
        key = (txt, size, color, outline)
        img = self.fx["texts"].get(key)
        if img is None:
            font = self.fx[size]
            core = font.render(txt, True, color)
            w, h = core.get_size()
            o = 3 if size in ("f_big", "f_huge", "f_med") else 2
            img = pygame.Surface((w + o * 2, h + o * 2 + 2), pygame.SRCALPHA)
            if outline:
                sh = font.render(txt, True, outline)
                for dx in range(-o, o + 1):
                    for dy in range(-o, o + 3):
                        if dx * dx + dy * dy <= (o + 1) * (o + 1) + 4:
                            img.blit(sh, (o + dx, o + dy))
            img.blit(core, (o, o))
            if len(self.fx["texts"]) > 400:
                self.fx["texts"].clear()
            self.fx["texts"][key] = img
        return img

    # ------------------------------------------------------------------
    # the world
    # ------------------------------------------------------------------
    def lane(self, r):
        return self.world.lane(r)

    def row_y(self, r):
        return BASE_Y - r * CELL + self.scroll

    def visible_rows(self):
        lo = int(math.floor((BASE_Y + self.scroll - H) / CELL)) - 1
        hi = int(math.ceil((BASE_Y + self.scroll + CELL) / CELL)) + 1
        return lo, hi

    def district(self, r):
        return nh_world.DISTRICTS[self.lane(r).dist]

    # ------------------------------------------------------------------
    # the fox
    # ------------------------------------------------------------------
    def fox_pos(self):
        """(x, visual row, hop fraction) of the fox right now."""
        if self.hop:
            fx, fr, tx, tr, t = self.hop
            f = min(1.0, t / HOP_TIME)
            return fx + (tx - fx) * f, fr + (tr - fr) * f, f
        return self.px, float(self.row), 0.0

    def occupied_row(self):
        if self.hop:
            return self.hop[3] if self.hop[4] / HOP_TIME >= 0.5 else self.hop[1]
        return self.row

    def floater_at(self, lane, x, margin=4):
        for obj, lx in lane.spans():
            m = 7 if obj.kind == "pad" else margin
            if lx + m <= x <= lx + obj.length - m:
                return obj, lx
        return None, 0.0

    def try_hop(self, d):
        dx, dr = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}[d]
        self.facing = d
        tr = self.row + dr
        target = self.lane(tr)
        tx = self.px + dx * CELL
        if target.kind != "water":
            col = int(round((tx - CELL / 2.0) / CELL))
            if dx and (col < 0 or col >= COLS):
                self.since_hop = 0.0
                return False
            col = max(0, min(COLS - 1, col))
            if not self.world.free(tr, col):
                # coming off something that floats: allow the neighbour cell when it's close
                alt = None
                if not dx:
                    for c2 in (col - 1, col + 1):
                        if 0 <= c2 < COLS and self.world.free(tr, c2) and abs(c2 * CELL + CELL / 2.0 - tx) < 44:
                            alt = c2
                            break
                if alt is None:
                    self.land_t = 0.0           # a little bump
                    self.since_hop = 0.0        # and don't bump again every frame
                    return False
                col = alt
            tx = col * CELL + CELL / 2.0
        elif dx and (tx < CELL * 0.5 - 1 or tx > W - CELL * 0.5 + 1):
            return False
        self.pending_close = self.close_check_leave()
        self.hop = [self.px, self.row, tx, tr, 0.0]
        self.since_hop = 0.0
        self.idle_t = 0.0
        if not self.started:
            self.started = True
            self.start_t = self.t
            self.snd.play("start", 0.7)
            here_lane = self.lane(self.row)
            self.banner = [here_lane.dist, here_lane.lap, -0.25]
        self.snd.play("hop", 0.55)
        here = self.lane(self.row).kind
        if here != "water":
            self.puff(self.px, self.row_y(self.row) + CELL - 14, 5, (200, 200, 214))
        return True

    def land(self):
        fx, fr, tx, tr, _t = self.hop
        self.hop = None
        self.px, self.row = tx, tr
        self.land_t = 0.0
        lane = self.lane(tr)
        if tr > self.best_row:
            self.best_row = tr
            if lane.first and tr > self.banner_row and tr > 3:
                self.banner_row = tr
                self.banner = [lane.dist, lane.lap, 0.0]
                self.add_points(PTS_DISTRICT, "NEW AREA +%d" % PTS_DISTRICT, (255, 220, 140))
                self.snd.play("district", 0.8)
            if (not self.new_best_said and MEMORY["best_row"] > 10 and tr > MEMORY["best_row"]):
                self.new_best_said = True
                self.popup("NEW BEST!", self.px, self.row_y(tr) - 30, (255, 230, 120), "f_med", 1.6)
                self.snd.play("gold", 0.6)
        self.update_score()
        if lane.kind == "water":
            obj, _lx = self.floater_at(lane, self.px)
            if obj is None:
                self.die("water")
                return
            if obj.kind == "pad" and lane.pad_level(obj, self.world.t) >= 2:
                self.die("sink")
                return
            self.ripple(self.px, self.row_y(tr) + CELL / 2.0 + 6, 0.5)
        else:
            self.snd.play("land", 0.35)
            if lane.kind in ROADS + ("rail",):
                self.close_check_land(lane)
        if self.queued:
            d, self.queued = self.queued, None
            self.try_hop(d)

    def update_score(self):
        self.score = self.best_row + self.bonus

    def add_points(self, n, label, color):
        self.bonus += n
        self.update_score()
        x, vr, _f = self.fox_pos()
        self.popup(label, x, self.row_y(vr) - 16, color)

    # ------------------------------------------------------------------
    # close calls
    # ------------------------------------------------------------------
    def close_award(self, key, pts=PTS_CLOSE):
        if key in self.close_done:
            return
        self.close_done.add(key)
        self.add_points(pts, "CLOSE! +%d" % pts, (140, 230, 255))
        self.snd.play("close", 0.7)
        self.trauma = min(1.0, self.trauma + 0.12)

    def close_check_leave(self):
        """Hopping away just before something hits you. Returns (key, points) or None;
        it is only paid once the hop is past halfway and the fox is still alive."""
        lane = self.lane(self.row)
        x = self.px
        if lane.kind == "road":
            for obj, cx in lane.spans():
                gap = (x - FOX_HIT) - (cx + obj.length) if lane.dir > 0 else cx - (x + FOX_HIT)
                if 0 <= gap < 34:
                    return (("v", obj.uid, self.row), PTS_CLOSE)
        elif lane.kind in ("rail", "tram") and lane.state == "run":
            gap = (x - FOX_HIT) - (lane.tx + lane.tlen) if lane.dir > 0 else lane.tx - (x + FOX_HIT)
            if 0 <= gap < 200:
                return (("t", self.row, id(lane.cars)), 5)
        return None

    def close_check_land(self, lane):
        """Landing right behind something that just went past."""
        x = self.px
        if lane.kind == "road":
            for obj, cx in lane.spans():
                gap = cx - (x + FOX_HIT) if lane.dir > 0 else (x - FOX_HIT) - (cx + obj.length)
                if 0 <= gap < 26:
                    self.close_award(("v", obj.uid, self.row))
        elif lane.kind in ("rail", "tram") and lane.state == "run":
            gap = lane.tx - (x + FOX_HIT) if lane.dir > 0 else (x - FOX_HIT) - (lane.tx + lane.tlen)
            if 0 <= gap < 70:
                self.close_award(("t", self.row, id(lane.cars)), 5)

    # ------------------------------------------------------------------
    # dying
    # ------------------------------------------------------------------
    def die(self, how):
        if self.dying:
            return
        self.dying = how
        self.die_t = 0.0
        x, vr, _f = self.fox_pos()
        y = self.row_y(vr) + CELL / 2.0
        self.hitstop = 0.11 if how in ("car", "train", "tram") else 0.05
        self.trauma = 1.0 if how in ("car", "train", "tram") else 0.5
        self.flash = 1.0 if how in ("car", "train", "tram") else 0.5
        if how in ("water", "sink"):
            self.splash(x, y)
            self.snd.play("splash", 0.9)
        elif how == "swept":
            self.snd.play("whoosh", 0.4)
        elif how == "car":
            self.burst(x, y)
            self.snd.play("crash", 0.9)
        elif how in ("train", "tram"):
            self.burst(x, y)
            lane = self.lane(self.occupied_row())
            self.fling = [x, y, lane.dir * self.rng.uniform(520, 700), -self.rng.uniform(620, 760), 0.0,
                          lane.dir * -self.rng.uniform(600, 900)]
            self.snd.play("crash", 1.0)
        elif how == "dark":
            self.snd.play("dark", 1.0)
        self.snd.stop("heart")
        best = max(MEMORY["best_points"], self.score)
        MEMORY["best_points"] = best
        MEMORY["best_row"] = max(MEMORY["best_row"], self.best_row)

    # ------------------------------------------------------------------
    # particles: [x, world y, vx, vy, age, life, colour, size, glows, gravity]
    # ------------------------------------------------------------------
    def puff(self, x, y, n, col):
        for _ in range(n):
            self.particles.append([x + self.rng.uniform(-10, 10), y - self.scroll,
                                   self.rng.uniform(-45, 45), self.rng.uniform(-34, -6),
                                   0.0, self.rng.uniform(0.25, 0.45), col, self.rng.uniform(3, 6), False, 40])

    def splash(self, x, y):
        for _ in range(26):
            a = self.rng.uniform(math.pi * 1.1, math.pi * 1.9)
            sp = self.rng.uniform(90, 280)
            self.particles.append([x, y - self.scroll, math.cos(a) * sp, math.sin(a) * sp, 0.0,
                                   self.rng.uniform(0.5, 0.9), (150, 210, 255), self.rng.uniform(2, 4), True, 520])
        for k in range(3):
            self.rings.append([x, y - self.scroll, -k * 0.18, 1.1])

    def ripple(self, x, y, life=0.6):
        self.rings.append([x, y - self.scroll, 0.0, life])

    def burst(self, x, y):
        for _ in range(30):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(80, 320)
            col = self.rng.choice(((255, 150, 60), (255, 230, 120), (255, 255, 255), (255, 90, 60)))
            self.particles.append([x, y - self.scroll, math.cos(a) * sp, math.sin(a) * sp, 0.0,
                                   self.rng.uniform(0.4, 0.8), col, self.rng.uniform(2, 4), True, 420])

    def sparkle(self, x, y, col, n=16):
        for _ in range(n):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(40, 170)
            self.particles.append([x, y - self.scroll, math.cos(a) * sp, math.sin(a) * sp - 40, 0.0,
                                   self.rng.uniform(0.4, 0.8), col, self.rng.uniform(1.5, 3), True, 60])

    def popup(self, txt, x, y, col, size="f_small", life=1.0):
        img = self.text(txt, size, col)
        x = clamp(x, img.get_width() / 2 + 6, W - img.get_width() / 2 - 6)
        busy = sum(1 for pp in self.popups if pp[3] < 0.45)
        self.popups.append([img, x, y - self.scroll - busy * 30, 0.0, life])

    # ------------------------------------------------------------------
    # update                                         >>> ARCADE NEEDS THIS
    # ------------------------------------------------------------------
    def update(self, dt, pressed, held):
        dt = min(dt, 0.05)
        self.t += dt
        self.trauma = max(0.0, self.trauma - dt * 1.7)
        self.flash = max(0.0, self.flash - dt * 3)
        self.score_pop = max(0.0, self.score_pop - dt)
        if self.hitstop > 0:                    # a tiny freeze when something hits
            self.hitstop -= dt
            return

        self.since_hop += dt
        self.land_t += dt
        self.idle_t += dt
        lo, hi = self.visible_rows()
        self.world.update(dt, lo - 3, hi + 4)
        self.lane_sounds(lo, hi)
        self.update_effects(dt)

        if self.dying:
            self.update_dying(dt)
            return

        # input: a new press always counts; a held stick hops again
        for d_ in ("up", "down", "left", "right", "button2"):
            if d_ in pressed:
                want = "up" if d_ == "button2" else d_
                if self.hop:
                    self.queued = want
                else:
                    self.try_hop(want)
        if not self.hop:
            for d_ in ("up", "left", "right", "down"):
                if d_ in held and self.since_hop >= REPEAT:
                    self.try_hop(d_)
                    break

        # the hop itself (whatever floats under the fox carries it along)
        drift_lane = self.lane(self.occupied_row())
        drift = drift_lane.dir * drift_lane.speed if drift_lane.kind == "water" else 0.0
        if self.hop:
            src, tgt = self.lane(self.hop[1]), self.lane(self.hop[3])
            if src.kind == "water":                 # where the fox left from floats along
                self.hop[0] += src.dir * src.speed * dt
            if tgt.kind == "water":                 # and so does where it lands
                self.hop[2] += tgt.dir * tgt.speed * dt
            self.hop[4] += dt
            if self.pending_close and self.hop[4] / HOP_TIME >= 0.5:
                key, pts = self.pending_close
                self.pending_close = None
                self.close_award(key, pts)
            if self.hop[4] >= HOP_TIME:
                self.land()
        else:
            self.px += drift * dt
        if self.dying:
            return

        self.check_hits()
        if self.dying:
            return
        self.collect()

        # camera: creeps up by itself, and follows the fox when it runs ahead
        if self.started:
            lap = self.lane(self.best_row).lap
            self.scroll += (12 + min(30.0, self.best_row * 0.15) + lap * 4) * dt
        x, vr, _f = self.fox_pos()
        fy = self.row_y(vr) + CELL / 2.0
        if fy < PLAYER_LINE:
            self.scroll += (PLAYER_LINE - fy) * min(1.0, dt * 5)
            fy = self.row_y(vr) + CELL / 2.0
        target = clamp((fy - (H - 330)) / 284.0, 0.0, 1.0) if self.started else 0.0
        self.dark_level += (target - self.dark_level) * min(1.0, dt * 6)
        if self.dark_level > 0.55 and self.t - self.sound_t.get("heart", -9) > 0.85 - 0.3 * self.dark_level:
            self.sound_t["heart"] = self.t
            self.snd.play("heart", 0.4 + 0.5 * self.dark_level)
        if fy > DEATH_LINE:
            self.die("dark")

    def check_hits(self):
        x, vr, f = self.fox_pos()
        r = self.occupied_row()
        here = self.lane(r)
        if here.kind == "water":
            if not self.hop:
                if x < 4 or x > W - 4:
                    self.die("swept")
                    return
                obj, _lx = self.floater_at(here, x)
                if obj is None:
                    self.die("water")
                    return
                if obj.kind == "pad":
                    lvl = here.pad_level(obj, self.world.t)
                    if lvl >= 2:
                        self.die("sink")
                        return
                    if lvl == 1 and self.t - self.sound_t.get(("sink", obj.uid), -9) > 1.5:
                        self.sound_t[("sink", obj.uid)] = self.t
                        self.snd.play("sink", 0.6)
            return
        if here.kind == "road":
            for obj, cx in here.spans():
                if cx + 3 < x + FOX_HIT and x - FOX_HIT < cx + obj.length - 3:
                    self.die("car")
                    return
                # honk at a fox standing in the road
                if obj.kind in HONKERS and not self.hop:
                    gap = (x - FOX_HIT) - (cx + obj.length) if here.dir > 0 else cx - (x + FOX_HIT)
                    if 0 < gap < 130 and self.t - self.honked.get(obj.uid, -9) > 3:
                        self.honked[obj.uid] = self.t
                        if self.t - self.sound_t.get("horn", -9) > 0.8:
                            self.sound_t["horn"] = self.t
                            self.snd.play("horn", 0.5)
        elif here.kind in ("rail", "tram") and here.state == "run":
            if here.tx < x + FOX_HIT + 2 and x - FOX_HIT - 2 < here.tx + here.tlen:
                self.die("train" if here.kind == "rail" else "tram")

    def collect(self):
        if self.hop and self.hop[4] / HOP_TIME < 0.6:
            return
        x, vr, _f = self.fox_pos()
        r = self.occupied_row()
        lane = self.lane(r)
        kind = None
        y = self.row_y(r) + CELL / 2.0
        if lane.kind == "water":
            obj, lx = self.floater_at(lane, x)
            if obj is not None and obj.fly:
                fx_ = lx + obj.length / 2.0
                if abs(fx_ - x) < 40 or obj.n <= 2:
                    kind, obj.fly = obj.fly, None
        elif lane.flies:
            col = int(round((x - CELL / 2.0) / CELL))
            if col in lane.flies and abs(col * CELL + CELL / 2.0 - x) < 26:
                kind = lane.flies.pop(col)
        if not kind:
            return
        if self.t - self.last_fly_t < 4.0:
            self.fly_step = min(7, self.fly_step + 1)
        else:
            self.fly_step = 0
        self.last_fly_t = self.t
        if kind == "gold":
            self.add_points(PTS_GOLD, "+%d" % PTS_GOLD, (255, 214, 90))
            self.sparkle(x, y - 10, (255, 210, 90), 26)
            self.snd.play("gold", 0.8)
        else:
            self.add_points(PTS_FLY, "+%d" % PTS_FLY, (200, 255, 140))
            self.sparkle(x, y - 10, (190, 255, 120), 14)
            self.snd.play("fly", 0.7, step=self.fly_step)

    def update_dying(self, dt):
        self.die_t += dt
        if self.dying == "swept":
            lane = self.lane(self.row)
            if self.swept_at is None:
                self.px += lane.dir * lane.speed * dt
                if self.px < -6 or self.px > W + 6 or self.die_t > 3.0:
                    self.swept_at = self.die_t
                    self.splash(clamp(self.px, 12, W - 12), self.row_y(self.row) + CELL / 2.0)
                    self.snd.play("splash", 0.7)
        if self.fling:
            fl = self.fling
            fl[0] += fl[2] * dt
            fl[1] += fl[3] * dt
            fl[3] += 1500 * dt
            fl[4] += fl[5] * dt
        if self.dying == "dark":
            self.dark_level = min(1.6, self.dark_level + dt * 1.5)
        if self.dying == "swept":
            done = self.swept_at is not None and self.die_t - self.swept_at > 1.2
        else:
            done = self.die_t > 1.5
        if done:
            self.game_over = True               # >>> ARCADE NEEDS THIS

    def update_effects(self, dt):
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += p[9] * dt
            p[2] *= (1 - min(1.0, dt * 1.5))
            p[4] += dt
        self.particles = [p for p in self.particles if p[4] < p[5]]
        for rg in self.rings:
            rg[2] += dt
        self.rings = [rg for rg in self.rings if rg[2] < rg[3]]
        for pp in self.popups:
            pp[3] += dt
        self.popups = [pp for pp in self.popups if pp[3] < pp[4]]
        if self.banner:
            self.banner[2] += dt
            if self.banner[2] > 2.6:
                self.banner = None
        if self.score != self.score_for:
            self.score_pop = 0.16

        # light and weather follow the part of town the fox is in
        x, vr, _f = self.fox_pos()
        d = self.district(int(round(vr)))
        k = min(1.0, dt * 1.2)
        for i in range(3):
            self.amb[i] += (d["ambient"][i] - self.amb[i]) * k
        for w in self.weather:
            want = 1.0 if d["weather"] == w else 0.0
            self.weather[w] += (want - self.weather[w]) * k

        if self.weather["rain"] > 0.02:
            for dr in self.rain:
                dr[1] += dr[2] * dt
                dr[0] -= dr[2] * 0.12 * dt
                if dr[1] > H:
                    dr[1] -= H + self.rng.uniform(0, 200)
                    dr[0] = self.rng.uniform(0, W + 120)
        if self.idle_t > self.blink_at:
            self.blink_at = self.idle_t + self.rng.uniform(1.8, 4.0)

    def lane_sounds(self, lo, hi):
        """Bells, horns and whooshes from the rails and tram lines near the fox."""
        fr = self.row
        for r in range(lo - 3, hi + 5):
            lane = self.lane(r)
            if lane.kind not in ("rail", "tram"):
                continue
            near = abs(r - fr)
            vol = clamp(1.0 - near / 6.0, 0.0, 1.0)
            for ev in lane.events:
                if vol <= 0:
                    continue
                if ev == "warn":
                    self.snd.play("tram" if lane.kind == "tram" else "bell", 0.6 * vol)
                    self.sound_t[("bell", r)] = self.t
                elif ev == "run":
                    if lane.kind == "rail":
                        self.snd.play("train", 0.5 * vol)
                        self.snd.play("whoosh", 0.6 * vol)
                    else:
                        self.snd.play("whoosh", 0.35 * vol)
            del lane.events[:]
            if lane.kind == "rail" and lane.state == "warn" and vol > 0:
                if self.t - self.sound_t.get(("bell", r), -9) > 0.42:
                    self.sound_t[("bell", r)] = self.t
                    self.snd.play("bell", 0.45 * vol)

    # ------------------------------------------------------------------
    # draw                                           >>> ARCADE NEEDS THIS
    # ------------------------------------------------------------------
    def draw(self, screen):
        sc = self.scene
        lights = []                 # (glow name, x, y) added onto the light map
        emits = []                  # (glow name, x, y) added onto the picture after lighting
        lo, hi = self.visible_rows()
        t = self.t
        wt = self.world.t

        self.draw_ground(sc, lo, hi, t)

        # things, from the top row down (lower rows overlap upper ones)
        fx, fvr, ff = self.fox_pos()
        fox_row = self.occupied_row()
        for r in range(hi, lo - 1, -1):
            lane = self.lane(r)
            y = self.row_y(r)
            k = lane.kind
            if k == "water":
                self.draw_floaters(sc, lane, y, wt, lights, emits)
                if r == fox_row:
                    self.draw_fox(fx, fvr, ff, lights, emits)
            elif k == "safe":
                self.draw_items(sc, lane, y, t, lights, emits)
            elif k == "road":
                self.draw_vehicles(sc, lane, y, t, lights, emits)
            elif k in ("rail", "tram"):
                self.draw_train(sc, lane, y, t, lights, emits)
            if r == fox_row and k != "water":
                self.draw_fox(fx, fvr, ff, lights, emits)

        # dust (lit by the scene light)
        for p in self.particles:
            if not p[8]:
                kk = 1 - p[4] / p[5]
                pygame.draw.circle(sc, p[6], (int(p[0]), int(p[1] + self.scroll)), max(1, int(p[7] * (0.5 + kk))))

        # light map
        L = self.light
        L.fill((int(self.amb[0]), int(self.amb[1]), int(self.amb[2])))
        add = pygame.BLEND_RGB_ADD
        for name, x, y in lights:
            img, cx, cy = self.glow(name)
            bx, by = x - cx, y - cy
            if bx < W and by < H and bx + img.get_width() > 0 and by + img.get_height() > 0:
                L.blit(img, (int(bx), int(by)), special_flags=add)
        if self.flash > 0:
            v = int(110 * self.flash)
            L.fill((v, v, v), special_flags=add)
        sc.blit(L, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

        # things that shine
        for name, x, y in emits:
            img, cx, cy = self.glow(name)
            bx, by = x - cx, y - cy
            if bx < W and by < H and bx + img.get_width() > 0 and by + img.get_height() > 0:
                sc.blit(img, (int(bx), int(by)), special_flags=add)
        self.draw_glints(sc, lo, hi, t)
        self.draw_weather(sc, t)
        for rg in self.rings:
            if rg[2] > 0:
                kk = rg[2] / rg[3]
                c = int(120 * (1 - kk))
                pygame.draw.ellipse(sc, (c // 2, c, int(c * 1.3) if c * 1.3 < 255 else 255),
                                    pygame.Rect(0, 0, int(20 + 70 * kk), int(8 + 26 * kk)).move(
                                        int(rg[0] - (10 + 35 * kk)), int(rg[1] + self.scroll - (4 + 13 * kk))), 2)
        for p in self.particles:
            if p[8]:
                kk = 1 - p[4] / p[5]
                c = (int(p[6][0] * kk), int(p[6][1] * kk), int(p[6][2] * kk))
                pygame.draw.circle(sc, c, (int(p[0]), int(p[1] + self.scroll)), max(1, int(p[7] * (0.6 + kk))))
                if kk > 0.5 and p[7] > 2.5:
                    sc.blit(self.glows["e_star"][0], (int(p[0]) - 8, int(p[1] + self.scroll) - 8), special_flags=add)

        # the best line from earlier rounds
        self.draw_best_line(sc)

        # night at the top, soft edges, the dark at the bottom
        sc.blit(self.fx["fog_top"], (0, 0))
        self.draw_dark(sc, t)
        for strip, pos in self.fx["vig"]:
            sc.blit(strip, pos)

        for img, x, y, age, life in self.popups:
            k = age / life
            rise = 46 * ease_out(age / 0.6)
            img.set_alpha(int(255 * clamp((1 - k) * 2.2, 0, 1)))
            s = 0.6 + 0.4 * ease_out(age / 0.12)
            if s < 0.99:
                im = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * s)), max(1, int(img.get_height() * s))))
            else:
                im = img
            sc.blit(im, im.get_rect(center=(int(x), int(y + self.scroll - rise))))
            img.set_alpha(255)

        self.draw_hud(sc)

        # onto the arcade screen (with a shake when something hits the fox)
        if self.trauma > 0.01:
            s = self.trauma * self.trauma
            n = lambda k: math.sin(t * 47.0 + k) * math.sin(t * 31.0 + k * 2.3)
            screen.fill((0, 0, 0))
            screen.blit(sc, (int(14 * s * n(1)), int(14 * s * n(7))))
        else:
            screen.blit(sc, (0, 0))

    def glow(self, name):
        g = self.glows.get(name)
        if g is None:
            g = get_glow(name)
            self.glows[name] = g
        return g

    def put(self, spr, ax, ay, lights, emits):
        self.scene.blit(spr.img, (int(ax + spr.ox), int(ay + spr.oy)))
        for name, dx, dy in spr.lights:
            lights.append((name, ax + dx, ay + dy))
        for name, dx, dy in spr.emits:
            emits.append((name, ax + dx, ay + dy))

    # ------------------------------------------------------------------
    # ground
    # ------------------------------------------------------------------
    def draw_ground(self, sc, lo, hi, t):
        for r in range(hi, lo - 1, -1):
            lane = self.lane(r)
            y = int(self.row_y(r))
            tl = self.tiles[lane.style]
            sc.blit(tl[lane.tile % len(tl)], (0, y))
            above, below = self.lane(r + 1), self.lane(r - 1)
            k = lane.kind
            if k == "safe":
                if below.kind != "safe":
                    if lane.style == "grass":
                        sc.fill((58, 120, 66), (0, y + CELL - 8, W, 4))
                        sc.fill((92, 62, 40), (0, y + CELL - 4, W, 4))
                    else:
                        sc.fill((186, 186, 196), (0, y + CELL - 7, W, 4))       # kerb
                        sc.fill((110, 110, 124), (0, y + CELL - 3, W, 3))
                elif below.style != lane.style:
                    sc.fill(shade((120, 120, 130), 0.9), (0, y + CELL - 2, W, 2))
                if above.kind in ROADS + ("rail",):
                    sc.fill(shade((150, 150, 160), 1.0), (0, y, W, 2))
            elif k in ROADS:
                if above.kind in ROADS:
                    if lane.style == "bike" or above.style == "bike":
                        sc.fill((236, 236, 240), (0, y - 1, W, 3))
                    elif above.dir != lane.dir:
                        sc.fill((240, 200, 70), (0, y - 3, W, 2))
                        sc.fill((240, 200, 70), (0, y + 1, W, 2))
                    else:
                        for x in range(8, W, 64):
                            sc.fill((232, 228, 210), (x, y - 1, 30, 3))
                else:
                    sc.fill((40, 40, 54), (0, y, W, 4))                         # kerb shadow
                if below.kind not in ROADS:
                    sc.fill((44, 44, 58), (0, y + CELL - 3, W, 3))
                if k == "tram" and lane.state != "wait" and int(t * 6) % 2 == 0:
                    sc.fill((200, 150, 40), (0, y + 2, W, 2))
                    sc.fill((200, 150, 40), (0, y + CELL - 4, W, 2))
            elif k == "water":
                if above.kind != "water":
                    if lane.style == "creek":
                        sc.fill((40, 84, 54), (0, y, W, 5))
                        sc.fill((16, 40, 50), (0, y + 5, W, 6))
                    else:
                        sc.fill((150, 146, 140), (0, y, W, 5))                  # stone quay edge
                        sc.fill((12, 24, 44), (0, y + 5, W, 7))
                if below.kind != "water":
                    if lane.style == "creek":
                        sc.fill((70, 110, 60), (0, y + CELL - 3, W, 3))
                    else:
                        sc.fill((130, 126, 122), (0, y + CELL - 3, W, 3))
                light_c = {"creek": (70, 150, 150), "canal": (70, 140, 200), "harbour": (60, 110, 170)}.get(
                    lane.style, (70, 150, 230))
                for i in range(7):
                    wx = (i * 97 + lane.row * 53 + lane.shift * 0.55) % (W + 80) - 40
                    wy = y + 12 + (i * 17 + lane.row * 7) % (CELL - 24)
                    sc.fill(light_c, (int(wx), wy, 26 + (i % 3) * 10, 2))
            elif k == "rail" and lane.state != "wait" and int(t * 8) % 2 == 0:
                sc.fill((150, 60, 60), (0, y + 2, W, 3))
                sc.fill((150, 60, 60), (0, y + CELL - 5, W, 3))

    # ------------------------------------------------------------------
    # things on the ground
    # ------------------------------------------------------------------
    def draw_items(self, sc, lane, y, t, lights, emits):
        drawn_big = False
        for c in sorted(lane.items):
            name = lane.items[c]
            if name == "big":
                continue
            vs = self.items.get(name)
            if not vs:
                continue
            spr = vs[lane.ivar.get(c, 0) % len(vs)]
            self.put(spr, c * CELL, y, lights, emits)
        for start, span, name, var in lane.big:
            group = self.bigs.get(name, {}).get(span)
            if group:
                self.put(group[var % len(group)], start * CELL, y, lights, emits)
                drawn_big = True
        for c, kind in lane.flies.items():
            self.firefly(c * CELL + CELL / 2.0, y + CELL / 2.0 - 8, kind, t + c, lights, emits)
        return drawn_big

    def firefly(self, x, y, kind, ph, lights, emits):
        bob = math.sin(self.t * 3 + ph * 1.7) * 5
        sway = math.sin(self.t * 1.3 + ph) * 4
        x, y = x + sway, y + bob
        if kind == "gold":
            lights.append(("gold", x, y))
            emits.append(("e_gold", x, y))
            if int(self.t * 5 + ph) % 3 == 0:
                emits.append(("e_star", x + 6, y - 7))
        else:
            lights.append(("fly", x, y))
            if math.sin(self.t * 4 + ph) > -0.6:
                emits.append(("e_fly", x, y))

    def draw_vehicles(self, sc, lane, y, t, lights, emits):
        side = 0 if lane.dir > 0 else 1
        for obj, cx in lane.spans():
            if cx > W + 260 or cx + obj.length < -260:
                continue
            vs = self.veh.get(obj.kind)
            if not vs:
                continue
            spr = vs[obj.var % len(vs)][side]
            top = y + (CELL - VEH_SIZE.get(obj.kind, (52, 36))[1]) / 2.0
            self.put(spr, cx, top, lights, emits)
            if spr.flash:
                on = int(t * 7 + obj.uid) % 2
                for i, (dx, dy) in enumerate(spr.flash):
                    if obj.kind == "police":
                        name = ("police_r", "police_b")[(i + on) % 2]
                        lights.append((name, cx + dx, top + dy))
                        emits.append(("redbulb" if name == "police_r" else "e_blue", cx + dx, top + dy))
                    elif on:
                        lights.append(("amber", cx + dx, top + dy))
                        emits.append(("e_amber", cx + dx, top + dy))

    def draw_floaters(self, sc, lane, y, wt, lights, emits):
        side = 0 if lane.dir > 0 else 1
        fl = self.floaters
        for obj, lx in lane.spans():
            if lx > W + 40 or lx + obj.length < -40:
                continue
            k = obj.kind
            if k == "log":
                spr = fl["log"].get(obj.n) or fl["log"][3]
                h = 40
            elif k == "pad":
                trio = fl["pad"][obj.var % len(fl["pad"])]
                lvl = lane.pad_level(obj, wt)
                spr = trio[min(2, lvl)]
                h = 48
                if lvl >= 1 and int(wt * 8 + obj.uid) % 3 == 0:
                    self.rings.append([lx + obj.length / 2.0 + self.rng.uniform(-14, 14),
                                       y + CELL / 2.0 - self.scroll + self.rng.uniform(-8, 8), 0.0, 0.5])
            elif k == "boat":
                group = fl["boat"].get(obj.n) or fl["boat"][2]
                spr = group[obj.var % len(group)][side]
                h = 40
            elif k == "barge":
                group = fl["barge"].get(obj.n) or fl["barge"][4]
                spr = group[obj.var % len(group)][side]
                h = 46
            else:
                group = fl["crate"]
                spr = group[obj.var % len(group)]
                h = 46
            top = y + (CELL - h) / 2.0
            self.put(spr, lx, top, lights, emits)
            if obj.fly:
                self.firefly(lx + obj.length / 2.0, y + CELL / 2.0 - 12, obj.fly, obj.uid, lights, emits)

    def draw_train(self, sc, lane, y, t, lights, emits):
        rail = lane.kind == "rail"
        sx = W - 30
        warn = lane.state != "wait"
        # signal post
        pygame.draw.rect(sc, (50, 54, 68), (sx, int(y) - 22, 6, 36))
        pygame.draw.rect(sc, (30, 30, 40), (sx - 9, int(y) - 34, 24, 14), border_radius=6)
        blink = int(t * 6) % 2
        for i, lx in enumerate((sx - 3, sx + 9)):
            lit = warn and i == blink
            pygame.draw.circle(sc, (255, 60, 60) if lit else (90, 30, 30), (lx, int(y) - 27), 5)
        if warn:
            lights.append(("red", sx + 3, int(y) - 27))
            emits.append(("redbulb", sx - 3 if blink == 0 else sx + 9, int(y) - 27))
        if lane.state != "run":
            return
        tr = self.trains
        step = TRAIN_CAR if rail else TRAM_CAR
        top = y + (CELL - (TRAIN_H if rail else TRAM_H)) / 2.0
        side = 0 if lane.dir > 0 else 1
        for k, car in enumerate(lane.cars):
            x = lane.tx + k * step
            if x > W + 20 or x + step < -20:
                continue
            if rail:
                if car == "front":
                    pair = tr["train_front"]
                elif car == "freight":
                    pair = tr["freight"][(lane.row + k) % len(tr["freight"])]
                else:
                    pair = tr["train_mid"]
            else:
                pair = tr["tram_front"] if car == "front" else tr["tram_mid"]
            self.put(pair[side], x, top, lights, emits)
            if car != "freight":
                lights.append(("train", x + step / 2.0, top + 30))
            if not rail and car == "front" and int(t * 9 + k) % 5 == 0:
                sxp = x + step / 2.0 + self.rng.uniform(-10, 10)
                lights.append(("spark", sxp, top + 6))
                emits.append(("e_spark", sxp, top + 6))

    # ------------------------------------------------------------------
    # the fox
    # ------------------------------------------------------------------
    def draw_fox(self, x, vr, f, lights, emits):
        y = self.row_y(vr)
        ground = y + CELL - 8
        if self.fling:
            fl = self.fling
            img = self.fox_frames[("down", 1, 0)]
            img = pygame.transform.rotozoom(img, fl[4], 1.0)
            self.scene.blit(img, img.get_rect(center=(int(fl[0]), int(fl[1]))))
            lights.append(("fox", fl[0], fl[1]))
            for i in range(3):
                a = self.t * 9 + i * 2.1
                emits.append(("e_star", fl[0] + math.cos(a) * 22, fl[1] - 26 + math.sin(a) * 8))
            return
        lights.append(("fox", x, y + CELL / 2))
        if self.dying in ("water", "sink"):
            return
        if self.dying == "swept":
            x = self.px
        if self.dying == "car":
            img = self.pancake
            self.scene.blit(img, (int(x - img.get_width() / 2), int(ground - img.get_height() + 4)))
            for i in range(3):
                a = self.t * 7 + i * 2.1
                emits.append(("e_star", x + math.cos(a) * 20, ground - 24 + math.sin(a) * 7))
            return
        lift = math.sin(math.pi * f) * 18 if self.hop else 0.0
        sw = 1.0 - 0.3 * (lift / 18.0)
        sh = self.fox_shadow
        if sw < 0.99:
            sh = pygame.transform.smoothscale(sh, (max(1, int(sh.get_width() * sw)), max(1, int(sh.get_height() * sw))))
        self.scene.blit(sh, (int(x - sh.get_width() / 2), int(ground - sh.get_height() / 2)))
        blink = 1 if (self.idle_t > self.blink_at - 0.12 and not self.hop) else 0
        if self.hop:
            tail = 0
        elif self.idle_t > 0.4:
            tail = int(round(math.sin(self.t * 2.4)))
        else:
            tail = 0
        img = self.fox_frames.get((self.facing, blink, tail)) or self.fox_frames[(self.facing, 0, 0)]
        sx, sy = 1.0, 1.0
        if self.hop:
            s = math.sin(math.pi * f)
            sx, sy = 1 - 0.1 * s, 1 + 0.16 * s
        elif self.land_t < 0.12:
            k = 1 - self.land_t / 0.12
            sx, sy = 1 + 0.14 * k, 1 - 0.14 * k
        elif self.idle_t > 0.3:
            br = math.sin(self.t * 3.2) * 0.02          # breathing
            sx, sy = 1 - br * 0.5, 1 + br
        if self.dying == "dark":
            img = img.copy()
            k = clamp(self.die_t / 0.9, 0, 1)
            v = int(255 * (1 - 0.85 * k))
            img.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        if abs(sx - 1) > 0.005 or abs(sy - 1) > 0.005:
            img = pygame.transform.smoothscale(img, (int(img.get_width() * sx), int(img.get_height() * sy)))
        self.scene.blit(img, (int(x - img.get_width() / 2), int(ground + 4 - img.get_height() - lift)))

    # ------------------------------------------------------------------
    # light on water, weather, the dark
    # ------------------------------------------------------------------
    def draw_glints(self, sc, lo, hi, t):
        add = pygame.BLEND_RGB_ADD
        for r in range(hi, lo - 1, -1):
            lane = self.lane(r)
            if lane.kind == "water":
                y = self.row_y(r)
                for i in range(3):
                    gx = (i * 181 + r * 71 + lane.shift * 0.55 + t * 12) % (W + 60) - 30
                    if math.sin(t * 3 + i + r) > 0.3:
                        sc.fill((50, 70, 95), (int(gx), int(y + 14 + i * 14), 18, 2), special_flags=add)

    def draw_weather(self, sc, t):
        add = pygame.BLEND_RGB_ADD
        k = self.weather["fireflies"]
        if k > 0.05:
            n = int(len(self.fireflies) * k)
            img, cx, cy = self.glows["e_fly"]
            for i, fl in enumerate(self.fireflies[:n]):
                x = (fl[0] + math.sin(t * 0.6 + i) * 30) % W
                y = (fl[1] + self.scroll * 0.6 + math.cos(t * 0.4 + i * 2) * 20) % H
                if math.sin(t * 2.2 + fl[2] * 3) > -0.2:
                    sc.blit(img, (int(x) - cx, int(y) - cy), special_flags=add)
        k = self.weather["rain"]
        if k > 0.02:
            n = int(len(self.rain) * k)
            c = (int(70 * k) + 20, int(90 * k) + 20, int(130 * k) + 30)
            for dr in self.rain[:n]:
                x, y, sp, ln = dr
                pygame.draw.line(sc, c, (int(x), int(y)), (int(x + ln * 0.12), int(y - ln)), 1)
                if y > H - 30 - (int(x * 7) % 400):
                    pass
            for i in range(int(10 * k)):
                px = (i * 137 + int(t * 60) * 53) % W
                py = (i * 251 + int(t * 60) * 97) % H
                pygame.draw.ellipse(sc, (40, 50, 70), (px - 5, py - 2, 10, 4), 1)
        k = self.weather["fog"]
        if k > 0.02:
            fog = self.fx["fog"]
            for j, (spd, yy) in enumerate(((22, 0.18), (-14, 0.52), (30, 0.82))):
                ox = (t * spd + j * 300) % (W * 2)
                y = int(yy * H + math.sin(t * 0.3 + j) * 30)
                fog.set_alpha(int(150 * k))
                sc.blit(fog, (int(-ox), y - 75))
                sc.blit(fog, (int(-ox + W * 2), y - 75))
            fog.set_alpha(255)

    def draw_dark(self, sc, t):
        if not self.started and not self.dying:
            return
        lvl = self.dark_level
        k_in = clamp((self.t - self.start_t) / 1.5, 0, 1)
        band = int((80 + 400 * min(1.0, lvl) + 300 * max(0.0, lvl - 1.0)) * k_in)
        if band <= 0:
            return
        img = self.fx["dark"]
        top = H - band
        y0 = top - 120
        sc.blit(img, (0, y0))
        if y0 + img.get_height() < H:
            sc.fill((3, 3, 12), (0, y0 + img.get_height(), W, H))
        blob = self.fx["blob"]
        for i in range(7):
            bx = i * 90 - 40 + math.sin(t * 0.7 + i * 1.9) * 24
            by = top + 40 + math.sin(t * 1.1 + i * 2.7) * 16 - 30 * lvl
            sc.blit(blob, (int(bx), int(by)))
        if lvl > 0.6 and not self.dying:
            d = self.fx["danger"]
            d.set_alpha(int(255 * clamp((lvl - 0.6) / 0.4, 0, 1) * (0.55 + 0.45 * math.sin(t * 9))))
            sc.blit(d, (0, H - 260))
        n = int(len(self.eyes) * clamp((lvl - 0.25) / 0.6, 0, 1)) if not self.dying else len(self.eyes)
        img, cx, cy = self.glows["e_eye"]
        for i, (ex, depth, ph) in enumerate(self.eyes[:n]):
            if math.sin(t * 0.9 + ph * 3) > 0.92:      # blink
                continue
            ey = top + 60 + depth * min(band, 300)
            if ey > H - 10:
                continue
            for dx in (-7, 7):
                sc.blit(img, (int(ex + dx + math.sin(t + ph) * 6) - cx, int(ey) - cy), special_flags=pygame.BLEND_RGB_ADD)

    def draw_best_line(self, sc):
        br = MEMORY["best_row"]
        if br < 10 or self.best_row >= br:
            return
        y = int(self.row_y(br + 1)) + 1
        if y < 0 or y > H:
            return
        for x in range(0, W, 24):
            sc.fill((120, 100, 40), (x, y, 14, 2), special_flags=pygame.BLEND_RGB_ADD)
        tag = self.text("BEST", "f_tiny", (255, 214, 110))
        sc.blit(tag, (8, y - tag.get_height() - 2))

    # ------------------------------------------------------------------
    # score, banner, title, game over word
    # ------------------------------------------------------------------
    def draw_hud(self, sc):
        if self.score_for != self.score:
            self.score_for = self.score
            self.score_img = self.text(str(self.score), "f_big", (255, 255, 255))
        if self.started or self.score:
            img = self.score_img
            s = 1 + 1.6 * self.score_pop
            if s > 1.01:
                img = pygame.transform.smoothscale(img, (int(img.get_width() * s), int(img.get_height() * s)))
            sc.blit(img, img.get_rect(center=(W // 2, 62)))
            lab = self.text(SCORE_NAME, "f_tiny", (255, 190, 110))
            sc.blit(lab, lab.get_rect(center=(W // 2, 112)))
            if MEMORY["best_points"] > 0:
                b = self.text("BEST %d" % max(MEMORY["best_points"], self.score), "f_tiny", (190, 190, 220))
                sc.blit(b, b.get_rect(topright=(W - 12, 12)))

        if self.banner:
            d = nh_world.DISTRICTS[self.banner[0]]
            age = self.banner[2]
            a = clamp(age / 0.25, 0, 1) * clamp((2.6 - age) / 0.3, 0, 1)
            name = self.text(d["name"], "f_med", d.get("accent", (255, 200, 120)))
            s = 0.92 + 0.08 * ease_out(age / 0.25)
            img = pygame.transform.smoothscale(name, (int(name.get_width() * s), int(name.get_height() * s)))
            img.set_alpha(int(255 * a))
            cy = 176
            sc.blit(img, img.get_rect(center=(W // 2, cy)))
            w = int((img.get_width() + 40) * ease_out(age / 0.35))
            line = pygame.Surface((max(1, w), 2))
            line.fill(d.get("accent", (255, 200, 120)))
            line.set_alpha(int(200 * a))
            sc.blit(line, (W // 2 - w // 2, cy + 28))
            if self.banner[1] > 0:
                lap = self.text("NIGHT %d" % (self.banner[1] + 1), "f_tiny", (210, 210, 230))
                lap.set_alpha(int(255 * a))
                sc.blit(lap, lap.get_rect(center=(W // 2, cy + 46)))
                lap.set_alpha(255)

        fade = 1.0 if not self.started else clamp(1 - (self.t - self.start_t) / 0.35, 0, 1)
        if fade > 0:
            t = self.t
            scrim = self.fx.get("scrim")
            if scrim is None:
                scrim = pygame.Surface((W, 420), pygame.SRCALPHA)
                for i in range(60):             # outside in: each smaller ellipse a bit darker
                    f = i / 59.0
                    ew, eh = int(W * 1.3 * (1 - f) + 4), int(420 * (1 - f) + 4)
                    pygame.draw.ellipse(scrim, (4, 4, 16, int(150 * f ** 0.7)),
                                        pygame.Rect(W // 2 - ew // 2, 210 - eh // 2, ew, eh))
                self.fx["scrim"] = scrim
            scrim.set_alpha(int(255 * fade))
            sc.blit(scrim, (0, 160))
            title = self.fx["title"]
            title.set_alpha(int(255 * fade))
            sc.blit(title, title.get_rect(center=(W // 2, 250 + math.sin(t * 1.6) * 4)))
            title.set_alpha(255)
            for i, line in enumerate(("CROSS THE TOWN AT NIGHT.", "DON'T LET THE DARK CATCH YOU.")):
                img = self.text(line, "f_small", (230, 226, 250))
                img.set_alpha(int(255 * fade))
                sc.blit(img, img.get_rect(center=(W // 2, 330 + i * 30)))
                img.set_alpha(255)
            a = 0.5 + 0.5 * math.sin(t * 4)
            warm = self.text("PUSH UP TO HOP", "f_med", (255, 190, 100))
            white = self.text("PUSH UP TO HOP", "f_med", (255, 255, 255))
            warm.set_alpha(int(255 * fade))
            sc.blit(warm, warm.get_rect(center=(W // 2, 420)))
            warm.set_alpha(255)
            white.set_alpha(int(255 * fade * a))
            sc.blit(white, white.get_rect(center=(W // 2, 420)))
            white.set_alpha(255)
            tip = TIPS[(self.tip_i + int(t / 2.8)) % len(TIPS)]
            img = self.text(tip, "f_tiny", (205, 235, 195))
            img.set_alpha(int(220 * fade * clamp(math.sin((t % 2.8) / 2.8 * math.pi) * 3, 0, 1)))
            sc.blit(img, img.get_rect(center=(W // 2, 470)))
            img.set_alpha(255)
            if MEMORY["best_points"] > 0:
                b = self.text("BEST %d" % MEMORY["best_points"], "f_small", (255, 214, 110))
                b.set_alpha(int(255 * fade))
                sc.blit(b, b.get_rect(center=(W // 2, 120)))
                b.set_alpha(255)

        if self.dying and self.hitstop <= 0:
            word = WORDS.get(self.dying, "OH NO!")
            img = self.text(word, "f_big", (255, 230, 120), (30, 8, 20))
            pop = min(1.0, self.die_t / 0.18)
            scale = 0.4 + 0.75 * pop - 0.15 * max(0.0, pop - 0.8) * 5
            if abs(scale - 1.0) > 0.02:
                img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * scale)),
                                                         max(1, int(img.get_height() * scale))))
            sc.blit(img, img.get_rect(center=(W // 2, H // 2 - 120)))

