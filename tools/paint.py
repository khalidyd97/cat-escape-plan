"""Turns the photo textures into flat, hand-painted looking ones, and paints the sky, the cobbles and the faces.
Run from the game folder:  python tools/paint.py [name ...]     (writes assets/art)"""
import sys, os
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
SRC, OUT = 'art_source/realistic/', 'assets/art/'
rng = np.random.default_rng(4)

def rd(p, size=None, flag=1):
    im = cv2.imdecode(np.fromfile(p, np.uint8), flag)
    return cv2.resize(im, size, interpolation=cv2.INTER_AREA) if size else im
def wr(n, im): cv2.imencode('.png', im)[1].tofile(OUT + n + '.png')
def grade(im, sat=1.5, val=1.35, gamma=0.85):
    h = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2HSV)
    h[..., 1] = np.clip(h[..., 1] * sat, 0, 1); h[..., 2] = np.clip(h[..., 2] ** gamma * val, 0, 1)
    return (cv2.cvtColor(h, cv2.COLOR_HSV2BGR) * 255).astype(np.uint8)
def paint(im, sp=9, sr=26): return cv2.medianBlur(cv2.pyrMeanShiftFiltering(im, sp, sr, maxLevel=1), 5)

# name: (photo, size, saturation, brightness, gamma, brush size, brush tone)
FLAT = {
    'brick': ('alley/brick', 1024, 1.5, 1.5, .85, 10, 30), 'red': ('tex/red_bricks_04', 1024, 1.45, 1.35, .85, 10, 30),
    'factory': ('tex/factory_brick', 1024, 1.5, 1.35, .85, 10, 30), 'brown': ('tex/brick_wall_09', 1024, 1.5, 1.35, .85, 10, 30),
    'multi': ('tex/brick_wall_001', 1024, 1.4, 1.4, .85, 10, 30), 'moss': ('tex/worn_mossy_plasterwall', 1024, 1.5, 1.35, .85, 10, 30),
    'damaged': ('tex/damaged_plaster', 1024, 1.5, 1.3, .85, 10, 30), 'plaster': ('alley/plaster', 1024, 1.6, 1.3, .85, 10, 30),
    'cream': ('tex/plastered_wall_04', 1024, 1.6, 1.25, .85, 10, 30), 'pave': ('tex/concrete_pavement', 1024, 1.2, 1.35, .85, 10, 30),
    'mint': ('tex/blue_plaster_weathered', 1024, 1.7, 1.35, .8, 10, 30), 'tiles': ('tex/long_white_tiles', 1024, 1.1, 1.25, .8, 6, 16),
    'kit': ('alley/kit', 2048, 1.7, 1.45, .75, 7, 26), 'props': ('alley/props', 2048, 1.7, 1.45, .75, 7, 26),
    'glass_glow': ('alley/glass_e', 1024, 1.25, 1.9, .7, 7, 24),
    'van_parts': ('props/van_parts', 1024, 1.7, 1.45, .75, 7, 26), 'cans0': ('props/cans0', 1024, 1.5, 1.6, .7, 7, 30),
    'cans1': ('props/cans1', 1024, 1.5, 1.6, .7, 7, 30), 'cans2': ('props/cans2', 1024, 1.5, 1.6, .7, 7, 30),
    'bin0': ('props/bin0', 1024, 1.7, 1.5, .75, 7, 26), 'bin1': ('props/bin1', 1024, 1.9, 1.6, .72, 7, 26), 'bin2': ('props/bin2', 1024, 1.7, 1.5, .75, 7, 26),
    'ramp': ('props/ramp', 1024, 1.6, 1.6, .75, 7, 26), 'cucumber': ('props/cucumber', 512, 1.15, 1.7, .7, 10, 34),
    'room_kit': ('room/room_kit', 2048, 1.35, 1.3, .8, 6, 20), 'room_floor': ('room/room_floor', 1024, 1.5, 1.3, .8, 14, 40),
    'room_tile': ('room/room_tile', 1024, 1.2, 1.2, .8, 5, 14), 'room_plaster': ('room/room_plaster', 512, 1.7, 1.2, .85, 20, 40),
    'room_ceiling': ('room/room_ceiling', 512, 1.0, 1.15, .9, 5, 40), 'room_steel': ('room/room_steel', 512, 1.0, 1.25, .8, 20, 60),
}

def flat(n):
    p, s, sat, val, gam, sp, sr = FLAT[n]
    wr(n, grade(paint(rd(SRC + p + '_a.jpg' if not p.endswith('_e') else SRC + p + '.jpg', (s, s)), sp, sr), sat, val, gam))


