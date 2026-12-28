"""Builds the street pieces and bakes their light.
blender -b -P tools/build_alley.py -- <project> <pieces.npz> <work folder> <job> [options]
  shapes            all pieces -> <work>/chunk_<k>.npz, assets/alley/chunk_<k>.glb, materials.json, lamps.json
  bake k [samples]  light of one piece (-1 = first) -> <work>/light_<k>.npy
  finish            joins the ends, writes assets/alley/chunk_<k>_light.exr
  look k out.png camx,camy,camz lookx,looky,lookz [fov] [samples]   a Cycles picture (Godot axes) to check against the game
  panorama k out.hdr   what a cat in the middle of the piece sees"""
import json, math, os, sys, time
import numpy as np
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alley_kit as K
import alley_layout as Y

A = sys.argv[sys.argv.index('--') + 1:]; ROOT, PIECES, WORK = [os.path.abspath(a).replace('\\', '/') + ('' if a.endswith('.npz') else '/') for a in A[:3]]; JOB = A[3]; REST = A[4:]
OUT = ROOT + 'assets/alley/'; LIGHT = json.load(open(ROOT + 'tools/light.json')); GLOW = 3.0; MAP = 2048
name = lambda k: 'first' if k < 0 else f'chunk_{k}'
NEXT = {-1: (None, 0)} | {k: ((k - 1) % 6, (k + 1) % 6) for k in range(6)}


def materials():
    m = {n: {'tex': 'res://' + t, 'tint': list(tint)} for n, (t, s, tint) in K.WALLS.items()}
    m['al_road']['wet'] = .8; m['al_pave']['wet'] = .35; m['al_kit'] = {'tex': 'res://assets/alley/kit'}; m['al_props'] = {'tex': 'res://assets/alley/props'}
    m['al_glass'] = {'a': 'res://assets/alley/glass_a.jpg', 'e': 'res://assets/alley/glass_e.jpg', 'emit': [1, 1, 1], 'emit_energy': GLOW, 'rough': .1}
    return m


def make_shapes():
    lib = K.Lib(PIECES, OUT + 'cells.json'); lamps = {}; used = set()
    for k, f in Y.CHUNKS.items():
        if REST and str(k) not in REST: continue
        c = Y.Street(lib, 100 + k); c.ground(); f(c); P, N, U, L, isl, mat, dens = c.finish()
        uv, places, scale, full = K.pack_light(P, L, isl, dens, c.big, MAP); names = sorted(set(mat)); used |= set(names)
        np.savez_compressed(f'{WORK}{name(k)}.npz', P=P, N=N, U=U, L=uv, M=np.array([names.index(x) for x in mat]), names=np.array(names), places=json.dumps(places), lamps=json.dumps(c.lamps))
        lamps[str(k)] = [l for l in c.lamps if l['live']][:4]; print('BUILT', name(k), len(P), 'triangles', len(names), 'materials', 'small map px/m %.0f' % scale, 'full %.2f' % full, 'islands', len(dens)); print('   ', {a: b for a, b in sorted(c.stats.items(), key=lambda q: -q[1])}); print('   ', names, 'x', P[..., 0].min().round(2), P[..., 0].max().round(2), 'z', P[..., 2].max().round(2))
        low = P[(np.abs(P[..., 0]).min(1) < 3.7) & (P[..., 2].min(1) > .03)]
        if len(low): print('    over the road from', low[..., 2].min().round(2), 'm')
        fresh(); o = mesh(k); bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=f'{OUT}{name(k)}.glb', use_selection=True, export_format='GLB', export_tangents=True, export_materials='EXPORT', export_image_format='NONE', export_yup=True)
    if not REST or len(REST) == 7:
        json.dump({n: m for n, m in materials().items() if n in used}, open(OUT + 'materials.json', 'w'), indent=1)
    old = json.load(open(OUT + 'lamps.json')) if os.path.exists(OUT + 'lamps.json') else {}
    for k, ls in lamps.items():
        # A point lamp of W watts gives W / (4 pi^2 d^2) in the baked map. Godot's light gives energy / d. Made equal 2 m away.
        old[k] = [dict(pos=[round(l['pos'][0], 3), round(l['pos'][2], 3), round(-l['pos'][1], 3)], colour=l['colour'], energy=round(l['watt'] / (4 * math.pi ** 2 * 4) * 2, 3), range=6.0) for l in ls]
    json.dump(old, open(OUT + 'lamps.json', 'w'), indent=1)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.render.threads_mode = 'FIXED'; s.render.threads = 5; s.cycles.device = 'CPU'; return s


