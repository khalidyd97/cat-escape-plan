"""Paints the words: stencils for the dumpsters (masks used while baking). Normal Python with numpy, Pillow and cv2:
python -I tools/paint_signs.py <project folder> <art_source folder> <temp folder>. Run before tools/build_props.py."""
import sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT, ART, TMP = [a.replace('\\', '/') for a in sys.argv[1:4]]
F = 'C:/Windows/Fonts/'


def cloud(h, w, cells, seed):
    """Soft noise, 0..1. cells: size of the biggest blobs, as a number of blobs across the width."""
    r = np.random.default_rng(seed)
    a = np.zeros((h, w), np.float32)
    for i in range(6):
        n = cells * 2 ** i
        a += cv2.resize(r.random((max(2, round(n * h / w)), n)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) / 1.7 ** i
    return (a - a.min()) / np.ptp(a)


def words(text, font, size, w, h, spacing=0, stretch=1.0):
    """White words on black, centred, 0..1."""
    f = ImageFont.truetype(F + font, size * 2)
    im = Image.new('L', (w * 4, h * 4))
    d = ImageDraw.Draw(im)
    x, xs = 0, []
    for c in text:
        xs.append(x)
        x += d.textlength(c, font=f) + spacing * 2
    x -= spacing * 2
    b = d.textbbox((0, 0), text, font=f)
    tile = Image.new('L', (int(x) + size, h * 2 + size))
    t = ImageDraw.Draw(tile)
    for c, p in zip(text, xs):
        t.text((p + size / 2, h - (b[1] + b[3]) / 2 + size / 2), c, font=f, fill=255)
    tile = tile.resize((int(tile.width * stretch / 2), tile.height // 2), Image.LANCZOS)
    out = Image.new('L', (w, h))
    out.paste(tile, ((w - tile.width) // 2, (h - tile.height) // 2))
    return np.asarray(out, np.float32) / 255


def worn(m, seed, amount=.45):
    """Paint that has chipped off."""
    n = cloud(*m.shape, 9, seed)
    return m * np.clip((n - amount + .12) / .1, 0, 1)


if __name__ == '__main__':
    for i, (a, b) in enumerate((('FISH ONLY', ''), ('NO CATS', ''), ('FISH', 'ONLY'))):
        m = words(a, 'STENCIL.TTF', 150 if not b else 170, 1024, 256 if not b else 200)
        if b:
            m = np.vstack([m, words(b, 'STENCIL.TTF', 170, 1024, 200)])
        m = worn(cv2.GaussianBlur(m, (0, 0), 1.2), i + 5, .30)
        Image.fromarray((m * 255).astype(np.uint8)).save(f'{TMP}/stencil{i}.png')

    # Details of the clothes, painted in the flat pattern (see TEE, JEANS and JOHNS in build_props.py)
    def sheet(name, x0, z0, x1, z1, draw, soft=0.0):
        k = 1400
        im = np.zeros((round((z1 - z0) * k), round((x1 - x0) * k)), np.uint8)

        def line(pts, width, dash=0.0, v=255):
            q = np.array([[(x - x0) * k, (z1 - z) * k] for x, z in pts], np.float32)
            if not dash:
                cv2.polylines(im, [(q * 16).round().astype(np.int32)], False, v, max(1, round(width * k)), cv2.LINE_AA, 4)
                return
            for a, b in zip(q, q[1:]):
                n = max(1, int(np.linalg.norm(b - a) / (dash * k)))
                for i in range(n):
                    p, r = a + (b - a) * i / n, a + (b - a) * (i + .6) / n
                    cv2.line(im, tuple((p * 16).round().astype(int).tolist()), tuple((r * 16).round().astype(int).tolist()), v, max(1, round(width * k)), cv2.LINE_AA, 4)

        def blob(x, z, rx, rz, v=255):
            cv2.ellipse(im, (round((x - x0) * k), round((z1 - z) * k)), (round(rx * k), round(rz * k)), 0, 0, 360, v, -1, cv2.LINE_AA)
        draw(line, blob)
        out = cv2.GaussianBlur(im, (0, 0), soft * k) if soft else im
        Image.fromarray(out).save(f'{TMP}/{name}.png')

    def tee(line, blob):
        line([(-.095, 0), (-.05, -.045), (.05, -.045), (.095, 0)], .030)
        line([(-.265, -.722), (.265, -.722)], .003)
        for s in (-1, 1):
            line([(s * .405, -.16), (s * .33, -.31)], .003)
            line([(s * .21, -.04), (s * .235, -.14), (s * .262, -.245)], .004)
    sheet('tee', -.43, -.75, .43, 0, tee)

    def fish(line, blob):
        t = np.linspace(0, 1, 40)
        up = [(-.13 + .22 * a, -.35 + .055 * np.sin(np.pi * a ** .8)) for a in t]
        dn = [(-.13 + .22 * a, -.35 - .055 * np.sin(np.pi * a ** .8)) for a in t]
        line(up, .006), line(dn, .006)
        line([(.09, -.35), (.145, -.30), (.125, -.35), (.145, -.40), (.09, -.35)], .006)
        for a in np.linspace(-.05, .06, 6):
            line([(a, -.322), (a, -.378)], .005)
        line([(-.06, -.35), (.09, -.35)], .005)
        blob(-.092, -.338, .008, .008)
    sheet('tee_fish', -.17, -.48, .17, -.22, fish)

    def stitch(line, blob):
        for d in (.0, .007):
            line([(-.205, -.040 - d * 5), (.205, -.040 - d * 5)], .0022, .008)
            for s in (-1, 1):
                line([(s * .10, -.044), (s * .115, -.09), (s * .16, -.125), (s * .235, -.14 + d)], .0022, .008)
                line([(s * (.012 + d), -.35), (s * (.06 + d), -1.06)], .0022, .008)
                line([(s * .055, -1.055 - d), (s * .225, -1.055 - d)], .0022, .008)
        line([(.0, -.044), (.045, -.09), (.042, -.17), (.0, -.215)], .0025, .008)
        for x in (-.16, -.05, .06, .16):
            line([(x, -.004), (x, -.048)], .0035, .006)
        blob(0, -.02, .010, .010)
    sheet('jeans_stitch', -.27, -1.09, .27, 0, stitch)

    def dark(line, blob):
        line([(0, -.03), (0, -.34)], .006)
        for s in (-1, 1):
            line([(s * .10, -.040), (s * .113, -.092), (s * .16, -.128), (s * .235, -.144)], .008)
            line([(s * .008, -.34), (s * .056, -1.08)], .010)
        line([(-.21, -.046), (.21, -.046)], .006)
    sheet('jeans_dark', -.27, -1.09, .27, 0, dark, .0015)

    def fade(line, blob):
        for s in (-1, 1):
            blob(s * .13, -.36, .045, .17)
            blob(s * .14, -.66, .05, .12, 210)
            line([(s * .06, -1.07), (s * .22, -1.07)], .02, 0, 200)
    sheet('jeans_fade', -.27, -1.09, .27, 0, fade, .028)

    def johns(line, blob):
        line([(0, -.06), (0, -.62)], .0035)
        line([(.022, -.06), (.022, -.62)], .0020)
        for i in range(8):
            blob(.010, -.09 - i * .07, .0085, .0085)
        for s in (-1, 1):
            line([(s * .485, -.42), (s * .415, -.48)], .003)
            line([(s * .20, -1.43), (s * .075, -1.43)], .003)
        line([(-.085, 0), (-.04, -.06), (.04, -.06), (.085, 0)], .012)
    sheet('johns', -.51, -1.51, .51, 0, johns)

    # Paint on the ramp: yellow edges, three big arrows. Seen from above, 1.7 x 4.5 m, the top of the ramp is up
    w, h = 1020, 2700
    edge, arrows = np.zeros((h, w), np.uint8), np.zeros((h, w), np.uint8)
    edge[:, :75] = edge[:, -75:] = 255
    for y in (420, 1160, 1900):
        q = np.array([(510, y), (860, y + 330), (860, y + 530), (510, y + 200), (160, y + 530), (160, y + 330)])
        cv2.fillPoly(arrows, [q], 255, cv2.LINE_AA)
    for n, m, a, b in (('ramp_edge', edge, 91, .34), ('ramp_arrows', arrows, 95, .32)):
        m = worn(cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 2.0), a, b)
        grain = np.clip((cv2.resize(np.random.default_rng(a).random((60, w // 5)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) - .12) * 6, 0, 1)
        Image.fromarray((m * grain * 255).astype(np.uint8)).save(f'{TMP}/{n}.png')
