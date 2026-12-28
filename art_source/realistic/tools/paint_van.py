"""Paints the delivery vans: sheet metal, windows, sign-writing, dirt. Normal Python with numpy, Pillow and cv2:
python -I tools/paint_van.py <project folder> <art_source folder> <temp folder>
Run after "van" in tools/build_props.py, which bakes the soft shade that is mixed in here.

Two sheets, both measured in metres so that they fit the model:
van_side  2048 x 2048, 340 pixels per metre: right side, left side, roof (rows from the top)
van_rear  2048 x 1024, 487 pixels per metre: the back (left half), windscreen + bonnet + nose (right half)
Height is painted too (in millimetres) and turned into the normal map."""
import os, sys
import cv2, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paint_signs import cloud, words, worn, ROOT, ART, TMP
from paint_props import glb_images

OUT = ROOT + '/assets/props/'
SS = 1      # raise to 2 to paint twice as large and shrink (four times slower)


def lin(c):
    return np.array(c, np.float32)


class Sheet:
    """A piece of sheet metal, x to the right and z up, in metres."""

    def __init__(s, x0, z0, w, h, ppm):
        s.x0, s.z0, s.p = x0, z0, ppm * SS
        s.W, s.H = round(w * s.p), round(h * s.p)
        s.z1 = z0 + s.H / s.p
        s.high = np.zeros((s.H, s.W), np.float32)               # millimetres
        s.col = np.ones((s.H, s.W, 3), np.float32) * .5
        s.rough = np.full((s.H, s.W), .3, np.float32)
        s.metal = np.zeros((s.H, s.W), np.float32)
        s.gap = np.zeros((s.H, s.W), np.float32)                # where dirt and rust start
        s.glass = np.zeros((s.H, s.W), np.float32)

    def px(s, pts):
        return np.array([[(x - s.x0) * s.p * 16, (s.z1 - z) * s.p * 16] for x, z in pts], np.float32).round().astype(np.int32)

    def fill(s, pts, soft=0.0):
        m = np.zeros((s.H, s.W), np.uint8)
        cv2.fillPoly(m, [s.px(pts)], 255, cv2.LINE_AA, 4)
        m = m.astype(np.float32) / 255
        return cv2.GaussianBlur(m, (0, 0), soft * s.p) if soft else m

    def line(s, pts, width, close=False):
        m = np.zeros((s.H, s.W), np.uint8)
        cv2.polylines(m, [s.px(pts)], close, 255, max(1, round(width * s.p)), cv2.LINE_AA, 4)
        return m.astype(np.float32) / 255

    def paint(s, m, c=None, rough=None, metal=None):
        if c is not None:
            s.col += (lin(c) - s.col) * m[..., None]
        if rough is not None:
            s.rough += (rough - s.rough) * m
        if metal is not None:
            s.metal += (metal - s.metal) * m

    def seam(s, pts, close=False, width=.006):
        """The gap around a door."""
        m = s.line(pts, width, close)
        s.high -= 5 * m
        s.high += 1.0 * cv2.GaussianBlur(s.line(pts, width * 3.4, close), (0, 0), .004 * s.p)
        s.paint(m, (.012, .012, .012), .9)
        s.gap = np.maximum(s.gap, m)

    def press(s, pts, depth, soft=.012):
        s.high -= depth * s.fill(pts, soft)

    def window(s, pts, grow=.022):
        c = np.mean(pts, 0)
        big = [tuple(np.array(p) + (np.array(p) - c) / np.abs(np.array(p) - c).max() * grow) for p in pts]
        rim, pane = s.fill(big), s.fill(pts)
        s.high += 3 * cv2.GaussianBlur(rim, (0, 0), .003 * s.p) - 6 * cv2.GaussianBlur(pane, (0, 0), .002 * s.p)
        s.paint(rim, (.018, .018, .019), .65, 0)
        z = np.linspace(1, 0, s.H)[:, None]
        s.paint(pane, (.02, .026, .03), .05, 0)
        s.col += (pane * (cloud(s.H, s.W, 5, 77) * .025))[..., None]
        s.glass = np.maximum(s.glass, pane)
        s.gap = np.maximum(s.gap, cv2.GaussianBlur(rim - pane, (0, 0), 1.0) * .3)


