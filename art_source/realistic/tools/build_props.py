"""Builds every obstacle and small thing in assets/props/. Runs inside Blender:
blender -b --factory-startup -P tools/build_props.py -- <project folder> <art_source folder> <temp folder> <what> [<what> ...]
what: cans0 cans1 cans2 wash0 wash1 wash2 bin0 bin1 bin2 van ramp cucumber fish shard sheet
"sheet" joins the soft ground shadows into one picture and has to run last.
The van pictures are painted by tools/paint_van.py (normal Python), see there."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Quaternion
from props_lib import *

A = sys.argv[sys.argv.index('--') + 1:]
setup(*[a.replace('\\', '/') for a in A[:3]])
from props_lib import ROOT, OUT, TMP, ART


# ------------------------------------------------------------- shared small things

def bag(target=1300, tint=(1, 1, 1), val=1.0, sat=1.0):
    """A full rubbish bag, about 0.53 wide and 0.57 high."""
    b = lower(polyhaven('trashbag')[0], 1500, 'bag', reach=.03)
    thin(b, target)
    if val != 1.0 or tint != (1, 1, 1):
        Mat(b.data.materials[0]).tint(tint, val=val, sat=sat)
    return b


def carton(target=400, val=1.0, tint=(1, 1, 1)):
    """A used cardboard box, 0.39 x 0.52 x 0.34, origin under its middle."""
    h = polyhaven('cardboard_box_01')[0]
    lo, hi = bounds([h])
    move(h, (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    # A plain grid box pulled onto the real one
    size = hi - lo
    b = box('carton', [v * .97 for v in size], (0, 0, size[2] / 2), edge=.012, segments=1)
    modify(b, 'SUBSURF', subdivision_type='SIMPLE', levels=2, render_levels=2)
    m = b.modifiers.new('w', 'SHRINKWRAP')
    m.target, m.wrap_method, m.offset = h, 'NEAREST_SURFACEPOINT', .002
    only(b)
    bpy.ops.object.modifier_apply(modifier='w')
    thin(b, 500)
    clean_normals(b, 50)
    b = lower(h, 0, 'carton', reach=.025, low=b)
    thin(b, target)
    Mat(b.data.materials[0]).tint(tint, val=val)
    return b


def can(rusty, lid='on', turn=0.0, target=1500, size=.93):
    """A steel rubbish can standing at the origin. lid: 'on', 'off' (none), or ((x, y, z), (rx, ry, rz)) for a lid lying about."""
    j = json.load(open(f'{ART}/polyhaven/metal_trash_can/metal_trash_can_1k.gltf'))
    pre = 'metal_trash_can' + ('_rust' if rusty else '')
    parts = {}
    for o in polyhaven('metal_trash_can'):
        parts[o.name.split('.')[0]] = o
    keep = [pre, pre + '_handle_left', pre + '_handle_right', pre + '_lid']
    for k, o in parts.items():
        if k not in keep:
            bpy.data.objects.remove(o)
    n = next(x for x in j['nodes'] if x['name'] == pre + '_lid')
    q = n['rotation']
    up = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))     # glTF to Blender
    place = up @ Matrix.Translation(n['translation']) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
    lid_o = parts[pre + '_lid']
    lid_o.data.transform(up @ place.inverted())       # flat, handle up, centred
    lid_o.data.update()
    x0 = -0.5 if rusty else 0.5
    body = [parts[pre], parts[pre + '_handle_left'], parts[pre + '_handle_right']]
    kind = 'rust' if rusty else 'zinc'
    body[0] = lower(body[0], 1700, 'can_' + kind, reach=.012)
    thin(body[0], target)
    for h in body[1:]:
        thin(h, 130)
    lid_o = lower(lid_o, 480, 'lid_' + kind, 512, reach=.012)
    done = set()
    for m in [m for x in body + [lid_o] for m in x.data.materials]:
        if m.name not in done:
            done.add(m.name)        # brighter zinc, less mirror: the player sees the shady side
            Mat(m).tint((1.0, 1.02, 1.05), val=1.9 if not rusty else 1.7, sat=.95).scale('Metallic', .55).scale('Roughness', .9)
    b = join(body)
    move(b, (-x0, 0, 0))
    move(b, size=size, turn=(0, 0, turn))
    if lid == 'off':
        bpy.data.objects.remove(lid_o)
        return [b]
    if lid == 'on':
        move(lid_o, (0, 0, .888 * size), (0, 0, turn + 25), size)
    else:
        move(lid_o, lid[0], lid[1], size)
    return [b, lid_o]


def shift(objs, at, turn=(0, 0, 0), size=1.0):
    for o in objs:
        move(o, at, turn, size)
    return objs


def dirty(objs, top=.35, amount=.45):
    done = set()
    for o in objs:
        for m in o.data.materials:
            if m.name not in done:
                done.add(m.name)
                Mat(m).grime(top, amount)
    return objs


# ------------------------------------------------------------- LOW: jump over me

def cans(k):
    if k == 0:
        o = shift(can(False, 'on', 62), (-.60, .03, 0)) + shift(can(True, ((.13, -.345, .245), (78, 0, 12)), 118), (.01, .06, 0)) \
            + shift(can(False, 'on', 97), (.605, .02, 0))
        o += [move(bag(700), (.0, .06, .42), (0, 0, 40), (.82, .82, .72))]
    elif k == 1:
        o = shift(can(True, 'on', 75), (-.60, .05, 0))
        o += [move(bag(1500), (.04, .06, 0), (0, 0, 200), (1.36, 1.3, 1.42)), move(bag(900), (-.22, -.22, 0), (0, 0, 70), (.72, .62, .68))]
        o += shift(can(False, 'on', 110), (.61, .06, 0))
        o += [move(carton(500, .9), (.36, -.27, 0), (0, 0, 78), (.62, .62, .7))]
    else:
        o = [move(carton(900), (-.6, .06, 0), (0, 0, 87), (1.42, 1.05, 1.3)), move(carton(700, .8), (-.62, .07, .44), (0, 0, 98), (1.15, .92, 1.12))]
        o += shift(can(False, ((.02, -.345, .245), (78, 0, -8)), 100), (.02, .06, 0))
        o += [move(bag(800), (.02, .05, .42), (0, 0, 10), (.82, .82, .74))]
        o += [move(bag(1500), (.58, .04, 0), (0, 0, 300), (1.14, 1.3, 1.5))]
    dirty(o)
    a = make_atlas(o, f'cans{k}', 2048, .6)
    export(contact(a, k, 1.2, .72), f'cans{k}')


# ------------------------------------------------------------- HIGH: slide under me

TEE = [(-.095, 0), (-.05, -.045), (.05, -.045), (.095, 0), (.21, -.04), (.42, -.18), (.345, -.33), (.262, -.245), (.265, -.74), (-.265, -.74), (-.262, -.245), (-.345, -.33), (-.42, -.18), (-.21, -.04)]
TEE_SEAMS = [3, 4, 6, 7, 9, 10, 12, 13]
JEANS = [(-.205, 0), (.205, 0), (.262, -.24), (.225, -1.08), (.055, -1.08), (.012, -.34), (-.012, -.34), (-.055, -1.08), (-.225, -1.08), (-.262, -.24)]
JEANS_SEAMS = [1, 2, 4, 5, 6, 8, 9]
JOHNS = [(-.085, 0), (-.04, -.06), (.04, -.06), (.085, 0), (.20, -.045), (.50, -.44), (.43, -.50), (.225, -.27), (.225, -.60), (.245, -.72), (.20, -1.50), (.075, -1.50), (.012, -.82), (-.012, -.82), (-.075, -1.50), (-.20, -1.50), (-.245, -.72),
         (-.225, -.60), (-.225, -.27), (-.43, -.50), (-.50, -.44), (-.20, -.045)]
JOHNS_SEAMS = [i for i in range(len(JOHNS)) if i not in (0, 1, 2, 5, 10, 14, 19)]
SOCK = [(-.045, 0), (.045, 0), (.045, -.22), (.075, -.27), (.155, -.30), (.16, -.355), (.12, -.375), (-.01, -.365), (-.05, -.31)]
SOCK_SEAMS = list(range(1, 9))


def rope_z(x):
    return 2.51 - .055 * (1 - min(1, abs(x)) ** 2)


def fabric(name, tex, tint, val=1.0, sat=1.0, scale=5.0, normal=.8):
    m = textured(name, tex, scale, normal)
    m.p.inputs['Metallic'].default_value = 0
    for l in list(m.p.inputs['Metallic'].links):
        m.t.links.remove(l)
    return m.tint(tint, val=val, sat=sat).creases(.55 if 'denim' in name else .7)


def put(o, x, y, top=None, flat=.9, up=None):
    """Hangs a finished cloth on the rope at x, y. flat: squash front to back."""
    lo, hi = bounds([o])
    move(o, (x, y - (lo[1] + hi[1]) / 2 * flat, (up if up is not None else rope_z(x)) + .012), size=(1, flat, 1))
    return o


def peg(x, y, mat, turn=0):
    z = rope_z(x)
    p = []
    for s in (-1, 1):
        p.append(box('peg', (.013, .009, .082), (x, y + s * .0085, z - .008), (s * 5, 0, turn), mat, 0))
    return p


def sheet(name, w, h, x, mat, target, seed, squeeze=.8, wind=260, step=.04, n=4):
    """A bed sheet or a towel: w wide and h long, the pegs n times along the top."""
    o = panel(name, [(-w / 2, -h), (w / 2, -h), (w / 2, 0), (-w / 2, 0)], step, mat)
    pins = [(-w / 2 + .02 + (w - .04) * i / (n - 1), 0, .024) for i in range(n)]
    o = hang(o, pins, squeeze, 75, wind, 0, .04, seed, target)
    # follow the sagging rope
    for v in o.data.vertices:
        v.co.z += rope_z(x + v.co.x) - rope_z(x)
    return put(o, x, .13, flat=min(1, .20 / float(np.ptp([v.co.y for v in o.data.vertices])))), [x + a * squeeze for a, _, _ in pins]


def garment(name, shape, seams, mat, pins, x, target, step=.032, flip=False, puff=.35, seed=3, wind=120, squeeze=.86, stiff=.08, size=1.0):
    """Clothes with a front and a back. pins in pattern space. flip: hung upside down."""
    pts = [(a * size, b * size) for a, b in shape]
    o = panel(name, pts, step, mat, seams)
    pins = [(a * size, b * size, r) for a, b, r in pins]
    if flip:
        low = min(b for _, b in pts)
        o.data.transform(Matrix.Translation((0, 0, low)) @ Matrix.Rotation(math.pi, 4, 'Y'))
        pins = [(-a, low - b, r) for a, b, r in pins]
    o = hang(o, pins, squeeze, 60, wind, puff, stiff, seed, target)
    return put(o, x, -.13, flat=min(1, .19 / float(np.ptp([v.co.y for v in o.data.vertices])))), [x + a * squeeze for a, _, _ in pins]


def wash(k):
    wood = textured('post', 'weathered_planks', 1.2)
    wood.tint((1.25, 1.12, 1.0), val=1.5, sat=.8).grime(.5, .5)
    line = plain('rope', (.62, .57, .48), .85).m
    peg_mat = plain('peg wood', (.62, .43, .24), .7).m
    stone = plain('foot', (.36, .345, .33), .95)
    stone.dent(.6, 30, .01).grime(.3, .6).tint(val=1.0)
    p, pegs = [], []
    for s in (-1, 1):
        p += [box('post', (.085, .085, 2.60), (s * 1.0, 0, 1.36), (0, 0, 0), wood.m, .010, 2), box('arm', (.06, .47, .07), (s * 1.0, 0, 2.52), mat=wood.m, edge=.008, segments=1),
              box('foot', (.19, .34, .16), (s * 1.0, 0, .08), mat=stone.m, edge=.018, segments=2)]
        for t in (-1, 1):       # braces between post and arm
            p.append(tube('brace', [(s * 1.0, t * .03, 2.28), (s * 1.0, t * .19, 2.49)], .014, 6, wood.m))
    for y in (-.14, .13):
        p.append(tube('rope', [(x, y, rope_z(x)) for x in np.linspace(-1.0, 1.0, 17)], .0065, 6, line))

    def cloth(r, y):
        p.append(r[0])
        pegs.extend((x, y) for x in r[1])
    if k == 0:
        m = fabric('stripes', 'waffle_pique_cotton', (1, .98, .94), 1.5, .5, 3)
        m.stripes(0, .16, .34, (.055, .15, .36), .92).stripes(0, .16, .05, (.055, .15, .36), .9, .32)
        cloth(sheet('sheet', 2.12, 1.60, 0, m.m, 2900, 4, .82, n=5), .13)
        red = fabric('red', 'cotton_jersey', (.75, .045, .035), 2.2, .0)
        red.pattern(TMP + '/tee.png', -.43, -.75, .43, 0, (.30, .012, .01), .8)
        cloth(garment('tee', TEE, TEE_SEAMS, red.m, [(-.22, -.74, .03), (.22, -.74, .03)], -.46, 1700, flip=True, seed=5), -.14)
        blue = fabric('denim', 'denim_fabric_03', (1.0, 1.0, 1.05), 1.0, 1.0, 5)
        blue.pattern(TMP + '/jeans_fade.png', -.27, -1.09, .27, 0, (.42, .52, .66), .55).pattern(TMP + '/jeans_dark.png', -.27, -1.09, .27, 0, (.02, .04, .10), .8)
        blue.pattern(TMP + '/jeans_stitch.png', -.27, -1.09, .27, 0, (.62, .33, .08), .95)
        cloth(garment('jeans', JEANS, JEANS_SEAMS, blue.m, [(-.18, 0, .03), (.18, 0, .03)], .44, 1900, puff=.9, seed=8, stiff=.8, size=1.12, squeeze=.93), -.14)
    elif k == 1:
        m = fabric('check', 'cotton_jersey', (1, .97, .92), 2.0, .2, 4)
        m.stripes(0, .11, .5, (.62, .035, .03), .55).stripes(1, .11, .5, (.62, .035, .03), .55)
        cloth(sheet('cloth', 1.16, 1.58, .42, m.m, 1900, 9, .78, n=3), .13)
        t = fabric('towel', 'waffle_pique_cotton', (.95, .62, .14), 1.35, .3, 3)
        t.stripes(1, 3.0, .10, (.95, .92, .84), .9, .53).stripes(1, 3.0, .012, (.95, .92, .84), .9, .57)
        cloth(sheet('towel', 1.02, 1.57, -.46, t.m, 1600, 12, .82, n=3), .13)
        w = fabric('white', 'cotton_jersey', (.95, .95, .94), 2.0, .1)
        w.pattern(TMP + '/tee.png', -.43, -.75, .43, 0, (.45, .45, .46), .5).pattern(TMP + '/tee_fish.png', -.17, -.48, .17, -.22, (.05, .20, .34), .85)
        cloth(garment('tee', TEE, TEE_SEAMS, w.m, [(-.20, -.045, .035), (.20, -.045, .035)], -.38, 1700, seed=15, squeeze=.9), -.14)
        for i, (x, c) in enumerate(((.24, (.05, .30, .28)), (.42, (.05, .30, .28)), (.66, (.52, .10, .07)), (.83, (.52, .10, .07)))):
            s = fabric(f'sock{i}', 'waffle_pique_cotton', c, 1.6, .1, 6)
            s.stripes(1, .05, .45, (.85, .82, .74), .9, .1)
            cloth(garment('sock', SOCK, SOCK_SEAMS, s.m, [(0, 0, .03)], x, 260, .022, seed=20 + i, size=1.12), -.14)
    else:
        m = fabric('green', 'cotton_jersey', (.30, .50, .42), 1.9, .2, 4)
        m.stripes(1, 3.2, .035, (.90, .88, .80), .95, .468)
        cloth(sheet('sheet', 2.15, 1.60, 0, m.m, 2700, 31, .81, n=4), .13)
        j = fabric('johns', 'waffle_pique_cotton', (.70, .06, .045), 1.7, .1, 4)
        j.pattern(TMP + '/johns.png', -.51, -1.51, .51, 0, (.85, .80, .70), .9)
        cloth(garment('johns', JOHNS, JOHNS_SEAMS, j.m, [(-.17, -.04, .035), (.17, -.04, .035)], -.36, 2300, seed=33, puff=.5), -.14)
        w = fabric('sailor', 'cotton_jersey', (.95, .94, .90), 1.9, .1)
        w.stripes(1, .062, .38, (.05, .11, .25), .95).pattern(TMP + '/tee.png', -.43, -.75, .43, 0, (.05, .09, .2), .5)
        cloth(garment('tee', TEE, TEE_SEAMS, w.m, [(-.22, -.74, .03), (.22, -.74, .03)], .46, 1600, flip=True, seed=37), -.14)
    for x, y in pegs:
        p += peg(x, y, peg_mat, random.uniform(-8, 8))
    lo, hi = bounds([o for o in p if o.name.split('.')[0] in ('sheet', 'cloth', 'towel', 'tee', 'jeans', 'johns', 'sock')])
    print('CLOTH', lo.round(3), hi.round(3), 'tris', {o.name: tris(o) for o in p if tris(o) > 200}, flush=True)
    a = make_atlas(p, f'wash{k}', 2048, .35, .45, 96, margin=.003)
    export(contact(a, 3 + k, 1.35, .75, reach=1.0, strength=.8), f'wash{k}')


# ------------------------------------------------------------- BLOCK: too high, run around me

def coloured(o, c, amount=.85):
    """Another plastic for a bag."""
    m = Mat(o.data.materials[0])
    m.mix(m.math('ADD', 0.0, amount), c)
    return o


def caster(x, y, turn, r=.085):
    """A small steel wheel in a fork, under a dumpster."""
    tyre = plain('tyre', (.035, .033, .032), .75).m
    steel = plain('fork', (.30, .29, .28), .5, .4)
    steel.rust(.9, .7)
    w = tube('wheel', [(-.028, 0, r), (-.022, 0, r), (.022, 0, r), (.028, 0, r)], [r * .86, r, r, r * .86], 20, tyre)
    hub = tube('hub', [(-.036, 0, r), (.036, 0, r)], r * .42, 12, steel.m)
    p = [w, hub, box('top', (.12, .13, .012), (0, .02, r * 2 + .03), mat=steel.m, edge=.003, segments=1)]
    for s in (-1, 1):
        p.append(box('side', (.008, .07, r + .04), (s * .042, .01, r * 1.5 + .01), (8, 0, 0), steel.m, .002, 1))
    return shift(p, (x, y, 0), (0, 0, turn))


def bin(k):
    f = ('aa6990763bd145ec954a0c41e9beb3f0', '15e01b41d44f412a842cf393d4eb73ca', 'aa6990763bd145ec954a0c41e9beb3f0')[k]
    o = load(f'{ART}/props/{f}.glb')
    lo, hi = bounds(o)
    c = (lo + hi) / 2
    lift = .17
    size = (1.88 / (hi[0] - lo[0]), 1.50 / (hi[1] - lo[1]), (2.40 - lift) / (hi[2] - lo[2]))
    for x in o:
        move(x, (-c[0], -c[1], -lo[2]))
        move(x, (0, 0, lift), size=(size[0] * (-1 if k == 2 else 1), size[1], size[2]))
        clean_normals(x, 40)
    for m in {m.name: m for x in o for m in x.data.materials}.values():
        r = Mat(m)
        if m.name.startswith('Material__52'):       # the black plastic lids
            r.tint(val=1.5).scale('Roughness', .8).dent(.15, 4)
        elif k == 1:
            r.tint(val=2.3, sat=1.2).scale('Metallic', .3).dent(.25)
        else:       # a fresh coat of worn paint
            r.p.inputs['Metallic'].default_value = 0
            for name in ('Metallic', 'Roughness'):
                for l in list(r.p.inputs[name].links):
                    r.t.links.remove(l)
            r.p.inputs['Roughness'].default_value = .5
            r.link(r.boxed('green_metal_rust', 1.3), r.p.inputs['Base Color'])
            r.tint(**[dict(val=2.2, sat=1.35, hue=.56), 0, dict(val=2.6, sat=2.3, hue=.285)][k])
            r.dent(.35).rust(.95, .42)
        if not m.name.startswith('Material__52'):
            r.stencil(f'{TMP}/stencil{k}.png', *[(-.05, .62, 1.62, .41), (.0, .60, 1.5, .38), (.0, .62, 1.3, .50)][k], strength=.85)
    for x in (-.66, .66):
        for y in (-.5, .5):
            o += caster(x, y, random.uniform(-40, 40))
    # The open lid stands up behind the rubbish; twice, when the closed one is taken away
    lid = next(x for x in o if len(x.data.vertices) and x.name.startswith(('defaultMaterial', 'DumpsterLid')) and bounds([x])[1][2] > 2.3)
    lo, hi = bounds([lid])
    hinge = Vector((0, hi[1] - .02, lo[2] + .02))
    now = math.atan2(hi[1] - lo[1], hi[2] - lo[2])
    long = math.dist((lo[1], lo[2]), (hi[1], hi[2]))
    lid.data.transform(Matrix.Translation(hinge) @ Matrix.Rotation(-.10, 4, 'X') @ Matrix.Diagonal((1, 1, (2.5 - hinge.z) / long, 1)) @ Matrix.Rotation(-now, 4, 'X') @ Matrix.Translation(-hinge))
    clean_normals(lid, 40)
    if k < 2:
        shut = next(x for x in o if x.name.startswith(('defaultMaterial.001', 'DumpsterLid_Right')))
        o.remove(shut)
        bpy.data.objects.remove(shut)
        o.append(move(copy(lid), size=(-1, 1, 1)))
    # Rubbish: dropped with real physics onto a hidden floor inside, between hidden walls
    hide = [box('hide', (1.72, 1.3, .1), (0, 0, (1.02, 1.28, 1.02)[k]), edge=0), box('hide', (3, .1, 5), (0, -.84, 2.5), edge=0), box('hide', (3, .1, 5), (0, hinge.y - .02, 4.0), edge=0)]
    hide += [box('hide', (.1, 3, 5), (s * .99, 0, 2.5), edge=0) for s in (-1, 1)]
    blue, grey = (.03, .10, .22), (.30, .32, .32)
    B, C = (lambda n, x, y, z, turn, s=1.25: move(bag(n), (x, y, z), (0, 0, turn), (s, s, s * .92))), (lambda n, x, y, z, turn, s=1.15: move(carton(n, .95), (x, y, z), (3, 2, turn), s))
    if k == 0:
        p = [B(800, -.52, -.2, 1.15, 20, 1.3), B(800, .08, -.25, 1.2, 110), coloured(B(800, .60, -.15, 1.15, 200, 1.2), blue), C(400, -.25, -.1, 1.95, 30),
             B(800, .38, -.1, 2.0, 300, 1.2), B(700, -.1, -.05, 2.75, 60, 1.1)]
    elif k == 1:
        p = [C(400, -.48, -.2, 1.25, 80, 1.25), B(800, .10, -.25, 1.25, 60), B(800, .60, -.2, 1.25, 10, 1.2), coloured(B(800, -.38, -.1, 2.0, 200, 1.15), grey, .8),
             C(300, .30, -.1, 2.0, 25, 1.05), B(700, .05, -.05, 2.6, 130, 1.1)]
    else:
        p = [B(900, -.45, -.25, 1.15, 100, 1.35), C(400, .42, -.2, 1.75, 15, 1.2), coloured(B(900, -.40, -.05, 2.0, 250, 1.25), grey, .8), B(800, .40, -.1, 2.3, 160, 1.2),
             C(300, -.1, -.1, 2.8, 24, .85)]
    drop(p, [x for x in o if x.name.split('.')[0] not in ('wheel', 'hub', 'top', 'side')] + hide)
    for x in hide:
        bpy.data.objects.remove(x)
    lo, hi = bounds(p)
    if hi[2] > 2.6:     # press the pile down a little
        for x in p:
            x.data.transform(Matrix.Translation((0, 0, 1.1)) @ Matrix.Diagonal((1, 1, 1.49 / (hi[2] - 1.1), 1)) @ Matrix.Translation((0, 0, -1.1)))
    print('PILE', lo.round(2), hi.round(2), flush=True)
    dirty(o, .5, .4)
    a = make_atlas(o + p, f'bin{k}', 2048, .8)
    export(contact(a, 6 + k, 1.35, 1.15, reach=.6), f'bin{k}')


# ------------------------------------------------------------- VAN: run on my roof

VAN_L, VAN_W, VAN_H, SILL = 6.0, .95, 2.4, .34


def van_top(y):
    """Height of the roof, windscreen and bonnet at distance y from the back."""
    P = [(0, 2.4), (4.95, 2.4), (5.04, 2.385), (5.12, 2.33), (5.18, 2.24), (5.58, 1.36), (5.64, 1.27), (5.72, 1.22), (5.90, 1.12), (5.96, 1.05), (6.0, .92)]
    return float(np.interp(y, *zip(*P)))


def van_body():
    """The painted shell as a loft of rounded sections. UVs fit tools/paint_van.py."""
    ys = [0, .008, .025, .05] + [.45, 1.0, 1.6, 2.4, 3.2, 4.0, 4.6, 4.95, 5.04, 5.12, 5.18, 5.32, 5.45, 5.58, 5.64, 5.72, 5.82, 5.90, 5.96, 5.985, 6.0]
    arc = 6
    S, F = 340 / 2048, 487 / 2048
    rows = []
    for y in ys:
        back = max(0, .05 - y)
        inset = .05 - math.sqrt(max(0, .05 ** 2 - back ** 2))       # round edge at the back
        nose = max(0, y - 5.05) / .95
        w = VAN_W - inset - .13 * nose ** 2.6
        top = van_top(y) - inset
        r = .13 if y < 5.1 else .10
        low = SILL + inset * .5
        side = [(w - .035, low), (w - .008, low + .05), (w, low + .13), (w, max(low + .2, min(1.25, top - r - .05)))]
        lean = .018 * max(0, min(1, (top - 1.25) / 1.1))
        side.append((w - lean * .5, max(low + .25, min(1.8, top - r - .03))))
        c = (w - lean - r, top - r)
        curve = [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in [math.pi / 2 * i / arc for i in range(arc + 1)]]
        roof = [(c[0] * f, top) for f in (.5, 0)]
        rows.append(side + curve + roof)
    n = len(rows[0])
    edge = 5 + arc       # the end of the round corner
    v = []
    for y, row in zip(ys, rows):
        v += [(x, y, z) for x, z in row] + [(-x, y, z) for x, z in row[:-1][::-1]]
    m = 2 * n - 1
    # distance along the section, from the sill
    def along(row):
        d = [0]
        for a, b in zip(row, row[1:]):
            d.append(d[-1] + math.dist(a, b))
        return d
    ref = along(rows[5])
    f, uv, mats = [], [], []
    front_y = ys.index(5.04)
    down = [0]
    for i in range(front_y, len(ys) - 1):
        down.append(down[-1] + math.dist((ys[i], van_top(ys[i])), (ys[i + 1], van_top(ys[i + 1]))))
    for i in range(len(ys) - 1):
        for k in range(m - 1):
            quad = ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))
            f.append(tuple(a * m + b for a, b in quad))
            right = k < edge
            left = k >= m - 1 - edge
            for a, b in quad:
                x, y, z = v[a * m + b]
                if (right or left) and not (i >= front_y and (k >= 5 and k < m - 6)):
                    q = b if right else m - 1 - b
                    h = (z - SILL if q <= 4 else ref[4] + (ref[edge] - ref[4]) * (along(rows[a])[q] - along(rows[a])[4]) / (along(rows[a])[edge] - along(rows[a])[4]))
                    if i >= front_y - 1:
                        h = min(z - SILL, ref[edge])
                    uv.append((y * S, 1 - (728 * (1 - 0) - h * 340) / 2048) if right else (1 - y * S, 1 - (728 * 2 - h * 340) / 2048))
                elif i < front_y:
                    uv.append((y * S, 1 - (1456 + 296 - x * 340) / 2048))
                else:
                    uv.append((.75 + x * F, 1 - (.02 + down[a - front_y]) * 487 / 1024))
            mats.append(1 if i >= front_y and 5 <= k < m - 6 else 0)
    # the back: rings that shrink towards the middle, so that the metal can bend a little
    ring = list(range(m))
    f.append(tuple(ring))
    uv += [(.25 + v[j][0] * F, (v[j][2] - .30) * 487 / 1024) for j in ring]
    mats.append(1)
    # the nose and the floor
    last = (len(ys) - 1) * m
    ring = [last + j for j in range(m)][::-1]
    f.append(tuple(ring))
    uv += [(.75 + v[j][0] * F, 1 - (.02 + down[-1] + .92 - v[j][2]) * 487 / 1024) for j in ring]
    mats.append(1)
    under = [i * m for i in range(len(ys))] + [i * m + m - 1 for i in range(len(ys))][::-1]
    f.append(tuple(under))
    uv += [(.01, .652)] * len(under)
    mats.append(0)
    o = add('body', v, f, plain('prop_van_side').m, uv)
    o.data.materials.append(plain('prop_van_rear').m)
    for q, i in zip(o.data.polygons, mats):
        q.material_index = i
    o.data.uv_layers[0].name = 'atlas'
    fix_normals(o)
    # holes for the wheels
    dark = plain('well', (.02, .02, .02), .95).m
    for y in WHEELS:
        c = lathe('cut', [(0.0001, -2), (ARCH, -2), (ARCH, 2), (0.0001, 2)], 40, dark, at=(0, y, .36))
        c.data.uv_layers[0].name = 'atlas'
        for l in c.data.uv_layers[0].data:
            l.uv = (.012, .651)
        b = o.modifiers.new('b', 'BOOLEAN')
        b.object, b.operation, b.solver, b.material_mode = c, 'DIFFERENCE', 'EXACT', 'TRANSFER'
        only(o)
        bpy.ops.object.modifier_apply(modifier='b')
        bpy.data.objects.remove(c)
    o.data.set_sharp_from_angle(angle=math.radians(35))
    return o


WHEELS, ARCH, TYRE = (1.15, 4.98), .43, .345


def van_wheel(y, s):
    rubber = plain('rubber', (.028, .027, .026), .85)
    rubber.grime(.8, .5, (.16, .13, .10))
    steel = plain('rim', (.42, .43, .44), .42, .5)
    steel.rust(.7, .3).grime(.6, .35)
    r = TYRE
    t = lathe('tyre', [(.20, .02), (.215, .0), (.26, -.012), (.31, -.008), (r - .012, .012), (r, .035), (r, .185), (r - .02, .21), (.22, .21)], 30, rubber.m)
    rim = lathe('rim', [(.0001, .022), (.045, .022), (.05, .008), (.065, .008), (.07, .055), (.115, .062), (.15, .045), (.165, .055), (.182, .03), (.20, .012), (.207, .004), (.204, .03)], 30, steel.m)
    # five dark holes and five nuts
    p = [t, rim]
    hole, nut = plain('hole', (.008, .008, .008), .9).m, plain('nut', (.55, .55, .56), .35, .7).m
    for i in range(10):
        a = math.pi * i / 5
        if i % 2:
            p.append(lathe('nut', [(.0001, -.004), (.011, -.002), (.011, .012)], 6, nut, at=(0.0, .088 * math.cos(a), .088 * math.sin(a))))
            move(p[-1], (.058, 0, 0))
        else:
            p.append(lathe('hole', [(.0001, .0), (.017, .0)], 10, hole, at=(.044, .135 * math.cos(a), .135 * math.sin(a))))
    for o in p:         # built with its face towards -x
        move(o, size=(-s, 1, 1))
        move(o, (s * (VAN_W - .012), y, r))
    return p


def lamp(name, c, glow):
    m = plain(name, c, .12)
    m.p.inputs['Emission Color'].default_value = (*glow, 1)
    m.p.inputs['Emission Strength'].default_value = 1
    return m.m


def van_parts():
    black = plain('plastic', (.035, .035, .037), .55)
    black.grime(.7, .32, (.17, .145, .115)).corners(.5, .04)
    step = plain('step', (.05, .05, .052), .7)
    step.grime(.9, .5, (.20, .165, .125))
    steel = plain('steel', (.45, .45, .46), .4, .6)
    steel.rust(.8, .35)
    clear = plain('mirror', (.55, .57, .60), .05, 1.0).m
    red, dim = lamp('red', (.42, .012, .01), (.85, .035, .02)), lamp('orange', (.75, .22, .02), (.16, .045, .002))
    white = lamp('white', (.70, .68, .64), (.05, .045, .04))
    p = []
    # back bumper with a step
    p += [box('bumper', (1.80, .17, .17), (0, .035, .43), mat=black.m, edge=.03, segments=3), box('step', (.98, .10, .02), (0, -.01, .52), mat=step.m, edge=.006, segments=1)]
    for i in range(7):
        p.append(box('grip', (.90, .005, .006), (0, -.048 + i * .013, .532), mat=step.m, edge=0))
    for s in (-1, 1):
        # tail lamps: a tall housing with three lenses, wrapped around the corner
        p.append(box('house', (.115, .06, .56), (s * .868, .012, 1.20), (0, 0, -s * 12), black.m, .012, 2))
        for z, h, m in ((1.36, .20, red), (1.185, .12, dim), (1.03, .15, red)):
            p.append(box('lens', (.092, .03, h), (s * .866, -.022, z), (0, 0, -s * 12), m, .012, 3))
        p.append(box('back lamp', (.092, .03, .05), (s * .866, -.022, .945), (0, 0, -s * 12), white, .01, 2))
        # hinges
        for z in (.72, 1.40, 2.10):
            p += [tube('hinge', [(s * .790, -.012, z - .05), (s * .790, -.012, z + .05)], .014, 8, steel.m), box('leaf', (.10, .012, .06), (s * .735, -.002, z), mat=steel.m, edge=.004, segments=1)]
        # rubbing strips, wheel arch lips, mud flaps
        for a, b in ((.10, WHEELS[0] - ARCH - .02), (WHEELS[0] + ARCH + .02, WHEELS[1] - ARCH - .02)):
            p.append(box('strip', (.028, b - a, .10), (s * (VAN_W + .002), (a + b) / 2, .62), mat=black.m, edge=.012, segments=2))
        for y in WHEELS:
            pts = [(s * (VAN_W - .012), y + (ARCH + .012) * math.cos(t), .36 + (ARCH + .012) * math.sin(t)) for t in np.linspace(-.05, math.pi + .05, 25)]
            p.append(tube('lip', pts, .026, 6, black.m))
            p += van_wheel(y, s)
        p.append(box('flap', (.24, .012, .26), (s * .80, WHEELS[0] - ARCH - .01, .26), (4, 0, 0), black.m, .004, 1))
        # mirrors
        p += [tube('arm', [(s * .90, 5.20, 1.42), (s * .955, 5.215, 1.45), (s * .985, 5.22, 1.52)], .018, 6, black.m), box('mirror', (.15, .07, .30), (s * .895, 5.24, 1.66), (0, 0, s * 8), black.m, .03, 3),
              box('glass', (.125, .006, .27), (s * .892, 5.202, 1.66), (0, 0, s * 8), clear, .002, 1)]
    # handle, lock, plate lamps, high brake light, exhaust, front bumper, wipers
    p += [box('handle', (.045, .035, .20), (.055, -.018, 1.19), mat=black.m, edge=.012, segments=2), box('bar', (.34, .03, .035), (-.405, -.012, .905), mat=black.m, edge=.01, segments=2),
          box('high', (.34, .03, .035), (0, .012, 2.315), mat=red, edge=.01, segments=2), tube('exhaust', [(-.55, .30, .27), (-.55, .02, .27)], .03, 10, steel.m),
          box('front bumper', (1.70, .16, .24), (0, 5.96, .46), mat=black.m, edge=.05, segments=3)]
    for x in (-.35, .30):
        p.append(tube('wiper', [(x, 5.60, 1.35), (x + .36, 5.52, 1.53)], .008, 5, black.m))
    # axle and chassis, dark, to stop the light under the van
    p.append(box('chassis', (1.45, 5.5, .10), (0, 3.0, .31), mat=plain('under', (.02, .019, .018), .95).m, edge=0))
    return p


def van():
    body = van_body()
    parts = make_atlas(van_parts(), 'van_parts', 2048, .5, glow=True)
    g = ground()
    bpy.context.scene.world.light_settings.distance = 1.0
    for i, (name, size) in enumerate((('van_side', (2048, 2048)), ('van_rear', (2048, 1024)))):
        # a copy with only the faces of this sheet; the whole van gives the shade
        c = copy(body)
        bm = bmesh.new()
        bm.from_mesh(c.data)
        bmesh.ops.delete(bm, geom=[q for q in bm.faces if q.material_index != i], context='FACES')
        bm.to_mesh(c.data)
        bm.free()
        c.data.transform(Matrix.Identity(4))
        for q in c.data.polygons:
            q.material_index = 0
        while len(c.data.materials) > 1:
            c.data.materials.pop()
        hide = copy(body)
        bm = bmesh.new()
        bm.from_mesh(hide.data)
        bmesh.ops.delete(bm, geom=[q for q in bm.faces if q.material_index == i], context='FACES')
        bm.to_mesh(hide.data)
        bm.free()
        body.hide_render = True
        ao = bake(c, 'ao', (size[0] // 2, size[1] // 2), 96, 8)
        save(blur(ao, 1), f'{TMP}/{name}_ao.png')
        bpy.data.objects.remove(c)
        bpy.data.objects.remove(hide)
        body.hide_render = False
    bpy.data.objects.remove(g)
    # the wheel wells use a dark spot of the parts picture (the middle of the chassis, seen from below)
    under = max((q for q in parts.data.polygons if q.normal.z < -.9), key=lambda q: q.area)
    at = sum((parts.data.uv_layers['atlas'].data[i].uv for i in under.loop_indices), Vector((0, 0))) / len(under.loop_indices)
    w = body.data.materials.find('well')
    for q in body.data.polygons:
        if q.material_index == w:
            for i in q.loop_indices:
                body.data.uv_layers['atlas'].data[i].uv = at
    body.data.materials[w] = parts.data.materials[0]
    only(body, [body, parts])
    bpy.ops.object.join()
    body.name = body.data.name = 'van'
    export(contact(body, 9, 1.35, 3.45, 3.0, reach=.7), 'van')


# ------------------------------------------------------------- RAMP: run up here

PLANKS = (.060, .167, .280, .393, .504, .618, .731, .842, .951)      # where the boards are in weathered_planks


def ramp():
    """Seven old scaffold boards on a timber frame. The top edge is at y = 0, the foot at y = -4.5."""
    length, top = 4.5, 2.4
    run, slope = math.hypot(length, top), math.degrees(math.atan2(top, length))
    p = []
    old = textured('frame', 'weathered_planks', .5)
    old.tint((1.2, 1.08, .95), val=1.6, sat=.75).grime(.6, .5)
    n, wide = 7, 1.7 / 7
    for i in range(n):
        m = textured(f'board{i}', 'weathered_planks', 1.0, 1.0)
        v = random.uniform(.85, 1.2)
        m.tint((1.22 * v, 1.10 * v, .98 * v), val=2.1, sat=random.uniform(.5, .8))
        m.stencil(TMP + '/ramp_edge.png', 0, -length / 2, 1.7, length, (.86, .50, .03), .6, .9, True)
        m.stencil(TMP + '/ramp_arrows.png', 0, -length / 2, 1.7, length, (.90, .87, .78), .6, .95, True)
        m.grime(.35, .45, (.16, .13, .10))
        t = .04
        cut = random.uniform(0, .03) if i % 2 else 0
        b = box('board', (wide - .008, run - cut, t), mat=m.m, edge=.006, segments=1)
        # one board of the picture on each real board
        a, c = PLANKS[i], PLANKS[i + 1]
        off = random.random()
        l = b.data.uv_layers.active
        for q in b.data.polygons:
            for j in q.loop_indices:
                co = b.data.vertices[b.data.loops[j].vertex_index].co
                side = abs(q.normal.x) > .7
                u = .5 + co.x / wide * .94 if not side else .1 + (co.z / t + .5) * .15
                l.data[j].uv = (a + (c - a) * u, co.y / 2.0 + off)
        # a tiny difference between the boards; none stands higher than the van roof
        move(b, (-.85 + wide * (i + .5), -length / 2 - cut * .4, top / 2), (slope + random.uniform(-.06, .06), 0, 0))
        move(b, (0, 0, -t / 2 / math.cos(math.radians(slope)) - random.uniform(0, .006)))
        p.append(b)
    down = lambda y: top + y * top / length        # height of the surface at y (y is negative)
    # treads against slipping
    tread = plain('tread', (.20, .17, .13), .8)
    tread.stencil(TMP + '/ramp_edge.png', 0, -length / 2, 1.7, length, (.86, .50, .03), .6, .8, True).stencil(TMP + '/ramp_arrows.png', 0, -length / 2, 1.7, length, (.90, .87, .78), .6, .85, True)
    for i in range(10):
        y = -.28 - i * .435
        p.append(box('tread', (1.62, .035, .016), (random.uniform(-.01, .01), y, down(y) + .005), (slope, random.uniform(-.2, .2), random.uniform(-.5, .5)), tread.m, .004, 1))
    # long beams, posts and braces
    for s in (-1, 1):
        beam = box('beam', (.055, run - .5, .13), mat=old.m, edge=.006, segments=1, scale=1)
        p.append(move(beam, (s * .74, -length / 2 + .14, top / 2 - .055), (slope, 0, 0)))
        for y in (-.24, -1.75, -3.0):
            h = down(y) - .13
            p.append(box('post', (.085, .085, h), (s * .74, y, h / 2), mat=old.m, edge=.006, segments=1))
        a, b = Vector((s * .79, -.24, .25)), Vector((s * .79, -1.75, down(-1.75) - .25))
        d = b - a
        p.append(box('brace', (.03, d.length, .09), (a + b) / 2, (math.degrees(math.atan2(d.z, d.y)), 0, 0), old.m, .004, 1))
    for y, z in ((-.24, 1.95), (-.24, .45), (-1.75, .30), (-3.0, .25)):
        p.append(box('rail', (1.6, .035, .10), (0, y - .06, z), mat=old.m, edge=.004, segments=1))
    # steel lip at the foot
    lip = plain('lip', (.34, .33, .32), .45, .6)
    lip.rust(.75, .25)
    p.append(box('lip', (1.68, .30, .008), (0, -length + .16, down(-length + .16) + .009), (slope, 0, 0), lip.m, .002, 1))
    a = make_atlas(p, 'ramp', 2048, .6, .35, 128, margin=.003)
    lo, hi = bounds([a])
    print('RAMP', lo.round(3), hi.round(3), flush=True)
    export(contact(a, 10, 1.2, 2.75, -2.2, reach=.8), 'ramp')


# ------------------------------------------------------------- small things

def cucumber():
    o = load(f'{ART}/props/389e61e3fd1e4eacad0000f2e7c31f83.glb')[0]
    lo, hi = bounds([o])
    move(o, tuple(-(lo + hi) / 2))
    move(o, size=(.75 / (hi[0] - lo[0]),) * 3)
    # Slightly thicker in the middle, a real bow, then small bumps in the shape
    v = [x.co for x in o.data.vertices]
    ys = np.array([(c.x, c.y, c.z) for c in v])
    fit = [np.polyfit(ys[:, 0], ys[:, i], 3) for i in (1, 2)]
    for c in v:
        c.y -= np.polyval(fit[0], c.x)
        c.z -= np.polyval(fit[1], c.x)
    r = max((c.y ** 2 + c.z ** 2) ** .5 for c in v)
    for c in v:
        s = .08 / r * (.93 + .07 * (1 - (c.x / .375) ** 2))
        c.y, c.z = c.y * s, c.z * s
        c.y += .055 * (1 - (c.x / .375) ** 2) - .03
    lo, hi = bounds([o])
    move(o, (-(lo[0] + hi[0]) / 2, 0, -lo[2]))
    o.data.shade_smooth()
    L_ = o.data.uv_layers.active
    L_.name = 'atlas'
    bpy.context.scene.world.light_settings.distance = .25
    ao = bake_with_ground(o)
    save(ao, TMP + '/cucumber_ao.png')
    o.data.materials.clear()
    o.data.materials.append(plain('prop_cucumber').m)
    o.name = 'cucumber'
    export(contact(o, 11, .5, .22, reach=.18), 'cucumber')


def bake_with_ground(o, size=1024, samples=128):
    g = ground()
    g.data.materials[0].name = 'g'
    a = blur(bake(o, 'ao', (size, size), samples), 2)
    bpy.data.objects.remove(g)
    return a


def fish():
    o = load(f'{ART}/props/e4a92741c16448e38a0be59845ab369b.glb')[0]
    lo, hi = bounds([o])
    move(o, tuple(-(lo + hi) / 2))
    move(o, (0, 0, 0), (0, 0, -90), .5 / (hi[1] - lo[1]))
    lo, hi = bounds([o])
    move(o, (0, 0, 0), (0, 0, 0), (1, 1.12, 1.12))      # a little fatter: easier to read from far away
    o.data.shade_smooth()
    o.data.materials.clear()
    o.data.materials.append(plain('prop_fish').m)
    for l in o.data.uv_layers:
        l.name = 'atlas'
    o.name = 'fish'
    export(o, 'fish')


def shard():
    """A long splinter of window glass, 8 mm thick, with a broken bevel that catches the light."""
    p = [(-.17, -.10), (.10, -.13), (.19, -.05), (.05, .06), (-.03, .19), (-.09, .05)]
    v, f = [], []
    c = Vector((sum(a for a, _ in p) / len(p), sum(b for _, b in p) / len(p)))
    n = len(p)
    for y, s in ((-.006, .9), (.006, .9), (0, 1.0)):
        v += [(c.x + (a - c.x) * s, y, c.y + (b - c.y) * s) for a, b in p]
    faces, edge = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))], []
    for i in range(n):
        j = (i + 1) % n
        edge += [(i, 2 * n + i, 2 * n + j, j), (n + j, 2 * n + j, 2 * n + i, n + i)]
    o = add('shard', v, faces + edge, plain('prop_glass').m, smooth=False)
    o.data.materials.append(plain('prop_glass_edge').m)
    fix_normals(o)
    for q in o.data.polygons[2:]:
        q.material_index = 1
    cube_uv(o)
    export(o, 'shard')


for what in A[3:]:
    fresh()
    random.seed(what)
    print('BUILD', what, flush=True)
    if what[-1].isdigit():
        globals()[what[:-1]](int(what[-1]))
    elif what == 'sheet':
        contact_sheet()
    else:
        globals()[what]()
