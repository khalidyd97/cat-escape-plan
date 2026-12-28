"""Builds Dr. Cone (assets/vet/) from the Microsoft Rocketbox avatar "Medical_Male_03" (MIT licence).

1. Textures, with the normal Python (needs numpy, Pillow, cv2):
     python -I tools/build_vet.py <art_source folder> <assets/vet folder>
2. Model and motion, with Blender:
     blender -b -t 5 --python tools/build_vet.py -- <art_source folder> <assets/vet folder>
Then: python -I tools/write_imports.py .   and   godot --headless --path . --import

What the Blender part does: turns the man so that he faces -z in Godot, in metres; keeps eight face shapes; cuts the
coat loose from the trousers below the belt and gives it its own bones ("coat_<column>_<row>", moved by
scripts/chaser.gd); copies the motion clips in place, with clean loops."""
import math, os, sys

try:
    import bpy
except ImportError:
    bpy = None

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
SRC, OUT = [os.path.abspath(a) for a in ARGS[:2]]
BOX = SRC + '/rocketbox/'

# ---------------------------------------------------------------- 1. textures


def textures():
    import cv2
    import numpy as np
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)

    def load(name, mode='RGB'):
        return np.asarray(Image.open(BOX + 'm153_' + name + '.tga').convert(mode)).astype(np.float32) / 255.0

    def save(a, name, size=None, q=92):
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
        if size:
            im = im.resize((size, size), Image.LANCZOS)
        im.save(f'{OUT}/{name}.jpg', quality=q, subsampling=0)

    def soft(a, s):
        return cv2.GaussianBlur(a, (0, 0), s)

    def orm(rough, ao, metal=None):
        return np.dstack([ao, rough, metal if metal is not None else np.zeros_like(rough)])

    # --- body: coat, shirt, trousers, shoes and hands share one picture
    a, n, sp = load('body_color'), load('body_normal'), load('body_specular', 'L')
    h, w = sp.shape
    yy, xx = np.mgrid[0:h, 0:w] / float(h)
    light, sat = a.mean(2), a.max(2) - a.min(2)
    coat = soft(((light > 0.5) & (sat < 0.09) & (yy < 0.885)).astype(np.float32), 1.5)
    skin = soft(((a[..., 0] - a[..., 2] > 0.13) & (yy > 0.82)).astype(np.float32), 2.0)
    shoe = soft(((light < 0.3) & (yy > 0.875) & (sat < 0.2)).astype(np.float32), 2.0)
    # The coat was photographed grey. Make it laundry white, with folds that are easier to see.
    fold = light - soft(light, 24)
    white = np.clip(a * 1.06 + fold[..., None] * 0.5, 0, 0.92)
    grey = white.mean(2, keepdims=True)
    white = grey + (white - grey) * 0.75
    b = a * (1 - coat[..., None]) + white * coat[..., None]
    # a green cross on the badge: the red one is a protected sign
    x0, x1, y0, y1 = [int(v * w) for v in (0.678, 0.742, 0.958, 0.998)]
    part = b[y0:y1, x0:x1]
    red = ((part[..., 0] - part[..., 1] > 0.25) & (part[..., 0] - part[..., 2] > 0.2))[..., None]
    red = red & (np.arange(x0, x1)[None, :, None] < 0.705 * w)
    b[y0:y1, x0:x1] = np.where(red, part[..., [1, 0, 2]] * [1, 0.75, 1.3], part)
    save(b, 'vet_body_a')
    save(n, 'vet_body_n', q=94)
    rough = 0.86 - 1.2 * sp
    rough = rough * (1 - skin) + (0.62 - 0.9 * soft(sp, 1.5)) * skin
    rough = rough * (1 - shoe) + (0.42 - 0.5 * sp - 0.1 * light) * shoe
    # small hollows are darker: read from the light and dark of the picture itself
    ao = np.clip(1.0 + 1.6 * np.minimum(light - soft(light, 40), 0) / (soft(light, 40) + 0.08), 0.35, 1)
    save(orm(np.clip(rough, 0.2, 1), ao), 'vet_body_orm', 1024)

    # --- head
    a, n, sp = load('head_color'), load('head_normal'), load('head_specular', 'L')
    light = a.mean(2)
    hair = soft((light < 0.36).astype(np.float32), 5.0) * (yy < 0.45)
    save(a, 'vet_head_a', q=93)
    save(n, 'vet_head_n', q=94)
    pores = light - soft(light, 3)
    rough = 0.60 - 0.55 * soft(sp, 2.0) - 0.5 * pores
    rough = rough * (1 - hair) + 0.72 * hair
    mouth = (yy > 0.6) & (xx < 0.2)
    rough = np.where(mouth, 0.35, rough)
    ao = np.clip(1.0 + 1.1 * np.minimum(light - soft(light, 30), 0) / (soft(light, 30) + 0.1), 0.3, 1)
    save(orm(np.clip(rough, 0.25, 1), np.where(mouth, 0.55, ao)), 'vet_head_orm', 1024)

    # --- stethoscope (a small picture with chrome and rubber)
    save(load('stetoskop_color'), 'vet_steth_a')
    save(load('stetoskop_normal'), 'vet_steth_n')
    c = load('stetoskop_color')
    metal = (c.mean(2) > 0.35).astype(np.float32)
    save(orm(0.5 - 0.25 * metal, np.ones_like(metal), metal * 0.9), 'vet_steth_orm')
    print('textures written to', OUT)


