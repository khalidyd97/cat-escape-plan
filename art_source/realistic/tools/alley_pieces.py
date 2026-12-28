"""Prepares every downloaded model for the alley: fewer triangles, sharp edges marked, atlas cell names as materials.
blender -b -P tools/alley_pieces.py -- <polyhaven folder> <out .npz>
Each piece is stored as plain triangles: P (n,3,3) positions, N normals, U own uv 0..1, M index into the list of cell names."""
import bpy, glob, math, sys
import bmesh
import numpy as np

SRC, OUT = sys.argv[-2].rstrip('/') + '/', sys.argv[-1]
F, A = 'modular_factory_facade_', 'modular_urban_apartments_facade_'

# What each material of a source model is called in our texture atlas.
CELL = {F + 'brick': 'wall', F + 'brick_doors': 'f_doors', F + 'garage': 'f_garage', F + 'trim_01': 'f_trim', F + 'windows': 'f_windows', F + 'windows_glass': 'GLASS',
        A + 'plaster': 'wall', A + 'objects': 'a_objects', A + 'glass': 'GLASS', A + 'trim_01': 'a_trim1', A + 'trim_02': 'a_trim2',
        'modular_fire_escape_01': 'escape_01', 'modular_fire_escape_02': 'escape_02', 'street_lamp_02': 'street_lamp', 'street_lamp_02_bulb': 'glow_lantern', 'street_lamp_02_glass': 'glow_soft',
        'industrial_wall_lamp': 'wall_lamp', 'industrial_wall_lamp_glass': 'glow_bulb', 'industrial_wall_sconce': 'sconce', 'industrial_wall_sconce_bulb': 'glow_bulb',
        'exterior_aircon_unit_01': 'aircon_1', 'exterior_aircon_unit_02': 'aircon_2', 'exterior_aircon_unit_rusted_01': 'aircon_r1', 'exterior_aircon_unit_rusted_02': 'aircon_r2',
        'modular_metal_gutter': 'gutter', 'rollershutter_door': 'shutter_d', 'rollershutter_door_graffiti': 'shutter_d_g', 'rollershutter_window_01': 'shutter_w1',
        'rollershutter_window_01_graffiti': 'shutter_w1_g', 'rollershutter_window_03': 'shutter_w3', 'rollershutter_window_03_graffiti': 'shutter_w3_g',
        'power_box_01': 'power_box', 'utility_box_01': 'utility_box', 'concrete_cat_statue': 'cat_statue', 'planter_box_01': 'planter_box',
        'modular_industrial_pipes_01_group01': 'pipes_1', 'modular_industrial_pipes_01_group02': 'pipes_2', 'metal_trash_can': 'can', 'metal_trash_can_rust': 'can_rust',
        'security_camera_01': 'camera', 'security_camera_01_glass': 'camera', 'water_manhole_cover': 'manhole', 'trashbag': 'trashbag', 'barrel_03': 'barrel',
        'cardboard_box_01': 'cardboard', 'plastic_crate_02': 'crate', 'wooden_crate_01': 'chest', 'old_tyre': 'tyre', 'planter_pot_clay': 'pot', 'fire_hydrant_aged': 'hydrant', 'hand_truck': 'hand_truck'}
names, store = [], {}


def cell(material):
    n = CELL[material.name.split('.')[0]]
    if n not in names: names.append(n)
    return names.index(n)


def load(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glob.glob(f'{SRC}{folder}/*.gltf')[0]); bpy.context.view_layer.update()
    return {o.name: o for o in bpy.data.objects if o.type == 'MESH'}