def van(k):
    for n in ('side', 'rear'):
        a = rd(f'{SRC}props/van_{n}{k}_a.jpg'); f = cv2.medianBlur(a, 9); big = cv2.medianBlur(a, 31)
        h = cv2.cvtColor(a, cv2.COLOR_BGR2HSV); rust = ((h[..., 0] < 16) & (h[..., 1] > 60) & (h[..., 2] < 110)).astype(np.uint8)
        rust = cv2.dilate(cv2.morphologyEx(rust, cv2.MORPH_TOPHAT, np.ones((25, 25))), np.ones((9, 9)))[..., None]
        wr(f'van_{n}{k}', grade(paint(np.where(rust > 0, big, f).astype(np.uint8), 7, 22), 1.5, 1.3, 0.75))


def wash():
    """One washing line, three sets of colours."""
    a = grade(paint(rd(SRC + 'props/wash0_a.jpg', (1024, 1024)), 7, 24), 1.5, 1.4, .75)
    v, u = np.mgrid[:1024, :1024] / 1024.
    shirt = (u > .175) & (u < .45) & (v > .02) & (v < .325); sheet = (u > .175) & (u < .752) & (v >= .325); jeans = (u >= .752) & (u < .97) & (v > .565)
    for k, turn in enumerate([(0, 0, 0), (95, 62, 60), (25, 118, 128)]):   # hue steps of 2 degrees
        h = cv2.cvtColor(a, cv2.COLOR_BGR2HSV).astype(int)
        for m, t in zip((shirt, sheet, jeans), turn): h[..., 0] = np.where(m & (h[..., 1] > (110 if m is sheet else 40)), (h[..., 0] + t) % 180, h[..., 0])
        wr(f'wash{k}', cv2.cvtColor(h.astype(np.uint8), cv2.COLOR_HSV2BGR))