def mesh(k, at=0.0, simple=False):
    d = np.load(f'{WORK}{name(k)}.npz'); P = d['P']; n = len(P); key = np.round(P.reshape(-1, 3) * 20000).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); co = P.reshape(-1, 3)[first].copy(); co[:, 1] += at; inv = inv.ravel()
    t = inv.reshape(-1, 3); ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2]); t = t[ok]; n = len(t)
    me = bpy.data.meshes.new(name(k)); me.vertices.add(len(co)); me.vertices.foreach_set('co', co.astype(np.float32).ravel()); me.loops.add(n * 3); me.loops.foreach_set('vertex_index', t.ravel().astype(np.int32))
    me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(n, dtype=np.int32) * 3); me.polygons.foreach_set('material_index', d['M'][ok].astype(np.int32))
    for nm, uv in (('UVMap', d['U']), ('Light', d['L'])): me.uv_layers.new(name=nm).data.foreach_set('uv', uv[ok].astype(np.float32).ravel())
    me.update(); me.shade_smooth(); me.normals_split_custom_set(d['N'][ok].reshape(-1, 3).astype(np.float32))
    for x in d['names']: me.materials.append(material(str(x)))
    o = bpy.data.objects.new(name(k), me); bpy.context.scene.collection.objects.link(o); return o


def material(n):
    if n in bpy.data.materials: return bpy.data.materials[n]
    d = materials()[n]; m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; f = lambda p: p.replace('res://', ROOT)
    if JOB == 'shapes': return m

    def tex(p, data):
        # For baking, small copies of the colour pictures are enough (tools/alley_small.py makes them); they save a lot of memory.
        q = WORK + 'small/' + os.path.basename(p); q = q if JOB == 'bake' and os.path.exists(q) else f(p)
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(q, check_existing=True); t.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return t.outputs[0]
    a = tex(d.get('a') or d['tex'] + '_a.jpg', False); mx = nt.nodes.new('ShaderNodeVectorMath'); mx.operation = 'MULTIPLY'; c = [x / 12.92 if x < .04045 else ((x + .055) / 1.055) ** 2.4 for x in d.get('tint', (1, 1, 1))]; mx.inputs[1].default_value = c; nt.links.new(a, mx.inputs[0]); nt.links.new(mx.outputs[0], b.inputs['Base Color'])
    if 'tex' in d and JOB == 'bake': b.inputs['Roughness'].default_value = .8; b.inputs['Specular IOR Level'].default_value = .2
    elif 'tex' in d:
        s = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex(d['tex'] + '_orm.jpg', True), s.inputs[0]); nt.links.new(s.outputs[1], b.inputs['Roughness']); nt.links.new(s.outputs[2], b.inputs['Metallic'])
        if JOB == 'look': nm = nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map = 'UVMap'; nt.links.new(tex(d['tex'] + '_n.jpg', True), nm.inputs[1]); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    else:
        b.inputs['Roughness'].default_value = d['rough']; nt.links.new(tex(d['e'], False), b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = GLOW
        # Light from the lamps may pass the lantern glass.
        lp, tr, mix = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeBsdfTransparent'), nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(lp.outputs['Is Shadow Ray'], mix.inputs[0]); nt.links.new(b.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], nt.nodes['Material Output'].inputs[0])
    return m


def world(s):
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; nt = w.node_tree; e = nt.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(ROOT + 'assets/sky/sunset.hdr')
    tc, mp = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeMapping')
    # Picture column = direction + sky_turn (as in shaders/sky.gdshader); Blender's own zero is a quarter turn away.
    mp.inputs['Rotation'].default_value[2] = math.pi / 2 - LIGHT['sky_turn'] * 2 * math.pi
    nt.links.new(tc.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], nt.nodes['Background'].inputs[0]); nt.nodes['Background'].inputs[1].default_value = LIGHT['sky_energy']; return nt.nodes['Background']


def sun(s):
    x, y, z = LIGHT['sun_from']; l = bpy.data.lights.new('Sun', 'SUN'); l.energy = math.pi * LIGHT['sun_energy']; l.angle = math.radians(1.6)
    l.color = [v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4 for v in LIGHT['sun_colour']]             # Godot reads the colour as sRGB
    o = bpy.data.objects.new('Sun', l); o.rotation_euler = Vector((x, -z, y)).to_track_quat('Z', 'Y').to_euler(); s.collection.objects.link(o); return o


