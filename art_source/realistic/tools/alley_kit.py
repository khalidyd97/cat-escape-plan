"""Geometry helpers for the alley: everything is plain numpy triangles until the very end.
Blender axes: x right, y forward (the way the cat runs), z up. side -1 = left wall, +1 = right wall."""
import json, math
import numpy as np

WALL_X, KERB_X, WALK_Z, LENGTH = 5.2, 3.75, 0.12, 24.0

# Wall materials: texture, size of one repeat in metres, tint.
WALLS = {
    'al_brick': ('assets/alley/brick', 3.0, (.80, .74, .72)), 'al_soot': ('assets/alley/brick', 3.0, (.62, .57, .56)),
    'al_red': ('assets/tex/red_bricks_04', 2.9, (.76, .72, .78)), 'al_factory': ('assets/tex/factory_brick', 1.35, (.80, .76, .72)),
    'al_brown': ('assets/tex/brick_wall_09', 2.4, (.86, .80, .76)), 'al_multi': ('assets/tex/brick_wall_001', 1.15, (.80, .76, .74)),
    'al_moss': ('assets/tex/worn_mossy_plasterwall', 3.2, (.86, .82, .74)), 'al_damaged': ('assets/tex/damaged_plaster', 3.0, (.86, .82, .78)),
    'al_ochre': ('assets/alley/plaster', 3.0, (.88, .98, .90)), 'al_salmon': ('assets/alley/plaster', 3.0, (.76, .78, .80)),
    'al_cream': ('assets/tex/plastered_wall_04', 3.0, (.98, .88, .72)), 'al_mint': ('assets/tex/blue_plaster_weathered', 3.0, (1.24, 1.22, 1.14)),
    'al_tiles': ('assets/tex/long_white_tiles', 1.6, (1, 1, 1)), 'al_floor': ('assets/tex/grey_tiles', 1.6, (1, 1, 1)),
    'al_road': ('assets/tex/cobblestone_pavement', 2.4, (.92, .90, .90)), 'al_pave': ('assets/tex/concrete_pavement', 2.0, (.80, .79, .80)),
}


def rot(deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def flat_normals(P):
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return np.repeat(n[:, None], 3, 1)


def quads(q):
    """(n,4,3) corners -> triangles, and matching uv corners."""
    q = np.asarray(q, float); return np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 0)


def box_uv(P, N, size):
    """Looks at every triangle from its main side; one repeat is `size` metres."""
    n = N.mean(1); k = np.abs(n).argmax(1); U = np.zeros(P.shape[:2] + (2,))
    for ax, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):
        s = k == ax
        if s.any():
            flip = np.sign(n[s, ax]) * (1 if ax != 1 else -1); flip[flip == 0] = 1
            U[s, :, 0] = P[s][:, :, a] * flip[:, None]; U[s, :, 1] = P[s][:, :, b]
    return U / size


class Lib:
    def __init__(self, npz, cells):
        d = np.load(npz, allow_pickle=False); self.names = [str(x) for x in d['names']]
        self.p = {}
        for k in d.files:
            if '/' in k: n, a = k.split('/'); self.p.setdefault(n, {})[a] = d[k].astype(np.int32 if a == 'M' else float)
        self.cells = json.load(open(cells)); self.isl = {}