def rrect(x0, z0, x1, z1, r=.05, n=6):
    p = []
    for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        for i in range(n + 1):
            t = np.radians(a + 90 * i / n)
            p.append((cx + r * np.cos(t), cz + r * np.sin(t)))
    return p


# ------------------------------------------------------------- the firms

def art_fish(h):
    a = glb_images(ART + '/props/e4a92741c16448e38a0be59845ab369b.glb')[0]
    body = a[260:465, 8:]           # the second view: a mackerel looking left
    body = np.dstack([np.clip(body[..., :3] * 1.45, 0, 1), np.where(body[..., 3] > .5, 1, 0)])[::-1]
    cut = np.array([(0, .43), (.045, .30), (.10, .24), (.17, .15), (.215, .07), (.26, .03), (.26, 0), (0, 0)]) * [body.shape[1], body.shape[0]]
    hole = np.zeros(body.shape[:2], np.uint8)
    cv2.fillPoly(hole, [cut.round().astype(np.int32)], 1)      # loose scales above the head
    body[..., 3] *= 1 - hole
    return cv2.resize(body.astype(np.float32), (int(h * body.shape[1] / body.shape[0]), h), interpolation=cv2.INTER_AREA)


def art_pizza(h):
    n = 512
    im = np.zeros((n, n, 4), np.float32)
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    r = np.hypot(u, v) + (cloud(n, n, 6, 3) - .5) * .05
    c1, c2 = cloud(n, n, 9, 4)[..., None], cloud(n, n, 14, 5)[..., None]
    im[..., :3] = np.where(r[..., None] > .84, lin((.72, .42, .16)) * (.65 + .6 * c1), np.where(c2 > .52, lin((.96, .80, .42)), lin((.80, .22, .07))) * (.85 + .25 * c1))
    rng = np.random.default_rng(2)
    for x, y in ((-.42, -.38), (.1, -.52), (.46, -.12), (.32, .42), (-.18, .5), (-.55, .12), (-.02, -.02)):
        d = np.hypot(u - x, v - y)
        m = np.clip((.17 - d) * 80, 0, 1)[..., None]
        im[..., :3] = im[..., :3] * (1 - m) + lin((.62, .10, .06)) * (.8 + .4 * c2) * m
    for _ in range(16):
        x, y, t = rng.uniform(-.6, .6), rng.uniform(-.6, .6), rng.uniform(0, 3.1)
        a, b = (u - x) * np.cos(t) + (v - y) * np.sin(t), -(u - x) * np.sin(t) + (v - y) * np.cos(t)
        m = np.clip((1 - (a / .1) ** 2 - (b / .045) ** 2) * 6, 0, 1)[..., None]
        im[..., :3] = im[..., :3] * (1 - m) + lin((.13, .36, .10)) * m
    im[..., 3] = np.clip((.985 - r) * 120, 0, 1)
    ang = np.arctan2(v, u)          # one slice pulled out
    im[..., 3] *= 1 - ((ang > -.95) & (ang < -.25))
    return cv2.resize(im, (h, h), interpolation=cv2.INTER_AREA)


