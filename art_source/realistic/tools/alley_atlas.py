"""Packs the small textures of the alley into three big pictures, so one street piece needs few materials.
python tools/alley_atlas.py <polyhaven folder> <rooms folder> <out folder>
kit   4096: doors, windows, garage and stone trims of the two building kits, also repainted
props 4096: lamps, bins, boxes, shutters, posters, cloth ...
glass 2048: rooms behind windows, the VET sign, bulbs (colour + glow)
Writes cells.json: name -> [picture, u0, v0, size]; a model's own uv becomes u0 + uv * size."""
import json, os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

SRC, ROOMS, OUT = [a.rstrip('/\\') + '/' for a in sys.argv[1:4]]
os.makedirs(OUT, exist_ok=True)
cells = {}


def tex(folder, stem):
    """Colour, normal and shade/roughness/metal of one source texture, 0..1 floats."""
    p = f'{SRC}{folder}/textures/{stem}'
    if os.path.exists(f'{SRC}{folder}/Diffuse.jpg'): fs = [f'{SRC}{folder}/{n}.jpg' for n in ('Diffuse', 'nor_gl', 'arm')]
    else: fs = [f'{p}_diff_1k.jpg', f'{p}_nor_gl_1k.jpg', f'{p}_arm_1k.jpg']
    r = []
    for i, f in enumerate(fs):
        if os.path.exists(f): r.append(np.asarray(Image.open(f).convert('RGB').resize((1024, 1024), Image.LANCZOS), np.float32) / 255)
        else: r.append(np.full((1024, 1024, 3), [(.5, .5, .5), (.5, .5, 1), (1, .7, 0)][i], np.float32))
    return r


def flat(img, rough=.8, metal=0.0):
    a = np.asarray(img.convert('RGB').resize((1024, 1024), Image.LANCZOS), np.float32) / 255
    return [a, np.full_like(a, (.5, .5, 1)), np.full_like(a, (1, rough, metal))]


def repaint(t, colour, strength=1.0, mask=None):
    """New paint: keeps the light and dark marks of the old one."""
    a, n, o = [x.copy() for x in t]
    g = a.mean(2, keepdims=True); m = np.median(g)
    new = np.clip(np.array(colour, np.float32) * (1 + (g - m) * (1.1 if m > .3 else 2.2) / max(m, .3)), 0, 1)
    k = np.float32(strength) if mask is None else (mask(a) * strength)[..., None]
    return [a * (1 - k) + new * k, n, o]


