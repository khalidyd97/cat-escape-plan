"""Makes the pictures for the vet's room (assets/room/*.jpg) and the map of the picture sheet (atlas.json).

1. blender -b --factory-startup -P tools/build_room.py -- pictures <work folder>     (cat pictures for the posters)
2. python tools/make_room_textures.py <project folder> <work folder>
"""
import json, os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT, WORK = sys.argv[1], sys.argv[2]
PH = 'D:/cat escpae plan/art_source/polyhaven/'
TEX, OUT = ROOT + '/assets/tex/', ROOT + '/assets/room/'
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(5)


def load(path, size=None):
    im = Image.open(path).convert('RGB')
    if size: im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255


def save(name, a, q=92):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(OUT + name, quality=q)


def clouds(size, cells, seed=0, wrap=True):
    """Soft random patches, 0..1, without a visible edge when repeated."""
    r = np.random.default_rng(seed)
    out, amp, tot = np.zeros((size, size), np.float32), 1.0, 0.0
    while cells <= size // 4:
        g = r.random((cells, cells)).astype(np.float32)
        g = np.pad(g, 2, mode='wrap')
        big = cv2.resize(g, None, fx=size / cells, fy=size / cells, interpolation=cv2.INTER_CUBIC)
        o = int(2 * size / cells)
        out += big[o:o + size, o:o + size] * amp
        tot += amp; amp *= 0.5; cells *= 2
    return np.clip(out / tot, 0, 1)


def normals(height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(dx)])
    return n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


# ---------------------------------------------------------------- surfaces that repeat

