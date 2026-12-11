"""Night Hop: all sounds are made in code (no files) when the first round starts.

sounds() -> object with .ok, .play(name, vol=1.0, step=0), .stop(name).
Everything is soft and short; the made sounds are kept in CACHE.
"""
import math
import random
from array import array

import pygame

from nh_const import CACHE

VOLUME = 0.8        # master volume (0..1), the game owner may change it
ENABLED = True      # False = silence

NAMES = ("hop", "land", "fly", "gold", "close", "horn", "bell", "tram", "train",
         "splash", "crash", "whoosh", "dark", "district", "start", "heart", "sink")
PENTA = (0, 2, 4, 7, 9, 12, 14, 16)     # semitones of the combo scale
TAU = math.pi * 2


def _hz(base, semi):
    return base * 2 ** (semi / 12.0)


class _Gen:
    """Makes mono float sounds at sample rate sr."""

    def __init__(self, sr):
        self.sr = sr
        self.rnd = random.Random(7)

    def buf(self, dur):
        return [0.0] * int(self.sr * dur)

    def add(self, dst, src, start=0.0, gain=1.0):
        i0 = int(start * self.sr)
        n = min(len(src), len(dst) - i0)
        for i in range(n):
            dst[i0 + i] += src[i] * gain

    def tone(self, f, dur, decay=20.0, harm=((1, 1.0),), f_end=None, attack=0.004):
        """Sine (plus overtones) with an exponential fade; pitch may glide to f_end."""
        sr = self.sr
        n = int(dur * sr)
        out = [0.0] * n
        ph = 0.0
        sin = math.sin
        for i in range(n):
            t = i / sr
            fr = f if f_end is None else f + (f_end - f) * (i / n)
            ph += TAU * fr / sr
            v = 0.0
            for h, a in harm:
                v += a * sin(ph * h)
            env = math.exp(-decay * t) * (min(1.0, t / attack) if attack else 1.0)
            out[i] = v * env
        return out

    def noise(self, dur, c0, c1, env, band=False):
        """Filtered noise: lowpass coefficient glides c0 -> c1 (0..1), env(x) shapes 0..1."""
        n = int(dur * self.sr)
        out = [0.0] * n
        y = y2 = 0.0
        r = self.rnd.random
        for i in range(n):
            x = i / n
            c = c0 + (c1 - c0) * x
            y += c * ((r() * 2 - 1) - y)
            if band:
                y2 += c * 0.15 * (y - y2)
                v = y - y2
            else:
                v = y
            out[i] = v * env(x)
        return out


