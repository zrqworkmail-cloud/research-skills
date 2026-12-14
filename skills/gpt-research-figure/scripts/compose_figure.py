#!/usr/bin/env python3
"""V2 port-aware composer for declared DAGs; explicit positions for cycles.
Coordinates are final-print points. The manifest binds the SVG to its graph.
Requires Pillow and fontconfig for text metrics; CairoSVG only for rendering.
"""
import argparse, copy, hashlib, heapq, json, math, re, subprocess
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as E

ROOT = Path(__file__).resolve().parents[1]
S = json.loads((ROOT/'assets/style-tokens.json').read_text())
LIB = {n['id']: n for n in json.loads((ROOT/'assets/primitives/index.json').read_text())['components']}
NS = 'http://www.w3.org/2000/svg'
E.register_namespace('', NS)
P = S['palette']; FONT = S['font']; FS = FONT['size_pt']; SW = S['stroke_pt']; INK = S['ink']; LINE = S['outline']
CLEAR = S['gap_pt']['edge_clearance']; GAP = S['gap_pt']['node_default']; MARGIN = 12

def tag(parent, name, **a):
    return E.SubElement(parent, '{'+NS+'}'+name, {k.replace('_','-'):str(v) for k,v in a.items()})

def require(ok, msg):
    if not ok: raise ValueError(msg)

