"""Port-checked, orthogonal architecture plates. Offline standard library only.

The graph is supplied independently of the page geometry. A checked drawing is
not proof that a mechanism, dimension, split or weight-sharing claim is true.
No implicit edges, shape broadcasting, or default source inference.
"""
import argparse
import json
import math
import re
from itertools import combinations
from collections import defaultdict
from pathlib import Path
from audit import screen
from draw import ENTRIES, name, number, render, require, words
from geometry import crosses, overlap, touches
from plate import Plate, PT, INK, GRAY, BLUE, RUST, TEAL, GRAPE, MUTED, PAPER

# Fill, outline. Never use fill alone to carry the computational meaning.
PALETTE = {
    'io': (PAPER, INK),
    'map': ('#E6F0F8', BLUE),
    'state': ('#E4F3EF', TEAL),
    'merge': ('#FFF1DF', '#905018'),
    'choice': ('#F3ECFA', GRAPE),
    'plain': ('#F4F6F7', MUTED),
}
# Public visual semantic classes map into portable-figure/1 edge roles.
EDGE_INK = {
    'data': ('data', INK, .77, []),
    'state': ('data', TEAL, .94, []),
    'component': ('data', TEAL, .88, []),
    'skip': ('residual', BLUE, .75, [3.6,1.6]),
    'condition': ('control', GRAPE, .8, [1.4,1.35]),
    'feedback': ('control', RUST, .83, [4,1.65]),
}
MODES={'train','infer','both'}
def check_keys(obj,keys,what):
    require(type(obj) is dict and set(obj)==set(keys.split()), 'missing or extra '+what+' field')

def symbol(s):
    name(s)
    require('.' not in s and len(s)<60,'reserve dot for ports')
    require(s!='paper','reserved page id')
    return s

def lines(value,what='text'):
    require(type(value) is list and 1<=len(value)<=4,'one to four '+what+' lines')
    for s in value:
        words(s)
        require(not any(c in s for c in '\r\n\t'),'split into separate '+what+' lines')

def index(records,what):
    require(type(records)is list and 1<=len(records)<=500,'bad '+what+' count')
    out={}
    for r in records:
        require(type(r)is dict and 'id' in r,what+' id')
        k=symbol(r['id'])
        require(k not in out,'duplicate '+what+' id: '+k)
        out[k]=r
    return out

def reference(nodes,s,role):
    require(type(s)is str and s.count('.')==1,'port must be node.port')
    n,p=s.split('.')
    require(n in nodes and p in nodes[n][role],'missing '+role+' port: '+s)
    return n,nodes[n][role][p]