def surfaces():
    # Wall tiles: the same photo, cleaner joints (this is still a clinic).
    a = load(TEX + 'long_white_tiles_a.jpg')
    grey = a.mean(2, keepdims=True)
    joint = np.clip((0.74 - grey) / 0.25, 0, 1)
    a = a * (1 - joint * 0.75) + np.array([0.60, 0.61, 0.59]) * joint * 0.75
    save('room_tile_a.jpg', a * np.array([0.985, 1.0, 1.0]))
    # Soft green paint on plaster, with the stains of the photo.
    p = load(TEX + 'plastered_wall_04_a.jpg')
    p = p / p.mean((0, 1)) - 1
    save('room_plaster_a.jpg', rgb('a9c2ae') * (1 + p * 0.85))
    # Ceiling: 60 cm mineral boards with small holes in white metal rails. 1.2 m wide.
    s = 1024
    h = np.zeros((s, s), np.float32); a = np.ones((s, s, 3), np.float32) * rgb('d9d8d0')
    holes = np.zeros((s, s), np.uint8)
    for _ in range(9000):
        x, y = rng.integers(0, s, 2); r = rng.integers(0, 2)
        cv2.ellipse(holes, (int(x), int(y)), (int(r) + 1, 1), float(rng.integers(0, 180)), 0, 360, 255, -1)
    ho = cv2.GaussianBlur(holes.astype(np.float32) / 255, (3, 3), 0)
    a *= (1 - 0.36 * ho)[..., None]; h -= ho * 0.4
    a *= (0.95 + 0.1 * clouds(s, 4, 3))[..., None]
    a[:512, :512] *= 0.965; a[512:, 512:] *= np.array([1.0, 0.985, 0.95])
    w = 11
    for k in (0, 512):
        for ax in (0, 1):
            i = np.arange(s); d = np.minimum((i - k) % s, (k - i) % s)
            line = (d <= w).astype(np.float32); edge = ((d > w) & (d <= w + 4)).astype(np.float32)
            L = np.tile(line, (s, 1)) if ax else np.tile(line, (s, 1)).T
            E = np.tile(edge, (s, 1)) if ax else np.tile(edge, (s, 1)).T
            a = a * (1 - L[..., None]) + np.array([0.90, 0.90, 0.88]) * L[..., None]
            a *= (1 - 0.35 * E)[..., None]
            h = np.maximum(h, L * 1.0)
    save('room_ceiling_a.jpg', a); save('room_ceiling_n.jpg', normals(cv2.GaussianBlur(h, (3, 3), 0), 1.2))
    # Floor: old vinyl squares, two colours, 30 cm each, 2.4 m wide.
    s, c = 2048, 256
    src = load(PH + 'grey_tiles/Diffuse.jpg'); sorm = load(PH + 'grey_tiles/arm.jpg')
    lum = src.mean(2); lum = lum / lum.mean()
    big = np.tile(cv2.resize(lum, (1024, 1024)), (2, 2))
    big = 0.55 * big + 0.45 * np.roll(np.rot90(big), 333, 0)
    r0 = np.tile(cv2.resize(sorm[..., 1], (1024, 1024)), (2, 2)); r0 = r0 / r0.mean()
    a = np.zeros((s, s, 3), np.float32); rough = np.zeros((s, s), np.float32); h = np.zeros((s, s), np.float32)
    light, dark = rgb('beb8a6'), rgb('64796d')
    for y in range(8):
        for x in range(8):
            base = (light if (x + y) % 2 == 0 else dark) * (1 + rng.normal(0, 0.028)) * (1 + rng.normal(0, 0.005, 3))
            t = clouds(c, 4, 100 + y * 8 + x)
            flow = cv2.GaussianBlur(rng.random((c, c)).astype(np.float32), (0, 0), 1.2 if x % 2 else 6, sigmaY=6 if x % 2 else 1.2)
            flow = (flow - flow.mean()) / (flow.std() + 1e-6)
            sl = np.s_[y * c:(y + 1) * c, x * c:(x + 1) * c]
            a[sl] = base * (1 + (t[..., None] - 0.5) * 0.10 + flow[..., None] * 0.018)
            rough[sl] = 0.30 + rng.normal(0, 0.025) + (t - 0.5) * 0.12
            h[sl] = rng.normal(0, 0.12)
            m = np.zeros((c, c), np.float32); m[2:-2, 2:-2] = 1
            m = cv2.GaussianBlur(m, (5, 5), 0)
            a[sl] *= (0.45 + 0.55 * m)[..., None]; rough[sl] += (1 - m) * 0.4; h[sl] -= (1 - m) * 1.5
    a *= (1 + (big - 1) * 0.8)[..., None]
    wear = clouds(s, 3, 9); a *= (0.9 + 0.16 * wear)[..., None]
    rough = rough * (1 + (r0 - 1) * 1.3) + (wear < 0.45) * 0.0 + (0.5 - wear) * 0.18
    scuff = np.zeros((s, s), np.uint8)
    for _ in range(46):
        x, y = rng.integers(60, s - 60, 2); ang = rng.random() * 6.28; L = rng.integers(20, 110)
        cv2.ellipse(scuff, (int(x), int(y)), (int(L), int(L * 0.4)), np.degrees(ang), 0, int(rng.integers(15, 50)), int(rng.integers(40, 130)), int(rng.integers(1, 4)))
    sc = cv2.GaussianBlur(scuff, (0, 0), 1.0).astype(np.float32) / 255
    a *= (1 - sc * 0.5)[..., None]; rough += sc * 0.25
    save('room_floor_a.jpg', a, 90)
    k = np.dstack([np.ones_like(rough), np.clip(rough, 0.12, 1), np.zeros_like(rough)])
    save('room_floor_orm.jpg', cv2.resize(k, (1024, 1024), interpolation=cv2.INTER_AREA))
    save('room_floor_n.jpg', normals(cv2.resize(cv2.GaussianBlur(h, (3, 3), 0), (1024, 1024)), 0.7))
    # Brushed stainless steel, 1 m wide.
    s = 1024
    n = rng.random((s, s)).astype(np.float32)
    line = cv2.GaussianBlur(np.tile(n, (1, 3)), (0, 0), 60, sigmaY=0.7)[:, s:2 * s]
    line = (line - line.mean()) / line.std()
    cl = clouds(s, 4, 21)
    v = 0.68 + line * 0.005 + (cl - 0.5) * 0.06
    save('room_steel_a.jpg', np.dstack([v * 0.985, v, v * 1.0]))
    r = 0.30 + line * 0.004 + (cl - 0.5) * 0.16
    for _ in range(60):
        x, y = rng.integers(0, s, 2); ang = rng.random() * 3.14; L = rng.integers(20, 160)
        cv2.line(r, (int(x), int(y)), (int(x + np.cos(ang) * L), int(y + np.sin(ang) * L)), 0.48, 1)
    save('room_steel_orm.jpg', np.dstack([np.ones_like(r), np.clip(r, 0.14, 1), np.ones_like(r) * 0.96]))


# ---------------------------------------------------------------- one sheet for all Poly Haven things

KIT = ['metal_office_desk', 'metal_stool_02', 'vintage_microscope', 'clipboard', 'multi_cleaner_bottle', 'WetFloorSign_01',
       'desk_lamp_arm_01', 'plastic_broom', 'cardboard_box_01', 'medical_box', 'medical_tape', 'chemistry_set',
       'industrial_wall_lamp', 'modular_metal_gutter', 'mounted_fluorescent_lights', 'steel_frame_shelves_01']


def kit():
    sheets = {k: np.zeros((2048, 2048, 3), np.float32) for k in ('a', 'n', 'orm')}
    for i, m in enumerate(KIT):
        y, x = i // 4 * 512, i % 4 * 512
        for k, f in (('a', 'diff'), ('n', 'nor_gl'), ('orm', 'arm')):
            t = load(f'{PH}{m}/textures/{m}_{f}_1k.jpg', 512)
            if m == 'metal_stool_02' and k == 'a': t = t * 0.9
            sheets[k][y:y + 512, x:x + 512] = t
    for k, v in sheets.items(): save(f'room_kit_{k}.jpg', v)


