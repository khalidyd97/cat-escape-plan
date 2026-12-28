"""Builds Biscuit, the orange tabby: shape, skeleton and skin weights. No colours here (see tools/paint_cat.py).

blender -b --factory-startup -P tools/build_cat.py -- <my_cat_modeled.glb> <out.glb> <work folder>

Source: "My Cat Modeled" by lilyjoyhanna, CC-BY 4.0 (see assets/cat/credits.md).
"S" below means the space of the source model: nose to -y, z up, feet at z = -0.68, about 2 units long.
The game model is S turned half round (nose to +y in Blender, -z in Godot), scaled, with its feet on the ground.
Besides the GLB it fills the work folder with cat_mesh.npz, cat_ao.png and the source pictures for the painter.
"""
import bmesh, bpy, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC, OUT, WORK = sys.argv[sys.argv.index('--') + 1:][:3]
SCALE = 0.66
MID_Y = -0.08          # this place along the body becomes the origin
EYE = 0.0365           # eyeball radius in S
EYE_AT = (0.0605, -0.887, 0.1145)
EYE_GROW = 1.24
rng = np.random.default_rng(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.threads_mode = 'FIXED'
scene.render.threads = 5
bpy.ops.import_scene.gltf(filepath=SRC)
for image, name in (('Image_12', 'coat_source'), ('Image_14', 'coat_source_n')):     # the painter reuses their hair detail
    im = bpy.data.images[image]
    im.filepath_raw = os.path.join(WORK, name + '.png')
    im.file_format = 'PNG'
    im.save()
by_mat = {o.data.materials[0].name: o for o in bpy.data.objects if o.type == 'MESH'}


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def to_game(p):
    """S -> Blender space of the finished model."""
    p = np.asarray(p, float)
    return np.stack([-p[..., 0] * SCALE, -(p[..., 1] - MID_Y) * SCALE, (p[..., 2] + 0.68) * SCALE], -1)


# ---------------------------------------------------------------- shape

def grow_eyes(p):
    """The eyes of the source are small for a hero. Stretch the face around each eye."""
    for s in (-1, 1):
        c = np.array([s * EYE_AT[0], EYE_AT[1], EYE_AT[2]])
        d = p - c
        r = np.linalg.norm(d, axis=1)
        p = p + d * ((EYE_GROW - 1) * (1 - smooth(0.042, 0.095, r)))[:, None]
    return p


def warp(p):
    """Small sculpting changes, the same for skin, teeth and eyes."""
    p = grow_eyes(p)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    # A chin: the source has almost none.
    w = (1 - smooth(-0.002, 0.020, z)) * smooth(0.80, 0.92, -y) * smooth(-0.10, -0.03, z)
    p = p + np.stack([0 * x, -0.018 * w, -0.012 * w], 1)
    # Fuller whisker pads and cheeks.
    for s in (-1, 1):
        d = p - np.array([s * 0.034, -0.945, 0.030])
        g = np.exp(-(d ** 2).sum(1) / (2 * 0.020 ** 2))
        p = p + np.array([s * 0.007, -0.007, 0.0]) * g[:, None]
        d = p - np.array([s * 0.13, -0.80, 0.055])
        g = np.exp(-(d ** 2).sum(1) / (2 * 0.05 ** 2))
        p = p + np.array([s * 0.012, 0.0, 0.0]) * g[:, None]
    # Bigger ears.
    w = smooth(0.215, 0.30, p[:, 2]) * smooth(0.05, 0.09, abs(p[:, 0])) * (p[:, 1] < -0.6)
    base = np.stack([np.sign(p[:, 0]) * 0.115, np.full(len(p), -0.75), np.full(len(p), 0.215)], 1)
    p = p + (p - base) * (0.20 * w)[:, None]
    # The whole head a little bigger.
    w = smooth(0.62, 0.78, -p[:, 1]) * smooth(-0.13, -0.03, p[:, 2])
    p = p + (p - np.array([0, -0.72, 0.09])) * (0.09 * w)[:, None]
    return p


def positions(o):
    return np.array([o.matrix_world @ v.co for v in o.data.vertices])


def new_mesh(name, verts, faces, uvs, material):
    """uvs: one per vertex."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    layer = me.uv_layers.new(name='UVMap')
    for l in me.loops:
        layer.data[l.index].uv = uvs[l.vertex_index]
    me.materials.append(bpy.data.materials.get(material) or bpy.data.materials.new(material))
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def join_doubles(o, dist=1e-5):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(o.data)
    bm.free()


body = by_mat['initialShadingGroup']
teeth = by_mat['phongE2SG']
for o, name in ((body, 'Body'), (teeth, 'Mouth')):
    mw = o.matrix_world.copy()
    o.parent = None
    o.data.transform(mw)
    o.matrix_world = Matrix()
    o.name = o.data.name = name
    join_doubles(o)
for o in list(bpy.data.objects):
    if o not in (body, teeth):
        bpy.data.objects.remove(o)

# Fewer triangles in the teeth and tongue: they are a few millimetres big.
bpy.context.view_layer.objects.active = teeth
m = teeth.modifiers.new('less', 'DECIMATE')
m.ratio = 0.22
bpy.ops.object.modifier_apply(modifier='less')

for o in (body, teeth):
    P = warp(positions(o))
    for v, p in zip(o.data.vertices, P):
        v.co = p


def refine(o, limit):
    """Splits long edges. New points go onto the curved surface that the normals describe (Phong tessellation)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    edges = [e for e in bm.edges if e.calc_length() > limit((e.verts[0].co + e.verts[1].co) / 2)]
    before = set(bm.verts)
    pairs = [(e, e.verts[0].co.copy(), e.verts[0].normal.copy(), e.verts[1].co.copy(), e.verts[1].normal.copy()) for e in edges]
    r = bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=False)
    new = [v for v in r['geom_split'] if isinstance(v, bmesh.types.BMVert) and v not in before]
    by_mid = {tuple(round(c, 6) for c in (a + b) / 2): (a, na, b, nb) for _, a, na, b, nb in pairs}
    for v in new:
        q = by_mid.get(tuple(round(c, 6) for c in v.co))
        if q:
            a, na, b, nb = q
            mid = v.co.copy()
            pa = mid - na * (mid - a).dot(na)
            pb = mid - nb * (mid - b).dot(nb)
            v.co = mid.lerp((pa + pb) / 2, 0.75)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.to_mesh(o.data)
    bm.free()


