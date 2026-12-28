"""Lists every object in the downloaded models: size and triangle count. blender -b --factory-startup -P tools/list_models.py -- <folder>"""
import bpy, sys, glob, os
root = sys.argv[sys.argv.index('--') + 1]
for f in sorted(glob.glob(root + '/*/*.gltf')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    o = [x for x in bpy.data.objects if x.type == 'MESH']
    print('##', os.path.basename(os.path.dirname(f)), 'objects', len(o), 'materials', len(bpy.data.materials))
    for x in o:
        x.data.calc_loop_triangles()
        d, p = x.dimensions, x.matrix_world.translation
        print('   ', x.name, len(x.data.loop_triangles), 'size', [round(v, 2) for v in d], 'at', [round(v, 2) for v in p])