def _make(g):
    sr = g.sr
    S = {}
    exp = math.exp

    # hop: three small plucks
    hops = []
    for semi in (0, 2, 4):
        f = _hz(520, semi)
        hops.append(g.tone(f, 0.06, 45, ((1, 1.0), (2, 0.25)), f_end=f * 1.12))
    S["hop"] = hops

    # land: soft thud
    b = g.noise(0.05, 0.12, 0.05, lambda x: (1 - x) ** 2)
    g.add(b, g.tone(95, 0.05, 40, f_end=60), 0, 1.5)
    S["land"] = [b]

    # fly: glassy chime, rising pentatonic
    fl = []
    for k in range(8):
        f = _hz(660, PENTA[k])
        b = g.tone(f, 0.28, 11, ((1, 1.0), (3, 0.18), (5.4, 0.08)))
        g.add(b, g.tone(f * 2, 0.15, 25), 0.0, 0.25)
        fl.append(b)
    S["fly"] = fl

    # gold: bright two-note sparkle arpeggio
    b = g.buf(0.36)
    for j, semi in enumerate((12, 19, 24, 28)):
        g.add(b, g.tone(_hz(660, semi), 0.2, 14, ((1, 1.0), (3, 0.15), (2, 0.2))), j * 0.07, 0.7)
    S["gold"] = [b]

    # close: airy whoosh
    S["close"] = [g.noise(0.25, 0.08, 0.5, lambda x: math.sin(math.pi * x) ** 1.5, True)]

    # horn: two-tone meep
    b = g.buf(0.25)
    sq = ((1, 1.0), (3, 0.2), (5, 0.08))
    g.add(b, g.tone(392, 0.22, 7, sq, attack=0.01), 0, 0.6)
    g.add(b, g.tone(494, 0.22, 7, sq, attack=0.01), 0, 0.6)
    S["horn"] = [b]

    # bell and tram bell
    bellh = ((1, 1.0), (2.76, 0.5), (5.4, 0.25), (8.9, 0.1))
    S["bell"] = [g.tone(880, 0.35, 9, bellh)]
    b = g.buf(0.5)
    g.add(b, g.tone(1175, 0.25, 11, bellh), 0.0)
    g.add(b, g.tone(1175, 0.25, 11, bellh), 0.2)
    S["tram"] = [b]

    # train: distant horn chord, slow swell
    b = g.buf(0.8)
    hh = ((1, 1.0), (2, 0.3), (3, 0.15))
    for f in (196, 247, 294):
        t = g.tone(f, 0.8, 0, hh, attack=0.0)
        for i in range(len(t)):
            x = i / len(t)
            t[i] *= min(1.0, x * 6) * (1 - x) ** 0.7
        g.add(b, t, 0, 0.5)
    S["train"] = [b]

    # splash: noise with falling filter + bubbles
    b = g.noise(0.6, 0.6, 0.04, lambda x: exp(-5 * x) * min(1.0, x * 40))
    for st, f in ((0.12, 500), (0.24, 640), (0.36, 420)):
        g.add(b, g.tone(f, 0.08, 30, f_end=f * 1.6), st, 0.35)
    S["splash"] = [b]

    # crash: low drop + noise
    b = g.tone(150, 0.4, 9, f_end=45)
    g.add(b, g.noise(0.12, 0.3, 0.05, lambda x: (1 - x) ** 2), 0, 0.9)
    S["crash"] = [b]

    # whoosh: long airy swell
    S["whoosh"] = [g.noise(0.7, 0.03, 0.3, lambda x: math.sin(math.pi * x) ** 2, True)]

    # dark: low ominous swell
    b = g.buf(1.2)
    n = len(b)
    for f, a in ((55, 1.0), (58.3, 0.8), (82, 0.3)):
        t = g.tone(f, 1.2, 0, attack=0.0)
        for i in range(n):
            t[i] *= math.sin(math.pi * i / n) ** 1.5
        g.add(b, t, 0, a * 0.7)
    g.add(b, g.noise(1.2, 0.02, 0.05, lambda x: math.sin(math.pi * x) ** 2), 0, 1.5)
    S["dark"] = [b]

    # district: rising 4-note arpeggio
    b = g.buf(0.7)
    for j, semi in enumerate((0, 4, 7, 12)):
        g.add(b, g.tone(_hz(523, semi), 0.3, 8, ((1, 1.0), (2, 0.25), (3, 0.08))), j * 0.12)
    S["district"] = [b]

    # start: let's go
    b = g.buf(0.25)
    g.add(b, g.tone(440, 0.12, 14, ((1, 1.0), (2, 0.2))), 0)
    g.add(b, g.tone(660, 0.14, 14, ((1, 1.0), (2, 0.2))), 0.09)
    S["start"] = [b]

    # heart: lub-dub
    b = g.buf(0.45)
    g.add(b, g.tone(70, 0.14, 22, f_end=48), 0.0, 1.0)
    g.add(b, g.tone(60, 0.14, 24, f_end=42), 0.19, 0.75)
    S["heart"] = [b]

    # sink: bloop
    S["sink"] = [g.tone(420, 0.25, 12, f_end=170)]
    return S


def _finish(buf, sr, channels, peak=0.42):
    """Fade in/out (4 ms), scale to peak, to signed 16 bit, interleaved."""
    n = len(buf)
    m = max(max(buf), -min(buf)) or 1.0
    k = peak / m * 32767.0
    fade = max(1, int(sr * 0.004))
    out = array("h", bytes(2 * n * channels))
    for i in range(n):
        f = 1.0
        if i < fade:
            f = i / fade
        elif i >= n - fade:
            f = (n - 1 - i) / fade
        v = int(buf[i] * k * f)
        for c in range(channels):
            out[i * channels + c] = v
    return out


def render(sr=22050, channels=2):
    """The raw int16 samples of every sound: name -> list of array('h'). (Also used by tests.)"""
    raw = _make(_Gen(sr))
    peaks = {"horn": 0.36, "train": 0.34, "heart": 0.4, "dark": 0.4, "land": 0.3,
             "close": 0.3, "whoosh": 0.32, "hop": 0.3, "bell": 0.38, "tram": 0.38}
    return {n: [_finish(b, sr, channels, peaks.get(n, 0.42)) for b in bufs] for n, bufs in raw.items()}


class _Sounds:
    def __init__(self):
        self.ok = False
        self.snd = {}
        self.rnd = random.Random()
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            info = pygame.mixer.get_init()
            if not info or info[1] != -16:
                return
            sr, _, ch = info
            try:
                pygame.mixer.set_num_channels(16)
            except Exception:
                pass
            for name, arrs in render(sr, ch).items():
                self.snd[name] = [pygame.mixer.Sound(buffer=a.tobytes()) for a in arrs]
            self.ok = True
        except Exception:
            self.ok = False
            self.snd = {}

    def play(self, name, vol=1.0, step=0):
        if not (self.ok and ENABLED):
            return
        try:
            lst = self.snd.get(name)
            if not lst:
                return
            if name == "fly":
                s = lst[max(0, min(len(lst) - 1, int(step)))]
            elif len(lst) > 1:
                s = self.rnd.choice(lst)
            else:
                s = lst[0]
            s.set_volume(max(0.0, min(1.0, vol * VOLUME)))
            s.play()
        except Exception:
            pass

    def stop(self, name):
        if not self.ok:
            return
        try:
            for s in self.snd.get(name, ()):
                s.stop()
        except Exception:
            pass


def sounds():
    s = CACHE.get("sounds")
    if s is None:
        s = CACHE["sounds"] = _Sounds()
    return s
