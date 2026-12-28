"""Downloads the extra motion clip (working at a counter) for Dr. Cone from Microsoft Rocketbox (MIT licence) and checks every file.
Run tools/get_vet.py first: it makes the file list that is used here.
python -I tools/get_vet_moves.py art_source/rocketbox_list.json art_source/vet"""
import hashlib, json, os, sys, urllib.request as u, urllib.parse as q
H = {'User-Agent': 'asset-research-script/1.0'}
MOVES = ['m_work_mid']
tree = json.load(open(sys.argv[1], encoding='utf8'))['tree']
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
for t in tree:
    name = os.path.basename(t['path'])
    if '/Animations/' not in t['path'] or not name.endswith('.fbx') or name.split('.')[0] not in MOVES:
        continue
    b = u.urlopen(u.Request('https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/master/' + q.quote(t['path']), headers=H), timeout=100).read()
    if hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest() != t['sha']:
        print('CHECK FAILED', t['path'], len(b), b[:60])
        continue
    open(os.path.join(out, name), 'wb').write(b)
    print(f'{len(b) / 1e6:.1f} MB {name}')