# ---------------------------------------------------------------- the picture sheet: posters, labels, screens and plain paints

F = 'C:/Windows/Fonts/'


def font(name, size):
    return ImageFont.truetype(F + name, size)


BOLD, REG, NARROW, SERIF = 'Carlito-Bold.ttf', 'Carlito-Regular.ttf', 'DejaVuSansCondensed-Bold.ttf', 'Caladea-Bold.ttf'


def words(d, xy, t, f, col, anchor='mm', gap=0):
    if gap:
        w = sum(d.textlength(c, f) + gap for c in t) - gap
        x = xy[0] - w / 2
        for c in t:
            d.text((x, xy[1]), c, font=f, fill=col, anchor='lm'); x += d.textlength(c, f) + gap
    else:
        d.text(xy, t, font=f, fill=col, anchor=anchor)


def fish(d, x, y, size, col, left):
    """A fish instead of a letter."""
    s = size / 2; k = -1 if left else 1
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((x + k * s * (1.0 - 1.62 * t), y - s * 0.46 * np.sin(np.pi * t ** 0.72) ** 0.9))
    pts += [(x - k * s * 0.98, y - s * 0.42), (x - k * s * 0.80, y), (x - k * s * 0.98, y + s * 0.42)]
    pts += [(px, 2 * y - py) for px, py in reversed(pts[:41])]
    d.polygon(pts, fill=col)
    d.polygon([(x + k * s * 0.15, y - s * 0.40), (x - k * s * 0.30, y - s * 0.62), (x - k * s * 0.22, y - s * 0.34)], fill=col)
    e = s * 0.075
    d.ellipse([x + k * s * 0.62 - e, y - s * 0.12 - e, x + k * s * 0.62 + e, y - s * 0.12 + e], fill='#f4f1e6')


def eye_chart():
    im = Image.new('RGB', (800, 1120), '#f3f0e6'); d = ImageDraw.Draw(im)
    d.rectangle([22, 22, 777, 1097], outline='#2b2b2d', width=4)
    y = 150
    for row, (n, s) in enumerate([(1, 250), (2, 180), (3, 130), (4, 96), (5, 72), (6, 52), (7, 38)]):
        gap = s * 1.55
        for i in range(n):
            fish(d, 400 + (i - (n - 1) / 2) * gap, y, s, '#17181a', (i * 7 + row * 3) % 5 < 2)
        d.text((70, y), str(row + 1), font=font(REG, 26), fill='#555555', anchor='mm')
        d.text((730, y), ['60', '36', '24', '18', '12', '9', '6'][row], font=font(REG, 26), fill='#555555', anchor='mm')
        if row == 4: d.rectangle([110, y + 46, 690, y + 54], fill='#2f8f58')
        if row == 5: d.rectangle([110, y + 38, 690, y + 46], fill='#c0392f')
        y = [150, 345, 505, 640, 755, 865, 965][min(row + 1, 6)]
    words(d, (400, 1040), 'FELINE VISION TEST  -  READ FROM 3 METRES', font(REG, 24), '#444444')
    return im


