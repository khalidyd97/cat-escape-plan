"""What stands where in every street piece. Positions: side (-1 left, +1 right), s = metres along the alley (0..24), z = height.
Change this file to change the alley; tools/build_alley.py does the rest."""
import math
import numpy as np
from alley_kit import *

WARM, AMBER, COOL = (1.0, .66, .34), (1.0, .56, .24), (.92, .98, 1.0)
LIT = ['living', 'reading', 'kitchen', 'bedroom', 'blinds', 'sheer', 'stairs', 'living', 'sheer', 'cat']
SHOP = ['work', 'stock', 'blinds', 'work']
DARK = ['dark_curtain', 'dark_room', 'dark_blinds']
F_LINTEL = ['L1', 'M1', 'S1', 'D1']
KEY = {'L1': 'window_centered_large_01', 'M1': 'window_centered_medium_01', 'S1': 'window_centered_small_01', 'D1': 'window_centered_double_01', 'L2': 'window_centered_large_02',
       'M2': 'window_centered_medium_02', 'L3': 'window_centered_large_03', 'S2': 'window_centered_small_02', 'D2': 'window_centered_double_02', 'O1': 'window_offset_small_01', 'O2': 'window_offset_small_02',
       'O3': 'window_offset_small_03', 'O4': 'window_offset_small_04', 'S4': 'window_centered_small_04', 'M3': 'window_centered_medium_03', 'T1': 'window_tall_large_01', 'T5': 'window_tall_small_05',
       'D3': 'window_centered_double_03', 'S3': 'window_centered_small_03', 'O5': 'window_offset_small_05', 'O6': 'window_offset_small_06'}