def ident(s):
    require(isinstance(s,str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*',s), f'Invalid ID: {s}')
    return s

def number(x):
    require(type(x) in (int,float) and math.isfinite(x), f'Nonfinite or invalid coordinate: {x}')
    return float(x)

@lru_cache(None)
def font_match(family, bold=False):
    out = subprocess.check_output(['fc-match','-f','%{family}|%{file}|%{index}',family+(':style=Bold' if bold else ':style=Regular')], text=True)
    actual,path,index = out.split('|')
    if family == FONT['cjk'] and family.casefold() not in actual.casefold():
        out = subprocess.check_output(['fc-match','-f','%{family}|%{file}|%{index}','Noto Sans CJK SC'+(':style=Bold' if bold else ':style=Regular')], text=True)
        actual,path,index = out.split('|')
    require(bool(path), f'No font: {family}')
    return actual.split(',')[0], path, int(index or 0)

def family_for(text):
    cjk = bool(re.search('[\u3400-\u9fff]',text))
    latin = bool(re.search('[A-Za-z0-9]',text))
    require(not(cjk and latin), 'Mixed Chinese/Latin label: split into separate text nodes')
    return FONT['cjk'] if cjk else FONT['latin']

@lru_cache(None)
def metrics(text, family, size, bold=False):
    from PIL import ImageFont
    actual,path,index = font_match(family,bold)
    f = ImageFont.truetype(path, max(1,round(size*16)), index=index)
    a,b,c,d = f.getbbox(text,anchor='ls')
    return f.getlength(text)/16, (a/16,b/16,c/16,d/16), actual

def text_box(text,x,y,size,anchor='middle',bold=False,family=None):
    family = family or family_for(text)
    width,(l,t,r,b),actual = metrics(text,family,size,bold)
    shift = {'start':0,'middle':width/2,'end':width}[anchor]
    return (x-shift+l,y+t,x-shift+r,y+b),actual

def box(node): return (node['x'],node['y'],node['x']+node['w'],node['y']+node['h'])
def expand(b,d): return (b[0]-d,b[1]-d,b[2]+d,b[3]+d)
def overlap(a,b): return min(a[2],b[2])-max(a[0],b[0])>1e-6 and min(a[3],b[3])-max(a[1],b[1])>1e-6
def inside(p,b): return b[0]<p[0]<b[2] and b[1]<p[1]<b[3]
def seg_hit(a,c,b):
    if a[1]==c[1]: return b[1]<a[1]<b[3] and max(min(a[0],c[0]),b[0])<min(max(a[0],c[0]),b[2])
    if a[0]==c[0]: return b[0]<a[0]<b[2] and max(min(a[1],c[1]),b[1])<min(max(a[1],c[1]),b[3])
    raise ValueError('Nonorthogonal segment')

def simplify(points):
    out=[]
    for p in points:
        p=tuple(p)
        if out and out[-1]==p: continue
        if len(out)>=2 and ((out[-2][0]==out[-1][0]==p[0]) or (out[-2][1]==out[-1][1]==p[1])): out.pop()
        out.append(p)
    return out

def cross(a,b,c,d):
    # Strict intersection; shared endpoints are handled by port validation.
    if a[0]==b[0] and c[1]==d[1]: return min(c[0],d[0])<a[0]<max(c[0],d[0]) and min(a[1],b[1])<c[1]<max(a[1],b[1])
    if a[1]==b[1] and c[0]==d[0]: return cross(c,d,a,b)
    return False

def common_segment(a,b,c,d):
    if a[0]==b[0]==c[0]==d[0]: return min(max(a[1],b[1]),max(c[1],d[1]))>max(min(a[1],b[1]),min(c[1],d[1]))
    if a[1]==b[1]==c[1]==d[1]: return min(max(a[0],b[0]),max(c[0],d[0]))>max(min(a[0],b[0]),min(c[0],d[0]))
    return False

def port(n, name):
    p=next((p for p in n['ports'] if p['name']==name),None)
    require(p is not None,f"Unknown port {n['id']}.{name}")
    return p

def point(n,p): return (n['x']+p['x'],n['y']+p['y'])

def escape(n,p):
    x,y=point(n,p); l,t,r,b=box(n)
    side=p.get('side')
    if side is None and 'primitive' in n:
        if n['primitive']=='crossing' and p['name'].startswith('b_'):side='top' if p['direction']=='in' else 'bottom'
        elif LIB[n['primitive']]['category']=='03_operator' and p['name']=='b':side='top'
        else:side='left' if p['direction']=='in' else 'right'
    side=side or min([(p['x'],'left'),(n['w']-p['x'],'right'),(p['y'],'top'),(n['h']-p['y'],'bottom')])[1]
    require(side in ('left','right','top','bottom'),'Invalid port side')
    # Leave enough length for the terminal arrowhead and clearance.
    d=CLEAR+S['arrow_pt']['length']+1
    return {'left':(l-d,y),'right':(r+d,y),'top':(x,t-d),'bottom':(x,b+d)}[side]

def route(start, end, obstacles, w,h, previous):
    # Visibility grid derived from obstacle boundaries plus clearance points.
    xs=sorted({start[0],end[0],MARGIN/2,w-MARGIN/2,*[x for b in obstacles for x in (b[0],b[2])]})
    ys=sorted({start[1],end[1],MARGIN/2,h-MARGIN/2,*[y for b in obstacles for y in (b[1],b[3])]})
    xs=[x for x in xs if 1<=x<=w-1];ys=[y for y in ys if 1<=y<=h-1]
    require(start[0] in xs and end[0] in xs and start[1] in ys and end[1] in ys,'Port escape outside canvas')
    valid={(i,j) for i,x in enumerate(xs) for j,y in enumerate(ys) if not any(inside((x,y),b) for b in obstacles)}
    a=(xs.index(start[0]),ys.index(start[1]));z=(xs.index(end[0]),ys.index(end[1]))
    require(a in valid and z in valid,'Port escape blocked; increase spacing or change side')
    initial=(*a,0); heap=[(0,initial)];dist={initial:0};parent={};last=None
    while heap:
        cost,state=heapq.heappop(heap)
        if cost!=dist[state]:continue
        i,j,d=state
        if (i,j)==z:last=state;break
        for di,dj,nd in ((1,0,1),(-1,0,1),(0,1,2),(0,-1,2)):
            k,l=i+di,j+dj
            if (k,l) not in valid:continue
            p,q=(xs[i],ys[j]),(xs[k],ys[l])
            if any(seg_hit(p,q,b) for b in obstacles):continue
            penalty=sum(60*cross(p,q,u,v)+25*common_segment(p,q,u,v) for u,v in previous)
            new=cost+abs(p[0]-q[0])+abs(p[1]-q[1])+ (6 if d and d!=nd else 0)+penalty
            st=(k,l,nd)
            if new<dist.get(st,float('inf')):dist[st]=new;parent[st]=state;heapq.heappush(heap,(new,st))
    require(last is not None,'No obstacle-free orthogonal route; enlarge canvas or place nodes manually')
    pts=[]
    while True:
        pts.append((xs[last[0]],ys[last[1]]))
        if last==initial:break
        last=parent[last]
    return simplify(pts[::-1])

def prepare(spec):
    nodes={}
    for raw in spec['nodes']:
        n=copy.deepcopy(raw); id=ident(n['id']); require(id not in nodes and id not in ('wires','nodes'),f'Duplicate or reserved node {id}')
        if 'primitive' in n:
            p=LIB[n['primitive']]; n.update(w=p['width_pt'],h=p['height_pt'],ports=copy.deepcopy(p['ports']))
            n['label']=p['label'];require('role' not in raw,'Primitive overrides not supported; use a custom block')
        else:
            label=n['label'];size=number(n.get('size_pt',FS['node']));family=family_for(label)
            require(size>=FONT['min_regular_pt'],f'Font too small: {id}')
            tw,_,_=metrics(label,family,size)
            n['w']=number(n.get('w',max(36,math.ceil(tw+2*S['padding_pt']['node_x']))));n['h']=number(n.get('h',24));n['size_pt']=size
            n['ports']=n.get('ports',[dict(name='in',x=0,y=n['h']/2,direction='in',kind='tensor',side='left'),dict(name='out',x=n['w'],y=n['h']/2,direction='out',kind='tensor',side='right')])
            require(n.get('role','feature') in P,f'Invalid role: {id}')
        require(n['w']>0 and n['h']>0,f'Invalid size {id}')
        for p in n['ports']:
            ident(p['name']);require(p['direction'] in ('in','out') and p.get('kind'),f'Invalid port {id}')
            require(0<=number(p['x'])<=n['w'] and 0<=number(p['y'])<=n['h'],f'Port outside node {id}')
            if p['name'] in n.get('shapes',{}): p['shape']=n['shapes'][p['name']]
        require(len({p['name'] for p in n['ports']})==len(n['ports']),f'Duplicate port {id}')
        require(set(n.get('shapes',{}))<={p['name'] for p in n['ports']},f'Unknown declared shape port {id}')
        nodes[id]=n
    require(nodes,'Empty graph'); edges=[]; sinks=set();pred=defaultdict(set);succ=defaultdict(set)
    for raw in spec['edges']:
        e=copy.deepcopy(raw);a,ap=e['src'].split('.');b,bp=e['dst'].split('.');pa,pb=port(nodes[a],ap),port(nodes[b],bp)
        require(pa['direction']=='out' and pb['direction']=='in',f'Reversed edge: {e}')
        require(e['dst'] not in sinks,f'Multiple drivers for {e["dst"]}; declare separate input ports')
        sinks.add(e['dst']);require(pa['kind']==pb['kind'] or 'context-dependent' in (pa['kind'],pb['kind']),f'Incompatible port kinds: {e}')
        if 'shape' in pa and 'shape' in pb:require(pa['shape']==pb['shape'],f'Declared shape mismatch: {e}')
        pred[b].add(a);succ[a].add(b);edges.append(e)
    ins={n['id']+'.'+p['name'] for n in nodes.values() for p in n['ports'] if p['direction']=='in'}
    require(set(spec.get('external_inputs',[]))<=ins-sinks,'External inputs must be declared, undriven input ports')
    for n in nodes.values():
        for p in n['ports']:
            ref=n['id']+'.'+p['name']
            if p['direction']=='in' and ref not in sinks:
                require(ref in spec.get('external_inputs',[]),f'Unconnected input {ref}; declare external input explicitly')
    require(all(('x' in n)==('y' in n) for n in nodes.values()),'Both x and y are required for explicit placement')
    fixed=[('x'in n and 'y'in n) for n in nodes.values()];require(all(fixed) or not any(fixed),'Use all explicit positions or none')
    if not all(fixed):
        indeg={k:len(pred[k]) for k in nodes};queue=[k for k in nodes if not indeg[k]];layer={k:0 for k in queue};seen=[]
        while queue:
            k=queue.pop(0);seen.append(k)
            for v in sorted(succ[k]):
                layer[v]=max(layer.get(v,0),layer[k]+1);indeg[v]-=1
                if indeg[v]==0:queue.append(v)
        require(len(seen)==len(nodes),'Cycle requires explicit placement')
        columns=defaultdict(list)
        for k in nodes:columns[layer[k]].append(nodes[k])
        heights={i:sum(n['h'] for n in col)+GAP*(len(col)-1) for i,col in columns.items()};H=max(heights.values());x=MARGIN
        for i,col in sorted(columns.items()):
            width=max(n['w'] for n in col);y=28+(H-heights[i])/2
            for n in col:n.update(x=x+(width-n['w'])/2,y=y);y+=n['h']+GAP
            x+=width+max(24,2*GAP)
    for n in nodes.values():n['x']=number(n['x']);n['y']=number(n['y'])
    w=number(spec.get('width_pt',math.ceil(max(box(n)[2] for n in nodes.values())+MARGIN)));h=number(spec.get('height_pt',math.ceil(max(box(n)[3] for n in nodes.values())+25)))
    for n in nodes.values():require(MARGIN<=n['x'] and 22<=n['y'] and box(n)[2]<=w-MARGIN and box(n)[3]<=h-19,f'Node outside canvas/content area: {n["id"]}')
    ns=list(nodes.values())
    for i,a in enumerate(ns):
        for b in ns[i+1:]:require(not overlap(expand(box(a),CLEAR/2),expand(box(b),CLEAR/2)),f'Node collision: {a["id"]}, {b["id"]}')
    return nodes,edges,w,h

def compose(spec,out):
    nodes,edges,w,h=prepare(spec);root=E.Element('{'+NS+'}svg',width=f'{w:g}pt',height=f'{h:g}pt',viewBox=f'0 0 {w:g} {h:g}')
    tag(root,'title').text=spec.get('title','Architecture');tag(root,'rect',x=0,y=0,width=w,height=h,fill=S['background']);wires=tag(root,'g',id='wires');objects=tag(root,'g',id='nodes')
    history=[];obstacles=[expand(box(n),CLEAR) for n in nodes.values()]
    # Title and footer are reserved bands, not routing space.
    obstacles.extend([(0,0,w,18),(0,h-17,w,h)])
    for e in edges:
        a,ap=e['src'].split('.');b,bp=e['dst'].split('.');na,nb=nodes[a],nodes[b];pa,pb=port(na,ap),port(nb,bp)
        p,q=point(na,pa),point(nb,pb);u,v=escape(na,pa),escape(nb,pb)
        if 'via' in e: middle=[tuple(map(number,x)) for x in e['via']]
        else:middle=route(u,v,obstacles,w,h,history)
        pts=simplify([p,u,*middle,v,q]);require(len(pts)>1,'Empty edge')
        e['points']=pts;d='M'+' L'.join(f'{x:g} {y:g}' for x,y in pts)
        g=tag(wires,'g',data_src=e['src'],data_dst=e['dst']);aux=e.get('auxiliary',False)
        tag(g,'path',d=d,fill='none',stroke=LINE,stroke_width=SW['auxiliary' if aux else 'data'],stroke_linejoin='round',**({'stroke_dasharray':' '.join(map(str,S['dash_pt']))} if aux else {}))
        x,y=pts[-1];px,py=pts[-2];ang=math.atan2(y-py,x-px);L=S['arrow_pt']['length'];r=S['arrow_pt']['width']/2;bx=x-L*math.cos(ang);by=y-L*math.sin(ang)
        tag(g,'polygon',points=f'{x:g},{y:g} {bx-r*math.sin(ang):.3f},{by+r*math.cos(ang):.3f} {bx+r*math.sin(ang):.3f},{by-r*math.cos(ang):.3f}',fill=LINE)
        history.extend(zip(pts,pts[1:]))
    # Mark genuine shared-source branch points, never unrelated crossings.
    junctions=set()
    for i,a in enumerate(edges):
        for b in edges[i+1:]:
            if a['src']!=b['src']:continue
            aa,bb=a['points'],b['points']
            for p in set(aa[1:-1]+bb[1:-1]):
                incident=set()
                for route_points in (aa,bb):
                    for u,v in zip(route_points,route_points[1:]):
                        if min(u[0],v[0])<=p[0]<=max(u[0],v[0]) and min(u[1],v[1])<=p[1]<=max(u[1],v[1]):
                            for q in (u,v):
                                if q!=p:incident.add((int(q[0]>p[0])-int(q[0]<p[0]),int(q[1]>p[1])-int(q[1]<p[1])))
                if len(incident)>=3:junctions.add(p)
    for x,y in sorted(junctions):tag(wires,'circle',cx=x,cy=y,r=1.1,fill=LINE)
    for n in nodes.values():
        g=tag(objects,'g',id=n['id'],transform=f'translate({n["x"]:g} {n["y"]:g})')
        if 'primitive' in n:
            raw=E.parse(ROOT/LIB[n['primitive']]['file']).getroot()
            for child in raw:
                if child.tag.endswith('}g'):g.append(copy.deepcopy(child))
        else:
            tag(g,'rect',x=0,y=0,width=n['w'],height=n['h'],rx=S['radius_pt'],fill=P[n.get('role','feature')]['fill'],stroke=LINE,stroke_width=SW['node'])
            label=n['label'];size=n['size_pt'];family=family_for(label);_,(_,t,_,bottom),_=metrics(label,family,size)
            tag(g,'text',x=n['w']/2,y=n['h']/2-(t+bottom)/2,font_size=size,text_anchor='middle',font_family=family+', '+('Noto Sans CJK SC, sans-serif' if family==FONT['cjk'] else 'Tinos, Liberation Serif, serif'),fill=INK).text=label
    for txt,y,size,bold in [(spec.get('title','Architecture'),14,FS['stage_title'],True),('Illustrative topology; verify scientific contracts.',h-6,FS['auxiliary'],False)]:
        tag(root,'text',x=MARGIN,y=y,font_size=size,font_family=family_for(txt)+', Tinos, serif',font_weight='bold' if bold else 'normal',fill=INK).text=txt
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);E.ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    manifest=dict(schema='v2-composed-1',width_pt=w,height_pt=h,nodes=nodes,edges=edges,external_inputs=spec.get('external_inputs',[]),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),source_spec=spec)
    mp=out.with_suffix('.manifest.json');mp.write_text(json.dumps(manifest,indent=2,ensure_ascii=False));return mp

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('spec',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    print(compose(json.loads(a.spec.read_text()),a.out))
if __name__=='__main__':main()
