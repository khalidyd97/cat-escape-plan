"""Makes the light game version of Shino from the VRoid sample character (CC0).
In:  art_source/shino/sendagaya_shino.vrm
Out: assets/models/shino.glb (4 surfaces instead of 65), assets/art/shino_{body,face,hair}.png
Run: python -I tools/build_shino.py     (needs numpy and pillow)"""
import io, json, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

b = open('art_source/shino/sendagaya_shino.vrm', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]
J = json.loads(b[20:20 + n]); B = b[28 + n:]
TYPES = {5126: 'f4', 5125: 'u4', 5123: 'u2', 5121: 'u1'}; WIDE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}

def acc(i):
    a = J['accessors'][i]; v = J['bufferViews'][a['bufferView']]; k = WIDE[a['type']]
    return np.frombuffer(B, TYPES[a['componentType']], a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)

lin = lambda x: np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)

def paint(m):
    """The picture of a material with its tint baked in."""
    p = J['materials'][m]['pbrMetallicRoughness']; im = J['images'][J['textures'][p['baseColorTexture']['index']]['source']]; v = J['bufferViews'][im['bufferView']]
    a = np.asarray(Image.open(io.BytesIO(B[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])).convert('RGBA'), np.float32) / 255
    a = np.concatenate([srgb(lin(a[..., :3]) * np.array(p.get('baseColorFactor', [1] * 4)[:3])), a[..., 3:]], -1)
    return Image.fromarray((a.clip(0, 1) * 255).round().astype('u1'), 'RGBA')

# material -> (sheet, place on it, skin?, always lit?)
SHEETS = {'body': (2048, 1536), 'face': (2048, 1024), 'hair': (2048, 1024)}
PLACE = {7: ('face', (0, 0, 1024, 1024), 1, 1), 5: ('lines', (1024, 0, 1024, 512), 0, 1), 2: ('lines', (1024, 512, 512, 128), 0, 1), 3: ('lines', (1536, 512, 512, 128), 0, 1),
         4: ('lines', (1024, 640, 512, 128), 0, 1), 6: ('lines', (1536, 640, 512, 256), 0, 1), 1: ('lines', (1024, 768, 256, 128), 0, 1), 0: ('lines', (1280, 768, 256, 256), 0, 1),
         9: ('body', (0, 0, 1024, 1024), 1, 0), 10: ('body', (1024, 0, 1024, 1024), 0, 0), 12: ('body', (0, 1024, 1024, 512), 0, 0), 13: ('body', (1024, 1024, 512, 512), 0, 0), 11: ('body', (1536, 1024, 512, 512), 0, 0),
         14: ('hair', (0, 0, 1024, 1024), 0, 0), 15: ('hair', (1024, 0, 640, 1024), 0, 0), 16: ('hair', (1664, 0, 384, 1024), 0, 0)}
KEEP = {'Fcl_EYE_Close': 'blink', 'Fcl_EYE_Joy': 'happy_eyes', 'Fcl_EYE_Angry': 'angry_eyes', 'Fcl_EYE_Surprised': 'wide_eyes', 'Fcl_BRW_Angry': 'angry_brows', 'Fcl_BRW_Joy': 'happy_brows',
        'Fcl_BRW_Surprised': 'high_brows', 'Fcl_MTH_Fun': 'smile', 'Fcl_MTH_Joy': 'laugh', 'Fcl_MTH_A': 'open', 'Fcl_MTH_Surprised': 'gasp'}

