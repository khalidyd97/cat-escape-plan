"""Paints assets/art/street.png and street_glow.png from the KayKit colour picture.
Usage: python -I tools/street_paint.py   (then tools/write_imports.py and a Godot import)"""
import os, colorsys
import numpy as np
from PIL import Image, ImageDraw
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
a = np.asarray(Image.open(root + '/art_source/kaykit/citybits_texture.png').convert('RGB').resize((512, 512), 3)) / 255.0
hi, lo = a.max(-1, keepdims=True), a.min(-1, keepdims=True)
v = hi ** 0.52                                     # lighter and a little softer, like the painted things
a = (hi - (hi - a) * 0.96) / np.maximum(hi, 1e-6) * v
im = Image.fromarray((a.clip(0, 1) * 255).astype('uint8'))
d = ImageDraw.Draw(im)
def cell(x, y, top, low):
    for i in range(128):
        t = i / 127
        d.line([(x * 64, y * 128 + i), (x * 64 + 63, y * 128 + i)], fill=tuple(int(p + (q - p) * t) for p, q in zip(top, low)))
cell(3, 3, (176, 240, 220), (120, 214, 196))       # clinic mint
cell(4, 3, (255, 226, 130), (255, 190, 92))        # a lit window
cell(5, 3, (40, 190, 130), (20, 160, 112))         # the green cross
cell(6, 3, (255, 253, 246), (240, 234, 236))       # signs and frames
cell(7, 3, (52, 40, 74), (40, 30, 60))             # a dark doorway, iron
im.save(root + '/assets/art/street.png')
g = Image.new('RGB', im.size)
g.paste(im.crop((256, 384, 320, 512)), (256, 384))
g.save(root + '/assets/art/street_glow.png')
