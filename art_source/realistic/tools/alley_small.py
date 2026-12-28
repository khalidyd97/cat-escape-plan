"""Small copies of the alley's colour pictures, only for baking. python tools/alley_small.py <project> <work folder>"""
import glob, os, sys
from PIL import Image
root, out = sys.argv[1], sys.argv[2] + '/small/'; os.makedirs(out, exist_ok=True)
for f in glob.glob(root + '/assets/tex/*_a.jpg') + glob.glob(root + '/assets/alley/*_a.jpg') + glob.glob(root + '/assets/alley/*_e.jpg'):
    im = Image.open(f).convert('RGB'); k = 1024 if im.width > 2048 else 512; im.resize((k, k), Image.LANCZOS).save(out + os.path.basename(f), quality=92)
