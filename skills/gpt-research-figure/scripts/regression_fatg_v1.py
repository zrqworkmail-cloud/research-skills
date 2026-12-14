#!/usr/bin/env python3
"""Source-checked FATG-Mamba v1 E4/E5 drawing regression. Uses V2 composer and audit.
The scientific glyphs are a manual SVG semantic layer, not a general layout engine.
"""
import argparse, json, math, sys, hashlib, copy
from pathlib import Path
from xml.etree import ElementTree as E

p=argparse.ArgumentParser();p.add_argument('--skill',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
sys.path.insert(0,str(args.skill/'scripts'))
from compose_figure import compose,tag,NS,S,P,LINE,INK,FS
from validate_figure import audit
import cairosvg
OUT=args.out; OUT.mkdir(parents=True,exist_ok=True)
F='Times New Roman, Tinos, Liberation Serif, serif'
B='B'; C='C'; Z=[B,93,C,32]; T=[93]; G=[B,32]; GC=[B,C,32]

def port(name,x,y,direction,kind='tensor',side=None):
    a=dict(name=name,x=x,y=y,direction=direction,kind=kind)
    if side:a['side']=side
    return a

def node(id,label,x,y,w,h,ins=(),outs=(),role='feature',glyph=None):
    # port tuples: name, relative x/y, type, shape, side
    ps=[]; shapes={}
    for d,items in [('in',ins),('out',outs)]:
        for nm,px,py,k,sh,side in items:
            ps.append(port(nm,px,py,d,k,side)); shapes[nm]=sh
    return dict(id=id,label=label,x=x,y=y,w=w,h=h,role=role,ports=ps,shapes=shapes,**({'glyph':glyph} if glyph else {}))
def L(name,y,shape,kind='tensor'):return (name,0,y,kind,shape,'left')
def R(name,w,y,shape,kind='tensor'):return (name,w,y,kind,shape,'right')
def TOP(name,x,shape,kind='tensor'):return (name,x,0,kind,shape,'top')
def BOT(name,x,h,shape,kind='tensor'):return (name,x,h,kind,shape,'bottom')
def edge(a,b,via=None):return dict(src=a,dst=b,**({'via':via} if via is not None else {}))
def spec(title,n,e,h):return dict(title=title,width_pt=496,height_pt=h,nodes=n,edges=e,external_inputs=[])

# Module 1. Center construction uses token count; the width/stride are config values.
m1=spec('Module 1   Dense Base-Patch Encoding',[
 node('series','Input',12,36,86,64,outs=[R('out',86,24,[B,96,C])],role='input',glyph='series'),
 node('unfold','Unfold',116,36,90,64,[L('in',24,[B,96,C])],[R('out',90,24,[B,93,C,4])],role='input',glyph='unfold'),
 node('encode','Shared MLP',225,42,82,36,[L('in',18,[B,93,C,4])],[R('out',82,18,Z)],glyph='encode'),
 node('tokens','Base Tokens',326,36,108,64,[L('in',24,Z)],[BOT('count',54,64,[],'scalar'),R('out',108,24,Z)],glyph='tokens'),
 node('centers','Base Centers',326,114,108,34,[TOP('count',54,[],'scalar')],[R('out',108,17,T,'geometry')],role='geometry',glyph='centers')
], [edge('series.out','unfold.in'),edge('unfold.out','encode.in'),edge('encode.out','tokens.in'),edge('tokens.count','centers.count')],174)
# Module 2. Both K and V share the same features. Base center also sets r0.
F93=[B,93,32]; Q=[B,32,32]; scores=[B,32,2]
m2=spec('Module 2   Shared Adaptive Window Geometry',[
 node('z','Base Tokens',12,56,65,38,outs=[R('out',65,17,Z)],role='input',glyph='zsmall'),
 node('centers','Base Centers',12,124,65,34,outs=[R('out',65,9,T,'geometry')],role='geometry',glyph='tau_small'),
 node('stats','Mean / Std',95,54,72,38,[L('in',19,Z)],[R('out',72,19,F93)],glyph='stats'),
 node('position','Position',95,124,72,24,[L('in',12,T,'geometry')],[R('out',72,12,[93,32])],role='geometry',glyph='position'),
 node('sum','Add',185,63,20,20,[L('content',10,F93),BOT('pos',10,20,[93,32])],[R('out',20,10,F93)],glyph='sum'),
 node('query','Learned Queries',157,25,72,24,outs=[R('out',72,3,Q)],role='geometry',glyph='queries'),
 dict(id='attn',primitive='cross_attention',x=238,y=61,shapes={'Q':Q,'K':F93,'V':F93,'out':Q}),
 node('head','Score Head',340,68,46,24,[L('in',12,Q)],[R('out',46,12,scores)],role='innovation',glyph='head2'),
 node('recur','Recurrence',405,53,79,54,[L('scores',27,scores),L('anchor',47,T,'geometry')],[BOT('out',39.5,54,G,'geometry')],role='innovation',glyph='recur'),
 node('geometry','Shared Windows',405,130,79,54,[TOP('in',39.5,G,'geometry')],[R('out',79,21,G,'geometry')],role='innovation',glyph='geometry')
],[edge('z.out','stats.in'),edge('stats.out','sum.content'),edge('centers.out','position.in'),edge('position.out','sum.pos'),edge('query.out','attn.Q'),edge('sum.out','attn.K'),edge('sum.out','attn.V'),edge('attn.out','head.in'),edge('head.out','recur.scores'),edge('centers.out','recur.anchor'),edge('recur.out','geometry.in')],210)
# Module 3. The last pair are not independent head outputs: budget x tanh logits, then update all six fields.
F34=[B,C,32,34]; CTX=[B,C,32]; POS=[B,32,2]; U=[B,C,32,2]; CAP=[B,32,2]
m3=spec('Module 3   Channel-Adaptive Boundary Deformation',[
 node('z','Base Tokens',12,38,65,42,outs=[R('out',65,21,Z)],role='input',glyph='zsmall'),
 node('g','Shared Geometry',12,98,65,55,outs=[R('out',65,17,G,'geometry'),('res',0,17,'geometry',G,'left')],role='reference',glyph='gsmall'),
 node('centers','Base Centers',12,176,65,34,outs=[R('out',65,9,T,'geometry')],role='geometry',glyph='tau_small'),
 node('mean','Temporal Mean',96,46,78,26,[L('in',13,Z)],[R('out',78,13,CTX)],glyph='mean'),
 node('geo','Geometry Conditioning',96,101,78,86,[L('g',14,G,'geometry'),L('t',65,T,'geometry')],[R('pos',78,14,POS),R('cap',78,65,CAP,'control')],role='geometry',glyph='geo'),
 node('fuse','Broadcast + Concat',194,66,66,40,[L('a',10,CTX),L('b',30,POS)],[R('out',66,20,F34)],glyph='fuse'),
 node('mlp','Shared MLP',278,68,60,36,[L('in',18,F34)],[R('out',60,18,U,'control')],role='innovation',glyph='mlp3'),
 node('mul','Scale',355,76,20,20,[L('u',10,U,'control'),BOT('cap',10,20,CAP,'control')],[R('out',20,10,U,'control')],glyph='mul'),
 node('update','Geometry Update',399,70,85,32,[L('offset',16,U,'control'),TOP('base',14,G,'geometry')],[BOT('out',64,32,GC,'geometry')],role='innovation',glyph='update'),
 node('channel','Channel Geometry',399,125,85,91,[TOP('in',64,GC,'geometry')],[R('out',85,53,GC,'geometry')],role='innovation',glyph='channel')
],[edge('z.out','mean.in'),edge('mean.out','fuse.a'),edge('g.out','geo.g'),edge('centers.out','geo.t'),edge('geo.pos','fuse.b'),edge('fuse.out','mlp.in'),edge('mlp.out','mul.u'),edge('geo.cap','mul.cap'),edge('mul.out','update.offset'),edge('g.res','update.base',[[5.4,25],[413,25]]),edge('update.out','channel.in')],240)

# Publication glyph layer: no scaling, all dimensions in final points.
def txt(g,x,y,t,size=7,bold=False,anchor='middle',fill=INK):
    tag(g,'text',x=x,y=y,font_size=size,font_family=F,font_weight='bold' if bold else 'normal',text_anchor=anchor,fill=fill).text=t

def rect(g,x,y,w,h,role='input',shade='fill',rx=2,stroke=True):
    tag(g,'rect',x=x,y=y,width=w,height=h,rx=rx,fill=P[role][shade] if role in P else role,stroke=LINE if stroke else 'none',stroke_width=S['stroke_pt']['node'])

def line(g,x,y,x2,y2,stroke=LINE,sw=.55):tag(g,'line',x1=x,y1=y,x2=x2,y2=y2,stroke=stroke,stroke_width=sw)
def dot(g,x,y,r=1.1,fill=LINE):tag(g,'circle',cx=x,cy=y,r=r,fill=fill)
def cell(g,x,y,w=6,h=6,role='input'):rect(g,x,y,w,h,role,'token',0)
def glyph_strip(g,x,y,w,rows=1,role='input'):
    cellw=min(7,(w-20)/6)
    for r in range(rows):
        for i in range(5):cell(g,x+i*cellw,y+r*8,cellw-1,6,role)
        txt(g,x+5*cellw+3,y+r*8+5,'...',6.5)
        cell(g,x+w-cellw,y+r*8,cellw-1,6,role)
def windowset(g,x,y,w,role='reference',shift=0):
    # Three local windows, not a full sequence. Small perturbations illustrative.
    a=[(0,.49),(.24,.82),(.55,1.)]
    if shift==1:a=[(0,.505),(.23,.805),(.56,1.)]
    if shift==2:a=[(0,.475),(.255,.835),(.54,1.)]
    for i,(l,r) in enumerate(a):rect(g,x+l*w,y+i*7,(r-l)*w,5,role,'token',0)

def block(g,w,h,role,lines):
    rect(g,0,0,w,h,role)
    for y,t,sz,b in lines:txt(g,w/2,y,t,sz,b and role=='innovation')

def render_glyph(g,n):
    w,h=n['w'],n['h'];k=n['glyph'];role=n.get('role','feature')
    for child in list(g):g.remove(child)
    # Nodes with exact visual glyphs; node ports are unchanged.
    if k=='series':
        for j,role0 in enumerate(['input','feature']):
            yy=13+j*16; line(g,5,yy+4,w-1,yy+4,LINE,.35)
            pts=[(5+i*(w-8)/23,yy-4*math.sin(i*.68+j)-2*math.cos(i*1.41+j)) for i in range(24)]
            tag(g,'polyline',points=' '.join(f'{a:.2f},{b:.2f}' for a,b in pts),fill='none',stroke=P[role0]['emphasis'],stroke_width=.8)
        # connect bundle at the output port using bracket
        line(g,w-1,13,w-1,29);line(g,w-1,24,w,24)
        txt(g,w/2,47,'History (schematic)',7);txt(g,w/2,58,'[B, 96, C]',7,True)
    elif k=='unfold':
        # three consecutive windows with exactly four samples each, same point scale
        for j in range(3):
            yy=2+j*11;rect(g,6+j*10,yy,40,10,'input','region',0)
            for i in range(4):cell(g,8+j*10+i*10,yy+2,6,6,'input')
        line(g,w-7,7,w-7,29);line(g,w-7,24,w,24)
        for j in range(3):line(g,46+j*10,7+j*11,w-7,7+j*11)
        line(g,0,24,3,24);line(g,3,7,3,29)
        for j in range(3):line(g,3,7+j*11,6+j*10,7+j*11)
        txt(g,w/2,44,'Width 4 / stride 1',7);txt(g,w/2,53,'[B, 93, C, 4]',7,True);txt(g,w/2,61,'First 3 patches',6.5)
    elif k=='encode':block(g,w,h,'feature',[(11,'Shared MLP',8,True),(21,'4 \u2192 32 \u2192 32',7,False),(31,'GELU between layers',6.5,False)])
    elif k=='tokens':
        glyph_strip(g,3,10,w-6,3,'feature');line(g,0,24,3,24);txt(g,w/2,46,'Encoded Tokens',8,True);txt(g,w/2,57,'[B, 93, C, 32]',7);line(g,w/2,60,w/2,h)
    elif k=='centers':
        line(g,7,10,w-7,10);[dot(g,x,10,1.3,P['geometry']['emphasis']) for x in [7,19,31,w-7]];txt(g,w/2,8,'...',7);txt(g,w/2,22,'Center Grid [93]',7.5,True);txt(g,w/2,31,'1.5 to 93.5',7)
    elif k=='zsmall':
        glyph_strip(g,2,6,w-4,2,'input');txt(g,w/2,30,'Base Tokens',7.5,True);txt(g,w/2,36.5,'[B,93,C,32]',7);line(g,w-2,9,w-2,n['ports'][0]['y']);line(g,w-2,n['ports'][0]['y'],w,n['ports'][0]['y'])
    elif k=='tau_small':
        line(g,5,9,w,9);[dot(g,x,9,1.1,P['geometry']['emphasis']) for x in [5,14,23,62]];txt(g,39,7,'...',6.5);txt(g,w/2,22,'Centers [93]',7,True);txt(g,w/2,31,'1.5 to 93.5',6.5)
    elif k=='stats':block(g,w,h,'feature',[(11,'Channel Mean/Std',8,True),(21,'Concat: 64',7,False),(31,'Linear: 64 to 32',7,False)])
    elif k=='position':block(g,w,h,'geometry',[(10,'Relative Position',8,True),(19,'Linear: 1 to 32',7,False)])
    elif k=='sum':
        tag(g,'circle',cx=10,cy=10,r=9.5,fill='#FFFFFF',stroke=LINE,stroke_width=.45);txt(g,10,13,'+',10)
    elif k=='queries':
        glyph_strip(g,2,0,w-4,1,'innovation');txt(g,w/2,16,'Learned Q: 32',7.5,True);txt(g,w/2,22.5,'[B,32,32]',6.5);line(g,w-3,3,w,3)
    elif k=='head2':block(g,w,h,'innovation',[(10,'Linear',8,True),(19,'32 to 2',7,False)])
    elif k=='recur':
        rect(g,0,0,w,h,'innovation','region');txt(g,w/2,11,'Two Boundaries',8,True)
        rect(g,7,16,w-14,12,'innovation');txt(g,w/2,24.5,'Right Step',7)
        rect(g,7,32,w-14,12,'geometry');txt(g,w/2,40.5,'Left / Width',7)
        txt(g,w/2,51,'32 windows',6.5)
    elif k=='geometry':
        windowset(g,3,8,w-6,'innovation');txt(g,w/2,36,'Shared Geometry',7.5,True);txt(g,w/2,45,'6 fields: [B,32]',7);txt(g,w/2,52,'Local view',6.5)
    elif k=='gsmall':
        windowset(g,3,4,w-6,'reference');txt(g,w/2,32,'Shared Geometry',7.5,True);txt(g,w/2,42,'6 fields: [B,32]',7);txt(g,w/2,51,'Local view',6.5);line(g,0,17,1,17);line(g,1,6.5,1,20.5);line(g,w-1,6.5,w-1,20.5);line(g,w-1,17,w,17)
        for i,(a,b) in enumerate([(0,.49),(.24,.82),(.55,1.)]):
            yy=6.5+7*i;line(g,1,yy,3+a*(w-6),yy);line(g,3+b*(w-6),yy,w-1,yy)
    elif k=='mean':block(g,w,h,'feature',[(11,'Temporal Mean',8,True),(20,'[B,C,32]',7,False)])
    elif k=='geo':
        rect(g,0,0,w,h,'geometry','region');rect(g,4,3,w-8,23,'geometry');txt(g,w/2,12,'Center / Width',7.5,True);txt(g,w/2,21,'Norm [B,32,2]',7);txt(g,w/2,39,'Both use geometry',6.5);txt(g,w/2,47,'and centers',6.5);rect(g,4,53,w-8,29,'geometry');txt(g,w/2,63,'Certified Box',7.5,True);txt(g,w/2,72,'FP64 caps',7);txt(g,w/2,80,'[B,32,2]',6.5)
    elif k=='norm':block(g,w,h,'geometry',[(11,'Center / Width',8,True),(21,'Norm: [B,32,2]',7,False)])
    elif k=='fuse':
        rect(g,0,0,w,h,'feature','region');glyph_strip(g,8,4,w-16,1,'feature');txt(g,w/2,21,'Broadcast + Cat',7.5,True);txt(g,w/2,32,'[B,C,32,34]',7)
    elif k=='mlp3':block(g,w,h,'innovation',[(10,'MLP + Tanh',8,True),(21,'34 \u2192 32 \u2192 2',7,False),(31,'GELU hidden',6.5,False)])
    elif k=='cap':block(g,w,h,'geometry',[(11,'Certified Box',8,True),(22,'FP64 caps',7,False),(31,'[B,32,2]',7,False)])
    elif k=='mul':tag(g,'circle',cx=10,cy=10,r=9.5,fill='#FFFFFF',stroke=LINE,stroke_width=.45);txt(g,10,13,'×',10)
    elif k=='update':block(g,w,h,'innovation',[(11,'Geometry Update',8,True),(22,'6 fields',7,False)])
    elif k=='channel':
        txt(g,w/2,10,'Per-Channel',8,True)
        windowset(g,8,16,w-16,'input',1);txt(g,w/2,43,'Channel 1',6.5)
        windowset(g,8,49,w-16,'feature',2);txt(g,w/2,76,'Channel C',6.5)
        txt(g,w/2,87,'[B,C,32] each',7,True)
    else:raise ValueError(k)

def build(s,name,footer):
    specpath=OUT/(name+'.json');specpath.write_text(json.dumps(s,indent=2))
    svg=OUT/(name+'.svg');mp=compose(s,svg)
    before=audit(svg);(OUT/(name+'.topology.report.json')).write_text(json.dumps(before,indent=2))
    tree=E.parse(svg);root=tree.getroot();m=json.loads(mp.read_text())
    for g in root.iter('{'+NS+'}g'):
        n=m['nodes'].get(g.get('id'))
        if n and n.get('glyph'):render_glyph(g,n)
    if name=='module2':
        for t in root.iter('{'+NS+'}text'):
            if t.text=='Multi-head':t.text='4 heads'
    if name=='module3':
        txt(root,320,22,'Shared geometry bypass',6.5)
        txt(root,387,82,'Offsets',6.5)
    if name=='module2':txt(root,286,159,'First center anchors recurrence',6.5)
    if name=='module1':txt(root,390,109,'Count only',6.5,anchor='start')
    # Footer is a scientific note, no hidden resizing. Header remains V2.
    next(t for t in root if t.tag.endswith('}text') and t.text=='Illustrative topology; verify scientific contracts.').text=footer
    tree.write(svg,encoding='utf-8',xml_declaration=True);m['sha256']=hashlib.sha256(svg.read_bytes()).hexdigest();m['visual_layer']='source-specific semantic glyphs; topology and ports unchanged';mp.write_text(json.dumps(m,indent=2))
    report=audit(svg);(OUT/(name+'.report.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False))
    cairosvg.svg2png(url=str(svg),write_to=str(OUT/(name+'.png')),dpi=300)
    print(name, 'initial',before['status'], 'final',report['status'],json.dumps(report['errors'],ensure_ascii=False),json.dumps(report['warnings'],ensure_ascii=False))
    return report

if __name__=='__main__':
    for s,n,f in [(m1,'module1','Schematic excerpts; shared encoder across channels; centers derived from token count.'),(m2,'module2','Schematic local windows; Q is learned, K/V share features; geometry is shared across channels.'),(m3,'module3','Schematic local views; K = 32 per channel; first left / last right fixed; E4/E5 only.')]:
        report=build(s,n,f)
        if report['errors']:raise SystemExit('Regression audit failed: '+n)