def small():
    f = rd(SRC + 'props/fish_a.png', None, cv2.IMREAD_UNCHANGED); f = cv2.resize(f, (512, 512), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(paint(f[..., :3], 6, 30), cv2.COLOR_BGR2GRAY).astype(np.float32); g = np.interp(g, np.percentile(g, [3, 97]), [0, 1])[..., None]
    gold = np.where(g < .22, np.float32([20, 95, 225]), np.where(g < .62, np.float32([25, 178, 255]), np.float32([120, 235, 255])))
    wr('fish', gold.astype(np.uint8))
    wr('contact', rd(SRC + 'props/contact_a.png', None, cv2.IMREAD_UNCHANGED))
    # paints the old cat posters (here and in props): run tools/posters.py afterwards to put Biscuit back on them
    p = rd(SRC + 'room/room_print_a.jpg'); wr('room_print', grade(cv2.bilateralFilter(p, 7, 30, 5), 1.45, 1.12, .9))
    for n in ('room_shell', 'room_things'):   # soft baked light, later cut into flat tones by the shader
        g = rd(f'{SRC}room/{n}_light.png', None, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535 * 4
        wr(n + '_tone', (np.clip(cv2.bilateralFilter(g, 9, .15, 5) / 1.6, 0, 1) ** .5 * 255).astype(np.uint8))


def cat():
    # the cat: four flat colours, clean edges
    c = cv2.GaussianBlur(cv2.medianBlur(rd(SRC + 'cat/cat_a.jpg'), 21), (0, 0), 5).astype(np.float32)
    pal_in = np.float32([[70, 150, 222], [30, 85, 170], [205, 225, 240], [105, 100, 185], [60, 130, 205]])
    pal_out = np.float32([[38, 146, 255], [22, 74, 214], [226, 244, 255], [140, 130, 250], [38, 146, 255]])
    i = np.argmin(((c[:, :, None] - pal_in) ** 2).sum(-1), -1)
    wr('cat', cv2.GaussianBlur(cv2.medianBlur(pal_out[i].astype(np.uint8), 11), (0, 0), 1.2))


def clothes():
    yy, xx = np.mgrid[:2048, :2048]
    # Dr. Cone's clothes: white, shade and fold lines
    b = rd(SRC + 'vet/vet_body_a.jpg'); hs = cv2.cvtColor(b, cv2.COLOR_BGR2HSV); L = cv2.bilateralFilter(hs[..., 2], 15, 40, 9).astype(np.float32)
    o = np.zeros_like(b); coat = (L > 105) & (hs[..., 1] < 60)
    loc = L - cv2.GaussianBlur(L, (0, 0), 28)
    o[:] = (70, 46, 40)                                     # dark navy trousers and shoes
    o[coat] = (255, 252, 250)
    fold = cv2.medianBlur((coat & (loc < -11)).astype(np.uint8) * 255, 9) > 127; o[fold] = (236, 208, 196)
    deep = cv2.medianBlur((coat & (loc < -34)).astype(np.uint8) * 255, 5) > 127; o[deep] = (120, 84, 82)
    blue = (hs[..., 0] > 92) & (hs[..., 0] < 125) & (hs[..., 1] > 55) & (L > 70); o[blue] = (225, 170, 70)
    o[(blue & (loc < -14))] = (170, 110, 40)
    skin = (hs[..., 0] < 18) & (hs[..., 1] > 60) & (L > 90); o[cv2.medianBlur(skin.astype(np.uint8) * 255, 9) > 127] = (165, 200, 255)
    o[(yy > 1780) & (yy < 1990) & (xx > 760) & (xx < 1270) & ~coat] = (60, 50, 215)       # red tie
    wr('vet_body', cv2.GaussianBlur(cv2.medianBlur(o, 7), (0, 0), 1.0))


def face():
    yy, xx = np.mgrid[:2048, :2048]
    # his face: flat skin, heavy brows, big moustache
    h = rd(SRC + 'vet/vet_head_a.jpg'); f = np.zeros_like(h); f[:] = (165, 200, 255)
    V = cv2.GaussianBlur(cv2.cvtColor(h, cv2.COLOR_BGR2HSV)[..., 2], (0, 0), 14)
    hair = cv2.medianBlur((V < 128).astype(np.uint8) * 255, 31) > 127; hair &= (yy < 900) & ((xx < 720) | (xx > 1328))
    f[hair] = (112, 66, 74)
    f[1230:, :] = h[1230:, :]                               # mouth inside and spare eye
    f[1400:, :600] = np.where(h[1400:, :600].sum(-1, keepdims=True) > 40, np.uint8([60, 40, 150]), 0)
    def poly(p, col, sc=8): cv2.fillPoly(f, [np.int32(np.array(p) * sc)], col, cv2.LINE_AA, 3)
    def both(p, col):
        poly(p, col); poly([(2048 - x, y) for x, y in p], col)
    ink = (70, 36, 44)
    both([(770, 545), (830, 492), (935, 520), (985, 560), (975, 586), (900, 556), (828, 540)], ink)
    both([(1024, 748), (965, 745), (905, 790), (870, 850), (935, 822), (1024, 806)], ink)
    both([(985, 720), (1003, 700), (1012, 722)], (120, 140, 225))
    both([(1010, 545), (1018, 600), (1004, 604)], (120, 150, 232))
    both([(730, 700), (775, 722), (842, 716), (850, 726), (778, 738)], (130, 165, 240))
    wr('vet_head', cv2.GaussianBlur(f, (0, 0), 0.8))


def sky():
    # evening sky with big towering clouds. Left to right is the whole circle, 0 = where the cat runs.
    Wd, H = 4096, 2048
    v = (np.arange(H) + .5) / H; el = 1 - v * 2           # 1 = up, 0 = horizon
    stops = [(-1, (120, 120, 235)), (0.0, (150, 190, 255)), (.10, (175, 165, 255)), (.26, (220, 140, 190)), (.5, (205, 105, 85)), (1, (150, 60, 45))]
    col = np.stack([np.interp(el, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], -1)
    sky = np.repeat(col[:, None], Wd, 1).astype(np.float32)
    def layer(base, tall, n, r0, cols, seed, wmin=150, wmax=380):
        """A bank of clouds. Each cloud is a few heaps, back to front; the puffs of a heap melt into one shape."""
        r = np.random.default_rng(seed)
        def disc(x, y, R, c):
            for sh in (-Wd, 0, Wd):
                if -R < x + sh < Wd + R: cv2.circle(sky, (int((x + sh) * 16), int(y * 16)), int(R * 16), c, -1, cv2.LINE_AA, 4)
        for k in range(n):
            cx = (k + r.uniform(.1, .9)) * Wd / n; w = r.uniform(wmin, wmax); t = r.uniform(.45, 1) * tall
            for heap in range(5):
                top = 1 - heap / 5; hx = cx + r.normal(0, .35) * w * (1.2 - top); P = []
                for j in range(16):
                    u = r.uniform(-1, 1); R = r0 * r.uniform(.55, 1.25) * (1.15 - .4 * top)
                    P.append((hx + u * w * (1.05 - .7 * top), H / 2 - base - t * top * (1 - .55 * u * u) + r.uniform(0, .10) * t, R))
                pts = [(x, y) for x, y, _ in P]
                lo = [(min(p[0] for p in pts), H / 2), (max(p[0] for p in pts), H / 2)]
                hull = cv2.convexHull(np.float32(pts + lo)).astype(np.int32)
                for sh in (-Wd, 0, Wd): cv2.fillPoly(sky, [hull + np.int32([[sh, 20]])], cols[2])
                for x, y, R in P: disc(x, y, R, cols[2])
                for x, y, R in P: disc(x - R * .10, y - R * .02, R * .84, cols[1])
                for x, y, R in P: disc(x - R * .20, y - R * .16, R * .62, cols[0])
        cv2.rectangle(sky, (0, int(H / 2 - base)), (Wd, H), cols[2], -1)
    layer(40, 620, 6, 92, [(222, 214, 255), (222, 176, 240), (206, 142, 204)], 3, 200, 420)
    layer(0, 330, 9, 66, [(222, 242, 255), (200, 206, 255), (212, 164, 236)], 8)
    layer(-20, 120, 14, 40, [(200, 232, 255), (180, 200, 255), (190, 164, 245)], 5)
    # thin brushed streaks high up
    for k in range(26):
        x, y, L = rng.uniform(0, Wd), rng.uniform(120, 560), rng.uniform(200, 700)
        ov = sky.copy(); cv2.ellipse(ov, (int(x), int(y)), (int(L), int(rng.uniform(3, 11))), rng.uniform(-3, 3), 0, 360, (225, 190, 215), -1, cv2.LINE_AA)
        sky = sky * .6 + ov * .4
    wr('sky', cv2.GaussianBlur(sky, (0, 0), 1.2).clip(0, 255).astype(np.uint8))


def road():
    # cobbles: rounded stones in rows with dark joints, three flat tones each. Covers 3 x 3 m.
    N, rows = 1536, 9
    rd_ = np.zeros((N, N, 3), np.uint8); rd_[:] = (112, 78, 92); rh = N // rows
    tones = [(188, 176, 206), (176, 170, 212), (198, 190, 210), (172, 154, 190), (190, 184, 222), (182, 160, 186)]
    for j in range(rows):
        cuts = np.cumsum(rng.uniform(.8, 1.3, 7)); cuts = (cuts / cuts[-1] * N).astype(int); off = int(rng.uniform(0, N))
        x0 = 0
        for x1 in cuts:
            c = np.float32(tones[rng.integers(len(tones))]); m = 9; w, h2 = x1 - x0 - m * 2, rh - m * 2
            t = np.linspace(0, 2 * np.pi, 40, endpoint=False); e = .42
            px = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** e * w / 2 * (1 + rng.normal(0, .012, 40)); py = np.sign(np.sin(t)) * np.abs(np.sin(t)) ** e * h2 / 2 * (1 + rng.normal(0, .02, 40))
            for sc, dx, dy, cc in ((1, 0, 0, c * .80), (.92, -4, -5, c), (.0, 0, 0, c)):
                if sc == 0: continue
                pts = np.stack([px * sc + (x0 + x1) / 2 + dx + off, py * sc + (j + .5) * rh + dy], -1)
                for sh in (-N, 0): cv2.fillPoly(rd_, [np.int32((pts + [sh, 0]) * 8)], cc.tolist(), cv2.LINE_AA, 3)
            for sh in (-N, 0): # a brush mark of light
                if rng.random() < .75: cv2.ellipse(rd_, (int((x0 + x1) / 2 + off + sh - w * .12), int((j + .5) * rh - h2 * .2)), (int(w * .22), 6), -4, 0, 360, (c * 1.12).clip(0, 255).tolist(), -1, cv2.LINE_AA)
            x0 = x1
    wr('road', rd_)


JOBS = {**{n: (flat, n) for n in FLAT}, **{f'van{k}': (van, k) for k in range(4)}, 'wash': (wash,), 'small': (small,),
        'cat': (cat,), 'clothes': (clothes,), 'face': (face,), 'sky': (sky,), 'road': (road,)}


def run(n): JOBS[n][0](*JOBS[n][1:]); return n


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    cv2.setNumThreads(2)
    with ProcessPoolExecutor(8) as ex: print(len(list(ex.map(run, sys.argv[1:] or JOBS))), 'pictures painted')