def brave():
    w, h = 896, 1280
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w * 0.52) / w, (yy - h * 0.40) / h)
    t = np.clip(1.15 - r * 1.35, 0, 1)[..., None]
    bg = rgb('1f5d63') * (1 - t) + rgb('e9b65c') * t
    im = Image.fromarray((bg * 255).astype(np.uint8))
    cat = Image.open(WORK + '/poster_cat.png').convert('RGBA')
    cat = cat.crop(cat.getbbox()); k = 1.36; cat = cat.resize((int(cat.width * k), int(cat.height * k)), Image.LANCZOS)
    a = np.asarray(cat).astype(np.float32) / 255
    # Printed look: warmer, more contrast, a touch of the background in the shadows.
    c = np.clip((a[..., :3] - 0.02) * 1.55, 0, 1) ** 0.86
    c = c * np.array([1.05, 1.0, 0.92]) + (1 - c) * np.array([0.02, 0.06, 0.075])
    cat = Image.fromarray((np.dstack([np.clip(c, 0, 1), a[..., 3]]) * 255).astype(np.uint8), 'RGBA')
    im.paste(cat, (w // 2 - int(cat.width * 0.55), 215), cat)
    g = np.asarray(im).astype(np.float32) / 255
    f = np.clip((yy - h * 0.70) / (h * 0.2), 0, 1)[..., None] * 0.93
    g = g * (1 - f) + rgb('143f45') * f
    im = Image.fromarray((g * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    words(d, (w / 2, 1010), 'BE BRAVE', font('BRITANIC.TTF' if os.path.exists(F + 'BRITANIC.TTF') else BOLD, 178), '#fbf3df')
    d.rectangle([w / 2 - 60, 1094, w / 2 + 60, 1099], fill='#e9b65c')
    words(d, (w / 2, 1142), 'It is only a small jab.', font(REG, 54), '#f0e3c4')
    out = Image.new('RGB', (w, h), '#f4efe2'); m = 34
    out.paste(im.resize((w - 2 * m, h - 2 * m), Image.LANCZOS), (m, m))
    return out


def anatomy():
    w, h = 1280, 896
    im = Image.new('RGB', (w, h), '#efe7d2'); d = ImageDraw.Draw(im)
    cat = Image.open(WORK + '/side_cat.png').convert('RGBA').transpose(Image.FLIP_LEFT_RIGHT).resize((1000, 700), Image.LANCZOS)
    a = np.asarray(cat).astype(np.float32) / 255
    g = a[..., :3].mean(2, keepdims=True)
    ink = np.clip(rgb('d9b796') * (0.62 + g * 0.75), 0, 1)
    al = cv2.GaussianBlur((a[..., 3] > 0.5).astype(np.float32), (3, 3), 0)
    ox, oy = 140, 66
    im.paste(Image.fromarray((np.dstack([ink, al]) * 255).astype(np.uint8), 'RGBA'), (ox, oy), Image.fromarray((al * 255).astype(np.uint8)))
    edge = cv2.morphologyEx((al > 0.5).astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((4, 4), np.uint8)) * 255
    im.paste(Image.new('RGB', cat.size, '#6b4a34'), (ox, oy), Image.fromarray(edge))
    o = Image.new('RGBA', (w, h), (0, 0, 0, 0)); q = ImageDraw.Draw(o)
    def P(x, y): return (ox + x, oy + y + 82)
    def blob(pts, col, line=(90, 40, 30, 255)):
        p = np.array([P(*k) for k in pts], np.float32)
        # smooth closed curve through the points
        n = len(p); c = []
        for i in range(n):
            a0, a1, a2, a3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
            for t in np.linspace(0, 1, 9)[:-1]:
                c.append(tuple(0.5 * ((2 * a1) + (-a0 + a2) * t + (2 * a0 - 5 * a1 + 4 * a2 - a3) * t * t + (-a0 + 3 * a1 - 3 * a2 + a3) * t ** 3)))
        q.polygon(c, fill=col); q.line(c + [c[0]], fill=line, width=3)
    # Backbone and ribs
    spine = [(118, 188), (150, 200), (200, 212), (300, 210), (400, 212), (500, 214), (600, 206), (690, 196), (770, 196), (815, 170)]
    for i in range(46):
        t = i / 45 * (len(spine) - 1); j = min(int(t), len(spine) - 2); f = t - j
        x = spine[j][0] * (1 - f) + spine[j + 1][0] * f; y = spine[j][1] * (1 - f) + spine[j + 1][1] * f
        q.rounded_rectangle([*P(x - 7, y - 9), *P(x + 7, y + 11)], 5, fill=(245, 238, 215, 235), outline=(120, 90, 60, 255), width=2)
    blob([(210, 300), (230, 240), (300, 226), (372, 236), (390, 280), (340, 312), (260, 330)], (214, 120, 118, 225))   # lung
    blob([(236, 318), (262, 290), (300, 298), (306, 330), (270, 346)], (176, 38, 42, 240))                               # heart
    blob([(384, 322), (392, 250), (440, 236), (468, 270), (450, 318), (416, 334)], (134, 60, 44, 235))                     # liver
    blob([(456, 318), (470, 262), (520, 256), (536, 292), (506, 322)], (224, 158, 96, 240))                               # stomach
    blob([(520, 246), (548, 230), (580, 240), (570, 262), (536, 264)], (150, 66, 60, 240))                                # kidney
    for k in range(5):
        y0 = 282 + k * 9; q.arc([*P(530 + k * 3, y0 - 20), *P(650 - k * 2, y0 + 26)], 10 + k * 25, 300 + k * 10, fill=(206, 130, 118, 255), width=11)
        q.arc([*P(530 + k * 3, y0 - 20), *P(650 - k * 2, y0 + 26)], 10 + k * 25, 300 + k * 10, fill=(232, 170, 156, 255), width=6)
    for k in range(9):
        x = 214 + k * 20; q.arc([*P(x - 26, 208), *P(x + 34, 352)], 95, 265, fill=(245, 238, 215, 235), width=5)
    im.paste(o, (0, 0), o)
    f = font(REG, 30); num = font(BOLD, 28)
    marks = [((270, 316), (330, 690), '1'), ((300, 250), (330, 90), '2'), ((426, 290), (470, 90), '3'), ((500, 290), (600, 690), '4'), ((552, 246), (640, 90), '5'), ((595, 300), (730, 690), '6'), ((690, 198), (800, 90), '7')]
    for (x, y), (tx, ty), n in marks:
        d.line([P(x, y), (tx, ty)], fill='#3a332a', width=2); d.ellipse([tx - 21, ty - 21, tx + 21, ty + 21], fill='#efe7d2', outline='#3a332a', width=2)
        d.text((tx, ty), n, font=num, fill='#3a332a', anchor='mm')
    words(d, (w / 2, 42), 'THE DOMESTIC CAT', font(SERIF, 46), '#4a3426', gap=5)
    for i, t in enumerate(['1 Heart', '2 Lungs', '3 Liver', '4 Stomach', '5 Kidney', '6 Bowel', '7 Backbone']):
        d.text((110 + (i % 4) * 280, 772 + i // 4 * 48), t, font=f, fill='#3a332a')
    d.rectangle([14, 14, w - 15, h - 15], outline='#8a6a4a', width=3)
    y = np.linspace(0, 1, h)[:, None, None]; a = np.asarray(im).astype(np.float32) * (0.94 + 0.08 * clouds(1280, 4, 8)[:h, :w, None])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def clock():
    s = 640; im = Image.new('RGB', (s, s), '#f5f3ec'); d = ImageDraw.Draw(im); c = s / 2
    for i in range(60):
        a = i / 60 * 2 * np.pi; r0 = 0.86 if i % 5 else 0.80; q = 3 if i % 5 else 10
        d.line([(c + np.sin(a) * c * r0, c - np.cos(a) * c * r0), (c + np.sin(a) * c * 0.92, c - np.cos(a) * c * 0.92)], fill='#1d1d1f', width=q)
    for i in range(12):
        a = (i + 1) / 12 * 2 * np.pi
        d.text((c + np.sin(a) * c * 0.65, c - np.cos(a) * c * 0.65), str(i + 1), font=font(BOLD, 74), fill='#1d1d1f', anchor='mm')
    for ang, L, wd, col in [((18 + 52 / 60) / 12 * 2 * np.pi, 0.46, 17, '#1d1d1f'), (52 / 60 * 2 * np.pi, 0.72, 11, '#1d1d1f'), (2.1, 0.78, 4, '#b3261e')]:
        d.line([(c - np.sin(ang) * c * 0.12, c + np.cos(ang) * c * 0.12), (c + np.sin(ang) * c * L, c - np.cos(ang) * c * L)], fill=col, width=wd)
    d.ellipse([c - 16, c - 16, c + 16, c + 16], fill='#1d1d1f')
    return im


def label(i):
    """Labels of invented medicines."""
    names = ['PURRACETAM', 'FELIDOL 50', 'WHISKERIN', 'CALMOCAT', 'PAWSEPTIC', 'MEOWXICAM', 'FURALGIN', 'NAPSODINE']
    small = ['tablets 250 mg', 'oral drops 30 ml', 'eye gel 15 g', 'calming syrup', 'skin wash 500 ml', 'suspension', 'solution 100 ml', 'capsules']
    cols = ['#1f6fb2', '#c23b3b', '#2d8a6a', '#7a4ea3', '#d7812a', '#137f8c', '#45536b', '#b4456f']
    w, h = 512, 320; im = Image.new('RGB', (w, h), '#f7f6f1'); d = ImageDraw.Draw(im); c = cols[i]
    if i % 3 == 0: d.rectangle([0, 0, w, 96], fill=c); words(d, (w / 2, 50), names[i], font(BOLD, 74), '#ffffff')
    elif i % 3 == 1:
        d.rectangle([0, 0, 74, h], fill=c); d.text((96, 62), names[i], font=font(BOLD, 66), fill=c, anchor='lm')
    else: d.polygon([(0, h), (w, h), (w, h - 130), (0, h - 60)], fill=c); words(d, (w / 2, 56), names[i], font(BOLD, 70), '#222222')
    d.text((100, 130), small[i], font=font(REG, 44), fill='#333333', anchor='lm')
    for k in range(3): d.rectangle([100, 172 + k * 20, 330 - k * 38, 180 + k * 20], fill='#9a9a98')
    for k in range(26):
        if rng.random() < 0.65: d.rectangle([370 + k * 4, 170, 372 + k * 4 + int(rng.random() * 2), 236], fill='#222222')
    d.text((100, 288), 'FOR CATS ONLY', font=font(BOLD, 32), fill='#ffffff' if i % 3 == 2 else '#555555', anchor='lm')
    return im


def screen():
    w, h = 640, 480; im = Image.new('RGB', (w, h), '#0f3b57'); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 40], fill='#d8dde2'); d.text((14, 20), 'Patient file', font=font(BOLD, 26), fill='#22303a', anchor='lm')
    d.rectangle([18, 58, 410, 462], fill='#eef2f4'); d.rectangle([426, 58, 622, 250], fill='#eef2f4')
    d.text((34, 86), 'BISCUIT', font=font(BOLD, 40), fill='#1c2b36', anchor='lm')
    for i, t in enumerate(['Species: cat', 'Colour: orange', 'Weight: 5.4 kg', 'Mood: suspicious', 'Bites: yes', 'Escapes: 3']):
        d.text((34, 134 + i * 36), t, font=font(REG, 30), fill='#33424d', anchor='lm')
    d.rectangle([34, 366, 250, 408], fill='#c0392f'); d.text((142, 387), 'NEEDS CONE', font=font(BOLD, 28), fill='white', anchor='mm')
    fish(d, 524, 154, 150, '#8fa7b5', True)
    for i in range(6): d.rectangle([426, 270 + i * 32, 622 - (i * 37) % 80, 288 + i * 32], fill='#5d8299')
    return im


def keyboard():
    w, h = 640, 220; im = Image.new('RGB', (w, h), '#cfcabb'); d = ImageDraw.Draw(im)
    for r in range(5):
        x = 14 + r * 7
        while x < w - 40:
            k = 34 if r < 4 or x < 150 or x > 430 else 270
            d.rounded_rectangle([x, 14 + r * 40, x + k, 14 + r * 40 + 33], 5, fill='#e8e4d6', outline='#a9a493', width=2); x += k + 5
    return im


def paper(i):
    w, h = 362, 512; im = Image.new('RGB', (w, h), ['#f7f5ee', '#f3eed8', '#e9f0f3'][i]); d = ImageDraw.Draw(im)
    d.text((26, 40), ['Treatment plan', 'Appointments', 'Lab results'][i], font=font(BOLD, 34), fill='#2a3138', anchor='lm')
    for k in range(17):
        y = 80 + k * 24; d.line([26, y + 12, w - 26, y + 12], fill='#c9cbc8', width=1)
        if rng.random() < 0.75: d.line([26, y, 26 + int(rng.integers(90, 290)), y], fill='#56606a', width=4)
    return im


def calendar():
    w, h = 400, 560; im = Image.new('RGB', (w, h), '#f7f5ee'); d = ImageDraw.Draw(im)
    s = load(PH + 'plastered_wall_04/Diffuse.jpg', 400)[:230]
    g = np.linspace(1, 0, 230)[:, None, None]
    sky = rgb('7fb2cf') * g + rgb('f0d9a8') * (1 - g); im.paste(Image.fromarray((np.broadcast_to(sky, (230, 400, 3)) * 255).astype(np.uint8)), (0, 0))
    d.polygon([(0, 230), (0, 150), (90, 100), (180, 160), (270, 90), (400, 170), (400, 230)], fill='#4f7f6a'); d.polygon([(0, 230), (0, 195), (200, 160), (400, 210), (400, 230)], fill='#3a6450')
    words(d, (200, 262), 'SEPTEMBER', font(BOLD, 40), '#b03a2e')
    for i in range(30):
        x, y = 38 + (i + 1) % 7 * 54, 306 + (i + 1) // 7 * 48
        d.text((x, y), str(i + 1), font=font(REG, 30), fill='#b03a2e' if (i + 1) % 7 == 6 else '#30353a', anchor='mm')
    d.ellipse([38 + 4 * 54 - 24, 306 + 2 * 48 - 24, 38 + 4 * 54 + 24, 306 + 2 * 48 + 24], outline='#c0392f', width=4)
    return im


def sign():
    """The lit sign outside."""
    w, h = 2000, 400; im = Image.new('RGB', (w, h), '#f6f0de'); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, h], fill='#f6f0de'); d.rectangle([0, h - 46, w, h], fill='#127a68')
    x, y = 210, 178
    d.rounded_rectangle([x - 128, y - 128, x + 128, y + 128], 40, fill='#127a68')
    d.ellipse([x - 62, y - 14, x + 62, y + 92], fill='#f6f0de')
    for dx, dy, r in [(-82, -20, 25), (-34, -70, 28), (34, -70, 28), (82, -20, 25)]: d.ellipse([x + dx - r, y + dy - r * 1.25, x + dx + r, y + dy + r * 1.25], fill='#f6f0de')
    words(d, (1160, 186), 'VET CLINIC', font(BOLD, 330), '#127a68', gap=14)
    return im.point(lambda v: int((v / 255) ** 1.25 * 255 * 0.60))      # it glows, so the paint itself is darker


def bag():
    w, h = 400, 560; im = Image.new('RGB', (w, h), '#245a83'); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 60], fill='#f0b63c'); d.ellipse([50, 250, 350, 520], fill='#f3ead2'); fish(d, 200, 390, 230, '#d9772b', False)
    words(d, (200, 130), 'CRUNCHY', font(BOLD, 84), '#ffffff'); words(d, (200, 200), 'diet biscuits', font(REG, 50), '#f0d9a0')
    return im


