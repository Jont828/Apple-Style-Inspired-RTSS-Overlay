r"""Renders approximate previews of RTSS OverlayEditor layouts (.ovl + atlas) with sample sensor values.

This is not RTSS: it draws the layers the connector overlays use (atlas images, animated atlas frames, text with
threshold colours and the frametime graph) with Pillow and the Inter font, so the layouts can be previewed without a
game running. Layer order, positions, atlas frames and formulas come straight from the .ovl files.

    python render-previews.py                    # writes previews\volt\sleek-meters-universal-connector*.png
    python render-previews.py --conn 64          # connector temperature to show (default 41)

Requires Pillow and the Inter font (C:\Windows\Fonts\Inter.ttc).
"""
import argparse
import math
import os
import random
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CONN_DIR = os.path.join(ROOT, 'overlays', 'volt', 'sleek-meters-universal-connector', 'smoke', '5120x1440')
OUT_DIR = os.path.join(ROOT, 'previews')
FONT_FILE = r'C:\Windows\Fonts\Inter.ttc'
FONT_BOLD = 14   # "Inter Bold" in Inter.ttc
SCALE = 2

# Same sample values as the other Volt previews, plus the Edge Hub readings.
SAMPLE = {
    'CPU usage': 38, 'CPU temperature': 68, 'CPU power': 62, 'CPU clock': 4950, 'RAM usage': 9626,
    'GPU1 usage': 97, 'GPU1 temperature': 62, 'GPU1 power': 320, 'GPU1 clock': 2810, 'GPU1 memory usage': 9626,
    'GPU1 memory temperature': 58, 'Framerate': 98, 'Framerate 1% Low': 84, 'Frametime': 6.9,
    'GPU 12VHPWR Voltage': 12.10,
    'GPU 1 Connector': 41, 'Hub Ambient': 29, 'GPU 2 Connector': 0,
    'Connector Warning Limit': 60, 'Connector Shutdown Limit': 70,
}
AFTERBURNER = {'00000050': 'Framerate', '00000055': 'Framerate 1% Low', '00000020': 'GPU1 clock'}


def read_ovl(path):
    sections, cur = [], None
    with open(path, encoding='cp1252') as f:
        for line in f.read().splitlines():
            m = re.match(r'^\[(.+)\]$', line)
            if m:
                cur = {'_name': m.group(1)}
                sections.append(cur)
            elif cur is not None and '=' in line:
                k, v = line.split('=', 1)
                cur[k] = v
    get = lambda p: [s for s in sections if re.match(p + r'\d+$', s['_name'])]
    settings = next(s for s in sections if s['_name'] == 'Settings')
    return settings, get('Source'), get('Layer')


def raw_value(src, sample):
    if src.get('Provider') == 'HwInfo':
        return sample[src['ReadingName']]
    if src.get('Provider') == 'MSI Afterburner':
        return sample[AFTERBURNER[src['SrcId']]]
    return sample.get(src.get('ID'), 0)


def evaluate(sources, sample):
    """Source values after their formulas; formulas may reference other sources by "name"."""
    vals = {}
    for _ in range(4):   # formulas can depend on sources defined later
        for s in sources:
            x = raw_value(s, sample)
            f = s.get('Formula', '').strip()
            if f:
                expr = re.sub(r'"([^"]+)"', lambda m: repr(vals.get(m.group(1), 0)), f)
                try:
                    x = eval(expr, {'__builtins__': {}}, {'x': x})
                except ZeroDivisionError:
                    x = 0
            vals[s['Name']] = float(x)
    return vals


def fmt(src, v):
    f = src.get('Format') or '%.0f'
    return f % v


def text_color(spec, vals):
    """RTSS colour spec: colour[,lo,hi,colour,lo,hi,...],(source,mode). Mode 1 blends inside a range."""
    m = re.match(r'^(.*?),?\((.+),(\d)\)$', spec)
    if not m:
        return spec.split(',')[0]
    parts = m.group(1).split(',')
    v = vals.get(m.group(2), 0)
    blend = m.group(3) == '1'
    bands = []   # (colour, lo, hi)
    i = 0
    while i < len(parts):
        c = parts[i]
        lo = parts[i + 1] if i + 1 < len(parts) else ''
        hi = parts[i + 2] if i + 2 < len(parts) else ''
        bands.append((c, float(lo) if lo else -math.inf, float(hi) if hi else math.inf))
        i += 3
    for k, (c, lo, hi) in enumerate(bands):
        if lo <= v < hi or (k == len(bands) - 1 and v >= lo):
            if blend and k > 0 and math.isfinite(hi) and hi > lo:
                return lerp_hex(bands[k - 1][0], c, (v - lo) / (hi - lo))
            return c
    return bands[0][0]


