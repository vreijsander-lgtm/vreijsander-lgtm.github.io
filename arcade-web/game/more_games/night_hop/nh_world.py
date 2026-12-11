"""Night Hop: the world. Districts, lanes, traffic, water, trains and trams.

Pure logic, nothing is drawn here. The game asks World.lane(r) for any row
and World.update(dt, lo, hi) moves everything in the visible rows.

Fairness rules this file keeps:
  - vehicles in one lane move together, gaps between them are always wide
    enough for a fox (and wider on faster lanes), also across the wrap point
  - every water lane has floaters with gaps of at most 2 cells, consecutive
    water lanes flow opposite ways, lily pads never all sink at once
  - through every stretch of safe rows (also house rows and containers)
    there is always a way up
"""
import random

from nh_const import W, CELL, COLS, VEH_SIZE, TRAIN_CAR, TRAM_CAR

DISTRICTS = [
    {"key": "park", "name": "THE PARK", "rows": 28, "safe": "grass", "road": "asphalt",
     "water": "creek", "weather": "fireflies", "ambient": (60, 72, 128), "accent": (255, 170, 70)},
    {"key": "town", "name": "OLD TOWN", "rows": 32, "safe": "brick", "road": "cobble",
     "water": "canal", "weather": None, "ambient": (64, 58, 112), "accent": (255, 196, 80)},
    {"key": "yard", "name": "RAIL YARD", "rows": 30, "safe": "gravel", "road": "asphalt",
     "water": None, "weather": None, "ambient": (64, 70, 104), "accent": (240, 64, 56)},
    {"key": "city", "name": "DOWNTOWN", "rows": 36, "safe": "plaza", "road": "asphalt",
     "water": None, "weather": "rain", "ambient": (80, 60, 122), "accent": (255, 80, 180)},
    {"key": "docks", "name": "THE DOCKS", "rows": 34, "safe": "quay", "road": "asphalt",
     "water": "harbour", "weather": "fog", "ambient": (52, 76, 112), "accent": (70, 210, 160)},
]
LAP_ROWS = sum(d["rows"] for d in DISTRICTS)          # 160 rows per lap

TRAIN_SPEED, TRAIN_WARN = 1250.0, 1.15
TRAM_SPEED, TRAM_WARN = 520.0, 1.4
PAD_DIP, PAD_UNDER, PAD_RISE = 0.6, 1.0, 0.25          # seconds
MAX_FLOAT_GAP = 2 * CELL                               # open water between floaters
FOX_GAP = 110                                          # smallest gap a fox can use

# which blocks each district is made of (kind, weight)
BLOCKS = {
    "park": [("road", 30), ("bike", 13), ("water", 29), ("safe", 28)],
    "town": [("road", 28), ("bike", 12), ("water", 22), ("houses", 18), ("safe", 20)],
    "yard": [("rail", 40), ("road", 28), ("safe", 32)],
    "city": [("avenue", 38), ("tram", 16), ("bike", 12), ("safe", 34)],
    "docks": [("water", 34), ("road", 28), ("rail", 10), ("safe", 28)],
}
# vehicles on the roads (kind, weight)
TRAFFIC = {
    "park": [("car", 5), ("van", 2), ("scooter", 2)],
    "town": [("car", 4), ("taxi", 2), ("scooter", 2), ("van", 2)],
    "yard": [("forklift", 3), ("van", 2), ("truck", 3)],
    "city": [("car", 5), ("taxi", 3), ("bus", 1.5), ("police", 0.7), ("van", 2), ("scooter", 1.5)],
    "docks": [("truck", 4), ("forklift", 2.5), ("van", 2)],
}
# blockers on safe rows (name, weight) and the light of the district
ITEMS = {
    "park": [("tree", 4), ("bush", 3), ("rock", 1.5), ("flowers", 1.5), ("bench", 1)],
    "town": [("bikes", 2), ("planter", 2), ("bin", 1.5), ("bollard", 2)],
    "yard": [("crate", 3), ("barrel", 2), ("relay", 1.5)],
    "city": [("hydrant", 1.5), ("bin", 1.5), ("kiosk", 1), ("citytree", 2.5)],
    "docks": [("bollard", 2), ("crates", 2.5), ("barrel", 2)],
}
LIGHT = {"park": "lamp", "town": "lamp", "yard": "flood", "city": "lamp", "docks": "flood"}
# items lean to the sides of a row (trees along the edge of a path look better)
EDGE_W = [3.0, 2.2, 1.6, 1.1, 1.0, 1.1, 1.6, 2.2, 3.0]


