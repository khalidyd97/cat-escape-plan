"""Downloads the vet from Microsoft Rocketbox (MIT licence) and checks every file.
python -I tools/get_vet.py art_source/rocketbox"""
import hashlib, json, os, sys, urllib.request as u, urllib.parse as q
from concurrent.futures import ThreadPoolExecutor as T
H = {'User-Agent': 'asset-research-script/1.0'}
R = 'microsoft/Microsoft-Rocketbox'
out = sys.argv[1]
saved = out.rstrip('/') + '_list.json'   # the file list, kept so GitHub is asked only once
if not os.path.exists(saved):
    open(saved, 'wb').write(u.urlopen(u.Request(f'https://api.github.com/repos/{R}/git/trees/master?recursive=1', headers=H), timeout=60).read())
tree = json.load(open(saved, encoding='utf8'))['tree']
A = 'Assets/Avatars/Professions/Medical_Male_03/'
MOVES = ['m_run_funny_02', 'm_run_fast_01', 'm_run_fast_02', 'm_run_neutral_01', 'm_run_start', 'm_run_stop', 'm_idle_angry_02', 'm_idle_neutral_01', 'm_idle_neutral_02', 'm_idle_breathe_01']
want = [t for t in tree if t['type'] == 'blob' and (t['path'] == 'LICENSE.md' or t['path'].startswith(A) and not t['path'].endswith('.meta')
        or '/Animations/' in t['path'] and t['path'].endswith('.fbx') and os.path.basename(t['path']).split('.')[0] in MOVES)]
def get(t):
    p = os.path.join(out, os.path.basename(t['path']))
    b = u.urlopen(u.Request(f'https://raw.githubusercontent.com/{R}/master/' + q.quote(t['path']), headers=H), timeout=100).read()
    if hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest() != t['sha']:
        return f'CHECK FAILED {t["path"]} {len(b)} {b[:60]}'
    open(p, 'wb').write(b); return f'{len(b)/1e6:.1f} MB {t["path"]}'
os.makedirs(out, exist_ok=True)
for r in T(8).map(get, want): print(r)
