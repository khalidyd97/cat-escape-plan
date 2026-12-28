"""Puts Biscuit on the two cat posters of the clinic (assets/art/room_print.png)
and on the LOST CAT poster in the alley (assets/art/props.png).
First run tools/poster_cat.gd for the photographs. Run this again after tools/paint.py, which paints the old posters."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC, SHEET, F = 'art_source/posters/', 'assets/art/room_print.png', 'C:/Windows/Fonts/'
font = lambda n, s: ImageFont.truetype(F + n, s)
BOLD, REG, SERIF = 'Carlito-Bold.ttf', 'Carlito-Regular.ttf', 'Caladea-Bold.ttf'


def brave():
    w, h = 896, 1280; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = np.arctan2(yy - 500, xx - w / 2); r = np.hypot(xx - w / 2, yy - 500)
    ray = (np.floor(ang / np.pi * 12) % 2 == 0)[..., None]                      # sunburst in flat colours, like the rest of the game
    im = np.where(ray, np.float32([255, 205, 70]), np.float32([255, 184, 40])); im = np.where((r < 330)[..., None], np.float32([255, 236, 160]), im)
    im = Image.fromarray(im.astype(np.uint8))
    cat = Image.open(SRC + 'brave.png').convert('RGBA'); cat = cat.crop(cat.getbbox()); k = 860 / cat.width; cat = cat.resize((860, int(cat.height * k)), Image.LANCZOS)
    im.paste(cat, (30, 90), cat); d = ImageDraw.Draw(im)
    d.rectangle([0, 900, w, h], fill='#0e5a60'); d.rectangle([0, 900, w, 914], fill='#fbf3df')
    d.text((w / 2, 1010), 'BE BRAVE', font=font('BRITANIC.TTF', 178), fill='#fbf3df', anchor='mm')
    d.rectangle([w / 2 - 60, 1096, w / 2 + 60, 1102], fill='#ffb828'); d.text((w / 2, 1158), 'It is only a small jab.', font=font(REG, 62), fill='#fbf3df', anchor='mm')
    out = Image.new('RGB', (w, h), '#fff6e4'); out.paste(im.resize((w - 68, h - 68), Image.LANCZOS), (34, 34)); return out


def anatomy():
    w, h = 1280, 896; im = Image.new('RGB', (w, h), '#fff0d2'); d = ImageDraw.Draw(im)
    cat = Image.open(SRC + 'side.png').convert('RGBA'); s = .56; ox, oy = 136, 66      # drawn at full size on the photograph, then made smaller
    q = ImageDraw.Draw(cat); at = lambda x, y: (590 + (x - 200) * 1.22, 548 + (y - 212) * 1.42)
    q.rounded_rectangle([560, 528, 1270, 762], 100, fill='#fff3dc', outline='#5a2a1c', width=6)
    def blob(pts, col):
        p = np.array([at(*k) for k in pts]); n = len(p); c = []
        for i in range(n):
            a, b, e, f = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
            for t in np.linspace(0, 1, 9)[:-1]: c.append(tuple(.5 * (2 * b + (e - a) * t + (2 * a - 5 * b + 4 * e - f) * t * t + (3 * b - a - 3 * e + f) * t ** 3)))
        q.polygon(c, fill=col); q.line(c + c[:2], fill='#5a2a1c', width=5)
    blob([(210, 300), (230, 246), (300, 236), (372, 244), (390, 280), (340, 312), (260, 325)], '#ff9aa0')
    blob([(236, 318), (262, 290), (300, 298), (306, 326), (270, 342)], '#e3262e'); blob([(392, 322), (398, 260), (440, 244), (468, 270), (450, 318), (416, 332)], '#a8442e')
    blob([(476, 318), (486, 266), (530, 258), (546, 292), (516, 322)], '#ffa63a'); blob([(560, 254), (588, 240), (618, 248), (610, 268), (576, 270)], '#b8343c')
    for k in range(4):
        (x0, y0), (x1, y1) = at(566 + k * 4, 270 + k * 12), at(690 - k * 4, 312 + k * 8)
        for c, wd in (('#5a2a1c', 22), ('#ff9f8e', 14)): q.arc([x0, y0, x1, y1], 5, 350, fill=c, width=wd)
    for k in range(6): x, y = at(222 + k * 28, 226); q.arc([x - 34, y - 20, x + 44, y + 170], 95, 262, fill='#5a2a1c', width=12); q.arc([x - 32, y - 18, x + 42, y + 168], 97, 260, fill='#ffffff', width=7)
    spine = np.array([(545, 553), (700, 552), (900, 553), (1100, 552), (1260, 552), (1370, 552), (1440, 500), (1520, 400), (1600, 290), (1680, 170)], float)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(spine, axis=0), axis=1))]
    for t in np.arange(0, run[-1], 29): x, y = np.interp(t, run, spine[:, 0]), np.interp(t, run, spine[:, 1]); q.ellipse([x - 13, y - 14, x + 13, y + 14], fill='#ffffff', outline='#5a2a1c', width=4)
    small = cat.resize((int(1800 * s), int(1260 * s)), Image.LANCZOS); im.paste(small, (ox, oy), small)
    ink = '#4a2a1e'
    marks = [((270, 318), (440, 735), '1'), ((330, 262), (560, 100), '2'), ((430, 290), (660, 100), '3'), ((512, 296), (640, 735), '4'), ((590, 256), (760, 100), '5'), ((630, 312), (770, 735), '6'), (None, (880, 100), '7')]
    for p, (tx, ty), n in marks:
        x, y = at(*p) if p else (1370, 552); x, y = ox + x * s, oy + y * s
        d.line([x, y, tx, ty], fill=ink, width=3); d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=ink); d.ellipse([tx - 23, ty - 23, tx + 23, ty + 23], fill='#fff0d2', outline=ink, width=3)
        d.text((tx, ty), n, font=font(BOLD, 32), fill=ink, anchor='mm')
    d.text((w / 2, 46), 'THE DOMESTIC CAT', font=font(SERIF, 54), fill=ink, anchor='mm')
    for i, t in enumerate(['1 Heart', '2 Lungs', '3 Liver', '4 Stomach', '5 Kidney', '6 Bowel', '7 Backbone']): d.text((110 + (i % 4) * 290, 800 + i // 4 * 44), t, font=font(BOLD, 34), fill=ink, anchor='lm')
    d.rectangle([14, 14, w - 15, h - 15], outline='#c98a4a', width=4); return im


def lost():
    w, h = 992, 1356; ink = '#33241f'; im = Image.new('RGB', (w, h), '#ffe8ae'); d = ImageDraw.Draw(im)
    d.text((w / 2, 135), 'LOST CAT', font=font(BOLD, 236), fill=ink, anchor='mm')
    pw, ph = 860, 690; photo = Image.new('RGB', (pw, ph), '#a9dcd6'); q = ImageDraw.Draw(photo); q.rectangle([0, 540, pw, ph], fill='#7fb9a6')
    cat = Image.open(SRC + 'lost.png').convert('RGBA'); cat = cat.crop(cat.getbbox()); k = 960 / cat.width; cat = cat.resize((960, int(cat.height * k)), Image.LANCZOS)
    for y, a, b in ((150, 560, 850), (90, 640, 850), (430, 700, 850)): q.line([a, y, b, y], fill='#ffffff', width=12)      # he was fast even then
    photo.paste(cat, (5, 640 - cat.height), cat); im.paste(photo, ((w - pw) // 2, 262)); d.rectangle([(w - pw) // 2 - 6, 256, (w + pw) // 2 + 6, 262 + ph + 6], outline=ink, width=12)
    d.text((w / 2, 1048), 'Orange. Very fast.', font=font(BOLD, 122), fill=ink, anchor='mm'); d.text((w / 2, 1160), 'Does NOT like the vet.', font=font(BOLD, 96), fill='#c4261c', anchor='mm')
    for i in range(9): d.line([i * w / 8, 1240, i * w / 8, h], fill='#a88a5c', width=8)
    d.line([0, 1240, w, 1240], fill='#a88a5c', width=6); return im


if __name__ == '__main__':
    street = Image.open('assets/art/props.png'); street.paste(lost().resize((248, 339), Image.LANCZOS).convert(street.mode), (1544, 8)); street.save('assets/art/props.png')
    sheet = Image.open(SHEET).convert('RGB')
    for pic, box in ((brave(), (0, 0, 456, 648)), (anatomy(), (864, 0, 1512, 456))):
        x, y, X, Y = box; pic = pic.resize((pic.width // 2, pic.height // 2), Image.LANCZOS); a = np.asarray(pic); px, py = (X - x - pic.width) // 2, (Y - y - pic.height) // 2
        sheet.paste(Image.fromarray(np.pad(a, ((py, Y - y - py - a.shape[0]), (px, X - x - px - a.shape[1]), (0, 0)), 'edge')), (x, y))
    sheet.save(SHEET)