def district_at(r):
    """(district index, lap, row offset inside the district) for row r."""
    lap, off = divmod(max(0, r), LAP_ROWS)
    for i, d in enumerate(DISTRICTS):
        if off < d["rows"]:
            return i, lap, off
        off -= d["rows"]
    return len(DISTRICTS) - 1, lap, 0


def diff_at(r):
    lap = max(0, r) // LAP_ROWS
    return min(1.4, min(1.0, max(0, r) / 260.0) + 0.15 * lap)


class Obj:
    """One moving thing in a road or water lane."""

    def __init__(self, base, length, kind, n=0, var=0, phase=0.0, fly=None, uid=0):
        self.base = base            # offset inside the lane period at shift 0
        self.length = length        # body length in px
        self.kind = kind
        self.n = n                  # floaters: cells; vehicles: 0
        self.var = var
        self.phase = phase          # pads: sink cycle phase 0..1
        self.fly = fly              # None, "fly" or "gold"
        self.uid = uid


class Lane:
    """One row of the world."""

    def __init__(self, kind, style, row, dist, lap):
        self.kind = kind            # safe road water rail tram
        self.style = style          # ground tile key
        self.row, self.dist, self.lap = row, dist, lap
        self.first = False          # first row of a district: show the banner
        self.block = kind           # what the planner called it (houses, avenue, bike, ...)
        self.tile = 0
        self.d = 0.0                # difficulty when made
        self.items = {}             # safe: col -> item name ("big" under big items)
        self.ivar = {}
        self.big = []               # [(start col, span, "house"|"container", var)]
        self.flies = {}             # safe: col -> "fly" | "gold"
        self.objs = []
        self.dir = 1
        self.speed = 0.0
        self.period = float(W)
        self.shift = 0.0
        self.min_gap = 0.0          # road: smallest gap between vehicle groups
        self.fast = False           # an avenue's fast lane
        self.pad_cycle = 5.0        # water: seconds of one lily pad cycle
        # rail / tram
        self.state = "wait"
        self.timer = 0.0
        self.tx = 0.0
        self.cars = []
        self.cvar = []              # variant per car (freight looks)
        self.tlen = 0.0
        self.events = []

    def spans(self):
        """(obj, left x on screen) of every obj; wraps far off-screen."""
        p = self.period
        m = (p - W) / 2.0
        s = self.shift
        for o in self.objs:
            yield o, (o.base + s) % p - m

    def pad_level(self, obj, t):
        """0 up (safe), 1 dipping or rising (safe, a warning), 2 under (deadly)."""
        if obj.kind != "pad":
            return 0
        c = self.pad_cycle
        u = (t / c + obj.phase) % 1.0
        if u >= 1.0 - PAD_UNDER / c:
            return 2
        if u >= 1.0 - (PAD_UNDER + PAD_DIP) / c or u < PAD_RISE / c:
            return 1
        return 0

    # rail / tram -------------------------------------------------------
    def _make_train(self, rng):
        if self.kind == "tram":
            body = ["mid"] * (1 if rng.random() < 0.6 else 2)
            car = TRAM_CAR
        else:
            if rng.random() < 0.5:
                body = ["mid"] * rng.randint(2, 4)
            else:
                body = ["freight"] * rng.randint(3, 6)
            car = TRAIN_CAR
        self.cars = body + ["front"] if self.dir > 0 else ["front"] + body
        self.cvar = [rng.randrange(16) for _ in self.cars]
        self.tlen = float(len(self.cars) * car)

    def _wait_time(self, rng):
        if self.kind == "tram":
            return max(1.0, rng.uniform(2.2, 5.0) - self.d * 1.0)
        return max(1.0, rng.uniform(2.4, 6.0) - self.d * 1.2)

    def update(self, dt, rng):
        if self.kind in ("road", "water"):
            self.shift = (self.shift + self.dir * self.speed * dt) % self.period
            return
        if self.kind not in ("rail", "tram"):
            return
        tram = self.kind == "tram"
        self.timer -= dt
        if self.state == "wait":
            if self.timer <= 0:
                self.state = "warn"
                self.timer = TRAM_WARN if tram else TRAIN_WARN
                if not tram:
                    self.dir = rng.choice((-1, 1))
                self._make_train(rng)
                self.events.append("warn")
        elif self.state == "warn":
            if self.timer <= 0:
                self.state = "run"
                self.tx = -self.tlen - 160.0 if self.dir > 0 else W + 160.0
                self.events.append("run")
        else:
            self.tx += self.dir * (TRAM_SPEED if tram else TRAIN_SPEED) * dt
            if (self.dir > 0 and self.tx > W + 160) or (self.dir < 0 and self.tx + self.tlen < -160):
                self.state = "wait"
                self.timer = self._wait_time(rng)


