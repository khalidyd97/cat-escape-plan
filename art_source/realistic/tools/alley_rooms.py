"""Renders the rooms that are seen through the alley's windows (Blender, Cycles).
blender -b -P tools/alley_rooms.py -- <out folder> <polyhaven folder>
Every picture is one window seen from the street, 512 px, stored as half-float .exr."""
import bpy, math, random, sys
from mathutils import Vector

OUT, SRC = sys.argv[-2].rstrip('/') + '/', sys.argv[-1].rstrip('/') + '/'
W, H, D = 3.4, 2.7, 3.6            # room size; the window plane is y = 0 and the room goes to +y
WIN = 2.2                          # the picture shows 2.2 x 2.2 m of window, from z = 0.5


def mat(name, col, rough=0.8, emit=0.0, trans=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    if trans:                      # thin cloth: half of the light goes through
        nt = m.node_tree; t = nt.nodes.new('ShaderNodeBsdfTranslucent'); t.inputs[0].default_value = (*col, 1)
        mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = trans
        nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(t.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], nt.nodes['Material Output'].inputs[0])
    return m


def link(o):
    bpy.context.scene.collection.objects.link(o); return o


def box(x, y, z, sx, sy, sz, m):
    v = [(x + sx * a, y + sy * b, z + sz * c) for a in (-.5, .5) for b in (-.5, .5) for c in (0, 1)]
    me = bpy.data.meshes.new('b')
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(m); return link(bpy.data.objects.new('b', me))


def curtain(x0, x1, z0, z1, m, folds, gather=0.0):
    """A hanging cloth with folds; gather pulls it to one side lower down."""
    n, k = 160, 14; v, f = [], []
    for j in range(k + 1):
        t = j / k; pull = gather * math.sin(min(1, t * 1.5) * math.pi / 2)
        for i in range(n + 1):
            s = i / n; x = x0 + (x1 - x0) * s * (1 - pull) if gather >= 0 else x1 - (x1 - x0) * (1 - s) * (1 + pull)
            y = 0.12 + 0.035 * math.sin(s * folds * 6.283 + math.sin(s * 9) * 1.3) + 0.01 * math.sin(s * 47 + t * 3)
            v.append((x, y, z1 + (z0 - z1) * t))
    for j in range(k):
        for i in range(n):
            a = j * (n + 1) + i; f.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new('c'); me.from_pydata(v, [], f); me.materials.append(m); me.shade_smooth()
    return link(bpy.data.objects.new('c', me))


def light(x, y, z, watt, col, size=0.12):
    l = bpy.data.lights.new('l', 'POINT'); l.energy = watt; l.color = col; l.shadow_soft_size = size
    o = link(bpy.data.objects.new('l', l)); o.location = (x, y, z); return o


def ball(x, y, z, r, m, sz=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=24, ring_count=12)
    o = bpy.context.object; o.scale.z = sz; o.data.materials.append(m); o.data.shade_smooth(); return o


def shade(x, y, z, r, col, power):
    """A lamp shade that glows, with a bulb in it."""
    bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r * .6, depth=r * 1.1, end_fill_type='NOTHING', location=(x, y, z), vertices=32)
    o = bpy.context.object; o.data.materials.append(mat('shade', col, .9, 0, .6)); o.data.shade_smooth()
    light(x, y, z, power, (1, .72, .42), .04)


def model(name, x, y, z, s=1.0, turn=0.0, m=None, only=None):
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{SRC}{name}/{name}_1k.gltf')
    new = [o for o in bpy.data.objects if o not in old]
    e = link(bpy.data.objects.new('e', None))
    for o in new:
        if only and o.type == 'MESH' and o.name != only: bpy.data.objects.remove(o); continue
        if o.parent is None: o.parent = e
        if m and o.type == 'MESH':
            for i in range(len(o.data.materials)): o.data.materials[i] = m
    e.location = (x, y, z); e.scale = (s, s, s); e.rotation_euler.z = math.radians(turn)