def semantics(g):
    """Typed directed multigraph; feedback must be causal in an explicitly named step."""
    check_keys(g,'schema title source rights change nodes edges scopes','graph')
    require(g['schema']=='portable-architecture/1','architecture version')
    for key in ('title','source','rights','change'):words(g[key])
    nodes=index(g['nodes'],'node')
    edges=index(g['edges'],'edge')
    require(not (set(nodes)&set(edges)),'duplicate id across nodes and edges')
    for k,v in nodes.items():
        check_keys(v,'id label type inputs outputs evidence','node')
        lines(v['label'],'node')
        require(v['type'] in PALETTE,'unknown node type')
        words(v['evidence'])
        for role in ('inputs','outputs'):
            require(type(v[role])is dict,'ports must be a map')
            for p,t in v[role].items():
                symbol(p);words(t)
                require(t==t.strip() and '?'not in t and t.lower()not in ('*','unknown','tbd'),'resolve shape before wiring')
        require(v['inputs'] or v['outputs'],'isolated node: '+k)
        require(not (set(v['inputs'])&set(v['outputs'])),'ambiguous input/output port')
    used=set();inbound=set()
    for k,e in edges.items():
        check_keys(e,'id from to kind mode lag evidence','edge')
        s,a=reference(nodes,e['from'],'outputs')
        t,b=reference(nodes,e['to'],'inputs')
        require(a==b,k+': shape mismatch '+a+' vs '+b)
        require(e['kind'] in EDGE_INK and e['mode']in MODES,'unknown edge role or mode')
        words(e['evidence'])
        require(type(e['lag'])is int and 0<=e['lag']<=100000,'nonnegative lag in named steps')
        require((e['kind']=='feedback')==(e['lag']>0),'delayed edge must be explicit feedback')
        require(e['from'] not in used,'fan-out requires separate, named output ports')
        require(e['to'] not in inbound,'two drivers for one physical port; give a switch distinct inputs')
        used.add(e['from']);inbound.add(e['to'])
    for k,node in nodes.items():
        for p in node['inputs']:require(k+'.'+p in inbound,'undriven input '+k+'.'+p)
        for p in node['outputs']:require(k+'.'+p in used,'unconsumed output '+k+'.'+p)
    require(type(g['scopes'])is list,'scopes must be a list')
    named=set()
    for z in g['scopes']:
        check_keys(z,'id members copies weights evidence','scope')
        k=symbol(z['id'])
        require(k not in named|set(nodes)|set(edges),'duplicate scope')
        named.add(k)
        members=z['members']
        require(type(members)is list and members and len(set(members))==len(members) and set(members)<=set(nodes),'scope contains unknown or repeated node')
        require(type(z['copies'])is int and z['copies']>=2,'repeat count')
        require(z['weights']in ('shared','distinct','mixed','not-stated'),'scope must name weight policy')
        words(z['evidence'])
    for mode in ('train','infer'):
        # No causal loop remains after removing *only* documented delayed edges.
        incoming={k:0 for k in nodes}
        fan=defaultdict(list)
        for e in edges.values():
            if e['mode'] not in ('both',mode) or e['lag']:continue
            s,t=(e[i].split('.')[0] for i in ('from','to'))
            fan[s].append(t)
            incoming[t]+=1
        ready=[k for k,v in incoming.items()if not v]
        seen=0
        while ready:
            k=ready.pop();seen+=1
            for v in fan[k]:
                incoming[v]-=1
                if incoming[v]==0:ready.append(v)
        require(seen==len(nodes),'zero-lag cycle in '+mode)
    return nodes,edges

def box(r):
    require(type(r)is list and len(r)==4,'box: x,y,width,height')
    x,y,w,h=r
    for v in r:number(v)
    require(min(w,h)>=8,'box too small')
    return x,y,x+w,y+h

def unit(a,b):
    x,y=b[0]-a[0],b[1]-a[1]
    require((abs(x)<1e-6) != (abs(y)<1e-6),'duplicate point or nonorthogonal wire')
    return round(x/math.hypot(x,y)),round(y/math.hypot(x,y))

def exit_side(p,q,r):
    a,b,c,d=r;x,y=p
    ok=False
    for value,target,edge,limit0,limit1,normal in (
            (x,a,y,b,d,(-1,0)),(x,c,y,b,d,(1,0)),(y,b,x,a,c,(0,-1)),(y,d,x,a,c,(0,1))):
        if abs(value-target)<1e-5 and limit0+1.8<=edge<=limit1-1.8 and unit(p,q)==normal:
            ok=True
    return ok


def visible_rules(g,layout):
    """Required literals make the reader look for timing and split information.

    This is a floor, not natural-language understanding. Review each port
    manually; a phrase elsewhere on a page cannot certify arrow semantics.
    """
    text=' '.join([t for node in g['nodes']for t in node['label']]+
                  [z['text']for z in layout['notes']]).lower()
    for e in g['edges']:
        tag=e['id']+': '
        if e['mode']=='train':
            require(any(t in text for t in ('train only','training only','仅训练','仅在训练')),
                    tag+'show training only in the drawing')
        elif e['mode']=='infer':
            require(any(t in text for t in ('inference only','infer only','仅推理','仅在推理')),
                    tag+'show inference only in the drawing')
        if e['lag']:
            n=str(e['lag'])
            require(re.search(r'(?<!\w)(lag\s*[:=]?\s*|t\s*[-−]\s*)'+n+
                              r'(?![\d.])|滞后\s*'+n+r'\s*步',text),
                    tag+'show lag '+n+' or t−'+n+' in the drawing')