def notice(i):
    w, h = 400, 280
    im = Image.new('RGB', (w, h), ['#1f6f5c', '#f4d24a', '#f4f2ea'][i]); d = ImageDraw.Draw(im)
    if i == 0: words(d, (200, 100), 'WAITING', font(BOLD, 82), 'white'); words(d, (200, 185), 'ROOM', font(BOLD, 82), 'white')
    if i == 1: words(d, (200, 86), 'PLEASE KEEP', font(BOLD, 58), '#1d1d1f'); words(d, (200, 150), 'YOUR CAT IN', font(BOLD, 58), '#1d1d1f'); words(d, (200, 214), 'ITS CARRIER', font(BOLD, 58), '#1d1d1f')
    if i == 2:
        words(d, (200, 40), 'WASH YOUR HANDS', font(BOLD, 40), '#1f6fb2')
        for k in range(3): d.ellipse([40 + k * 115, 86, 130 + k * 115, 176], outline='#1f6fb2', width=6); d.rectangle([44 + k * 115, 200, 126 + k * 115, 210], fill='#999999'); d.rectangle([54 + k * 115, 222, 116 + k * 115, 230], fill='#999999')
    return im


def socket(i):
    im = Image.new('RGB', (160, 160), '#efece2'); d = ImageDraw.Draw(im)
    d.rounded_rectangle([5, 5, 154, 154], 12, outline='#c9c6bb', width=3)
    if i == 0:
        d.ellipse([28, 28, 132, 132], fill='#e2dfd4', outline='#b9b6aa', width=3)
        for x in (58, 102): d.ellipse([x - 8, 72, x + 8, 88], fill='#2a2a2a')
    else: d.rectangle([42, 30, 118, 130], fill='#f6f3ea', outline='#bdbab0', width=3); d.line([42, 80, 118, 80], fill='#cfccc2', width=2)
    return im


