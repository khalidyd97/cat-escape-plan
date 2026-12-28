"""Paints the coat of Biscuit: an orange tabby with a cream muzzle, bib, belly and socks.

python tools/paint_cat.py <work folder that build_cat.py filled> <assets/cat> [size]

Every texel knows its place on the cat (position, normal, bones), so stripes run over the seams of the UV map.
The hairs are noise that was smeared along the direction in which the fur lies.
Writes cat_iris_a.jpg, cat_a.jpg (colour), cat_n.jpg (normal) and cat_orm.jpg: red = shade, green = roughness, blue = length of the fur.
"""
import os, sys
import cv2
import numpy as np

WORK, OUT = sys.argv[1:3]
SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
rng = np.random.default_rng(3)
d = np.load(os.path.join(WORK, 'cat_mesh.npz'))
P, N, F, UV, W = d['P'], d['N'], d['F'], d['UV'], d['W']
names = list(d['names'])
EYES, EYE_R = d['eyes'], float(d['eye_r'])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def mix(a, b, t):
    t = np.asarray(t)[..., None]
    return a * (1 - t) + b * t


def srgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255




def w_of(*keys):
    return sum(W[:, i] for i, n in enumerate(names) if n.startswith(keys))


fl = d['flow']                                       # which way the hairs lie
head = np.clip(w_of('head', 'lid', 'ear', 'jaw'), 0, 1)

# ---------------------------------------------------------------- mesh data for every texel

pos = np.zeros((SIZE, SIZE, 3), np.float32)
nor = np.zeros_like(pos)
flow = np.zeros((SIZE, SIZE, 2), np.float32)
tri_of = np.full((SIZE, SIZE), -1, np.int32)
extra = np.stack([
    np.clip(w_of('tail'), 0, 1), np.clip(w_of('forearm', 'hand', 'fingers') + 0.6 * w_of('upperarm'), 0, 1),
    np.clip(w_of('shin', 'foot', 'toes') + 0.75 * w_of('thigh'), 0, 1), head, np.clip(w_of('neck'), 0, 1)], 1).astype(np.float32)
ext = np.zeros((SIZE, SIZE, extra.shape[1]), np.float32)
px = UV * SIZE
px[..., 1] = SIZE - px[..., 1]
ys, xs = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32) + 0.5
for t in range(len(F)):
    a, b, c = px[t]
    x0, y0 = np.floor(px[t].min(0) - 1).astype(int)
    x1, y1 = np.ceil(px[t].max(0) + 1).astype(int)
    x0, y0 = max(x0, 0), max(y0, 0)
    gx, gy = xs[y0:y1, x0:x1], ys[y0:y1, x0:x1]
    det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(det) < 1e-9 or gx.size == 0:
        continue
    w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / det
    w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / det
    w2 = 1 - w0 - w1
    m = (w0 > -1e-3) & (w1 > -1e-3) & (w2 > -1e-3)
    if not m.any():
        continue
    bc = np.stack([w0[m], w1[m], w2[m]], 1)
    v = F[t]
    pos[y0:y1, x0:x1][m] = bc @ P[v]
    nor[y0:y1, x0:x1][m] = bc @ N[v]
    ext[y0:y1, x0:x1][m] = bc @ extra[v]
    tri_of[y0:y1, x0:x1][m] = t
    # The same direction on the picture: solve  direction = ex * dP/dx + ey * dP/dy
    e1, e2 = P[v[1]] - P[v[0]], P[v[2]] - P[v[0]]
    M = np.array([[b[0] - a[0], b[1] - a[1]], [c[0] - a[0], c[1] - a[1]]])
    J = np.linalg.pinv(M) @ np.stack([e1, e2])
    q = np.linalg.pinv(J.T) @ (bc @ fl[v]).T
    flow[y0:y1, x0:x1][m] = q.T
inside = tri_of >= 0