def review(g,layout):
    """Keep exact port names in an audit handoff instead of only node triples."""
    nodes,_=semantics(g)
    out=[]
    for e in g['edges']:
        n,p=e['from'].split('.')
        out.append({**e,'shape':nodes[n]['outputs'][p],
                    'bends':len(layout['wires'][e['id']])-2,
                    'review':'unconfirmed'})
    return dict(schema='portable-port-review/1',
                source=g['source'],widthMM=layout['mm'],ports=out,
                scopes=g['scopes'],status='manual review required',
                limits='Derived from supplied statements. Check every input, output, shortcut, mode, lag, repeat, alias and time origin against a separate source.')

def check_layout(g,layout):
    """Strict orthogonal profile; separate generic plates allow nonstandard artwork."""
    nodes,edges=semantics(g)
    check_keys(layout,'schema mm height boxes wires notes','layout')
    require(layout['schema']=='portable-architecture-layout/1','layout version')
    for k in ('mm','height'):number(layout[k],True)
    W,H=layout['mm']*PT,layout['height']
    require(30<=layout['mm']<=300 and 20<=H<=1200,'layout dimensions')
    for data,expect,key in ((layout['boxes'],nodes,'box'),(layout['wires'],edges,'wire')):
        require(type(data)is dict and set(data)==set(expect),key+' keys differ from graph')
    R={k:box(v)for k,v in layout['boxes'].items()}
    for k,(x,y,u,v) in R.items():
        require(min(x,y,W-u,H-v)>=2,k+': box outside trim')
    for a,b in combinations(R,2):
        x,y,u,v=R[a]
        require(not overlap((x-1,y-1,u+1,v+1),R[b]),'boxes collide: '+a+' / '+b)
    lineset=[];pins={};receivers=defaultdict(list)
    for k,pts in layout['wires'].items():
        e=edges[k]
        require(type(pts)is list and 2<=len(pts)<=25,k+': wire point count')
        for point in pts:
            require(type(point)is list and len(point)==2,'expected a point')
            x,y=point;number(x);number(y)
            require(min(x,y,W-x,H-y)>=2,k+': wire outside trim')
        s,t=(e[z].split('.')[0] for z in ('from','to'))
        require(exit_side(pts[0],pts[1],R[s]),k+': not leaving source port')
        require(exit_side(pts[-1],pts[-2],R[t]),k+': not entering target port')
        require(math.dist(pts[-1],pts[-2])>=4.5,k+': insufficient terminal arrow length')
        for z,pos in (('from',pts[0]),('to',pts[-1])):
            key=e[z]
            if key in pins:require(math.dist(pos,pins[key])<1e-5,k+': port moved')
            pins[key]=pos
        for pos in receivers[t]:
            require(math.dist(pts[-1],pos)>=4,k+': arrowheads too close')
        receivers[t].append(pts[-1])
        prev=None
        for i,(p,q) in enumerate(zip(pts,pts[1:])):
            direction=unit(p,q)
            require(math.dist(p,q)>=1.5,k+': unstable sub-1.5 pt segment')
            if prev:require(direction[0]*prev[0]+direction[1]*prev[1]==0,k+': remove redundant bend or reversal')
            prev=direction
            for n,r in R.items():
                if (n==s and i==0)or(n==t and i==len(pts)-2):continue
                pad=1.9 if i==len(pts)-2 else 1.3
                require(not touches(p,q,r,pad),k+': wire touches box '+n)
            for j,p0,q0,id0,end0 in lineset:
                if id0==k and j==i-1:continue
                require(not crosses(p,q,p0,q0),k+': crossing '+id0)
                # Contact without an explicit branch is ambiguous. Use a named
                # split/merge, not a hidden shared trunk or a corner junction.
                gap=2.3 if end0 or i==len(pts)-2 else 1.25
                if touches(p,q,(min(p0[0],q0[0]),min(p0[1],q0[1]),max(p0[0],q0[0]),max(p0[1],q0[1])),gap):
                    raise ValueError(k+': touch, insufficient clearance or shared trunk with '+id0)
            lineset.append((i,p,q,k,i==len(pts)-2))
    require(type(layout['notes'])is list,'notes')
    reserved=set(edges)|set(nodes)
    captions=set()
    for z in layout['notes']:
        check_keys(z,'id x y text style anchor','annotation')
        k=symbol(z['id'])
        require(k not in reserved|captions,'duplicate annotation id')
        captions.add(k)
        for a in ('x','y'):number(z[a])
        words(z['text'])
        require(2<=z['x']<=W-2 and 2<=z['y']<=H-2,'note anchor outside trim')
        require(all(not(x<=z['x']<=u and y<=z['y']<=v)for x,y,u,v in R.values()),
                'note anchor inside a component; use the node label')
        require(z['anchor']in ('start','middle','end') and z['style']in ('heading','line','note','label'),'annotation style')
    visible_rules(g,layout)
    for scope in g['scopes']:
        require(scope['id'] in captions,'repeat scope needs visible label')
        desc=next(z['text']for z in layout['notes']if z['id']==scope['id'])
        require(('×'+str(scope['copies'])) in desc.split(),'repeat count not printed correctly')
        if scope['weights']=='not-stated':
            require(any(any(t in z['text'].lower()for t in ('ties unspecified','tying across depth is not stated','未说明共享','not-stated'))for z in layout['notes']),'state unknown sharing explicitly')
        else:
            require(scope['weights'] in desc.split(),'weight scope not printed correctly')
    return R

