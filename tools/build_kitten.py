"""Biscuit as an anime kitten. The shape is made of soft balls and tubes that melt together (a distance field),
wrapped around the skeleton of assets/models/cat.glb. Colours and face are drawn in shaders/kitten.gdshader.
Out: assets/models/kitten.glb.   Run: python -I tools/build_kitten.py   (needs numpy)"""
import json, struct
import numpy as np

b = open('assets/models/cat.glb', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + n]); B = b[28 + n:]
N = J['nodes']; SK = J['skins'][0]; a = J['accessors'][SK['inverseBindMatrices']]; v = J['bufferViews'][a['bufferView']]
IBM = np.frombuffer(B, 'f4', a['count'] * 16, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, 4, 4).transpose(0, 2, 1)
names = [N[q]['name'] for q in SK['joints']]; G = {k: np.linalg.inv(m.astype(float)) for k, m in zip(names, IBM)}
C = np.array([0, .605, -.500])                        # middle of the head
for s, t in ((-1, 'L'), (1, 'R')):                    # the ears sit higher and wider on the new head
    G['ear_' + t][:3, 3] = C + (s * .112, .105, .015); G['eartip_' + t][:3, 3] = C + (s * .150, .205, .008)
P = {k: m[:3, 3] for k, m in G.items()}
V = np.array

def ball(p, c, r):
    q = p - c; r = V(r, float) * np.ones(3); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1); return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
def tube(p, a, b, ra, rb):
    d = b - a; t = np.clip((p - a) @ d / (d @ d), 0, 1); return np.linalg.norm(p - a - t[..., None] * d, axis=-1) - (ra + (rb - ra) * t)