# ---------------------------------------------------------------- 2. model

FACE = {  # our face shapes, mixed from the ARKit shapes of the avatar
    'blink': {'AK_09_EyeBlinkLeft': 1, 'AK_10_EyeBlinkRight': 1},
    'angry': {'AK_01_BrowDownLeft': 1, 'AK_02_BrowDownRight': 1, 'AK_50_NoseSneerLeft': 0.55, 'AK_51_NoseSneerRight': 0.55,
              'AK_19_EyeSquintLeft': 0.35, 'AK_20_EyeSquintRight': 0.35, 'AK_07_CheekSquintLeft': 0.3, 'AK_08_CheekSquintRight': 0.3},
    'teeth': {'AK_48_MouthUpperUpLeft': 0.75, 'AK_49_MouthUpperUpRight': 0.75, 'AK_34_MouthLowerDownLeft': 0.8, 'AK_35_MouthLowerDownRight': 0.8,
              'AK_46_MouthStretchLeft': 0.6, 'AK_47_MouthStretchRight': 0.6},
    'open': {'AK_25_JawOpen': 1},
    'smile': {'AK_44_MouthSmileLeft': 1, 'AK_45_MouthSmileRight': 1, 'AK_07_CheekSquintLeft': 0.6, 'AK_08_CheekSquintRight': 0.6},
    'smirk': {'AK_44_MouthSmileLeft': 0.9, 'AK_45_MouthSmileRight': 0.2, 'AK_29_MouthDimpleRight': 0.4, 'AK_05_BrowOuterUpRight': 0.9,
              'AK_19_EyeSquintLeft': 0.4, 'AK_39_MouthRight': 0.0},
    'wide': {'AK_21_EyeWideLeft': 1, 'AK_22_EyeWideRight': 1, 'AK_03_BrowInnerUp': 0.6, 'AK_04_BrowOuterUpLeft': 0.8, 'AK_05_BrowOuterUpRight': 0.8},
    'brows': {'AK_03_BrowInnerUp': 1, 'AK_04_BrowOuterUpLeft': 1, 'AK_05_BrowOuterUpRight': 1},
}
# name in the game: file, first frame, frames in the loop, frames to blend the end into the start (0 = the clip already loops)
CLIPS = {
    'run': ('rocketbox/m_run_fast_01', 1, 18, 0),
    'idle': ('rocketbox/m_idle_neutral_01', 40, 150, 20),
    'busy': ('vet/m_work_mid', 60, 180, 20),
    'stand': ('rocketbox/m_idle_breathe_01', 1, 82, 0),
}
COLS, ROWS = 14, 3          # coat bones: around the hips, and down
COAT_TOP, STRETCH = 1.0, 1.2  # where the loose part starts, and how much longer it gets


def clean(name):
    return name.replace('Bip01 ', '').replace(' ', '_')