def vent():
    im = Image.new('RGB', (320, 320), '#dcdbd4'); d = ImageDraw.Draw(im)
    for i in range(11): d.rectangle([24, 26 + i * 25, 296, 38 + i * 25], fill='#3b3c3c'); d.rectangle([24, 38 + i * 25, 296, 42 + i * 25], fill='#f0efe9')
    return im


def grille():
    """The outside of a pet carrier or a cage door seen from far away."""
    im = Image.new('RGB', (200, 200), '#2a2c2e'); d = ImageDraw.Draw(im)
    for i in range(6): d.rectangle([10 + i * 32, 0, 18 + i * 32, 200], fill='#b9bdc0')
    for i in range(3): d.rectangle([0, 20 + i * 75, 200, 28 + i * 75], fill='#b9bdc0')
    return im


# name: colour, roughness, metal
PAINT = {
    'white': ('e6e5df', .34, 0), 'cream': ('d8cfb8', .42, 0), 'pale': ('bfc4c3', .40, 0), 'grey': ('80868a', .42, 0), 'dark': ('3a3d42', .45, 0),
    'black': ('17181a', .50, 0), 'teal': ('2f7d78', .38, 0), 'sage': ('8fa996', .45, 0), 'navy': ('26364f', .5, 0), 'red': ('a8322b', .35, 0),
    'yellow': ('d9ac2e', .4, 0), 'orange': ('c8672a', .4, 0), 'blue': ('2d6ea3', .35, 0), 'amber': ('3f1c08', .10, 0), 'top': ('6f7a7a', .30, 0),
    'chrome': ('dcdee0', .12, 1), 'alu': ('b4b7ba', .36, 1), 'brass': ('b08d4a', .28, 1), 'pink': ('c98f97', .7, 0), 'mat': ('2f4f58', .72, 0),
    'paper': ('efece2', .85, 0), 'cotton': ('f3f2ee', .95, 0), 'card': ('a98359', .85, 0), 'frame': ('dedcd2', .5, 0),
    'cool': ('eef6ff', .6, 0), 'warm': ('ffe2b0', .6, 0), 'green': ('5fd07a', .6, 0), 'oak': ('a9794a', .45, 0), 'frost': ('7f918c', .4, 0),
}