def grow(img, mask, steps=20):
    """Fills the empty space around the islands, so that small copies of the texture have no dark seams."""
    img = img.copy().astype(np.float32)
    mask = mask.copy()
    k = np.ones((3, 3), np.float32)
    for _ in range(steps):
        n = cv2.filter2D(mask.astype(np.float32), -1, k, borderType=cv2.BORDER_CONSTANT)
        s = cv2.filter2D(img * (mask[..., None] if img.ndim == 3 else mask), -1, k, borderType=cv2.BORDER_CONSTANT)
        new = ~mask & (n > 0)
        img[new] = s[new] / (n[new][:, None] if img.ndim == 3 else n[new])
        mask |= new
    return img


speed = np.linalg.norm(flow, axis=2, keepdims=True)
flow = grow(np.where(speed > 0, flow / np.maximum(speed, 1e-6), 0), inside)
flow = cv2.GaussianBlur(flow, (0, 0), SIZE / 512)
flow = unit(flow)


def hairs(cell, length, seed):
    """Noise smeared along the fur: 0..1, average 0.5. cell = width of a hair in texels."""
    r = np.random.default_rng(seed)
    n = r.random((SIZE, SIZE)).astype(np.float32)
    if cell > 1:
        n = cv2.GaussianBlur(n, (0, 0), cell * 0.6)
    # A slow change of direction makes the coat less combed.
    b = cv2.resize(cv2.GaussianBlur(r.standard_normal((SIZE // 8, SIZE // 8)).astype(np.float32), (0, 0), 3), (SIZE, SIZE), interpolation=cv2.INTER_CUBIC)
    b = b / b.std() * 0.28
    f = np.stack([flow[..., 0] * np.cos(b) - flow[..., 1] * np.sin(b), flow[..., 0] * np.sin(b) + flow[..., 1] * np.cos(b)], 2)
    total = n.copy()
    count = 1.0
    for sign in (-1, 1):
        x, y = xs - 0.5, ys - 0.5
        for i in range(length):
            fx = cv2.remap(f[..., 0], x, y, cv2.INTER_NEAREST)
            fy = cv2.remap(f[..., 1], x, y, cv2.INTER_NEAREST)
            x = x + fx * sign * max(1.0, cell * 0.7)
            y = y + fy * sign * max(1.0, cell * 0.7)
            k = 1 - i / length if sign > 0 else 1 - (i / length) ** 2   # hairs end thin and begin blunt
            total += cv2.remap(n, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) * k
            count += k
    total /= count
    s = total[inside].std()
    return np.clip(0.5 + (total - total[inside].mean()) / s * 0.2, 0, 1)


u = SIZE / 2048
fine = hairs(1.0, int(9 * u) + 2, 11)
mid = hairs(2.6 * u, 11, 12)
clump = hairs(7.0 * u, 10, 13)

# ---------------------------------------------------------------- everything below works on a flat list of texels

p, n = pos[inside].astype(np.float64), unit(nor[inside]).astype(np.float64)
tail_w, arm_w, hind_w, head_w, neck_w = ext[inside].T
h1, h2, h3 = fine[inside], mid[inside], clump[inside]
ragged = (h1 - 0.5) * 0.5 + (h2 - 0.5) * 1.0 + (h3 - 0.5) * 0.8      # moves every colour border to and fro
x, y, z = p.T
ax = np.abs(x)


def noise(q, seed):
    """Smooth 3D noise, about -1..1."""
    r = np.random.default_rng(seed).random((32, 32, 32)).astype(np.float32) * 2 - 1
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                k = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
                out = out + k * r[(i[:, 0] + a) % 32, (i[:, 1] + b) % 32, (i[:, 2] + c) % 32]
    return out


def noise2(scale, seed, squash=(1, 1, 1)):
    q = p * scale * np.array(squash) + 100
    return noise(q, seed) * 0.65 + noise(q * 2.1 + 7, seed + 50) * 0.35


big = noise2(4.5, 1)
wob = noise2(9.0, 2)
small = noise2(22.0, 3)

# --- torso: narrow stripes from the back down the sides
back_z = np.interp(y, [-0.75, -0.6, -0.3, 0.0, 0.3, 0.5, 0.6], [0.24, 0.15, 0.13, 0.155, 0.205, 0.19, 0.22])
belly_z = np.interp(y, [-0.75, -0.6, -0.3, 0.0, 0.3, 0.5], [-0.12, -0.27, -0.265, -0.275, -0.28, -0.20])
h = np.clip((z - belly_z) / (back_z - belly_z), 0, 1)       # 1 on the spine, 0 under the belly
bend = 0.10 * (1 - h) ** 1.5 + 0.06 * np.sin(h * 3.0) - 0.05 * smooth(0.1, 0.45, y) * (1 - h)
ph = (y - bend) / 0.092 + 0.42 * wob + 0.16 * small + 0.9 * big * 0.35
wave = 0.5 + 0.5 * np.cos(2 * np.pi * ph)
width = 0.40 + 0.16 * noise2(7.0, 5) + 0.12 * smooth(0.2, 0.7, h)
gaps = smooth(-0.75, -0.25, noise2(8.0, 6, (1, 1, 1.3)))
torso = smooth(1 - width - 0.13, 1 - width + 0.17, wave + ragged * 0.35) * gaps * smooth(0.10, 0.38, h + 0.1 * wob)
# A thinner line between two wide ones, in places.
wave2 = 0.5 + 0.5 * np.cos(2 * np.pi * (ph + 0.5))
torso = np.maximum(torso, 0.55 * smooth(0.90, 1.0, wave2 + ragged * 0.12) * smooth(-0.1, 0.3, noise2(6.0, 8)) * smooth(0.25, 0.5, h))
# The spine: one dark line, with a broken one on each side.
top = smooth(0.55, 0.85, n[:, 2]) * (y > -0.70) * (y < 0.60)
line = smooth(0.030, 0.010, ax + ragged * 0.012 + 0.006 * small)
side = smooth(0.014, 0.004, np.abs(ax - 0.052 - 0.008 * wob) + ragged * 0.008) * smooth(-0.3, 0.2, small + 0.3)
torso = np.maximum(torso, np.maximum(line, 0.75 * side) * top)

# --- legs: rings
arm_ph = (z - 0.05 * (y + 0.44)) / 0.078 + 0.22 * wob + 0.12 * small
rings = smooth(0.52, 0.86, 0.5 + 0.5 * np.cos(2 * np.pi * arm_ph) + ragged * 0.4 - 0.18 * noise2(9.0, 9))
hind_ph = (z + 0.55 * (y - 0.35)) / 0.092 + 0.30 * wob + 0.14 * small
hrings = smooth(0.50, 0.84, 0.5 + 0.5 * np.cos(2 * np.pi * hind_ph) + ragged * 0.4 - 0.18 * noise2(9.0, 10))
inner = smooth(0.2, -0.5, n[:, 0] * np.sign(x))              # weak on the inner side
rings *= 0.9 - 0.6 * inner
hrings *= 0.95 - 0.7 * inner

# --- tail: rings, closer together at the end, and a dark tip
line_pts = np.array([(0.50, 0.110), (0.575, 0.150), (0.645, 0.222), (0.71, 0.296), (0.768, 0.372), (0.822, 0.448), (0.872, 0.520), (0.918, 0.584), (0.958, 0.637), (0.993, 0.680)])
seg = np.linalg.norm(np.diff(line_pts, axis=0), axis=1)
acc = np.concatenate([[0], np.cumsum(seg)])
best = np.full(len(p), 9.0)
along = np.zeros(len(p))
for i in range(9):
    a, b = line_pts[i], line_pts[i + 1]
    t = np.clip(((y - a[0]) * (b - a)[0] + (z - a[1]) * (b - a)[1]) / seg[i] ** 2, 0, 1)
    q = np.hypot(y - a[0] - t * (b - a)[0], z - a[1] - t * (b - a)[1])
    m = q < best
    best[m] = q[m]
    along[m] = acc[i] + t[m] * seg[i]
trings = smooth(0.42, 0.74, 0.5 + 0.5 * np.cos(2 * np.pi * (along / 0.082 + 0.10 * wob + 0.08 * small)) + ragged * 0.4)
trings = np.maximum(trings, smooth(acc[-1] - 0.085, acc[-1] - 0.045, along + ragged * 0.03))

stripe = torso * (1 - np.clip(arm_w + hind_w + tail_w, 0, 1))
stripe += rings * arm_w + hrings * hind_w + trings * tail_w

# --- head: lines drawn by hand. sx = sideways, st = angle from the nose over the forehead to the neck.
hc = np.array([0, -0.80, 0.10])
st = np.degrees(np.arctan2(z - hc[2], -(y - hc[1])))
lon = np.degrees(np.arctan2(ax, -(y - hc[1])))
lat = np.degrees(np.arctan2(z - hc[2], np.hypot(x, y - hc[1])))


def stroke(u_, v_, pts, w, aspect=1.0):
    """How dark a painted line is. pts: list of (u, v), w: half width at each point."""
    pts = np.array(pts, float)
    out = np.zeros(len(u_))
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        dx, dy = (b - a) * (1, aspect)
        L = dx * dx + dy * dy
        ux, uy = u_ - a[0], (v_ - a[1]) * aspect
        t = np.clip((ux * dx + uy * dy) / L, 0, 1)
        dist = np.hypot(ux - t * dx, uy - t * dy)
        ww = w[i] + (w[i + 1] - w[i]) * t
        out = np.maximum(out, smooth(1.35, 0.55, dist / (ww * 1.75) + ragged * 0.6 + 0.25 * small))
    return out


K = 0.0021      # one degree over the forehead is about this long
hs = np.zeros(len(p))
front = (n[:, 2] > -0.2)
for q in (
    ([(0.052, 38), (0.046, 58), (0.034, 70)], [0.006, 0.008, 0.007]),          # the M
    ([(0.034, 70), (0.017, 54), (0.007, 46)], [0.007, 0.006, 0.004]),
    ([(0.034, 70), (0.030, 95), (0.034, 130), (0.040, 165)], [0.006, 0.007, 0.009, 0.010]),
    ([(0.009, 62), (0.010, 90), (0.012, 130), (0.012, 175)], [0.004, 0.006, 0.007, 0.007]),
    ([(0.062, 58), (0.058, 80), (0.064, 105), (0.072, 150)], [0.005, 0.007, 0.007, 0.009]),
):
    hs = np.maximum(hs, stroke(ax, st, q[0], q[1], K) * front)
for q in (
    ([(47, 9), (66, 3), (88, -6), (112, -22)], [2.0, 3.2, 4.0, 4.0]),          # from the eye over the cheek
    ([(50, -14), (68, -19), (90, -30), (110, -44)], [1.6, 3.0, 3.6, 3.6]),
    ([(80, 20), (100, 10), (124, -4)], [2.2, 3.2, 3.8]),
    ([(74, -40), (95, -52), (115, -62)], [1.8, 2.8, 2.8]),
):
    hs = np.maximum(hs, stroke(lon, lat, q[0], q[1]) * 0.95)
ears = smooth(0.225, 0.26, z) * (y < -0.6)
hs *= 1 - 0.7 * ears
headness = smooth(0.35, 0.9, head_w) * (y < -0.64)
stripe = stripe * (1 - headness) + np.maximum(hs, 0) * headness

# --- where the coat is cream
throat = smooth(0.36, 0.20, h + 0.10 * wob + ragged * 0.10)
cream = throat * smooth(0.115, 0.085, ax + 0.02 * wob + ragged * 0.02 - 0.03 * smooth(-0.35, -0.55, y)) * (n[:, 2] < 0.35)
bib = smooth(0.100, 0.072, ax + ragged * 0.03 + 0.02 * wob) * smooth(-0.40, -0.47, y) * smooth(-0.02, -0.10, z - 0.10 * smooth(-0.62, -0.75, y)) * smooth(0.45, 0.1, n[:, 2])
cream = np.maximum(cream * (1 - 0.0 * arm_w), bib)
socks_f = smooth(-0.575, -0.600, z + 0.02 * wob + ragged * 0.022) * (y < -0.2)
socks_h = smooth(-0.560, -0.590, z + 0.35 * np.clip(y - 0.42, 0, 1) + 0.02 * wob + ragged * 0.025) * (y > 0.1)
cream = np.maximum(cream, np.maximum(socks_f, socks_h))
# Muzzle: whisker pads, chin, and up beside the nose.
mz = np.hypot((ax - 0.028) / 0.050, (z - 0.018) / 0.046)
muzzle = smooth(1.12, 0.78, mz + ragged * 0.22 + 0.10 * small) * smooth(-0.885, -0.925, y)
chin = smooth(0.012, -0.012, z + ragged * 0.012) * smooth(-0.66, -0.74, y) * smooth(0.13, 0.09, ax + ragged * 0.02)
blaze = smooth(0.013, 0.007, ax + ragged * 0.006) * smooth(0.10, 0.07, z) * 0.6 * (y < -0.92)
cream = np.maximum(cream, np.maximum(np.maximum(muzzle, chin), blaze) * headness)
inner_legs = 0.75 * inner * smooth(0.25, 0.7, np.maximum(arm_w, hind_w)) * smooth(-0.1, -0.2, z)
cream = np.maximum(cream, inner_legs * (0.75 + 0.5 * (h3 - 0.5)))

# --- pale "glasses" around the eyes, dark skin on the eye rim
er = np.min([np.linalg.norm(p - e, axis=1) for e in EYES], 0) / EYE_R
over = np.min([np.abs(np.arctan2(z - e[2], np.abs(x) - abs(e[0])) - 1.2) for e in EYES[:1]], 0)
halo = smooth(1.95, 1.35, er + ragged * 0.25) * headness * (0.45 + 0.45 * smooth(1.3, 0.3, over) + 0.3 * smooth(0.01, -0.03, z - EYES[0][2]))
rim = smooth(1.24, 1.13, er + ragged * 0.03) * headness

# ---------------------------------------------------------------- colours

ginger, pale, rust, deep = srgb('cd8140'), srgb('e3ab70'), srgb('9e4d1c'), srgb('743513')
white, warm = srgb('f3e9da'), srgb('e3c8a4')
flank = np.clip(0.55 * smooth(0.75, 0.15, h) + 0.25 * big + 0.12 * wob + 0.12, 0, 1) * (1 - 0.5 * tail_w)
c = mix(np.broadcast_to(ginger, (len(p), 3)), pale, flank)
# Agouti: each hair of the ground coat is banded, so light and dark strands lie side by side.
tick = np.clip((h1 - 0.5) * 1.1 + (h2 - 0.5) * 0.9 + (h3 - 0.5) * 0.45, -1, 1)
c = mix(c, rust, np.clip(-tick, 0, 1) * 0.55)
c = mix(c, srgb('f4cf9d'), np.clip(tick, 0, 1) * 0.50)
backs = smooth(0.80, 1.0, h) * (1 - headness) * (1 - np.clip(arm_w + hind_w, 0, 1))
c = mix(c, rust, 0.20 * backs)
s = mix(np.broadcast_to(rust, (len(p), 3)), deep, np.clip(0.35 + 0.5 * (h2 - 0.5) + 0.35 * big + 0.25 * line * top, 0, 1))
s = mix(s, ginger, np.clip(tick, 0, 1) * 0.55)
c = mix(c, s, np.clip(stripe, 0, 1) * 0.93)
c = mix(c, warm, halo * 0.75)
w_ = mix(np.broadcast_to(white, (len(p), 3)), warm, np.clip(0.18 - tick * 0.55 + 0.2 * big, 0, 1))
c = mix(c, w_, np.clip(cream, 0, 1))
fur = np.ones(len(p))

# Skin
pink = srgb('cf8478')
nw = np.interp(z, [0.036, 0.042, 0.052, 0.061, 0.068], [0.002, 0.006, 0.0135, 0.0185, 0.0165])       # a rounded triangle
nose_pad = smooth(0.0022, -0.0004, ax - nw) * smooth(-0.975, -0.985, y) * smooth(0.0705, 0.067, z + 0.15 * ax) * smooth(0.036, 0.039, z)
nostril = smooth(0.0036, 0.0012, np.hypot((ax - 0.0125) * 0.55, z - 0.0515 - 0.25 * (ax - 0.0125))) * nose_pad
nose_edge = smooth(0.0045, 0.0, np.abs(ax - nw)) * (z > 0.038) * (z < 0.072) * (y < -0.965)
lip = smooth(0.0035, 0.0015, ax) * smooth(-0.985, -0.99, y) * (z < 0.040) * (z > 0.012)
c = mix(c, srgb('8a4a35'), nose_edge * 0.45)
c = mix(c, pink * (0.92 + 0.12 * small[:, None]), nose_pad)
c = mix(c, srgb('3d1d1a'), nostril * 0.9)
c = mix(c, srgb('6b3a30'), lip * 0.7)
c = mix(c, srgb('4a2a22'), rim)
fur *= (1 - nose_pad) * (1 - rim)
pads = smooth(-0.80, -0.93, n[:, 2]) * smooth(-0.655, -0.668, z)
c = mix(c, srgb('b87468'), pads)
fur *= 1 - pads

# Islands of the UV map that are not coat: inner ears, mouth, eye sockets.
cu = UV.mean(1)[tri_of[inside]]
ear_in = ((cu[:, 0] < 0.55) & (cu[:, 0] > 0.34) & (cu[:, 1] < 0.142))
mouth = (cu[:, 0] > 0.385) & (cu[:, 0] < 0.515) & (cu[:, 1] > 0.142) & (cu[:, 1] < 0.25)
socket = (cu[:, 0] > 0.60) & (cu[:, 0] < 0.76) & (cu[:, 1] < 0.10)
skin_ear = mix(np.broadcast_to(srgb('c98a78'), (len(p), 3)), srgb('8d5145'), np.clip(0.4 + 0.5 * wob, 0, 1))
tuft = smooth(0.56, 0.74, h2 * 0.6 + h3 * 0.4 + 0.10 * smooth(0.25, 0.19, z) + 0.06 * smooth(0.10, 0.16, ax))
skin_ear = mix(skin_ear, white, tuft * 0.75)
c[ear_in] = skin_ear[ear_in]
fur[ear_in] = 0.15
c[mouth] = mix(np.broadcast_to(srgb('8e3f40'), (len(p), 3)), srgb('c77672'), np.clip(0.5 + 0.5 * small, 0, 1))[mouth]
c[socket] = srgb('3a211c')
fur[mouth | socket] = 0

# ---------------------------------------------------------------- pictures


def picture(v, back):
    img = np.zeros((SIZE, SIZE) + np.shape(v)[1:], np.float32)
    img[inside] = v
    img = grow(img, inside, 24)
    img[~cv2.dilate(inside.astype(np.uint8), np.ones((3, 3)), iterations=24).astype(bool)] = back
    return img


def source(name):
    im = cv2.imread(os.path.join(WORK, name)).astype(np.float32)[..., ::-1] / 255
    return cv2.resize(im, (SIZE, SIZE), interpolation=cv2.INTER_CUBIC)


# The light and dark of the painted source coat, without its large patches.
old = source('coat_source.png').mean(2)
detail = old / np.maximum(cv2.GaussianBlur(old, (0, 0), 10 * u), 0.05)
detail = np.clip(detail[inside], 0.75, 1.3)
keep = fur * (1 - np.clip(cream, 0, 1))
c = c * (1 + (detail[:, None] - 1) * 0.35 * keep[:, None])

# Normal: slope of the hairs, on top of the source normal map (without its hard edges).
height = (fine * 0.35 + mid * 1.0 + clump * 1.6) * 1.0
gx = cv2.Sobel(height, cv2.CV_32F, 1, 0, ksize=3) / 8
gy = cv2.Sobel(height, cv2.CV_32F, 0, 1, ksize=3) / 8
k = np.zeros((SIZE, SIZE), np.float32)
k[inside] = 0.15 + 0.85 * fur
nm = np.stack([-gx * 4.2 * k, gy * 4.2 * k, np.ones_like(gx)], 2)
on = source('coat_source_n.png') * 2 - 1
soft = cv2.GaussianBlur(on[..., :2], (0, 0), 1.2 * u)
nm[..., :2] += np.clip(soft, -0.45, 0.45) * 0.45
nm = unit(nm)

ao = cv2.resize(cv2.imread(os.path.join(WORK, 'cat_ao.png'), 0), (SIZE, SIZE), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
ao = ao[inside]
ao = np.where(mouth, 0.35 * np.clip(ao, 0.3, 1), np.where(socket, 0.35, np.clip(ao, 0.15, 1)))
ao = ao * (0.88 + 0.24 * (h3 - 0.5) + 0.2 * (h2 - 0.5) + 0.06)
rough = 0.66 - 0.10 * (h2 - 0.5) + 0.08 * cream
rough = np.where(mouth, 0.35, rough) * (1 - nose_pad) + 0.38 * nose_pad
rough = rough * (1 - rim) + 0.35 * rim
length = fur * (0.55 + 0.45 * np.clip(tail_w + smooth(-0.3, -0.5, y) * (1 - headness) + cream * 0.4 + smooth(0.4, 0.1, h) * 0.5, 0, 1))
length *= 1 - 0.75 * headness * smooth(-0.80, -0.93, y)
length *= 1 - 0.55 * np.clip(smooth(-0.40, -0.60, z), 0, 1)
collar_at, collar_dir = d['collar']
length *= 0.12 + 0.88 * smooth(0.014, 0.030, np.abs((p - collar_at) @ collar_dir) + 0.5 * (np.abs(y - collar_at[1]) > 0.25))      # pressed flat by the collar


def save(name, img, q):
    cv2.imwrite(os.path.join(OUT, name), (np.clip(img, 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, q])


save('cat_a.jpg', picture(np.clip(c, 0, 1), ginger), 93)
save('cat_n.jpg', picture((nm * 0.5 + 0.5)[inside], (0.5, 0.5, 1)), 94)
save('cat_orm.jpg', picture(np.stack([np.clip(ao, 0, 1), np.clip(rough, 0, 1), np.clip(length, 0, 1)], 1), (1, 0.7, 0.5)), 92)

# ---------------------------------------------------------------- iris: across = around the eye, down = from the pupil to the rim

w_, h_ = 512, 128
r = np.random.default_rng(5)


def fibres(cells, seed):
    v = np.random.default_rng(seed).random((5, cells)).astype(np.float32)
    v = np.concatenate([v[:, -4:], v, v[:, :4]], 1)
    big_ = cv2.resize(v, (v.shape[1] * w_ // cells, h_), interpolation=cv2.INTER_CUBIC)
    o_ = 4 * w_ // cells
    return big_[:, o_:o_ + w_]


t = np.linspace(0, 1, h_)[:, None]
f = 0.5 * fibres(128, 1) + 0.3 * fibres(64, 2) + 0.35 * fibres(256, 3) + 0.25 * fibres(16, 4)
f = np.clip((f - f.mean()) / f.std() * 0.2 + 0.5, 0, 1)
iris = mix(np.broadcast_to(srgb('b9852a'), (h_, w_, 3)), srgb('8f9a3c'), smooth(0.05, 0.55, t + (f - 0.5) * 0.5))
iris = mix(iris, srgb('5f7a35'), smooth(0.55, 0.95, t + (f - 0.5) * 0.3) * 0.6)
iris = iris * (0.55 + 0.9 * f[..., None])
iris = mix(iris, srgb('e6cf7a'), smooth(0.62, 0.95, f) * 0.55 * smooth(0.95, 0.5, t))
iris *= (1 - 0.88 * smooth(0.80, 1.0, t + (f - 0.5) * 0.10))[..., None] * (0.55 + 0.45 * smooth(0.0, 0.10, t))[..., None]
save('cat_iris_a.jpg', iris, 94)
print('painted', SIZE)