def keep(name, obj, tris=0, flat=False, angle=40, drop=None, move=(0, 0, 0)):
    """tris: wanted number of triangles; flat: melt flat areas; drop: 'back' (faces the wall) or 'under' (stands on the ground)."""
    me = obj.data.copy(); o = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.scale(bm, vec=obj.scale, verts=bm.verts); bmesh.ops.translate(bm, vec=move, verts=bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    if drop:
        bm.normal_update(); ys = max(v.co.y for v in bm.verts); zs = min(v.co.z for v in bm.verts)
        bad = [f for f in bm.faces if (drop == 'back' and f.normal.y > .85 and f.calc_center_median().y > ys - .03) or
               (drop == 'under' and f.normal.z < -.75 and f.calc_center_median().z < zs + .04) or (drop == 'behind' and f.normal.y > .7)]
        bmesh.ops.delete(bm, geom=bad, context='FACES')
    if flat:
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), use_dissolve_boundaries=False, verts=bm.verts, edges=bm.edges, delimit={'MATERIAL', 'UV'})
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')
    n = len(bm.faces); bm.to_mesh(me); bm.free()
    if tris and n > tris:
        m = o.modifiers.new('d', 'DECIMATE'); m.use_collapse_triangulate = True; size = lambda q: sum(p.area for p in q.polygons); full = size(me)
        while True:                                    # too few triangles eat whole panels: allow more until the surface is still there
            m.ratio = min(1, tris / n); o.update_tag(); dg = bpy.context.evaluated_depsgraph_get(); new = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            if size(new) > .75 * full or tris >= n: break
            tris *= 1.25
        me = new; o.data = me
    if 'custom_normal' in me.attributes: me.attributes.remove(me.attributes['custom_normal'])
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(angle)); me.calc_loop_triangles()
    k = len(me.loop_triangles); lp = np.zeros(k * 3, np.int32); me.loop_triangles.foreach_get('loops', lp)
    vi = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi)
    co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    nn = np.zeros(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', nn); nn = nn.reshape(-1, 3)
    uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    mi = np.zeros(k, np.int32); me.loop_triangles.foreach_get('material_index', mi)
    table = np.array([cell(m) for m in me.materials], np.int32)
    P, N, U = co[vi[lp]].reshape(-1, 3, 3), nn[lp].reshape(-1, 3, 3), uv[lp].reshape(-1, 3, 2)
    # A few source triangles have no width in their picture; that breaks the normal map (black spots). Give them some.
    e, g = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; bad = np.abs(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]) < 1e-7
    for a, along in ((0, P[:, :, 0] + P[:, :, 1]), (1, P[:, :, 2])):
        s = bad & (np.ptp(U[:, :, a], axis=1) < 1e-4); U[s, :, a] += (along[s] - along[s].min(1, keepdims=True)) * .3
    ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-8
    U = U - np.floor(U.min(1, keepdims=True) + .012); U = np.clip(U - np.maximum(U.max(1, keepdims=True) - 1, 0), -.012, 1.012)              # stay inside the atlas cell
    for key, v in zip('PNUM', (P[ok], N[ok], U[ok], table[mi][ok])): store[f'{name}/{key}'] = v
    print('PIECE %-34s %6d -> %5d   %s .. %s' % (name, n, ok.sum(), P.min((0, 1)).round(2), P.max((0, 1)).round(2)))


for prefix, folder, tag in ((F, 'modular_factory_facade', 'F'), (A, 'modular_urban_apartments_facade', 'A')):
    for n, o in load(folder).items():
        s = n.replace(prefix, '')
        if any(k in s for k in ('corner', 'angled', '_end_')): continue
        wall = s.startswith('wall_')
        t = 0
        if s.startswith(('window_', 'door_')):
            t = 380 if tag == 'F' else 460
            if 'double' in s or 'large' in s or 'garage' in s: t = 540 if tag == 'F' else 580
        if s == 'crown_standard_standard_01' and tag == 'A': t = 300
        keep(tag + '_' + s, o, t, flat=True, angle=35, drop=None if wall else 'behind')