def art_flowers(h):
    n = 640
    im = np.zeros((n, n, 4), np.float32)
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))

    def put(m, c):
        m = np.clip(m, 0, 1)[..., None]
        im[..., :3] = im[..., :3] * (1 - m) + lin(c) * m
        im[..., 3:] = np.maximum(im[..., 3:], m)
    for x, y, t in ((-.72, .1, 2.6), (.7, .2, .5), (-.4, .72, 2.1), (.42, .7, 1.0), (.0, -.8, -1.5), (-.7, -.5, 3.6), (.75, -.45, -.4)):
        a, b = (u - x) * np.cos(t) + (v - y) * np.sin(t), -(u - x) * np.sin(t) + (v - y) * np.cos(t)
        put((1 - (a / .3) ** 2 - (b / .11) ** 2) * 10, (.12, .34, .14))
        put((.012 - abs(b)) * 160 * (abs(a) < .26), (.35, .55, .28))
    for x, y, s, c in ((-.33, -.28, .46, (.90, .32, .42)), (.38, -.22, .42, (.97, .93, .86)), (.02, .36, .48, (.96, .62, .16)), (-.55, .42, .27, (.97, .93, .86)), (.60, .42, .28, (.72, .22, .48))):
        d, a = np.hypot(u - x, v - y), np.arctan2(v - y, u - x)
        for k in (0, 1):
            edge = s * (.72 + .28 * np.abs(np.cos(a * 4 + k * .8)) ** .5) * (1 - k * .32)
            put((edge - d) * 60, lin(c) * (.8 + .2 * k + .25 * (np.cos(a * 16) * .3)[0, 0]))
            put((d - edge + .02) * 60 * (d < edge) * .4, lin(c) * .6)
        put((s * .22 - d) * 60, (.93, .72, .16) if c[1] > .6 and c[2] > .5 else (.35, .16, .08))
    return cv2.resize(im, (h, h), interpolation=cv2.INTER_AREA)


def art_bubbles(h):
    n = 640
    im = np.zeros((n, n, 4), np.float32)
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    rng = np.random.default_rng(8)
    spots = []
    while len(spots) < 17:
        x, y, r = rng.uniform(-.85, .85), rng.uniform(-.85, .85), rng.choice([.32, .2, .12, .07])
        if all(np.hypot(x - a, y - b) > r + c - .02 for a, b, c in spots) and np.hypot(x, y) + r < 1.1:
            spots.append((x, y, r))
    for x, y, r in spots:
        d = np.hypot(u - x, v - y)
        ring = np.clip((r - d) * 90, 0, 1) * (np.clip((d - r * .86) * 90, 0, 1) + .22)
        shine = np.clip((r * .2 - np.hypot(u - x + r * .4, v - y + r * .4)) * 90, 0, 1)
        a = np.clip(ring + shine, 0, 1)
        im[..., :3] = 1
        im[..., 3] = np.maximum(im[..., 3], a)
    return cv2.resize(im, (h, h), interpolation=cv2.INTER_AREA)


# body colour, second colour (lower band), words, small words, font, letter colour, picture, back doors, plate
FIRMS = [
    dict(body=(.86, .85, .80), band=(.05, .20, .38), big='FRESH FISH', small='DAILY FROM THE HARBOUR', font='ROCKEB.TTF', ink=(.05, .19, .37),
         art=art_fish, back=('FRESH', 'FISH'), plate='M30 WFSH', stretch=.92, size=.44),
    dict(body=(.62, .075, .05), band=(.90, .82, .66), big='PIZZA', small='HOT FROM THE OVEN  *  555 0142', font='CooperBlackStd.otf', ink=(.95, .87, .70),
         art=art_pizza, back=('HOT', 'PIZZA'), plate='PUR 4431', stretch=1.05, size=.62),
    dict(body=(.20, .50, .60), band=(.90, .92, .92), big='LAUNDRY', small='WASH  -  DRY  -  FOLD', font='GILLUBCD.TTF', ink=(.95, .96, .96),
         art=art_bubbles, back=('SPOTLESS', 'SHEETS'), plate='C4T 5075', stretch=.98, size=.54),
    dict(body=(.80, .62, .60), band=(.20, .34, .24), big='Flowers', small='CUT FRESH EVERY MORNING', font='CooperBlackStd-Italic.otf', ink=(.18, .31, .22),
         art=art_flowers, back=('FRESH', 'FLOWERS'), plate='PAW 9 VET', stretch=1.05, size=.56)]


def stamp(s, pic, x, z):
    """Puts a small RGBA picture onto the sheet, centred at (x, z)."""
    h, w = pic.shape[:2]
    c, r = round((x - s.x0) * s.p - w / 2), round((s.z1 - z) * s.p - h / 2)
    a = np.zeros((s.H, s.W), np.float32)
    rgb = np.zeros((s.H, s.W, 3), np.float32)
    a[r:r + h, c:c + w] = pic[..., 3]
    rgb[r:r + h, c:c + w] = pic[..., :3]
    return a, rgb