def model():
    import bmesh
    import numpy as np
    from mathutils import Matrix, Quaternion, Vector
    from mathutils.bvhtree import BVHTree
    TURN = Matrix.Rotation(math.pi, 4, 'Z')   # Rocketbox looks along -y, the game wants +y
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30

    bpy.ops.import_scene.fbx(filepath=BOX + 'Medical_Male_03_facial.fbx')
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    man = next(o for o in bpy.data.objects if o.type == 'MESH')
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    arm.animation_data_clear()
    rest = {b.name: arm.matrix_world @ b.matrix_local for b in arm.data.bones}

    # --- metres, facing +y, no scale left on the objects
    W = TURN @ man.matrix_world
    man.parent = None
    man.modifiers.clear()
    man.matrix_world = W
    arm.matrix_world = TURN @ arm.matrix_world
    for o in (man, arm):
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    arm.name = arm.data.name = 'Skeleton'
    for g in man.vertex_groups:
        g.name = clean(g.name)
    for b in arm.data.bones:
        b.name = clean(b.name)

    # --- face shapes
    me = man.data
    nv = len(me.vertices)

    def read(key):
        c = np.empty(nv * 3, np.float32)
        key.data.foreach_get('co', c)
        return c.reshape(-1, 3)
    keys = me.shape_keys.key_blocks
    base = read(keys[0])
    mixed = {n: base + sum(w * (read(keys[k]) - base) for k, w in parts.items()) for n, parts in FACE.items()}
    man.shape_key_clear()

    # --- one material per kind of surface, found by looking at the picture
    im = bpy.data.images.load(BOX + 'm153_body_color.tga')
    iw, ih = im.size
    px = np.empty(iw * ih * im.channels, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(ih, iw, -1)[..., :3] * 255
    uv = me.uv_layers[0].data
    names = ['vet_coat', 'vet_cloth', 'vet_shoe', 'vet_hand', 'vet_steth', 'vet_head', 'vet_mouth', 'vet_eye']
    group = {g.index: g.name for g in man.vertex_groups}

    def kind(p):
        u = np.mean([uv[i].uv[:] for i in p.loop_indices], 0)
        if p.material_index == 2:
            return 'vet_steth'
        if p.material_index == 1:
            if all(any('Eye' == group[g.group][-3:] for g in me.vertices[v].groups) for v in p.vertices):
                return 'vet_eye'
            return 'vet_mouth' if u[0] < 0.2 and u[1] < 0.4 else 'vet_head'
        if u[1] < 0.058 and 0.385 < u[0] < 0.55:
            return 'vet_coat'    # the inside of the back of the coat
        c = px[int(u[1] * ih) % ih, int(u[0] * iw) % iw]
        if c.mean() < 75:
            return 'vet_shoe' if u[1] < 0.3 else 'vet_cloth'
        if c[2] - c[0] > 18 or u[1] < 0.115 and 0.34 < u[0] < 0.75:
            return 'vet_cloth'   # shirt, tie, badge
        return 'vet_hand' if c[0] - c[2] > 40 and u[1] < 0.2 else 'vet_coat'
    kinds = [names.index(kind(p)) for p in me.polygons]
    me.materials.clear()
    for n in names:
        me.materials.append(bpy.data.materials.new(n))
    me.polygons.foreach_set('material_index', kinds)

    # --- split into body and head, because only the head needs face shapes
    me.attributes.new('nrm', 'FLOAT_VECTOR', 'CORNER').data.foreach_set('vector', np.array([c.vector[:] for c in me.corner_normals], np.float32).ravel())
    ids = me.attributes.new('vid', 'INT', 'POINT')
    ids.data.foreach_set('value', np.arange(nv, dtype=np.int32))
    head = man.copy()
    head.data = me.copy()
    sc.collection.objects.link(head)
    for o, keep in ((man, range(0, 5)), (head, range(5, 8))):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context='FACES')
        bm.to_mesh(o.data)
        bm.free()
    man.name = man.data.name = 'VetBody'
    head.name = head.data.name = 'VetFace'
    hm = head.data
    vid = np.empty(len(hm.vertices), np.int32)
    hm.attributes['vid'].data.foreach_get('value', vid)
    head.shape_key_add(name='Basis')
    for n, co in mixed.items():
        head.shape_key_add(name=n).data.foreach_set('co', co[vid].ravel())
        head.data.shape_keys.key_blocks[n].value = 0.0

    # --- the coat below the belt: throw away the inside that is glued to the trousers, cut finer, make longer
    bm = bmesh.new()
    bm.from_mesh(man.data)
    COAT = 0
    bm.normal_update()

    def out(p):
        return Vector((p.x, p.y + 0.02, 0)).normalized()
    low = [f for f in bm.faces if f.material_index == COAT and max(v.co.z for v in f.verts) < 1.1 and abs(f.calc_center_median().x) < 0.3
           and min(v.co.z for v in f.verts) > 0.3]
    inside = [f for f in low if f.normal.dot(out(f.calc_center_median())) < -0.4 and max(v.co.z for v in f.verts) < 1.03]
    dark = [v for v in bm.verts if any(f.material_index == 1 for f in v.link_faces) and any(f in set(inside) for f in v.link_faces)]
    ring = sorted((v.co.copy() for v in dark if v.co.z < 0.85), key=lambda p: math.atan2(p.x, p.y))
    bmesh.ops.delete(bm, geom=inside, context='FACES')
    low = [f for f in bm.faces if f.is_valid and f.material_index == COAT and max(v.co.z for v in f.verts) < 1.1
           and min(v.co.z for v in f.verts) > 0.3 and abs(f.calc_center_median().x) < 0.3
           and not any(o.material_index != COAT for e in f.edges for o in e.link_faces)]
    for _ in range(2):
        r = bmesh.ops.subdivide_edges(bm, edges=list({e for f in low for e in f.edges}), cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        low = [f for f in bm.faces if f.material_index == COAT and max(v.co.z for v in f.verts) < 1.1 and min(v.co.z for v in f.verts) > 0.3
               and abs(f.calc_center_median().x) < 0.3]
    skirt = {v for f in low for v in f.verts}
    for v in skirt:
        if v.co.z < COAT_TOP:
            v.co.z = COAT_TOP - (COAT_TOP - v.co.z) * STRETCH
    bm.verts.index_update()
    skirt_ids = [v.index for v in skirt]
    tree = BVHTree.FromBMesh(bm)
    hem = sorted(v.co.z for v in skirt)[len(skirt) // 40]
    # the front opening, in the frame of the angle around the body (0 = front, + = his right)
    front = [math.atan2(v.co.x, v.co.y + 0.02) for v in skirt if v.co.y > 0 and v.co.z < 0.85]
    gap_a, gap_b = min(a for a in front if a > 0), max(a for a in front if a < 0) + math.tau
    print('hem', round(hem, 3), 'opening', round(gap_a, 3), round(gap_b, 3), 'skirt faces', len(low), 'removed', len(inside), 'ring', len(ring))
    bm.to_mesh(man.data)
    bm.free()

    # --- bones for the coat. Each column hangs down the outside of the cloth.
    angles = [gap_a + (gap_b - gap_a) * i / (COLS - 1) for i in range(COLS)]
    levels = [COAT_TOP - (COAT_TOP - hem) * i / ROWS for i in range(ROWS + 1)]
    grid = []
    for a in angles:
        col = []
        for z in levels:
            d = Vector((math.sin(a), math.cos(a), 0))
            hit = None
            for lift in (0.004, 0.02, 0.04):
                hit = tree.ray_cast(Vector((0, -0.02, z + lift)) + d * 0.5, -d, 0.5)[0]
                if hit and (hit - Vector((0, -0.02, hit.z))).length > 0.08:
                    break
            col.append(Vector((hit.x, hit.y, z)) if hit else col[-1] + Vector((0, 0, z - col[-1].z)))
        grid.append(col)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    for c in range(COLS):
        parent = eb['Spine']
        for r in range(ROWS):
            b = eb.new(f'coat_{c}_{r}')
            b.head, b.tail = grid[c][r], grid[c][r + 1]
            b.roll = 0
            b.parent = parent
            parent = b
    bpy.ops.object.mode_set(mode='OBJECT')
    for c in range(COLS):
        for r in range(ROWS):
            man.vertex_groups.new(name=f'coat_{c}_{r}')
    vg = man.vertex_groups
    gname = {g.index: g.name for g in vg}
    for i in skirt_ids:
        v = man.data.vertices[i]
        loose = min(max((COAT_TOP + 0.03 - v.co.z) / 0.08, 0), 1)
        if loose <= 0:
            continue
        loose = loose * loose * (3 - 2 * loose)
        a = math.atan2(v.co.x, v.co.y + 0.02) % math.tau
        u = min(max((a - gap_a) / (gap_b - gap_a), 0), 1) * (COLS - 1)
        c = min(int(u), COLS - 2)
        t = (COAT_TOP - v.co.z) / (COAT_TOP - hem) * ROWS - 0.5     # the middle of a bone follows only that bone
        r = min(max(int(math.floor(t)), 0), ROWS - 2)
        fr = min(max(t - r, 0), 1)
        want = {}
        for g in v.groups:
            want[gname[g.group]] = g.weight * (1 - loose)
        for cc, wc in ((c, 1 - (u - c)), (c + 1, u - c)):
            for rr, wr in ((r, 1 - fr), (r + 1, fr)):
                want[f'coat_{cc}_{rr}'] = wc * wr * loose
        best = sorted(want.items(), key=lambda kv: -kv[1])[:4]
        total = sum(w for _, w in best)
        for g in list(v.groups):
            vg[g.group].remove([i])
        for n, w in best:
            if w > 0.001:
                vg[n].add([i], w / total, 'REPLACE')

    # --- slimmer thighs where the coat covers them, so that they do not poke through it
    cloth = {i for p in man.data.polygons if p.material_index == 1 for i in p.vertices} - set(skirt_ids)
    for i in cloth:
        v = man.data.vertices[i]
        if v.co.z > 0.95 or any('Thigh' in gname[g.group] for g in v.groups) is False:
            continue
        k = min(max((v.co.z - 0.55) / 0.10, 0), 1) * min(max((0.98 - v.co.z) / 0.10, 0), 1) * 0.26
        axis = Vector((math.copysign(0.098, v.co.x), 0.0, v.co.z))
        v.co = v.co.lerp(axis, k)

    # --- hips of trousers inside the coat, seen only when the coat flies up
    bm = bmesh.new()
    bm.from_mesh(man.data)
    dl = bm.verts.layers.deform.active
    ul = bm.loops.layers.uv.active
    nl = bm.loops.layers.float_vector['nrm']
    rows = []
    for z, k in ((0.76, 0.84), (0.82, 0.85), (0.89, 0.86), (0.96, 0.86), (1.02, 0.84)):
        row = []
        for p in ring:
            v = bm.verts.new((p.x * k, (p.y + 0.02) * k - 0.02, z))
            thigh = min(max((0.93 - z) / 0.18, 0), 1) * 0.9
            side = min(max(0.5 + p.x / 0.09, 0), 1)
            for n, w in (('Spine', 1 - thigh), ('R_Thigh', thigh * side), ('L_Thigh', thigh * (1 - side))):
                if w > 0:
                    v[dl][vg[n].index] = w
            row.append(v)
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.normal_update()
            if f.normal.dot(out(f.calc_center_median())) < 0:
                f.normal_flip()
            f.material_index = 1
            f.smooth = True
            for l in f.loops:
                l[ul].uv = (0.10 + 0.03 * math.sin(i), 0.75 + l.vert.co.z * 0.1)
                l[nl] = out(l.vert.co)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(man.data)
    bm.free()

    for o in (man, head):
        d = o.data
        n = np.empty(len(d.loops) * 3, np.float32)
        d.attributes['nrm'].data.foreach_get('vector', n)
        for p in d.polygons:
            p.use_smooth = True
        if o is man:
            n = n.reshape(-1, 3)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
            d.normals_split_custom_set(n.tolist())
        else:
            if 'custom_normal' in d.attributes:
                d.attributes.remove(d.attributes['custom_normal'])
        for k in ('nrm', 'vid'):
            d.attributes.remove(d.attributes[k])
        # drop material slots that this part does not use
        used = sorted({p.material_index for p in d.polygons})
        idx = [used.index(p.material_index) for p in d.polygons]
        mats = [d.materials[i] for i in used]
        d.materials.clear()
        for m in mats:
            d.materials.append(m)
        d.polygons.foreach_set('material_index', idx)
        o.parent = arm
        o.modifiers.new('Skeleton', 'ARMATURE').object = arm
        print(o.name, len(d.polygons), 'triangles', [m.name for m in mats])

    # --- motion
    bones = [b for b in arm.data.bones if not b.name.startswith('coat_')]
    order = [b.name for b in bones]
    local_rest = {b.name: (b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local.copy()) for b in bones}
    arm.animation_data_create()
    for name, (file, first, count, blend) in CLIPS.items():
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=f'{SRC}/{file}.max.fbx')
        new = [o for o in bpy.data.objects if o not in old]
        src = next(o for o in new if o.type == 'ARMATURE')
        src_names = {clean(b.name): b.name for b in src.data.bones}
        frames = []
        for f in range(first, first + count + blend + (0 if blend else 1)):
            sc.frame_set(f)
            M = TURN @ src.matrix_world
            glob, pose = {}, {}
            for b in bones:
                if b.name in src_names and 'Eye' not in b.name:
                    q = (M @ src.pose.bones[src_names[b.name]].matrix).to_quaternion()
                else:
                    q = ((glob[b.parent.name].to_matrix().to_4x4() if b.parent else Matrix()) @ local_rest[b.name]).to_quaternion()
                glob[b.name] = q
                pq = glob[b.parent.name] if b.parent else Quaternion()
                pose[b.name] = local_rest[b.name].to_quaternion().inverted() @ pq.inverted() @ q
            hip = (M @ src.pose.bones[src_names['Pelvis']].matrix).translation
            frames.append((pose, hip))
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        # in place: take out the steady movement, keep the bobbing
        a, b = frames[0][1], frames[count][1] if len(frames) > count else frames[-1][1]
        path = Vector((b.x - a.x, b.y - a.y, 0)) if 'run' in file else Vector()
        mean = Vector((0, 0, 0))
        hips = [h - path * (i / count) for i, (_, h) in enumerate(frames)]
        if 'run' in file:
            mean = sum(hips[:count], Vector()) / count
            mean.z = 0
        print(f'clip {name}: {count / 30:.2f} s, {path.length:.2f} m per loop')
        # blend the extra frames at the end into the start
        for i in range(blend):
            k = (i + 1) / (blend + 1)
            for n in order:
                frames[i][0][n] = frames[count + i][0][n].slerp(frames[i][0][n], k) if frames[count + i][0][n].dot(frames[i][0][n]) > 0 else (-frames[count + i][0][n]).slerp(frames[i][0][n], k)
            hips[i] = hips[count + i].lerp(hips[i], k)
        for o in bpy.data.objects:
            o.select_set(False)
        act = bpy.data.actions.new(name)
        arm.animation_data.action = act
        last = {}
        rp = arm.data.bones['Pelvis'].matrix_local
        for i in range(count + 1):
            pose, hip = frames[i % count][0], hips[i % count]
            for n in order:
                pb = arm.pose.bones[n]
                pb.rotation_mode = 'QUATERNION'
                q = pose[n]
                if n in last and q.dot(last[n]) < 0:
                    q = -q
                last[n] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert('rotation_quaternion', frame=i)
            pb = arm.pose.bones['Pelvis']
            pb.location = rp.to_3x3().inverted() @ (hip - mean - rp.translation)
            pb.keyframe_insert('location', frame=i)
        tr = arm.animation_data.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 0, act)
        st.name = name
        tr.mute = True
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    sc.frame_set(0)
    if '--preview' in ARGS:
        bpy.ops.wm.save_as_mainfile(filepath=ARGS[ARGS.index('--preview') + 1])
    for tr in arm.animation_data.nla_tracks:
        tr.mute = False
    bpy.ops.export_scene.gltf(filepath=OUT + '/vet.glb', export_format='GLB', export_image_format='NONE', export_materials='EXPORT',
        export_tangents=True, export_yup=True, export_animations=True, export_animation_mode='NLA_TRACKS', export_force_sampling=False,
        export_morph=True, export_morph_normal=True, export_morph_tangent=False, export_skins=True, export_all_influences=False,
        export_def_bones=False, export_optimize_animation_size=False, export_vertex_color='NONE')
    print('saved', OUT + '/vet.glb', os.path.getsize(OUT + '/vet.glb') // 1024, 'KB')


if __name__ == '__main__':
    model() if bpy else textures()
