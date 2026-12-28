"""Copies the Poly Haven materials and the sky into assets/, at the sizes the game uses.
python tools/make_textures.py"""
import json, os, shutil
os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
import cv2, numpy as np
from PIL import Image
S, O = 'art_source/polyhaven/', 'assets/tex/'
for n in sorted(os.listdir(S)):
    if not os.path.exists(f'{S}{n}/Diffuse.jpg'): continue
    for a, b in (('Diffuse', 'a'), ('nor_gl', 'n'), ('arm', 'orm')):
        p = f'{S}{n}/{a}.jpg'
        if os.path.exists(p): Image.open(p).convert('RGB').save(f'{O}{n}_{b}.jpg', quality=92)
        else: print('missing', p)
L = json.load(open('tools/light.json'))
sky = cv2.imread(S + 'the_sky_is_on_fire/the_sky_is_on_fire.hdr', -1).astype(np.float32)
cv2.imwrite('assets/sky/sunset.hdr', sky)
# A simple alley seen from where the cat runs. Replaced by a real render when the alley is baked.
W, H = 512, 256
u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H)
el, az = (0.5 - v) * np.pi, u * 2 * np.pi
x, y, z = np.cos(el) * np.sin(az), np.sin(el), -np.cos(el) * np.cos(az)
su = ((u + L['sky_turn']) % 1 * sky.shape[1]).astype(int); sv = (v * sky.shape[0]).astype(int)
out = np.minimum(sky[sv, su], 20.0)
up = out[y > 0.2].mean(0)
ax = np.maximum(np.abs(x), 1e-6); hit_y = 1.0 + y / ax * 5.2; dist = np.abs(z) / ax * 5.2
wall = (hit_y < 8.5) & (hit_y > 0) & (dist < 120)
shade = (0.35 + 0.65 * np.clip(hit_y / 8.5, 0, 1))[..., None]
brick = np.array([0.16, 0.22, 0.36]); haze = np.array([0.38, 0.5, 0.78]); f = np.clip(dist / 110, 0, 1)[..., None]
out = np.where(wall[..., None], (brick * up * 1.6 * shade) * (1 - f) + haze * f, out)
d = np.where(y < 0, 1.0 / np.maximum(-y, 1e-3), 1e9); ground = (y < 0) & (np.abs(x) * d < 5.2)
out = np.where(ground[..., None], np.array([0.16, 0.19, 0.24]) * up * 1.3, out)
cv2.imwrite('assets/sky/alley.hdr', out.astype(np.float32))
print(len(os.listdir(O)), 'textures')
