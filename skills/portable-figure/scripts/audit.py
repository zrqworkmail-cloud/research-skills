"""Screen a generated plate. A measured screen is not editorial or scientific approval."""
import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
from itertools import combinations
from geometry import overlap, touches, segments, crosses, inside
from draw import render, require, EDGE, name, number, resolve

def ink_from_csv(raw,spec):
    """Read Inkscape --query-all CSV into view units. Confirm the root using an exact white paper rect if present."""
    scale=spec['view'][0]*25.4/(96*spec['mm'])
    boxes={}
    for row in csv.reader(raw.splitlines()):
        if not row:continue
        ident,x,y,w,h=row
        require(ident not in boxes,'duplicate id in the ink measurement')
        x,y,w,h=(float(z)*scale for z in (x,y,w,h))
        require(all(math.isfinite(z) for z in (x,y,w,h)) and w>=0 and h>=0,'invalid ink bounds')
        boxes[ident]=[x,y,x+w,y+h]
    return boxes

def digest(buf):
    return hashlib.sha256(buf).hexdigest()

def multiset(values):
    return Counter(tuple(v) if isinstance(v,list) else v for v in values)

def compare(got,truth):
    missing=multiset(truth)-multiset(got)
    extra=multiset(got)-multiset(truth)
    return {'missing':sorted(missing.elements()),'extra':sorted(extra.elements())}