def make(g,layout,entry='generic'):
    R=check_layout(g,layout)
    mm=layout['mm']
    A=Plate(mm,layout['height'],g['title'],g['source'],g['rights'],g['change'])
    core=7.5 if mm<110 else 8.1
    inside=[]
    for v in g['nodes']:
        k=v['id'];x,y,x2,y2=R[k];cx=(x+x2)/2
        fc,stroke=PALETTE[v['type']]
        A.block(k).rect(x,y,x2-x,y2-y,fc,stroke,.65,r=1.5 if v['type']not in('merge','io')else 0)
        step=1.2*core
        yy=(y+y2)/2-(len(v['label'])-1)*step/2+.321*core
        for i,text in enumerate(v['label']):
            A.label(cx,yy+step*i,text,core,'middle',INK,bold=i==0)
            inside.append(['item-'+k+'-'+str(i+2),'item-'+k+'-1',1.1])
    for e in g['edges']:
        role,color,sw,dash=EDGE_INK[e['kind']]
        s,t=(e[key].split('.')[0]for key in ('from','to'))
        A.block(e['id'],role,s,t).arrow(layout['wires'][e['id']],color,sw,dash,size=3.3)
    for z in layout['notes']:
        style=z['style']
        size,paint,bold={'heading':(9.1,INK,True),'line':(8.1,INK,True),
                         'note':(7.1,MUTED,False),'label':(7.4,BLUE,True)}[style]
        A.block(z['id'],'caption').label(z['x'],z['y'],z['text'],size,z['anchor'],paint,bold)
    truth={'schema':'portable-truth/1','nodes':[n['id']for n in g['nodes']],
           'edges':[[EDGE_INK[e['kind']][0],e['from'].split('.')[0],e['to'].split('.')[0]]for e in g['edges']],
           'labels':[s for v in g['nodes']for s in v['label']]+[z['text']for z in layout['notes']],
           'inside':inside}
    buf=render(A.spec,entry)
    result=screen(A.spec,truth,buf,widths=[mm])
    require(not result['alerts'],'static check: '+str(result['alerts']))
    return A.spec,truth,buf

def no_duplicates(pairs):
    data={}
    for key,value in pairs:
        require(key not in data,'duplicate JSON field')
        data[key]=value
    return data

def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('graph',type=Path)
    cli.add_argument('layout',type=Path)
    cli.add_argument('--entry',choices=ENTRIES,default='generic')
    cli.add_argument('--out',type=Path,required=True)
    a=cli.parse_args(argv)
    read=lambda p:json.loads(p.read_text(encoding='utf-8'),object_pairs_hook=no_duplicates)
    try:
        g=read(a.graph);layout=read(a.layout)
        spec,truth,buf=make(g,layout,a.entry)
        a.out.mkdir(exist_ok=False)
        for p,j in (('figure.json',spec),('inventory.json',truth),('review.json',review(g,layout))):
            (a.out/p).write_text(json.dumps(j,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
        (a.out/'figure.svg').write_bytes(buf)
        print('Static graph and orthogonal geometry checked. Render both engines; check text ink, labels, split policy and science.')
    except (ValueError,KeyError,TypeError,OSError,IndexError)as e:cli.error(str(e))
if __name__=='__main__':main()
