"""Review nominal text overlaps at one print width. Optional Playwright and Pillow.
Only the output of draw.render is loaded. No user-provided SVG or HTML is executed.
"""
from pathlib import Path
import argparse
import hashlib
from io import BytesIO
import json
import math

from draw import render, require
from audit import css_review
from evidence import strict_load


def validate_pairs(pairs, allowed):
    """Do not silently discard a stale label ID or a repeated candidate."""
    require(type(pairs) is list and len(pairs) <= 500, 'supply a list of up to 500 pairs')
    result = set()
    for p in pairs:
        require(type(p) is list and len(p) == 2 and all(type(k) is str and k in allowed for k in p)
                and p[0] != p[1], 'unknown, identical or malformed label IDs')
        key = tuple(sorted(p))
        require(key not in result, 'repeated pair')
        result.add(key)
    return result


def pixel_test(left, right):
    """Two sets of (x,y) points in the same page pixel coordinates."""
    require(left and right, 'no measured paint')
    if len(left) > len(right):
        left, right = right, left
    direct = len(left & right)
    adjacent = sum(any((x + i, y + j) in right for i in (-1, 0, 1) for j in (-1, 0, 1))
                   for x, y in left if (x, y) not in right)
    return direct, adjacent


def level(core, fringe, adjacent):
    require(all(type(n) is int and n >= 0 for n in (core, fringe, adjacent)) and fringe >= core,
            'inconsistent coverage counts')
    if core:
        return 'paint-overlap'
    if fringe:
        return 'antialias-overlap'
    if adjacent:
        return 'adjacent-pixels'
    return 'separate-at-this-resolution'


def review(job, spec, truth=None, dpi=180, extra=None):
    """Job is an offline Proof context. The check never changes the specification."""
    from PIL import Image
    require(type(dpi) is int and 90 <= dpi <= 400, 'proof dpi must be 90..400')
    canonical = render(spec)
    w, h = spec['view']
    mm = spec['mm']
    require(10 <= mm <= 400, 'width must be 10..400 mm')
    px = round(mm * dpi / 25.4)
    py = math.ceil(px * h / w)
    require(px <= 6600 and 1 <= py <= 11000 and px * py <= 17000000, 'reduce proof DPI')
    # No font, image, script or style URL is fetched. Retain all transforms and pen positions.
    html = ('<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
            'content="default-src \'none\'; style-src \'unsafe-inline\'">'
            '<style>body{margin:0;padding:0;background:white}svg{width:' + str(px) +
            'px;height:auto;display:block}</style>' + canonical.split(b'?>', 1)[1].decode('utf-8'))
    page = job.pg
    job.net.clear()
    old_size = page.viewport_size
    try:
        page.set_viewport_size({'width': px + 1, 'height': py + 1})
        page.set_content(html, wait_until='load')
        page.evaluate('document.fonts.ready')
        boxes = page.evaluate("""() => Array.from(document.querySelectorAll('svg text'),e=>{
            const r=e.getBoundingClientRect();
            return [e.id,r.left,r.top,r.right,r.bottom,e.textContent];
        })""")
        user = [[k, x*w/px, y*w/px, u*w/px, v*w/px, s] for k, x, y, u, v, s in boxes]
        flags = css_review(spec, truth, user)
        ids = {k: (x, y, u, v) for k, x, y, u, v, _ in boxes}
        outside = [k for k, x, y, u, v, _ in user
                   if x < -.01 or y < -.01 or u > w + .01 or v > h + .01]
        pairs = validate_pairs(flags['nominalOverlap'], ids)
        pairs.update(validate_pairs([] if extra is None else extra, ids))
        require(len(pairs) <= 500, 'split the review into smaller panels')
        page.evaluate("""() => {
            for (const e of document.querySelectorAll('svg rect,svg circle,svg polygon,svg polyline,svg line,svg path,svg text')) {
                e.style.visibility='hidden';
            }
        }""")
        budget = 3000000

        def mask(k):
            nonlocal budget
            page.evaluate("""id=>{
                for (const e of document.querySelectorAll('svg text')) e.style.visibility='hidden';
                const label=document.getElementById(id);
                label.style.visibility='visible'; label.style.fill='black';
            }""", k)
            x, y, u, v = ids[k]
            x, y = max(0, math.floor(x) - 3), max(0, math.floor(y) - 3)
            width, height = min(px, math.ceil(u) + 3) - x, min(py, math.ceil(v) + 3) - y
            require(width > 0 and height > 0 and width * height < 1000000, 'invalid glyph clip')
            budget -= width * height
            require(budget >= 0, 'too many glyph pixels; split the panels or reduce resolution')
            png = page.screenshot(clip=dict(x=x, y=y, width=width, height=height), animations='disabled')
            with Image.open(BytesIO(png)) as image:
                require(image.size == (width, height), 'use device scale factor 1')
                gray = image.convert('L').tobytes()
            result = [{(x + i % width, y + i // width) for i, value in enumerate(gray)
                       if value <= 255 - threshold} for threshold in (128, 8)]
            require(result[1], 'label has no visible paint')
            return result

        masks = {k: mask(k) for k in sorted({label for pair in pairs for label in pair})}
        observations = []
        for a, b in sorted(pairs):
            c, u = masks[a]
            d, v = masks[b]
            core, near = pixel_test(c, d) if c and d else (0, 0)
            fringe, _ = pixel_test(u, v)
            status = level(core, fringe, near) if c and d else 'weak-ink-inspect'
            observations.append(dict(pair=[a, b], corePixels=core,
                                     anyPixels=fringe, adjacentCorePixels=near, result=status))
        require(not job.net, 'unexpected network request')
        return dict(schema='portable-glyph-review/1', widthMM=mm, dpi=dpi, widthPixels=px,
                    renderer='Chromium ' + job.browser.version, requests=len(job.net),
                    svgSHA256=hashlib.sha256(canonical).hexdigest(), cssReview=flags,
                    browserTextOutside=outside, checked=observations,
                    scope='Nominal CSS pairs plus explicit pairs, not a general clearance certificate. '
                          'Black-on-white isolated glyphs, coverage thresholds 128/255 and 8/255, '
                          'one-pixel adjacency. Recheck the final composite, outlines, axes and print.')
    finally:
        page.set_content('<!doctype html><title>Done</title>')
        if old_size:
            page.set_viewport_size(old_size)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec', type=Path)
    p.add_argument('--chrome', type=Path, required=True, help='Trusted local Chromium executable')
    p.add_argument('--truth', type=Path)
    p.add_argument('--extra', type=Path, help='JSON list of additional label ID pairs')
    p.add_argument('--dpi', type=int, default=180)
    p.add_argument('--out', type=Path, required=True, help='A new JSON file')
    a = p.parse_args(argv)
    from dual_proof import Proof
    def read(f):
        return None if not f else strict_load(f.read_text(encoding='utf-8'))
    with Proof(a.chrome) as job:
        report = review(job, read(a.spec), read(a.truth), a.dpi, read(a.extra))
    with a.out.open('x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
    print('Measured pairs:', len(report['checked']), 'at dpi', a.dpi)
    return int(bool(report['browserTextOutside'] or report['cssReview']['outsideCell']
                    or report['cssReview']['foreignCell']
                    or any(row['result'] != 'separate-at-this-resolution' for row in report['checked'])))


if __name__ == '__main__':
    raise SystemExit(main())