def screen(spec,truth=None,raw=None,csv_ink=None,widths=None):
    encoded=render(spec)
    if raw is not None:require(raw==encoded,'SVG differs from spec; regenerate or review edits separately')
    measured=csv_ink is not None
    boxes=ink_from_csv(csv_ink,spec) if measured else {}
    w,h=spec['view']
    floors=resolve("generic")["minimumPt"]
    nodes=[];edges=[];words={};paths={};primitives=[];stroke=[];rects={}
    for gid,kind,items,*ends in spec['groups']:
        if kind=='node':nodes.append(gid)
        if kind in EDGE:edges.append([kind,*ends])
        for i,item in enumerate(items,1):
            ident='item-'+gid+'-'+str(i)
            primitives.append(ident)
            if item[0]=="r":rects[ident]=item
            if item[0]=='t':
                words[ident]=item
            elif item[-3]!='none':
                stroke.append((ident,item[-2]))
            if kind in EDGE and item[0] in ('p','b','l'):
                paths[ident]=(gid,item,list(segments(item)))
    unverified=[];bad=[];checks={};indices=set();inside_rules=[]
    if truth is not None:
        require(truth.get('schema')=='portable-truth/1','bad truth schema')
        require(all(isinstance(truth.get(k),list) for k in ('nodes','edges','labels')),'expected lists required')
        require(len(set(truth['nodes']))==len(truth['nodes']) and truth['nodes'] and truth['labels'],'duplicate or empty truth')
        for i in truth['nodes']:name(i)
        for kind,s,t in truth['edges']:
            require(kind in EDGE and s in truth['nodes'] and t in truth['nodes'],'invalid reference edge')
        for term in truth['labels']:require(isinstance(term,str) and term.strip(),'empty expected label')
        indices=set(truth.get('indices',[]))
        for label,box,padding in truth.get('inside',[]):
            number(padding)
            require(label in words and box in rects and padding>=0,'invalid containment rule')
            inside_rules.append((label,box,padding))
        require(indices<=words.keys(),'unknown small-label designation')
        for key,values in [('nodes',nodes),('edges',edges),('labels',[q[3]for q in words.values()])]:
            checks[key]=compare(values,truth[key])
            if any(checks[key].values()):bad.append(key+'Mismatch')
    else:
        unverified.append('no independent expected graph and labels')
    if not measured:unverified.append('no measured ink bounds')
    if raw is None:unverified.append('no SVG byte comparison')
    pathless=sorted(set(g[0]for g in spec['groups']if g[1] in EDGE)-set(row[0]for row in paths.values()))
    if pathless:unverified.append('edge groups without a checkable line or polygon')
    # Proper crossings can be distinguished from touching junctions, not from intended overpasses.
    crossings=[]
    for (i,(g,_,u)),(j,(k,_,v)) in combinations(paths.items(),2):
        if g!=k and any(crosses(a,b,c,d)for a,b,_ in u for c,d,_ in v):
            crossings.append([i,j])
    if crossings:bad.append('inspectProperCrossings')
    issues={'missingInk':[],'outside':[],'textOverlap':[],'routeText':[],'properCrossings':crossings,'pathlessEdges':pathless}
    issues['outsideCell']=[]
    if measured:
        for label,box,pad in inside_rules:
            if label not in boxes:continue
            _,x,y,ww,hh,rx,_,st,sw,_=rects[box]
            if st!='none':pad+=sw/2
            left,top,right,bottom=boxes[label]
            if left<x+pad or top<y+pad or right>x+ww-pad or bottom>y+hh-pad:
                issues['outsideCell'].append([label,box])
        if issues['outsideCell']:bad.append('outsideCell')
        if 'item-paper-1' in boxes:
            m=boxes['item-paper-1']
            require(all(abs(x-y)<max(w,h)*1e-4 for x,y in zip(m,[0,0,w,h])),'paper and ink units differ')
        for key in primitives:
            if key not in boxes:
                issues['missingInk'].append(key)
                continue
            x,y,a,b=boxes[key]
            if max(-x,-y,a-w,b-h)>max(w,h)*1e-5:issues['outside'].append(key)
            if key in words and (a<=x or b<=y):issues['missingInk'].append(key)
        for i,j in combinations([k for k in words if k in boxes],2):
            if overlap(boxes[i],boxes[j]):issues['textOverlap'].append([i,j])
        for k,(_,q,route) in paths.items():
            for t in words:
                if t not in boxes:continue
                rect=boxes[t]
                if any(touches(p,z,rect,pad)for p,z,pad in route) or (q[0]=='p' and q[2]!='none' and inside(rect[:2],q[1])):
                    issues['routeText'].append([k,t])
        bad.extend(key for key in ('missingInk','outside','textOverlap','routeText')if issues[key])
    target_widths=widths or [spec['mm']]
    profiles=[]
    require(bool(words),'no visible labels')
    for mm in target_widths:
        number(mm,True)
        factor=mm*72/25.4/w
        profile={'widthMM':mm,'heightMM':round(h*mm/w,2)}
        for key,pairs,minimum in [('body',[(k,u[4])for k,u in words.items()if k not in indices],floors['body']),
                                  ('index',[(k,u[4])for k,u in words.items()if k in indices],floors['index']),
                                  ('line',stroke,floors['line'])]:
            require(pairs or key!='body','at least one body label is required')
            profile[key+'Count']=len(pairs)
            profile[key+'MinPt']=round(min(z*factor for _,z in pairs),3)if pairs else None
            failed=[k for k,z in pairs if z*factor+1e-8<minimum]
            profile[key+'TooSmall']=failed
            if failed and mm==spec['mm']:bad.append(key+'AtNativeWidth')
        profile['typeFloorCoverage100']=round(100*(1-(len(profile['bodyTooSmall'])+len(profile['indexTooSmall']))/len(words)),2)
        profile['lineFloorCoverage100']=round(100*(1-len(profile['lineTooSmall'])/len(stroke)),2) if stroke else None
        profiles.append(profile)
    if spec['mm'] not in target_widths:unverified.append('native width not screened')
    return {'schema':'portable-screen/1','svgSHA256':digest(encoded),'inkSHA256':digest(csv_ink.encode())if measured else None,
            'screen':'review' if bad else 'incomplete' if unverified else 'clear-for-visual-review',
            'alerts':bad,'notVerified':unverified,'issues':issues,'counts':{'nodes':len(nodes),'edges':len(edges),'labels':len(words),'primitives':len(primitives)},
            'proofs':profiles,'comparisons':checks,
            'scope':'Generated SVG and expected directed multigraph / live-label inventory. Ink only if supplied. Inspect implicit joins, clipping, curve tangencies, interior art, substitutions and scientific meaning independently.'}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec',type=Path)
    for flag in ('--svg','--truth','--ink'):p.add_argument(flag,type=Path)
    p.add_argument('--mm',type=float,nargs='+')
    p.add_argument('--strict',action='store_true')
    a=p.parse_args(argv)
    try:
        src=lambda f:json.loads(f.read_text(encoding='utf-8'))
        out=screen(src(a.spec),src(a.truth) if a.truth else None,
                   a.svg.read_bytes() if a.svg else None,a.ink.read_text(encoding='utf-8') if a.ink else None,a.mm)
        print(json.dumps(out,ensure_ascii=False,indent=2))
        return int(a.strict and out['screen']!='clear-for-visual-review')
    except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError,AttributeError) as e:
        print('Cannot screen:',e,file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