def plant(x, y, z, r, R, dark=False):
    m = mat('leaf', (.02, .035, .015) if dark else (.05, .13, .04), .5, 0, .3); v, f = [], []
    for i in range(46):
        a, e = R.uniform(0, 6.28), R.uniform(.2, 1.4); L = r * R.uniform(.6, 1.2)
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))); s = Vector((-math.sin(a), math.cos(a), 0)) * L * .16
        p = Vector((x, y, z)); b = len(v)
        v += [p, p + d * L * .6 + s, p + d * L + Vector((0, 0, -L * .3)), p + d * L * .6 - s]; f.append((b, b + 1, b + 2, b + 3))
    me = bpy.data.meshes.new('p'); me.from_pydata([tuple(q) for q in v], [], f); me.materials.append(m); link(bpy.data.objects.new('p', me))
    model('planter_pot_clay', x, y, z - .2, .9)


def shelf(x, z, w, h, R, y=D - .2, back=(.2, .11, .06)):
    wood = mat('wood', back, .6); box(x, y + .13, z, w, .02, h, wood)
    n = max(1, int(h / .36))
    for i in range(n + 1): box(x, y, z + i * h / n, w, .28, .025, wood)
    for s in (-1, 1): box(x + s * w / 2, y, z, .025, .28, h, wood)
    for i in range(n):
        q = x - w / 2 + .04
        while q < x + w / 2 - .06:
            t = R.uniform(.018, .05); hh = R.uniform(.18, .3)
            if R.random() < .82:
                c = R.choice([(.35, .06, .04), (.07, .12, .22), (.45, .36, .22), (.08, .18, .1), (.5, .46, .4), (.12, .05, .1), (.5, .25, .05)])
                box(q + t / 2, y - .02, z + i * h / n + .02, t * .9, .18, hh, mat('book', c, .7))
            q += t