pics = {m: paint(m) for m in PLACE}
parts = {}                                            # surface -> lists
names = J['meshes'][0]['primitives'][0]['extras']['targetNames']; morphs = [(KEEP[x.split('_00_')[-1]], i) for i, x in enumerate(names) if x.split('_00_')[-1] in KEEP]
assert len(morphs) == len(KEEP), morphs
for me in J['meshes']:
    for q in me['primitives']:
        m = q['material']
        if m not in PLACE: continue
        sheet, (x, y, w, h), skin, flat = PLACE[m]; W, H = SHEETS['face' if sheet == 'lines' else sheet]; A = q['attributes']
        I = acc(q['indices']).reshape(-1, 3).astype(int); P, N, U, G, K = (acc(A[k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0'))
        a = np.asarray(pics[m])[..., 3]; hh, ww = a.shape
        # Triangles that are painted with nothing (skin hidden by clothes) are dropped.
        t = U[I]; mix = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [1, 1, .1], [1, .1, 1], [.1, 1, 1]], float); mix /= mix.sum(1, keepdims=True)
        s = np.einsum('sk,tkc->tsc', mix, t); I = I[(a[(s[..., 1] * hh).astype(int) % hh, (s[..., 0] * ww).astype(int) % ww] > 20).any(1)]
        if m == 9:                                    # dark tights under the skirt
            d = ImageDraw.Draw(mask := Image.new('L', (ww, hh), 0))
            for tri in I[(P[I][..., 1] < 1.03).any(1)]: d.polygon([tuple(c) for c in (U[tri] * (ww, hh)).tolist()], fill=255, outline=255, width=9)
            c = np.asarray(pics[m]).astype(np.float32); k = np.asarray(mask.filter(ImageFilter.MaxFilter(21)))[..., None] / 255.; grey = c[..., :3].mean(-1, keepdims=True)
            sock = grey < 90; dark = np.array([62, 58, 92]) * (.72 + .33 * grey / 215)
            c[..., :3] = np.where((k > 0) & ~sock, dark, np.where((k > 0) & sock, c[..., :3] * .9, c[..., :3])); c[..., 3] = np.maximum(c[..., 3], k[..., 0] * 255)
            pics[m] = Image.fromarray(c.round().clip(0, 255).astype('u1'), 'RGBA')
        used, I2 = np.unique(I, return_inverse=True); U = U[used].astype(np.float32).copy()
        if m == 15: U[:, 0] /= 1.25                   # this picture repeats: a quarter more of it is on the sheet
        U = np.stack([(x + U[:, 0] * w) / W, (y + U[:, 1] * h) / H], 1)
        p = parts.setdefault(sheet, {'P': [], 'N': [], 'U': [], 'C': [], 'G': [], 'K': [], 'I': [], 'M': [], 'n': 0})
        for k, v in (('P', P[used]), ('N', N[used]), ('U', U), ('G', G[used]), ('K', K[used]), ('C', np.tile(np.array([skin, flat, 0, 1], np.float32), (len(used), 1)))): p[k].append(v)
        p['I'].append(I2.reshape(-1) + p['n']); p['n'] += len(used)
        if 'targets' in q: p['M'].append([acc(q['targets'][i]['POSITION'])[used] for _, i in morphs])

for s, size in SHEETS.items():
    o = Image.new('RGBA', size)
    for m, (sheet, (x, y, w, h), *_) in PLACE.items():
        if {'lines': 'face'}.get(sheet, sheet) != s: continue
        im = pics[m]
        if m == 15: wide = Image.new('RGBA', (int(im.width * 1.25), im.height)); wide.paste(im, (0, 0)); wide.paste(im, (im.width, 0)); im = wide
        a = np.asarray(im).astype(np.float32); al = a[..., 3:] / 255
        if al.min() < .5:                             # colour runs on under the clear parts, so edges stay clean
            c = (a[..., :3] * al).reshape(-1, 3).sum(0) / al.sum(); near = a[..., :3] * al; wsum = al.copy()
            for r in (2, 4, 8, 16):
                near = near + sum(np.roll(near, q, (0, 1)) for q in ((r, 0), (-r, 0), (0, r), (0, -r))); wsum = wsum + sum(np.roll(wsum, q, (0, 1)) for q in ((r, 0), (-r, 0), (0, r), (0, -r)))
            a[..., :3] = np.where(al > .5, a[..., :3], np.where(wsum > .01, near / np.maximum(wsum, .01), c))
        rgb = Image.fromarray(a[..., :3].clip(0, 255).astype('u1')).resize((w, h), 1); alpha = Image.fromarray(a[..., 3].astype('u1')).resize((w, h), 1); rgb.putalpha(alpha); o.paste(rgb, (x, y))
    o.save(f'assets/art/shino_{s}.png', optimize=True)

# ---- write the model
out, views, accs = bytearray(), [], []
def put(a, kind, target=None, minmax=False):
    while len(out) % 4: out.append(0)
    v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': a.nbytes}
    if target: v['target'] = target
    out.extend(a.tobytes()); views.append(v)
    x = {'bufferView': len(views) - 1, 'componentType': {'f': 5126, 'u': 5125 if a.itemsize == 4 else 5123}[a.dtype.kind], 'count': len(a), 'type': kind}
    if minmax: x['min'], x['max'] = a.min(0).tolist(), a.max(0).tolist()
    accs.append(x); return len(accs) - 1

def surface(s, mat):
    p = parts[s]; c = lambda k, t: np.concatenate(p[k]).astype(t)
    r = {'attributes': {'POSITION': put(c('P', 'f4'), 'VEC3', 34962, True), 'NORMAL': put(c('N', 'f4'), 'VEC3', 34962), 'TEXCOORD_0': put(c('U', 'f4'), 'VEC2', 34962), 'COLOR_0': put(c('C', 'f4'), 'VEC4', 34962),
                        'JOINTS_0': put(c('G', 'u2'), 'VEC4', 34962), 'WEIGHTS_0': put(c('K', 'f4'), 'VEC4', 34962)}, 'indices': put(c('I', 'u4'), 'SCALAR', 34963), 'material': mat}
    if p['M']: r['targets'] = [{'POSITION': put(np.concatenate([m[i] for m in p['M']]).astype('f4'), 'VEC3', 34962, True)} for i in range(len(morphs))]
    print(s, 'triangles', sum(len(i) for i in p['I']) // 3, 'points', p['n']); return r

nodes = [{k: v for k, v in x.items() if k in ('name', 'translation', 'children')} for x in J['nodes']]
heads = [i for i in range(len(nodes)) if nodes[i]['name'].startswith('HairJoint')]; inside = {c for i in heads for c in nodes[i].get('children', [])}
for a, i in enumerate(x for x in heads if x not in inside):
    k = 0
    while True:
        nodes[i]['name'] = f'hair_{a}_{k}'; k += 1
        if not nodes[i].get('children'): break
        i = nodes[i]['children'][0]
old = {x['name']: x for x in J['nodes']}; skin = J['skins'][old['Body']['skin']]
assert all(s['joints'] == skin['joints'] for s in J['skins'])
root = next(i for i, x in enumerate(nodes) if x['name'] == 'Root')
nodes[0] = {'name': 'ShinoFace', 'mesh': 0, 'skin': 0}; nodes[1] = {'name': 'ShinoBody', 'mesh': 1, 'skin': 0}
for i in range(len(nodes)):
    if nodes[i]['name'] in ('Hairs', 'Hair001', 'secondary'): nodes[i] = {'name': 'spare_%d' % i}
g = {'asset': {'version': '2.0', 'generator': 'build_shino.py'}, 'scene': 0, 'scenes': [{'nodes': [0, 1, root]}], 'nodes': nodes,
     'materials': [{'name': 'shino_' + x} for x in ('face', 'lines', 'body', 'hair')],
     'meshes': [{'name': 'ShinoFace', 'primitives': [surface('face', 0), surface('lines', 1)], 'extras': {'targetNames': [x for x, _ in morphs]}, 'weights': [0] * len(morphs)}, {'name': 'ShinoBody', 'primitives': [surface('body', 2), surface('hair', 3)]}],
     'skins': [{'joints': skin['joints'], 'inverseBindMatrices': put(acc(skin['inverseBindMatrices']).astype('f4'), 'MAT4'), 'skeleton': root}]}
while len(out) % 4: out.append(0)
g.update(accessors=accs, bufferViews=views, buffers=[{'byteLength': len(out)}]); t = json.dumps(g, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
open('assets/models/shino.glb', 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(out)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(out), b'BIN\0') + out)
print('shino.glb', (28 + len(t) + len(out)) // 1024, 'KB')