one = lambda folder, name=None: next(o for n, o in load(folder).items() if name is None or n == name)
fe = 'modular_fire_escape'; L = load(fe); g = lambda n: L[f'{fe}_{n}']
off = lambda o, dz=0.0: (o.location.x, o.location.y - .76, o.location.z + dz)               # the wall is y = 0 afterwards
keep('escape_platform', g('platform_middle'), 900, move=off(g('platform_middle'), -4.12))   # walking surface at z = 0
keep('escape_railing', g('railing_middle'), 800, move=off(g('railing_middle'), -5.12))
keep('escape_railing_open', g('railing_bottom'), 850, move=off(g('railing_bottom'), 1.88))
keep('escape_stairs', g('stairs'), 2600, move=off(g('stairs'), .89))
keep('escape_ladder', g('ladder_bottom'), 420, move=(0, 0, 3.56))
gt = 'modular_metal_gutter'; L = load(gt); g = lambda n: L[f'{gt}_{n}']
keep('pipe_section', g('section'), 48, flat=True); keep('pipe_coupler', g('coupler'), 60, flat=True); keep('pipe_funnel', g('funnel'), 140, flat=True)
keep('pipe_bracing', g('bracing'), 90, flat=True); keep('pipe_outlet', g('outlet'), 260, flat=True)
ip = 'modular_industrial_pipes_01'; L = load(ip); g = lambda n: L[f'{ip}_{n}']
for i, t in ((2, 200), (3, 320), (4, 280), (8, 700)): keep(f'ind_pipe{i:02d}', g(f'pipe{i:02d}'), t)
keep('street_lamp', one('street_lamp_02'), 1300, angle=45)
keep('wall_lamp', one('industrial_wall_lamp'), 460, drop='back')
L = load('exterior_aircon_unit'); keep('aircon', L['exterior_aircon_unit'], 720, drop='back'); keep('aircon_rusted', L['exterior_aircon_unit_rusted'], 720, drop='back')
for n in ('rollershutter_door', 'rollershutter_window_01', 'rollershutter_window_03'):
    L = load(n); keep(n.replace('roller', ''), L[n], 380, flat=True, drop='behind'); keep(n.replace('roller', '') + '_g', L[n + '_graffiti'], 380, flat=True, drop='behind')
L = load('power_box_01'); keep('power_box', L['power_box_01_box'], 520, drop='back'); keep('power_door', L['power_box_01_door'], 160)
keep('utility_box', one('utility_box_01'), 600, drop='under'); keep('cat_statue', one('concrete_cat_statue'), 900, drop='under', angle=80)
keep('planter_box', one('planter_box_01'), 460, drop='under'); keep('camera', one('security_camera_01'), 420)
L = load('metal_trash_can')
for k in ('', '_rust'):
    b = [n for n in L if (n.endswith('trash_can' + k))]; print(k, list(L))
    keep('can' + k, L['metal_trash_can' + k], 640, drop='under'); keep('can_lid' + k, L[f'metal_trash_can{k}_lid'], 200)
keep('manhole', one('water_manhole_cover', 'water_manhole_cover'), 460, drop='under'); keep('manhole_frame', one('water_manhole_cover', 'water_manhole_cover_frame'), 200, drop='under')
keep('trashbag', one('trashbag'), 480, drop='under', angle=60); keep('barrel', one('barrel_03'), 320, drop='under')
keep('cardboard', one('cardboard_box_01'), 260, drop='under', angle=50, move=(0, 0, .0)); keep('crate', one('plastic_crate_02'), 560, drop='under')
L = load('wooden_crate_01'); keep('chest', L['wooden_crate_01'], 500, drop='under'); keep('chest_lid', L['wooden_crate_01_lid'], 120)
keep('tyre', one('old_tyre'), 340); keep('pot', one('planter_pot_clay'), 420, drop='under')
L = load('fire_hydrant')
keep('hydrant', L['fire_hydrant_aged'], 800, drop='under'); keep('hydrant_cap1', L['fire_hydrant_cap_01_aged'], 160); keep('hydrant_cap2', L['fire_hydrant_cap_02_aged'], 110); keep('hydrant_cap3', L['fire_hydrant_cap_03_aged'], 110)
keep('hand_truck', one('hand_truck'), 800)
np.savez_compressed(OUT, names=np.array(names), **store)
print('saved', OUT, len(store) // 4, 'pieces')