def prints():
    size = 4096
    items = {'eye_chart': eye_chart(), 'brave': brave(), 'anatomy': anatomy(), 'sign': sign(), 'clock': clock(), 'screen': screen(), 'keyboard': keyboard(),
             'calendar': calendar(), 'bag': bag(), 'vent': vent(), 'grille': grille(), 'socket': socket(0), 'switch': socket(1)}
    for i in range(8): items[f'label{i}'] = label(i)
    for i in range(3): items[f'paper{i}'] = paper(i); items[f'notice{i}'] = notice(i)
    rough = {k: .55 for k in items}
    for k in ('eye_chart', 'brave', 'clock', 'sign', 'screen'): rough[k] = .28
    metal = {}
    for i, (k, (c, r, m)) in enumerate(PAINT.items()):
        n = 192; cl = clouds(n, 3, 50 + i); fine = rng.normal(0, 1, (n, n)).astype(np.float32)
        a = rgb(c) * (1 + (cl[..., None] - 0.5) * 0.05 + fine[..., None] * 0.005)
        if k == 'oak':
            g = cv2.GaussianBlur(rng.random((n, n)).astype(np.float32), (0, 0), 20, sigmaY=0.9); g = (g - g.mean()) / g.std(); a = rgb(c) * (1 + g[..., None] * 0.10)
        if k == 'top': a = rgb(c) * (1 + cv2.GaussianBlur(fine, (0, 0), 0.8)[..., None] * 0.10)
        items[k] = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)); rough[k] = r + (cl - 0.5) * 0.16; metal[k] = m
    sheet = np.ones((size, size, 3), np.float32) * 0.5; orm = np.ones((size, size, 3), np.float32) * np.array([1, .5, 0], np.float32)
    x = y = line = 8; rects = {}
    for k in sorted(items, key=lambda k: -items[k].height):
        im = items[k]; w, h = im.size
        if x + w + 16 > size: x, y, line = 8, y + line + 16, 0
        assert y + h < size, 'sheet full at ' + k
        a = np.asarray(im).astype(np.float32) / 255
        p = 8; sheet[y - p:y + h + p, x - p:x + w + p] = np.pad(a, ((p, p), (p, p), (0, 0)), mode='edge')
        r = rough[k]; r = np.pad(r, p, mode='edge') if isinstance(r, np.ndarray) else r
        orm[y - p:y + h + p, x - p:x + w + p, 1] = r; orm[y - p:y + h + p, x - p:x + w + p, 2] = metal.get(k, 0)
        rects[k] = [x / size, 1 - (y + h) / size, (x + w) / size, 1 - y / size]     # u0, v0, u1, v1 with v upwards
        x += w + 16; line = max(line, h)
    print('sheet used to row', y + line)
    half = lambda a: cv2.resize(a, (2048, 2048), interpolation=cv2.INTER_AREA)
    save('room_print_a.jpg', half(sheet), 93); save('room_print_orm.jpg', cv2.resize(orm, (1024, 1024), interpolation=cv2.INTER_AREA))
    json.dump({'print': rects, 'kit': KIT}, open(WORK + '/atlas.json', 'w'), indent=1)