def _wchoice(rng, pairs):
    return rng.choices([p[0] for p in pairs], [p[1] for p in pairs])[0]


def _partition(rng, n):
    """n cells split into house widths of 2 and 3 (n != 1)."""
    out = []
    while n > 0:
        opts = [s for s in (2, 3) if n - s == 0 or n - s >= 2]
        s = rng.choice(opts)
        out.append(s)
        n -= s
    return out


def _runs(free):
    """Runs of consecutive free columns: lists of cols."""
    runs, cur = [], []
    for c in range(COLS):
        if free[c]:
            cur.append(c)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def _reach(lane, entry):
    """Columns of this safe lane the fox can reach coming up from the entry columns."""
    free = [c not in lane.items for c in range(COLS)]
    out = set()
    for run in _runs(free):
        if any(c in entry for c in run):
            out.update(run)
    return out


class World:
    def __init__(self, rng):
        self.rng = rng
        self.rt = random.Random(rng.random())     # runtime luck (trains), apart from layout
        self.t = 0.0
        self.lanes = {}
        self.next_row = 0
        self.plan = []
        self.last_block = "safe"
        self.reach = None           # reachable cols of the running safe stretch (None: after a hazard)
        self.uid = 0
        self.hazard_run = 0         # hazard rows since the last safe row

    # ------------------------------------------------------------------
    def diff(self, r):
        return diff_at(r)

    def lane(self, r):
        lane = self.lanes.get(r)
        if lane is None:
            if r < 0:
                lane = self._woods(r)
                self.lanes[r] = lane
            else:
                self._ensure(r)
                lane = self.lanes[r]
        return lane

    def free(self, r, col):
        lane = self.lane(r)
        if lane.kind != "safe":
            return True
        return col not in lane.items

    def update(self, dt, lo, hi):
        self.t += dt
        rt = self.rt
        for r in range(lo, hi + 1):
            self.lane(r).update(dt, rt)

    # ------------------------------------------------------------------
    def _uid(self):
        self.uid += 1
        return self.uid

    def _new(self, kind, style, r):
        dist, lap, off = district_at(r)
        lane = Lane(kind, style, r, dist, lap)
        lane.tile = self.rng.randrange(6)
        lane.d = diff_at(r)
        return lane

    def _woods(self, r):
        """Behind the start: dense park trees, a forest edge at -6..-1."""
        rng = self.rng
        lane = Lane("safe", "grass", r, 0, 0)
        lane.tile = rng.randrange(6)
        for c in range(COLS):
            lane.items[c] = "tree" if r < -6 or rng.random() < 0.7 else "bush"
            lane.ivar[c] = rng.randrange(16)
        if r == -1:
            c = rng.choice((1, 7))
            lane.items[c] = "lamp"
        return lane

    def _ensure(self, upto):
        while self.next_row <= upto:
            r = self.next_row
            if r < 4:
                lane = self._start_row(r)
            else:
                if not self.plan:
                    self._plan_block(r)
                lane = self._build(self.plan.pop(0), r)
            self.lanes[r] = lane
            self.next_row += 1

    def _start_row(self, r):
        rng = self.rng
        lane = self._new("safe", "grass", r)
        lane.first = r == 0
        for c in (0, COLS - 1):
            if rng.random() < 0.5:
                lane.items[c] = rng.choice(("tree", "tree", "bush", "rock"))
                lane.ivar[c] = rng.randrange(16)
        if r == 2:
            lane.items[1] = "lamp"
            lane.ivar[1] = 0
        self._settle_safe(lane, flies=False)
        return lane

    # ------------------------------------------------------------------
    # planning: which rows come next
    # ------------------------------------------------------------------
    def _plan_block(self, r):
        rng = self.rng
        dist, lap, off = district_at(r)
        D = DISTRICTS[dist]
        key = D["key"]
        left = D["rows"] - off
        d = diff_at(r)
        if off == 0:
            self.plan = [{"k": "safe", "first": True}]
            if rng.random() < 0.5 and left > 1:
                self.plan.append({"k": "safe"})
            self.last_block = "safe"
            return
        # no two equal blocks in a row; roads may follow roads, but only onto a short road
        def same(k):
            return k == self.last_block and (k != "road" or self.hazard_run >= 2)

        kind = _wchoice(rng, BLOCKS[key])
        tries = 0
        while same(kind) and tries < 6:
            kind = _wchoice(rng, BLOCKS[key])
            tries += 1
        if same(kind):
            kind = BLOCKS[key][0][0] if kind == "safe" else "safe"

        rows = []
        if kind == "road":
            hi = 1 if d < 0.08 else 2
            if key == "docks" and d > 0.6:
                hi = 3
            n = rng.randint(1, hi)
            dirs = [rng.choice((-1, 1)) for _ in range(n)]
            rows = [{"k": "road", "dir": dirs[i]} for i in range(n)]
        elif kind == "bike":
            rows = [{"k": "bike", "dir": rng.choice((-1, 1))}]
        elif kind == "water":
            if key == "park":
                n = rng.randint(1, 2 if d < 0.2 else 3)
            elif key == "town":
                n = rng.randint(1, 2)
            else:
                n = rng.randint(2, 3 if d < 0.5 else 4)
            rows = [{"k": "water"} for _ in range(n)]
        elif kind == "rail":
            n = 1 if key == "docks" else rng.randint(1, 2 if d < 0.3 else 3)
            rows = [{"k": "rail"} for _ in range(n)]
        elif kind == "avenue":
            n = rng.randint(2, min(5, 3 + int(d * 2.5)))
            a = rng.choice((-1, 1))
            if rng.random() < 0.65:          # two-way avenue: one side each way
                split = rng.randint(1, n - 1) if n > 1 else 1
                dirs = [a if i < split else -a for i in range(n)]
            else:
                dirs = [rng.choice((-1, 1)) for _ in range(n)]
            fast = rng.randrange(n) if rng.random() < 0.3 + d * 0.2 else -1
            rows = [{"k": "road", "dir": dirs[i], "avenue": True, "fast": i == fast} for i in range(n)]
        elif kind == "tram":
            rows = [{"k": "tram"}]
        elif kind == "houses":
            rows = [{"k": "houses"}] * (2 if rng.random() < 0.25 else 1)
        else:
            rows = [{"k": "safe"} for _ in range(rng.randint(1, 2))]

        rows = rows[:left]
        hazard = kind not in ("safe", "houses")
        if hazard:                  # never too many hazard rows without a breather
            room = 5 + int(d * 2) - self.hazard_run
            if room <= 0:
                kind, hazard = "safe", False
                rows = [{"k": "safe"}]
            else:
                rows = rows[:room]
        if hazard and len(rows) < left and rng.random() < 0.55:
            rows.append({"k": "safe"})
            self.last_block = "safe"
        else:
            self.last_block = kind
        self.plan = rows

    # ------------------------------------------------------------------
    # building lanes
    # ------------------------------------------------------------------
    def _build(self, spec, r):
        k = spec["k"]
        dist = district_at(r)[0]
        D = DISTRICTS[dist]
        key = D["key"]
        if k == "safe":
            lane = self._new("safe", D["safe"], r)
            lane.first = bool(spec.get("first"))
            self._fill_safe(lane, key, lane.first)
            return lane
        if k == "houses":
            lane = self._new("safe", D["safe"], r)
            lane.block = "houses"
            self._fill_houses(lane)
            return lane
        self.reach = None           # after a hazard every column is open again
        self.hazard_run += 1
        if k == "road":
            lane = self._new("road", D["road"], r)
            lane.block = "avenue" if spec.get("avenue") else "road"
            lane.dir = spec["dir"]
            lane.fast = bool(spec.get("fast"))
            self._fill_road(lane, key)
            return lane
        if k == "bike":
            lane = self._new("road", "bike", r)
            lane.block = "bike"
            lane.dir = spec["dir"]
            self._fill_bikes(lane)
            return lane
        if k == "water":
            lane = self._new("water", D["water"], r)
            prev = self.lanes.get(r - 1)
            if prev is not None and prev.kind == "water":
                lane.dir = -prev.dir
            else:
                lane.dir = self.rng.choice((-1, 1))
            self._fill_water(lane, key)
            return lane
        if k == "rail":
            lane = self._new("rail", "rail", r)
            lane.dir = self.rng.choice((-1, 1))
            lane.timer = self.rng.uniform(0.6, 3.5)
            lane._make_train(self.rng)
            return lane
        lane = self._new("tram", "tram", r)
        lane.dir = self.rng.choice((-1, 1))
        lane.timer = self.rng.uniform(0.6, 3.0)
        lane._make_train(self.rng)
        return lane

    # safe rows ---------------------------------------------------------
    def _fill_safe(self, lane, key, first):
        rng = self.rng
        d = lane.d
        if key == "docks" and not first and rng.random() < 0.35:
            span = rng.choice((2, 3))
            start = rng.randint(0, COLS - span)
            self._put_big(lane, start, span, "container")
        if first:
            n = rng.randint(0, 2)
        else:
            n = rng.randint(1, min(5, 3 + int(d * 2)))
        weights = list(EDGE_W)
        kiosk = False
        for _ in range(n):
            cols = [c for c in range(COLS) if c not in lane.items]
            if not cols:
                break
            c = rng.choices(cols, [weights[i] for i in cols])[0]
            name = _wchoice(rng, ITEMS[key])
            if name == "kiosk":
                if kiosk:
                    name = "citytree"
                kiosk = True
            lane.items[c] = name
            lane.ivar[c] = rng.randrange(16)
        if rng.random() < (0.6 if first else 0.4):
            cols = [c for c in range(COLS) if c not in lane.items]
            if cols:
                c = rng.choice(cols)
                lane.items[c] = LIGHT[key]
                lane.ivar[c] = rng.randrange(16)
        self._settle_safe(lane, flies=True)

    def _put_big(self, lane, start, span, name):
        lane.big.append((start, span, name, self.rng.randrange(16)))
        for c in range(start, start + span):
            lane.items[c] = "big"
            lane.ivar.pop(c, None)

    def _entry(self, lane):
        """Columns the fox can come up from. Straight off the water the edge
        columns don't count: a boat only passes there when it just came in."""
        entry = self.reach if self.reach is not None else set(range(COLS))
        below = self.lanes.get(lane.row - 1)
        if below is not None and below.kind == "water":
            inner = set(entry) & set(range(1, COLS - 1))
            if inner:
                return inner
        return entry

    def _fill_houses(self, lane):
        """A row of canal houses with one or two one-cell alleys between them."""
        rng = self.rng
        entry = self._entry(lane)
        layout = None
        for _ in range(30):
            a = 1 if rng.random() < 0.55 else 2
            spans = _partition(rng, COLS - a)
            slots = set(rng.sample(range(len(spans) + 1), a))
            seq = []
            for i in range(len(spans) + 1):
                if i in slots:
                    seq.append(0)
                if i < len(spans):
                    seq.append(spans[i])
            alleys, c = [], 0
            for s in seq:
                if s == 0:
                    alleys.append(c)
                    c += 1
                else:
                    c += s
            if any(x in entry for x in alleys):
                layout = seq
                break
        if layout is None:          # put the alley right where the fox can be
            c = rng.choice(sorted(entry))
            layout = []
            for i, part in enumerate((c, COLS - 1 - c)):
                if i:
                    layout.append(0)            # the alley at c
                if part == 1:
                    layout.append(0)            # a single cell left over: one more alley
                elif part > 1:
                    layout.extend(_partition(rng, part))
        col = 0
        for s in layout:
            if s == 0:
                col += 1
            else:
                self._put_big(lane, col, s, "house")
                col += s
        self._settle_safe(lane, flies=True)

    def _settle_safe(self, lane, flies):
        """Keep a way up through the safe stretch, then maybe a firefly."""
        rng = self.rng
        entry = self._entry(lane)
        reach = _reach(lane, entry)
        while not reach:
            c = rng.choice(sorted(entry))
            if lane.items.get(c) == "big":
                for b in list(lane.big):
                    if b[0] <= c < b[0] + b[1]:
                        lane.big.remove(b)
                        for x in range(b[0], b[0] + b[1]):
                            lane.items.pop(x, None)
            else:
                lane.items.pop(c, None)
                lane.ivar.pop(c, None)
            reach = _reach(lane, entry)
        self.reach = reach
        self.hazard_run = 0
        if flies and lane.row >= 4:
            key = DISTRICTS[lane.dist]["key"]
            if rng.random() < (0.45 if key == "park" else 0.30):
                c = rng.choice(sorted(reach))
                lane.flies[c] = "gold" if rng.random() < 0.1 else "fly"

    # roads -------------------------------------------------------------
    def _fill_road(self, lane, key):
        rng = self.rng
        d = lane.d
        mix = TRAFFIC["city" if lane.block == "avenue" else key]
        if key == "yard":
            speed = rng.uniform(45, 80) + d * 90
        else:
            speed = rng.uniform(55, 95) + d * 110
        if lane.fast:
            speed *= 1.55
        lane.speed = speed
        lane.min_gap = FOX_GAP + speed * 0.35
        spread = max(70.0, 240.0 - 120.0 * min(1.0, d))
        if lane.fast:
            spread += 120
        maxlen = max(VEH_SIZE[k][0] for k, _w in mix)

        def group():
            k = _wchoice(rng, mix)
            return [(k, VEH_SIZE[k][0], 0)]

        def gap():
            g = lane.min_gap + rng.uniform(0, spread)
            if rng.random() < 0.15:
                g += rng.uniform(60, 200)       # now and then a calm stretch
            return g

        self._fill(lane, group, gap, maxlen + 240, 0)

    def _fill_bikes(self, lane):
        """Dutch bike path: little groups of fast bikes."""
        rng = self.rng
        d = lane.d
        lane.speed = rng.uniform(100, 140) + d * 40
        lane.min_gap = FOX_GAP + lane.speed * 0.35
        blen = VEH_SIZE["bike"][0]

        def group():
            n = rng.choice((1, 2, 2, 3, 3, 4))
            return [("bike", blen, 0)] * n

        def gap():
            return lane.min_gap + rng.uniform(40, 260 - 100 * min(1.0, d))

        self._fill(lane, group, gap, blen + 80, (8, 16))

    def _fill(self, lane, group, gap, margin, inner):
        """Lay groups along the lane, then close the loop with a normal gap."""
        rng = self.rng
        x = 0.0
        min_period = W + 2 * margin
        while True:
            parts = group()
            for i, part in enumerate(parts):
                if i:
                    x += rng.uniform(*inner)
                k, length, n = part
                lane.objs.append(Obj(x, length, k, n, rng.randrange(16), uid=self._uid()))
                x += length
            x += gap()
            if x >= min_period:
                break
        lane.period = x
        lane.shift = rng.uniform(0, x)

    # water -------------------------------------------------------------
    def _fill_water(self, lane, key):
        rng = self.rng
        d = lane.d
        top = min(float(MAX_FLOAT_GAP), 85 + d * 35)

        def gap():
            return rng.uniform(45, top)

        if key == "park":
            lane.speed = rng.uniform(40, 70) + d * 40
            lane.pad_cycle = max(3.8, rng.uniform(4.0, 6.0) - d * 0.5)
            sizes = (2, 3, 3, 4) if d < 0.5 else (2, 2, 3, 3, 4)
            pads = rng.random() < 0.45
            last = ["log"]

            def group():
                # lily pads in groups of 1-3, never two groups next to each other
                if pads and last[0] != "pad" and rng.random() < 0.45:
                    last[0] = "pad"
                    return [("pad", CELL - 6, 1)] * rng.randint(1, 3)
                last[0] = "log"
                n = rng.choice(sizes)
                return [("log", n * CELL - 6, n)]

            for attempt in range(12):
                lane.objs = []
                last[0] = "log"
                pads = pads and attempt < 11
                self._fill(lane, group, gap, 4 * CELL + 100, (6, 6))
                both_ends = lane.objs[0].kind == "pad" and lane.objs[-1].kind == "pad"
                if not pads or (len(self._pad_groups(lane)) >= 2 and not both_ends):
                    break
            groups = self._pad_groups(lane)
            if groups:
                order = list(range(len(groups)))
                rng.shuffle(order)
                for i, g in enumerate(groups):
                    ph = (order[i] / float(len(groups)) + rng.uniform(-0.04, 0.04)) % 1.0
                    for o in g:
                        o.phase = ph
        elif key == "town":
            lane.speed = rng.uniform(40, 68) + d * 40

            def group():
                n = rng.choice((2, 2, 3))
                return [("boat", n * CELL - 6, n)]

            self._fill(lane, group, gap, 3 * CELL + 100, (6, 6))
        else:
            if rng.random() < 0.55:
                lane.speed = rng.uniform(26, 44) + d * 30
                lane.block = "barges"

                def group():
                    if rng.random() < 0.3:
                        return [("crate", CELL - 6, 1)] * rng.randint(1, 2)
                    n = rng.choice((4, 4, 5))
                    return [("barge", n * CELL - 6, n)]
            else:
                lane.speed = rng.uniform(48, 75) + d * 40
                lane.block = "crates"

                def group():
                    return [("crate", CELL - 6, 1)] * rng.randint(1, 3)

            self._fill(lane, group, gap, 5 * CELL + 100, (8, 20))

        chance = 0.32 if key == "park" else 0.20
        if rng.random() < chance:
            riders = [o for o in lane.objs if o.kind != "pad"]
            if riders:
                o = rng.choice(riders)
                o.fly = "gold" if rng.random() < 0.1 else "fly"

    def _pad_groups(self, lane):
        groups, cur = [], []
        for o in lane.objs:
            if o.kind == "pad":
                if cur and o.base - (cur[-1].base + cur[-1].length) > 7:
                    groups.append(cur)
                    cur = []
                cur.append(o)
            elif cur:
                groups.append(cur)
                cur = []
        if cur:
            groups.append(cur)
        return groups
