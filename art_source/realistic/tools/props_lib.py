"""Helpers for tools/build_props.py (runs inside Blender): loading sources, materials, and "baking" a group of
objects into one mesh with one set of pictures (colour, normal, shade+roughness+metal).
Blender axes here: x right, y forward (the way the cat runs), z up. The player looks at an object from -y."""
import bpy, bmesh, json, math, os, random
import numpy as np
from mathutils import Vector, Matrix, noise

THREADS = 5
ROOT = OUT = TMP = ART = ''
CELLS = {}      # which cell of the shared contact shadow picture a prop uses


def setup(root, art, tmp):
    global ROOT, OUT, TMP, ART
    ROOT, ART, TMP = root, art, tmp
    OUT = root + '/assets/props/'
    os.makedirs(OUT, exist_ok=True)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.render.threads_mode = 'FIXED'
    s.render.threads = THREADS
    s.cycles.use_denoising = False
    w = bpy.data.worlds.new('w')
    s.world = w


# ------------------------------------------------------------- objects

def load(path):
    """Imports a glTF and returns its mesh objects, moved to plain world space."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    out = []
    for o in new:
        if o.type == 'MESH':
            m = o.matrix_world.copy()
            o.parent = None
            o.data = o.data.copy()
            o.data.transform(m)
            o.matrix_world = Matrix()
            out.append(o)
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    return out


def polyhaven(name):
    return load(f'{ART}/polyhaven/{name}/{name}_1k.gltf')


def add(name, verts, faces, mat=None, uvs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    if uvs is not None:
        l = me.uv_layers.new(name='UVMap')
        for i, p in enumerate(uvs):
            l.data[i].uv = p
    if smooth:
        me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        me.materials.append(mat)
    return o


def only(o, more=()):
    bpy.ops.object.select_all(action='DESELECT')
    for x in more:
        x.select_set(True)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def modify(o, kind, **kw):
    m = o.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(m, k, v)
    only(o)
    bpy.ops.object.modifier_apply(modifier=m.name)
    return o


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def thin(o, target):
    """Fewer triangles, same look."""
    t = tris(o)
    if t > target:
        modify(o, 'DECIMATE', ratio=target / t)
        clean_normals(o)
    return o


def clean_normals(o, angle=38):
    """Forgets the normals of the original model (they do not fit after thinning) and makes new ones."""
    only(o)
    if o.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    return o


def copy(o):
    c = o.copy()
    c.data = o.data.copy()
    bpy.context.scene.collection.objects.link(c)
    return c


def move(o, at=(0, 0, 0), turn=(0, 0, 0), size=1.0):
    """Turn (degrees), scale and move, written into the vertices."""
    s = size if isinstance(size, (tuple, list)) else (size,) * 3
    m = Matrix.Translation(at)
    for i, ax in ((2, 'Z'), (1, 'Y'), (0, 'X')):
        m = m @ Matrix.Rotation(math.radians(turn[i]), 4, ax)
    o.data.transform(m @ Matrix.Diagonal((*s, 1)))
    if s[0] * s[1] * s[2] < 0:
        o.data.flip_normals()
    o.data.update()
    return o


def join(objs):
    if len(objs) > 1:
        for o in objs:      # the same name of the UV layer, so that joining keeps it
            if o.data.uv_layers:
                o.data.uv_layers.active.name = 'UVMap'
        only(objs[0], objs)
        bpy.ops.object.join()
    return objs[0]


def bounds(objs):
    v = np.concatenate([np.array([tuple(x.co) for x in o.data.vertices]) for o in objs])
    return v.min(0), v.max(0)


def box(name, size, at=(0, 0, 0), turn=(0, 0, 0), mat=None, edge=0.01, segments=2, scale=1.0):
    """Box with rounded edges and UVs in metres (times scale)."""
    x, y, z = [s / 2 for s in size]
    o = add(name, [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)],
            [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat)
    if edge:
        modify(o, 'BEVEL', width=min(edge, min(x, y, z) * .9), segments=segments, limit_method='NONE', harden_normals=False)
        o.data.shade_smooth()
        weighted(o)
    cube_uv(o, scale)
    return move(o, at, turn)


def weighted(o):
    modify(o, 'WEIGHTED_NORMAL', keep_sharp=True, weight=100)


def cube_uv(o, scale=1.0, shift=None):
    """Box mapping: one UV unit is 1 / scale metres. Long side along v."""
    me = o.data
    l = me.uv_layers.active or me.uv_layers.new(name='UVMap')
    sh = shift or (random.random(), random.random())
    for p in me.polygons:
        n = [abs(c) for c in p.normal]
        a = n.index(max(n))
        ax = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[a]
        for i in p.loop_indices:
            c = me.vertices[me.loops[i].vertex_index].co
            l.data[i].uv = (c[ax[0]] * scale + sh[0], c[ax[1]] * scale + sh[1])


def tube(name, points, radius, sides=8, mat=None, scale=1.0, ends=True):
    """A round bar through points; radius may be one number or one per point."""
    P = [Vector(p) for p in points]
    R = radius if isinstance(radius, (list, tuple)) else [radius] * len(P)
    v, f, uv = [], [], []
    up = Vector((0, 0, 1))
    d0 = (P[1] - P[0]).normalized()
    side = d0.cross(up if abs(d0.z) < .9 else Vector((1, 0, 0))).normalized()
    run = 0.0
    runs = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        side = (side - d * side.dot(d)).normalized()
        b = d.cross(side)
        if i:
            run += (p - P[i - 1]).length
        runs.append(run)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            v.append(p + (side * math.cos(a) + b * math.sin(a)) * R[i])
    for i in range(len(P) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            f.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
            w = 2 * math.pi * R[i] * scale / sides
            uv += [(k * w, runs[i] * scale), ((k + 1) * w, runs[i] * scale), ((k + 1) * w, runs[i + 1] * scale), (k * w, runs[i + 1] * scale)]
    if ends:
        for i, order in ((0, -1), (len(P) - 1, 1)):
            ring = [i * sides + k for k in range(sides)][::order]
            f.append(tuple(ring))
            uv += [(math.cos(2 * math.pi * k / sides) * R[i] * scale, math.sin(2 * math.pi * k / sides) * R[i] * scale) for k in range(sides)]
    o = add(name, v, f, mat, uv)
    fix_normals(o)
    if ends:
        o.data.set_sharp_from_angle(angle=math.radians(50))
    return o


def lathe(name, profile, sides=24, mat=None, turn=(0, 90, 0), at=(0, 0, 0)):
    """Turned shape: profile = [(radius, height)]. The axis points along x unless turn says otherwise."""
    v, f, uv = [], [], []
    run = [0]
    for a, b in zip(profile, profile[1:]):
        run.append(run[-1] + math.dist(a, b))
    for r, h in profile:
        for k in range(sides):
            a = 2 * math.pi * k / sides
            v.append((r * math.cos(a), r * math.sin(a), h))
    n = len(profile)
    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            f.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
            uv += [(k / sides, run[i]), ((k + 1) / sides, run[i]), ((k + 1) / sides, run[i + 1]), (k / sides, run[i + 1])]
    o = add(name, v, f, mat, uv)
    fix_normals(o)
    o.data.set_sharp_from_angle(angle=math.radians(40))
    return move(o, at, turn)


def fix_normals(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


def drop(things, still, frames=140, squash=.94):
    """Lets things fall onto the still objects with Blender's physics, so that piles look like real piles.
    squash < 1 lets soft bags sink into each other a little."""
    sc = bpy.context.scene
    if sc.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    sc.rigidbody_world.point_cache.frame_end = frames + 1
    sc.rigidbody_world.substeps_per_frame = 20
    for o in things:        # the physics needs the origin in the middle of the thing
        lo, hi = bounds([o])
        c = Vector((lo + hi) / 2)
        o.data.transform(Matrix.Diagonal((1 / squash,) * 3 + (1,)) @ Matrix.Translation(-c))
        o.scale = (squash,) * 3
        o.location = c
    for o, kind in [(o, 'PASSIVE') for o in still] + [(o, 'ACTIVE') for o in things]:
        only(o)
        bpy.ops.rigidbody.object_add(type=kind)
        r = o.rigid_body
        r.collision_shape = 'MESH' if kind == 'PASSIVE' else 'CONVEX_HULL'
        r.friction, r.restitution, r.use_margin, r.collision_margin = .95, 0, True, .002
        r.linear_damping, r.angular_damping = .2, .6
    for f in range(1, frames + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    place = {o: o.evaluated_get(dg).matrix_world.copy() for o in things}
    for o in things + still:
        only(o)
        bpy.ops.rigidbody.object_remove()
    for o in things:
        q = place[o]
        o.matrix_world = Matrix()
        o.data.transform(Matrix.Translation(q.translation) @ q.to_quaternion().to_matrix().to_4x4())       # back to full size
        o.data.update()
    return things


# ------------------------------------------------------------- cloth

def panel(name, outline, h, mat, seams=None, gap=.03):
    """Flat cloth cut out along outline (points in metres, x and up), triangles about h wide.
    With seams (a list of edge numbers) it gets a front and a back that are sewn together along these edges.
    UVs are the flat pattern in metres, so stripes follow the cloth."""
    from mathutils.geometry import delaunay_2d_cdt
    n = len(outline)
    rim, edge_of = [], []
    for i in range(n):
        a, b = Vector(outline[i]), Vector(outline[(i + 1) % n])
        k = max(1, round((b - a).length / h))
        for j in range(k):
            rim.append(a.lerp(b, j / k))
            edge_of.append((i, j == 0))
    xs, zs = [q[0] for q in outline], [q[1] for q in outline]
    pts = list(rim)
    row = 0
    z = min(zs)
    while z < max(zs):
        x = min(xs) + (row % 2) * h / 2
        while x < max(xs):
            q = Vector((x, z))
            if _inside(q, outline) and _to_rim(q, outline) > h * .45:
                pts.append(q)
            x += h
        z += h * .866
        row += 1
    r = len(rim)
    co, _, fs, orig, _, _ = delaunay_2d_cdt(pts, [], [list(range(r))], 1, 1e-5)
    back_of = {}
    v = [(c.x, 0 if seams is None else -gap / 2, c.y) for c in co]
    f = [tuple(q) for q in fs]
    if seams is not None:
        def sewn(i):
            for o in orig[i]:
                if o < r:
                    e, corner = edge_of[o]
                    if e in seams or (corner and (e - 1) % n in seams):
                        return True
            return False
        for i, c in enumerate(co):
            if sewn(i):
                back_of[i] = i
                v[i] = (c.x, 0, c.y)
            else:
                back_of[i] = len(v)
                v.append((c.x, gap / 2, c.y))
        f += [tuple(back_of[i] for i in q[::-1]) for q in fs]
    uvs = [(v[i][0], v[i][2]) for q in f for i in q]
    o = add(name, v, f, mat, uvs)
    # the front has to look at the player (-y)
    if o.data.polygons[0].normal.y > 0:
        o.data.flip_normals()
    return o


def _to_rim(p, poly):
    best = 9.0
    for i in range(len(poly)):
        a, b = Vector(poly[i - 1]), Vector(poly[i])
        t = max(0, min(1, (p - a).dot(b - a) / (b - a).length_squared))
        best = min(best, (p - a.lerp(b, t)).length)
    return best


def _inside(p, poly):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[i - 1]
        if (y1 > p.y) != (y2 > p.y) and p.x < (x2 - x1) * (p.y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def hang(o, pins, squeeze=1.0, frames=70, wind=0.0, puff=0.0, stiff=.6, seed=1, target=1500):
    """Cloth simulation. pins: [(x, up, radius)] in the cloth's own flat space; those points stay where they are.
    squeeze < 1 pushes the cloth together sideways first, which makes it fall in folds."""
    me, name = o.data, o.name
    g = o.vertex_groups.new(name='pin')
    for v in me.vertices:
        for x, z, r in pins:
            if math.hypot(v.co.x - x, v.co.z - z) < r:
                g.add([v.index], 1, 'REPLACE')
    o.shape_key_add(name='flat')
    k = o.shape_key_add(name='start')
    for i, v in enumerate(me.vertices):
        w = noise.noise(Vector((v.co.x * 5, v.co.z * .5, seed * 7.3))) * .05
        k.data[i].co = Vector((v.co.x * squeeze, v.co.y + (w if squeeze < 1 or wind else 0), v.co.z))
    k.value = 1
    c = o.modifiers.new('cloth', 'CLOTH')
    s = c.settings
    s.quality, s.mass, s.air_damping = 7, .25, 1.5
    s.tension_stiffness = s.compression_stiffness = 18
    s.shear_stiffness, s.bending_stiffness = 6, stiff
    s.vertex_group_mass = 'pin'
    s.rest_shape_key = me.shape_keys.key_blocks['flat']
    if puff:
        s.use_pressure, s.uniform_pressure_force = True, puff
    c.collision_settings.use_collision = False
    c.point_cache.frame_end = frames + 1
    if wind:
        f = bpy.data.objects.new('wind', None)
        bpy.context.scene.collection.objects.link(f)
        only(f)
        bpy.ops.object.forcefield_toggle()
        f.field.type, f.field.strength, f.field.noise, f.field.seed = 'WIND', wind, 4.0, seed
        f.rotation_euler = (math.radians(90), 0, math.radians(25))
    sc = bpy.context.scene
    for i in range(1, frames + 1):
        sc.frame_set(i)
    new = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    if wind:
        bpy.data.objects.remove(f)
    fine = bpy.data.objects.new('fine', new)
    sc.collection.objects.link(fine)
    bpy.data.objects.remove(o)
    modify(fine, 'SMOOTH', factor=.4, iterations=2)
    fine.data.shade_smooth()
    # fewer triangles, but the soft shading of the fine cloth
    low = copy(fine)
    t = tris(low)
    if t > target:
        modify(low, 'DECIMATE', ratio=target / t)
    m = low.modifiers.new('n', 'DATA_TRANSFER')
    m.object, m.use_loop_data, m.data_types_loops, m.loop_mapping = fine, True, {'CUSTOM_NORMAL'}, 'POLYINTERP_NEAREST'
    only(low)
    bpy.ops.object.modifier_apply(modifier='n')
    bpy.data.objects.remove(fine)
    low.name = name
    return low


# ------------------------------------------------------------- materials

class Mat:
    """A Principled material that is easy to change step by step."""

    def __init__(self, mat):
        self.m = mat
        self.t = mat.node_tree
        self.p = next(n for n in self.t.nodes if n.type == 'BSDF_PRINCIPLED')

    def node(self, kind, **kw):
        n = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def source(self, name):
        s = self.p.inputs[name]
        if s.is_linked:
            return s.links[0].from_socket
        if name == 'Base Color':
            n = self.node('ShaderNodeRGB')
            n.outputs[0].default_value = s.default_value
        else:
            n = self.node('ShaderNodeValue')
            n.outputs[0].default_value = s.default_value
        return n.outputs[0]

    def tint(self, c=(1, 1, 1), hue=0.5, sat=1.0, val=1.0):
        """Recolours what is there: hue/saturation/value first, then multiply."""
        h = self.node('ShaderNodeHueSaturation')
        h.inputs['Hue'].default_value, h.inputs['Saturation'].default_value, h.inputs['Value'].default_value = hue, sat, val
        self.link(self.source('Base Color'), h.inputs['Color'])
        x = self.node('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        x.inputs[0].default_value = 1
        self.link(h.outputs[0], x.inputs[6])
        x.inputs[7].default_value = (*c, 1)
        self.link(x.outputs[2], self.p.inputs['Base Color'])
        return self

    def mix(self, mask, colour=None, rough=None, metal=None):
        """Paints a flat colour / roughness / metal where mask is 1."""
        if colour is not None:
            x = self.node('ShaderNodeMix', data_type='RGBA')
            self.link(mask, x.inputs[0])
            self.link(self.source('Base Color'), x.inputs[6])
            if isinstance(colour, tuple):
                x.inputs[7].default_value = (*colour, 1)
            else:
                self.link(colour, x.inputs[7])
            self.link(x.outputs[2], self.p.inputs['Base Color'])
        for name, val in (('Roughness', rough), ('Metallic', metal)):
            if val is not None:
                x = self.node('ShaderNodeMix')
                self.link(mask, x.inputs[0])
                self.link(self.source(name), x.inputs[2])
                x.inputs[3].default_value = val
                self.link(x.outputs[0], self.p.inputs[name])
        return self

    def scale(self, name, k, add=0.0):
        """Makes the roughness or the metal stronger or weaker everywhere."""
        n = self.node('ShaderNodeMath', operation='MULTIPLY_ADD', use_clamp=True)
        self.link(self.source(name), n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = k, add
        self.link(n.outputs[0], self.p.inputs[name])
        return self

    def math(self, op, a, b=None, c=None):
        n = self.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def ramp(self, v, a, b):
        n = self.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        self.link(v, n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = a, b
        return n.outputs[0]

    def noise(self, scale=5.0, detail=6.0, stretch=(1, 1, 1), rough=.6):
        g = self.node('ShaderNodeNewGeometry')
        mp = self.node('ShaderNodeVectorMath', operation='MULTIPLY')
        self.link(g.outputs['Position'], mp.inputs[0])
        mp.inputs[1].default_value = stretch
        n = self.node('ShaderNodeTexNoise')
        self.link(mp.outputs[0], n.inputs['Vector'])
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, rough
        return n.outputs[0]

    def height(self):
        g = self.node('ShaderNodeNewGeometry')
        s = self.node('ShaderNodeSeparateXYZ')
        self.link(g.outputs['Position'], s.inputs[0])
        return s.outputs[2]

    def grime(self, top=0.5, amount=0.7, colour=(.09, .07, .055), rough=.9):
        """Splashed dirt that gets thicker towards the ground."""
        h = self.math('SUBTRACT', 1.0, self.math('DIVIDE', self.height(), top))
        n = self.noise(7, 8, (1, 1, .5))
        m = self.math('ADD', h, self.math('MULTIPLY', self.math('SUBTRACT', n, .5), 1.6))
        return self.mix(self.math('MULTIPLY', self.ramp(m, 0.05, .95), amount), colour, rough, 0.0)

    def stencil(self, path, x, z, w, h, colour=(.75, .74, .7), rough=.6, strength=.9, lying=False):
        """Sprays a mask picture onto the side that faces the player, centred at (x, z). lying: from above, at (x, y)."""
        up, face = (1, 2) if lying else (2, 1)
        g = self.node('ShaderNodeNewGeometry')
        s = self.node('ShaderNodeSeparateXYZ')
        self.link(g.outputs['Position'], s.inputs[0])
        c = self.node('ShaderNodeCombineXYZ')
        self.link(self.math('DIVIDE', self.math('SUBTRACT', s.outputs[0], x - w / 2), w), c.inputs[0])
        self.link(self.math('DIVIDE', self.math('SUBTRACT', s.outputs[up], z - h / 2), h), c.inputs[1])
        t = self.node('ShaderNodeTexImage', image=_image(path, True), extension='CLIP')
        self.link(c.outputs[0], t.inputs[0])
        n = self.node('ShaderNodeSeparateXYZ')
        self.link(g.outputs['Normal'], n.inputs[0])
        front = self.math('GREATER_THAN', n.outputs[2], .5) if lying else self.math('LESS_THAN', n.outputs[1], -.6)
        near = self.math('LESS_THAN', s.outputs[face], 9 if lying else 0)
        return self.mix(self.math('MULTIPLY', self.math('MULTIPLY', self.math('MULTIPLY', t.outputs[0], front), near), strength), colour, rough, 0.0)

    def boxed(self, tex, size=1.0, ext='_a.jpg'):
        """A tiling picture laid onto the object from six sides, size metres wide. Needs no UVs."""
        g = self.node('ShaderNodeNewGeometry')
        m = self.node('ShaderNodeVectorMath', operation='SCALE')
        self.link(g.outputs['Position'], m.inputs[0])
        m.inputs[3].default_value = 1 / size
        t = self.node('ShaderNodeTexImage', image=_image(f'{ROOT}/assets/tex/{tex}{ext}', ext != '_a.jpg'), projection='BOX', projection_blend=.1)
        self.link(m.outputs[0], t.inputs[0])
        return t.outputs[0]

    def rust(self, amount=.8, spread=.5, dist=.05):
        """Rust that starts at edges and seams and runs down in streaks."""
        a = self.node('ShaderNodeAmbientOcclusion', samples=5)
        a.inputs['Distance'].default_value = dist
        b = self.node('ShaderNodeAmbientOcclusion', samples=5, inside=True)      # sharp outer edges
        b.inputs['Distance'].default_value = dist * .5
        near = self.math('MAXIMUM', self.math('SUBTRACT', 1.0, a.outputs['AO']), self.math('MULTIPLY', self.math('SUBTRACT', 1.0, b.outputs['AO']), 1.0))
        run = self.noise(9, 6, (1, 1, .12))
        spot = self.noise(4.5, 10, (1, 1, .8), .7)
        v = self.math('ADD', self.math('MULTIPLY', near, .8), self.math('ADD', self.math('MULTIPLY', run, .45), self.math('MULTIPLY', spot, .75)))
        lo = 1.05 - spread * .45
        soft = self.ramp(v, lo - .1, lo + .1)
        core = self.ramp(v, lo + .04, lo + .16)
        shade = self.node('ShaderNodeMix', data_type='RGBA')
        self.link(self.noise(40, 4), shade.inputs[0])
        shade.inputs[6].default_value, shade.inputs[7].default_value = (.055, .02, .008, 1), (.26, .095, .03, 1)
        self.mix(self.math('MULTIPLY', soft, amount * .55), shade.outputs[2], .85, 0.0)
        return self.mix(self.math('MULTIPLY', core, amount), shade.outputs[2], .92, 0.0)

    def dent(self, strength=.25, scale=3.0, distance=.02):
        """Soft dents in sheet metal."""
        b = self.node('ShaderNodeBump')
        b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = strength, distance
        self.link(self.noise(scale, 2, (1, 1, 1), .4), b.inputs['Height'])
        if self.p.inputs['Normal'].is_linked:
            self.link(self.p.inputs['Normal'].links[0].from_socket, b.inputs['Normal'])
        self.link(b.outputs[0], self.p.inputs['Normal'])
        return self

    def stripes(self, along, width, part, colour, strength=1.0, shift=0.0):
        """Woven stripes in pattern space. along: 0 = upright stripes, 1 = lying stripes."""
        u = self.node('ShaderNodeUVMap', uv_map='UVMap')
        s = self.node('ShaderNodeSeparateXYZ')
        self.link(u.outputs[0], s.inputs[0])
        f = self.math('FRACT', self.math('ADD', self.math('DIVIDE', s.outputs[along], width), 50.0 + shift))
        return self.mix(self.math('MULTIPLY', self.math('LESS_THAN', f, part), strength), colour)

    def pattern(self, path, x0, z0, x1, z1, colour, strength=1.0):
        """Paints a mask picture in pattern space between two corners (stitches, pockets, prints)."""
        u = self.node('ShaderNodeUVMap', uv_map='UVMap')
        m = self.node('ShaderNodeMapping', vector_type='POINT')
        self.link(u.outputs[0], m.inputs[0])
        m.inputs['Location'].default_value = (-x0 / (x1 - x0), -z0 / (z1 - z0), 0)
        m.inputs['Scale'].default_value = (1 / (x1 - x0), 1 / (z1 - z0), 1)
        t = self.node('ShaderNodeTexImage', image=_image(path, True), extension='CLIP')
        self.link(m.outputs[0], t.inputs[0])
        return self.mix(self.math('MULTIPLY', t.outputs[0], strength), colour)

    def creases(self, strength=.5, scale=5.0, upright=.35, distance=.02):
        """Soft wrinkles in cloth, in pattern space, longer than wide, plus the sharper lines left by folding."""
        u = self.node('ShaderNodeUVMap', uv_map='UVMap')
        m = self.node('ShaderNodeVectorMath', operation='MULTIPLY')
        self.link(u.outputs[0], m.inputs[0])
        m.inputs[1].default_value = (1, upright, 1)
        n = self.node('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Distortion'].default_value = scale, 3, .8
        self.link(m.outputs[0], n.inputs['Vector'])
        ridge = self.math('ABSOLUTE', self.math('SUBTRACT', n.outputs[0], .5))
        h = self.math('ADD', self.math('MULTIPLY', n.outputs[0], .6), self.math('MULTIPLY', self.math('POWER', self.math('SUBTRACT', 1.0, ridge), 8.0), .5))
        b = self.node('ShaderNodeBump')
        b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = strength, distance
        self.link(h, b.inputs['Height'])
        if self.p.inputs['Normal'].is_linked:
            self.link(self.p.inputs['Normal'].links[0].from_socket, b.inputs['Normal'])
        self.link(b.outputs[0], self.p.inputs['Normal'])
        return self

    def corners(self, amount=.6, dist=.06, colour=(.05, .04, .035), rough=.9):
        """Dirt that collects where surfaces meet."""
        a = self.node('ShaderNodeAmbientOcclusion', samples=5)
        a.inputs['Distance'].default_value = dist
        m = self.ramp(self.math('SUBTRACT', self.math('ADD', a.outputs['AO'], self.math('MULTIPLY', self.noise(14), .5)), .25), .95, .35)
        return self.mix(self.math('MULTIPLY', m, amount), colour, rough)


def _image(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return im


def plain(name, c=(.5, .5, .5), rough=.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    r = Mat(m)
    r.p.inputs['Base Color'].default_value = (*c, 1)
    r.p.inputs['Roughness'].default_value, r.p.inputs['Metallic'].default_value = rough, metal
    return r


def textured(name, tex, scale=1.0, normal=1.0, folder=None, ext='.jpg'):
    """A material from assets/tex/<tex>_a/_n/_orm.jpg, or from any folder with the same endings."""
    r = plain(name)
    base = (folder or ROOT + '/assets/tex/') + tex
    uv = r.node('ShaderNodeUVMap', uv_map='UVMap')
    mp = r.node('ShaderNodeVectorMath', operation='SCALE')
    r.link(uv.outputs[0], mp.inputs[0])
    mp.inputs[3].default_value = scale

    def tex_node(end, data):
        n = r.node('ShaderNodeTexImage', image=_image(base + end, data))
        r.link(mp.outputs[0], n.inputs[0])
        return n
    r.link(tex_node('_a' + ext, False).outputs[0], r.p.inputs['Base Color'])
    if os.path.exists(base + '_orm' + ext):
        s = r.node('ShaderNodeSeparateColor')
        r.link(tex_node('_orm' + ext, True).outputs[0], s.inputs[0])
        r.link(s.outputs[1], r.p.inputs['Roughness'])
        r.link(s.outputs[2], r.p.inputs['Metallic'])
    if os.path.exists(base + '_n' + ext):
        n = r.node('ShaderNodeNormalMap', uv_map='UVMap')
        n.inputs['Strength'].default_value = normal
        r.link(tex_node('_n' + ext, True).outputs[0], n.inputs['Color'])
        r.link(n.outputs[0], r.p.inputs['Normal'])
    return r


# ------------------------------------------------------------- one mesh, one set of pictures

def _new_image(name, size, data):
    im = bpy.data.images.new(name, size[0], size[1], float_buffer=data)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return im


def _pixels(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)[::-1, :, :3]


def save(arr, path, quality=92):
    """arr: rows from the top, 0..1, rgb or rgba. Written with Blender's own writer (no Pillow in Blender)."""
    h, w = arr.shape[:2]
    a = np.ones((h, w, 4), np.float32)
    a[..., :arr.shape[2]] = arr
    im = bpy.data.images.new('save', w, h, alpha=arr.shape[2] == 4)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(a[::-1].ravel())
    im.filepath_raw = path
    im.file_format = 'PNG' if path.endswith('.png') else 'JPEG'
    im.save(quality=quality)
    bpy.data.images.remove(im)


