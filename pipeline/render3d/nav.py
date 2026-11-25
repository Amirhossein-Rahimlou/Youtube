"""Walkable routes for people in a reconstruction set (pure Python: used by scene.py in Blender and by gates.py).

Owner feedback 2026-11-25 on Minute Zero 001: people walked straight through desks and walls and slid along the
floor. Now every move between two keys is routed on a floor grid around walls (doors are gaps) and furniture, with
a body clearance, and the gates check the result:
  G13e  no person passes through a wall or a piece of furniture
  G13f  people move at human speed inside every 3D shot (no gliding, no teleporting)

Grid: 0.1 m cells per level. Obstacles: wall segments minus door openings, prop footprints (FOOT, rotated, scaled).
Props people use (chairs, stools, benches, beds) are not obstacles: a key may stand on them (sit, lie down).
"""
import heapq
import math

CELL = 0.1
CLEAR = 0.3          # body radius kept free around walls and furniture
MAX_SPEED = 7.0      # m/s, a sprint; faster than this inside a shot reads as a glitch (G13f)
WALKABLE = {"chair", "stool", "bench", "bed", "marker", "sign", "sensor", "camera", "painting", "frame"}
# Footprint (width x, depth y) in metres of each prop type before rotation and scale; p["w"]/p["d"] override.
FOOT = {"desk": (1.5, 0.75), "cabinet": (1.0, 0.45), "chest": (1.2, 0.6), "showcase": (1.2, 0.6), "flagcase": (1.0, 0.4),
        "workbench": (2.0, 0.8), "console": (1.6, 0.8), "monitor": (0.6, 0.3), "tape": (0.5, 0.4), "column": (0.5, 0.5),
        "car": (4.5, 1.8), "hatchback": (4.1, 1.75), "van": (5.0, 2.0), "tree": (0.6, 0.6), "fountain": (2.5, 2.5),
        "bucket": (0.4, 0.4), "crate": (1.0, 1.0), "rack": (2.0, 0.6), "pipe": (0.4, 0.4), "stairs": (1.2, 3.0),
        "engine": (12.0, 2.8), "tank": (3.0, 3.0), "separator": (1.5, 1.5), "drawworks": (3.0, 2.0), "rotary": (1.5, 1.5),
        "lifeboat": (9.0, 3.0), "locker": (0.6, 0.5), "table": (2.4, 0.9), "bunk": (2.0, 0.9), "crane": (4.0, 4.0),
        "legcol": (12.0, 12.0), "derrick": (12.0, 12.0), "bop": (6.0, 6.0)}


def secs(t):
    if isinstance(t, (int, float)):
        return float(t)
    p = [float(x) for x in str(t).split(":")]
    while len(p) < 3:
        p.append(0.0)
    return p[0] * 3600 + p[1] * 60 + p[2]


def wall_segments(level):
    if level.get("walls"):
        return [tuple(w[:4]) + ((w[4] if len(w) > 4 else 0.3),) for w in level["walls"]]
    seen, out = set(), []
    for r in level.get("rooms", []):
        if r.get("open"):
            continue
        pts = r["poly"]
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            k = tuple(sorted([(round(a[0], 2), round(a[1], 2)), (round(b[0], 2), round(b[1], 2))]))
            if k in seen:
                continue
            seen.add(k)
            out.append((a[0], a[1], b[0], b[1], r.get("wall", 0.35)))
    return out


def openings_on(seg, items):
    """Openings (doors/windows) that sit on this wall segment, as (start, end) distances along it."""
    x1, y1, x2, y2, t = seg
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-6:
        return L, []
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    out = []
    for o in items:
        px, py = o["at"]
        s = (px - x1) * ux + (py - y1) * uy
        d = abs((px - x1) * -uy + (py - y1) * ux)
        if -0.01 <= s <= L + 0.01 and d <= max(0.5, t):
            out.append((max(0, s - o["w"] / 2), min(L, s + o["w"] / 2), o))
    return L, sorted(out, key=lambda x: x[0])


def _solid_walls(level):
    """Wall pieces people cannot pass: each segment minus its door openings (windows stay solid)."""
    out = []
    for seg in wall_segments(level):
        x1, y1, x2, y2, t = seg
        L, ops = openings_on(seg, level.get("doors", []))
        ux, uy = ((x2 - x1) / L, (y2 - y1) / L) if L > 1e-6 else (0, 0)
        cur = 0.0
        for a, b, _ in ops:
            if a - cur > 0.02:
                out.append((x1 + ux * cur, y1 + uy * cur, x1 + ux * a, y1 + uy * a, t))
            cur = b
        if L - cur > 0.02:
            out.append((x1 + ux * cur, y1 + uy * cur, x2, y2, t))
    return out


