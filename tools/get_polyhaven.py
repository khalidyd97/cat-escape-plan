"""Downloads the Poly Haven assets this game uses (CC0) and checks every file.

python -I tools/get_polyhaven.py art_source/polyhaven [--sizes]
"""
import hashlib, json, os, sys, urllib.request as u
from concurrent.futures import ThreadPoolExecutor as T

H = {'User-Agent': 'asset-research-script/1.0'}
TEX2K = ('brick_wall_001 red_bricks_04 factory_brick brick_wall_09 worn_mossy_plasterwall damaged_plaster blue_plaster_weathered '
         'cobblestone_pavement concrete_pavement').split()
TEX1K = ('green_metal_rust blue_metal_plate painted_metal_shutter corrugated_iron_02 wood_planks_dirt weathered_planks '
         'cotton_jersey denim_fabric_03 waffle_pique_cotton long_white_tiles grey_tiles plastered_wall_04 metal_plate_02').split()
MODELS = ('metal_trash_can trashbag cardboard_box_01 plastic_crate_02 wooden_crate_01 exterior_aircon_unit fire_hydrant '
          'modular_fire_escape modular_metal_gutter modular_industrial_pipes_01 modular_electric_cables modular_urban_apartments_facade '
          'modular_factory_facade rollershutter_door rollershutter_window_01 rollershutter_window_03 street_lamp_02 industrial_wall_lamp '
          'industrial_wall_sconce power_box_01 utility_box_01 covered_car old_tyre planter_box_01 planter_pot_clay water_manhole_cover '
          'security_camera_01 hand_truck wooden_ladder barrel_03 concrete_cat_statue metal_office_desk tool_cart industrial_storage_cart '
          'mounted_fluorescent_lights steel_frame_shelves_01 medical_box medical_tape metal_stool_02 vintage_microscope clipboard '
          'multi_cleaner_bottle WetFloorSign_01 desk_lamp_arm_01 chemistry_set plastic_broom').split()
SKIES = 'sunset_jhbcentral the_sky_is_on_fire'.split()


def api(p):
    return json.load(u.urlopen(u.Request('https://api.polyhaven.com/' + p, headers=H), timeout=30))


def jobs_for(a):
    kind, n = a
    d = api('files/' + n)
    if kind == 'model':
        g = d['gltf']['1k']['gltf']
        return [(n, os.path.basename(g['url']), g)] + [(n, r, v) for r, v in g['include'].items()]
    if kind == 'sky':
        return [(n, n + '.hdr', d['hdri']['2k']['hdr'])]
    out = []
    for m in ('Diffuse', 'nor_gl', 'arm', 'Rough', 'Displacement'):
        if m in d and not (m == 'Rough' and 'arm' in d):
            out.append((n, m + '.jpg', d[m][kind]['jpg']))
    return out


def get(a):
    n, rel, v = a
    assert v['url'].startswith('https://dl.polyhaven.org/') and '..' not in rel and not os.path.isabs(rel), v['url']
    p = os.path.join(out, n, rel)
    if os.path.exists(p) and hashlib.md5(open(p, 'rb').read()).hexdigest() == v['md5']:
        return v['size']
    os.makedirs(os.path.dirname(p), exist_ok=True)
    b = u.urlopen(u.Request(v['url'], headers=H), timeout=100).read()
    assert hashlib.md5(b).hexdigest() == v['md5'], (n, rel)
    open(p, 'wb').write(b)
    return len(b)


out = sys.argv[1]
want = [('2k', n) for n in TEX2K] + [('1k', n) for n in TEX1K] + [('model', n) for n in MODELS] + [('sky', n) for n in SKIES]
with T(8) as pool:
    jobs = [j for js in pool.map(jobs_for, want) for j in js]
    print(len(jobs), 'files,', round(sum(j[2]['size'] for j in jobs) / 1e6), 'MB')
    if '--sizes' not in sys.argv:
        print('downloaded and checked', round(sum(pool.map(get, jobs)) / 1e6), 'MB')