def atlas_uv(o, margin=.004, keep=None):
    """A second UV layer where every island has its own place and the right size."""
    me = o.data
    me.uv_layers['UVMap'].active_render = True      # materials keep reading the old layer
    l = me.uv_layers.new(name='atlas', do_init=True)
    me.uv_layers.active = l
    only(o)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=margin, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    if keep:
        me.uv_layers.active = me.uv_layers['UVMap']


def bake(o, kind, size, samples=1, margin=6, data=True, uv='atlas', high=None, reach=.02):
    """One picture of o. kind: 'colour', 'orm', 'normal' or 'ao'. With `high`, the looks come from that finer object."""
    im = _new_image(kind, size, data)
    undo = []
    for m in o.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = im
        m.node_tree.nodes.active = n
        undo.append((m.node_tree, n))
    for m in {x.name: x for x in (high or o).data.materials}.values():
        t = m.node_tree
        r = Mat(m)
        if kind in ('colour', 'orm', 'glow'):
            out = next(x for x in t.nodes if x.type == 'OUTPUT_MATERIAL' and x.is_active_output)
            e = t.nodes.new('ShaderNodeEmission')
            if kind == 'colour':
                r.link(r.source('Base Color'), e.inputs[0])
            elif kind == 'glow':
                e.inputs[0].default_value = r.p.inputs['Emission Color'].default_value if r.p.inputs['Emission Strength'].default_value else (0, 0, 0, 1)
            else:
                c = t.nodes.new('ShaderNodeCombineColor')
                c.inputs[0].default_value = 1
                r.link(r.source('Roughness'), c.inputs[1])
                r.link(r.source('Metallic'), c.inputs[2])
                r.link(c.outputs[0], e.inputs[0])
            old = out.inputs[0].links[0].from_socket
            r.link(e.outputs[0], out.inputs[0])
            undo.append((t, out, old, e))
    s = bpy.context.scene
    s.cycles.samples = samples
    only(o, [high] if high else [])
    o.data.uv_layers.active = o.data.uv_layers[uv]
    bpy.ops.object.bake(type={'colour': 'EMIT', 'orm': 'EMIT', 'glow': 'EMIT', 'normal': 'NORMAL', 'ao': 'AO'}[kind],
                        margin=margin, margin_type='EXTEND', use_clear=True, normal_space='TANGENT', uv_layer=uv,
                        use_selected_to_active=high is not None, cage_extrusion=reach, max_ray_distance=reach * 2.5)
    for u in undo:
        if len(u) == 2:
            u[0].nodes.remove(u[1])
        else:
            u[0].links.new(u[2], u[1].inputs[0])
            u[0].nodes.remove(u[3])
    p = _pixels(im).copy()
    bpy.data.images.remove(im)
    return p