def _boxes(setj, level_id):
    """Furniture footprints on a level as rotated rectangles (cx, cy, hw, hd, angle)."""
    out = []
    for p in setj.get("props", []):
        if p.get("level") != level_id or p.get("type") in WALKABLE or p.get("walkable"):
            continue
        w, d = FOOT.get(p.get("type"), (0.0, 0.0))
        w, d = p.get("w", w), p.get("d", d)
        if w <= 0 or d <= 0:
            continue
        s = p.get("scale", 1.0)
        out.append((p["at"][0], p["at"][1], w * s / 2, d * s / 2, math.radians(p.get("rot", 0))))
    return out


def _seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + u * dx), py - (y1 + u * dy))


def _box_dist(px, py, b):
    cx, cy, hw, hd, a = b
    c, s = math.cos(-a), math.sin(-a)
    lx, ly = (px - cx) * c - (py - cy) * s, (px - cx) * s + (py - cy) * c
    qx, qy = abs(lx) - hw, abs(ly) - hd
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0)


class Floor:
    """Occupancy grid of one level."""

    def __init__(self, setj, level):
        self.level = level
        self.walls = _solid_walls(level)
        self.boxes = _boxes(setj, level["id"])
        xs, ys = [], []
        for r in level.get("rooms", []):
            xs += [p[0] for p in r["poly"]]
            ys += [p[1] for p in r["poly"]]
        for w in self.walls:
            xs += [w[0], w[2]]
            ys += [w[1], w[3]]
        if not xs:
            xs, ys = [-50, 50], [-50, 50]
        self.x0, self.y0 = min(xs) - 2, min(ys) - 2
        self.nx = int((max(xs) + 2 - self.x0) / CELL) + 1
        self.ny = int((max(ys) + 2 - self.y0) / CELL) + 1
        self._free = {}

    def clearance(self, x, y):
        """Distance from (x, y) to the nearest wall face or furniture edge (negative inside furniture)."""
        d = 1e9
        for x1, y1, x2, y2, t in self.walls:
            d = min(d, _seg_dist(x, y, x1, y1, x2, y2) - t / 2)
        for b in self.boxes:
            d = min(d, _box_dist(x, y, b))
        return d

    def cell(self, x, y):
        return int(round((x - self.x0) / CELL)), int(round((y - self.y0) / CELL))

    def pos(self, i, j):
        return self.x0 + i * CELL, self.y0 + j * CELL

    def free(self, i, j, clear=CLEAR):
        k = (i, j, clear)
        if k not in self._free:
            if not (0 <= i < self.nx and 0 <= j < self.ny):
                self._free[k] = False
            else:
                self._free[k] = self.clearance(*self.pos(i, j)) >= clear
        return self._free[k]

    def nearest_free(self, x, y, clear=CLEAR):
        i0, j0 = self.cell(x, y)
        for r in range(0, 40):
            best = None
            for i in range(i0 - r, i0 + r + 1):
                for j in (j0 - r, j0 + r) if r else (j0,):
                    if self.free(i, j, clear) and (best is None or math.hypot(i - i0, j - j0) < best[0]):
                        best = (math.hypot(i - i0, j - j0), i, j)
                for j in range(j0 - r + 1, j0 + r):
                    if r and i in (i0 - r, i0 + r) and self.free(i, j, clear) and (best is None or math.hypot(i - i0, j - j0) < best[0]):
                        best = (math.hypot(i - i0, j - j0), i, j)
            if best:
                return best[1], best[2]
        return i0, j0

    def line_free(self, a, b, clear=CLEAR):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(L / (CELL / 2)))
        return all(self.clearance(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) >= clear for k in range(n + 1))

    def route(self, a, b):
        """Shortest walkable polyline from a to b (A* on the grid, then string-pulled). Endpoints stay exact: a key
        may stand at a desk or on a chair; the route leaves and joins it at the nearest free cell."""
        if self.line_free(a, b):
            return [tuple(a), tuple(b)]
        s, g = self.nearest_free(*a), self.nearest_free(*b)
        openq, came, cost = [(0.0, s)], {s: None}, {s: 0.0}
        while openq:
            _, c = heapq.heappop(openq)
            if c == g:
                break
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    if not di and not dj:
                        continue
                    n = (c[0] + di, c[1] + dj)
                    if not self.free(*n):
                        continue
                    nc = cost[c] + (1.4142 if di and dj else 1.0)
                    if nc < cost.get(n, 1e18):
                        cost[n], came[n] = nc, c
                        heapq.heappush(openq, (nc + math.hypot(g[0] - n[0], g[1] - n[1]), n))
        if g not in came:
            return [tuple(a), tuple(b)]  # no route: G13e reports it
        cells = []
        c = g
        while c is not None:
            cells.append(self.pos(*c))
            c = came[c]
        pts = [tuple(a)] + cells[::-1] + [tuple(b)]
        out = [pts[0]]  # string pulling: keep a point only where the straight line would hit something
        i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self.line_free(pts[i], pts[j], CLEAR * 0.9):
                j -= 1
            out.append(pts[j])
            i = j
        return out


