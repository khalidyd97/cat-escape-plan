"""Tells Godot how to import every texture in assets/: compressed for the graphics card, with smaller copies for
distance. Safe to run again. python -I tools/write_imports.py [project folder]"""
import os, re, sys
root = sys.argv[1] if len(sys.argv) > 1 else '.'
n = 0
for d, _, fs in os.walk(os.path.join(root, 'assets')):
    for f in fs:
        if f.startswith('icon') or not f.lower().endswith(('.jpg', '.png', '.hdr', '.exr')): continue
        p = os.path.join(d, f) + '.import'
        hdr = f.endswith(('.hdr', '.exr'))
        want = {'compress/mode': '0' if re.match('cat|vet|shino|sky|contact', f) else '2', 'compress/hdr_compression': '1',
                'compress/high_quality': 'true',
                'compress/normal_map': '2', 'mipmaps/generate': 'false' if hdr or f.startswith('sky') else 'true', 'detect_3d/compress_to': '0'}
        if os.path.exists(p):
            s = old = open(p, encoding='utf8').read()
            for k, v in want.items():
                if re.search('^' + re.escape(k) + '=.*$', s, re.M): s = re.sub('^' + re.escape(k) + '=.*$', f'{k}={v}', s, flags=re.M)
                else: s = s.rstrip() + f'\n{k}={v}\n'
            if s == old: continue
        else:
            s = '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\n' + ''.join(f'{k}={v}\n' for k, v in want.items())
        open(p, 'w', encoding='utf8', newline='\n').write(s); n += 1
print(n, 'import files written')
