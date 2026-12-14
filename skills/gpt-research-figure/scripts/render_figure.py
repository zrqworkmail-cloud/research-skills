#!/usr/bin/env python3
"""Render an SVG at its declared physical size, after a paired-manifest audit."""
import argparse,json
from pathlib import Path
from validate_figure import audit
from compose_figure import S

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('svg',type=Path);p.add_argument('png',type=Path);p.add_argument('--dpi',type=int,default=S['render']['preview_dpi']);a=p.parse_args()
    r=audit(a.svg)
    if r['errors']:raise SystemExit(json.dumps(r,indent=2,ensure_ascii=False))
    import cairosvg
    if not 72<=a.dpi<=1200:raise ValueError('dpi must be 72..1200')
    a.png.parent.mkdir(parents=True,exist_ok=True);cairosvg.svg2png(url=str(a.svg),write_to=str(a.png),dpi=a.dpi)
    print(a.png)
if __name__=='__main__':main()