def _len(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def actor_track(setj, a, floors=None):
    """Timed route of one person: [(t, x, y, level_id, key)] corners, walking at constant speed between keys."""
    floors = floors if floors is not None else {}
    lv = {l["id"]: l for l in setj.get("levels", [])}
    ks = sorted(a["keys"], key=lambda k: secs(k["t"]))
    track = [(secs(ks[0]["t"]), ks[0]["at"][0], ks[0]["at"][1], ks[0].get("level"), ks[0])]
    for k0, k1 in zip(ks, ks[1:]):
        t0, t1 = secs(k0["t"]), secs(k1["t"])
        same = k0.get("level") == k1.get("level") and k0.get("level") in lv
        if same and not k1.get("hide") and not k0.get("hide"):
            if k0["level"] not in floors:
                floors[k0["level"]] = Floor(setj, lv[k0["level"]])
            pts = floors[k0["level"]].route(k0["at"], k1["at"])
        else:
            pts = [tuple(k0["at"]), tuple(k1["at"])]
        L = _len(pts)
        acc = 0.0
        for p, q in zip(pts, pts[1:]):
            acc += math.hypot(q[0] - p[0], q[1] - p[1])
            t = t0 + (t1 - t0) * (acc / L if L > 1e-6 else 1.0)
            track.append((t, q[0], q[1], k1.get("level"), k1))
    return track


def place(track, t):
    """(x, y, level, heading or None, speed m/s, key) at story time t."""
    if t <= track[0][0]:
        _, x, y, l, k = track[0]
        return x, y, l, None, 0.0, k
    for (ta, xa, ya, la, ka), (tb, xb, yb, lb, kb) in zip(track, track[1:]):
        if ta <= t <= tb:
            d = math.hypot(xb - xa, yb - ya)
            u = (t - ta) / (tb - ta) if tb > ta else 1.0
            sp = d / (tb - ta) if tb > ta else 0.0
            moving = d > 0.05
            return (xa + (xb - xa) * u, ya + (yb - ya) * u, lb if u > 0.5 else la,
                    math.atan2(yb - ya, xb - xa) if moving else None, sp if moving else 0.0, kb if moving else ka)
    _, x, y, l, k = track[-1]
    return x, y, l, None, 0.0, k


def check(setj, shots=()):
    """Problems for G13e (collisions) and G13f (speed inside shots). shots: [(id, story0, story1, frames)]."""
    lv = {l["id"]: l for l in setj.get("levels", [])}
    floors, hits, fast = {}, [], []
    for a in setj.get("actors", []):
        tr = actor_track(setj, a, floors)
        for (ta, xa, ya, la, _), (tb, xb, yb, lb, kb) in zip(tr, tr[1:]):
            if la != lb or la not in lv or kb.get("hide"):
                continue
            fl = floors.setdefault(la, Floor(setj, lv[la]))
            L = math.hypot(xb - xa, yb - ya)
            n = max(1, int(L / 0.1))
            for k in range(1, n):  # the ends may touch furniture (sitting at a desk), the way between may not
                x, y = xa + (xb - xa) * k / n, ya + (yb - ya) * k / n
                if fl.clearance(x, y) < 0.05:
                    hits.append(f"{a['id']} at ({x:.1f}, {y:.1f}) on {la} near {secs(ta):.0f}-{secs(tb):.0f} s story time")
                    break
        for sid, s0, s1, frames in shots:
            dur = frames / 30.0
            rate = (s1 - s0) / dur if dur > 0 else 0  # story seconds per screen second
            for (ta, xa, ya, la, _), (tb, xb, yb, lb, kb) in zip(tr, tr[1:]):
                if tb < s0 or ta > s1 or kb.get("hide") or tb <= ta:
                    continue
                v = math.hypot(xb - xa, yb - ya) / (tb - ta) * rate  # metres per screen second
                if v > MAX_SPEED:
                    fast.append(f"{sid}: {a['id']} moves {v:.1f} m/s on screen (story runs {rate:.1f}x real time)")
                    break
    return hits, fast