refine(body, lambda c: 0.024 if c.y < -0.66 and c.z > -0.06 else 0.043)
refine(body, lambda c: 0.024 if c.y < -0.66 and c.z > -0.06 else 0.050)
body.data.polygons.foreach_set('use_smooth', [True] * len(body.data.polygons))
teeth.data.polygons.foreach_set('use_smooth', [True] * len(teeth.data.polygons))
print('body triangles', len(body.data.polygons), 'mouth', len(teeth.data.polygons))


# ---------------------------------------------------------------- skeleton (all numbers in S)

BONES = {}      # name: (head, tail, parent)


def bone(name, a, b, parent):
    BONES[name] = (np.array(a, float), np.array(b, float), parent)


bone('root', (0, 0.10, -0.68), (0, -0.10, -0.68), None)
bone('pelvis', (0, 0.42, 0.075), (0, 0.24, 0.085), 'root')
bone('spine1', (0, 0.24, 0.085), (0, 0.07, 0.070), 'pelvis')
bone('spine2', (0, 0.07, 0.070), (0, -0.10, 0.050), 'spine1')
bone('spine3', (0, -0.10, 0.050), (0, -0.27, 0.035), 'spine2')
bone('chest', (0, -0.27, 0.035), (0, -0.52, 0.020), 'spine3')
bone('neck1', (0, -0.52, 0.020), (0, -0.63, 0.065), 'chest')
bone('neck2', (0, -0.63, 0.065), (0, -0.73, 0.125), 'neck1')
bone('head', (0, -0.73, 0.125), (0, -0.96, 0.110), 'neck2')
bone('jaw', (0, -0.80, 0.030), (0, -0.945, -0.010), 'head')
bone('bell', (0, -0.70, -0.10), (0, -0.70, -0.15), 'neck2')
tail_line = [(0.50, 0.110), (0.575, 0.150), (0.645, 0.222), (0.71, 0.296), (0.768, 0.372), (0.822, 0.448), (0.872, 0.520), (0.918, 0.584), (0.958, 0.637), (0.993, 0.680)]
for i in range(9):
    a, b = tail_line[i], tail_line[i + 1]
    bone('tail%d' % (i + 1), (0, a[0], a[1]), (0, b[0], b[1]), 'pelvis' if i == 0 else 'tail%d' % i)