def lettering(s, text, font, size, x, z, w, stretch=1.0, spacing=0):
    """A mask with words, size = letter height box in metres."""
    W, H = round(w * s.p), round(size * 1.5 * s.p)
    m = words(text, font, round(size * s.p), W, H, spacing * s.p, stretch)
    out = np.zeros((s.H, s.W), np.float32)
    c, r = round((x - s.x0) * s.p - W / 2), round((s.z1 - z) * s.p - H / 2)
    c0, r0 = max(c, 0), max(r, 0)
    part = m[r0 - r:, c0 - c:][:s.H - r0, :s.W - c0]
    out[r0:r0 + part.shape[0], c0:c0 + part.shape[1]] = part
    return out


def weather(s, ground, seed, amount=1.0):
    """Dust, splashes near the road, streaks under gaps, a few chips down to rust. ground: height where the dirt ends."""
    z = np.linspace(s.z1, s.z0, s.H, dtype=np.float32)[:, None]
    n1, n2, n3 = cloud(s.H, s.W, 7, seed), cloud(s.H, s.W, 40, seed + 1), cloud(s.H, s.W, 160, seed + 2)
    low = np.clip((ground - z) / (ground - .35), 0, 1)
    splash = np.clip(low * 1.25 + (n1 - .5) * .7 + (n2 - .5) * .35, 0, 1) ** 1.6
    fine = np.clip((n3 - .5 + low * .1) * 2.5, 0, 1) * np.clip(low * 1.6, 0, 1)
    run = s.gap.copy()              # drip marks: smear the gaps downwards
    k = int(.16 * s.p)
    ker = np.zeros((2 * k + 1, 1), np.float32)
    ker[k:, 0] = np.linspace(1, 0, k + 1) ** 1.5
    run = cv2.filter2D(run, -1, ker[::-1] / ker.sum() * 5, borderType=cv2.BORDER_CONSTANT)
    streak = np.clip(cv2.resize(np.random.default_rng(seed + 3).random((1, s.W // 6)).astype(np.float32), (s.W, 1), interpolation=cv2.INTER_CUBIC) * 1.7 - .5, 0, 1)
    run = np.clip(run, 0, 1) * streak * (.4 + n1)
    edge = cv2.GaussianBlur(s.gap, (0, 0), .010 * s.p) * 2.4
    dust = np.clip((splash * .55 + fine * .16 + run * .5 + edge * .5 * (.4 + n1) + .05 * n1) * amount, 0, .8)
    s.paint(dust * (1 - s.glass * .55), (.30, .245, .19), None)
    s.rough += (np.clip(.3 + dust * .9, 0, .95) - s.rough) * np.clip(dust * 1.5, 0, 1)
    chip = np.clip((n3 * .5 + n2 * .5 - .755 + np.clip(edge, 0, .5) * .22 + low * .05) * 22, 0, 1) * (1 - s.glass)
    ring = np.clip(cv2.GaussianBlur(chip, (0, 0), 3.0) * 1.6, 0, 1)
    s.paint(ring * .55, (.34, .17, .08), .8)
    s.paint(chip * .9, (.12, .05, .025), .9)
    s.high -= chip * .4
    s.col *= (.95 + .1 * n1)[..., None]
    s.rough += (n1 - .5) * .08


def finish(s, size):
    k = cv2.INTER_AREA
    mm = cv2.GaussianBlur(s.high, (0, 0), 1.2) / 1000 * s.p
    gx, gy = cv2.Sobel(mm, -1, 1, 0, ksize=3) / 8, cv2.Sobel(mm, -1, 0, 1, ksize=3) / 8
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n = cv2.resize(n, size, interpolation=k)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return cv2.resize(s.col, size, interpolation=k), n * .5 + .5, cv2.resize(np.dstack([np.ones_like(s.rough), s.rough, s.metal]), size, interpolation=k)


# ------------------------------------------------------------- the shapes

PPM = 340
SIDE_H = 728 / PPM          # metres of sheet from the sill over the roof corner
SILL = .34


def side(firm, left):
    """One side. x is the distance from the back; on the left side the picture runs the other way."""
    s = Sheet(0, SILL, 2048 / PPM, SIDE_H, PPM)
    f = (lambda x: 2048 / PPM - x) if left else (lambda x: x)
    R = lambda x0, z0, x1, z1, r=.05: rrect(min(f(x0), f(x1)), z0, max(f(x0), f(x1)), z1, r)
    P = lambda pts: [(f(x), z) for x, z in pts]
    s.col[:] = lin(firm['body'])
    wave = [(x, .78 + .035 * np.sin(x * 2.4)) for x in np.linspace(-.1, 6.1, 80)]
    band = s.fill(P([(-.1, 0), *wave, (6.1, 0)]))
    s.paint(band, firm['band'])
    s.paint(s.line(P([(x, z + .035) for x, z in wave]), .014), firm['ink'] if firm['big'] != 'PIZZA' else firm['band'])
    # sign-writing in the space between the back pillar and the cab
    art = firm['art'](round((.40 if firm['big'] == 'FRESH FISH' else .72) * s.p))
    aw = art.shape[1] / s.p
    if firm['big'] == 'FRESH FISH':
        spots = [(f(2.0), 1.86, firm['size'], 3.5)], (f(2.0), 1.36), (f(2.0), 1.075)
    else:
        spots = [(f(2.0) + .42, 1.68, firm['size'], 2.7)], (f(2.0) - 1.22, 1.58), (f(2.0) + .42, 1.20)
    (x, z, size, w), = spots[0]
    shade = lettering(s, firm['big'], firm['font'], size, x + .018, z - .018, w, firm['stretch'], .01)
    top = lettering(s, firm['big'], firm['font'], size, x, z, w, firm['stretch'], .01)
    chips = worn(np.ones((s.H, s.W), np.float32), 31 + left, .22)
    s.paint(shade * chips * .85, lin(firm['ink']) * .35 if firm['ink'][0] > .5 else lin(firm['body']) * .55, .35)
    s.paint(top * chips, firm['ink'], .28)
    a, rgb = stamp(s, art[:, ::-1] if left and firm['big'] == 'FRESH FISH' else art, *spots[1])
    a = a * chips
    s.col += (rgb - s.col) * a[..., None]
    small = lettering(s, firm['small'], 'GOTHICB.TTF', .095, *spots[2], 3.6, 1.0, .012)
    s.paint(small * chips, firm['ink'], .3)
    # pressed panels, doors, windows
    for x0, x1 in ((.34, 2.0), (2.12, 3.72)):
        s.press(R(x0, 1.0, x1, 2.10, .09), 5.5, .010)
    s.high += 5 * s.fill(P([(0, .885), (6.1, .885), (6.1, .925), (0, .925)]), .012)
    s.seam(P([(.10, .40), (.10, 2.30)]))
    if not left:                # sliding door and its rail
        s.seam(R(2.06, .44, 3.80, 2.22, .07), True)
        s.high -= 9 * s.fill(R(.35, 0.955, 2.0, 0.99, .01))
        s.paint(s.fill(R(.35, 0.955, 2.0, 0.99, .01)), (.03, .03, .03), .6)
    cab = [(3.92, .46), (3.92, 2.20), (4.72, 2.20), (4.86, 2.12), (5.26, 1.36), (5.30, 1.28), (5.30, .92), (5.16, .80), (4.98, .80), (4.62, .80), (4.46, .62), (4.40, .46)]
    s.seam(P(cab), True)
    s.window(P([(4.04, 1.34), (4.04, 2.06), (4.09, 2.11), (4.68, 2.11), (4.76, 2.06), (5.12, 1.38), (5.09, 1.33), (4.09, 1.30)]))
    for x0, z0 in ((4.02, 1.10),) + (() if left else ((3.58, 1.10),)):      # handles
        h = R(x0, z0, x0 + .20, z0 + .045, .02)
        s.press(R(x0 - .015, z0 - .02, x0 + .215, z0 + .065, .03), 9, .004)
        s.high += 14 * s.fill(h, .003)
        s.paint(s.fill(h), (.02, .02, .02), .45)
        s.gap = np.maximum(s.gap, s.line(h, .004, True) * .6)
    if left:                    # fuel cap
        s.seam(R(3.52, .98, 3.68, 1.14, .03), True, .005)
    s.paint(s.fill(R(5.33, 1.02, 5.43, 1.06, .018)), (.85, .36, .04), .15)      # indicator
    weather(s, 1.15, 100 + left)
    return s


def roof(firm):
    """Width across the picture's height; the cat runs here, so the middle is a worn, scratched track."""
    h = (2048 - 1456) / PPM
    s = Sheet(0, 0, 2048 / PPM, h, PPM)
    s.col[:] = lin(firm['body']) * .92 + .03
    s.rough[:] = .42
    for i in range(7):
        z = h / 2 + (i - 3) * .21
        s.high += 7 * s.fill(rrect(.30, z - .035, 4.62, z + .035, .034), .008)
    s.seam([(.05, -.1), (.05, h + .1)])
    s.high += 5 * s.fill([(4.86, -.1), (4.90, -.1), (4.90, h + .1), (4.86, h + .1)], .006)
    n1, n2, n3 = cloud(s.H, s.W, 6, 1), cloud(s.H, s.W, 30, 2), cloud(s.H, s.W, 120, 3)
    s.paint(np.clip((n1 * .6 + n2 * .5 - .40) * 1.0, 0, .45), (.33, .29, .25), .85)
    v = np.linspace(-1, 1, s.H)[:, None]
    track = np.exp(-(v / .42) ** 2)
    s.paint(np.clip((n2 * .5 + n3 * .6 - .55) * 5, 0, 1) * track * .55, (.62, .60, .57), .5, .25)
    chip = np.clip((n3 * .55 + n2 * .5 - .77) * 20, 0, 1)
    s.paint(np.clip(cv2.GaussianBlur(chip, (0, 0), 3) * 1.6, 0, 1) * .6, (.36, .17, .07), .85)
    s.paint(chip, (.13, .05, .02), .9)
    return s


def back(firm, k):
    s = Sheet(-1024 / 487 / 2, .30, 1024 / 487, 1024 / 487, 487)
    s.col[:] = lin(firm['body'])
    s.paint(s.fill([(-2, 0), (2, 0), (2, .79), (-2, .79)]), firm['band'])
    s.paint(s.line([(-2, .825), (2, .825)], .014), firm['ink'] if firm['big'] != 'PIZZA' else firm['band'])
    s.seam(rrect(-.775, .565, .775, 2.255, .07), True, .008)
    s.seam([(0, .565), (0, 2.255)], width=.008)
    for d in (-1, 1):
        X = lambda a, b: (min(d * a, d * b), max(d * a, d * b))
        a, b = X(.10, .69)
        s.window(rrect(a, 1.50, b, 2.10, .07))
        s.press(rrect(a, 1.02, b, 1.36, .05), 5, .009)
        s.press(rrect(a, .62, b, .93, .05), 5, .009)
        for i in range(9):          # heater wires in the glass
            s.paint(s.line([(a + .04, 1.55 + i * .06), (b - .04, 1.55 + i * .06)], .0022), (.16, .08, .05), .3)
        s.paint(lettering(s, firm['back'][0 if d < 0 else 1], firm['font'], .165 if max(map(len, firm['back'])) < 7 else .125, d * .395, 1.19, .75, firm['stretch'], .003)
                * worn(np.ones((s.H, s.W), np.float32), 60 + d, .22), firm['ink'], .3)
        s.high += 6 * s.fill(rrect(*X(.03, .06)[:1], .60, X(.03, .06)[1], 2.22, .01), .004)
    # number plate in its recess on the left door
    s.press(rrect(-.70, .66, -.11, .89, .03), 9, .005)
    pl = rrect(-.665, .715, -.145, .835, .012)
    s.high += 6 * s.fill(pl, .002)
    s.paint(s.fill(pl), (.86, .84, .78) if k % 2 else (.90, .72, .16), .3)
    s.paint(s.line(rrect(-.655, .725, -.155, .825, .010), .004, True), (.03, .03, .03))
    t = lettering(s, firm['plate'], 'bahnschrift.ttf', .098, -.405, .775, .6, .95, .004)
    s.paint(t, (.03, .03, .03), .4)
    s.high += 1.2 * t
    s.gap = np.maximum(s.gap, s.line(pl, .004, True) * .5)
    weather(s, 1.55, 200 + k, 1.05)
    if k in (1, 2):                 # somebody wrote in the dirt
        f = lettering(s, 'WASH ME', 'segoeprb.ttf', .13, .395, .775, .75, 1.0)
        f = cv2.GaussianBlur(f, (0, 0), 2)
        s.paint(f * .8, lin(firm['band']) * .9, .3)
    return s


def front(firm):
    """Unrolled from the roof edge (top) over the windscreen and the bonnet to the bumper. 1024 wide = 2.1 m."""
    s = Sheet(-1024 / 487 / 2, 0, 1024 / 487, 1024 / 487, 487)
    s.col[:] = lin(firm['body'])
    T = 1024 / 487
    s.window([(-.78, T - 1.22), (-.70, T - .30), (-.62, T - .25), (.62, T - .25), (.70, T - .30), (.78, T - 1.22), (.72, T - 1.27), (-.72, T - 1.27)])
    s.seam([(-.84, T - 1.72), (-.78, T - 1.34), (.78, T - 1.34), (.84, T - 1.72)])
    s.paint(s.fill(rrect(-.52, .10, .52, .30, .04)), (.02, .02, .02), .6)
    for i in range(5):
        s.high += 8 * s.fill(rrect(-.50, .12 + i * .036, .50, .135 + i * .036, .006), .002)
    for d in (-1, 1):
        q = rrect(min(d * .56, d * .86), .14, max(d * .56, d * .86), .33, .05)
        s.high += 6 * s.fill(q, .004)
        s.paint(s.fill(q), (.72, .74, .76), .06, .3)
        s.gap = np.maximum(s.gap, s.line(q, .006, True))
        s.paint(s.line(q, .008, True), (.02, .02, .02), .6)
    weather(s, .42, 300, .6)
    return s


def shade(name, size):
    p = f'{TMP}/{name}.png'
    if not os.path.exists(p):
        return np.ones((size[1], size[0]), np.float32)
    return np.asarray(Image.open(p).convert('L').resize(size, Image.BILINEAR), np.float32) / 255


def write(a, name, q=93):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(OUT + name, quality=q)


if __name__ == '__main__':
    only = [int(x) for x in sys.argv[4:]] or range(4)
    ao_s, ao_r = shade('van_side_ao', (2048, 2048)), shade('van_rear_ao', (2048, 1024))
    for k in only:
        firm = FIRMS[k]
        parts = [finish(side(firm, False), (2048, 728)), finish(side(firm, True), (2048, 728)), finish(roof(firm), (2048, 592))]
        a, n, orm = [np.vstack([p[i] for p in parts]) for i in range(3)]
        write(a * (.6 + .4 * ao_s[..., None]), f'van_side{k}_a.jpg')
        b = [finish(back(firm, k), (1024, 1024)), finish(front(firm), (1024, 1024))]
        a2, n2, orm2 = [np.hstack([p[i] for p in b]) for i in range(3)]
        write(a2 * (.6 + .4 * ao_r[..., None]), f'van_rear{k}_a.jpg')
        if k == 0:                  # every firm shares the metal and the wear
            orm[..., 0], orm2[..., 0] = ao_s, ao_r
            write(n, 'van_side_n.jpg'), write(orm, 'van_side_orm.jpg', 90), write(n2, 'van_rear_n.jpg'), write(orm2, 'van_rear_orm.jpg', 90)
        print('painted', k, flush=True)
