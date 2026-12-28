"""Quick picture of a model file. blender -b --factory-startup -P tools/look.py -- <file> <out.png> [yaw] [frame]"""
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
f = a[0]
if f.lower().endswith('.fbx'): bpy.ops.import_scene.fbx(filepath=f)
else: bpy.ops.import_scene.gltf(filepath=f)
sc = bpy.context.scene
if len(a) > 3: sc.frame_set(int(a[3]))
dg = bpy.context.evaluated_depsgraph_get()
lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3); tris = 0
for o in bpy.data.objects:
    if o.type == 'MESH':
        m = o.evaluated_get(dg).to_mesh(); m.calc_loop_triangles(); tris += len(m.loop_triangles)
        for v in m.vertices:
            w = o.matrix_world @ v.co
            for i in range(3): lo[i] = min(lo[i], w[i]); hi[i] = max(hi[i], w[i])
print('LOOK', f, 'tris', tris, 'size', [round(x, 3) for x in hi - lo], 'low', [round(x, 3) for x in lo])
for o in bpy.data.objects:
    if o.type == 'ARMATURE': print('RIG', o.name, len(o.data.bones), [b.name for b in o.data.bones][:140])
    if o.type == 'MESH': print('MESH', o.name, len(o.data.polygons), 'keys', len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0, [m.name for m in o.data.materials if m])
for c in bpy.data.actions: print('ACTION', c.name, [round(x) for x in c.frame_range])
mid = (lo + hi) / 2; r = (hi - lo).length / 2 or 1
yaw = math.radians(float(a[2]) if len(a) > 2 else 35)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
d = Vector((math.sin(yaw), -math.cos(yaw), 0.3)).normalized()
cam.data.clip_end = r * 20; cam.data.clip_start = r / 100
cam.location = mid + d * r * 3.0; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .5, .55, 1)
s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sc.collection.objects.link(s); s.data.energy = 3; s.rotation_euler = (0.8, 0.2, yaw + 0.6)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.threads_mode = 'FIXED'; sc.render.threads = 6
sc.render.resolution_x = 640; sc.render.resolution_y = 640; sc.render.filepath = a[1]; sc.view_settings.view_transform = 'AgX'
bpy.ops.render.render(write_still=True)