for tag, s in (('L', 1), ('R', -1)):       # the cat's left is +x in S
    bone('ear_' + tag, (s * 0.112, -0.755, 0.215), (s * 0.140, -0.775, 0.275), 'head')
    bone('eartip_' + tag, (s * 0.140, -0.775, 0.275), (s * 0.170, -0.785, 0.335), 'ear_' + tag)
    e = warp(np.array([[s * EYE_AT[0], EYE_AT[1], EYE_AT[2]]]))[0]
    bone('eye_' + tag, e, e + (0, -0.05, 0), 'head')
    bone('lidup_' + tag, e, e + (0, -0.05, 0.01), 'head')
    bone('liddn_' + tag, e, e + (0, -0.05, -0.01), 'head')
    bone('scapula_' + tag, (s * 0.075, -0.40, 0.085), (s * 0.115, -0.585, -0.150), 'chest')
    bone('upperarm_' + tag, (s * 0.115, -0.585, -0.150), (s * 0.115, -0.415, -0.300), 'scapula_' + tag)
    bone('forearm_' + tag, (s * 0.115, -0.415, -0.300), (s * 0.108, -0.445, -0.580), 'upperarm_' + tag)
    bone('hand_' + tag, (s * 0.108, -0.445, -0.580), (s * 0.104, -0.500, -0.650), 'forearm_' + tag)
    bone('fingers_' + tag, (s * 0.104, -0.500, -0.650), (s * 0.103, -0.565, -0.660), 'hand_' + tag)
    bone('thigh_' + tag, (s * 0.105, 0.410, -0.010), (s * 0.150, 0.250, -0.260), 'pelvis')
    bone('shin_' + tag, (s * 0.150, 0.250, -0.260), (s * 0.175, 0.475, -0.475), 'thigh_' + tag)
    bone('foot_' + tag, (s * 0.175, 0.475, -0.475), (s * 0.180, 0.315, -0.635), 'shin_' + tag)
    bone('toes_' + tag, (s * 0.180, 0.315, -0.635), (s * 0.182, 0.230, -0.655), 'foot_' + tag)
RIGID = {'root', 'bell'} | {b + t for b in ('eye_', 'lidup_', 'liddn_') for t in 'LR'}    # not for the skin

