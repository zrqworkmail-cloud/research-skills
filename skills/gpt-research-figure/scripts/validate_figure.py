#!/usr/bin/env python3
"""Audit SVG produced by compose_figure.py and its paired graph manifest.
This checks declared geometry and ports, not model mathematics or arbitrary SVGs.
"""
import argparse, hashlib, itertools, json, math, re
from pathlib import Path
from xml.etree import ElementTree as E
from compose_figure import (S,P,FONT,NS,box,expand,overlap,seg_hit,cross,common_segment,port,point,text_box,prepare)

def audit(svg):
    svg=Path(svg); m=json.loads(svg.with_suffix('.manifest.json').read_text()); root=E.parse(svg).getroot()
    errors=[];warnings=[];fonts={};labels=[];checks={}
    def fail(msg):errors.append(msg)
    def warn(msg):
        if msg not in warnings:warnings.append(msg)
    if hashlib.sha256(svg.read_bytes()).hexdigest()!=m['sha256']:fail('SVG/manifest hash mismatch; recompose after edits')
    w,h=m['width_pt'],m['height_pt'];bounds=(0,0,w,h);nodes=m['nodes'];edges=m['edges']
    try:
        parsed=list(map(float,root.get('viewBox','').split()));
        if parsed!=[0,0,w,h] or abs(float(root.get('width','0pt').removesuffix('pt'))-w)>1e-6 or abs(float(root.get('height','0pt').removesuffix('pt'))-h)>1e-6:fail('Physical size or viewBox mismatch')
        rebuilt,expected,ew,eh=prepare(m['source_spec'])
        if rebuilt!=nodes or (ew,eh)!=(w,h) or [(e['src'],e['dst']) for e in expected]!=[(e['src'],e['dst']) for e in edges]:fail('Graph differs from declared source spec')
    except Exception as exc:fail('Graph revalidation: '+str(exc))
    allowed={S['background'],S['ink'],S['outline'],'none',*[c for palette in P.values() for c in palette.values()]}
    def contains(outer,inner,tol=.2):return all((inner[i]>=outer[i]-tol if i<2 else inner[i]<=outer[i]+tol) for i in range(4))
    def scan(el,dx=0,dy=0,family=FONT['latin'],owner=None):
        kind=el.tag.split('}')[-1];id=el.get('id')
        if id in nodes:owner=id
        tr=el.get('transform')
        if tr:
            q=re.fullmatch(r'translate\(([-.\d]+)[ ,]+([-.\d]+)\)',tr)
            if not q:fail('Unsupported transform: '+tr);return
            dx+=float(q[1]);dy+=float(q[2])
        family=el.get('font-family',family).split(',')[0].strip()
        for attr in ('fill','stroke'):
            if attr in el.attrib and el.get(attr) not in allowed:fail('Color outside V2 palette: '+el.get(attr))
        if kind=='text':
            txt=''.join(el.itertext());size=float(el.get('font-size','0'));bold=el.get('font-weight')=='bold'
            if size<FONT['min_regular_pt']:fail(f'Text below {FONT["min_regular_pt"]} pt: {txt}')
            try:
                b,actual=text_box(txt,dx+float(el.get('x','0')),dy+float(el.get('y','0')),size,el.get('text-anchor','start'),bold,family)
                fonts[family+(' Bold' if bold else '')]=actual
                if actual.casefold()!=family.casefold():warn(f'Font fallback: {family} -> {actual}')
                if not contains(bounds,b):fail('Text clipped: '+txt)
                if owner and not contains(box(nodes[owner]),b):fail(f'Text overflow in {owner}: {txt}')
                labels.append((txt,b,owner))
            except Exception as exc:fail(f'Text measurement failed: {txt}: {exc}')
        elif kind in ('image','use','foreignObject','script'):fail('Unsupported SVG content: '+kind)
        for child in el:scan(child,dx,dy,family,owner)
    scan(root)
    for (a,ab,ao),(b,bb,bo) in itertools.combinations(labels,2):
        if overlap(ab,bb):fail(f'Text collision: {a} / {b}')
    for txt,b,owner in labels:
        for n in nodes.values():
            if n['id']!=owner and overlap(b,box(n)):fail(f'Text covers node {n["id"]}: {txt}')
    actual_edges={}
    for g in root.iter('{'+NS+'}g'):
        if g.get('data-src') is None:continue
        key=(g.get('data-src'),g.get('data-dst'));path=g.find('{'+NS+'}path')
        if key in actual_edges or path is None:fail('Duplicate or missing SVG edge path')
        else:actual_edges[key]=path.get('d')
    if set(actual_edges)!={(e['src'],e['dst']) for e in edges}:fail('SVG edge set differs from manifest')
    allsegs=[]
    for e in edges:
        try:
            a,ap=e['src'].split('.');b,bp=e['dst'].split('.');pa,pb=port(nodes[a],ap),port(nodes[b],bp)
            pts=list(map(tuple,e['points']));segs=list(zip(pts,pts[1:]))
            expected_path='M'+' L'.join(f'{x:g} {y:g}' for x,y in pts)
            if actual_edges.get((e['src'],e['dst']))!=expected_path:fail('SVG path differs from manifest')
            if not segs or pts[0]!=point(nodes[a],pa) or pts[-1]!=point(nodes[b],pb):fail(f'Port endpoint mismatch: {e["src"]} -> {e["dst"]}')
            if pa['direction']!='out' or pb['direction']!='in':fail('Wrong port direction')
            if 'shape' not in pa or 'shape' not in pb:warn('Some edges lack both declared shapes; semantics require manual verification')
            for p in pts:
                if not all(math.isfinite(x) for x in p) or not (0<=p[0]<=w and 0<=p[1]<=h):fail('Edge outside canvas')
            for j,(u,v) in enumerate(segs):
                if u==v or (u[0]!=v[0] and u[1]!=v[1]):fail('Zero-length or nonorthogonal segment');continue
                for n in nodes.values():
                    if (n['id']==a and j==0) or (n['id']==b and j==len(segs)-1):continue
                    if seg_hit(u,v,expand(box(n),S['gap_pt']['edge_clearance'])):fail(f'Wire enters {n["id"]}: {e["src"]} -> {e["dst"]}')
                for txt,bb,_ in labels:
                    if seg_hit(u,v,expand(bb,.2)):fail(f'Wire crosses text: {txt}')
                allsegs.append((u,v,e['src'],e['dst']))
        except Exception as exc:fail('Edge audit: '+str(exc))
    for (a,b,s,t),(c,d,u,v) in itertools.combinations(allsegs,2):
        if (s,t)==(u,v):continue
        if cross(a,b,c,d):warn(f'Wire crossing: {s}->{t} / {u}->{v}; inspect manually')
        if common_segment(a,b,c,d) and s!=u:fail(f'Unrelated wires overlap: {s}->{t} / {u}->{v}')
    # Explicitly refuse to call automatic checks proof of scientific correctness.
    return dict(status='FAIL' if errors else 'PASS_WITH_WARNINGS' if warnings else 'PASS',errors=list(dict.fromkeys(errors)),warnings=warnings,checks={'nodes':len(nodes),'edges':len(edges),'text_labels':len(labels),'width_pt':w,'height_pt':h},fonts=fonts,manual_review_required=['verify actual model equations, dimensions, branch semantics and references','inspect rendered output at target print width','inspect crossings, arrowheads and precise font glyph coverage','confirm scientific figures are not confused with schematic examples'])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('svg',type=Path);p.add_argument('--report',type=Path);a=p.parse_args();r=audit(a.svg);s=json.dumps(r,indent=2,ensure_ascii=False);print(s)
    if a.report:a.report.write_text(s+'\n')
    return bool(r['errors'])
if __name__=='__main__':raise SystemExit(main())