def lerp_hex(a, b, t):
    a, b = [int(a[i:i + 2], 16) for i in (0, 2, 4)], [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return ''.join('%02X' % round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


_fonts = {}


def font(px):
    px = max(1, round(px))
    if px not in _fonts:
        _fonts[px] = ImageFont.truetype(FONT_FILE, px, index=FONT_BOLD)
    return _fonts[px]


def render(ovl_path, sample):
    settings, sources, layers = read_ovl(ovl_path)
    atlas = Image.open(os.path.join(os.path.dirname(ovl_path), settings['EmbeddedImage'])).convert('RGBA')
    vals = evaluate(sources, sample)
    by_name = {s['Name']: s for s in sources}
    xs = [int(l['PositionX']) for l in layers]
    ys = [int(l['PositionY']) for l in layers]
    x0, y0 = min(xs), min(ys)
    w = max(int(l['PositionX']) + max(int(l.get('ExtentX', 0)), 200) for l in layers) - x0
    h = max(int(l['PositionY']) + max(int(l.get('ExtentY', 0)), 40) for l in layers) - y0
    img = Image.new('RGBA', (w * SCALE, h * SCALE), (0, 0, 0, 0))
    base = abs(int(re.search(r'FontHeight=(-?\d+)', open(ovl_path, encoding='cp1252').read()).group(1)))

    def blit(sx, sy, sw, sh, x, y, ew, eh):
        crop = atlas.crop((sx, sy, sx + sw, sy + sh)).resize(((ew or sw) * SCALE, (eh or sh) * SCALE), Image.LANCZOS)
        img.alpha_composite(crop, (x * SCALE, y * SCALE))

    for l in layers:
        t = l['Text']
        x, y = int(l['PositionX']) - x0, int(l['PositionY']) - y0
        ex, ey = int(l.get('ExtentX', 0)), int(l.get('ExtentY', 0))
        m = re.match(r'^<I=(-?\d+),(-?\d+),(\d+),(\d+),(\d+),(\d+)>$', t)
        if m:
            _, _, sx, sy, sw, sh = map(int, m.groups())
            blit(sx, sy, sw, sh, x, y, ex, ey)
            continue
        m = re.match(r'^<AI=([^,]+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(\d+),(\d+),(\d+),(\d+),(\d+),(\d+),\d+>$', t)
        if m:
            v = vals.get(m.group(1), 0)
            lo, hi = float(m.group(4)), float(m.group(5))
            ax, ay, fw, fh, frames, cols = map(int, m.groups()[5:])
            k = min(frames - 1, max(0, round((v - lo) / (hi - lo) * (frames - 1))))
            blit(ax + (k % cols) * fw, ay + (k // cols) * fh, fw, fh, x, y, ex, ey)
            continue
        if t.startswith('<G='):
            color = rgb(l.get('TextColor', '30D158'))
            rnd = random.Random(7)
            pts = [((x + i) * SCALE, (y + ey - 3 + rnd.uniform(-1.2, 1.2)) * SCALE) for i in range(0, ex + 1, 2)]
            ImageDraw.Draw(img).line(pts, fill=color, width=SCALE)
            continue
        text = t
        for name in sorted(by_name, key=len, reverse=True):   # longest first: "%Framerate 1% Low%" contains a %
            text = text.replace('%' + name + '%', fmt(by_name[name], vals[name]))
        text = text.replace('<FT>', '%.1f' % sample['Frametime'])
        size = base * int(l.get('Size', 100)) / 100
        f = font(size * SCALE)
        d = ImageDraw.Draw(img)
        tw = d.textlength(text, font=f) / SCALE
        asc, desc = f.getmetrics()
        cell = (asc + desc) / SCALE
        origin = int(l.get('ExtentOrigin', 0))
        tx, ty = x, y
        if ex and origin == 4:
            tx = x + (ex - tw) / 2
        elif ex and origin == 2:
            tx = x + ex - tw
        if ey and origin in (2, 4):
            ty = y + (ey - cell) / 2
        d.text((tx * SCALE, ty * SCALE), text, font=f, fill=rgb(text_color(l.get('TextColor', 'FFFFFF'), vals)))
    return img.crop(img.getbbox())


def background(w, h, seed=3):
    """Dusk sky over soft hills, like the other overlay previews."""
    bg = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(bg)
    top, bottom = (38, 60, 110), (70, 92, 140)
    for yy in range(h):
        t = yy / max(1, h - 1)
        d.line([(0, yy), (w, yy)], fill=tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    rnd = random.Random(seed)
    for layer, (col, base_y, amp) in enumerate([((92, 96, 140), 0.55, 0.18), ((52, 86, 80), 0.75, 0.12), ((34, 62, 52), 0.9, 0.08)]):
        phase = rnd.uniform(0, 6)
        pts = [(xx, h * base_y - h * amp * (0.6 * math.sin(xx / w * 5 + phase) + 0.4 * math.sin(xx / w * 13 + phase * 2)))
               for xx in range(0, w + 8, 8)]
        d.polygon(pts + [(w, h), (0, h)], fill=col)
    return bg.filter(ImageFilter.GaussianBlur(6))


def label(img, text, x, y):
    ImageDraw.Draw(img).text((x, y), text, font=font(13 * SCALE), fill=(255, 255, 255, 255))


def sheet(rows, pad=20 * SCALE, gap=26 * SCALE):
    """Stacks (title, image) rows on one background, each with its title above it."""
    w = max(im.width for _, im in rows) + 2 * pad
    title_h = 22 * SCALE
    h = pad + sum(title_h + im.height + gap for _, im in rows) - gap + pad
    out = background(w, h)
    y = pad
    for title, im in rows:
        label(out, title, pad, y)
        y += title_h
        out.alpha_composite(im, (pad, y))
        y += im.height + gap
    return out


VARIANTS = [
    ('12V-2x6 Ring', 'volt_sleek_meters_universal_12v_conn_ring_smoke.ovl'),
    ('12V-2x6 Ring Power', 'volt_sleek_meters_universal_12v_conn_ring_power_smoke.ovl'),
    ('12V-2x6 Thermometer', 'volt_sleek_meters_universal_12v_conn_thermometer_smoke.ovl'),
    ('12V-2x6 Bar', 'volt_sleek_meters_universal_12v_conn_bar_smoke.ovl'),
    ('12V-2x6', 'volt_sleek_meters_universal_12v_conn_smoke.ovl'),
    ('CONN (next to 12V)', 'volt_sleek_meters_universal_conn_smoke.ovl'),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--conn', type=float, default=SAMPLE['GPU 1 Connector'], help='connector temperature to show')
    ap.add_argument('--out', default=OUT_DIR)
    args = ap.parse_args()
    sample = dict(SAMPLE, **{'GPU 1 Connector': args.conn})
    os.makedirs(os.path.join(args.out, 'volt'), exist_ok=True)
    os.makedirs(os.path.join(args.out, 'thumbs'), exist_ok=True)

    rows = [(title, render(os.path.join(CONN_DIR, f), sample)) for title, f in VARIANTS]
    sheet(rows).convert('RGB').save(os.path.join(args.out, 'volt', 'sleek-meters-universal-connector.png'), optimize=True)

    # How the connector temperature and its gauges change from cool to the shutdown limit.
    ring, thermo = VARIANTS[0][1], VARIANTS[2][1]
    states = []
    for temp, desc in [(41, 'cool'), (63, 'past the warning limit'), (67, 'over halfway to shutdown')]:
        s = dict(sample, **{'GPU 1 Connector': temp})
        for title, f in [('Ring', ring), ('Thermometer', thermo)]:
            states.append(('%s · %d° %s' % (title, temp, desc), render(os.path.join(CONN_DIR, f), s)))
    sheet(states).convert('RGB').save(os.path.join(args.out, 'volt', 'sleek-meters-universal-connector-states.png'), optimize=True)

    thumb = rows[0][1]
    pad = 18 * SCALE
    out = background(thumb.width + 2 * pad, thumb.height + 2 * pad, seed=5)
    out.alpha_composite(thumb, (pad, pad))
    out.convert('RGB').save(os.path.join(args.out, 'thumbs', 'volt-sleek-meters-universal-connector.png'), optimize=True)
    print('Wrote previews to', args.out)


if __name__ == '__main__':
    main()
