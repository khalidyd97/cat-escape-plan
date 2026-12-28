"""Pictures for the small things and the list of materials. Normal Python with numpy, Pillow and cv2:
python -I tools/paint_props.py <project folder> <art_source folder> <temp folder>
Run after tools/build_props.py (it uses the shade picture of the cucumber)."""
import io, json, os, struct, sys
import cv2, numpy as np
from PIL import Image
ROOT, ART, TMP = [a.replace('\\', '/') for a in sys.argv[1:4]]
OUT = ROOT + '/assets/props/'


def glb_images(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j, rest = json.loads(b[20:20 + n]), b[28 + n:]
    r = []
    for im in j['images']:
        v = j['bufferViews'][im['bufferView']]
        o = v.get('byteOffset', 0)
        r.append(np.asarray(Image.open(io.BytesIO(rest[o:o + v['byteLength']])).convert('RGBA'), np.float32) / 255)
    return r


def save(a, name, q=93):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    im.save(OUT + name, quality=q) if name.endswith('.jpg') else im.save(OUT + name)


def spread(rgb, mask, n=24):
    """Pushes the colour a little over the edge of the painted area, so no background shows at the seams."""
    rgb, mask = rgb.copy(), mask.astype(np.float32)
    for _ in range(n):
        m = cv2.blur(mask, (3, 3))
        c = cv2.blur(rgb * mask[..., None], (3, 3)) / np.maximum(m, 1e-6)[..., None]
        new = (mask < .5) & (m > 0)
        rgb[new], mask[new] = c[new], 1
    return rgb


if __name__ == '__main__':
    # The mackerel: brighter, cleaner silver, blue back, wet shine
    a, orm, n = glb_images(ART + '/props/e4a92741c16448e38a0be59845ab369b.glb')
    rgb, alpha = a[..., :3], a[..., 3]
    solid = alpha > .5
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    val = hsv[..., 2]
    low = cv2.GaussianBlur(val, (0, 0), 24)
    bright = np.clip(.5 + (val - .5) * 1.25 + .16, 0, 1) ** .8
    silver = np.array([.93, .96, 1.0]) * bright[..., None]
    blue = np.clip(rgb[..., 2] - rgb[..., 0] + .02, 0, .3)[..., None] / .3
    rgb2 = silver * (1 - blue * .75) + bright[..., None] * np.array([.42, .72, 1.0]) * blue * .75
    rgb2 = np.where(val[..., None] < .16, rgb * 1.1, rgb2)       # keep the eye and the dark marks
    rgb2 = spread(rgb2, solid)
    save(np.dstack([rgb2, np.where(alpha > .35, 1, alpha)]), 'fish_a.png')
    n = n[..., :3] * 1.0
    n[~solid] = [.5, .5, 1]
    save(n, 'fish_n.jpg')
    rough = np.clip(.42 - bright * .2, .16, .5)
    save(np.dstack([np.ones_like(val), rough, np.where(val > .2, .55, .1)]), 'fish_orm.jpg')

    # The cucumber: the shade is baked, tiny warts are added to the normal map
    a, orm, n = glb_images(ART + '/props/389e61e3fd1e4eacad0000f2e7c31f83.glb')
    ao = np.asarray(Image.open(TMP + '/cucumber_ao.png').convert('L').resize((1024, 1024)), np.float32) / 255
    solid = a[..., :3].sum(2) > .06
    solid = cv2.morphologyEx(solid.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9))) > 0
    rng = np.random.default_rng(4)
    bump = np.zeros((1024, 1024), np.float32)
    for _ in range(420):
        x, y, r = rng.integers(8, 1016), rng.integers(8, 1016), rng.uniform(3.0, 6.5)
        cv2.circle(bump, (int(x), int(y)), int(r), float(rng.uniform(.6, 1)), -1, cv2.LINE_AA)
    bump = cv2.GaussianBlur(bump, (0, 0), 2.0)
    gx, gy = np.gradient(bump, axis=1), np.gradient(bump, axis=0)
    nn = n[..., :3] * 2 - 1
    nn[..., :2] *= 1.3
    nn += np.dstack([-gx * 3.0, gy * 3.0, np.zeros_like(gx)])
    nn /= np.linalg.norm(nn, axis=2, keepdims=True)
    c = spread(a[..., :3], solid, 16)
    c = np.clip(c, 0, 1) ** .92 * np.array([.92, 1.06, .85])
    c = c * (1 + bump[..., None] * .35)
    save(c * (.6 + .4 * ao[..., None]), 'cucumber_a.jpg')
    save(nn * .5 + .5, 'cucumber_n.jpg')
    save(np.dstack([ao, np.clip(.24 + (1 - ao) * .3 - bump * .06, .12, 1), np.zeros_like(ao)]), 'cucumber_orm.jpg')

    # Dust: a few soft noise layers inside a round fade
    N = 256
    rng = np.random.default_rng(7)
    cloud = sum(cv2.resize(rng.random((s, s)).astype(np.float32), (N, N), interpolation=cv2.INTER_CUBIC) / 2 ** i for i, s in enumerate((4, 8, 16, 32)))
    cloud = (cloud - cloud.min()) / np.ptp(cloud)
    u, v = np.meshgrid(np.linspace(-1, 1, N), np.linspace(-1, 1, N))
    r = np.hypot(u, v)
    soft = np.clip(1 - r - (1 - cloud) * .35, 0, 1) ** 1.3 * 1.5 * np.clip((1 - r) * 4, 0, 1)
    light = .82 + .18 * np.clip(-v * .7 + cloud * .6, 0, 1)
    save(np.dstack([light, light, light, np.clip(soft, 0, 1)]), 'puff_a.png')

    # What every material name means
    T = 'res://assets/props/'
    M = {}
    for k in ('cans0', 'cans1', 'cans2', 'bin0', 'bin1', 'bin2', 'ramp', 'cucumber'):
        M['prop_' + k] = {'tex': T + k}
    for k in range(3):
        M[f'prop_wash{k}'] = {'tex': f'{T}wash{k}', 'double': True}
    for k in range(4):
        M[f'prop_van_side{k}'] = {'a': f'{T}van_side{k}_a.jpg', 'n': T + 'van_side_n.jpg', 'orm': T + 'van_side_orm.jpg'}
        M[f'prop_van_rear{k}'] = {'a': f'{T}van_rear{k}_a.jpg', 'n': T + 'van_rear_n.jpg', 'orm': T + 'van_rear_orm.jpg'}
    M['prop_van_side'] = M['prop_van_side0']
    M['prop_van_rear'] = M['prop_van_rear0']
    M['prop_van_parts'] = {'tex': T + 'van_parts', 'e': T + 'van_parts_e.jpg', 'emit': [1, 1, 1], 'emit_energy': .55}
    M['prop_fish'] = {'a': T + 'fish_a.png', 'n': T + 'fish_n.jpg', 'orm': T + 'fish_orm.jpg', 'alpha': 'scissor', 'double': True,
                      'e': T + 'fish_a.png', 'emit': [1.0, .86, .66], 'emit_energy': .28}
    M['prop_glass'] = {'tint': [.75, .92, 1.0], 'rough': .04, 'metal': 0.0, 'alpha': 'blend', 'opacity': .3, 'double': True}
    M['prop_glass_edge'] = {'tint': [.75, 1.0, .95], 'rough': .08, 'metal': 0.0, 'emit': [.45, .8, .78], 'emit_energy': .7, 'double': True}
    M['prop_contact'] = {'a': T + 'contact_a.png', 'tint': [0, 0, 0], 'rough': 1.0, 'metal': 0.0, 'alpha': 'blend'}
    json.dump(M, open(OUT + 'materials.json', 'w'), indent=1)
    print(len(M), 'materials')