def islands(P, N):
    """Cuts triangles into flat pieces that can be laid side by side: neighbours that look the same way stay together.
    Returns the piece number of every triangle and its flat coordinates in metres (each piece starts at 0,0)."""
    n = len(P); fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ax = np.abs(fn).argmax(1); d = ax * 2 + (fn[np.arange(n), ax] > 0)
    key = np.round(P.reshape(-1, 3) * 2000).astype(np.int64); _, vid = np.unique(key, axis=0, return_inverse=True); vid = vid.reshape(-1, 3)
    par = np.arange(n)

    def root(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    seen = {}
    for t in range(n):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = (min(vid[t, a], vid[t, b]), max(vid[t, a], vid[t, b]), d[t])
            if e in seen: ra, rb = root(seen[e]), root(t); par[ra] = rb
            else: seen[e] = t
    r = np.array([root(i) for i in range(n)]); _, isl = np.unique(r, return_inverse=True)
    L = np.zeros((n, 3, 2))
    for a, (u, v) in enumerate(((1, 2), (0, 2), (0, 1))):
        s = ax == a; L[s, :, 0] = P[s][:, :, u]; L[s, :, 1] = P[s][:, :, v]
    k = isl.max() + 1 if n else 0; lo = np.full((k, 2), 1e9); depth = np.zeros((k, 2)); depth[:, 0] = 1e9; depth[:, 1] = -1e9
    np.minimum.at(lo, np.repeat(isl, 3), L.reshape(-1, 2)); L -= lo[isl][:, None]
    return isl, L


class Chunk:
    """Collects triangles. Every batch: P, N, U (final), mat (list of names per triangle), light-map piece and layer."""

    def __init__(self, lib, seed):
        self.lib, self.R = lib, np.random.default_rng(seed)
        self.P, self.N, self.U, self.mat, self.isl, self.L, self.dens = [], [], [], [], [], [], []
        self.big = []                 # maps with a fixed place: (name, w metres, h metres)
        self.count = 0; self.lamps = []; self.soft = []; self.stats = {}

    # ---- basic -----------------------------------------------------------
    def add(self, P, N, U, mats, isl=None, L=None, dens=1.0, big=None, note='other'):
        """big = (map name, flat coords): these triangles use a large shared map instead of small pieces."""
        P = np.asarray(P, float); n = len(P)
        if n == 0: return
        if big is not None: isl, L = np.full(n, -1 - self._big(big[0])), big[1]
        elif isl is None: isl, L = islands(P, N)
        if big is None: k = isl.max() + 1; isl = isl + self.count; self.count += k; self.dens += [dens] * k
        self.P.append(P); self.N.append(np.asarray(N, float)); self.U.append(U); self.isl.append(isl); self.L.append(L)
        self.mat += [mats] * n if isinstance(mats, str) else list(mats)
        self.stats[note] = self.stats.get(note, 0) + n

    def _big(self, name):
        if name not in self.big: self.big.append(name)
        return self.big.index(name)

    def cell_uv(self, U, cell):
        c = self.lib.cells[cell]; return np.array([c[1], c[2]]) + U * c[3], 'al_' + c[0]

    def solid(self, P, cell, size=None, dens=.6, smooth=None, note='simple', U=None):
        """Triangles painted from one atlas cell (or a wall material); size = metres covered by the picture."""
        P = np.asarray(P, float); N = flat_normals(P) if smooth is None else smooth
        if cell in WALLS: self.add(P, N, box_uv(P, N, WALLS[cell][1]) if U is None else U, cell, dens=dens, note=note); return
        if U is None:
            U = box_uv(P, N, size or 1.0); lo = U.min((0, 1)); U = (U - lo); m = U.max(); U = U / max(m, 1.0)
        U, m = self.cell_uv(U, cell); self.add(P, N, U, m, dens=dens, note=note)

    def box(self, c, s, cell, size=None, turn=0, dens=.6, skip='', tilt=None, note='simple'):
        """c = centre of the bottom, s = size. skip: letters of faces that nobody sees (x X y Y z Z)."""
        x, y, z = np.array(s) / 2; f = {'x': [(-x, y, 0), (-x, -y, 0), (-x, -y, 2 * z), (-x, y, 2 * z)], 'X': [(x, -y, 0), (x, y, 0), (x, y, 2 * z), (x, -y, 2 * z)],
             'y': [(-x, -y, 0), (x, -y, 0), (x, -y, 2 * z), (-x, -y, 2 * z)], 'Y': [(x, y, 0), (-x, y, 0), (-x, y, 2 * z), (x, y, 2 * z)],
             'z': [(-x, y, 0), (x, y, 0), (x, -y, 0), (-x, -y, 0)], 'Z': [(-x, -y, 2 * z), (x, -y, 2 * z), (x, y, 2 * z), (-x, y, 2 * z)]}
        P = quads([q for k, q in f.items() if k not in skip])
        if tilt is not None: P = P @ tilt.T
        self.solid(P @ rot(turn).T + np.array(c), cell, size, dens, note=note)

    def tube(self, pts, r, cell, sides=4, dens=.35, note='cables'):
        pts = np.asarray(pts, float); n = len(pts); d = np.gradient(pts, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
        up = np.where(np.abs(d[:, 2:3]) > .9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]])); a = np.cross(d, up); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(a, d)
        t = np.arange(sides) / sides * 2 * math.pi + .785
        ring = pts[:, None] + r * (np.cos(t)[None, :, None] * a[:, None] + np.sin(t)[None, :, None] * b[:, None]); nor = (ring - pts[:, None]) / r
        q, qn = [], []
        for i in range(n - 1):
            for k in range(sides):
                j = (k + 1) % sides; q.append((ring[i, k], ring[i + 1, k], ring[i + 1, j], ring[i, j])); qn.append((nor[i, k], nor[i + 1, k], nor[i + 1, j], nor[i, j]))
        P, N = quads(q), quads(qn)
        if np.einsum('ij,ij->i', flat_normals(P)[:, 0], N.mean(1)).mean() < 0: P, N = P[:, ::-1], N[:, ::-1]
        # The whole tube shares one thin strip of light: along the length only.
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        ls = quads([((s[i], k / sides, 0), (s[i + 1], k / sides, 0), (s[i + 1], (k + 1) / sides, 0), (s[i], (k + 1) / sides, 0)) for i in range(n - 1) for k in range(sides)])[:, :, :2]
        if np.einsum('ij,ij->i', flat_normals(quads(q))[:, 0], quads(qn).mean(1)).mean() < 0: ls = ls[:, ::-1]
        ls = ls * np.array([1, r * 6]); U, m = self.cell_uv(np.clip(ls / np.array([max(s[-1], .01), r * 6]), 0, 1), cell)
        self.add(P, N, U, m, isl=np.zeros(len(P), int), L=ls, dens=dens, note=note)

    def cylinder(self, c, r, h, cell, seg=12, r2=None, cap=True, dens=.6, note='simple'):
        r2 = r if r2 is None else r2; t = np.arange(seg + 1) / seg * 2 * math.pi; c = np.array(c, float)
        lo = np.stack([np.cos(t) * r, np.sin(t) * r, 0 * t], 1) + c; hi = np.stack([np.cos(t) * r2, np.sin(t) * r2, 0 * t + h], 1) + c
        n = np.stack([np.cos(t), np.sin(t), 0 * t + (r - r2) / h], 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
        P = quads([(lo[i], lo[i + 1], hi[i + 1], hi[i]) for i in range(seg)]); N = quads([(n[i], n[i + 1], n[i + 1], n[i]) for i in range(seg)])
        U = quads([((i / seg, 0, 0), ((i + 1) / seg, 0, 0), ((i + 1) / seg, 1, 0), (i / seg, 1, 0)) for i in range(seg)])[:, :, :2]
        self.solid(P, cell, dens=dens, smooth=N, note=note, U=U)
        if cap and r2 > 0: self.solid(np.array([(hi[i], hi[i + 1], c + (0, 0, h)) for i in range(seg)]), cell, dens=dens, note=note)

    # ---- downloaded pieces -------------------------------------------------
    def piece(self, name, pos, turn=0, scale=1.0, swap=None, dens=1.0, note='props', tilt=None):
        """A finished model. pos = its origin, turn in degrees; models look to -y when turn is 0."""
        d = self.lib.p[name]; s = np.array(scale if np.ndim(scale) else [scale] * 3, float)
        if name not in self.lib.isl: self.lib.isl[name] = islands(d['P'], d['N'])
        isl, L = self.lib.isl[name]; Rm = rot(turn) if tilt is None else rot(turn) @ tilt
        P = (d['P'] * s) @ Rm.T + np.array(pos, float); N = (d['N'] / s); N = N / np.linalg.norm(N, axis=2, keepdims=True) @ Rm.T
        U, m = self._paint(d, swap); self.add(P, N, U, m, isl=isl.copy(), L=L * s.mean(), dens=dens, note=note)

    def _paint(self, d, swap):
        U = np.zeros_like(d['U']); m = np.empty(len(U), object)
        for i in np.unique(d['M']):
            k = self.lib.names[i]; k = (swap or {}).get(k, k); s = d['M'] == i
            U[s], m[s] = self.cell_uv(d['U'][s] if not k.startswith(('glow', 'plain')) else np.clip(d['U'][s], .1, .9), k)
        return U, m

    # ---- walls -------------------------------------------------------------
    def to_wall(self, side, P, N, s, z):
        """Piece space (x along, y into the wall) -> world. s = the smallest y of a piece that covers x -3..0."""
        if side > 0: R, t = rot(-90), np.array([WALL_X, s, z])
        else: R, t = rot(90), np.array([-WALL_X, s, z])
        return P @ R.T + t, N @ R.T

    def facade(self, name, side, s, z, wall=None, width=3.0, swap=None, room=None, note='facade', keep_uv=False, out=0.0, sx=1.0):
        """A kit piece on a wall. Everything that faces the street shares one big light map per side, seen from the street."""
        d = self.lib.p[name]; P0 = d['P'].copy(); P0[:, :, 1] -= out; P0[:, :, 0] *= sx
        P, N = self.to_wall(side, P0, d['N'], s if side > 0 else s + width, z)
        U = np.zeros_like(d['U']); m = np.empty(len(U), object)
        for i in np.unique(d['M']):
            k = self.lib.names[i]; q = d['M'] == i; k = (swap or {}).get(k, k)
            if k == 'wall':
                m[q] = wall
                if keep_uv: U[q] = d['U'][q]
                else: U[q] = self.wall_uv(P[q], N[q], side, wall)
            elif k == 'GLASS': U[q], m[q] = self.room_uv(P0[q], room)
            else: U[q], m[q] = self.cell_uv(d['U'][q], k)
        self.split(name, d, P, N, U, m, side, note)

    def wall_uv(self, P, N, side, wall):
        size = WALLS[wall][1]; Q = P.copy(); Q[:, :, 2] -= WALK_Z; return box_uv(Q, N, size)

    def room_uv(self, P, room):
        """One room picture (2.2 x 2.2 m) behind all the glass of this piece."""
        lo, hi = P.min((0, 1)), P.max((0, 1)); w = max(hi[0] - lo[0], hi[2] - lo[2], 2.2 if self.R.random() < .6 else 1.6)
        c = (lo + hi) / 2; j = (w - (hi - lo)) / 2 * self.R.uniform(-.7, .7, 3); u = .5 + (P[:, :, 0] - c[0] + j[0]) / w; v = .5 + (P[:, :, 2] - c[2]) / w
        if self.R.random() < .5: u = 1 - u
        return self.cell_uv(np.clip(np.stack([u, v], -1), .004, .996), 'room_' + room)

    def split(self, name, d, P, N, U, m, side, note):
        key = 'F:' + name
        if key not in self.lib.isl:
            isl, L = islands(d['P'], d['N']); k = isl.max() + 1; lo = np.full(k, 1e9); hi = np.full(k, -1e9); fr = np.zeros(k)
            np.minimum.at(lo, np.repeat(isl, 3), d['P'][:, :, 1].ravel()); np.maximum.at(hi, np.repeat(isl, 3), d['P'][:, :, 1].ravel())
            fn = np.cross(d['P'][:, 1] - d['P'][:, 0], d['P'][:, 2] - d['P'][:, 0]); front = fn[:, 1] < -.5 * np.linalg.norm(fn, axis=1)
            thin = (hi - lo) < .075; self.lib.isl[key] = isl, L, front | thin[isl]
        isl, L, shared = self.lib.isl[key]
        flat = np.stack([P[:, :, 1], P[:, :, 2]], -1)
        self.add(P[shared], N[shared], U[shared], m[shared], big=(f'wall{side}', flat[shared]), note=note)
        r = ~shared
        if r.any(): _, i2 = np.unique(isl[r], return_inverse=True); self.add(P[r], N[r], U[r], m[r], isl=i2, L=L[r], dens=.8, note=note)

    def wall_strip(self, side, s0, s1, z0, z1, wall, out=0.0, hole=None):
        """A flat bit of wall; hole = (s0, s1, z0, z1)."""
        rs = [(s0, s1, z0, z1)]
        if hole: a, b, c, e = hole; rs = [(s0, a, z0, z1), (b, s1, z0, z1), (a, b, e, z1)] + ([(a, b, z0, c)] if c > z0 else [])
        x = side * (WALL_X - out); q = [((x, b, c), (x, a, c), (x, a, e), (x, b, e)) if side > 0 else ((x, a, c), (x, b, c), (x, b, e), (x, a, e)) for a, b, c, e in rs if b - a > 1e-3 and e - c > 1e-3]
        P = quads(q); N = flat_normals(P)
        self.add(P, N, self.wall_uv(P, N, side, wall), wall, big=(f'wall{side}', P[:, :, 1:]), note='facade')

    def finish(self):
        P, N, U, L = (np.concatenate(x) for x in (self.P, self.N, self.U, self.L)); isl = np.concatenate(self.isl); m = np.array(self.mat, object)
        # On the big wall maps the front-most layer must be drawn last, so sort by the distance from the wall.
        order = np.argsort(np.where(isl < 0, 1, 0) * 100 - np.abs(P[:, :, 0]).mean(1) * (isl < 0) + 0 * isl, kind='stable')
        return P[order], N[order], U[order], L[order], isl[order], m[order], np.array(self.dens)


def pack_light(P, L, isl, dens, big, size=2048, px=(72.0, 50.0), small=52.0):
    """Lays all light-map pieces into one square picture. Returns uv (0..1) and the places of the big maps."""
    sky = np.zeros(size, int); uv = np.zeros(L.shape); places = {}
    def rank(n): return ['road', 'walk-1', 'walk1', 'wall-1', 'wall1'].index(n)
    y = 0
    for n in sorted(big, key=rank):
        s = isl == -1 - big.index(n); k = px[1] if n.startswith('wall') else px[0]
        lo, hi = L[s].min((0, 1)), L[s].max((0, 1)); w, h = np.ceil((hi - lo) * k).astype(int) + 1; x0 = 3
        uv[s] = np.clip((L[s] - lo) * k, 0, None) + np.array([x0, y + 3]); places[n] = dict(x=x0, y=int(y + 3), w=int(w), h=int(h), k=k, lo=[float(v) for v in lo])
        sky[:min(size, w + 7)] = y + h + 6; y += h + 6
    n = len(dens); wh = np.zeros((n, 2)); s = isl >= 0; np.maximum.at(wh, np.repeat(isl[s], 3), L[s].reshape(-1, 2))
    scale = small
    while True:
        q = np.maximum(np.round(wh * scale * dens[:, None]).astype(int), 2); q = np.minimum(q, size // 2); top = sky.copy(); pos = np.zeros((n, 2), int); ok = True
        for i in np.lexsort((-q[:, 0], -q[:, 1])):
            w, h = q[i] + 2; view = np.lib.stride_tricks.sliding_window_view(top, w).max(1); x = int(view.argmin()); yy = int(view[x])
            if yy + h > size: ok = False; break
            pos[i] = x + 1, yy + 1; top[x:x + w] = yy + h
        if ok: break
        scale *= .92
    k = isl[s]; uv[s] = pos[k][:, None] + L[s] / np.maximum(wh[k], 1e-6)[:, None] * q[k][:, None]
    return uv / size, places, scale, float(top.mean() / size)