def pack(name, size, items):
    """items: (cell name, texture, cell size). Big cells must come first. A border of repeated pixels stops bleeding."""
    pics = [np.zeros((size, size, 3), np.float32) for _ in range(3)]; pics[1][:] = (.5, .5, 1); pics[2][:] = (1, .8, 0)
    used = np.zeros((size // 512, size // 512), bool)
    for cell, t, s in items:
        k = s // 512
        for y in range(0, size // 512, k):
            for x in range(0, size // 512, k):
                if not used[y:y + k, x:x + k].any(): break
            else: continue
            break
        else: raise SystemExit('atlas is full at ' + cell)
        used[y:y + k, x:x + k] = True
        b = s // 64; inner = s - 2 * b
        for p, img in zip(pics, t):
            im = cv2.resize(img, (inner, inner), interpolation=cv2.INTER_AREA)
            p[y * 512:y * 512 + s, x * 512:x * 512 + s] = np.pad(im, ((b, b), (b, b), (0, 0)), mode='wrap')
        cells[cell] = [name, (x * 512 + b) / size, 1 - (y * 512 + b + inner) / size, inner / size]
    for p, e in zip(pics, ('a', 'n', 'orm')):
        Image.fromarray((np.clip(p, 0, 1) * 255 + .5).astype(np.uint8)).save(f'{OUT}{name}_{e}.jpg', quality=90, subsampling=0)


def font(size, bold=True):
    return ImageFont.truetype('C:/Windows/Fonts/' + ('arialbd.ttf' if bold else 'arial.ttf'), size)


def centred(d, x, y, s, f, fill): d.text((x - d.textlength(s, font=f) / 2, y), s, font=f, fill=fill)


# ---------------------------------------------------------------- building kits
F, A = 'modular_factory_facade', 'modular_urban_apartments_facade'
doors, garage, objects = tex(F, F + '_doors'), tex(F, F + '_garage'), tex(A, A + '_objects')
trim2 = tex(A, A + '_trim_02'); trim1 = tex(A, A + '_trim_01'); win = tex(F, F + '_windows')
cream = lambda a: (np.clip((a[..., 0] - a[..., 2]) * 9, 0, 1) * (a.mean(2) > .42))           # the painted parts of the steel doors
salmon = lambda a: np.clip((a[..., 0] - a[..., 2] - .06) * 9, 0, 1)
steel = lambda a: np.clip((a.mean(2) - .45) * 8, 0, 1)
pack('kit', 4096, [(n, t, 1024) for n, t in [
    ('f_doors', doors), ('f_doors_green', repaint(doors, (.16, .27, .22), .95, cream)), ('f_doors_red', repaint(doors, (.38, .12, .09), .95, cream)),
    ('f_garage', garage), ('f_garage_blue', repaint(garage, (.27, .36, .42), .85, steel)), ('f_garage_rust', repaint(garage, (.42, .28, .2), .7, steel)),
    ('f_trim', tex(F, F + '_trim_01')), ('f_windows', win), ('f_windows_dark', repaint(win, (.1, .13, .12), .9, steel)),
    ('a_objects', objects), ('a_objects_white', repaint(objects, (.9, .89, .84))), ('a_objects_green', repaint(objects, (.13, .2, .17))),
    ('a_trim1', trim1), ('a_trim1_grey', repaint(trim1, (.55, .52, .47), 1, salmon)), ('a_trim2', trim2), ('a_trim2_white', repaint(trim2, (.84, .82, .76)))]])

# ---------------------------------------------------------------- posters and cloth
rnd = np.random.default_rng(4)
paper = Image.new('RGB', (1024, 1024), (205, 198, 180)); d = ImageDraw.Draw(paper)
# LOST CAT, 0..512 x 0..700
d.rectangle((0, 0, 511, 699), fill=(232, 226, 208)); centred(d, 256, 26, 'LOST CAT', font(94), (30, 28, 28))
cat = Image.open(ROOMS + 'src_cat.png').convert('RGB') if os.path.exists(ROOMS + 'src_cat.png') else Image.new('RGB', (360, 340), (190, 110, 50))
paper.paste(cat.resize((380, 360)), (66, 150))
centred(d, 256, 532, 'Orange. Very fast.', font(40), (40, 36, 36)); centred(d, 256, 584, 'Does NOT like the vet.', font(36, False), (40, 36, 36))
for i in range(8):
    d.line((i * 64, 640, i * 64, 699), fill=(120, 115, 100), width=2)
# gig poster
d.rectangle((512, 0, 1023, 699), fill=(176, 58, 40)); d.ellipse((600, 90, 936, 426), fill=(236, 190, 96))
for i in range(9): d.rectangle((512, 250 + i * 22, 1023, 254 + i * 22 + i), fill=(176, 58, 40))
centred(d, 768, 470, 'SUNSET', font(104), (240, 214, 160)); centred(d, 768, 575, 'ALLEY JAZZ  -  EVERY FRIDAY', font(30), (240, 214, 160))
# small signs
d.rectangle((0, 700, 511, 859), fill=(226, 222, 212)); d.rectangle((10, 710, 501, 849), outline=(170, 30, 26), width=8)
centred(d, 256, 728, 'NO PARKING', font(66), (170, 30, 26)); centred(d, 256, 800, 'DOOR IN USE DAY AND NIGHT', font(29), (170, 30, 26))
d.rectangle((512, 700, 1023, 859), fill=(24, 60, 48)); centred(d, 768, 722, 'DELIVERIES', font(64), (226, 214, 180)); centred(d, 768, 796, 'PLEASE RING THE BELL', font(32), (226, 214, 180))
d.rectangle((0, 860, 511, 1023), fill=(214, 170, 40)); centred(d, 256, 880, 'BEWARE', font(76), (26, 24, 22)); centred(d, 256, 960, 'OF THE CAT', font(44), (26, 24, 22))
d.rectangle((512, 860, 1023, 1023), fill=(40, 52, 78)); centred(d, 768, 878, '24', font(110), (230, 226, 214))
p = np.asarray(paper, np.float32) / 255
yy, xx = np.mgrid[0:1024, 0:1024] / 1024
blot = cv2.resize(rnd.random((24, 24)).astype(np.float32), (1024, 1024), interpolation=cv2.INTER_CUBIC) * .6 + cv2.resize(rnd.random((90, 90)).astype(np.float32), (1024, 1024), interpolation=cv2.INTER_CUBIC) * .4
p = p * (.8 + .2 * blot[..., None]) * np.array([1, .97, .9])
posters = flat(Image.fromarray((np.clip(p, 0, 1) * 255).astype(np.uint8)), .85)

cl = np.zeros((1024, 1024, 3), np.float32)
weave = tex('waffle_pique_cotton', '')[0].mean(2); weave = weave / weave.mean()
cols = [(.72, .7, .66), (.66, .2, .14), (.2, .31, .42), (.72, .56, .3), (.44, .5, .38), (.62, .42, .42), (.7, .7, .68), (.24, .24, .27)]
for i, c in enumerate(cols):
    y, x = i // 4 * 512, i % 4 * 256; t = np.ones((512, 256, 1), np.float32) * np.array(c, np.float32)
    s = np.arange(512)
    if i in (0, 2): t[(s // 22) % 2 == 0] = np.array([(.3, .4, .55), (.62, .62, .6)][i // 2])     # stripes
    if i == 6: t[:, (np.arange(256) // 32) % 2 == 0] *= np.array((.8, .5, .5)); t[(s // 32) % 2 == 0] *= np.array((.8, .5, .5))
    cl[y:y + 512, x:x + 256] = t
cl *= np.clip(weave, .8, 1.15)[..., None]
cloth = [cl, tex('waffle_pique_cotton', '')[1], np.full_like(cl, (1, .95, 0))]

# A leaf sheet: 4 greens side by side, a lighter vein down the middle of each.
lf = np.zeros((1024, 1024, 3), np.float32)
for i, c in enumerate([(.17, .23, .09), (.23, .29, .12), (.12, .18, .08), (.40, .26, .12)]):
    u = np.abs(np.linspace(-1, 1, 256))[None, :]; v = np.linspace(0, 1, 1024)[:, None]
    vein = np.exp(-(u * 14) ** 2) * .35 + .12 * (np.sin((v * 14 + u * 3) * 6.283) > .93)
    lf[:, i * 256:i * 256 + 256] = (np.array(c, np.float32) * (1 + vein + .25 * (blot[:, i * 256:i * 256 + 256] - .5))[..., None])
leaf = [lf, np.full_like(lf, (.5, .5, 1)), np.full_like(lf, (1, .55, 0))]

# Plain paints: 4 x 4 colours. cable black, dark iron, galvanised, white plastic / brass, red paint, lead, timber / tile terracotta ...
pl, po = np.zeros((1024, 1024, 3), np.float32), np.zeros((1024, 1024, 3), np.float32)
PLAIN = {'cable': ((.02, .02, .022), .6, 0), 'iron': ((.07, .07, .075), .55, .4), 'zinc': ((.48, .49, .5), .45, .8), 'plastic': ((.6, .59, .55), .5, 0),
         'terracotta': ((.42, .2, .12), .85, 0), 'red': ((.4, .06, .04), .45, 0), 'lead': ((.2, .2, .21), .7, .2), 'timber': ((.2, .13, .08), .8, 0),
         'steel': ((.55, .55, .56), .3, 1), 'soot': ((.04, .038, .036), .95, 0), 'teal': ((.09, .3, .28), .5, 0), 'cream': ((.66, .6, .48), .7, 0),
         'roof': ((.13, .12, .115), .9, 0), 'green': ((.08, .16, .11), .5, 0), 'white': ((.75, .75, .73), .6, 0), 'brass': ((.45, .32, .14), .35, 1)}
for i, (n, (c, r, m)) in enumerate(PLAIN.items()):
    y, x = i // 4 * 256, i % 4 * 256; k = (.88 + .24 * blot[y:y + 256, x:x + 256])[..., None]
    pl[y:y + 256, x:x + 256] = np.array(c, np.float32) * k; po[y:y + 256, x:x + 256] = (1, r, m)
plain = [pl, np.full_like(pl, (.5, .5, 1)), po]

# ---------------------------------------------------------------- props
def aircon(kind):
    a, n, o = tex('exterior_aircon_unit', f'exterior_aircon_unit_{kind}02')
    f = f'{SRC}exterior_aircon_unit/textures/exterior_aircon_unit_' + ('rusted_02' if kind else '01') + '_opacity_1k.jpg'
    k = np.asarray(Image.open(f).convert('L').resize((1024, 1024)), np.float32)[..., None] / 255
    return [k * np.array((.47, .43, .36), np.float32) + (1 - k) * .025, n, o]


def one(n, s=512, stem=None, name=None): return (name or n, tex(n, stem or n), s)


def swap(n, diff, name, s):                      # the same model with another colour picture
    t = tex(n, n); t[0] = np.asarray(Image.open(f'{SRC}{n}/textures/{diff}_diff_1k.jpg').convert('RGB'), np.float32) / 255; return (name, t, s)


ac, lamp = 'exterior_aircon_unit', tex('street_lamp_02', 'street_lamp_02')
barrel = tex('barrel_03', 'barrel_03'); crate = tex('plastic_crate_02', 'plastic_crate_02')
wl = tex('industrial_wall_lamp', 'industrial_wall_lamp')
pack('props', 4096, [
    one('modular_fire_escape', 1024, 'modular_fire_escape_01', 'escape_01'), swap('rollershutter_window_01', 'rollershutter_window_01_graffiti', 'shutter_w1_g', 1024),
    swap('rollershutter_door', 'rollershutter_door_graffiti', 'shutter_d_g', 1024), ('posters', posters, 1024),
    ('aircon_r1', tex(ac, ac + '_rusted_01'), 1024), ('street_lamp', lamp, 1024),
    one('modular_fire_escape', 512, 'modular_fire_escape_02', 'escape_02'), one('rollershutter_window_01', name='shutter_w1'), one('rollershutter_door', name='shutter_d'),
    one('rollershutter_window_03', name='shutter_w3'), swap('rollershutter_window_03', 'rollershutter_window_03_graffiti', 'shutter_w3_g', 512),
    ('aircon_r2', aircon('rusted_'), 512), ('aircon_1', tex(ac, ac + '_01'), 512), ('aircon_2', aircon(''), 512), ('wall_lamp', wl, 512),
    one('industrial_wall_sconce', name='sconce'), one('modular_metal_gutter', name='gutter'), one('power_box_01', name='power_box'), one('utility_box_01', name='utility_box'),
    one('concrete_cat_statue', name='cat_statue'), one('planter_box_01', name='planter_box'), one('modular_industrial_pipes_01', 512, 'modular_industrial_pipes_01_group01', 'pipes_1'),
    one('modular_industrial_pipes_01', 512, 'modular_industrial_pipes_01_group02', 'pipes_2'), one('metal_trash_can', name='can'),
    one('metal_trash_can', 512, 'metal_trash_can_rust', 'can_rust'), one('security_camera_01', name='camera'), one('water_manhole_cover', name='manhole'), one('trashbag'),
    ('barrel', barrel, 512), ('barrel_red', repaint(barrel, (.4, .13, .08), .8), 512), one('cardboard_box_01', name='cardboard'), ('crate', repaint(crate, (.62, .38, .1), .92), 512),
    ('crate_blue', repaint(crate, (.13, .24, .36), .9), 512), one('wooden_crate_01', name='chest'), one('old_tyre', name='tyre'), one('planter_pot_clay', name='pot'),
    one('fire_hydrant', 512, 'fire_hydrant_aged', 'hydrant'), one('hand_truck'), ('cloth', cloth, 512), ('leaf', leaf, 512), ('plain', plain, 512),
    ('metal_plate', tex('metal_plate_02', ''), 512), ('planks', repaint(tex('wood_planks_dirt', ''), (.3, .22, .16), .75), 512), ('corrugated', tex('corrugated_iron_02', ''), 512)])
for i, n in enumerate(PLAIN):                    # each plain colour is its own small cell; keep away from the edges
    c = cells['plain']; cells['plain_' + n] = [c[0], c[1] + c[3] * (i % 4 + .15) / 4, c[2] + c[3] * (3 - i // 4 + .15) / 4, c[3] * .7 / 4]

# ---------------------------------------------------------------- windows
ENERGY = 3.0                                     # materials.json multiplies the glow by this again
rooms = ['living', 'reading', 'kitchen', 'bedroom', 'blinds', 'work', 'stock', 'sheer', 'cat', 'stairs', 'vet_a', 'vet_b', 'dark_curtain', 'dark_room', 'dark_blinds']
ga, gg = np.zeros((2048, 2048, 3), np.float32), np.zeros((2048, 2048, 3), np.float32)
srgb = lambda x: np.where(x < .0031308, x * 12.92, 1.055 * np.clip(x, 1e-9, None) ** (1 / 2.4) - .055)
dirt = .84 + .3 * cv2.resize(blot, (512, 512))[..., None]                        # glass that nobody has washed for a while
for i, n in enumerate(rooms):
    r = np.load(f'{ROOMS}{n}.npy')
    y, x = i // 4 * 512, i % 4 * 512
    m = np.percentile(r.mean(2), 70)
    if n.startswith('dark'): ga[y:y + 512, x:x + 512] = np.clip(r / m * .10, 0, .35) * dirt + .008; gg[y:y + 512, x:x + 512] = 0
    else:
        # A soft roll-off, so lamps stay bright but the walls behind them do not burn out.
        q = r / m * (.50 if n.startswith('vet') else .27); q = q / (1 + q / 4.5) * dirt
        gg[y:y + 512, x:x + 512] = np.clip(q / ENERGY, 0, 1); ga[y:y + 512, x:x + 512] = .02
    cells['room_' + n] = ['glass', x / 2048, 1 - (y + 512) / 2048, .25]
# last cell: the sign (left 256 x 512) and flat glowing colours (right, 128 px each)
sign = Image.new('RGB', (512, 1024), (238, 243, 238)); d = ImageDraw.Draw(sign); teal = (6, 112, 104)
d.rectangle((14, 14, 497, 1009), outline=teal, width=16)
d.rectangle((206, 70, 306, 400), fill=teal); d.rectangle((91, 185, 421, 285), fill=teal)                     # a cross ...
for q in [(222, 254, 290, 306), (206, 214, 232, 246), (236, 196, 260, 232), (264, 196, 288, 232), (284, 214, 308, 246)]: d.ellipse(q, fill=(238, 243, 238))   # ... with a paw in it
for k, ch in enumerate('VET'): centred(d, 256, 420 + k * 184, ch, font(210), teal)
s = np.asarray(sign.resize((256, 512), Image.LANCZOS), np.float32) / 255; s = np.where(s > .04045, ((s + .055) / 1.055) ** 2.4, s / 12.92)
gg[1536:2048, 1536:1792] = s * np.array((.95, 1, .97)) * 1.5 / ENERGY; ga[1536:2048, 1536:1792] = s * .3
cells['sign'] = ['glass', 1536 / 2048, 0, .25]
for i, (n, g) in enumerate({'bulb': (2.6, 1.35, .5), 'lantern': (2.0, 1.02, .38), 'cool': (1.9, 2.1, 2.1), 'red': (2, .1, .05), 'hall': (1.3, 1.35, 1.25), 'warm': (1.2, .72, .36), 'off': (0, 0, 0), 'soft': (.9, .48, .2)}.items()):
    y, x = 1536 + i // 2 * 128, 1792 + i % 2 * 128
    gg[y:y + 128, x:x + 128] = np.array(g) / ENERGY; ga[y:y + 128, x:x + 128] = .05
    cells['glow_' + n] = ['glass', (x + 24) / 2048, 1 - (y + 104) / 2048, 80 / 2048]
for p, e in ((ga, 'a'), (gg, 'e')): Image.fromarray((srgb(np.clip(p, 0, 1)) * 255 + .5).astype(np.uint8)).save(f'{OUT}glass_{e}.jpg', quality=92, subsampling=0)
json.dump(cells, open(OUT + 'cells.json', 'w'), indent=0)
print(len(cells), 'cells')
