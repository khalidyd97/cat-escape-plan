"""Builds the vet's room, its outside wall and their baked light.

blender -b --factory-startup -P tools/build_room.py -- <step> <project folder> <work folder> [size] [samples]
  pictures   two pictures of a cat for the posters (then run make_room_textures.py)
  model      assets/room/room_shell.glb, room_things.glb, room_tray.glb and work/room.blend
  bake       four light pictures per mesh into the work folder: sky, lamps, small lamps, light bounced from the sun
  mix        adds them with the weights in MIX and writes assets/room/*_light.exr (quick, no new bake)

Everything here is written in the game's axes: x right, y up, the cat runs towards -z. The window wall is z = 0.
"""
import json, math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index('--') + 1:]
STEP, ROOT, WORK = ARGS[0], os.path.abspath(ARGS[1]).replace('\\', '/'), os.path.abspath(ARGS[2]).replace('\\', '/')
SIZE = int(ARGS[3]) if len(ARGS) > 3 else 2048
SAMPLES = int(ARGS[4]) if len(ARGS) > 4 else 128
SOURCE = 'D:/cat escpae plan/art_source/'
OUT = ROOT + '/assets/room/'
# How strong each light picture is in the final map
MIX = {'sky': 1.4, 'lamps': 0.75, 'front': 0.0, 'small': 1.3, 'sun': 1.6}
# Try-outs bake every group of lamps alone, the last bake does them together: add the word 'last' to bake and mix
PASSES = ('all', 'sun') if 'last' in ARGS else ('sky', 'lamps', 'small', 'sun')

# ---------------------------------------------------------------- small modelling kit

# metres that one picture covers
SCALE = {'tile': 2.4, 'plaster': 2.6, 'ceiling': 1.2, 'floor': 2.4, 'mint': 2.6, 'steel': 0.9, 'fabric': 0.35, 'glass': 1.0}
ATLAS = json.load(open(WORK + '/atlas.json')) if os.path.exists(WORK + '/atlas.json') else {'print': {}, 'kit': []}


def game_to_blender(v):
    return Vector((v[0], -v[2], v[1]))


class Part:
    """Collects simple shapes into one mesh."""
    def __init__(self, name):
        self.name, self.v, self.f, self.uv, self.m, self.mats = name, [], [], [], [], []
        self.stack = [Matrix.Identity(4)]

    # -- placing: with p.at(x, y, z, turn): ...
    def at(self, x=0, y=0, z=0, yaw=0.0, pitch=0.0, roll=0.0):
        part = self
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, 'Y') @ Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Rotation(math.radians(roll), 4, 'Z')
        class Ctx:
            def __enter__(s): part.stack.append(part.stack[-1] @ m)
            def __exit__(s, *a): part.stack.pop()
        return Ctx()

    def slot(self, name):
        if name not in self.mats: self.mats.append(name)
        return self.mats.index(name)

    def face(self, pts, uvs, mat):
        base = len(self.v)
        t = self.stack[-1]
        self.v += [game_to_blender(t @ Vector(p)) for p in pts]
        self.f.append(list(range(base, base + len(pts)))); self.uv.append(uvs); self.m.append(self.slot(mat))

    def add_bm(self, bm, mat, local, span):
        """Takes a bmesh. mat 'steel' repeats a picture, 'print:white' uses a paint from the sheet. local: placement."""
        base = len(self.v)
        bm.verts.index_update()
        t = self.stack[-1] @ local
        self.v += [game_to_blender(t @ v.co) for v in bm.verts]
        off = local.to_translation()
        kind, _, paint = mat.partition(':')
        slot = self.slot(kind)
        for f in bm.faces:
            n = f.normal; a = [abs(c) for c in n]
            uv = []
            for l in f.loops:
                c = l.vert.co
                if a[1] >= a[0] and a[1] >= a[2]: p = (c.x, c.z)
                elif a[0] > a[2]: p = (c.z, c.y)
                else: p = (c.x, c.y)
                if paint:
                    u0, v0, u1, v1 = ATLAS['print'][paint]; k = 0.88 / max(span, 0.7)
                    p = ((u0 + u1) / 2 + p[0] * k * (u1 - u0), (v0 + v1) / 2 + p[1] * k * (v1 - v0))
                else:
                    if a[1] >= a[0] and a[1] >= a[2]: p = (p[0] + off.x, p[1] + off.z)
                    elif a[0] > a[2]: p = (p[0] + off.z, p[1] + off.y)
                    else: p = (p[0] + off.x, p[1] + off.y)
                    p = (p[0] / SCALE[kind], p[1] / SCALE[kind])
                uv.append(p)
            self.f.append([base + v.index for v in f.verts]); self.uv.append(uv); self.m.append(slot)
        bm.free()

    # -- shapes
    def box(self, c, s, mat, bev=0.004, seg=2, yaw=0.0, pitch=0.0, roll=0.0):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=s, verts=bm.verts)
        bev = min(bev, min(s) * 0.45)
        if bev > 0.0004: bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bev, segments=seg, profile=0.5, affect='EDGES')
        bm.normal_update()
        m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(yaw), 4, 'Y') @ Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Rotation(math.radians(roll), 4, 'Z')
        self.add_bm(bm, mat, m, max(s))

    def lathe(self, c, prof, mat, seg=16, pitch=0.0, roll=0.0, yaw=0.0, sx=1.0, sz=1.0):
        """prof: list of (radius, height) from bottom to top, turned around y."""
        bm = bmesh.new(); rings = []
        for r, y in prof:
            if r < 1e-5: rings.append([bm.verts.new((0, y, 0))])
            else: rings.append([bm.verts.new((math.cos(i / seg * math.tau) * r * sx, y, math.sin(i / seg * math.tau) * r * sz)) for i in range(seg)])
        for a, b in zip(rings, rings[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                if len(a) == 1 and len(b) == 1: continue
                if len(a) == 1: q = [a[0], b[i], b[j]]
                elif len(b) == 1: q = [a[i], b[0], a[j]]
                else: q = [a[i], b[i], b[j], a[j]]
                bm.faces.new(q)
        bm.normal_update()
        m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(yaw), 4, 'Y') @ Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Rotation(math.radians(roll), 4, 'Z')
        self.add_bm(bm, mat, m, max(max(p[0] for p in prof) * 2, prof[-1][1] - prof[0][1]))

    def rod(self, a, b, r, mat, seg=8):
        a, b = Vector(a), Vector(b); d = b - a; L = d.length
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=L)
        bm.normal_update()
        self.add_bm(bm, mat, Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4(), L)

    def tube(self, pts, r, mat, seg=8, step=6):
        """A bent pipe through the points, with rounded corners."""
        P = [Vector(p) for p in pts]; path = [P[0]]
        for i in range(1, len(P) - 1):
            a, b, c = P[i - 1], P[i], P[i + 1]; k = min((a - b).length, (c - b).length) * 0.42
            s, e = b + (a - b).normalized() * k, b + (c - b).normalized() * k
            for t in [j / step for j in range(step + 1)]: path.append(s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t)
        path.append(P[-1])
        bm = bmesh.new(); rings = []; up = Vector((0.13, 0.31, 0.94))
        for i, p in enumerate(path):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            x = up.cross(d)
            if x.length < 0.05: x = Vector((1, 0, 0)).cross(d)
            x.normalize(); y = d.cross(x); up = y.cross(d) * -1 if False else (x.cross(d) * -1)
            rings.append([bm.verts.new(p + (x * math.cos(k / seg * math.tau) + y * math.sin(k / seg * math.tau)) * r) for k in range(seg)])
        for a, b in zip(rings, rings[1:]):
            for k in range(seg): bm.faces.new([a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]])
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
        bm.normal_update()
        self.add_bm(bm, mat, Matrix.Identity(4), 1.0)

    def quad(self, c, w, h, mat, paint=None):
        """A flat sheet that looks towards -z. Its picture reads correctly for someone who looks towards +z."""
        x, y, z = c
        pts = [(x + w / 2, y - h / 2, z), (x - w / 2, y - h / 2, z), (x - w / 2, y + h / 2, z), (x + w / 2, y + h / 2, z)]
        if paint: u0, v0, u1, v1 = ATLAS['print'][paint]
        else: k = SCALE[mat]; u0, v0, u1, v1 = -(x + w / 2) / k, (y - h / 2) / k, -(x - w / 2) / k, (y + h / 2) / k
        self.face(pts, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], mat)

    def flat(self, x0, x1, z0, z1, y, mat, up=True):
        k = SCALE[mat]; p = [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]
        if not up: p = p[::-1]
        self.face(p, [(a[0] / k, a[2] / k) for a in p], mat)

    def panel(self, c, w, h, paint, thick=0.004, side='print:paper', glow=False):
        """A poster, sign or label with a little thickness. Looks towards -z."""
        self.box((c[0], c[1], c[2] + thick / 2 + 0.0006), (w, h, thick), side, 0.0)
        self.quad(c, w, h, 'glow' if glow else 'print', paint)

    # -- things that come back often
    def bottle(self, x, y, z, r, h, paint, cap='white', label=None, turn=0.0, seg=12):
        n = 0.42 if h < r * 3.6 else 0.30
        self.lathe((x, y, z), [(0, 0), (r * 0.92, 0), (r, r * 0.10), (r, h * 0.70), (r * 0.86, h * 0.77), (r * n, h * 0.83), (r * n, h * 0.86)], paint if ':' in paint or paint == 'glass' else 'print:' + paint, seg)
        self.lathe((x, y, z), [(r * (n + 0.13), h * 0.84), (r * (n + 0.15), h * 0.85), (r * (n + 0.15), h * 0.985), (r * (n + 0.08), h), (0, h)], 'print:' + cap, seg)
        if label is not None: self.wrap(x, y + h * 0.36, z, r * 1.012, h * 0.44, 'label%d' % label, turn)

    def wrap(self, x, y, z, r, h, paint, turn=0.0, arc=200, n=8):
        """A paper label around a bottle; its middle looks towards -z."""
        u0, v0, u1, v1 = ATLAS['print'][paint]
        for i in range(n):
            a, b = [math.radians(-90 + turn + arc * (0.5 - (i + k) / n)) for k in (0, 1)]
            ua, ub = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            p = lambda t, yy: (x + math.cos(t) * r, yy, z + math.sin(t) * r)
            self.face([p(a, y - h / 2), p(b, y - h / 2), p(b, y + h / 2), p(a, y + h / 2)], [(ua, v0), (ub, v0), (ub, v1), (ua, v1)], 'print')

    def carton(self, x, y, z, w, h, d, label, paint='white', yaw=0.0):
        """A medicine box standing on y, front towards -z."""
        with self.at(x, y + h / 2, z, yaw):
            self.box((0, 0, 0), (w, h, d), 'print:' + paint, 0.0012, 1)
            self.quad((0, 0, -d / 2 - 0.0008), w * 0.985, h * 0.975, 'print', 'label%d' % label)

    def handle(self, x, y, z, L, upright=True, mat='print:alu'):
        e = (0, L / 2, 0) if upright else (L / 2, 0, 0)
        a = (x - e[0], y - e[1], z); b = (x + e[0], y + e[1], z)
        self.tube([a, (a[0], a[1], z - 0.03), (b[0], b[1], z - 0.03), b], 0.006, mat, 6, 3)

    def build(self):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats: me.materials.append(material(m))
        me.polygons.foreach_set('material_index', self.m)
        me.uv_layers.new(name='UV1').data.foreach_set('uv', [c for f in self.uv for p in f for c in p])
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.update()
        ob = bpy.data.objects.new(self.name, me); bpy.context.scene.collection.objects.link(ob)
        # Shapes made of single faces share corners, so weld them first
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00005)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.free()
        me.set_sharp_from_angle(angle=math.radians(38))
        mod = ob.modifiers.new('w', 'WEIGHTED_NORMAL'); mod.keep_sharp = True; mod.weight = 60
        return ob