def lamps(k, at):
    r = []
    for l in json.loads(str(np.load(f'{WORK}{name(k)}.npz')['lamps'])):
        p = bpy.data.lights.new('lamp', 'POINT'); p.energy = l['watt']; p.color = l['colour']; p.shadow_soft_size = l['size']; o = bpy.data.objects.new('lamp', p); o.location = Vector(l['pos']) + Vector((0, at, 0)); bpy.context.scene.collection.objects.link(o); r.append(o)
    return r


def street(k):
    """The piece with a neighbour before and behind it. The first piece starts at the clinic's end wall."""
    a, b = NEXT[k]; o = mesh(k); ls = lamps(k, 0) + lamps(b, 24); mesh(b, 24)
    if a is not None: mesh(a, -24); ls += lamps(a, -24)
    else:
        v = [(-12.5, -.02, 0), (12.5, -.02, 0), (12.5, -.02, 8.3), (-12.5, -.02, 8.3)]; me = bpy.data.meshes.new('end'); me.from_pydata(v, [], [(0, 1, 2, 3)]); m = bpy.data.materials.new('end'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.35, .55, .5, 1); me.materials.append(m); bpy.context.scene.collection.objects.link(bpy.data.objects.new('end', me))
    return o, ls


def bake(k, samples):
    s = fresh(); o, ls = street(k); print('BAKED nothing yet, scene made %.0f s' % (time.time() - T0), flush=True); bg = world(s); su = sun(s); img = bpy.data.images.new('light', MAP, MAP, alpha=False, float_buffer=True); img.colorspace_settings.name = 'Non-Color'
    s.cycles.samples = samples; s.cycles.max_bounces = 6; s.cycles.diffuse_bounces = 5; s.cycles.use_adaptive_sampling = False; s.cycles.sample_clamp_indirect = 6; s.cycles.use_denoising = False
    for m in o.data.materials: t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.nodes.active = t; t.select = True
    o.data.uv_layers.active = o.data.uv_layers['Light']; bpy.context.view_layer.objects.active = o; o.select_set(True); s.render.bake.margin = 5; s.render.bake.margin_type = 'EXTEND'; s.render.bake.use_clear = True; r = []
    for part in ('sky and lamps', 'sun after its first bounce'):
        first = part.startswith('sky'); su.hide_render = first; bg.inputs[1].default_value = LIGHT['sky_energy'] if first else 0
        for l in ls: l.hide_render = not first
        for m in bpy.data.materials:
            if m.name.startswith('al_glass'): m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = GLOW if first else 0
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'} if first else {'INDIRECT'}, use_clear=True, margin=5)
        a = np.zeros(MAP * MAP * 4, np.float32); img.pixels.foreach_get(a); r.append(a.reshape(MAP, MAP, 4)[:, :, :3].copy()); print('BAKED', name(k), part, r[-1].mean((0, 1)), '%.0f s' % (time.time() - T0), flush=True)
    np.save(f'{WORK}light_{name(k)}.npy', np.stack(r))