class Street(Chunk):
    # ---- buildings ---------------------------------------------------------
    def building(self, side, s, bays, kit, wall, ground, floors, swap=None, mezz=0.0, top=.5, crown=True, belt=True, lit=.5, rooms=None, doors=None, dado=True, piers=True, side_wall=None, back=7.0):
        """ground / floors: names per 3 m bay, seen in the order of s. '-' = plain wall. Returns the height of the roof."""
        keep = kit == 'F' and WALLS[wall][0].endswith('alley/brick'); w = bays * 3.0; swap = swap or {}; R = self.R
        fl = [ground] + floors; z = WALK_Z
        for f, row in enumerate(fl):
            i = 0
            if f == 1:
                if mezz: self.wall_strip(side, s, s + w, z, z + mezz, wall); z += mezz
                if belt:
                    for b in range(bays): self.facade('F_cornice01_standard_standard_01' if kit == 'F' else 'A_cornice_standard_standard_01', side, s + b * 3, z - .08, wall, swap=swap)
            for item in row:
                n, y = 1, s + i * 3.0
                base = item.split(':')[0]
                if base in KEY:
                    k = KEY[base]; self.facade(f'{kit}_wall_{k}', side, y, z, wall, keep_uv=keep)
                    room = item.split(':')[1] if ':' in item else (R.choice(rooms or (SHOP if kit == 'F' else LIT)) if R.random() < lit else R.choice(DARK))
                    self.facade(f'{kit}_{k}', side, y, z, wall, swap=swap, room=room)
                    if f == 0 and dado: self.facade(f'{kit}_dado_standard_standard_01', side, y, z, wall, swap=swap)
                elif base in ('door', 'door2', 'big', 'rec', 'rec2', 'doorwin', 'doorwin2', 'doorA', 'doorA2', 'doorB'):
                    k = {'door': 'door_centered_small_01', 'door2': 'door_centered_small_02', 'big': 'door_centered_large_01', 'rec': 'door_recessed_small_01', 'rec2': 'door_recessed_large_01',
                         'doorwin': 'door_window_small_01', 'doorwin2': 'door_window_small_02', 'doorA': 'door_centered_small_01', 'doorA2': 'door_offset_small_01', 'doorB': 'door_centered_small_02'}[base]
                    self.facade(f'{kit}_wall_{k}', side, y, z, wall, keep_uv=keep); self.facade(f'{kit}_{k}', side, y, z, wall, swap=dict(swap, **(doors or {})), room=str(R.choice(rooms or LIT)))
                    kd = f'{kit}_dado_{k}'
                    if dado and kd in self.lib.p: self.facade(kd, side, y, z, wall, swap=swap)
                elif base in ('garage', 'garage_door', 'garage_door2'):
                    n = 2; k = {'garage': 'door_garage_centered_01', 'garage_door': 'door_garage_door_01', 'garage_door2': 'door_garage_door_02'}[base]
                    self.facade(f'F_wall_{k}', side, y, z, wall, width=6, keep_uv=keep); self.facade(f'F_{k}', side, y, z, wall, width=6, swap=dict(swap, **(doors or {})), room='work')
                    self.facade('F_dado_' + k[5:], side, y, z, wall, width=6, swap=swap)
                else:                                   # plain wall, maybe with a roller shutter in front
                    self.wall_strip(side, y, y + 3, z, z + 3, wall)
                    if f == 0 and dado: self.facade(f'{kit}_dado_standard_standard_01', side, y, z, wall, swap=swap)
                    if base.startswith('shut'):
                        k = {'shutd': 'shutter_door', 'shutdg': 'shutter_door_g', 'shutw': 'shutter_window_01', 'shutwg': 'shutter_window_01_g', 'shutn': 'shutter_window_03', 'shutng': 'shutter_window_03_g'}[base]
                        self.on_wall(k, side, y + 1.5, z + (.02 if 'door' in k else .62 if '01' in k else .8))
                i += n
            z += 3.0
        if top: self.wall_strip(side, s, s + w, z, z + top, wall); z += top
        if crown == 'plain':
            self.box((side * (WALL_X + .11), s + w / 2, z), (.34, w, .09), 'f_trim', 3); z += .09
        elif crown:
            k, h = ('F_crown_standard_standard_01', .32) if kit == 'F' else ('A_crown_standard_standard_01', .75)
            for b in range(bays): self.facade(k, side, s + b * 3, z, wall, swap=swap)
            z += h
        if piers:
            for e in (s + .13, s + w - .13):
                for k in range(len(fl)):
                    self.pilaster(side, e, WALK_Z + (.5 if dado and k == 0 else 0) + k * 3 + (mezz if k else 0), WALK_Z + k * 3 + 3 + (mezz if k else 0) + (top if k == len(fl) - 1 else 0), wall)
        self.shell(side, s, s + w, z, side_wall or wall, back); return z

    def pilaster(self, side, s, z0, z1, wall, w=.26, d=.05):
        self.wall_strip(side, s - w / 2, s + w / 2, z0, z1, wall, out=d); x0, x1 = side * WALL_X, side * (WALL_X - d)
        q = []
        for y, k in ((s - w / 2, -1), (s + w / 2, 1)):
            a = ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)); q.append(a if side * k > 0 else a[::-1])
        P = quads(q); f = flat_normals(P)[:, 0, 1]; bad = np.sign(f) != np.sign(P[:, :, 1].mean(1) - s); P[bad] = P[bad][:, ::-1]
        N = flat_normals(P); self.add(P, N, self.wall_uv(P, N, side, wall), wall, dens=.35, note='facade')

    def shell(self, side, s0, s1, h, wall, back=7.0):
        """Roof, both ends and the far side: keeps the sun out and shows above lower neighbours."""
        a, b = side * (WALL_X + .02), side * (WALL_X + back); e = .004; lo, hi = min(a, b), max(a, b); zc = 6.2
        self.solid(quads([((lo, s0, h), (hi, s0, h), (hi, s1, h), (lo, s1, h))]), 'plain_roof', dens=.16, note='shell')
        for y, k in ((s0 + e, 0), (s1 - e, 1)):
            for z0, z1, dn in ((0, zc, .05), (zc, h, .3)):
                q = ((lo, y, z0), (hi, y, z0), (hi, y, z1), (lo, y, z1)); self.solid(quads([q if k == 0 else q[::-1]]), wall, dens=dn, note='shell')
        q = ((b, s0, 0), (b, s1, 0), (b, s1, h), (b, s0, h)); P = quads([q])
        if flat_normals(P)[0, 0, 0] * side < 0: P = P[:, ::-1]
        self.solid(P, wall, dens=.05, note='shell')

    # ---- things on walls -----------------------------------------------------
    def on_wall(self, name, side, s, z, out=0.0, scale=1.0, swap=None, dens=1.0, note='wall things', turn=0):
        self.piece(name, (side * (WALL_X - out), s, z), (-90 if side > 0 else 90) + turn, scale, swap, dens, note)

    def lamp(self, pos, colour, watt, live=True, size=.07):
        """A light for the baked picture; live ones also become real lights for moving things."""
        self.lamps.append(dict(pos=[float(v) for v in pos], colour=colour, watt=float(watt) * 1.5, size=size, live=live))

    def lantern(self, side, s, z=2.75, watt=52, scale=.82):
        self.on_wall('street_lamp', side, s, z, scale=scale, dens=1.1, note='lamps'); self.lamp((side * (WALL_X - .62 * scale), s, z + .62 * scale), WARM, watt)

    def bulkhead(self, side, s, z=2.75, watt=26, colour=WARM, live=True):
        self.on_wall('wall_lamp', side, s, z, dens=1.1, note='lamps'); self.lamp((side * (WALL_X - .24), s, z), colour, watt, live, .06)

    def downpipe(self, side, s, top, out=.1):
        k = int(top - WALK_Z - .5); x = side * (WALL_X - out); h = (top - WALK_Z - .45) / k
        for i in range(k): self.piece('pipe_section', (x, s, WALK_Z + .1 + i * h), 90 * side, (1, 1, h), dens=.6, note='pipes')
        for i in range(0, k, 2):
            self.piece('pipe_coupler', (x, s, WALK_Z + .03 + i * h), 90 * side, 1.02, dens=.6, note='pipes'); self.on_wall('pipe_bracing', side, s, WALK_Z + .6 + i * h, dens=.5, note='pipes')
        self.piece('pipe_funnel', (x, s, top - .38), 90 * side, .9, dens=.6, note='pipes')

    def gutter(self, side, s0, s1, z):
        x = side * (WALL_X - .1); n = 5; t = np.linspace(0, math.pi, n); q, nn = [], []
        for i in range(n - 1):
            a, b = [(x - side * .075 * math.cos(v), z - .07 * math.sin(v)) for v in (t[i], t[i + 1])]; q.append(((a[0], s0, a[1]), (a[0], s1, a[1]), (b[0], s1, b[1]), (b[0], s0, b[1])))
        P = quads(q); c = np.array([x, 0, z]); d = P.mean(1) - c; d[:, 1] = 0; f = np.einsum('ij,ij->i', flat_normals(P)[:, 0], d) < 0; P[f] = P[f][:, ::-1]; self.solid(P, 'plain_zinc', dens=.4, note='pipes')

    def cable(self, side, pts, r=.011, out=.03, cell='plain_cable'):
        """A cable that follows the wall; pts = (s, z) corners."""
        self.tube([(side * (WALL_X - out), a, b) for a, b in pts], r, cell, 3, dens=.3)

    def aircon(self, side, s, z, rusted=True):
        self.on_wall('aircon_rusted' if rusted else 'aircon', side, s, z, out=.24, note='wall things')
        for k in (-.27, .27): self.box((side * (WALL_X - .2), s + k, z - .06), (.42, .035, .035), 'plain_zinc'); self.box((side * (WALL_X - .02), s + k, z - .34), (.035, .035, .3), 'plain_zinc')
        self.cable(side, [(s + .45, z + .1), (s + .52, z - .2), (s + .52, z - 1.2), (s + .7, z - 1.35), (s + 1.1, z - 1.35)], .018, .04, 'plain_cream')

    def poster(self, side, s, z, which, h=.62, turn=0.0):
        """Paper on the wall: lost, gig, park, bell, beware, no24."""
        x0, y0, x1, y1 = {'lost': (0, 0, .5, .683), 'gig': (.5, 0, 1, .683), 'park': (0, .684, .5, .839), 'bell': (.5, .684, 1, .839), 'beware': (0, .84, .5, 1), 'no24': (.5, .84, 1, 1)}[which]
        w = h * (x1 - x0) / (y1 - y0) / 2; a = math.radians(turn); c, d = math.cos(a), math.sin(a); x = side * (WALL_X - .012)
        k = [(-w, -h / 2), (w, -h / 2), (w, h / 2), (-w, h / 2)]; k = [(u * c - v * d, u * d + v * c) for u, v in k]
        q = [(x, s - side * u, z + v) for u, v in k]; P = quads([q]); U = quads([[(x0 + .003, 1 - y1 + .003, 0), (x1 - .003, 1 - y1 + .003, 0), (x1 - .003, 1 - y0 - .003, 0), (x0 + .003, 1 - y0 - .003, 0)]])[:, :, :2]
        self.solid(P, 'posters', dens=1.3, U=U, note='wall things')

    def escape(self, side, s, floors, swap=None):
        """Fire escape: platforms at the given floor heights (3 m apart), stairs between them, a pulled-up ladder."""
        for i, z in enumerate(floors):
            self.on_wall('escape_platform', side, s, z, dens=.55, note='fire escape'); self.on_wall('escape_railing' if i else 'escape_railing_open', side, s, z, dens=.45, note='fire escape')
            if i + 1 < len(floors): self.on_wall('escape_stairs', side, s, z, scale=(1, 1, (floors[i + 1] - z) / 4.0), dens=.45, note='fire escape')
        self.on_wall('escape_ladder', side, s + 2.0 * side, floors[0] - .55, out=1.3, scale=(.75, 1, .45), dens=.45, note='fire escape')

    def ivy(self, side, s0, s1, z0, z1, n=900, dry=.12):
        """Climbing plant: stems and leaves that lie on the wall."""
        R = self.R; c, u = [], []
        roots = R.uniform(s0 + .25, s1 - .25, 9); pts = []
        for r in roots:
            y, z, g = r, z0, R.uniform(-.25, .25); path = [(y, z)]; top = z0 + (z1 - z0) * R.uniform(.55, 1)
            while z < top:
                g = np.clip(g + R.normal(0, .3), -.9, .9); y = np.clip(y + g * .16, s0, s1); z += .16; path.append((y, z))
            self.cable(side, path[::3], .008, .015, 'plain_timber'); pts += path
        pts = np.array(pts)
        for i in range(n):
            q = pts[R.integers(len(pts))] + R.normal(0, .13, 2); c.append((side * (WALL_X - R.uniform(.02, .11)), q[0], max(q[1], z0)))
        self.leaves(np.array(c), np.array([-side, 0, .25]), R.uniform(.05, .095, n), dry)

    def leaves(self, c, out, size, dry=.1, spread=.55):
        """Many little folded leaves at points c, looking roughly along `out`."""
        R = self.R; n = len(c); d = np.broadcast_to(out, (n, 3)) + R.normal(0, spread, (n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
        t = R.normal(0, 1, (n, 3)) + np.array([0, 0, -.8]); t -= d * (t * d).sum(1, keepdims=True); t /= np.linalg.norm(t, axis=1, keepdims=True); b = np.cross(d, t); s = np.asarray(size)[:, None]
        base, tip = c - t * s, c + t * s; l, r = c - b * s * .62 + d * s * .18, c + b * s * .62 + d * s * .18
        P = np.concatenate([np.stack([base, r, tip], 1), np.stack([base, tip, l], 1)]); f = np.einsum('ij,ij->i', flat_normals(P)[:, 0], np.r_[d, d]) < 0
        k = np.where(R.random(n) < dry, 3, R.integers(0, 3, n)) / 4.0
        U = np.concatenate([np.stack([np.stack([k + .125, 0 * k + .02], 1), np.stack([k + .235, 0 * k + .5], 1), np.stack([k + .125, 0 * k + .98], 1)], 1),
                            np.stack([np.stack([k + .125, 0 * k + .02], 1), np.stack([k + .125, 0 * k + .98], 1), np.stack([k + .015, 0 * k + .5], 1)], 1)])
        P[f] = P[f][:, ::-1]; U[f] = U[f][:, ::-1]; o = np.asarray(out, float); o = o / np.linalg.norm(o)
        N = flat_normals(P) * .6 + o * .4; N /= np.linalg.norm(N, axis=2, keepdims=True); i = np.arange(n); L = np.zeros((2 * n, 3, 2)); L[:] = np.array([(0, 0), (.04, 0), (0, .04)])
        U, m = self.cell_uv(U, 'leaf'); self.add(P, N, U, m, isl=np.r_[i, i], L=L, dens=1, note='plants')

    def bush(self, x, y, z, r, n=130, dry=.08, tall=1.0):
        R = self.R; d = R.normal(0, 1, (n, 3)); d[:, 2] = np.abs(d[:, 2]) * tall; d /= np.linalg.norm(d, axis=1, keepdims=True); c = np.array([x, y, z]) + d * r * R.uniform(.35, 1, (n, 1)) * np.array([1, 1, tall])
        for i in range(0, n, 16): self.leaves(c[i:i + 16], d[i:i + 16].mean(0) * .4 + d[i] * .3 + np.array([0, -.35, .7]), R.uniform(.045, .085, len(c[i:i + 16])), dry)
        for i in range(7): self.tube([(x, y, z), c[i]], .006, 'plain_timber', 3, .2, note='plants')

    def weeds(self, side, s0, s1, n=14):
        """Grass that grows where the wall meets the pavement."""
        R = self.R; q = []
        for i in range(n):
            y = R.uniform(s0, s1); x = side * (WALL_X - .03)
            for k in range(7):
                a = R.uniform(-1, 1); h = R.uniform(.05, .17); b = np.array([x - side * R.uniform(0, .05), y + R.uniform(-.06, .06), WALK_Z]); t = b + np.array([-side * R.uniform(.01, .08), a * .06, h])
                q += [(b + (0, -.006, 0), b + (0, .006, 0), t), (b + (0, .006, 0), b + (0, -.006, 0), t)]
        P = np.array(q); N = np.broadcast_to(np.array([-side * .5, -.3, .8]) / .99, P.shape); i = np.repeat(np.arange(n), 14); L = np.zeros((len(P), 3, 2)); L[:] = np.array([(0, 0), (.04, 0), (0, .04)])
        U = np.broadcast_to(np.array([(.3, .1), (.32, .1), (.31, .9)]), (len(P), 3, 2)); U, m = self.cell_uv(U, 'leaf'); self.add(P, N, U, m, isl=i, L=L, note='plants')

    # ---- things on the pavement -------------------------------------------------
    def put(self, name, side, s, out=.45, turn=None, scale=1.0, z=WALK_Z, swap=None, tilt=None, dens=1.0):
        t = self.R.uniform(0, 360) if turn is None else (-90 if side > 0 else 90) + turn
        self.piece(name, (side * (WALL_X - out), s, z), t, scale, swap, dens, tilt=tilt)

    def can(self, side, s, out=.42, rust=False, lid=True):
        k = '_rust' if rust else ''; self.put('can' + k, side, s, out)
        if lid: self.put('can_lid' + k, side, s, out, z=WALK_Z + .93)
        else: self.piece('can_lid' + k, (side * (WALL_X - out + .33), s - .12, WALK_Z + .3), 90 if side < 0 else -90, tilt=np.array(tilt_x(78)))

    def bags(self, side, s, n=3, out=.38):
        for i in range(n): self.put('trashbag', side, s + (i - (n - 1) / 2) * .44 + self.R.uniform(-.05, .05), out + self.R.uniform(-.06, .1), scale=self.R.uniform(.8, 1.05))

    def boxes(self, side, s, n=3, out=.36):
        """A small pile of cardboard boxes."""
        z = WALK_Z
        for i in range(n):
            k = self.R.uniform(.95, 1.35) * (1 - .06 * i); up = i == 2; h = .34 * k
            self.put('cardboard', side, s + (0 if up else (i - .5) * .52) + (.55 if i > 2 else 0), out, self.R.uniform(-14, 14) + 90 * (i % 2), k, z=(WALK_Z + .36 if up else WALK_Z) + .18 * k)

    def crates(self, side, s, n=3, out=.32, swap=None):
        for i in range(n): self.put('crate', side, s, out, 90 * 0 + self.R.uniform(-7, 7), z=WALK_Z + i * .235, swap=swap if i % 2 == 0 else None)

    def planter(self, side, s, out=.27, r=.33, tall=1.0, dry=.08):
        self.put('planter_box', side, s, out, 0); x = side * (WALL_X - out)
        self.solid(quads([((x - .17, s - .42, WALK_Z + .36), (x + .17, s - .42, WALK_Z + .36), (x + .17, s + .42, WALK_Z + .36), (x - .17, s + .42, WALK_Z + .36))]), 'plain_soot', note='plants')
        for k in (-.27, 0, .27): self.bush(x, s + k, WALK_Z + .36, r * self.R.uniform(.8, 1.1), 95, dry, tall)

    def pot(self, side, s, out=.25, r=.24, scale=1.3, plant=True, z=WALK_Z, tall=1.2):
        self.put('pot', side, s, out, scale=scale, z=z)
        if plant: self.solid(np.array([(side * (WALL_X - out) + .105 * scale * math.cos(a) , s + .105 * scale * math.sin(a), z + .19 * scale) for a in np.linspace(0, 6.283, 9)])[[(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5), (0, 5, 6), (0, 6, 7)]], 'plain_soot', note='plants'); self.bush(side * (WALL_X - out), s, z + .19 * scale, r, 90, .05, tall)

    def tyres(self, side, s, n=3, out=.36):
        for i in range(n): self.put('tyre', side, s + self.R.uniform(-.03, .03), out + self.R.uniform(-.03, .03), scale=1, z=WALK_Z + .08 + i * .16, tilt=np.array(tilt_x(90)))

    def hydrant(self, side, s, out=.95):
        for k in ('hydrant', 'hydrant_cap1', 'hydrant_cap2', 'hydrant_cap3'): self.put(k, side, s, out, 0)

    def utility(self, side, s): self.put('utility_box', side, s, .23, 0)

    def plank(self, side, s, h=2.2, lean=9, w=.2, cell='planks'):
        """A board that leans on the wall."""
        a = math.radians(lean); x = side * (WALL_X - .03 - h * math.sin(a)); self.box((x, s, WALK_Z), (.03, w, h), cell, 2.2, tilt=np.array([[math.cos(a), 0, side * math.sin(a)], [0, 1, 0], [-side * math.sin(a), 0, math.cos(a)]]), note='props')

    def manhole(self, x, s, turn=20):
        self.piece('manhole', (x, s, -.026), turn, 1.05, dens=1.2); self.piece('manhole_frame', (x, s, -.030), turn, 1.05, dens=1)

    def drain(self, side, s):
        """An iron grating in the gutter."""
        x = side * (KERB_X - .22); self.solid(quads([((x - .19, s - .3, .003), (x + .19, s - .3, .003), (x + .19, s + .3, .003), (x - .19, s + .3, .003))]), 'plain_soot', dens=1)
        for k in np.linspace(-.27, .27, 9): self.box((x, s + k, .002), (.36, .026, .007), 'plain_iron', skip='z', dens=.8)
        for k in (-.19, .19): self.box((x + k, s, .002), (.03, .6, .009), 'plain_iron', skip='z', dens=.8)

    def litter(self, side, n=46):
        """Dry leaves and a few scraps of paper, blown together along the kerb and the foot of the wall."""
        R = self.R; m = R.random(n) < .6; x = np.where(m, KERB_X - np.abs(R.normal(0, .16, n)) - .03, WALL_X - np.abs(R.normal(0, .12, n)) - .06); z = np.where(m, .0, WALK_Z)
        heap = R.uniform(1, LENGTH - 1, 6); y = np.clip(heap[R.integers(0, 6, n)] + R.normal(0, .8, n), .3, LENGTH - .3); q = []; t = R.uniform(0, 6.283, n); k = R.uniform(.028, .05, n); paper = R.random(n) < .1
        for i in range(n):
            u = np.array([math.cos(t[i]), math.sin(t[i]), 0]) * k[i] * (1.7 if paper[i] else 1); v = np.array([-u[1], u[0], 0]) * (.7 if paper[i] else .6); c = np.array([side * x[i], y[i], z[i] + .006]); up = np.array([0, 0, R.uniform(.002, .014)])
            q.append((c - u, c + v + up, c + u, c - v + up) if not paper[i] else (c - u - v, c + u - v + up, c + u + v, c - u + v))
        P = quads(q); f = flat_normals(P)[:, 0, 2] < 0; P[f] = P[f][:, ::-1]; pp = np.r_[paper, paper]
        U = quads([((.755 + .24 * (i % 3) * .3, .1, 0), (.86, .3, 0), (.95, .9, 0), (.8, .8, 0)) for i in range(n)])[:, :, :2]; N = np.zeros_like(P); N[:] = (0, 0, 1)
        for w, cell in ((~pp, 'leaf'), (pp, 'plain_white')):
            if w.any(): i = np.r_[np.arange(n), np.arange(n)][w]; L = np.zeros((w.sum(), 3, 2)); L[:] = np.array([(0, 0), (.04, 0), (0, .04)]); uv, mt = self.cell_uv(U[w], cell); self.add(P[w], N[w], uv, mt, isl=np.unique(i, return_inverse=True)[1], L=L, note='plants')

    # ---- high up ------------------------------------------------------------------
    def hang(self, a, b, sag, n=10):
        t = np.linspace(0, 1, n); a, b = np.array(a, float), np.array(b, float); p = a + (b - a) * t[:, None]; p[:, 2] -= 4 * sag * t * (1 - t); return p

    def wire(self, s0, z0, s1, z1, sag=.35, r=.012): self.tube(self.hang((-WALL_X, s0, z0), (WALL_X, s1, z1), sag), r, 'plain_cable', 3, .3)

    def bulbs(self, s0, z0, s1, z1, sag=.45, n=13, watt=7):
        p = self.hang((-WALL_X, s0, z0), (WALL_X, s1, z1), sag, 14); self.tube(p, .009, 'plain_cable', 3, .3); q = self.hang((-WALL_X, s0, z0), (WALL_X, s1, z1), sag, n + 2)[1:-1]
        for c in q:
            self.cylinder(c - (0, 0, .085), .02, .075, 'plain_cable', 6, .016, False, note='bulbs'); self.ball(c - (0, 0, .125), .043, 'glow_bulb')
        for i in range(0, n, 2): self.lamp(q[i] - (0, 0, .18), AMBER, watt * 2, False, .05)

    def ball(self, c, r, cell, seg=8, rings=5):
        t, f = np.linspace(0, 2 * math.pi, seg + 1), np.linspace(0, math.pi, rings + 1); v = np.array([[(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)) for b in t] for a in f]); q = []
        for i in range(rings):
            for k in range(seg): q.append((v[i, k], v[i + 1, k], v[i + 1, k + 1], v[i, k + 1]))
        N = quads(q); ok = np.linalg.norm(np.cross(N[:, 1] - N[:, 0], N[:, 2] - N[:, 0]), axis=1) > 1e-6; N = N[ok]; P = N * r + np.array(c)
        U, m = self.cell_uv(N[:, :, :2] * .3 + .5, cell); self.add(P, N, U, m, isl=np.zeros(len(P), int), L=np.zeros((len(P), 3, 2)), note='bulbs')

    def laundry(self, s0, z0, s1, z1, things, sag=.3):
        """A washing line. things: (place 0..1 on the line, kind, colour 0..7)."""
        line = self.hang((-WALL_X, s0, z0), (WALL_X, s1, z1), sag, 41); self.tube(line[::3], .007, 'plain_cream', 3, .3); along = lambda t: np.array([np.interp(t * 40, np.arange(41), line[:, k]) for k in range(3)])
        for t, kind, col in things:
            w, h = {'shirt': (.62, .72), 'sheet': (1.45, .95), 'towel': (.55, .9), 'trousers': (.44, 1.0), 'sock': (.12, .3)}[kind]; nu, nv = 10, 8; g = {}; ph = self.R.uniform(0, 6)
            for i in range(nu + 1):
                for j in range(nv + 1):
                    u, v = i / nu, j / nv; a = u - .5; c = along(t + a * w / 10.8)
                    if kind == 'shirt': k = 1.0 if v < .42 else .62; a *= k; dz = -v * h - (abs(a) * .28 if v < .42 else 0)          # sleeves on top, body below
                    elif kind == 'trousers': dz = -v * h; a *= 1 - .18 * v
                    else: dz = -v * h
                    wave = (.035 + .06 * v) * math.sin(u * 7 + ph + v * 1.5) + .05 * v * math.sin(ph * 2 + v * 3)
                    g[i, j] = np.array([along(t)[0] + a * w, c[1] + wave, c[2] + dz])
            q, uv = [], []
            for i in range(nu):
                for j in range(nv):
                    if kind == 'trousers' and j > 2 and i in (4, 5): continue
                    q.append((g[i, j + 1], g[i + 1, j + 1], g[i + 1, j], g[i, j]))
                    uv.append([((x / nu * .94 + .03 + col % 4) / 4, (1.97 - y / nv * .94 - col // 4) / 2, 0) for x, y in ((i, j + 1), (i + 1, j + 1), (i + 1, j), (i, j))])
            P, U = quads(q), quads(uv)[:, :, :2]
            N = np.stack([np.zeros(P.shape[:2]), -np.ones(P.shape[:2]), np.zeros(P.shape[:2])], -1); fn = flat_normals(P)
            key = np.round(P.reshape(-1, 3) * 1000).astype(int); _, inv = np.unique(key, axis=0, return_inverse=True); acc = np.zeros((inv.max() + 1, 3)); np.add.at(acc, inv.ravel(), fn.reshape(-1, 3)); N = acc[inv.ravel()].reshape(P.shape); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
            U, m = self.cell_uv(U, 'cloth'); self.add(P, N, U, m, dens=.8, note='laundry'); self.add(P[:, ::-1] + N[:, ::-1] * -.002, -N[:, ::-1], U[:, ::-1], m, dens=.8, note='laundry')

    # ---- roofs ----------------------------------------------------------------------
    def chimney(self, side, s, h, high=1.5, pots=2, wall='al_soot', inset=.5):
        x = side * (WALL_X + inset); w = .42 + .3 * (pots - 1); self.box((x, s, h - .1), (.55, w, high), wall, dens=.35, skip='z', note='roof'); self.box((x, s, h - .1 + high), (.68, w + .13, .1), 'f_trim', 3, dens=.3, note='roof')
        for i in range(pots): self.cylinder((x, s + (i - (pots - 1) / 2) * .34, h + high), .11, .42, 'plain_terracotta', 9, .085, True, .3, 'roof')

    def aerial(self, side, s, h, high=2.2, inset=.4):
        x = side * (WALL_X + inset); self.tube([(x, s, h - .2), (x, s, h + high)], .016, 'plain_zinc', 4, .25, 'roof'); self.tube([(x, s - .7, h + high - .1), (x, s + .7, h + high - .1)], .011, 'plain_zinc', 3, .25, 'roof')
        for i in range(7): k = .16 + .03 * i; self.tube([(x - k, s - .62 + i * .2, h + high - .1), (x + k, s - .62 + i * .2, h + high - .1)], .006, 'plain_zinc', 3, .2, 'roof')

    def tank(self, side, s, h, inset=2.0, r=.95):
        """A wooden water tank on iron legs."""
        x = side * (WALL_X + inset)
        for a in (-1, 1):
            for b in (-1, 1): self.box((x + a * .6, s + b * .6, h - .1), (.09, .09, 1.4), 'plain_iron', dens=.2, note='roof')
        self.box((x, s, h + 1.25), (1.6, 1.6, .1), 'planks', 2, dens=.25, note='roof')
        for i in range(2): self.cylinder((x, s, h + 1.35 + i * .8), r, .8, 'planks', 18, None, False, .3, 'roof')
        for z in (.15, .8, 1.45): self.cylinder((x, s, h + 1.35 + z), r + .012, .05, 'plain_iron', 18, None, False, .2, 'roof')
        self.cylinder((x, s, h + 2.95), r + .12, .7, 'corrugated', 18, .02, False, .3, 'roof')

    def vent(self, side, s, h, high=.9, r=.13, inset=.6):
        x = side * (WALL_X + inset); self.cylinder((x, s, h - .1), r, high, 'plain_zinc', 10, None, False, .3, 'roof'); self.cylinder((x, s, h - .1 + high + .06), r * 1.6, .16, 'plain_zinc', 10, .02, False, .3, 'roof')

    def dish(self, side, s, z):
        """A satellite dish on the wall."""
        c = np.array([side * (WALL_X - .42), s, z]); R0 = np.array([-side * .5, .75, .42]); R0 /= np.linalg.norm(R0); a = np.cross(R0, (0, 0, 1)); a /= np.linalg.norm(a); b = np.cross(a, R0); t = np.linspace(0, 2 * math.pi, 15); q = []
        for r0, r1 in ((0, .17), (.17, .32)):
            ring = lambda r, k: c + r * (math.cos(t[k]) * a + math.sin(t[k]) * b) + R0 * r * r * .9
            for k in range(14): q.append((ring(r0, k), ring(r1, k), ring(r1, k + 1), ring(r0, k + 1)))
        P = quads(q); P = P[np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-8]; self.solid(P, 'plain_plastic', dens=.6); self.solid(P[:, ::-1] - R0 * .004, 'plain_plastic', dens=.6)
        self.tube([(side * WALL_X, s, z - .12), c - R0 * .02 + np.array([0, 0, -.1]), c - R0 * .02], .018, 'plain_zinc', 4); self.tube([c - b * .3, c + R0 * .36 - b * .06], .01, 'plain_zinc', 3); self.box(c + R0 * .37 - b * .06 - np.array([0, 0, .03]), (.06, .06, .07), 'plain_cable')

    # ---- ground -----------------------------------------------------------------------
    def ground(self):
        """Cobbles, kerbs and pavements. The cobble picture is cut along its own joints and shifted, so it never lines up twice."""
        T = WALLS['al_road'][1]; cuts = np.array([1 - 891 / 1024, 1 - 550 / 1024, 1 - 209 / 1024]) * T; edges = np.unique(np.r_[0, [c + T * k for k in range(round(LENGTH / T)) for c in cuts], LENGTH]); q, uv = [], []
        for a, b in zip(edges[:-1], edges[1:]):
            # First and last strip are the same everywhere, so pieces join without a jump in the pattern.
            d = 0.0 if a == 0 or b == LENGTH else self.R.random(); f = 1 if a == 0 or b == LENGTH or self.R.random() < .5 else -1
            q.append(((-KERB_X, a, 0), (KERB_X, a, 0), (KERB_X, b, 0), (-KERB_X, b, 0))); uv.append(((-KERB_X * f / T + d, a / T, 0), (KERB_X * f / T + d, a / T, 0), (KERB_X * f / T + d, b / T, 0), (-KERB_X * f / T + d, b / T, 0)))
        P = quads(q); self.add(P, flat_normals(P), quads(uv)[:, :, :2], 'al_road', big=('road', P[:, :, [1, 0]]), note='ground')
        for side in (-1, 1):
            k = .025; prof = [(KERB_X, 0), (KERB_X + .012, WALK_Z - k), (KERB_X + k + .008, WALK_Z - .004), (KERB_X + .16, WALK_Z), (KERB_X + .166, WALK_Z - .008), (KERB_X + .172, WALK_Z), (WALL_X + .75, WALK_Z)]
            d = np.r_[0, np.cumsum([math.dist(prof[i], prof[i + 1]) for i in range(len(prof) - 1)])]
            for i in range(len(prof) - 1):
                (x0, z0), (x1, z1) = prof[i], prof[i + 1]; q = ((side * x0, 0, z0), (side * x0, 24, z0), (side * x1, 24, z1), (side * x1, 0, z1)); P = quads([q if side < 0 else q[::-1]]); s = P[:, :, 1]
                e = np.interp(np.abs(P[:, :, 0]) + P[:, :, 2] * 1e-6, [p[0] for p in prof], d)
                if i == 0: e = np.where(P[:, :, 2] > .001, d[1], d[0])
                U = np.stack([s / 2, e / 2 + .02], -1) if i < 4 else np.stack([(np.abs(P[:, :, 0]) - KERB_X) / 2 + .1 * side, s / 2], -1)
                N = flat_normals(P); self.add(P, N, U, 'al_pave', big=(f'walk{side}', np.stack([s, e], -1)), note='ground')
            self.litter(side)


def tilt_x(deg):
    a = math.radians(deg); return [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]


# ================================================================== the pieces
WHITE = {'a_objects': 'a_objects_white', 'a_trim1': 'a_trim1_grey', 'a_trim2': 'a_trim2_white'}
GREEN = {'a_objects': 'a_objects_green', 'a_trim1': 'a_trim1_grey'}
GREY = {'a_trim1': 'a_trim1_grey'}
DARKW = {'f_windows': 'f_windows_dark'}


def chunk_1(c):
    """Arched brick warehouse with a fire escape, an ochre house, a mossy workshop."""
    h = c.building(-1, 0, 3, 'F', 'al_brick', ['garage', 'door2'], [['L2:work', 'M2', 'L2'], ['L2', 'M2:stock', 'L2:sheer']], doors={'f_garage': 'f_garage_blue'}, lit=.4, top=.4)
    c.chimney(-1, 2.0, h, 1.3, 2, 'al_brick'); c.vent(-1, 5.5, h)
    h2 = c.building(-1, 9, 3, 'A', 'al_ochre', ['L3:living', 'doorB', 'S3:kitchen'], [['L2:sheer', 'S2', 'L2:cat']], GREEN, mezz=.35, top=.35, lit=.5)
    c.chimney(-1, 16.5, h2, 1.2, 3); c.aerial(-1, 11, h2)
    h3 = c.building(-1, 18, 2, 'F', 'al_factory', ['shutwg', 'door'], [['D1', 'S1:stairs'], ['D1:blinds', 'S1']], DARKW, top=.6, doors={'f_doors': 'f_doors_green'}, lit=.5, crown='plain')
    r1 = c.building(1, 0, 2, 'F', 'al_moss', ['M1:work', 'garage_door2'][0:1] + ['rec'], [['L1:stock', 'L1']], DARKW, top=.7, crown='plain', doors={'f_doors': 'f_doors_red'})
    r2 = c.building(1, 6, 4, 'F', 'al_red', ['garage_door', 'shutdg', 'L1:work'], [['L1', 'L1:blinds', 'M1', 'L1:reading'], ['M1:sheer', 'L1', 'M1', 'L1']], top=.45, doors={'f_doors': 'f_doors_green'}, lit=.45)
    c.tank(1, 9.5, r2); c.chimney(1, 16, r2, 1.4, 2, 'al_red')
    r3 = c.building(1, 18, 2, 'A', 'al_salmon', ['D3:bedroom', 'doorA2'], [['D2:living', 'S2:dark_curtain']], WHITE, top=.3, mezz=.2)
    c.aerial(1, 20, r3, 1.8)
    c.escape(-1, 4.6, [3.2, 6.2]); c.lantern(-1, 9.25, 2.7, 56); c.lantern(1, 18.2, 2.75, 52); c.bulkhead(1, 4.5, 3.0, 30); c.bulkhead(1, 11.0, 3.02, 30); c.bulkhead(-1, 22.5, 2.75, 24, live=False)
    c.downpipe(-1, 9.0, h2 - .75); c.downpipe(1, 6.0, r1); c.downpipe(1, 18.0, r3 - .75); c.downpipe(-1, 18.02, h2 - .75)
    c.aircon(1, 12.12, 4.0); c.aircon(1, 14.88, 4.05, False); c.aircon(-1, 21.3, 6.6); c.dish(-1, 14.7, 5.1)
    c.cable(1, [(6.1, 3.6), (11.4, 3.55), (11.5, 3.4), (11.5, 2.2)]); c.cable(1, [(6.1, 3.66), (17.8, 3.62)]); c.on_wall('power_box', 1, 11.5, 1.95); c.on_wall('power_door', 1, 11.66, 1.95, .04)
    c.cable(-1, [(9.2, 3.4), (13, 3.36), (17.9, 3.4)]); c.on_wall('camera', 1, 17.2, 3.45, .3)
    c.poster(-1, 13.05, 1.75, 'lost', .5, 2); c.poster(1, 5.55, 1.7, 'gig', .7, -1); c.poster(-1, 7.62, 2.0, 'park', .24)
    c.can(-1, 10.6); c.can(-1, 11.25, .4, True, False); c.bags(-1, 9.9, 2); c.crates(1, 16.8, 4, swap={'crate': 'crate_blue'}); c.boxes(1, 5.2, 3); c.planter(-1, 17.0); c.pot(1, 19.0); c.pot(1, 23.2, tall=1.7)
    c.tyres(1, 1.0, 3); c.put('barrel', 1, 1.75, .42, swap={'barrel': 'barrel_red'}); c.plank(-1, 20.9, 2.1); c.plank(-1, 21.15, 1.8, 7, .14); c.utility(-1, 8.55)
    c.weeds(-1, 9.5, 17.5, 22); c.weeds(1, 12, 23, 18); c.manhole(-.9, 7.3); c.drain(-1, 15); c.drain(1, 4.0)
    c.bulbs(3, 6.6, 7.5, 6.9); c.bulbs(12, 6.7, 8.5, 6.9); c.wire(13.5, 6.6, 16.5, 7.2); c.wire(21, 8.6, 20, 6.7, .5)


def chunk_2(c):
    """Cream house with laundry, dark brick works, damaged plaster."""
    a = c.building(-1, 0, 2, 'A', 'al_damaged', ['doorA', 'L3:kitchen'], [['S2:bedroom', 'L2'], ['S2', 'L2:sheer']], WHITE, top=.3)
    b = c.building(-1, 6, 4, 'F', 'al_brown', ['shutdg', 'garage', 'M1:stock'], [['L1:work', 'L1', 'L1:stock', 'M1']], DARKW, top=1.0, mezz=.5, doors={'f_garage': 'f_garage_rust'}, crown='plain')
    d = c.building(-1, 18, 2, 'F', 'al_brick', ['M2:work', 'door2'], [['M2', 'L2:living'], ['M2:reading', 'L2']], top=.4, doors={'f_doors': 'f_doors_green'})
    e = c.building(1, 0, 3, 'F', 'al_soot', ['door', 'garage'], [['M2', 'L2:work', 'L2'], ['M2:stairs', 'L2', 'L2:sheer']], top=.5, doors={'f_doors': 'f_doors_red', 'f_garage': 'f_garage_blue'})
    f = c.building(1, 9, 3, 'A', 'al_cream', ['S3', 'doorB', 'L3:cat'], [['L2:living', 'S2:kitchen', 'L2']], GREEN, mezz=.15, top=.25, lit=.6)
    g = c.building(1, 18, 2, 'F', 'al_brown', ['shutwg', 'rec'], [['D1', 'M1:blinds']], top=.8)
    c.chimney(-1, 3, a, 1.2, 2); c.tank(-1, 10, b, 2.2); c.chimney(1, 5, e, 1.5, 3, 'al_soot'); c.aerial(1, 14.5, f); c.chimney(1, 10.3, f, 1.1, 2); c.vent(1, 20, g); c.aerial(-1, 20.5, d, 1.6)
    c.escape(1, 5.2, [3.2, 6.2]); c.lantern(1, 9.3, 2.7, 56); c.lantern(-1, 6.25, 2.8, 54); c.bulkhead(-1, 7.5, 2.95, 26); c.bulkhead(-1, 22.5, 2.75, 28); c.bulkhead(1, 22.5, 3.0, 30); c.bulkhead(1, 1.5, 2.75, 24, live=False)
    c.downpipe(-1, 5.98, a - .75); c.downpipe(-1, 18, b); c.downpipe(1, 9, f - .75); c.downpipe(1, 18, f - .75); c.gutter(-1, 6.2, 17.8, b - .15)
    c.aircon(-1, 12, 4.6); c.aircon(-1, 15.15, 4.65, False); c.dish(1, 14.9, 5.0); c.aircon(1, 21.25, 3.75)
    c.cable(-1, [(6.3, 3.35), (17.7, 3.3)]); c.cable(-1, [(6.3, 3.42), (14.4, 3.4), (14.5, 3.2), (14.5, 2.1)]); c.on_wall('power_box', -1, 14.5, 1.85); c.on_wall('power_door', -1, 14.34, 1.85, .04); c.cable(1, [(9.3, 3.3), (17.7, 3.25), (23.8, 3.3)])
    c.poster(1, 14.1, 1.7, 'beware', .22); c.poster(-1, 9.7, 1.75, 'gig', .72, 2); c.poster(-1, 8.5, 1.6, 'lost', .48, -3); c.poster(1, 8.45, 2.1, 'bell', .22)
    c.can(1, 10.4, rust=True); c.bags(1, 11.1, 2); c.planter(1, 16.6, dry=.02); c.pot(1, 13.05, scale=1.1, r=.2); c.pot(1, 12.0, scale=1.5, r=.3); c.boxes(-1, 15.0, 3); c.put('hand_truck', -1, 16.0, .3, 0, tilt=np.array(tilt_x(-8)))
    c.utility(-1, 17.4); c.crates(-1, 19.0, 3); c.put('chest', -1, 20.1, .3, 0); c.put('chest_lid', -1, 20.1, .3, 0); c.put('barrel', 1, 18.6, .4); c.put('barrel', 1, 19.35, .43, swap={'barrel': 'barrel_red'}); c.tyres(1, 3.2, 2)
    c.put('cat_statue', 1, 14.9, .2, 25, 1.35); c.weeds(1, 9, 17.6, 24); c.weeds(-1, .5, 5.5, 14); c.ivy(-1, 3.0, 5.9, .2, 6.5, 1000)
    c.manhole(1.1, 16.4, 60); c.drain(1, 7); c.drain(-1, 20)
    c.laundry(13.0, 6.55, 13.6, 6.7, [(.2, 'sheet', 0), (.36, 'shirt', 1), (.45, 'towel', 3), (.55, 'shirt', 2), (.66, 'trousers', 7), (.78, 'sheet', 6)]); c.bulbs(4.5, 6.7, 9, 6.6); c.wire(10, 6.4, 9.2, 6.9, .4); c.bulbs(18.2, 6.8, 20.5, 6.7, .5)


def chunk_3(c):
    """Red brick on both sides, tall windows, an ivy wall."""
    a = c.building(-1, 0, 4, 'F', 'al_red', ['L1:blinds', 'door', 'shutwg', 'M1'], [['L1', 'M1:stock', 'L1:living', 'M1'], ['L1:sheer', 'M1', 'L1', 'M1:reading']], DARKW, top=.5, doors={'f_doors': 'f_doors_red'})
    b = c.building(-1, 12, 2, 'A', 'al_moss', ['S3:kitchen', 'doorA2'], [['L2', 'L2:bedroom']], WHITE, mezz=.4, top=.2)
    d = c.building(-1, 18, 2, 'F', 'al_soot', ['garage'], [['L2:work', 'M2']], top=.9, mezz=.3)
    e = c.building(1, 0, 2, 'A', 'al_ochre', ['doorB', 'D3:reading'], [['L2:living', 'D2'], ['L2', 'D2:sheer']], GREY, top=.3)
    f = c.building(1, 6, 3, 'F', 'al_multi', ['rec2', '-', 'shutdg'], [['L1:stock', 'M1', 'L1']], DARKW, top=1.1, mezz=.4, doors={'f_doors': 'f_doors_green'}, crown='plain')
    g = c.building(1, 15, 3, 'F', 'al_red', ['garage_door', 'M1:work'], [['M1', 'L1:blinds', 'M1:cat'], ['M1:stairs', 'L1', 'M1']], top=.4)
    c.chimney(-1, 3, a, 1.4, 3, 'al_red'); c.vent(-1, 9, a); c.chimney(-1, 13, b, 1.3, 2); c.tank(-1, 21, d); c.aerial(1, 2, e); c.chimney(1, 14.3, f, 1.7, 2, 'al_multi'); c.aerial(1, 21, g, 1.7)
    c.lantern(-1, 11.85, 2.75, 56); c.lantern(1, 6.1, 2.75, 54); c.bulkhead(-1, 4.5, 2.75, 30); c.bulkhead(1, 7.5, 3.02, 28); c.bulkhead(1, 20.0, 3.02, 30); c.bulkhead(-1, 21.0, 3.0, 24, live=False)
    c.downpipe(-1, 12.05, b - .75); c.downpipe(1, 6.0, f); c.downpipe(1, 15, f); c.downpipe(-1, 18, b - .75); c.gutter(1, 6.2, 14.8, f - .12)
    c.aircon(-1, 5.85, 4.05); c.aircon(-1, 8.9, 4.0, False); c.aircon(1, 11.9, 4.4); c.dish(1, 2.9, 5.4); c.aircon(1, 21.15, 3.95)
    c.cable(-1, [(.4, 3.32), (11.6, 3.3)]); c.cable(-1, [(3.0, 3.38), (8.9, 3.38), (9.0, 3.2), (9.0, 2.2)]); c.on_wall('power_box', -1, 9.0, 1.9); c.on_wall('power_door', -1, 8.84, 1.9, .04); c.cable(1, [(6.2, 3.5), (14.8, 3.46)]); c.on_wall('camera', -1, 11.2, 3.5, .3)
    c.ivy(1, 9.1, 12.0, .2, 4.9, 1300); c.ivy(1, 10, 12.4, .2, 3.4, 500, .3); c.poster(-1, 5.6, 1.7, 'lost', .5, 3); c.poster(1, 16.1, 1.75, 'park', .24); c.poster(-1, 10.55, 1.7, 'no24', .2)
    c.can(-1, 5.65, rust=True); c.can(-1, 6.3); c.bags(-1, 7.0, 2); c.boxes(1, 14.4, 4); c.planter(1, 3.9); c.planter(-1, 13.4, dry=.3); c.pot(-1, 17.4, scale=1.4); c.crates(-1, 1.0, 4, swap={'crate': 'crate_blue'}); c.crates(-1, 1.6, 2)
    c.put('barrel', -1, 10.9, .42); c.put('trashbag', 1, 23.3, .4); c.utility(1, 8.75); c.plank(1, 21.9, 2.3); c.plank(1, 22.12, 2.0, 8, .15); c.tyres(-1, 18.6, 2); c.weeds(-1, 12.3, 17.6, 18); c.weeds(1, .5, 5.5, 14); c.weeds(1, 9, 14, 12)
    c.manhole(.4, 10.5, 100); c.drain(-1, 7); c.drain(1, 18)
    c.bulbs(2, 6.9, 5, 6.7); c.bulbs(8, 6.8, 5, 6.9); c.wire(12, 7.6, 13, 7.0, .5); c.wire(14.5, 6.5, 13.5, 6.6, .4); c.bulbs(17.5, 6.6, 20, 6.8, .5); c.wire(20, 6.6, 18.5, 7.0)


def chunk_4(c):
    """Low garages on the right let the sun in; tall salmon houses on the left."""
    a = c.building(-1, 0, 2, 'F', 'al_factory', ['M1:stock', 'rec'], [['D1:work', 'D1']], top=.8, crown='plain', doors={'f_doors': 'f_doors_green'})
    b = c.building(-1, 6, 3, 'A', 'al_salmon', ['L3:living', 'doorA', 'S3'], [['L2', 'S2:stairs', 'L2:reading'], ['L2:sheer', 'S2', 'L2']], {}, top=.3)
    d = c.building(-1, 15, 3, 'F', 'al_brick', ['shutwg', 'garage'], [['L2', 'L2:blinds', 'M2:stock']], top=.6, mezz=.25, doors={'f_garage': 'f_garage_rust'})
    e = c.building(1, 0, 3, 'F', 'al_brown', ['garage', 'shutdg'], [['L1:work', 'L1', 'M1']], DARKW, top=.3, doors={'f_garage': 'f_garage_blue'})
    f = c.building(1, 9, 3, 'F', 'al_moss', ['door2', 'M1:stock', 'shutw'], [['M1', 'M1:blinds', 'M1']], DARKW, top=.4, crown='plain', doors={'f_doors': 'f_doors_red'})
    g = c.building(1, 18, 2, 'A', 'al_salmon', ['S3:cat', 'doorB'], [['L2:kitchen', 'L2'], ['L2', 'L2:bedroom']], WHITE, top=.2)
    c.chimney(-1, 7, b, 1.2, 2); c.aerial(-1, 12, b); c.vent(-1, 2, a); c.chimney(-1, 22.5, d, 1.3, 2, 'al_brick'); c.vent(1, 4, e); c.aerial(1, 7.5, e, 2.4); c.chimney(1, 12, f, 1.0, 1); c.chimney(1, 19, g, 1.2, 3)
    c.escape(-1, 10.6, [3.2, 6.2]); c.lantern(-1, 6.2, 2.7, 56); c.lantern(1, 17.8, 2.7, 56); c.bulkhead(-1, 4.5, 3.02, 28); c.bulkhead(1, 7.5, 3.0, 28); c.bulkhead(1, 10.5, 2.75, 30); c.bulkhead(-1, 21.0, 3.05, 26, live=False)
    c.downpipe(-1, 6, a); c.downpipe(-1, 15, d); c.downpipe(1, 9, f); c.downpipe(1, 18, f); c.gutter(1, 9.2, 17.8, f - .15); c.gutter(1, .2, 8.8, e - .4)
    c.aircon(1, 12.0, 3.95); c.aircon(1, 15.0, 3.95); c.aircon(-1, 3.0, 5.98, False); c.dish(-1, 11.9, 5.3); c.dish(1, 21.0, 5.2)
    c.cable(1, [(.3, 3.34), (8.8, 3.3), (17.6, 3.36)]); c.cable(1, [(9.3, 3.4), (13.5, 3.4), (13.55, 3.2), (13.55, 2.2)]); c.on_wall('power_box', 1, 13.55, 1.95); c.on_wall('power_door', 1, 13.71, 1.95, .04); c.cable(-1, [(15.2, 3.4), (23.8, 3.34)])
    c.poster(1, 11.65, 1.75, 'gig', .7, 2); c.poster(1, 8.75, 1.7, 'lost', .5, -2); c.poster(-1, 17.75, 2.1, 'bell', .22); c.poster(-1, 11.0, 1.6, 'no24', .2)
    c.can(1, 12.4); c.can(1, 15.0, .4, False, False); c.bags(1, 14.3, 2); c.boxes(-1, 1.0, 3); c.crates(1, 6.7, 3); c.planter(-1, 12.9); c.planter(-1, 7.4, dry=.02); c.pot(1, 19.0, scale=1.5, r=.3); c.pot(1, 20.3, scale=1.1, r=.2)
    c.put('barrel', -1, 15.5, .42, swap={'barrel': 'barrel_red'}); c.put('barrel', -1, 17.4, .42); c.put('chest', 1, 17.0, .32, 5); c.put('chest_lid', 1, 17.0, .32, 5); c.tyres(-1, 2.2, 4); c.hydrant(1, 8.95, .9); c.utility(-1, 14.6)
    c.weeds(-1, 6.5, 14.5, 20); c.weeds(1, 11, 17.6, 16); c.manhole(-1.4, 13.0, 10); c.drain(-1, 9); c.drain(1, 21); c.ivy(-1, 13.0, 14.9, .2, 5.0, 650)
    c.bulbs(4.5, 6.6, 1.5, 6.5); c.bulbs(4.5, 6.6, 7.5, 6.5); c.wire(9, 7.4, 10.5, 6.6, .5); c.bulbs(16.5, 6.8, 13, 6.6); c.wire(19, 6.8, 20.5, 7.4, .5)


def chunk_5(c):
    """Damaged plaster shops, a big brown works with a sign, cream house with flower boxes."""
    a = c.building(-1, 0, 3, 'A', 'al_cream', ['L3:sheer', 'S3', 'doorA'], [['L2', 'S2:cat', 'L2:living']], WHITE, mezz=.3, top=.3, lit=.6)
    b = c.building(-1, 9, 2, 'F', 'al_damaged', ['shutdg', 'L1:stock'], [['L1:blinds', 'L1'], ['M1', 'M1:stairs']], DARKW, top=.6, crown='plain')
    d = c.building(-1, 15, 3, 'F', 'al_brown', ['garage_door', 'shutw'], [['D1', 'D1:work', 'M1']], top=.9, doors={'f_doors': 'f_doors_red'})
    e = c.building(1, 0, 2, 'F', 'al_brick', ['shutwg', 'door2'], [['L2:reading', 'M2'], ['L2', 'M2:sheer']], top=.45)
    f = c.building(1, 6, 4, 'F', 'al_brown', ['M1:work', 'garage', 'rec'], [['L1', 'L1:stock', 'L1:work', 'M1']], DARKW, top=1.2, mezz=.2, crown='plain', doors={'f_doors': 'f_doors_green', 'f_garage': 'f_garage_rust'})
    g = c.building(1, 18, 2, 'A', 'al_damaged', ['doorA', 'S3:bedroom'], [['D2:living', 'S2']], GREEN, mezz=.5, top=.3)
    c.chimney(-1, 1.5, a, 1.2, 3); c.aerial(-1, 7, a); c.chimney(-1, 10, b, 1.4, 1); c.tank(-1, 19, d); c.chimney(1, 1.2, e, 1.3, 2, 'al_brick'); c.vent(1, 9, f); c.vent(1, 10, f, .7); c.aerial(1, 16.5, f); c.chimney(1, 22.5, g, 1.2, 2)
    c.lantern(1, 6.2, 2.75, 56); c.lantern(-1, 15.1, 2.75, 54); c.bulkhead(1, 4.5, 2.75, 30); c.bulkhead(1, 16.5, 3.05, 30); c.bulkhead(-1, 10.5, 3.0, 28); c.bulkhead(-1, 19.7, 3.05, 24, live=False)
    c.downpipe(-1, 9, a - .75); c.downpipe(-1, 15, d); c.downpipe(1, 6, f); c.downpipe(1, 18, g - .75); c.gutter(1, 6.2, 17.8, f - .15); c.gutter(-1, 15.2, 23.8, d - .36)
    c.aircon(1, 9.0, 4.3); c.aircon(1, 12.0, 4.3, False); c.aircon(-1, 12.0, 4.05); c.aircon(-1, 21.25, 4.0); c.dish(-1, 5.75, 5.3)
    c.cable(1, [(6.3, 3.4), (17.7, 3.36)]); c.cable(1, [(6.3, 3.46), (8.9, 3.44), (9.0, 3.2), (9.0, 2.2)]); c.on_wall('power_box', 1, 9.0, 1.95); c.on_wall('power_door', 1, 9.16, 1.95, .04); c.cable(-1, [(9.2, 3.35), (14.8, 3.3)]); c.cable(-1, [(15.3, 3.45), (23.7, 3.4)])
    c.poster(1, 15.2, 1.75, 'gig', .7, -2); c.poster(-1, 11.72, 1.7, 'lost', .48, 2); c.poster(1, 10.15, 2.1, 'park', .24); c.poster(-1, 8.6, 1.7, 'beware', .2)
    c.planter(-1, 1.6, dry=0); c.planter(-1, 5.0, dry=0); c.pot(-1, 3.1, scale=1.4, r=.28); c.can(1, 8.0, rust=True); c.can(1, 14.6); c.bags(1, 13.9, 3); c.crates(-1, 14.2, 4); c.crates(-1, 13.6, 2, swap={'crate': 'crate_blue'}); c.boxes(-1, 22.6, 4)
    c.put('barrel', 1, 17.4, .42); c.tyres(1, 1.2, 3); c.put('hand_truck', -1, 21.3, .3, 0, tilt=np.array(tilt_x(-8))); c.utility(1, 5.55); c.pot(1, 20.6, scale=1.3); c.pot(1, 21.1, scale=1.0, r=.18); c.plank(1, 12.75 + 1.2, 2.0, 8, .16)
    c.weeds(-1, .5, 8.5, 20); c.weeds(1, 18.3, 23.6, 16); c.manhole(1.5, 5.2, 45); c.drain(1, 12); c.drain(-1, 18); c.ivy(1, 21.0, 23.8, .2, 4.4, 800)
    c.laundry(5.2, 6.75, 4.2, 6.9, [(.24, 'towel', 4), (.33, 'towel', 5), (.47, 'sheet', 2), (.62, 'shirt', 0), (.71, 'shirt', 3), (.8, 'trousers', 2)]); c.bulbs(9.5, 6.8, 12.5, 6.7); c.bulbs(15.5, 6.7, 12.5, 6.7); c.wire(18.5, 6.8, 20, 6.7, .4); c.wire(1.5, 6.6, 2.5, 7.3, .4)


def chunk_6(c):
    """The quiet one: mossy wall with garages, tall multi-colour brick, ochre corner house."""
    a = c.building(-1, 0, 3, 'F', 'al_multi', ['garage', 'door'], [['M1:work', 'M1', 'S1'], ['M1', 'M1:reading', 'S1:stairs']], DARKW, top=.5, crown='plain', doors={'f_doors': 'f_doors_green'})
    b = c.building(-1, 9, 3, 'F', 'al_moss', ['shutdg', 'M1:blinds', 'shutw'], [['L1', 'L1:stock', 'L1']], DARKW, top=.4)
    d = c.building(-1, 18, 2, 'A', 'al_ochre', ['doorB', 'L3:living'], [['L2:kitchen', 'L2'], ['L2', 'L2:sheer']], GREY, top=.25)
    e = c.building(1, 0, 4, 'F', 'al_soot', ['M2:stock', 'shutwg', 'garage'], [['L2', 'L2:blinds', 'M2', 'L2:work']], top=.8, mezz=.35, doors={'f_garage': 'f_garage_rust'})
    f = c.building(1, 12, 2, 'A', 'al_ochre', ['S3:sheer', 'doorA2'], [['L2:bedroom', 'S2'], ['L2', 'S2:reading']], GREEN, top=.3)
    g = c.building(1, 18, 2, 'F', 'al_soot', ['door', 'L2:work'], [['L2', 'L2:stock']], top=.5, doors={'f_doors': 'f_doors_red'})
    c.chimney(-1, 7.8, a, 1.4, 2, 'al_multi'); c.vent(-1, 11, b); c.aerial(-1, 15, b); c.chimney(-1, 19, d, 1.2, 2); c.tank(1, 4, e); c.chimney(1, 11, e, 1.5, 2, 'al_soot'); c.chimney(1, 13, f, 1.2, 3); c.vent(1, 21, g)
    c.escape(1, 15.2, [3.2, 6.2]); c.lantern(1, 12.1, 2.7, 54); c.lantern(-1, 17.8, 2.75, 56); c.bulkhead(-1, 7.5, 2.8, 30); c.bulkhead(-1, 10.5, 3.0, 26); c.bulkhead(1, 19.5, 2.8, 30); c.bulkhead(1, 9.0, 3.1, 26, live=False)
    c.downpipe(-1, 9, b); c.downpipe(-1, 18, b); c.downpipe(1, 12, e); c.downpipe(1, 18, g); c.gutter(-1, 9.2, 17.8, b - .4)
    c.aircon(-1, 12.0, 3.95); c.aircon(1, 3.0, 4.4); c.aircon(1, 6.1, 4.4, False); c.dish(1, 15.2, 5.2); c.aircon(-1, 5.95, 3.95)
    c.cable(-1, [(9.2, 3.35), (17.7, 3.3)]); c.cable(-1, [(9.2, 3.41), (14.9, 3.4), (15.0, 3.2), (15.0, 2.2)]); c.on_wall('power_box', -1, 15.0, 1.95); c.on_wall('power_door', -1, 14.84, 1.95, .04); c.cable(1, [(.3, 3.5), (11.7, 3.46)]); c.on_wall('camera', 1, 11.5, 3.5, .3)
    c.poster(-1, 11.85, 1.75, 'gig', .7, 2); c.poster(1, 6.15, 1.7, 'lost', .5, -2); c.poster(-1, 17.4, 1.9, 'park', .24); c.poster(1, 20.8, 1.75, 'bell', .2)
    c.can(-1, 14.1); c.can(-1, 14.75, .43, True); c.bags(-1, 13.4, 2); c.planter(1, 13.2, dry=.05); c.pot(-1, 21.0, scale=1.4, r=.28); c.pot(-1, 23.4, scale=1.2); c.boxes(1, 6.4, 3); c.crates(1, 21.0, 4, swap={'crate': 'crate_blue'}); c.crates(1, 21.65, 3)
    c.put('barrel', 1, .9, .42, swap={'barrel': 'barrel_red'}); c.put('barrel', 1, 1.65, .42); c.tyres(1, 2.6, 3); c.utility(-1, 9.35 + .3); c.hydrant(-1, 6.25, .92); c.plank(1, 11.4, 2.2); c.put('chest', -1, 16.5, .32, -6); c.put('chest_lid', -1, 16.5, .32, -6)
    c.put('cat_statue', -1, 20.4, .2, -30, 1.35); c.weeds(1, 12.3, 17.6, 18); c.weeds(-1, 12, 23, 16); c.manhole(-.6, 19.6, 80); c.drain(-1, 3); c.drain(1, 15.5); c.ivy(-1, 15.6, 17.8, .2, 5.6, 900)
    c.bulbs(3, 6.7, 6, 6.9); c.wire(7.5, 7.4, 8.5, 6.8, .5); c.bulbs(11, 6.6, 8.5, 6.8); c.wire(15.5, 6.5, 14, 7.4, .5); c.bulbs(19, 6.8, 21, 6.6, .5)


def chunk_first(c):
    """The vet clinic on the right with its open back door at s = 19, a brick house on the left."""
    a = c.building(-1, 0, 3, 'F', 'al_red', ['shutwg', 'garage'], [['L1:work', 'M1', 'L1:reading'], ['L1', 'M1:sheer', 'L1']], DARKW, top=.5, doors={'f_garage': 'f_garage_blue'})
    b = c.building(-1, 9, 3, 'A', 'al_ochre', ['doorB', 'L3:cat', 'S3:kitchen'], [['L2', 'S2:living', 'L2']], GREEN, mezz=.3, top=.3)
    d = c.building(-1, 18, 2, 'F', 'al_red', ['rec', 'M1:stock'], [['M1', 'L1:blinds']], DARKW, top=.9, crown='plain', doors={'f_doors': 'f_doors_green'})
    c.chimney(-1, 3, a, 1.4, 3, 'al_red'); c.aerial(-1, 13, b); c.chimney(-1, 16.8, b, 1.2, 2); c.vent(-1, 20, d)
    # --- the clinic: 24 m of mint plaster, white frames, cold white light inside
    w, z1 = 'al_mint', WALK_Z + 3.0; door = (18.1, 19.9, WALK_Z, WALK_Z + 2.7); bays = [2.5, 5.5, 8.5, 11.5, 14.5]; vet = lambda: str(c.R.choice(['vet_a', 'vet_b']))
    c.wall_strip(1, 0, 2.5, WALK_Z, z1, w); c.wall_strip(1, 23.5, 24, WALK_Z, z1, w); c.wall_strip(1, 17.5, 20.5, WALK_Z, z1, w, hole=door)
    for s, k in zip(bays + [20.5], ['L3:vet_a', 'S3:vet_b', 'L3:vet_b', 'doorB', 'L3:vet_a', 'S3:vet_a']): clinic_bay(c, s, WALK_Z, k, w)
    m = .45; c.wall_strip(1, 0, 24, z1, z1 + m, w); z2 = z1 + m
    c.wall_strip(1, 0, 2.5, z2, z2 + 3, w); c.wall_strip(1, 23.5, 24, z2, z2 + 3, w)
    for s, k in zip(bays + [17.5, 20.5], ['L2:vet_b', 'S2:vet_a', 'L2:dark_blinds', 'S2:vet_b', 'L2:vet_a', 'S2:vet_b', 'S2:dark_blinds']): clinic_bay(c, s, z2, k, w)
    z3 = z2 + 3; c.wall_strip(1, 0, 24, z3, z3 + .3, w)
    for i in range(8): c.facade('A_cornice_standard_standard_01', 1, i * 3, z2 - .1, w, swap=WHITE); c.facade('A_crown_standard_standard_01', 1, i * 3, z3 + .3, w, swap=WHITE)
    for s0, s1 in ((0, 11.5), (14.5, door[0] - .12), (door[1] + .12, 24)): c.box((WALL_X - .02, (s0 + s1) / 2, WALK_Z), (.05, s1 - s0, .5), 'plain_teal', 3, skip='zX', note='facade')   # painted foot of the wall
    h = z3 + 1.05; c.shell(1, 0, 24, h, w); c.vent(1, 8, h, 1.2, .2); c.vent(1, 9, h, .8, .16); c.chimney(1, 15, h, 1.1, 1, w); c.aerial(1, 3, h)
    hallway(c, door)
    # the sign: a glowing box that sticks out, the letters look up and down the alley
    x, y, zs, sw, sh = WALL_X - .14 - .36, 17.45, 3.05, .72, 1.44
    c.box((x, y, zs), (sw + .07, .19, sh + .07), 'plain_teal', 2, note='sign')
    for k in (-1, 1):
        q = [(x - sw / 2 * -k * -1, y + k * .1, zs + .035)] * 4
        l, r = (x - sw / 2, x + sw / 2) if k < 0 else (x + sw / 2, x - sw / 2); q = [(l, y + k * .098, zs + .035), (r, y + k * .098, zs + .035), (r, y + k * .098, zs + .035 + sh), (l, y + k * .098, zs + .035 + sh)]
        U, mm = c.cell_uv(quads([((0, 0, 0), (.5, 0, 0), (.5, 1, 0), (0, 1, 0))])[:, :, :2] * .994 + .002, 'sign'); P = quads([q]); c.add(P, flat_normals(P), U, mm, note='sign')
        c.lamp((x, y + k * .5, zs + .8), COOL, 9, False, .25)
    for z in (.25, 1.2): c.box((WALL_X - .07, y, zs + z), (.16, .05, .05), 'plain_iron', note='sign')
    c.bulkhead(1, 17.75, 2.62, 34, (1, .8, .56)); c.bulkhead(1, 20.25, 2.62, 34, (1, .8, .56), live=False); c.bulkhead(1, 13.0, 2.8, 26); c.lantern(-1, 9.2, 2.75, 56); c.bulkhead(-1, 19.5, 3.05, 30)
    c.downpipe(1, 12.0 + 2.4, h - .75); c.downpipe(1, .5, h - .75); c.downpipe(-1, 9, b - .75); c.downpipe(-1, 18, b - .75); c.aircon(1, 11.75, 4.4, False); c.aircon(1, 5.75, 4.4, False); c.aircon(-1, 3.2, 4.0); c.dish(-1, 14.6, 5.2)
    c.cable(1, [(.7, 3.2), (12.4, 3.2), (12.5, 3.0), (13, 3.0)]); c.cable(-1, [(9.2, 3.45), (17.7, 3.4)]); c.on_wall('camera', 1, 21.0, 3.3, .3); c.on_wall('camera', 1, 17.05, 3.0, .3)
    c.poster(-1, 11.8, 1.7, 'lost', .5, 2); c.poster(1, 11.75, 1.75, 'bell', .24); c.poster(-1, 21.3, 1.75, 'gig', .7, -2)
    c.can(1, 7.0); c.can(1, 7.65); c.bags(1, 8.35, 2); c.boxes(1, 10.6, 3); c.boxes(1, 21.6, 3); c.planter(-1, 14.0); c.pot(-1, 11.35, scale=1.4); c.crates(-1, 21.6, 3); c.put('barrel', -1, 2.7, .42); c.utility(-1, 17.2); c.pot(1, 16.9, scale=1.5, r=.28, tall=1.6)
    c.weeds(1, 1, 11, 16); c.weeds(-1, 9.5, 17, 16); c.manhole(.8, 11.0, 30); c.drain(1, 6); c.drain(-1, 16)
    c.bulbs(6, 6.7, 9, 6.9); c.bulbs(12, 6.6, 9, 6.9); c.wire(3, 7.4, 4, 6.9, .5); c.wire(16, 6.6, 20, 7.0, .4); c.bulbs(20.5, 6.7, 21.5, 6.6, .5)


def clinic_bay(c, s, z, item, wall):
    k, room = (item.split(':') + ['vet_a'])[:2]
    if k == 'doorB': c.facade('A_wall_door_centered_small_02', 1, s, z, wall); c.facade('A_door_centered_small_02', 1, s, z, wall, swap=WHITE, room=room); return
    c.facade('A_wall_' + KEY[k], 1, s, z, wall); c.facade('A_' + KEY[k], 1, s, z, wall, swap=WHITE, room=room)


def hallway(c, door):
    """A short bright corridor behind the open back door."""
    a, b, z0, z1 = door; x0, x1, h = WALL_X, WALL_X + 4.2, WALK_Z + 2.75; e = .1; D = 1.0
    q = [((x0, b + e, z0), (x1, b + e, z0), (x1, b + e, h), (x0, b + e, h)), ((x1, a - e, z0), (x0, a - e, z0), (x0, a - e, h), (x1, a - e, h)), ((x1, b + e, z0), (x1, a - e, z0), (x1, a - e, h), (x1, b + e, h))]
    P = quads(q); mid = np.array([(x0 + x1) / 2, (a + b) / 2, 1.5]); f = np.einsum('ij,ij->i', flat_normals(P)[:, 0], mid - P.mean(1)) < 0; P[f] = P[f][:, ::-1]; c.solid(P, 'al_tiles', dens=D, note='hall')
    c.solid(quads([((x0 + .012, a - e, z0 + .002), (x1, a - e, z0 + .002), (x1, b + e, z0 + .002), (x0 + .012, b + e, z0 + .002))]), 'al_floor', dens=D, note='hall'); c.solid(quads([((x1, a - e, h), (x0, a - e, h), (x0, b + e, h), (x1, b + e, h))]), 'plain_white', 3, dens=D, note='hall')
    # back of the street wall inside the corridor is never seen; the frame around the opening is
    for s, w in ((a - .06, .12), (b + .06, .12)): c.box((WALL_X + .06, s, z0), (.24, w, 2.7), 'plain_white', 3, dens=.8, note='hall')
    c.box((WALL_X + .06, (a + b) / 2, z1), (.24, b - a + .24, .12), 'plain_white', 3, dens=.8, note='hall'); c.box((WALL_X + .02, (a + b) / 2, z0 - .01), (.3, b - a, .02), 'metal_plate', 1.5, dens=.8, note='hall')
    # double doors at the far end, a strip of light, a skirting board, a bench with boxes
    m = (a + b) / 2
    for k in (-1, 1): c.box((x1 - .03, m + k * .47, z0), (.05, .9, 2.15), 'plain_teal', 3, dens=.8, note='hall'); c.box((x1 - .06, m + k * .3, z0 + 1.35), (.02, .3, .5), 'glow_cool', dens=.5, note='hall'); c.box((x1 - .07, m + k * .1, z0 + 1.0), (.04, .03, .25), 'plain_steel', dens=.5, note='hall')
    for k in (1.0, 2.9): c.box((x0 + k, m, h - .05), (1.2, .32, .05), 'glow_cool', dens=.5, note='hall'); c.lamp((x0 + k, m, h - .3), COOL, 62 if k < 2 else 40, k < 2, .3)
    for s in (a - e + .012, b + e - .012): c.box(((x0 + x1) / 2 + .1, s, z0), (x1 - x0 - .25, .02, .12), 'plain_teal', 3, dens=.5, note='hall')
    # the two door leaves are folded back against the corridor walls
    for s, t in ((a - .055, 1), (b + .055, -1)): c.box((WALL_X + .68, s, z0 + .02), (.9, .05, 2.6), 'plain_white', 3, dens=.8, note='hall'); c.box((WALL_X + .68, s + t * .03, z0 + .1), (.8, .012, .3), 'plain_steel', 2, dens=.6, note='hall'); c.box((WALL_X + 1.02, s + t * .04, z0 + 1.0), (.03, .05, .3), 'plain_steel', dens=.5, note='hall')
    c.box((x1 - .7, b - .2 + .06, z0), (.9, .42, .45), 'plain_cream', 2, dens=.8, note='hall')
    c.piece('cardboard', (x1 - .75, b - .16, z0 + .45 + .2), 80, 1.1)


CHUNKS = {-1: chunk_first, 0: chunk_1, 1: chunk_2, 2: chunk_3, 3: chunk_4, 4: chunk_5, 5: chunk_6}