def melt(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def carve(a, b, k):
    return -melt(-a, b, k)

# ---- body: [bone, distance function]
T = [P[f'tail{i}'] for i in range(1, 10)] + [V([0, .905, .708])]
TR = [.040, .036, .036, .038, .041, .044, .046, .046, .043, .034]
parts = [('pelvis', lambda p: ball(p, V([0, .445, .290]), (.124, .122, .135))), ('spine1', lambda p: tube(p, V([0, .455, .23]), V([0, .452, .10]), .117, .112)),
         ('spine2', lambda p: tube(p, V([0, .452, .10]), V([0, .448, -.013]), .112, .110)), ('spine3', lambda p: tube(p, V([0, .448, -.013]), V([0, .447, -.125]), .110, .112)),
         ('chest', lambda p: ball(p, V([0, .440, -.205]), (.116, .122, .130))), ('neck1', lambda p: tube(p, V([0, .455, -.27]), V([0, .50, -.36]), .092, .080)), ('neck2', lambda p: tube(p, V([0, .50, -.36]), V([0, .55, -.44]), .080, .080))]
for s, t in ((-1, 'L'), (1, 'R')):
    U, F, H, E = (P[k + t] for k in ('upperarm_', 'forearm_', 'hand_', 'fingers_')); A, K, O, Z = (P[k + t] for k in ('thigh_', 'shin_', 'foot_', 'toes_'))
    def limb(a, b, ra, rb): return lambda p: tube(p, a, b, ra, rb)
    parts += [('scapula_' + t, limb(P['chest'] * (0, 1, 0) + (s * .055, 0, -.23), U + (0, .01, .03), .070, .066)), ('upperarm_' + t, limb(U + (0, 0, .02), F, .064, .053)), ('forearm_' + t, limb(F, H, .053, .044)), ('hand_' + t, limb(H, E, .044, .040)),
              ('fingers_' + t, lambda p, c=E * (1, 0, 1) + (0, .034, -.006): ball(p, c, (.050, .035, .060))),
              ('thigh_' + t, limb(A + (s * .008, -.01, -.01), K + (0, .01, .02), .098, .068)), ('shin_' + t, limb(K + (0, 0, .01), O + (0, 0, -.012), .064, .044)), ('foot_' + t, limb(O + (0, 0, -.012), Z + (0, .012, .01), .043, .041)),
              ('toes_' + t, lambda p, c=Z * (1, 0, 1) + (0, .034, -.008): ball(p, c, (.052, .035, .064)))]
for i in range(9): parts.append((f'tail{i + 1}', lambda p, i=i: tube(p, T[i], T[i + 1], TR[i], TR[i + 1])))
MELT = lambda k: .022 if k.startswith('tail') else .030 if k.startswith(('hand', 'finger', 'toes', 'foot')) else .050
def body(p, each=False):
    D = [f(p) for _, f in parts]
    if each: return np.stack(D, -1)
    # legs melt within themselves and into the trunk, never into the other leg
    def group(test):
        d = None
        for (k, _), x in zip(parts, D):
            if test(k): d = x if d is None else melt(d, x, MELT(k))
        return d
    trunk = group(lambda k: k in ('pelvis', 'spine1', 'spine2', 'spine3', 'chest', 'neck1', 'neck2')); trunk = melt(trunk, group(lambda k: k.startswith('tail')), .05)
    legs = [melt(trunk, group(lambda k: k.endswith('_' + t) and k.split('_')[0] in L), .055) for t in 'LR' for L in (('scapula', 'upperarm', 'forearm', 'hand', 'fingers'), ('thigh', 'shin', 'foot', 'toes'))]
    return np.minimum.reduce(legs)

# ---- head, seen from its middle
def ear(q):
    """outside, hollow"""
    r = []
    for grow, push in ((0, 0), (-.021, -.034)):
        base, tip = V([.104, .074, .010]), V([.182, .270, .000]); ax = (tip - base) / np.linalg.norm(tip - base); wide = np.cross(ax, V([.25, 0, -1.])); wide /= np.linalg.norm(wide); deep = np.cross(ax, wide)
        p = q - base - V([0, 0, push]) - (ax * .012 if grow else 0); h = p @ ax; L = np.linalg.norm(tip - base) + (grow * 1.2 if grow else 0); u = np.clip(h / L, 0, 1)
        w = (.080 + grow) * (1 - u ** 1.35) ** .85 + .007; t = (.036 if not grow else .030) * (1 - u) + .008
        e = np.sqrt((p @ wide / w) ** 2 + (p @ deep / t) ** 2 + (np.maximum(h - L, 0) / .010) ** 2 + (np.minimum(h, 0) / .05) ** 2); r.append((e - 1) * np.minimum(w, t) * .9)
    return r
def head(p, parts_=False):
    q = p - C; m = q.copy(); m[..., 0] = np.abs(m[..., 0])
    d = ball(m, V([0, .008, .006]), (.196, .170, .176)); d = melt(d, ball(m, V([.086, -.046, -.040]), (.120, .088, .120)), .05); d = melt(d, ball(m, V([0, -.066, -.036]), (.140, .102, .126)), .05)
    d = melt(d, ball(m, V([.024, -.072, -.158]), (.040, .029, .030)), .030); d = melt(d, ball(m, V([0, -.100, -.128]), (.045, .030, .036)), .035)
    d = melt(d, ball(m, V([0, -.047, -.186]), (.016, .010, .010)), .010)
    for a_, b_, r in (((.160, -.030, -.020), (.252, -.052, .010), .040), ((.155, -.072, -.020), (.236, -.112, .008), .038), ((.135, -.105, -.015), (.186, -.156, .000), .034)): d = melt(d, tube(m, V(a_), V(b_), r, .008), .022)
    for a_, b_, r in (((-.012, .150, -.050), (.022, .232, -.092), .036), ((.012, .150, -.030), (-.050, .212, -.050), .032)): d = melt(d, tube(q, V(a_), V(b_), r, .010), .022)
    out, hole = ear(m); e = carve(out, hole, .008)
    if parts_: return d, e, hole
    return melt(d, e, .020)

# ---- from field to surface (surface nets)
def net(f, lo, hi, h):
    ax = [np.arange(l, u + h, h) for l, u in zip(lo, hi)]; g = np.stack(np.meshgrid(*ax, indexing='ij'), -1); F = np.concatenate([f(s.reshape(-1, 3)).reshape(s.shape[:-1]) for s in np.array_split(g, max(1, len(ax[0]) // 8))])
    S = F < 0; c = np.zeros([k - 1 for k in F.shape]); X = np.zeros(c.shape + (3,)); cube = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    at = lambda M, o: M[o[0]:M.shape[0] - 1 + o[0], o[1]:M.shape[1] - 1 + o[1], o[2]:M.shape[2] - 1 + o[2]]
    for o in cube:
        for k in range(3):
            if o[k]: continue
            q = list(o); q[k] = 1; x, y = at(F, o), at(F, q); on = (x < 0) != (y < 0); t = np.where(on, x / np.where(on, x - y, 1), 0); e = np.array(o, float) * np.ones(c.shape + (3,)); e[..., k] = t; X += e * on[..., None]; c += on
    live = c > 0; idx = -np.ones(c.shape, int); idx[live] = np.arange(live.sum()); pts = np.array(lo) + (np.stack(np.nonzero(live), -1) + X[live] / c[live][:, None]) * h; tri = []
    for k in range(3):
        u, w = (k + 1) % 3, (k + 2) % 3; s0 = [slice(1, -1)] * 3; s0[k] = slice(0, -1); s1 = list(s0); s1[k] = slice(1, None); A, Bb = S[tuple(s0)], S[tuple(s1)]; I = np.stack(np.nonzero(A != Bb), -1); I[:, [u, w]] += 1; flip = A[A != Bb]
        def q(du, dw): i = I.copy(); i[:, u] -= du; i[:, w] -= dw; return idx[i[:, 0], i[:, 1], i[:, 2]]
        Q = np.stack([q(1, 1), q(0, 1), q(0, 0), q(1, 0)], 1); Q[~flip] = Q[~flip][:, ::-1]; tri += [Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]
    e = 1e-3
    def grad(p): return np.stack([f(p + d) - f(p - d) for d in np.eye(3) * e], -1) / (2 * e)
    for _ in range(4): g_ = grad(pts); L = np.maximum(np.linalg.norm(g_, axis=-1, keepdims=True), .3); pts = pts - np.clip(f(pts)[:, None] * g_ / (L * L), -h * .5, h * .5)
    nor = grad(pts); nor /= np.maximum(np.linalg.norm(nor, axis=-1, keepdims=True), 1e-6); return pts, nor, np.concatenate(tri)

def top4(W):
    o = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, o, 1); return o, w / w.sum(1, keepdims=True)
J_ = {k: i for i, k in enumerate(names)}
# colours: r = inside of the ear (0.5 = its border), g = way along the tail, b = 1 for the head
P1, N1, I1 = net(body, (-.21, -.02, -.52), (.21, .97, .79), .0145)
D = body(P1, True); D = D - D.min(1, keepdims=True); W = np.zeros((len(P1), len(names)))
for (k, _), w in zip(parts, np.exp(-D / .020).T): W[:, J_[k]] += w
for x, y in (('L', 'R'), ('R', 'L')):                  # a leg never pulls at the other side
    s = P1[:, 0] > 0 if x == 'L' else P1[:, 0] < 0
    for k in names:
        if k.endswith('_' + x): W[s, J_[k]] *= np.exp(-np.abs(P1[s, 0]) / .01)
G1, K1 = top4(W); way = np.zeros(len(P1)); best = np.full(len(P1), 9.)
for i in range(9):
    d = T[i + 1] - T[i]; t = np.clip((P1 - T[i]) @ d / (d @ d), 0, 1); x = np.linalg.norm(P1 - T[i] - t[:, None] * d, axis=1) - TR[i]; m = (x < best) & (x < .02); best[m] = x[m]; way[m] = (i + t[m]) / 9
C1 = np.stack([np.zeros(len(P1)), way, np.zeros(len(P1)), np.ones(len(P1))], 1)
P2, N2, I2 = net(head, C + V([-.29, -.20, -.24]), C + V([.29, .32, .22]), .0112)
d, e, hole = head(P2, True)
# the face is shaded like a ball, so the small muzzle throws no dirty shadows
q = (P2 - C) / V([.21, .17, .19]); r_ = q / V([.21, .17, .19]); r_ /= np.linalg.norm(r_, axis=1, keepdims=True); k = .85 * np.clip((-(P2[:, 2] - C[2]) - .02) / .06, 0, 1) * (e > d + .006); N2 = N2 * (1 - k[:, None]) + r_ * k[:, None]; N2 /= np.linalg.norm(N2, axis=1, keepdims=True)
W = np.zeros((len(P2), len(names))); on = 1 / (1 + np.exp(-(d - e) / .010)) * (P2[:, 1] > C[1] + .06); up = np.clip((P2[:, 1] - C[1] - .15) / .09, 0, 1)
for s, t in ((-1, 'L'), (1, 'R')): m = np.sign(P2[:, 0]) == s; W[m, J_['ear_' + t]] = (on * (1 - up))[m]; W[m, J_['eartip_' + t]] = (on * up)[m]
W[:, J_['head']] = 1 - W.sum(1) + 1e-6; G2, K2 = top4(W)
C2 = np.stack([np.clip(.5 + (.0035 - hole) * 40 * (e < d + .004) - 1. * (e >= d + .004), 0, 1), np.zeros(len(P2)), np.ones(len(P2)), np.ones(len(P2))], 1)

out, views, accs = bytearray(), [], []
def put(x, kind, target=None, mm=False):
    while len(out) % 4: out.append(0)
    w = {'buffer': 0, 'byteOffset': len(out), 'byteLength': x.nbytes}
    if target: w['target'] = target
    out.extend(x.tobytes()); views.append(w); c = {'bufferView': len(views) - 1, 'componentType': {'f': 5126, 'u': 5125 if x.itemsize == 4 else 5123}[x.dtype.kind], 'count': len(x), 'type': kind}
    if mm: c['min'], c['max'] = x.min(0).tolist(), x.max(0).tolist()
    accs.append(c); return len(accs) - 1
def prim(p, nn, i, c, g, k, mid):
    q = p - mid; f = lambda x: np.ascontiguousarray(x, '<f4'); print('triangles', len(i), 'points', len(p))
    return {'attributes': {'POSITION': put(f(p), 'VEC3', 34962, True), 'NORMAL': put(f(nn), 'VEC3', 34962), 'TEXCOORD_0': put(f(q[:, :2] + .5), 'VEC2', 34962), 'TEXCOORD_1': put(f(np.stack([q[:, 2] + .5, q[:, 2] * 0], 1)), 'VEC2', 34962), 'COLOR_0': put(f(c), 'VEC4', 34962),
                           'JOINTS_0': put(np.ascontiguousarray(g, '<u2'), 'VEC4', 34962), 'WEIGHTS_0': put(f(k), 'VEC4', 34962)}, 'indices': put(np.ascontiguousarray(i.ravel(), '<u4'), 'SCALAR', 34963), 'material': 0}
nodes = []; parent = {c: i for i, x in enumerate(N) for c in x.get('children', [])}
for i, x in enumerate(N): nodes.append({k: w for k, w in x.items() if k in ('name', 'translation', 'rotation', 'scale', 'children')})
for q, k in zip(SK['joints'], names):
    if k.startswith('ear'): nodes[q]['translation'] = (np.linalg.inv(G[N[parent[q]]['name']]) @ np.append(P[k], 1))[:3].tolist()
gone = {i for i, x in enumerate(N) if 'mesh' in x}; new = len(nodes)
for x in nodes:
    if 'children' in x: x['children'] = [c for c in x['children'] if c not in gone] or None
    if x.get('children', 1) is None: del x['children']
for i in gone: nodes[i] = {'name': f'spare{i}'}
nodes.append({'name': 'Body', 'mesh': 0, 'skin': 0}); rig = [i for i, x in enumerate(N) if x['name'] == 'CatRig'][0]
g = {'asset': {'version': '2.0', 'generator': 'build_kitten.py'}, 'scene': 0, 'scenes': [{'nodes': [rig, new]}], 'nodes': nodes, 'materials': [{'name': 'kitten'}],
     'meshes': [{'name': 'Body', 'primitives': [prim(np.concatenate([P1, P2]), np.concatenate([N1, N2]), np.concatenate([I1, I2 + len(P1)]), np.concatenate([C1, C2]), np.concatenate([G1, G2]), np.concatenate([K1, K2]), np.concatenate([np.zeros_like(P1), np.zeros_like(P2) + C]))]}],
     'skins': [{'joints': SK['joints'], 'inverseBindMatrices': put(np.ascontiguousarray(np.stack([np.linalg.inv(G[k]).T for k in names]), '<f4').reshape(-1, 16), 'MAT4')}]}
while len(out) % 4: out.append(0)
g.update(accessors=accs, bufferViews=views, buffers=[{'byteLength': len(out)}]); t = json.dumps(g, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
open('assets/models/kitten.glb', 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(out)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(out), b'BIN\0') + out)
print('kitten.glb', (28 + len(t) + len(out)) // 1024, 'KB')