def build(kind):
    R = random.Random(hash(kind) if isinstance(kind, int) else sum(map(ord, kind)))
    walls = {'living': (.62, .42, .24), 'reading': (.32, .42, .36), 'kitchen': (.72, .66, .5), 'bedroom': (.55, .3, .26), 'blinds': (.6, .5, .36),
             'work': (.38, .36, .33), 'stock': (.42, .4, .36), 'sheer': (.7, .52, .34), 'cat': (.62, .44, .22), 'vet_a': (.75, .8, .78), 'vet_b': (.78, .8, .8),
             'dark_curtain': (.3, .3, .3), 'dark_room': (.28, .26, .25), 'dark_blinds': (.3, .3, .3), 'stairs': (.5, .48, .4)}[kind]
    wm, wh = mat('wall', walls, .9), mat('ceil', (.8, .77, .7), .9)
    fl = mat('floor', (.24, .14, .08), .5)
    box(0, D + .05, 0, W, .1, H, wm); box(-W / 2 - .05, D / 2, 0, .1, D, H, wm); box(W / 2 + .05, D / 2, 0, .1, D, H, wm)
    box(0, D / 2, -.1, W, D, .1, fl); box(0, D / 2, H, W, D, .1, wh)
    box(0, D - .01, 0, W, .03, .12, wh); box(0, D - .03, H - .1, W, .06, .1, wh)      # skirting and ceiling moulding
    warm = (1, .7, .4)
    if kind == 'living':
        shade(.15, 1.6, 2.0, .24, (1, .75, .45), 34); box(.15, 1.6, 2.12, .01, .01, .6, mat('w', (0, 0, 0)))
        shelf(-1.0, .3, 1.0, 1.9, R); box(.8, D - .02, 1.4, .7, .03, .5, mat('fr', (.05, .03, .02))); box(.8, D - .04, 1.45, .6, .03, .4, mat('pic', (.2, .35, .42)))
        c = mat('cur', (.62, .2, .1), .9, 0, .45); curtain(-1.25, -.55, .4, 2.75, c, 7); curtain(.6, 1.25, .4, 2.75, c, 6); plant(.35, .3, .75, .4, R)
    elif kind == 'reading':
        shelf(-.6, .3, 1.4, 2.2, R); shelf(1.0, .3, 1.2, 2.2, R); shade(.55, .9, 1.35, .2, (1, .8, .5), 26)
        c = mat('cur', (.75, .66, .48), .9, 0, .5); curtain(-1.25, -.75, .4, 2.75, c, 5); curtain(.85, 1.25, .4, 2.75, c, 4)
    elif kind == 'kitchen':
        cab = mat('cab', (.22, .36, .33), .5); box(-.2, D - .2, 1.5, 2.6, .36, .75, cab); box(-.2, D - .3, 0, 2.6, .6, .9, cab)
        for i in range(5): box(-1.3 + i * .55, D - .385, 1.52, .5, .02, .7, mat('d', (.26, .42, .38), .4))
        box(0, D - .01, .9, W, .02, .6, mat('tile', (.7, .68, .6), .2)); box(0, 1.8, 2.55, .9, .16, .08, mat('tube', (1, .82, .6), .5, 9)); light(0, 1.8, 2.4, 45, (1, .8, .56), .2)
        c = mat('cur', (.8, .72, .55), .9, 0, .5); curtain(-1.2, 1.2, 2.15, 2.75, c, 16); plant(-.55, .25, .75, .33, R)
        for i in range(4): ball(.2 + i * .16, .22, .82, .05, mat('jar', R.choice([(.5, .1, .05), (.6, .45, .1), (.1, .2, .1)]), .3), 1.6)
    elif kind == 'bedroom':
        shade(-.5, D - .4, 1.15, .2, (1, .6, .38), 30); box(.6, D - .25, 0, 1.1, .5, 2.1, mat('ward', (.2, .1, .06), .5))
        c = mat('cur', (.7, .42, .36), .9, 0, .55); curtain(-1.25, -.15, .4, 2.75, c, 10, .45); curtain(.15, 1.25, .4, 2.75, c, 10, -.45)
    elif kind in ('blinds', 'dark_blinds'):
        lit = kind == 'blinds'
        if lit: light(0, 1.6, 2.2, 60, warm, .2); shade(.4, 1.8, 2.05, .22, (1, .8, .5), 20)
        m = mat('slat', (.7, .62, .5), .5, 0, .25)
        for i in range(44):
            o = box(0, .1, 0, 2.3, .045, .003, m); o.location = (0, 0, .5 + i * .05); o.rotation_euler.x = 0
            o.data.transform(__import__('mathutils').Matrix.Translation((0, .1, 0)) @ __import__('mathutils').Matrix.Rotation(math.radians(-38), 4, 'X') @ __import__('mathutils').Matrix.Translation((0, -.1, 0)))
        shelf(-.7, .3, 1.2, 2.0, R)
    elif kind == 'work':
        for x in (-.8, .8): box(x, 1.7, 2.5, .16, 1.5, .07, mat('tube', (1, .88, .68), .5, 7)); light(x, 1.7, 2.35, 30, (1, .82, .58), .2)
        model('steel_frame_shelves_01', .1, D - .5, 0, .12, 0) if False else shelf(.5, .2, 1.6, 2.2, R, back=(.2, .2, .2))
        for i in range(5): model('cardboard_box_01', -1.1 + (i % 2) * .5, 2.6 - (i % 3) * .3, .2 + (i // 2) * .36, 1.0, R.uniform(-20, 20)) if i < 4 else None
        box(0, .5, 0, 3.0, .7, .95, mat('bench', (.22, .14, .08), .7)); model('industrial_wall_sconce', -.6, 1.2, 1.6, 1.4)
    elif kind == 'stock':
        light(0, 1.2, 2.45, 42, (1, .76, .46), .06); ball(0, 1.2, 2.35, .05, mat('bulb', (1, .8, .5), .5, 60)); box(0, 1.2, 2.4, .01, .01, .4, mat('w', (0, 0, 0)))
        for i in range(9): model('cardboard_box_01', -1.2 + (i % 4) * .72 + R.uniform(-.1, .1), R.uniform(.7, 2.6), .3 + (i // 4) * .5 + R.uniform(0, .1), 1.5, R.uniform(-30, 30))
        model('wooden_ladder', .9, 1.7, 0, 1.6, 20)
    elif kind == 'sheer':
        shade(-.3, 1.5, 1.95, .26, (1, .78, .5), 60); shelf(.8, .3, 1.0, 1.8, R)
        c = mat('cur', (.85, .74, .56), .9, 0, .75); curtain(-1.3, 1.3, .3, 2.75, c, 22)
        c = mat('cur2', (.3, .12, .08), .9, 0, .3); curtain(-1.3, -.85, .3, 2.75, c, 5); curtain(.85, 1.3, .3, 2.75, c, 5)
    elif kind == 'cat':
        shade(.4, 1.9, 1.95, .26, (1, .72, .4), 55); shelf(-.9, .3, 1.0, 2.0, R)
        c = mat('cur', (.3, .36, .22), .9, 0, .45); curtain(-1.3, -.6, .4, 2.75, c, 7, .3); curtain(.65, 1.3, .4, 2.75, c, 7, -.3)
        model('concrete_cat_statue', .12, .2, .98, 1.5, 200, mat('blackcat', (.012, .01, .01), .6)); box(0, .2, .9, 2.4, .3, .06, mat('sill', (.6, .55, .45), .5))
    elif kind in ('vet_a', 'vet_b'):
        for x in (-.7, .7): box(x, 1.6, 2.62, .5, 1.3, .05, mat('panel', (.93, .98, 1), .5, 7)); light(x, 1.6, 2.4, 55, (.93, .97, 1), .3)
        cab = mat('cab', (.86, .9, .9), .3); g = mat('teal', (.12, .45, .42), .4)
        box(0, D - .2, 1.45, 3.0, .36, .8, cab); box(0, D - .3, 0, 3.2, .6, .9, cab); box(0, D - .3, .9, 3.2, .62, .04, g)
        for i in range(6): box(-1.25 + i * .5, D - .385, 1.47, .47, .015, .76, mat('d', (.8, .86, .87), .25))
        box(0, 1.5, .85, 1.5, .65, .06, mat('steel', (.6, .62, .64), .25)); box(0, 1.5, 0, .2, .2, .85, cab)
        if kind == 'vet_a':
            box(1.05, 1.0, 1.0, .5, .04, .7, mat('poster', (.2, .5, .5), .5)); model('medical_box', -.8, D - .4, .95, 1.3)
            for i in range(8): ball(-.9 + i * .2, D - .35, 1.0, .05, mat('btl', R.choice([(.6, .25, .05), (.1, .3, .5), (.7, .7, .7)]), .2), 1.8)
        else:
            m = mat('slat', (.86, .88, .88), .5, 0, .2)
            for i in range(13): o = box(0, .1, 2.12 + i * .05, 2.3, .05, .003, m)
            plant(.6, .25, .75, .35, R)
    elif kind == 'stairs':
        light(.2, 1.4, 2.5, 38, (1, .82, .55), .12); ball(.2, 1.4, 2.6, .14, mat('globe', (1, .86, .62), .5, 6), .7)
        m = mat('st', (.3, .28, .26), .6)
        for i in range(12): box(-1.5 + i * .28, D - .6, 0, .28, 1.1, .22 * (i + 1), m)
        for i in range(12): box(-1.5 + i * .28, D - 1.15, .22 * (i + 1), .02, .02, .9, mat('bar', (.03, .03, .03), .4))
    elif kind == 'dark_curtain':
        c = mat('cur', (.42, .36, .28), .9, 0, .2); curtain(-1.3, -.05, .3, 2.75, c, 13); curtain(.05, 1.3, .3, 2.75, c, 13)
    elif kind == 'dark_room':
        shelf(-.7, .3, 1.2, 2.0, R); c = mat('cur', (.4, .26, .18), .9, 0, .2); curtain(-1.3, -.7, .3, 2.75, c, 7, .2); curtain(.8, 1.3, .3, 2.75, c, 6); plant(.3, .3, .78, .4, R)
    return kind.startswith('dark')


NAMES = ['living', 'reading', 'kitchen', 'bedroom', 'blinds', 'work', 'stock', 'sheer', 'cat', 'stairs', 'vet_a', 'vet_b', 'dark_curtain', 'dark_room', 'dark_blinds']
def poster_cat():
    """The photo on the LOST CAT poster: the garden statue, painted orange."""
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=SRC + 'concrete_cat_statue/concrete_cat_statue_1k.gltf')
    m=bpy.data.materials[0]; nt=m.node_tree; b=nt.nodes['Principled BSDF']; l=b.inputs['Base Color'].links[0]; src=l.from_socket
    w=nt.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value=9; w.inputs['Distortion'].default_value=5; w.bands_direction='Z'; tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'],w.inputs[0])
    r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(.35,.1,.02,1); r.color_ramp.elements[1].color=(.8,.36,.1,1); nt.links.new(w.outputs[1],r.inputs[0])
    nt.links.new(r.outputs[0],b.inputs['Base Color'])
    sc.render.engine='CYCLES'; sc.cycles.samples=64; sc.cycles.use_denoising=True; sc.render.threads_mode='FIXED'; sc.render.threads=5
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.35,.42,.4,1); w.node_tree.nodes['Background'].inputs[1].default_value=.7
    s=bpy.data.lights.new('s','SUN'); s.energy=4; so=bpy.data.objects.new('s',s); so.rotation_euler=(.6,-.6,0); sc.collection.objects.link(so)
    c=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); sc.camera=co; co.location=(.14,-.6,.24); co.rotation_euler=(Vector((0,0,.17))-co.location).to_track_quat('-Z','Y').to_euler(); c.lens=50
    sc.render.resolution_x=380; sc.render.resolution_y=360; sc.render.filepath=OUT + 'src_cat.png'; bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    for n in ([] if '--pack' in sys.argv else NAMES):
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 160; sc.cycles.use_denoising = True
        sc.render.threads_mode = 'FIXED'; sc.render.threads = 5
        w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
        dark = build(n)
        # Daylight falls in through the window: only a little for the lit rooms.
        w.node_tree.nodes['Background'].inputs[0].default_value = (.62, .66, .8, 1)
        w.node_tree.nodes['Background'].inputs[1].default_value = .9 if dark else .05
        c = bpy.data.cameras.new('c'); co = link(bpy.data.objects.new('c', c)); sc.camera = co
        # Seen from the street, a bit from below; the lens is shifted so the window stays square in the picture.
        dist, low = 5.5, (0.0 if n.startswith('vet') or n in ('work', 'stock') else 1.3)
        co.location = (0, -dist, .5 + WIN / 2 - low); co.rotation_euler = (math.pi / 2, 0, 0)
        c.sensor_width = 36; c.lens = 36 * dist / WIN; c.shift_y = low / WIN
        sc.render.resolution_x = sc.render.resolution_y = 512
        sc.view_settings.view_transform = 'Raw'
        sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '16'
        sc.render.filepath = f'{OUT}{n}.exr'; bpy.ops.render.render(write_still=True)
        print('ROOM', n)
    # Plain numbers are easier to read for tools/alley_atlas.py than .exr files.
    import numpy as np
    for n in NAMES:
        im = bpy.data.images.load(f'{OUT}{n}.exr'); im.colorspace_settings.name = 'Non-Color'; a = np.zeros(512 * 512 * 4, np.float32); im.pixels.foreach_get(a)
        np.save(f'{OUT}{n}.npy', a.reshape(512, 512, 4)[::-1, :, :3])
    if '--pack' not in sys.argv: poster_cat()