arm = bpy.data.armatures.new('Cat')
rig = bpy.data.objects.new('CatRig', arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for n, (a, b, parent) in BONES.items():
    e = arm.edit_bones.new(n)
    e.head, e.tail = Vector(a), Vector(b)
    e.roll = 0
    if parent:
        e.parent = arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- skin weights

for n in BONES:
    arm.bones[n].use_deform = n not in RIGID
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
names = list(BONES)
nv = len(body.data.vertices)
W = np.zeros((nv, len(names)))
group = {g.index: names.index(g.name) for g in body.vertex_groups if g.name in names}
for v in body.data.vertices:
    for g in v.groups:
        if g.group in group:
            W[v.index, group[g.group]] = g.weight
print('vertices without weight', int((W.sum(1) < 0.01).sum()))
P = positions(body)
E = np.array([e.vertices[:] for e in body.data.edges])


def ix(n):
    return names.index(n)


def spread(w, times, amount=0.5):
    """Averages the weights with the neighbours."""
    deg = np.bincount(E.ravel(), minlength=nv)[:, None]
    for _ in range(times):
        s = np.zeros_like(w)
        np.add.at(s, E[:, 0], w[E[:, 1]])
        np.add.at(s, E[:, 1], w[E[:, 0]])
        w = w * (1 - amount) + s / deg * amount
    return w


x, y, z = P.T
# A left leg may not pull the skin of the right side.
for tag, s in (('L', 1), ('R', -1)):
    side = smooth(-0.015, 0.03, x * s)
    for b in ('scapula_', 'upperarm_', 'forearm_', 'hand_', 'fingers_', 'thigh_', 'shin_', 'foot_', 'toes_'):
        W[:, ix(b + tag)] *= side
# Belly and flank stay with the spine: the thigh and the arm only own what hangs below or lies on the hip.
for tag in 'LR':
    W[:, ix('thigh_' + tag)] *= smooth(0.02, 0.16, y + 0.35 * np.clip(-0.10 - z, 0, 0.2)) * (1 - 0.4 * smooth(0.04, 0.17, z))
    W[:, ix('shin_' + tag)] *= smooth(-0.20, -0.27, z)
    W[:, ix('forearm_' + tag)] *= smooth(-0.20, -0.30, z)
    W[:, ix('upperarm_' + tag)] *= smooth(-0.02, -0.16, z)
# Nothing in front of the throat follows the jaw except the chin.
W[:, ix('jaw')] *= smooth(0.76, 0.84, -y) * smooth(0.035, 0.0, z)
bad = W.sum(1) < 1e-4
W[bad, ix('chest')] = 1
W /= W.sum(1, keepdims=True)
W = spread(W, 6)


def lids(W):
    """Eyelids turn around the middle of the eye, so they always slide on the eyeball."""
    for tag in 'LR':
        c = BONES['eye_' + tag][0]
        d = P - c
        r = np.linalg.norm(d, axis=1)
        R = EYE * EYE_GROW * 1.09
        near = 1 - smooth(R * 1.10, R * 1.75, r)
        front = smooth(-0.1, 0.35, -d[:, 1] / np.maximum(r, 1e-6))
        up = d[:, 2] / np.maximum(r, 1e-6)
        for n, k in (('lidup_', smooth(-0.02, 0.28, up)), ('liddn_', smooth(0.02, 0.28, -up))):
            w = near * front * k
            W *= (1 - w)[:, None]
            W[:, ix(n + tag)] += w
    return W




uvs = body.data.uv_layers[0].data
inner_ear = np.zeros(nv, bool)          # the inside of the ears has its own pieces in the UV map
for poly in body.data.polygons:
    cu, cv = np.mean([uvs[i].uv[:] for i in poly.loop_indices], 0)
    if 0.34 < cu < 0.55 and cv < 0.142:
        inner_ear[list(poly.vertices)] = True


def ears(W):
    """The whole cone of an ear turns with its bone. The crown between the ears stays still."""
    for tag, s in (('L', 1), ('R', -1)):
        cup = P[inner_ear & (P[:, 0] * s > 0)]
        far = np.array([np.sqrt(((cup - q) ** 2).sum(1).min()) for q in P])
        a, b = BONES['ear_' + tag][0], BONES['eartip_' + tag][1]
        up = (P - a) @ (b - a) / ((b - a) @ (b - a))
        k = (1 - smooth(0.012, 0.030, far)) * smooth(-0.12, 0.30, up) * (P[:, 0] * s > 0.02)
        tip = smooth(0.40, 0.75, up)
        W *= (1 - k)[:, None]
        W[:, ix('ear_' + tag)] += k * (1 - tip)
        W[:, ix('eartip_' + tag)] += k * tip
    return W


W = lids(ears(W))
W /= W.sum(1, keepdims=True)


def four(W):
    """At most 4 bones for each point."""
    order = np.argsort(-W, 1)
    out = np.zeros_like(W)
    r = np.arange(len(W))[:, None]
    out[r, order[:, :4]] = W[r, order[:, :4]]
    out[out < 0.004] = 0
    return out / out.sum(1, keepdims=True)


W = four(W)


def set_weights(o, W):
    o.vertex_groups.clear()
    for i, n in enumerate(names):
        g = o.vertex_groups.new(name=n)
        for v in np.nonzero(W[:, i] > 0)[0]:
            g.add([int(v)], float(W[v, i]), 'REPLACE')
    for md in list(o.modifiers):
        o.modifiers.remove(md)
    md = o.modifiers.new('Armature', 'ARMATURE')
    md.object = rig
    o.parent = rig


def only(o, *parts):
    """Weights for hard parts: one bone, or a list of (bone, weight per vertex)."""
    w = np.zeros((len(o.data.vertices), len(names)))
    for n, k in parts:
        w[:, ix(n)] = k
    set_weights(o, w)


set_weights(body, W)

# Teeth and gums: everything below the bite goes with the jaw. Whole pieces, so no tooth is torn.
TP = positions(teeth)
adj = [[] for _ in TP]
for e in teeth.data.edges:
    a, b = e.vertices
    adj[a].append(b)
    adj[b].append(a)
low = np.zeros(len(TP))
seen = np.zeros(len(TP), bool)
for i in range(len(TP)):
    if seen[i]:
        continue
    stack, piece = [i], []
    seen[i] = True
    while stack:
        a = stack.pop()
        piece.append(a)
        for b in adj[a]:
            if not seen[b]:
                seen[b] = True
                stack.append(b)
    c = TP[piece]
    low[piece] = 1.0 if (c[:, 2].max() < 0.003 or np.ptp(c[:, 1]) > 0.08) else 0.0
    print('  mouth piece', len(piece), c.min(0).round(3), c.max(0).round(3), 'jaw' if low[piece[0]] else 'skull')
only(teeth, ('jaw', low), ('head', 1 - low))
teeth.data.materials.clear()
teeth.data.materials.append(bpy.data.materials.new('cat_mouth'))
body.data.materials.clear()
body.data.materials.append(bpy.data.materials.new('cat_fur'))

# ---------------------------------------------------------------- eyes

parts = [body, teeth]
for tag, s in (('L', 1), ('R', -1)):
    c = BONES['eye_' + tag][0]
    R = EYE * EYE_GROW * 1.09
    V, F, U = [], [], []
    rings, seg = 14, 28
    far = math.radians(105)
    for i in range(rings + 1):
        a = far * (i / rings) ** 1.15
        # The cornea bulges out of the white.
        bulge = 1 + 0.13 * max(0.0, 1 - (a / math.radians(50)) ** 2) ** 1.3
        for j in range(seg):
            t = j * 2 * math.pi / seg
            d = np.array([math.sin(a) * math.cos(t), -math.cos(a), math.sin(a) * math.sin(t)])
            V.append(d * R * bulge)
            U.append((0.5 - 0.5 * a / far * math.cos(t), 0.5 + 0.5 * a / far * math.sin(t)))
            if i:
                j2 = (j + 1) % seg
                q = ((i - 1) * seg + j, (i - 1) * seg + j2, i * seg + j2, i * seg + j)
                F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if i > 1 else [(q[0], q[2], q[3])]
    out = Matrix.Rotation(math.radians(11) * s, 3, 'Z') @ Matrix.Rotation(math.radians(-4), 3, 'X')
    V = np.array(V) @ np.array(out).T + c
    o = new_mesh('Eye_' + tag, V, F, U, 'cat_eye')
    join_doubles(o, 1e-6)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum((f.calc_center_median() - Vector(c)).dot(f.normal) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    only(o, ('eye_' + tag, 1.0))
    parts.append(o)

# ---------------------------------------------------------------- collar and bell

skin = BVHTree.FromPolygons([tuple(p) for p in P], [p.vertices[:] for p in body.data.polygons])
mid = np.array([0, -0.655, 0.035])
axis = np.array([0, -0.80, 0.60])
axis /= np.linalg.norm(axis)
up = np.cross([1, 0, 0], axis)
up *= np.sign(up[2])
SEG = 40
radius = np.zeros((SEG, 2))
for k, off in enumerate((-0.012, 0.012)):
    for i in range(SEG):
        t = i * 2 * math.pi / SEG
        d = np.array([1, 0, 0]) * math.sin(t) + up * math.cos(t)
        o0 = mid + axis * off
        # From the outside to the middle: the first hit is the skin.
        hit = skin.ray_cast(Vector(o0 + d * 0.30), Vector(-d), 0.30)
        radius[i, k] = np.linalg.norm(np.array(hit[0]) - o0) if hit[0] else 0.12
k3 = np.array([0.25, 0.5, 0.25])
for _ in range(2):
    radius = sum(k3[j] * np.roll(radius, j - 1, 0) for j in range(3))
radius = radius.max(1, keepdims=True) * 0.6 + radius * 0.4
prof = [(-0.013, 0.002), (-0.012, 0.0085), (-0.006, 0.0105), (0.006, 0.0105), (0.012, 0.0085), (0.013, 0.002), (0.0, -0.004)]
V, F, U = [], [], []
for i in range(SEG + 1):
    t = i * 2 * math.pi / SEG
    d = np.array([1, 0, 0]) * math.sin(t) + up * math.cos(t)
    r = radius[i % SEG]
    for j, (a, h) in enumerate(prof + prof[:1]):
        V.append(mid + axis * a + d * (np.interp(a, (-0.012, 0.012), r) + h + 0.004))
        U.append((i / SEG * 14, j / len(prof)))
n = len(prof) + 1
for i in range(SEG):
    for j in range(n - 1):
        a = i * n + j
        F += [(a, a + n, a + n + 1), (a, a + n + 1, a + 1)]
collar = new_mesh('Collar', V, F, U, 'cat_collar')
bm = bmesh.new()
bm.from_mesh(collar.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
if sum((f.calc_center_median() - Vector(mid)).dot(f.normal) * f.calc_area() for f in bm.faces) < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(collar.data)
bm.free()
# The collar bends with the skin below it.
CW = np.zeros((len(V), len(names)))
polys = [p.vertices[:] for p in body.data.polygons]
for i, v in enumerate(positions(collar)):
    loc, _, f, _ = skin.find_nearest(Vector(v))
    vs = polys[f]
    k = np.array([1 / (np.linalg.norm(P[q] - v) + 1e-4) for q in vs])
    CW[i] = (W[list(vs)] * (k / k.sum())[:, None]).sum(0)
keep = [ix(b) for b in ('chest', 'neck1', 'neck2', 'head')]
mask = np.zeros(len(names))
mask[keep] = 1
CW *= mask
CW[CW.sum(1) < 1e-4, ix('neck1')] = 1
set_weights(collar, four(CW / CW.sum(1, keepdims=True)))
parts.append(collar)

front = mid - up * (radius[SEG // 2].mean() + 0.012)
BONES['bell'] = (front, front + (0, 0, -0.05), 'neck2')
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
arm.edit_bones['bell'].head = Vector(front)
arm.edit_bones['bell'].tail = Vector(front) + Vector((0, 0, -0.05))
bpy.ops.object.mode_set(mode='OBJECT')
bm = bmesh.new()
uvl = bm.loops.layers.uv.new('UVMap')
r = 0.021
ball = front + (0, -0.006, -0.026)
prof = []           # radius, height: a ball with a raised belt, open below, and a loop on top
for i in range(13):
    a = math.pi * i / 12
    prof.append((math.sin(a) * r, math.cos(a) * r))
prof[6:7] = [(r, 0.002), (r * 1.10, 0.0015), (r * 1.10, -0.0015), (r, -0.002)]
SEGB = 20
rows = [[bm.verts.new(ball + (q * math.cos(j * 2 * math.pi / SEGB), q * math.sin(j * 2 * math.pi / SEGB), h)) for j in range(SEGB)] for q, h in prof]
for a, b in zip(rows, rows[1:]):
    for j in range(SEGB):
        bm.faces.new((a[j], b[j], b[(j + 1) % SEGB], a[(j + 1) % SEGB]))
ringm = Matrix.Translation(ball + (0, 0, r + 0.003)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
tor = [[bm.verts.new(ringm @ Vector(((0.0075 + 0.002 * math.cos(q * math.pi / 3)) * math.cos(i * math.pi / 6), (0.0075 + 0.002 * math.cos(q * math.pi / 3)) * math.sin(i * math.pi / 6), 0.002 * math.sin(q * math.pi / 3)))) for q in range(6)] for i in range(12)]
for i in range(12):
    for q in range(6):
        bm.faces.new((tor[i][q], tor[(i + 1) % 12][q], tor[(i + 1) % 12][(q + 1) % 6], tor[i][(q + 1) % 6]))
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bmesh.ops.triangulate(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True
    for l in f.loops:
        d = l.vert.co - Vector(ball)
        l[uvl].uv = (0.5 + d.x / r * 0.45, 0.5 + d.z / r * 0.45)
me = bpy.data.meshes.new('Bell')
bm.to_mesh(me)
bm.free()
me.materials.append(bpy.data.materials.new('cat_bell'))
bell = bpy.data.objects.new('Bell', me)
scene.collection.objects.link(bell)
only(bell, ('bell', 1.0))
parts.append(bell)

# ---------------------------------------------------------------- whiskers
# Flat ribbons, almost without width. The shader turns them to the camera and keeps them one pixel wide.
# NORMAL holds the direction of the hair, UV.x the side, UV.y the way from root to tip.

V, F, U, T = [], [], [], []


def whisker(root, d, length, droop, back):
    n = 7
    base = len(V)
    d = np.array(d, float) / np.linalg.norm(d)
    p = np.array(root, float)
    pts = []
    for i in range(n + 1):
        pts.append(p.copy())
        q = d + np.array([0, back, -droop]) * (i / n) ** 1.3
        p = p + q / np.linalg.norm(q) * length / n
    for i, p in enumerate(pts):
        t = pts[min(i + 1, n)] - pts[max(i - 1, 0)]
        for k in (0, 1):
            V.append(p + np.array([0, 0, (k - 0.5) * 0.0006]))
            U.append((k, i / n))
            T.append(t / np.linalg.norm(t))
        if i:
            a = base + i * 2
            F.extend([(a - 2, a - 1, a + 1), (a - 2, a + 1, a)])


def on_skin(s, x0, z0):
    hit = skin.ray_cast(Vector((s * x0, -1.3, z0)), Vector((0, 1, 0)), 1.0)
    return np.array(hit[0]) + (0, 0.002, 0)


for s in (-1, 1):
    for row, (zz, n) in enumerate(((0.046, 3), (0.037, 4), (0.028, 4), (0.019, 3))):
        for i in range(n):
            root = on_skin(s, 0.030 + 0.011 * i + 0.003 * (row % 2), zz + rng.uniform(-0.002, 0.002))
            fan = (0.26 - 0.17 * row) + rng.uniform(-0.06, 0.06)
            d = (s * (0.9 + 0.1 * i), -0.42 + 0.24 * i + rng.uniform(-0.06, 0.06), fan)
            whisker(root, d, rng.uniform(0.15, 0.20) + 0.018 * i, rng.uniform(0.28, 0.5), 0.35)
    for i in range(4):          # brows
        root = on_skin(s, 0.058 + 0.006 * i, 0.185 + 0.004 * i)
        whisker(root, (s * (0.25 + 0.22 * i), -0.55, 0.9), rng.uniform(0.09, 0.13), 0.1, 0.5)
wh = new_mesh('Whiskers', V, F, U, 'cat_whisker')
wh.data.normals_split_custom_set_from_vertices([tuple(t) for t in T])
only(wh, ('head', 1.0))
parts.append(wh)

# ---------------------------------------------------------------- shade map (dark places between legs, in ears, under the chin)

bake = body.copy()
bake.data = body.data.copy()
bake.modifiers.clear()
bake.parent = None
scene.collection.objects.link(bake)
for o in parts:
    o.hide_render = True
img = bpy.data.images.new('ao', 1024, 1024)
bm_ = bpy.data.materials.new('bake')
bm_.use_nodes = True
node = bm_.node_tree.nodes.new('ShaderNodeTexImage')
node.image = img
bm_.node_tree.nodes.active = node
bake.data.materials.clear()
bake.data.materials.append(bm_)
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.world = bpy.data.worlds.new('w')
scene.world.light_settings.distance = 0.35
scene.render.bake.margin = 8
bpy.ops.object.select_all(action='DESELECT')
bake.select_set(True)
bpy.context.view_layer.objects.active = bake
bpy.ops.object.bake(type='AO')
img.filepath_raw = os.path.join(WORK, 'cat_ao.png')
img.file_format = 'PNG'
img.save()
bpy.data.objects.remove(bake)

# ---------------------------------------------------------------- which way the hairs lie
# One direction for every point: towards the tail on the body, down on the legs, away from the nose on the head.
# The painter smears its hairs along it. The GLB carries it as a second UV: (along tangent, along bitangent).

VN = np.array([v.normal[:] for v in body.data.vertices])


def w_of(*keys):
    return sum(W[:, i] for i, n in enumerate(names) if n.startswith(keys))


def mix(a, b, t):
    t = np.asarray(t)[..., None]
    return a * (1 - t) + b * t


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


fl = np.zeros_like(P)
fl[:] = (0, 1.0, -0.22)
leg = np.clip(w_of('forearm', 'hand', 'shin', 'foot', 'fingers', 'toes') + 0.7 * w_of('thigh', 'upperarm'), 0, 1)
fl = mix(fl, np.array([0, 0.25, -1.0]), leg)
paw = np.clip(w_of('fingers', 'toes') + 0.5 * w_of('hand') + 0.5 * w_of('foot'), 0, 1)
fl = mix(fl, np.array([0, -0.8, -0.6]), paw)
fl = mix(fl, np.array([0, 0.62, 0.78]), np.clip(w_of('tail'), 0, 1))
headw = np.clip(w_of('head', 'lid', 'ear', 'jaw'), 0, 1)
fl = mix(fl, unit(P - np.array([0, -1.0, 0.055])) + np.array([0, 0.25, 0]), headw)
chest = smooth(0.30, 0.55, -P[:, 1]) * smooth(-0.02, 0.12, -P[:, 2]) * (1 - leg) * (1 - headw)
fl = mix(fl, np.array([0, 0.25, -1.0]), chest)
fl = unit(fl - VN * (fl * VN).sum(1, keepdims=True))
me = body.data
me.uv_layers.new(name='Flow')
me.uv_layers.active_index = 0
me.calc_tangents(uvmap='UVMap')
lay = me.uv_layers['Flow'].data
for l in me.loops:
    f = Vector(fl[l.vertex_index])
    # The exporter turns v into 1 - v, so it is written the other way round here.
    lay[l.index].uv = (f.dot(l.tangent), 1.0 - f.dot(l.bitangent))
me.free_tangents()

# ---------------------------------------------------------------- data for the painter

me = body.data
uv = me.uv_layers[0].data
loops = np.array([p.loop_indices[:] for p in me.polygons])
np.savez(os.path.join(WORK, 'cat_mesh.npz'), P=P, N=np.array([v.normal[:] for v in me.vertices]),
         F=np.array([p.vertices[:] for p in me.polygons]), UV=np.array([[uv[i].uv[:] for i in l] for l in loops]),
         W=W, flow=fl, names=np.array(names), eyes=np.array([BONES['eye_L'][0], BONES['eye_R'][0]]), collar=np.array([mid, axis]), eye_r=EYE * EYE_GROW * 1.09)

# ---------------------------------------------------------------- to game size, and out

G = Matrix(((-SCALE, 0, 0, 0), (0, -SCALE, 0, MID_Y * SCALE), (0, 0, SCALE, 0.68 * SCALE), (0, 0, 0, 1)))
for o in parts:
    keep = [l.vector.copy() for l in o.data.corner_normals] if o is wh else None
    o.data.transform(G)
    if keep:
        o.data.normals_split_custom_set([(-n.x, -n.y, n.z) for n in keep])
arm.transform(G)
for o in parts:
    o.hide_render = False
bpy.ops.object.select_all(action='DESELECT')
for o in parts + [rig]:
    o.select_set(True)
total = sum(len(p.vertices) - 2 for o in parts for p in o.data.polygons)
print('TRIANGLES', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts}, 'total', total, 'bones', len(names))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_materials='EXPORT', export_image_format='NONE',
                          export_tangents=True, export_animations=False, export_skins=True, export_def_bones=False, export_yup=True)