def window():
    """The big pane: nearly clear, with dust in the corners, wiping marks and paw prints low down."""
    w, h = 1024, 640
    r = np.random.default_rng(12)
    a = np.zeros((h, w), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    a += np.exp(-edge / 34) * 0.16 * (0.5 + clouds(1024, 6, 31)[:h, :w])
    wipe = np.zeros((h, w), np.uint8)
    for _ in range(70):
        x, y = r.integers(0, w), r.integers(0, h); q = r.integers(80, 260)
        cv2.ellipse(wipe, (int(x), int(y)), (int(q), int(q * 0.5)), float(r.integers(-30, 30)), 190, 340, int(r.integers(20, 90)), int(r.integers(4, 26)))
    a += cv2.GaussianBlur(wipe, (0, 0), 5).astype(np.float32) / 255 * 0.10 * clouds(1024, 5, 33)[:h, :w]
    paw = np.zeros((h, w), np.uint8)
    for x, y in ((420, 560), (470, 530), (640, 575), (612, 520)):
        cv2.ellipse(paw, (x, y), (9, 7), 0, 0, 360, 200, -1)
        for dx, dy in ((-11, -9), (-4, -14), (5, -14), (12, -9)): cv2.circle(paw, (x + dx, y + dy), 3, 180, -1)
    a += cv2.GaussianBlur(paw, (0, 0), 1.6).astype(np.float32) / 255 * 0.16
    a = np.clip(a + 0.015, 0, 0.5)
    Image.fromarray((np.dstack([np.full((h, w), .86), np.full((h, w), .90), np.full((h, w), .90), a]) * 255).astype(np.uint8), 'RGBA').save(OUT + 'room_window_a.png')
    save('room_window_orm.jpg', np.dstack([np.ones((h, w)), np.clip(0.04 + a * 1.6, 0, 1), np.zeros((h, w))]))


surfaces(); kit(); prints(); window()
print(sorted(os.listdir(OUT)))