def save_exr(a, path, w, h, fmt='OPEN_EXR'):
    im = bpy.data.images.new('out', w, h, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; q = np.ones((h, w, 4), np.float32); q[:, :, :3] = a; im.pixels.foreach_set(q.ravel()); im.update()
    s = bpy.context.scene; s.render.image_settings.file_format = fmt; s.view_settings.view_transform = 'Raw'
    if fmt == 'OPEN_EXR': s.render.image_settings.color_depth = '16'; s.render.image_settings.exr_codec = 'ZIP'; s.render.image_settings.color_mode = 'RGB'
    im.save_render(path, scene=s)


def denoise(a):
    """Open Image Denoise through a tiny compositor scene."""
    h, w = a.shape[:2]; s = fresh(); im = bpy.data.images.new('in', w, h, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; q = np.ones((h, w, 4), np.float32); q[:, :, :3] = a; im.pixels.foreach_set(q.ravel()); im.update(); im.pack()
    g = bpy.data.node_groups.new('dn', 'CompositorNodeTree'); g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); s.compositing_node_group = g
    i, d, o = g.nodes.new('CompositorNodeImage'), g.nodes.new('CompositorNodeDenoise'), g.nodes.new('NodeGroupOutput'); i.image = im; g.links.new(i.outputs[0], d.inputs[0]); g.links.new(d.outputs[0], o.inputs[0])
    c = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', c); s.collection.objects.link(co); s.camera = co; s.cycles.samples = 1; s.render.resolution_x, s.render.resolution_y = w, h; s.render.use_compositing = True; s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'OPEN_EXR'; s.render.image_settings.color_depth = '32'; p = WORK + 'dn.exr'; s.render.filepath = p; bpy.ops.render.render(write_still=True)
    r = bpy.data.images.load(p, check_existing=False); r.colorspace_settings.name = 'Non-Color'; b = np.zeros(w * h * 4, np.float32); r.pixels.foreach_get(b); return b.reshape(h, w, 4)[:, :, :3].copy()


def finish():
    ks = [k for k in Y.CHUNKS if os.path.exists(f'{WORK}light_{name(k)}.npy')]; maps, place = {}, {}
    for k in ks:
        a = np.load(f'{WORK}light_{name(k)}.npy'); maps[k] = np.maximum(denoise(a[0]) + denoise(a[1]), 0); place[k] = json.loads(str(np.load(f'{WORK}{name(k)}.npz')['places']))
    # Every piece must fit every other piece: near the ends the ground light fades to one shared cross-section.
    for part in ('road', 'walk-1', 'walk1'):
        q = place[ks[0]][part]; y, x, h = q['y'], q['x'], q['h'] + 1; n = int(LEN * q['k']); f = int(2.2 * q['k']); ends = []
        for k in ks:
            r = maps[k][y - 1:y + h, x:x + n]; ends.append(r[:, -30:].mean(1)); ends += [r[:, :30].mean(1)] if k >= 0 else []
        ends = np.array(ends); mean = ends.mean(0); print('ENDS', part, 'spread', (ends.std(0) / mean).mean().round(3))
        for k in ks:
            r = maps[k][y - 1:y + h]; t = np.clip(np.arange(f + 4) / f, 0, 1); t = (t * t * (3 - 2 * t))[None, :, None]; e = r[:, x + n - f - 3:x + n + 1]; e[:] = e * t[:, ::-1] + mean[:, None] * (1 - t[:, ::-1])
            if k >= 0: e = r[:, x - 1:x + f + 3]; e[:] = e * t + mean[:, None] * (1 - t)
    for k in ks: save_exr(maps[k], f'{OUT}{name(k)}_light.exr', MAP, MAP); print('LIGHT', name(k), 'mean', maps[k].mean((0, 1)).round(3), 'max', maps[k].max().round(2), 'black', float((maps[k].sum(2) <= 1e-4).mean().round(3)))


LEN, T0 = 24.0, time.time()


def look(k, out, cam, at, fov=78, samples=48, size=(540, 960), pano=False):
    s = fresh(); street(k); world(s); su = sun(s); c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); s.collection.objects.link(o); s.camera = o; g = lambda p: Vector((p[0], -p[2], p[1]))
    s.cycles.samples = samples; s.cycles.use_denoising = True; s.cycles.sample_clamp_indirect = 8; s.render.resolution_x, s.render.resolution_y = size; o.location = g(cam)
    if pano:
        su.hide_render = False; c.type = 'PANO'; c.panorama_type = 'EQUIRECTANGULAR'; s.view_settings.view_transform = 'Raw'; s.render.image_settings.file_format = 'HDR'
        # The picture must start (u = 0) straight ahead, so its middle looks back.
        o.rotation_euler = (math.pi / 2, 0, math.pi)
    else: o.rotation_euler = (g(at) - g(cam)).to_track_quat('-Z', 'Y').to_euler(); c.sensor_fit = 'VERTICAL'; c.angle_y = math.radians(fov); s.view_settings.view_transform = 'AgX'; s.view_settings.exposure = math.log2(1.15)
    s.render.filepath = out; bpy.ops.render.render(write_still=True); print('LOOK', out)


if JOB == 'shapes': make_shapes()
elif JOB == 'bake':
    for k in REST[0].split(','): bake(int(k), int(REST[1]) if len(REST) > 1 else 48)
elif JOB == 'finish': finish()
elif JOB == 'look': v = lambda t: [float(x) for x in t.split(',')]; look(int(REST[0]), REST[1], v(REST[2]), v(REST[3]), float(REST[4]) if len(REST) > 4 else 78, int(REST[5]) if len(REST) > 5 else 48)
elif JOB == 'panorama': look(int(REST[0]), REST[1], (0, 1.2, -12), None, samples=int(REST[2]) if len(REST) > 2 else 256, size=(1024, 512), pano=True)