def material(name):
    """Plain materials: the names matter for the game, the pictures only for the colour of bounced light."""
    full = 'room_' + name
    m = bpy.data.materials.get(full)
    if m: return m
    m = bpy.data.materials.new(full); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); d = nt.nodes.new('ShaderNodeBsdfDiffuse'); nt.links.new(d.outputs[0], out.inputs[0])
    pic = {'tile': 'room/room_tile_a', 'plaster': 'room/room_plaster_a', 'ceiling': 'room/room_ceiling_a', 'floor': 'room/room_floor_a', 'mint': 'tex/blue_plaster_weathered_a',
           'kit': 'room/room_kit_a', 'print': 'room/room_print_a', 'glow': 'room/room_print_a'}.get(name)
    if pic:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{ROOT}/assets/{pic}.jpg', check_existing=True); nt.links.new(t.outputs[0], d.inputs[0])
    else: d.inputs[0].default_value = {'steel': (.5, .51, .52, 1), 'fabric': (.12, .33, .36, 1)}.get(name, (.8, .8, .8, 1))
    return m


# ---------------------------------------------------------------- Poly Haven things

class Kit:
    """Poly Haven models, all moved onto one shared picture sheet."""
    def __init__(self):
        self.cache, self.made = {}, []

    def source(self, model, share):
        key = (model, share)
        if key in self.cache: return self.cache[key]
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f'{SOURCE}polyhaven/{model}/{model}_1k.gltf')
        bpy.context.view_layer.update()
        got = {}
        i = ATLAS['kit'].index(model); row, col = i // 4, i % 4
        for o in [o for o in bpy.data.objects if o not in before]:
            if o.type == 'MESH':
                me = o.data
                if share < 1:
                    dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = share
                    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
                while len(me.uv_layers) > 1: me.uv_layers.remove(me.uv_layers[-1])
                lay = me.uv_layers[0]; lay.name = 'UV1'
                n = len(lay.data); a = np.empty(n * 2, np.float32); lay.data.foreach_get('uv', a); a = a.reshape(-1, 2)
                a[:, 0] = (col + np.clip(a[:, 0], 0.002, 0.998)) / 4; a[:, 1] = 1 - (row + 1) / 4 + np.clip(a[:, 1], 0.002, 0.998) / 4
                lay.data.foreach_set('uv', a.ravel())
                names = [m.name if m else '' for m in me.materials]
                if 'industrial_wall_lamp_glass' in names:       # its glass shines: give it the warm paint
                    j = names.index('industrial_wall_lamp_glass'); u0, v0, u1, v1 = ATLAS['print']['warm']
                    for f in me.polygons:
                        if f.material_index == j:
                            for l in f.loop_indices: t = lay.data[l].uv; t[:] = (u0 + (u1 - u0) * (0.2 + 0.6 * (t[0] * 4 % 1)), v0 + (v1 - v0) * (0.2 + 0.6 * (t[1] * 4 % 1)))
                me.materials.clear()
                for m in names: me.materials.append(material('glow' if m == 'industrial_wall_lamp_glass' or m == 'mounted_fluorescent_lights_glass' or m == 'desk_lamp_arm_01_light' else 'glass' if ('glass' in m) else 'kit'))
                got[o.name.split('.')[0]] = (me, o.matrix_world.copy())
        self.cache[key] = got
        for o in [o for o in bpy.data.objects if o not in before]: bpy.data.objects.remove(o)
        return got

    def put(self, model, pos, yaw=0.0, scale=1.0, only=None, share=1.0, recentre=False, tilt=(0, 0)):
        """pos: where the model's own origin goes. only: part names. recentre: ignore where the part lay in its file."""
        M = Matrix.Translation(game_to_blender(pos)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Rotation(math.radians(tilt[0]), 4, 'X') @ Matrix.Rotation(math.radians(tilt[1]), 4, 'Y')
        M = M @ (Matrix.Diagonal((*scale, 1)) if isinstance(scale, tuple) else Matrix.Scale(scale, 4))
        for name, (me, w) in self.source(model, share).items():
            if only and name not in only: continue
            o = bpy.data.objects.new(name, me.copy()); bpy.context.scene.collection.objects.link(o)
            if recentre: w = Matrix.Translation(-w.to_translation()) @ w
            o.data.transform(M @ w); self.made.append(o)
        bpy.context.view_layer.update()

    def join(self, name):
        for o in self.made: o.select_set(True)
        bpy.context.view_layer.objects.active = self.made[0]
        bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = o.data.name = name
        o.select_set(False)
        return o


# ---------------------------------------------------------------- the shell: walls, floor, ceiling, outside

X, Y1, BACK, IN = 4.5, 4.0, 10.0, 0.3       # half width, height, back wall, inner side of the window wall
WAIN = 1.4
HOLE = (2.0, 0.98, 3.47)                     # half width, bottom, top


def shell():
    p = Part('Shell')
    p.flat(-X, X, IN, BACK, 0, 'floor')
    p.flat(-X, X, IN, BACK, Y1, 'ceiling', up=False)
    # Back and side walls: tiles below, plaster above
    for x, z, yaw, w in ((0, BACK, 0, 2 * X), (-X, (IN + BACK) / 2, -90, BACK - IN), (X, (IN + BACK) / 2, 90, BACK - IN)):
        with p.at(x, 0, z, yaw):
            p.quad((0, (WAIN + Y1) / 2, 0), w, Y1 - WAIN, 'plaster')
            p.quad((0, WAIN / 2, -0.012), w, WAIN, 'tile')
            p.box((0, WAIN + 0.012, -0.010), (w, 0.034, 0.030), 'print:sage', 0.008)
            p.box((0, 0.05, -0.018), (w, 0.10, 0.016), 'print:dark', 0.005)
            p.box((0, Y1 - 0.02, -0.012), (w, 0.03, 0.024), 'print:frame', 0.003, 1)
    # Window wall, inside
    hx, h0, h1 = HOLE
    with p.at(0, 0, IN, 180):
        for s in (-1, 1):
            c = s * (hx + X) / 2; w = X - hx
            p.quad((c, WAIN / 2, -0.012), w, WAIN, 'tile'); p.quad((c, (WAIN + Y1) / 2, 0), w, Y1 - WAIN, 'plaster')
            p.box((c + s * 0.05, WAIN + 0.012, -0.010), (w - 0.10, 0.034, 0.030), 'print:sage', 0.008)
        p.quad((0, h0 / 2, -0.012), 2 * hx, h0, 'tile')
        p.quad((0, (h1 + Y1) / 2, 0), 2 * hx, Y1 - h1, 'plaster')
        p.box((0, 0.05, -0.018), (2 * X, 0.10, 0.016), 'print:dark', 0.005)
        # Casing
        for s in (-1, 1): p.box((s * (hx + 0.058), (h0 + h1) / 2, -0.014), (0.11, h1 - h0 + 0.22, 0.036), 'print:white', 0.006)
        p.box((0, h1 + 0.059, -0.016), (2 * hx + 0.26, 0.11, 0.042), 'print:white', 0.006)
        p.box((0, h0 - 0.031, -0.05), (2 * hx + 0.34, 0.046, 0.20), 'print:white', 0.010)
    # The hole itself and the fixed frame around the pane
    zc = IN / 2
    for s in (-1, 1):
        with p.at(s * hx, (h0 + h1) / 2, zc, 90 * s): p.quad((0, 0, 0), IN, h1 - h0, 'print', 'white')
        p.box((s * (hx - 0.016), (h0 + h1) / 2, zc), (0.036, h1 - h0, 0.07), 'print:white', 0.005)
    k = ATLAS['print']['white']; cu, cv = (k[0] + k[2]) / 2, (k[1] + k[3]) / 2
    top = [(-hx, h1, 0), (hx, h1, 0), (hx, h1, IN), (-hx, h1, IN)]
    p.face(top, [(cu + a[0] * 0.004, cv + a[2] * 0.004) for a in top], 'print')
    p.box((0, h1 - 0.016, zc), (2 * hx - 0.06, 0.036, 0.066), 'print:white', 0.005)
    p.box((0, h0 - 0.012, zc), (2 * hx, 0.024, IN), 'print:white', 0.0)
    p.box((0, h0 + 0.012, zc), (2 * hx - 0.06, 0.030, 0.066), 'print:white', 0.005)

    # Outside: weathered plaster, 10.6 x 8 m
    W, H = 5.3, 8.0
    for s in (-1, 1): p.quad((s * (hx + W) / 2, H / 2, 0), W - hx, H, 'mint')
    p.quad((0, h0 / 2, 0), 2 * hx, h0, 'mint'); p.quad((0, (h1 + H) / 2, 0), 2 * hx, H - h1, 'mint')
    p.box((0, 0.22, -0.02), (2 * W, 0.44, 0.05), 'print:grey', 0.012)
    p.box((0, 3.98, -0.03), (2 * W, 0.12, 0.07), 'print:cream', 0.012)
    for y, h, d in ((7.46, 0.10, 0.08), (7.60, 0.18, 0.15), (7.80, 0.20, 0.28), (7.95, 0.10, 0.36)): p.box((0, y, -d / 2 + 0.02), (2 * W, h, d), 'print:cream', 0.015)
    for i in range(18): p.box((-W + 0.32 + i * 0.586, 7.60, -0.19), (0.13, 0.18, 0.12), 'print:cream', 0.012)
    for s in (-1, 1): p.box((s * (hx + 0.079), (h0 + h1) / 2 + 0.02, -0.012), (0.15, h1 - h0 + 0.26, 0.06), 'print:white', 0.008)
    p.box((0, h1 + 0.090, -0.018), (2 * hx + 0.34, 0.17, 0.075), 'print:white', 0.010)
    p.box((0, h0 - 0.043, -0.06), (2 * hx + 0.44, 0.07, 0.22), 'print:white', 0.012)
    # Two windows upstairs with curtains
    for x in (-3.0, 0.0, 3.0):
        p.box((x, 5.95, -0.004), (1.18, 1.66, 0.05), 'print:white', 0.01); p.box((x, 5.09, -0.05), (1.36, 0.07, 0.17), 'print:white', 0.01)
        for s in (-1, 1):
            p.box((x + s * 0.265, 5.95, -0.026), (0.48, 1.48, 0.016), 'print:navy', 0.0)
            for t in (-1, 1): p.box((x + s * 0.265 + t * 0.235, 5.95, -0.038), (0.03, 1.50, 0.02), 'print:white', 0.003, 1); p.box((x + s * 0.265, 5.95 + t * 0.735, -0.038), (0.48, 0.03, 0.02), 'print:white', 0.003, 1)
            p.box((x + s * 0.265, 6.25, -0.036), (0.46, 0.022, 0.014), 'print:white', 0.0)
    # Lit sign
    p.box((0, 4.42, -0.10), (2.74, 0.58, 0.20), 'print:alu', 0.012); p.quad((0, 4.42, -0.2035), 2.62, 0.524, 'glow', 'sign')
    for s in (-1, 1): p.box((s * 1.0, 4.76, -0.06), (0.04, 0.12, 0.06), 'print:dark', 0.004)
    # Rain pipe
    x = -4.72
    p.tube([(x, 7.35, -0.12), (x, 0.42, -0.12), (x, 0.24, -0.30)], 0.052, 'print:pale', 14)
    p.box((x, 7.40, -0.13), (0.30, 0.22, 0.22), 'print:pale', 0.02)
    for y in (0.9, 2.6, 4.3, 6.0): p.lathe((x, y, -0.12), [(0.052, 0), (0.063, 0.004), (0.063, 0.05), (0.052, 0.054)], 'print:pale', 14); p.box((x, y + 0.027, -0.04), (0.03, 0.03, 0.09), 'print:grey', 0.0)

    # Door to the waiting room, in the wall at x = -4.5
    with p.at(-X, 0, 1.55, -90):
        p.box((0, 1.03, -0.018), (0.92, 2.06, 0.045), 'print:sage', 0.004)
        for s in (-1, 1): p.box((s * 0.51, 1.07, -0.025), (0.10, 2.14, 0.07), 'print:white', 0.008)
        p.box((0, 2.12, -0.026), (1.12, 0.10, 0.072), 'print:white', 0.008)
        for s in (-1, 1): p.box((s * 0.24, 1.52, -0.044), (0.03, 0.72, 0.014), 'print:white', 0.004)
        for y in (1.17, 1.87): p.box((0, y, -0.044), (0.51, 0.03, 0.014), 'print:white', 0.004)
        p.quad((0, 1.52, -0.0415), 0.46, 0.68, 'glow', 'frost')
        p.box((0, 0.17, -0.042), (0.84, 0.26, 0.004), 'steel', 0.001, 1)
        p.box((0.39, 1.02, -0.046), (0.045, 0.20, 0.010), 'print:chrome', 0.004); p.tube([(0.39, 1.05, -0.045), (0.39, 1.05, -0.095), (0.26, 1.05, -0.095)], 0.010, 'print:chrome', 8)
        p.panel((0, 2.36, -0.02), 0.34, 0.238, 'notice0', 0.012, 'print:white')
    # Lights set into the ceiling, on the 60 cm grid
    for x in (-1.5, 1.5):
        for z in (3.6, 6.6, 9.0): troffer(p, x, z, z > 5)     # the front pair is switched off: evening
    # Air vent, smoke alarm
    for x, z in ((-0.3, 7.5), (3.3, 5.1)):
        p.box((x, Y1 - 0.008, z), (0.56, 0.016, 0.56), 'print:white', 0.004)
        with p.at(x, Y1 - 0.0168, z, 0, -90): p.quad((0, 0, 0), 0.50, 0.50, 'print', 'vent')
    p.lathe((0.9, Y1 - 0.05, 8.1), [(0, 0), (0.035, 0), (0.05, 0.02), (0.055, 0.05)], 'print:white', 16)
    # Sockets and switches
    for (x, z, yaw, y, kind) in ((-X, 2.32, -90, 1.62, 'switch'), (-X, 6.9, -90, 1.60, 'socket'), (-X, 7.02, -90, 1.60, 'socket'), (-0.12, BACK, 0, 1.22, 'socket'), (0.26, BACK, 0, 1.22, 'socket'), (3.2, IN, 180, 0.35, 'socket'), (X, 4.4, 90, 0.35, 'socket')):
        with p.at(x, y, z, yaw): p.box((0, 0, -0.014), (0.086, 0.086, 0.016), 'print:white', 0.004, 1); p.quad((0, 0, -0.0226), 0.08, 0.08, 'print', kind)
    return p


def troffer(p, x, z, lit):
    w, l, y = 0.60, 1.20, Y1
    for s in (-1, 1):
        p.box((x + s * (w / 2 - 0.02), y - 0.012, z), (0.045, 0.026, l), 'print:white', 0.004, 1)
        p.box((x, y - 0.012, z + s * (l / 2 - 0.02)), (w, 0.026, 0.045), 'print:white', 0.004, 1)
    p.box((x, y - 0.010, z), (0.012, 0.020, l - 0.08), 'print:white', 0.002, 1)
    with p.at(x, y - 0.006, z, 0, -90): p.quad((0, 0, 0), w - 0.08, l - 0.08, *(('glow', 'cool') if lit else ('print', 'frame')))


# ---------------------------------------------------------------- furniture

def wheel(p, x, z, r=0.045):
    p.lathe((x - 0.012, r, z), [(0, 0), (r, 0), (r, 0.024), (0, 0.024)], 'print:black', 14, roll=-90)
    p.box((x, r * 1.55, z), (0.036, r * 1.3, 0.03), 'print:chrome', 0.004, 1)


def towel(p, x, y, z, w, d, layers, yaw=0.0, mat='fabric', t=0.018):
    """A neatly folded towel."""
    with p.at(x, y, z, yaw):
        for i in range(layers):
            k = 1 - 0.015 * (i % 2)
            p.box(((i % 3 - 1) * 0.003, t * (i + 0.5), (i % 2) * 0.004), (w * k, t * 1.02, d * k), mat, t * 0.48, 3)
        p.box((0, t * layers * 0.5, -d / 2 + t * 0.35), (w * 0.985, t * layers * 0.99, t * 0.9), mat, t * 0.45, 3)


def exam_table(p):
    with p.at(0, 0, 5.0):
        p.box((0, 0.970, 0), (1.52, 0.030, 0.72), 'steel', 0.012, 3)
        for s in (-1, 1):
            p.box((0, 0.985, s * 0.345), (1.52, 0.040, 0.030), 'steel', 0.012, 3); p.box((s * 0.745, 0.985, 0), (0.030, 0.040, 0.70), 'steel', 0.012, 3)
        p.box((0, 0.992, 0), (1.42, 0.016, 0.62), 'print:mat', 0.006)
        p.box((0, 0.925, 0), (1.10, 0.06, 0.44), 'print:dark', 0.01)
        for s in (-1, 1): p.box((0, 0.895, s * 0.13), (0.9, 0.045, 0.05), 'steel', 0.004)
        for i, y in enumerate((0.60, 0.70, 0.80)): p.box((0, y, 0), (0.31 - i * 0.035, 0.20, 0.21 - i * 0.03), 'steel', 0.012, 3)     # lifting column
        p.box((0, 0.30, 0), (0.34, 0.42, 0.24), 'steel', 0.012); p.box((0, 0.36, -0.124), (0.2, 0.14, 0.012), 'print:pale', 0.004)
        p.box((0, 0.075, 0), (1.05, 0.07, 0.54), 'print:pale', 0.022, 3)
        for s in (-1, 1):
            for t in (-1, 1): p.lathe((s * 0.45, 0, t * 0.2), [(0, 0), (0.035, 0), (0.03, 0.04)], 'print:black', 12)
        p.box((-0.33, 0.055, -0.32), (0.13, 0.03, 0.10), 'print:black', 0.01, pitch=-10); p.tube([(-0.33, 0.05, -0.28), (-0.33, 0.03, -0.24)], 0.012, 'print:black', 6)
    towel(p, 0.53, 1.0, 5.09, 0.30, 0.22, 4, 8)
    # Kidney bowl with a comb: things a vet forgets on the table
    p.lathe((-0.56, 1.0, 5.17), [(0, 0.004), (0.055, 0.004), (0.075, 0.035), (0.082, 0.036), (0.062, 0.0), (0, 0.0)][::-1], 'steel', 20, sx=1.5)


def trolley(p):
    with p.at(0, 0, 2.85):
        w, d = 0.78, 0.50
        for y in (0.965, 0.34):
            p.box((0, y, 0), (w, 0.03, d), 'steel', 0.010)
            if y < 0.9:
                for s in (-1, 1): p.box((0, y + 0.03, s * d / 2), (w, 0.05, 0.012), 'steel', 0.004); p.box((s * w / 2, y + 0.03, 0), (0.012, 0.05, d), 'steel', 0.004)
        for s in (-1, 1):
            for t in (-1, 1): p.rod((s * (w / 2 - 0.01), 0.09, t * (d / 2 - 0.01)), (s * (w / 2 - 0.01), 0.965, t * (d / 2 - 0.01)), 0.0125, 'print:chrome', 10); wheel(p, s * (w / 2 - 0.01), t * (d / 2 - 0.01))
        p.tube([(-w / 2, 0.90, -0.2), (-w / 2 - 0.08, 0.90, -0.2), (-w / 2 - 0.08, 0.90, 0.2), (-w / 2, 0.90, 0.2)], 0.010, 'print:chrome', 8)
        towel(p, -0.18, 0.356, 0, 0.32, 0.26, 6, 3)
        p.carton(0.14, 0.356, -0.06, 0.16, 0.10, 0.12, 4, 'white', 12); p.carton(0.17, 0.456, -0.05, 0.13, 0.08, 0.10, 6, 'white', -8)
        p.bottle(0.30, 0.356, 0.08, 0.035, 0.17, 'white', 'blue', 0)


def bench(p, k):
    """The work table where the vet is busy."""
    x0, x1, z0, z1 = 0.28, 1.92, 8.0, 8.6
    with p.at((x0 + x1) / 2, 0, (z0 + z1) / 2):
        w, d = x1 - x0, z1 - z0
        p.box((0, 0.90, 0), (w, 0.04, d), 'steel', 0.010); p.box((0, 0.26, 0), (w - 0.06, 0.025, d - 0.06), 'steel', 0.006)
        for s in (-1, 1):
            for t in (-1, 1): p.box((s * (w / 2 - 0.04), 0.45, t * (d / 2 - 0.04)), (0.04, 0.88, 0.04), 'steel', 0.005); p.lathe((s * (w / 2 - 0.04), 0, t * (d / 2 - 0.04)), [(0, 0), (0.026, 0), (0.02, 0.02)], 'print:black', 10)
        for t in (-1, 1): p.box((0, 0.85, t * (d / 2 - 0.04)), (w - 0.1, 0.06, 0.02), 'steel', 0.003)
        # On top
        p.bottle(-0.60, 0.92, 0.12, 0.045, 0.20, 'white', 'blue', 4, 10); p.bottle(-0.47, 0.92, 0.17, 0.036, 0.16, 'amber', 'white', 1, -8); p.bottle(-0.70, 0.92, 0.0, 0.03, 0.13, 'amber', 'black', 6, 20)
        p.carton(0.10, 0.92, 0.16, 0.20, 0.12, 0.09, 5, 'white', -6); p.carton(0.13, 1.04, 0.17, 0.15, 0.07, 0.08, 2, 'white', 5)
        p.lathe((-0.24, 0.92, 0.10), [(0, 0.006), (0.10, 0.006), (0.13, 0.045), (0.138, 0.045), (0.105, 0), (0, 0)][::-1], 'steel', 20)
        # Below
        p.lathe((0.45, 0.273, 0.02), [(0, 0), (0.12, 0), (0.15, 0.24), (0.157, 0.24), (0.157, 0.255), (0.14, 0.255), (0.12, 0.03), (0, 0.02)], 'print:blue', 18)
        towel(p, -0.12, 0.273, 0, 0.36, 0.30, 7, -4)
    k.put('vintage_microscope', (0.50, 0.92, 8.25), 200, 1.45, share=0.5)
    k.put('chemistry_set', (1.62, 0.92, 8.38), 10, 1.0, ['chemistry_set_test_tube_stand_a'], 0.35, True)
    for i, t in enumerate(('a', 'b', 'a')): k.put('chemistry_set', (1.55 + i * 0.05, 0.935, 8.385 + i * 0.009), 0, 1.0, ['chemistry_set_test_tube_' + t], 1.0, True)
    k.put('chemistry_set', (1.78, 0.92, 8.2), 0, 1.2, ['chemistry_set_beaker_med'], 0.6, True); k.put('clipboard', (1.35, 0.925, 8.12), 165, 1.0, None, 0.3)
    k.put('cardboard_box_01', (0.60, 0.273, 8.32), 4, 0.72, None, 0.45)


def counter(p, k):
    x0, x1, z0 = -1.38, 1.92, 9.40; h = 0.86
    p.box(((x0 + x1) / 2, 0.05, 9.73), (x1 - x0, 0.10, 0.54), 'print:dark', 0.0)
    p.box(((x0 + x1) / 2, 0.10 + (h - 0.10) / 2, 9.71), (x1 - x0, h - 0.10, 0.58), 'print:white', 0.002, 1)
    n = 6; w = (x1 - x0) / n
    for i in range(n):
        c = x0 + w * (i + 0.5)
        if i in (3, 5):
            for y, hh in ((0.755, 0.18), (0.56, 0.18), (0.285, 0.34)): p.box((c, y, 9.411), (w - 0.008, hh, 0.020), 'print:white', 0.0025); p.handle(c, y + hh * 0.25, 9.402, 0.13, False)
        else:
            p.box((c, 0.48, 9.411), (w - 0.008, 0.73, 0.020), 'print:white', 0.0025); p.handle(c + (0.2 if i % 2 else -0.2), 0.72, 9.402, 0.13)
    # Worktop with a sink let in
    sx, sw, sd, zc = -0.62, 0.52, 0.38, 9.66; t0, t1 = h, h + 0.04
    for a, b, c, d in ((x0 - 0.02, sx - sw / 2, 9.37, 10), (sx + sw / 2, x1 + 0.02, 9.37, 10)): p.box(((a + b) / 2, (t0 + t1) / 2, (c + d) / 2), (b - a, 0.04, d - c), 'print:top', 0.004)
    p.box((sx, (t0 + t1) / 2, (9.37 + zc - sd / 2) / 2), (sw, 0.04, zc - sd / 2 - 9.37), 'print:top', 0.004); p.box((sx, (t0 + t1) / 2, (zc + sd / 2 + 10) / 2), (sw, 0.04, 10 - zc - sd / 2), 'print:top', 0.004)
    a, b, c, d = sx - sw / 2, sx + sw / 2, zc - sd / 2, zc + sd / 2; q, r = t1 + 0.003, t1 - 0.17
    uv = lambda *pts: [((s[0] + s[1] * 0.3) / 0.9, (s[2] + s[1] * 0.7) / 0.9) for s in pts]
    for f in ([(a, r, c), (a, r, d), (b, r, d), (b, r, c)], [(a, q, c), (a, q, d), (a, r, d), (a, r, c)], [(b, q, d), (b, q, c), (b, r, c), (b, r, d)], [(b, q, c), (a, q, c), (a, r, c), (b, r, c)], [(a, q, d), (b, q, d), (b, r, d), (a, r, d)]): p.face(f, uv(*f), 'steel')
    for s in (-1, 1): p.box((sx + s * (sw / 2 + 0.012), t1 + 0.002, zc), (0.03, 0.006, sd + 0.05), 'steel', 0.002, 1); p.box((sx, t1 + 0.002, zc + s * (sd / 2 + 0.012)), (sw, 0.006, 0.03), 'steel', 0.002, 1)
    p.lathe((sx, t1, 9.90), [(0, 0), (0.03, 0), (0.028, 0.03), (0.016, 0.05)], 'print:chrome', 16)
    p.tube([(sx, t1 + 0.03, 9.90), (sx, t1 + 0.33, 9.90), (sx, t1 + 0.33, 9.70), (sx, t1 + 0.24, 9.70)], 0.012, 'print:chrome', 12)
    for s in (-1, 1): p.tube([(sx + s * 0.02, t1 + 0.035, 9.90), (sx + s * 0.10, t1 + 0.045, 9.86)], 0.008, 'print:chrome', 8)
    # On the counter
    y = t1
    p.lathe((-1.10, y, 9.78), [(0, 0), (0.075, 0), (0.075, 0.008), (0.012, 0.012), (0.012, 0.30), (0, 0.31)], 'print:chrome', 18); p.lathe((-1.10, y + 0.012, 9.78), [(0.02, 0), (0.062, 0), (0.062, 0.235), (0.02, 0.235)], 'print:cotton', 20)
    p.bottle(-0.98, y, 9.62, 0.036, 0.19, 'green', 'white', None)
    p.bottle(-0.28, y, 9.86, 0.045, 0.22, 'white', 'red', 4, 10); p.bottle(-0.16, y, 9.88, 0.04, 0.2, 'white', 'teal', 6, -12)
    for i, (x, c) in enumerate(((0.04, 'cotton'), (0.20, 'pink'), (0.36, 'cotton'))):       # jars
        p.lathe((x, y, 9.84), [(0, 0.004), (0.058, 0.004), (0.062, 0.02), (0.062, 0.15), (0.054, 0.165)], 'glass', 16); p.lathe((x, y, 9.84), [(0, 0.006), (0.054, 0.006), (0.054, 0.09 + 0.02 * i), (0.03, 0.10 + 0.02 * i), (0, 0.105 + 0.02 * i)], 'print:' + c, 12)
        p.lathe((x, y + 0.16, 9.84), [(0.060, 0), (0.063, 0.004), (0.063, 0.018), (0.02, 0.026), (0.014, 0.036), (0.016, 0.046), (0, 0.05)], 'print:chrome', 16)
    # Sterilizer
    with p.at(0.80, y, 9.72):
        p.box((0, 0.15, 0), (0.44, 0.28, 0.40), 'print:white', 0.02, 3); p.box((-0.05, 0.16, -0.205), (0.27, 0.20, 0.02), 'print:pale', 0.012); p.lathe((-0.05, 0.16, -0.215), [(0.085, 0), (0.085, 0.012), (0.075, 0.016), (0, 0.016)], 'print:black', 22, pitch=-90)
        p.box((0.155, 0.16, -0.203), (0.09, 0.20, 0.012), 'print:dark', 0.004); p.quad((0.155, 0.22, -0.2105), 0.065, 0.028, 'glow', 'green')
        for i in range(3): p.lathe((0.155, 0.165 - i * 0.035, -0.208), [(0.011, 0), (0.011, 0.008), (0, 0.009)], 'print:red' if i == 2 else 'print:pale', 10, pitch=-90)
    p.box((1.25, y + 0.09, 9.80), (0.17, 0.18, 0.15), 'print:yellow', 0.012); p.box((1.25, y + 0.19, 9.80), (0.18, 0.025, 0.16), 'print:red', 0.008); p.quad((1.25, y + 0.09, 9.7235), 0.12, 0.075, 'print', 'label1')
    for i in range(4): p.carton(1.44 + (i % 2) * 0.15, y + (i // 2) * 0.095, 9.86, 0.14, 0.09, 0.12, (i * 3 + 1) % 8, 'white', (i * 7) % 9 - 4)
    # Wall cupboard with glass doors
    x0, x1, y0, y1, zf = 0.42, 1.92, 1.66, 2.46, 9.66
    m, w, hh = (x0 + x1) / 2, x1 - x0, y1 - y0
    for a, b in ((x0 + 0.01, 1), (x1 - 0.01, 1), (m, 1)): p.box((a, (y0 + y1) / 2, 9.83), (0.02, hh, 0.34), 'print:white', 0.002, 1)
    for a in (y0 + 0.01, y1 - 0.01): p.box((m, a, 9.83), (w, 0.02, 0.34), 'print:white', 0.002, 1)
    p.box((m, (y0 + y1) / 2, 9.985), (w, hh, 0.02), 'print:white', 0.0)
    for a in (y0 + 0.27, y0 + 0.53): p.box((m, a, 9.84), (w - 0.03, 0.012, 0.28), 'print:pale', 0.002, 1)
    for i in range(4):
        dw = w / 4; c = x0 + dw * (i + 0.5)
        for s in (-1, 1): p.box((c + s * (dw / 2 - 0.017), (y0 + y1) / 2, zf - 0.008), (0.03, hh, 0.018), 'print:alu', 0.002, 1); p.box((c, (y0 + y1) / 2 + s * (hh / 2 - 0.015), zf - 0.008), (dw - 0.06, 0.03, 0.018), 'print:alu', 0.002, 1)
        p.quad((c, (y0 + y1) / 2, zf - 0.006), dw - 0.06, hh - 0.06, 'glass', 'white')
        p.handle(c + (dw / 2 - 0.017) * (1 if i % 2 == 0 else -1) * -1, y0 + 0.16, zf - 0.016, 0.10)
    row(p, x0 + 0.05, x1 - 0.05, [y0 + 0.02, y0 + 0.277, y0 + 0.537], 9.80, 0.22, 3)
    k.put('mounted_fluorescent_lights', (m, y0 - 0.02, 9.80), 0, 1.0, ['mounted_fluorescent_lights_d'], 0.5, True, (180, 0))
    # Dispensers over the sink
    p.box((-0.98, 1.62, 9.93), (0.28, 0.36, 0.13), 'print:white', 0.02, 3); p.box((-0.98, 1.435, 9.93), (0.20, 0.012, 0.07), 'print:dark', 0.0); p.box((-0.98, 1.405, 9.925), (0.19, 0.07, 0.003), 'print:cotton', 0.0)
    p.box((-0.22, 1.62, 9.945), (0.11, 0.24, 0.10), 'print:pale', 0.015, 3); p.box((-0.22, 1.50, 9.925), (0.06, 0.03, 0.06), 'print:blue', 0.008)
    p.panel((-0.60, 1.70, 9.996), 0.30, 0.21, 'notice2')


def row(p, x0, x1, heights, z, room_h, seed, dens=1.0):
    """Fills shelves with bottles, jars and boxes."""
    r = np.random.default_rng(seed)
    paints = ['white', 'white', 'white', 'amber', 'amber', 'white', 'blue', 'pale']
    for y in heights:
        x = x0
        while x < x1 - 0.05:
            t = r.random()
            if t < 0.50:
                rad = r.uniform(0.022, 0.040); h = min(room_h * r.uniform(0.55, 0.95), rad * 6)
                p.bottle(x + rad, y, z + r.uniform(-0.03, 0.03), rad, h, paints[r.integers(8)], ['white', 'white', 'black', 'blue', 'red', 'teal'][r.integers(6)], int(r.integers(8)), r.uniform(-25, 25), 10); x += rad * 2 + 0.012
            elif t < 0.86 * dens:
                w = r.uniform(0.09, 0.16); h = min(room_h * 0.45, w * 0.62); n = int(r.integers(1, 3)); i = int(r.integers(8))
                if x + w > x1: break
                for j in range(n): p.carton(x + w / 2 + r.uniform(-.004, .004), y + j * h, z, w, h - 0.001, 0.12, i, 'white', r.uniform(-3, 3))
                x += w + 0.014
            else: x += r.uniform(0.04, 0.12)


def parcel(p, x, y, z, w, h, d, yaw):
    """A cardboard box closed with tape."""
    with p.at(x, y + h / 2, z, yaw):
        p.box((0, 0, 0), (w, h, d), 'print:card', 0.007); p.box((0, h / 2 + 0.0004, 0), (w + 0.0014, 0.002, 0.05), 'print:cream', 0.0)
        for s in (-1, 1): p.box((s * (w / 2 + 0.0002), h / 2 - 0.035, 0), (0.002, 0.07, 0.05), 'print:cream', 0.0)
        p.quad((w * 0.2, -h * 0.1, -d / 2 - 0.0012), 0.11, 0.07, 'print', 'label3')


def on_back_wall(p):
    def framed(x, y, w, h, paint, frame='dark'):
        p.panel((x, y, 9.985), w, h, paint, 0.008)
        for s in (-1, 1): p.box((x + s * (w / 2 + 0.008), y, 9.986), (0.02, h + 0.036, 0.024), 'print:' + frame, 0.003); p.box((x, y + s * (h / 2 + 0.008), 9.986), (w, 0.02, 0.024), 'print:' + frame, 0.003)
    framed(-1.24, 2.40, 0.62, 0.868, 'eye_chart', 'alu')
    framed(-2.20, 2.46, 0.76, 1.086, 'brave', 'black')
    # Clock
    p.lathe((-1.24, 3.22, 9.998), [(0.175, 0), (0.18, 0.01), (0.18, 0.035), (0.172, 0.045), (0.163, 0.043), (0.160, 0.028)], 'print:black', 36, pitch=-90)
    c = ATLAS['print']['clock']; u, v = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; ru, rv = (c[2] - c[0]) / 2 * 0.985, (c[3] - c[1]) / 2 * 0.985
    a = [i / 36 * math.tau for i in range(36)]
    p.face([(-1.24 + math.cos(-t) * 0.162, 3.22 + math.sin(-t) * 0.162, 9.968) for t in a], [(u - math.cos(-t) * ru, v + math.sin(-t) * rv) for t in a], 'print')


def cages(p, k):
    x0, x1, z0, y0 = -2.92, -1.48, 9.30, 0.12
    n, m = 2, 2; h = 0.66; w = (x1 - x0) / n; top = y0 + h * m
    p.box(((x0 + x1) / 2, 0.06, 9.67), (x1 - x0 - 0.04, 0.12, 0.62), 'print:dark', 0.0)
    for i in range(n + 1): p.box((x0 + w * i, (y0 + top) / 2, 9.65), (0.03, top - y0, 0.70), 'steel', 0.004)
    for j in range(m + 1): p.box(((x0 + x1) / 2, y0 + h * j, 9.65), (x1 - x0 + 0.03, 0.03, 0.70), 'steel', 0.004)
    p.box(((x0 + x1) / 2, (y0 + top) / 2, 9.985), (x1 - x0, top - y0, 0.01), 'print:grey', 0.0)
    for i in range(n):
        for j in range(m):       # dull inner lining: it takes the soft shadows, which polished steel cannot
            cx, cy = x0 + w * (i + 0.5), y0 + h * (j + 0.5)
            for q in (-1, 1): p.box((cx + q * (w / 2 - 0.0165), cy, 9.66), (0.003, h - 0.03, 0.66), 'print:grey', 0.0); p.box((cx, cy + q * (h / 2 - 0.0165), 9.66), (w - 0.03, 0.003, 0.66), 'print:grey', 0.0)
    for i in range(n):
        for j in range(m):
            cx, cy = x0 + w * (i + 0.5), y0 + h * (j + 0.5); a, b = w / 2 - 0.03, h / 2 - 0.03; z = z0 - 0.012
            p.tube([(cx, cy - b, z), (cx - a, cy - b, z), (cx - a, cy + b, z), (cx + a, cy + b, z), (cx + a, cy - b, z), (cx, cy - b, z)], 0.008, 'print:chrome', 8, 5)
            for t in range(1, 15): x = cx - a + 2 * a * t / 15; p.rod((x, cy - b, z), (x, cy + b, z), 0.0032, 'print:chrome', 5)
            for t in (-0.33, 0.33): p.rod((cx - a, cy + t * b * 2 * 0.6, z + 0.004), (cx + a, cy + t * b * 2 * 0.6, z + 0.004), 0.0045, 'print:chrome', 6)
            p.box((cx + a - 0.02, cy, z - 0.014), (0.05, 0.09, 0.02), 'steel', 0.005); p.box((cx + a - 0.02, cy, z - 0.03), (0.02, 0.05, 0.016), 'print:black', 0.005)
            p.box((cx - 0.1, cy + b - 0.07, z - 0.011), (0.16, 0.10, 0.003), 'print:paper', 0.0); p.quad((cx - 0.1, cy + b - 0.07, z - 0.0135), 0.15, 0.094, 'print', 'label%d' % ((i * 3 + j) % 8))
            if (i, j) != (0, 1): towel(p, cx - 0.05, y0 + h * j + 0.015, 9.62, 0.42, 0.40, 2, 4 * i - 2, 'fabric' if i == j else 'print:pink', 0.03)
            p.lathe((cx + 0.2, y0 + h * j + 0.015, 9.42), [(0, 0.006), (0.05, 0.006), (0.058, 0.04), (0.064, 0.04), (0.074, 0), (0, 0)][::-1], 'steel', 16)
    carrier(p, -2.42, top + 0.015, 9.62, 14, 'teal'); towel(p, -1.72, top + 0.015, 9.62, 0.36, 0.30, 7, -5); towel(p, -1.72, top + 0.141, 9.62, 0.35, 0.29, 4, 3, 'print:cotton')


def carrier(p, x, y, z, yaw, paint):
    """Plastic pet carrier, door towards -z."""
    with p.at(x, y, z, yaw):
        w, h, d = 0.34, 0.33, 0.50
        p.box((0, 0.085, 0), (w, 0.17, d), 'print:pale', 0.035, 4); p.box((0, 0.232, 0.006), (w * 0.97, 0.165, d * 0.965), 'print:' + paint, 0.050, 5)
        p.box((0, 0.166, 0), (w + 0.022, 0.018, d + 0.022), 'print:pale', 0.007)
        for i in range(4):
            for s in (-1, 1): p.box((s * (w * 0.485 + 0.001), 0.235, -0.13 + i * 0.085), (0.006, 0.075, 0.038), 'print:black', 0.002, 1)
        p.box((0, 0.17, -d / 2 - 0.004), (0.235, 0.25, 0.012), 'print:' + paint, 0.004); p.box((0, 0.17, -d / 2 - 0.0085), (0.205, 0.22, 0.008), 'print:black', 0.002, 1)
        for i in range(7): p.rod((-0.09 + i * 0.03, 0.06, -d / 2 - 0.016), (-0.09 + i * 0.03, 0.28, -d / 2 - 0.016), 0.0032, 'print:chrome', 5)
        for i in range(3): p.rod((-0.10, 0.09 + i * 0.08, -d / 2 - 0.018), (0.10, 0.09 + i * 0.08, -d / 2 - 0.018), 0.0032, 'print:chrome', 5)
        p.tube([(0, 0.30, -0.10), (0, 0.352, -0.075), (0, 0.352, 0.075), (0, 0.30, 0.10)], 0.012, 'print:dark', 10)
        for s in (-1, 1): p.box((s * (w / 2 + 0.008), 0.17, -0.08), (0.014, 0.06, 0.04), 'print:dark', 0.004); p.box((s * (w / 2 + 0.008), 0.17, 0.12), (0.014, 0.06, 0.04), 'print:dark', 0.004)


def fridge(p):
    with p.at(-3.42, 0, 9.66):
        w, h, d = 0.66, 1.86, 0.62
        for s in (-1, 1): p.box((s * (w / 2 - 0.02), h / 2 + 0.03, 0), (0.04, h, d), 'print:white', 0.006)
        for y, t in ((0.12, 0.18), (h - 0.03, 0.14)): p.box((0, y, 0), (w + 0.008, t, d + 0.008), 'print:white', 0.006)
        p.box((0, h / 2, d / 2 - 0.02), (w - 0.05, h, 0.02), 'print:white', 0.0)
        for i in range(4): p.box((0, 0.24 + i * 0.38, 0.03), (w - 0.08, 0.012, d - 0.14), 'print:pale', 0.002, 1)
        with p.at(0, h - 0.106, -0.04, 0, -90): p.quad((0, 0, 0), 0.46, 0.08, 'glow', 'cool')
        z = -d / 2 - 0.012
        for s in (-1, 1): p.box((s * (w / 2 - 0.03), 0.98, z), (0.055, 1.52, 0.03), 'print:pale', 0.005); p.box((0, 0.98 + s * 0.735, z), (w - 0.11, 0.05, 0.03), 'print:pale', 0.005)
        p.quad((0, 0.98, z), w - 0.11, 1.42, 'glass', 'white'); p.tube([(-0.29, 0.75, z - 0.01), (-0.29, 0.75, z - 0.05), (-0.29, 1.20, z - 0.05), (-0.29, 1.20, z - 0.01)], 0.010, 'print:alu', 8)
        p.box((0.2, h - 0.02, -d / 2 - 0.007), (0.16, 0.06, 0.008), 'print:black', 0.002, 1); p.quad((0.2, h - 0.02, -d / 2 - 0.0118), 0.09, 0.034, 'glow', 'green')
        row(p, -0.27, 0.27, [0.25 + i * 0.38 for i in range(4)], -0.05, 0.27, 11, 0.9)
        carton_pile = [(-0.12, 0.0, 0.34), (0.14, 0.02, 0.30)]
        for x, zz, w2 in carton_pile: p.carton(x, h + 0.04, zz, w2 * 0.8, 0.16, 0.26, 3 if x < 0 else 7, 'white', 4)
    for x, z, yaw in ((-4.12, 9.62, 12), (-3.95, 9.18, -14)):
        with p.at(x, 0, z, yaw): p.box((0, 0.29, 0), (0.36, 0.58, 0.17), 'print:blue', 0.06, 4); p.box((0, 0.585, 0), (0.33, 0.05, 0.03), 'print:blue', 0.01); p.quad((0, 0.29, -0.0862), 0.27, 0.42, 'print', 'bag')


def shelves(p, k):
    for i, x in enumerate((2.62, 3.74)):
        s = 0.097
        k.put('steel_frame_shelves_01', (x, 0.0, 9.70), 0, s)
    return


def shelf_things(p, k, levels):
    for i, x in enumerate((2.62, 3.74)):
        for j, y in enumerate(levels):
            if j == 0: parcel(p, x - 0.22, y, 9.68, 0.40, 0.27, 0.36, 8 - i * 20); p.lathe((x + 0.27, y, 9.68), [(0, 0), (0.10, 0), (0.125, 0.20), (0.13, 0.21), (0, 0.21)], 'print:pale', 16)
            elif j == 4: parcel(p, x + 0.2, y, 9.70, 0.42, 0.24, 0.34, 6 - 13 * i); p.carton(x - 0.2, y, 9.66, 0.30, 0.2, 0.25, 5 - i, 'white', 6)
            else: row(p, x - 0.47, x + 0.47, [y], 9.62, 0.30, 40 + i * 7 + j)
    k.put('multi_cleaner_bottle', (2.30, levels[0], 9.55), 185, 1.0, None, 0.5)


def left_side(p, k):
    """Desk corner, scales and wall things at x = -4.5."""
    k.put('metal_office_desk', (-4.0, 0, 5.45), 90, 0.96)
    dy = 0.758
    with p.at(-4.12, dy, 5.30, -78):       # screen, keyboard
        p.lathe((0, 0, 0.02), [(0, 0), (0.11, 0), (0.105, 0.014), (0.025, 0.02), (0.022, 0.12)], 'print:dark', 20); p.box((0, 0.29, 0.02), (0.50, 0.36, 0.055), 'print:dark', 0.014); p.quad((0, 0.295, -0.0085), 0.44, 0.31, 'glow', 'screen')
        p.box((0, 0.012, -0.24), (0.43, 0.022, 0.15), 'print:cream', 0.006, pitch=4)
        with p.at(0, 0.0245, -0.24, 0, 94): p.quad((0, 0, 0), 0.41, 0.135, 'print', 'keyboard')
        p.box((-0.29, 0.014, -0.22), (0.06, 0.026, 0.10), 'print:cream', 0.012, 3)
    for i, (x, z, yaw) in enumerate(((-3.78, 5.92, 100), (-3.72, 5.98, 84), (-3.70, 4.74, 95))):
        with p.at(x, dy + 0.003 + i * 0.002, z, yaw, 90): p.quad((0, 0, 0), 0.21, 0.297, 'print', 'paper%d' % i)
    for i in range(5): p.box((-4.25 + (i % 2) * 0.01, dy + 0.02 + i * 0.036, 6.02), (0.24, 0.034, 0.31), 'print:' + ['navy', 'red', 'cream', 'teal', 'dark'][i], 0.003, 1, yaw=i * 5 - 8)
    p.lathe((-3.75, dy, 5.62), [(0, 0.09), (0.034, 0.09), (0.036, 0.095), (0.040, 0.095), (0.040, 0), (0, 0)][::-1], 'print:orange', 16); p.tube([(-3.75, dy + 0.075, 5.655), (-3.75, dy + 0.07, 5.70), (-3.75, dy + 0.025, 5.69), (-3.75, dy + 0.02, 5.655)], 0.005, 'print:orange', 6, 3)
    k.put('desk_lamp_arm_01', (-4.24, dy, 4.66), 70, 0.8, None, 0.25); k.put('metal_stool_02', (-3.25, 0, 5.35), 25, 1.0, None, 0.6)
    def wall(z, y, w, h, paint, frame=None):
        with p.at(-X, y, z, -90):
            p.panel((0, 0, -0.012), w, h, paint, 0.008)
            if frame:
                for s in (-1, 1): p.box((s * (w / 2 + 0.008), 0, -0.012), (0.02, h + 0.036, 0.024), 'print:' + frame, 0.003); p.box((0, s * (h / 2 + 0.008), -0.012), (w, 0.02, 0.024), 'print:' + frame, 0.003)
    wall(5.15, 2.30, 1.24, 0.868, 'anatomy', 'oak'); wall(6.30, 2.28, 0.36, 0.504, 'calendar'); wall(2.35, 2.12, 0.30, 0.21, 'notice1'); wall(2.9, 2.25, 0.42, 0.60, 'brave')
    # Walk-on scales
    with p.at(-3.95, 0, 3.15, -90):
        p.box((0, 0.055, 0), (0.95, 0.05, 0.60), 'steel', 0.010); p.box((0, 0.084, 0), (0.88, 0.010, 0.53), 'print:black', 0.004)
        for s in (-1, 1):
            for t in (-1, 1): p.lathe((s * 0.42, 0, t * 0.24), [(0, 0), (0.03, 0), (0.03, 0.03)], 'print:black', 10)
        p.box((0, 0.6, 0.34), (0.06, 1.15, 0.04), 'steel', 0.006); p.box((0, 1.22, 0.32), (0.26, 0.17, 0.06), 'print:dark', 0.014, pitch=14); 
        with p.at(0, 1.235, 0.285, 0, 14): p.quad((0, 0, 0), 0.17, 0.065, 'glow', 'green')
    # Wall shelf with supplies, bin, broom
    for y in (1.72, 2.12):
        p.box((-4.37, y, 7.95), (0.26, 0.028, 1.5), 'print:oak', 0.004)
        for z in (7.4, 8.5): p.box((-4.38, y - 0.05, z), (0.22, 0.008, 0.03), 'print:alu', 0.0); p.box((-4.485, y - 0.09, z), (0.012, 0.16, 0.03), 'print:alu', 0.002, 1)
        with p.at(-4.37, y + 0.014, 7.95, -90): row(p, -0.70, 0.70, [0.0], 0.0, 0.30, int(y * 100))
    p.lathe((-4.18, 0, 7.45), [(0, 0), (0.155, 0), (0.165, 0.02), (0.165, 0.52), (0.158, 0.53)], 'steel', 28); p.lathe((-4.18, 0.53, 7.45), [(0.168, 0), (0.170, 0.02), (0.15, 0.05), (0.08, 0.072), (0, 0.078)], 'print:black', 28); p.box((-4.02, 0.03, 7.45), (0.09, 0.018, 0.10), 'print:black', 0.006)
    k.put('plastic_broom', (-4.24, 0.03, 8.25), 90, 1.0, None, 0.2, False, (-9, 0))
    k.put('WetFloorSign_01', (-1.92, 0, 8.15), 168, 1.05)
    k.put('medical_box', (-4.36, 2.134, 8.42), -90, 0.62, None, 0.8) if False else None


def right_side(p, k):
    """Seen only when the window of the game is wide."""
    # Tall cupboards
    with p.at(4.22, 0, 6.55, 90):
        w, h, d = 2.4, 2.2, 0.56
        p.box((0, h / 2 + 0.05, 0), (w, h - 0.1, d), 'print:white', 0.003, 1); p.box((0, 0.05, 0.02), (w - 0.04, 0.10, d - 0.06), 'print:dark', 0.0)
        for i in range(4): c = -w / 2 + w / 4 * (i + 0.5); p.box((c, h / 2 + 0.05, -d / 2 - 0.010), (w / 4 - 0.008, h - 0.12, 0.02), 'print:sage' if i in (1, 2) else 'print:white', 0.003); p.handle(c + (0.24 if i % 2 == 0 else -0.24) * -1, 1.15, -d / 2 - 0.02, 0.18)
        p.carton(-0.7, h + 0.0, 0.0, 0.4, 0.25, 0.34, 2, 'white', 5); p.carton(0.5, h + 0.0, 0.0, 0.36, 0.22, 0.3, 0, 'white', -8)
    # Waiting bench with two carriers
    p.box((4.20, 0.44, 2.75), (0.46, 0.05, 1.9), 'print:oak', 0.010)
    for z in (1.95, 3.55): p.box((4.20, 0.21, z), (0.40, 0.42, 0.05), 'print:dark', 0.006)
    carrier(p, 4.20, 0.465, 2.25, 80, 'orange'); carrier(p, 4.20, 0.465, 3.1, 97, 'navy')
    for z, y, w, h, t in ((2.7, 2.2, 0.76, 1.086, 'brave'), (4.35, 2.0, 0.36, 0.25, 'notice1')):
        with p.at(X, y, z, 90): p.panel((0, 0, -0.012), w, h, t, 0.008)
    radiator(p, 4.44, 8.7, 90)


def radiator(p, x, z, yaw, w=1.1):
    with p.at(x, 0, z, yaw):
        p.box((0, 0.42, 0.0), (w, 0.56, 0.025), 'print:frame', 0.008)
        n = int(w / 0.10)
        for i in range(n): p.box((-w / 2 + (i + 0.5) * w / n, 0.42, -0.018), (0.076, 0.52, 0.020), 'print:frame', 0.009, 2)
        p.tube([(w / 2 - 0.02, 0.18, 0), (w / 2 + 0.05, 0.18, 0), (w / 2 + 0.05, 0.0, 0)], 0.009, 'print:frame', 8, 3); p.lathe((w / 2 + 0.05, 0.16, 0), [(0, 0), (0.018, 0), (0.02, 0.05), (0, 0.055)], 'print:white', 12)


def window_side(p):
    """Rolled up blind, radiator and small things on the inside of the window wall."""
    radiator(p, 0, IN + 0.09, 180, 1.8)
    p.box((0, 3.70, IN + 0.07), (4.10, 0.05, 0.07), 'print:cream', 0.006)
    for i in range(3): p.box((0.002 * i, 3.648 - i * 0.050, IN + 0.072 + 0.005 * (i % 2)), (4.06, 0.050, 0.055), 'print:cream', 0.016, 3)
    p.box((0, 3.505, IN + 0.072), (4.06, 0.022, 0.058), 'print:cream', 0.006)
    p.rod((2.10, 1.6, IN + 0.10), (2.10, 3.68, IN + 0.10), 0.002, 'print:white', 5); p.lathe((2.10, 1.55, IN + 0.10), [(0, 0), (0.008, 0.01), (0.004, 0.05)], 'print:white', 8)
    for x, y, w, h, t in ((2.95, 2.05, 0.36, 0.504, 'calendar'), (-3.1, 2.1, 0.5, 0.7, 'eye_chart'), (3.55, 2.1, 0.36, 0.25, 'notice1')):
        with p.at(x, y, IN, 180): p.panel((0, 0, -0.012), w, h, t, 0.006)


def hanging(p, k):
    """Lamp over the table, drip stand."""
    x, z = -0.95, 5.75; y = Y1
    p.lathe((x, y - 0.07, z), [(0, 0), (0.06, 0), (0.10, 0.03), (0.10, 0.07)], 'print:white', 24)
    p.rod((x, y - 0.06, z), (x, 3.42, z), 0.022, 'print:white', 14); p.lathe((x, 3.36, z), [(0, 0), (0.036, 0.004), (0.036, 0.10), (0, 0.104)], 'print:pale', 16)
    e = (-0.42, 3.36, 5.35)
    p.tube([(x, 3.42, z), (e[0], e[1] + 0.06, e[2])], 0.018, 'print:white', 12); p.lathe((e[0], e[1] - 0.02, e[2]), [(0, 0), (0.03, 0.004), (0.03, 0.10), (0, 0.104)], 'print:pale', 16)
    head = Vector((-0.40, 2.93, 5.22)); d = (Vector((0, 1.05, 5.0)) - head).normalized()
    p.tube([(e[0], e[1], e[2]), (e[0], 3.14, e[2]), tuple(head - d * 0.10)], 0.014, 'print:pale', 10)
    q = (-d).to_track_quat('Y', 'Z').to_matrix().to_4x4(); m = Matrix.Translation(head) @ q
    p.stack.append(m)
    p.lathe((0, 0, 0), [(0.225, 0.0), (0.235, 0.004), (0.24, 0.03), (0.21, 0.075), (0.09, 0.105), (0.03, 0.11), (0, 0.11)], 'print:white', 36)
    p.lathe((0, 0, 0), [(0, -0.002), (0.222, -0.002), (0.225, 0.0)][::1], 'print:pale', 36)
    for i in range(7):
        a = i / 6 * math.tau; r = 0 if i == 6 else 0.142
        p.lathe((math.cos(a) * r, -0.006, math.sin(a) * r), [(0, 0), (0.052, 0), (0.058, 0.008)], 'glow:cool', 18)
    p.lathe((0, -0.10, 0), [(0, 0), (0.015, 0.004), (0.016, 0.07), (0.024, 0.10)], 'print:pale', 12)
    p.stack.pop()
    # Drip stand
    x, z = -0.98, 6.75
    for i in range(5): a = i / 5 * math.tau + 0.3; c, s = math.cos(a), math.sin(a); p.rod((x, 0.11, z), (x + c * 0.27, 0.075, z + s * 0.27), 0.012, 'print:chrome', 8); p.lathe((x + c * 0.27, 0.0, z + s * 0.27), [(0, 0), (0.02, 0.004), (0.024, 0.025), (0.02, 0.046), (0, 0.05)], 'print:black', 10)
    p.rod((x, 0.09, z), (x, 1.2, z), 0.0125, 'print:chrome', 12); p.rod((x, 1.18, z), (x, 2.02, z), 0.009, 'print:chrome', 10); p.lathe((x, 1.15, z), [(0.013, 0), (0.022, 0.005), (0.022, 0.05), (0.01, 0.055)], 'print:black', 12)
    p.tube([(x - 0.14, 2.04, z), (x - 0.14, 2.0, z), (x + 0.14, 2.0, z), (x + 0.14, 2.04, z)], 0.005, 'print:chrome', 8, 4)
    with p.at(x + 0.12, 1.85, z, 10):
        p.box((0, 0, 0), (0.105, 0.21, 0.035), 'glass', 0.014, 3); p.box((0, -0.03, 0), (0.092, 0.13, 0.024), 'print:frame', 0.010); p.quad((0, 0.0, -0.0185), 0.075, 0.10, 'print', 'label6'); p.rod((0, 0.10, 0), (0, 0.155, 0), 0.003, 'print:chrome', 5)
    p.tube([(x + 0.12, 1.745, z), (x + 0.12, 1.50, z - 0.01), (x + 0.05, 1.05, z - 0.02), (x + 0.02, 1.18, z), (x + 0.012, 1.24, z)], 0.0025, 'print:frost', 5, 5)


# ---------------------------------------------------------------- loose things on the trolley

def tray_things():
    """Each one is its own object, its origin near its middle, so that it can fly and spin."""
    made = []
    def item(name, pos, make, yaw=0.0):
        p = Part(name); make(p); o = p.build(); o.location = game_to_blender(pos); o.rotation_euler = (0, 0, math.radians(yaw)); made.append(o)
    def pan(p):
        p.box((0, 0.004, 0), (0.42, 0.006, 0.28), 'steel', 0.002)
        for s in (-1, 1): p.box((0, 0.018, s * 0.142), (0.43, 0.030, 0.005), 'steel', 0.002); p.box((s * 0.212, 0.018, 0), (0.005, 0.030, 0.28), 'steel', 0.002); p.box((0, 0.033, s * 0.148), (0.446, 0.004, 0.014), 'steel', 0.0015); p.box((s * 0.219, 0.033, 0), (0.014, 0.004, 0.30), 'steel', 0.0015)
    item('Pan', (0.02, 0.0, 0.0), pan, 4)
    item('Pills', (-0.10, 0.082, 0.05), lambda p: p.bottle(0, -0.075, 0, 0.036, 0.15, 'white', 'blue', 0, 0, 18))
    item('Drops', (0.29, 0.065, -0.10), lambda p: p.bottle(0, -0.065, 0, 0.030, 0.13, 'amber', 'black', 1, 0, 18))
    def scissors(p):
        for s in (-1, 1):
            with p.at(0, s * 0.0015, 0, s * 9): p.box((0, 0, -0.055), (0.011, 0.003, 0.11), 'print:chrome', 0.001, 1); p.box((-s * 0.004, 0, 0.035), (0.007, 0.004, 0.08), 'print:chrome', 0.001, 1); p.tube([(-s * 0.004, 0, 0.07), (-s * 0.020, 0, 0.078), (-s * 0.024, 0, 0.105), (-s * 0.008, 0, 0.118), (s * 0.006, 0, 0.10), (s * 0.004, 0, 0.078), (-s * 0.004, 0, 0.07)], 0.0035, 'print:blue', 8, 3)
        p.lathe((0, -0.004, 0), [(0.005, 0), (0.005, 0.008), (0, 0.009)], 'print:chrome', 10)
    item('Scissors', (0.10, 0.013, -0.03), scissors, 60)
    def thermometer(p): p.box((0, 0, 0.03), (0.022, 0.012, 0.075), 'print:white', 0.005, 3); p.box((0, 0, -0.03), (0.010, 0.008, 0.06), 'print:teal', 0.003); p.lathe((0, 0, -0.058), [(0.0025, 0), (0.0025, 0.02), (0, 0.022)], 'print:chrome', 8, pitch=-90); p.box((0, 0.0062, 0.035), (0.013, 0.001, 0.03), 'print:sage', 0.0)
    item('Thermometer', (0.03, 0.014, 0.10), thermometer, 80)
    item('Medicine', (-0.27, 0.045, -0.08), lambda p: p.carton(0, -0.045, 0, 0.15, 0.09, 0.075, 5, 'white'), 14)
    def cotton(p):
        r = np.random.default_rng(3)
        for x, y, z in ((0, 0, 0), (0.036, 0.002, 0.012), (0.012, 0.001, 0.038), (0.020, 0.030, 0.015)): q = r.uniform(0.92, 1.06); p.lathe((x, y, z), [(0, -0.02 * q), (0.012, -0.017), (0.0195, -0.007), (0.020 * q, 0.004), (0.014, 0.015), (0, 0.019 * q)], 'print:cotton', 10, yaw=r.uniform(0, 90), roll=r.uniform(-30, 30))
    item('Cotton', (0.15, 0.028, 0.06), cotton)
    k = Kit(); k.put('medical_tape', (0, -0.022, 0), 0, 1.75); o = k.join('Bandage'); o.location = game_to_blender((-0.13, 0.03, -0.09)); made.append(o)
    return made


# ---------------------------------------------------------------- putting it together

def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene; s.render.threads_mode = 'FIXED'; s.render.threads = 5
    return s


def tris(o):
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles(); return len(me.loop_triangles)


def second_uv(objs, margin):
    """One light picture for all of these objects."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
        if o.data.uv_layers.get('UV2') is None: o.data.uv_layers.new(name='UV2')
        o.data.uv_layers.active = o.data.uv_layers['UV2']
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, rotate_method='AXIS_ALIGNED', scale=True, margin_method='FRACTION', margin=margin, shape_method='AABB')
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs: o.data.uv_layers.active = o.data.uv_layers['UV1']; o.data.uv_layers['UV1'].active_render = True


def export(objs, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_tangents=True, export_normals=True, export_texcoords=True,
                              export_materials='EXPORT', export_image_format='NONE', export_animations=False, export_yup=True, export_cameras=False, export_lights=False)


def split_glass(objs):
    """See-through faces become one object of their own, because they carry no baked light."""
    parts = []
    for o in objs:
        i = o.data.materials.find('room_glass')
        if i < 0: continue
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        old = set(bpy.data.objects)
        for f in o.data.polygons: f.select = f.material_index == i
        for e in o.data.edges: e.select = False
        for v in o.data.vertices: v.select = False
        for f in o.data.polygons:
            if f.select:
                for v in f.vertices: o.data.vertices[v].select = True
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.mesh.separate(type='SELECTED'); bpy.ops.object.mode_set(mode='OBJECT')
        parts += [n for n in bpy.data.objects if n not in old]
    for o in parts + objs:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.material_slot_remove_unused()
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.modifiers.clear(); o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join(); g = bpy.context.view_layer.objects.active; g.name = g.data.name = 'SeeThrough'
    return g


def model():
    fresh()
    s = shell().build()
    lk = Kit(); lk.put('industrial_wall_lamp', (3.0, 2.95, -0.01), 180, 1.25)
    p, k = Part('Furniture'), Kit()
    exam_table(p); trolley(p); bench(p, k); counter(p, k); on_back_wall(p); cages(p, k); fridge(p); shelves(p, k)
    levels = shelf_levels(k); print('SHELF LEVELS', levels)
    shelf_things(p, k, levels); left_side(p, k); right_side(p, k); window_side(p); hanging(p, k)
    k.made += lk.made
    f = p.build(); things = k.join('Props')
    glass = split_glass([f, things])
    for o in (f, s):
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier='w')
    second_uv([s], 0.0016); second_uv([f, things], 0.0011)
    for o in (s, f, things, glass): print('MESH', o.name, 'triangles', tris(o), [m.name for m in o.data.materials])
    export([s], OUT + 'room_shell.glb'); export([f, things, glass], OUT + 'room_things.glb')
    bpy.ops.wm.save_as_mainfile(filepath=WORK + '/room.blend')
    fresh(); t = tray_things()
    for o in t: print('TRAY', o.name, tris(o))
    export(t, OUT + 'room_tray.glb')


def shelf_levels(k):
    """Heights of the boards of the first Poly Haven shelf."""
    me = [o for o in k.made if o.name.startswith('steel_frame')][0].data; area = {}
    for f in me.polygons:
        if f.normal.z > 0.95: y = round(f.center.z / 0.03); area[y] = area.get(y, 0) + f.area
    top = sorted(y for y, a in area.items() if a > 0.12)
    keep = []
    for y in top:
        if not keep or y * 0.03 - keep[-1] > 0.15: keep.append(y * 0.03)
    exact = []
    for y in keep: exact.append(max(f.center.z for f in me.polygons if f.normal.z > 0.95 and abs(f.center.z - y) < 0.032))
    return exact


def pictures():
    s = fresh()
    bpy.ops.import_scene.gltf(filepath=SOURCE + 'cat/my_cat_modeled.glb')
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera = cam
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.35, .35, .4, 1)
    for rot, e, c in (((.9, .3, -.7), 5, (1, .95, .85)), ((1.3, 0, 2.6), 6, (.8, .9, 1))):
        o = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); s.collection.objects.link(o); o.data.energy = e; o.data.color = c; o.rotation_euler = rot; o.data.angle = .2
    s.render.engine = 'CYCLES'; s.cycles.samples = 64; s.cycles.use_denoising = True; s.render.film_transparent = True; s.view_settings.view_transform = 'Standard'
    for name, at, look, size, wide in (('poster_cat', (-.55, -2.6, -.12), (-.02, -.7, .18), (800, 900), 0), ('side_cat', (-6, 0, 0), (0, 0, 0), (1000, 700), 2.15)):
        cam.location = at; cam.rotation_euler = (Vector(look) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 80
        cam.data.type = 'ORTHO' if wide else 'PERSP'
        if wide: cam.data.ortho_scale = wide
        s.render.resolution_x, s.render.resolution_y = size; s.render.filepath = f'{WORK}/{name}.png'; bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------- light

SETS = {'room_shell': ['Shell'], 'room_things': ['Furniture', 'Props']}


def bake():
    bpy.ops.wm.open_mainfile(filepath=WORK + '/room.blend')
    s = bpy.context.scene; s.render.threads_mode = 'FIXED'; s.render.threads = 5
    L = json.load(open(ROOT + '/tools/light.json'))
    bpy.data.objects['SeeThrough'].hide_render = True
    # A simple alley outside, so that the window gets the right light
    def slab(name, c, size, col):
        bpy.ops.mesh.primitive_cube_add(size=1, location=game_to_blender(c)); o = bpy.context.object; o.name = name; o.scale = (size[0], size[2], size[1])
        m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes.clear(); d = m.node_tree.nodes.new('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value = (*col, 1)
        out = m.node_tree.nodes.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(d.outputs[0], out.inputs[0]); o.data.materials.append(m)
    slab('ground', (0, -0.26, -30), (30, 0.5, 60), (.20, .18, .16))
    for x in (-1, 1): slab('side', (x * 5.8, 4, -30.4), (1, 8, 60), (.30, .19, .14))
    # Sky: the same picture and the same turn as in the game
    w = bpy.data.worlds.new('sky'); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
    env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(ROOT + '/assets/sky/sunset.hdr')
    # Blender: u = 0.5 looks to -y... measured in direction terms: u = atan2(y, -x) / 2pi + 0.5. The game: u - turn = atan2(x, -z) / 2pi
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.vector_type = 'POINT'
    mp.inputs['Rotation'].default_value = (0, 0, sky_angle(L['sky_turn']))
    nt.links.new(tc.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], env.inputs[0]); nt.links.new(env.outputs[0], bg.inputs[0])
    # Lamps. Colours are light colours, strengths in watts
    groups = {'lamps': [], 'front': [], 'small': [], 'sun': []}
    def lamp(group, kind, at, look, power, col, size=0.1, size_y=None, angle=None):
        d = bpy.data.lights.new('l', kind); o = bpy.data.objects.new('l', d); s.collection.objects.link(o); d.energy = power; d.color = col
        o.location = game_to_blender(at); o.rotation_euler = (game_to_blender(look) - game_to_blender(at)).to_track_quat('-Z', 'Y').to_euler()
        if kind == 'AREA':
            d.size = size
            if size_y: d.shape = 'RECTANGLE'; d.size_y = size_y
        elif kind == 'SPOT': d.shadow_soft_size = size; d.spot_size = math.radians(angle); d.spot_blend = 0.6
        elif kind == 'POINT': d.shadow_soft_size = size
        o['watt'] = power; groups[group].append(o); return o
    cool = (0.86, 0.95, 1.0)
    for x in (-1.5, 1.5):
        for z in (3.6, 6.6, 9.0): lamp('lamps' if z > 5 else 'front', 'AREA', (x, Y1 - 0.03, z), (x, 0, z), 62, cool, 0.5, 1.1)
    lamp('small', 'SPOT', (-0.38, 2.88, 5.2), (0, 1.0, 5.0), 330, (1.0, 0.97, 0.90), 0.16, angle=62)
    lamp('small', 'AREA', (1.17, 1.63, 9.80), (1.17, 0, 9.80), 7, (1.0, 0.96, 0.88), 0.9, 0.03)
    lamp('small', 'AREA', (-3.42, 1.74, 9.60), (-3.42, 0, 9.60), 5, cool, 0.45, 0.08)
    lamp('small', 'POINT', (-3.86, 1.36, 4.85), (0, 0, 0), 5, (1.0, 0.78, 0.5), 0.03)
    lamp('small', 'AREA', (-4.05, 1.06, 5.30), (-3, 1.06, 5.1), 1.5, (0.5, 0.75, 1.0), 0.4)
    lamp('small', 'AREA', (0, 4.42, -0.23), (0, 4.2, -3), 40, (1.0, 0.93, 0.78), 2.6, 0.5)
    lamp('small', 'POINT', (3.0, 2.95, -0.22), (0, 0, 0), 26, (1.0, 0.75, 0.45), 0.05)
    sun = lamp('sun', 'SUN', L['sun_from'], (0, 0, 0), math.pi * L['sun_energy'], srgb(L['sun_colour'])); sun.data.angle = math.radians(0.8)
    s.render.engine = 'CYCLES'; s.cycles.samples = SAMPLES; s.cycles.use_denoising = False; s.cycles.use_adaptive_sampling = False
    s.cycles.max_bounces = 8; s.cycles.diffuse_bounces = 8; s.cycles.sample_clamp_indirect = 8; s.cycles.caustics_reflective = False; s.cycles.caustics_refractive = False
    b = s.render.bake; b.use_pass_color = False; b.use_clear = True; b.margin = 6; b.margin_type = 'EXTEND'; b.target = 'IMAGE_TEXTURES'
    for name, names in SETS.items():
        objs = [bpy.data.objects[n] for n in names]
        img = bpy.data.images.new(name, SIZE, SIZE, float_buffer=True, alpha=False); img.colorspace_settings.name = 'Non-Color'
        mats = {m for o in objs for m in o.data.materials}
        for m in mats: n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; n.name = 'TARGET'; m.node_tree.nodes.active = n
        for o in objs: o.data.uv_layers.active = o.data.uv_layers['UV2']
        # The colour pictures must keep using the first UV map
        for m in mats:
            for t in [t for t in m.node_tree.nodes if t.type == 'TEX_IMAGE' and t.name != 'TARGET']:
                u = m.node_tree.nodes.new('ShaderNodeUVMap'); u.uv_map = 'UV1'; m.node_tree.links.new(u.outputs[0], t.inputs[0])
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        for part in PASSES:
            # 'all' = everything but the sun in one go, already mixed
            bg.inputs[1].default_value = MIX['sky'] if part == 'all' else 1.0 if part == 'sky' else 0.0
            for g, ls in groups.items():
                for o in ls:
                    o.hide_render = not (g == part or part == 'all' and g != 'sun' and MIX[g] > 0)
                    o.data.energy = o['watt'] * (MIX[g] if part == 'all' else 1.0)
            b.use_pass_direct = part != 'sun'; b.use_pass_indirect = True
            bpy.ops.object.bake(type='DIFFUSE', use_clear=True, margin=6)
            a = np.empty(SIZE * SIZE * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(SIZE, SIZE, 4)[..., :3]
            np.save(f'{WORK}/{name}_{part}.npy', a); print('BAKED', name, part, 'mean', a[a.sum(2) > 0].mean(0), flush=True)
        for m in mats: m.node_tree.nodes.remove(m.node_tree.nodes['TARGET'])


def srgb(c): return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def sky_angle(turn):
    """Turn about the upright axis so that Blender's sky shows what the game shows.
    Game: picture column of direction d = atan2(x, -z) / tau + turn. Blender: atan2(-y, x) ... see check in bake_check()."""
    # Blender's equirect: u = -atan2(dy, dx) / tau + 0.5. The game's -z is Blender's +y and x is x,
    # so a = atan2(dy, dx) = tau / 4 - tau * g, where g is the game's column. u = g - 1/4 + 1/2. We need u = g + turn.
    # Turning the lookup direction by r changes a by +r, so u by -r / tau: 0.25 - r / tau = turn
    return (0.25 - turn) * math.tau


def mix():
    s = fresh()
    for name in SETS:
        a = sum(np.load(f'{WORK}/{name}_{k}.npy').astype(np.float32) * (1.0 if k == 'all' else MIX[k]) for k in PASSES if k == 'all' or MIX[k] > 0)
        n = a.shape[0]
        a = denoise(s, a, n)
        a = fill(a)
        img = bpy.data.images.new(name, n, n, float_buffer=True, alpha=False); img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(np.dstack([np.maximum(a, 0), np.ones((n, n), np.float32)]).ravel().astype(np.float32))
        f = s.render.image_settings; f.media_type = 'IMAGE'; f.file_format = 'OPEN_EXR'; f.color_mode = 'RGB'; f.color_depth = '16'; f.exr_codec = 'ZIP'
        s.view_settings.view_transform = 'Raw'
        img.file_format = 'OPEN_EXR'; img.save_render(f'{OUT}{name}_light.exr', scene=s)
        print('LIGHT', name, n, 'mean', a.mean(), 'max', a.max())


def fill(a):
    """Empty places between the pieces take the colour next to them, so that no dark line shows at an edge."""
    a = a.copy()
    for _ in range(24):
        empty = a.sum(2) <= 1e-6
        if not empty.any(): break
        tot, cnt = np.zeros_like(a), np.zeros(a.shape[:2], np.float32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            b = np.roll(a, d, ax); ok = b.sum(2) > 1e-6; tot += b * ok[..., None]; cnt += ok
        put = empty & (cnt > 0); a[put] = tot[put] / cnt[put][:, None]
    return a


def denoise(s, a, n):
    """Blender's own picture cleaner (Open Image Denoise), through a tiny compositor."""
    src = bpy.data.images.new('noisy', n, n, float_buffer=True, alpha=False); src.colorspace_settings.name = 'Non-Color'
    src.pixels.foreach_set(np.dstack([a, np.ones((n, n), np.float32)]).ravel().astype(np.float32)); src.update()
    src.file_format = 'OPEN_EXR'; tmp = f'{WORK}/noisy.exr'; f = s.render.image_settings; f.media_type = 'IMAGE'; f.file_format = 'OPEN_EXR'; f.color_mode = 'RGB'; f.color_depth = '32'
    s.view_settings.view_transform = 'Raw'; src.save_render(tmp, scene=s)
    img = bpy.data.images.load(tmp, check_existing=False); img.colorspace_settings.name = 'Non-Color'
    g = bpy.data.node_groups.new('clean', 'CompositorNodeTree'); s.compositing_node_group = g
    g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    i = g.nodes.new('CompositorNodeImage'); i.image = img; d = g.nodes.new('CompositorNodeDenoise'); o = g.nodes.new('NodeGroupOutput')
    g.links.new(i.outputs[0], d.inputs[0]); g.links.new(d.outputs[0], o.inputs[0])
    if s.camera is None: c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera = c
    s.render.engine = 'BLENDER_WORKBENCH'; s.render.resolution_x = s.render.resolution_y = n; s.render.resolution_percentage = 100; s.render.filepath = f'{WORK}/clean.exr'
    bpy.ops.render.render(write_still=True)
    out = bpy.data.images.load(f'{WORK}/clean.exr', check_existing=False); out.colorspace_settings.name = 'Non-Color'
    r = np.empty(n * n * 4, np.float32); out.pixels.foreach_get(r); r = r.reshape(n, n, 4)[..., :3]
    print('DENOISE changed by', np.abs(r - a).mean(), 'of', a.mean())
    # Untouched border colours stay, so that no black creeps in at the seams
    return np.where(a.sum(2, keepdims=True) > 0, r, a)


{'pictures': pictures, 'model': model, 'bake': bake, 'mix': mix}[STEP]()