def blur(a, n=1):
    for _ in range(n):
        p = np.pad(a, ((1, 1), (1, 1), (0, 0)), 'edge')
        a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 2 * p[1:-1, 1:-1]) / 6
    return a


def ground(size=30):
    g = add('ground', [(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [(0, 1, 2, 3)])
    g.data.materials.append(plain('ground').m)
    return g


def make_atlas(objs, name, size=2048, ao_reach=.7, ao_in_colour=.35, samples=96, small=2, margin=.004, glow=False):
    """Joins objs, bakes their looks to assets/props/<name>_a/_n/_orm.jpg and leaves one material, prop_<name>.
    Normal and orm are `small` times smaller than the colour."""
    if os.environ.get('PROPS_FAST'):        # a quick rough look while trying things out
        size, samples = size // 2, 12
    o = join(objs)
    o.name = o.data.name = name
    atlas_uv(o, margin)
    bpy.context.scene.world.light_settings.distance = ao_reach
    g = ground()
    ao = blur(bake(o, 'ao', (size // small,) * 2, samples), 1)
    bpy.data.objects.remove(g)
    col = bake(o, 'colour', (size, size), 4, data=False)
    orm = bake(o, 'orm', (size // small,) * 2, 4)
    nor = bake(o, 'normal', (size // small,) * 2, 8)
    big = np.repeat(np.repeat(ao, small, 0), small, 1) if small > 1 else ao
    orm[..., 0] = ao[..., 0]
    if glow:
        save(bake(o, 'glow', (size // small,) * 2, 2, data=False), OUT + name + '_e.jpg', 90)
    save(col * (1 - ao_in_colour + ao_in_colour * big), OUT + name + '_a.jpg')
    save(orm, OUT + name + '_orm.jpg', 90)
    save(nor, OUT + name + '_n.jpg', 93)
    o.data.materials.clear()
    o.data.materials.append(plain('prop_' + name).m)
    for l in [l for l in o.data.uv_layers if l.name != 'atlas']:
        o.data.uv_layers.remove(l)
    return o


def lower(high, target, name, size=1024, reach=.02, low=None):
    """A light copy of a heavy model: few triangles, with the fine shape and colours baked into new pictures.
    The result is kept in TMP, because this takes a while."""
    f = f'{TMP}/low_{name}.blend'
    if os.path.exists(f):
        with bpy.data.libraries.load(f) as (src, dst):
            dst.objects = list(src.objects)
        bpy.data.objects.remove(high)
        if low:
            bpy.data.objects.remove(low)
        bpy.context.scene.collection.objects.link(dst.objects[0])
        return dst.objects[0]
    if low is None:
        low = thin(copy(high), target)
    low.data.materials.clear()
    low.data.materials.append(plain('low_' + name).m)
    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])
    low.data.uv_layers.new(name='UVMap')
    only(low)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.006, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    # AO bake of the model itself is skipped: the final atlas adds it
    kw = dict(uv='UVMap', high=high, reach=reach, margin=8)
    for kind, end, n in (('colour', '_a.png', 4), ('orm', '_orm.png', 4), ('normal', '_n.png', 16)):
        save(bake(low, kind, (size, size), n, data=kind != 'colour', **kw), f'{TMP}/low_{name}{end}')
    bpy.data.objects.remove(high)
    m = textured('low_' + name, 'low_' + name, folder=TMP + '/', ext='.png').m
    low.data.materials[0] = m
    low.name = 'low_' + name
    bpy.data.libraries.write(f, {low}, path_remap='ABSOLUTE')
    return low


# ------------------------------------------------------------- the soft shadow on the ground

def contact(o, cell, half_x, half_y, y=0.0, reach=.55, strength=.92):
    """Bakes how dark the ground under o is (picture kept in TMP) and adds the patch to o."""
    w = add('patch', [(-half_x, y - half_y, 0), (half_x, y - half_y, 0), (half_x, y + half_y, 0), (-half_x, y + half_y, 0)], [(0, 1, 2, 3)],
            plain('patch').m, [(0, 0), (1, 0), (1, 1), (0, 1)])
    bpy.context.scene.world.light_settings.distance = reach
    n = 256
    ao = bake(w, 'ao', (n, n), 400, 0, uv='UVMap')[..., 0]
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    fade = np.clip((1 - np.maximum(abs(u), abs(v))) / .14, 0, 1)
    dark = blur(np.clip((1 - ao) * 1.15 - .03, 0, 1)[..., None], 3)[..., 0] * fade * strength
    np.save(f'{TMP}/contact_{cell}.npy', dark)
    c, r = cell % 4, cell // 4
    e = .5 / 256
    L = w.data.uv_layers[0]
    for i in range(4):
        a = L.data[i].uv
        L.data[i].uv = ((c + e + a[0] * (1 - 2 * e)) / 4, 1 - (r + 1 - e - a[1] * (1 - 2 * e)) / 4)
    L.name = 'atlas'
    for vert in w.data.vertices:
        vert.co.z = .012
    w.data.materials.clear()
    w.data.materials.append(plain('prop_contact').m)
    name = o.name
    only(o, [w])
    bpy.ops.object.join()
    o.name = o.data.name = name
    return o


def contact_sheet():
    """All shadow patches in one picture: black with the darkness in the alpha."""
    a = np.zeros((1024, 1024, 4), np.float32)
    for i in range(16):
        f = f'{TMP}/contact_{i}.npy'
        if os.path.exists(f):
            r, c = i // 4, i % 4
            a[r * 256:r * 256 + 256, c * 256:c * 256 + 256, 3] = np.load(f)
    save(a, OUT + 'contact_a.png')


# ------------------------------------------------------------- saving

def export(o, name):
    modify(o, 'TRIANGULATE')
    flat = {i for q in o.data.polygons if o.data.materials[q.material_index].name == 'prop_contact' for i in q.vertices}
    v = np.array([tuple(x.co) for x in o.data.vertices if x.index not in flat])
    lo, hi = v.min(0), v.max(0)
    bpy.ops.export_scene.gltf(filepath=OUT + name + '.glb', use_selection=True, export_format='GLB', export_tangents=True,
                              export_image_format='NONE', export_materials='EXPORT', export_animations=False, export_apply=True)
    print('MADE', name, 'triangles', tris(o), 'materials', [m.name for m in o.data.materials],
          'x', [round(float(a), 3) for a in (lo[0], hi[0])], 'up', [round(float(a), 3) for a in (lo[2], hi[2])],
          'z', [round(float(-a), 3) for a in (hi[1], lo[1])], flush=True)
