#!/usr/bin/env python3
"""Generate standalone V2 SVG primitives and their machine-readable port index.
All coordinates are final-print points. These are schematic reusable objects, not data.
"""
from pathlib import Path
import json, math, html
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
S=json.loads((ROOT/'assets/style-tokens.json').read_text())
OUT=ROOT/'assets/primitives'; OUT.mkdir(parents=True,exist_ok=True)
P=S['palette']; ink=S['ink']; line=S['outline']; sw=S['stroke_pt']; fs=S['font']['size_pt']; dash=' '.join(map(str,S['dash_pt'])); font=S['font']['latin']+', Tinos, Liberation Serif, serif'
A=[]
def esc(v):return html.escape(str(v),quote=True)
def el(tag,**attrs):return '<'+tag+' '+ ' '.join(f'{k.replace("_","-")}="{esc(v)}"' for k,v in attrs.items())+'/>'
def rect(x,y,w,h,role='input',shade='fill',r=0,width=None,**kw):
    return el('rect',x=x,y=y,width=w,height=h,rx=r,fill=P[role][shade] if role in P else role,stroke=line,stroke_width=sw['node'] if width is None else width,**kw)
def text(x,y,t,size=None,bold=False,anchor='middle',**kw):
    return '<text '+ ' '.join(f'{k.replace("_","-")}="{esc(v)}"' for k,v in dict(x=x,y=y,font_size=size or fs['node'],text_anchor=anchor,font_weight='bold' if bold else 'normal',fill=ink,**kw).items())+'>'+esc(t)+'</text>'
def path(d,aux=False,colour=line,width=None,dashed=False):
    return el('path',d=d,fill='none',stroke=colour,stroke_width=width or sw['auxiliary' if aux else 'data'],stroke_linejoin='round',stroke_linecap='round',**({'stroke_dasharray':dash} if dashed else {}))
def arrow(points,aux=False,colour=line,dashed=False):
    x,y=points[-1]; a,b=points[-2]; angle=math.atan2(y-b,x-a); l=S['arrow_pt']['length']; q=S['arrow_pt']['width']/2
    base=(x-l*math.cos(angle),y-l*math.sin(angle)); c=(base[0]-q*math.sin(angle),base[1]+q*math.cos(angle)); d=(base[0]+q*math.sin(angle),base[1]-q*math.cos(angle))
    return path('M'+' L'.join(f'{x:g} {y:g}' for x,y in points),aux,colour,dashed=dashed)+el('polygon',points=f'{x:g},{y:g} {c[0]:.3f},{c[1]:.3f} {d[0]:.3f},{d[1]:.3f}',fill=colour)
def circ(x,y,r,role='#FFFFFF'):return el('circle',cx=x,cy=y,r=r,fill=P[role]['fill'] if role in P else role,stroke=line,stroke_width=sw['node'])
def port(name,x,y,direction,kind='tensor'):return dict(name=name,x=x,y=y,direction=direction,kind=kind)
def io(x1,y,x2,kind='tensor'):return [port('in',x1,y,'in',kind),port('out',x2,y,'out',kind)]
def grid(x,y,r,c,cell=6,role='input',highlight=None):
    return ''.join(rect(x+j*cell,y+i*cell,cell,cell,highlight(i,j) if highlight else role,'token',width=sw['token']) for i in range(r) for j in range(c))
def note(w,y,s='Schematic'):return text(w/2,y,s,fs['auxiliary'])
def add(id,category,label,w,h,body,ports,meaning,example=None):
    A.append(dict(id=id,category=category,label=label,width_pt=w,height_pt=h,ports=ports,meaning=meaning,example=example or 'schematic; adapt to verified model',body=body))
# Compact network blocks. The bounds include a 2 pt transparent margin.
for id,label,role,meaning in [
 ('linear','Linear','feature','Affine projection; do not imply a particular rank.'),('mlp','MLP','feature','Multilayer perceptron; disclose layers only when known.'),('ffn','FFN','feature','Feed-forward network.'),('conv1d','Conv1D','feature','One-dimensional convolution.'),('layernorm','LayerNorm','feature','Layer normalization; specify axes in the composed figure.'),('rmsnorm','RMSNorm','feature','Root mean square normalization.'),('gelu','GELU','feature','Elementwise GELU.'),('silu','SiLU','feature','Elementwise SiLU.'),('relu','ReLU','feature','Elementwise ReLU.'),('tanh','Tanh','innovation','Bounded signed activation.'),('sigmoid','Sigmoid','innovation','Bounded activation.'),('softmax','Softmax','feature','Normalization over a specified axis.'),('mean_pool','Mean Pool','feature','Reduction over a specified axis.'),('patch_encoder','Patch Encoder','input','Encode patches, not necessarily adaptive.'),('ssm','SSM','feature','State-space sequence block; do not imply Mamba-specific internals.'),('offset_head','Offset Head','innovation','Predict raw control logits, not physical displacement.'),('safety_box','Safety Box','geometry','Compute feasible budget from geometry; not a learned layer.'),('deformation','Deformation','innovation','Apply specified offsets to reference geometry.'),('shared_weights','Shared Weights','reference','Shared parameters annotation; no implied data flow.'),('dropout','Dropout','feature','Training-time stochastic regularization.'),('self_attention','Self-Attention','feature','Single source; expand Q/K/V only when necessary.')]:
    w=max(50,len(label)*4.2+14);w=math.ceil(w/2)*2;h=24
    ps=[] if id=='shared_weights' else io(2,12,w-2,'geometry' if id in ('safety_box','deformation') else 'tensor')
    if id=='deformation':ps=[port('reference',2,8,'in','geometry'),port('offset',2,16,'in','control'),port('geometry',w-2,12,'out','geometry')]
    if id=='offset_head':ps=[port('features',2,12,'in'),port('logits',w-2,12,'out','control')]
    if id=='safety_box':ps=[port('geometry',2,12,'in','geometry'),port('budget',w-2,12,'out','control')]
    add(id,'01_network',label,w,h,rect(2,2,w-4,20,role,r=S['radius_pt'])+text(w/2,14.7,label),ps,meaning)
for id,label,poly in [('projection_down','Projection','2,2 60,5 60,21 2,24'),('projection_up','Projection','2,5 60,2 60,24 2,21')]:
    add(id,'01_network',label,62,26,el('polygon',points=poly,fill=P['feature']['fill'],stroke=line,stroke_width=sw['node'])+text(31,15.7,label),io(2,13,60),'Projection with contraction/expansion only when verified.')
w=86;h=38
body=rect(2,2,82,34,'feature',r=2)+text(44,16,'Cross-Attention')+''.join(text(9,y+2.2,k,7,anchor='start') for k,y in [('Q',7),('K',19),('V',31)])+text(44,26,'Multi-head',7)
add('cross_attention','01_network','Cross-Attention',w,h,body,[port('Q',2,7,'in'),port('K',2,19,'in'),port('V',2,31,'in'),port('out',84,19,'out')],'Three explicit inputs; output count follows Q, not K/V.')
add('repeated_layers','01_network','Repeated Layers',76,34,rect(10,2,56,19,'reference',r=2)+rect(6,6,56,19,'feature',r=2)+rect(2,10,56,19,'feature',r=2)+text(30,22,'Layer')+text(69,23,'N',7),io(2,19.5,58),'Use only for true repetition; replace N with actual count.')
# Data glyphs: explicitly illustrative counts; precise transformation panels use exact examples.
add('single_token','02_tensor','Single Token',16,16,rect(3,3,10,10,'input','token',width=sw['token']),io(3,8,13),'One token glyph; its internal dimension is not shown.')
for id,label,role,tag in [('token_strip','Token Sequence','input','Tokens'),('query_strip','Learned Queries','innovation','Q'),('key_strip','Keys','input','K'),('value_strip','Values','feature','V')]:
    add(id,'02_tensor',label,62,30,grid(4,3,1,8,6,role)+text(31,20,tag,7)+note(62,28,'Schematic'),io(4,6,52),'Schematic token strip; glyph count is not model sequence length.')
add('feature_vector','02_tensor','Feature Vector',46,30,grid(5,3,1,6)+text(23,20,'1 x 6',7)+note(46,28,'Example'),io(5,6,41),'Exact illustrative vector shape, not trained values.','1 x 6')
add('feature_matrix','02_tensor','Feature Matrix',46,44,grid(5,3,3,6,highlight=lambda i,j:'feature' if j==2 else 'input')+text(23,32,'3 x 6',7)+note(46,40,'Example'),io(5,12,41),'Exact illustrative matrix; one highlighted column.','3 x 6')
body=''.join(grid(5+k*3,3+k*3,3,4,6,'input') for k in range(3))+text(23,38,'3 x 3 x 4',7)+note(48,46,'Example')
add('channel_stack','02_tensor','Channel Stack',48,50,body,io(5,12,35),'Three planes shown by planar displacement; do not imply 3D spatial data.','3 x 3 x 4')
add('geometry_pair','02_tensor','Geometry Pair',58,32,rect(13,3,6,6,'geometry','token')+rect(40,3,6,6,'geometry','token')+text(16,20,'Center',7)+text(43,20,'Width',7)+note(58,30,'2 features'),io(13,6,46,'geometry'),'Center and width pair, not actual boundary coordinates.')
add('offset_pair','02_tensor','Offset Pair',58,32,rect(13,3,6,6,'innovation','token')+rect(40,3,6,6,'innovation','token')+text(16,20,'Left',7)+text(43,20,'Right',7)+note(58,30,'2 controls'),io(13,6,46,'control'),'Two offsets; units and normalized/actual state must be labeled in final figure.')
add('scalar','02_tensor','Scalar',24,26,rect(7,3,10,10,'geometry','token')+text(12,22,'Scalar',7),io(7,8,17,'scalar'),'One scalar, no value asserted.')
# Operators, distinct incoming ports, not implicitly connected wires.
for id,label,symbol,meaning in [('add','Addition','+','Addition; specify elementwise or other semantics.'),('subtract','Subtraction','−','Input a minus input b.'),('multiply','Elementwise Product','×','Elementwise product, not matrix multiplication.'),('matmul','Matrix Product','@','Matrix product; specify compatible dimensions.'),('concat','Concatenation','C','Concatenate along explicitly specified axis.'),('divide','Division','÷','Input a divided by input b.')]:
    add(id,'03_operator',label,24,24,circ(12,12,9)+text(12,15.4,symbol,11),[port('a',3,12,'in'),port('b',12,3,'in'),port('out',21,12,'out')],meaning)
# Tensor transformations, exact illustrative grids and operations.
def transform(id,label,rows,cols,rr,cc,method,highlight=None,outrole='feature',out_hl=None):
    cell=6; x=3; y=5; x2=cols*cell+35; w=x2+cc*cell+3; h=max(rows,rr)*cell+30
    b=grid(x,y,rows,cols,cell,'input',highlight)+arrow([(x+cols*cell+2,y+6),(x2-2,y+6)])+text((x+cols*cell+x2)/2,y+3,method,6.5)+grid(x2,y,rr,cc,cell,outrole,out_hl)+text(x+cols*cell/2,h-15,f'{rows} x {cols}',7)+text(x2+cc*cell/2,h-15,f'{rr} x {cc}',7)+note(w,h-4,'Example')
    add(id,'04_transform',label,w,h,b,[port('in',x,y+rows*cell/2,'in'),port('out',x2+cc*cell,y+rr*cell/2,'out')],f'Exact toy shapes, {method}; adapt axes and values to source.',f'{rows} x {cols} -> {rr} x {cc}')
transform('slice','Slice',3,4,3,2,'Slice',lambda i,j:'feature' if j in (1,2) else 'input')
transform('broadcast','Broadcast',1,3,3,3,'Expand',outrole='input')
transform('transpose','Transpose',2,3,3,2,'Swap axes',lambda i,j:'innovation' if i==0 and j==1 else 'input',out_hl=lambda i,j:'innovation' if i==1 and j==0 else 'input')
transform('mean_reduce','Mean Reduction',3,4,1,4,'Mean',lambda i,j:'geometry' if j==1 else 'input',out_hl=lambda i,j:'geometry' if j==1 else 'feature')
transform('reshape','Reshape',2,3,1,6,'Reshape',lambda i,j:'innovation' if (i,j)==(1,1) else 'input',out_hl=lambda i,j:'innovation' if j==4 else 'input')
b=grid(3,3,1,3,6,'input')+grid(3,16,1,2,6,'geometry')+path('M21 6 H30 V12 H35 M15 19 H30 V12')+arrow([(35,12),(48,12)])+grid(50,9,1,5,6,highlight=lambda i,j:'input' if j<3 else 'geometry')+text(42,28,'Concat last axis',7)+note(83,38,'Example: 3 + 2 = 5')
add('concat_vectors','04_transform','Vector Concatenation',83,41,b,[port('a',3,6,'in'),port('b',3,19,'in'),port('out',80,12,'out')],'Two distinct vectors concatenate, not sum.','1 x 3 plus 1 x 2 -> 1 x 5')
# Time and geometry drawings use common x axis, explicitly schematic.
def wave(x,y,w,h,phase=0,rate=1,role='input'):
    pts=[(x+w*i/40,y+h*(.5+.29*math.sin(2*math.pi*rate*i/40+phase)+.12*math.sin(6*math.pi*i/40+phase))) for i in range(41)]
    return path('M'+' L'.join(f'{a:.2f} {b:.2f}' for a,b in pts),colour=P[role]['emphasis'],width=sw['data'])
def series(id,label,roles,rates):
    n=len(roles);w=112;h=18*n+14;b=''
    for i,(role,rate) in enumerate(zip(roles,rates)):
        b+=path(f'M4 {16+18*i} H108',aux=True,colour='#A6A6A6')+wave(4,2+i*18,104,14,phase=i*.6,rate=rate,role=role)
    b+=note(w,h-3)
    add(id,'05_time_series',label,w,h,b,[port('out',108,9+9*(n-1),'out','series_bundle')],'Synthetic illustrative signal glyph; output port denotes the series bundle, not a sample. Redraw from data for experiments.')
series('time_series','Time Series',['input'],[1.5]);series('multichannel','Multichannel Series',['input','feature','innovation'],[1.5,2.1,1]);series('multiscale','Multiscale Series',['input','feature','geometry'],[3,1.5,.7]);series('trend_residual','Trend and Residual',['reference','innovation'],[.5,4])
# Geometry, no time-series wave inside window bars to avoid confusing exact coverage.
def wins(id,label,intervals,meaning,role='input',locked=False):
    w=112;h=16*len(intervals)+18;b=''
    for i,(a,z) in enumerate(intervals):b+=rect(a,3+i*16,z-a,12,role,'token')
    b+=path(f'M4 {h-14} H108',aux=True)+note(w,h-3)
    if locked:
        b+=path(f'M{intervals[0][0]} 1 V{h-14} M{intervals[-1][1]} 1 V{h-14}',dashed=True,aux=True)+text(18,h-15,'Fixed',7)+text(94,h-15,'Fixed',7)
    add(id,'06_geometry',label,w,h,b,[port('out',108,h-14,'out','geometry')],meaning)
wins('fixed_windows','Fixed Windows',[(4,38),(38,72),(72,106)],'Equal-length adjacent nonoverlapping illustrative intervals.',role='reference')
wins('overlap_windows','Overlapping Windows',[(4,52),(31,79),(59,108)],'Overlapping ordered intervals on a shared axis.')
wins('adaptive_windows','Adaptive Windows',[(4,38),(22,78),(62,108)],'Nonuniform overlapping example, fixed count; not trained output.',role='innovation')
wins('anchored_windows','Anchored Windows',[(4,48),(28,81),(59,108)],'First left and last right endpoints locked; inner offsets only.',role='innovation',locked=True)
b=rect(18,11,76,14,'geometry','token')+path('M18 8 V29 M56 8 V29 M94 8 V29',aux=True,dashed=True)+text(18,7,'Left',7)+text(56,7,'Center',7)+text(94,7,'Right',7)+path('M18 30 V34 H94 V30',aux=True)+text(56,42,'Width',7)+note(112,52)
add('boundary_center','06_geometry','Boundary and Center',112,55,b,[],'One interval, center is midpoint and width is endpoint difference.')
b=rect(20,3,72,12,'reference','token')+rect(26,26,58,12,'innovation','token')+path('M20 15 V42 M92 15 V42',aux=True,dashed=True)+arrow([(20,21),(26,21)],colour=P['innovation']['emphasis'])+arrow([(92,21),(84,21)],colour=P['innovation']['emphasis'])+note(112,49)
add('boundary_offset','06_geometry','Boundary Offset',112,52,b,[],'Reference vs updated interval on same axis; arrows indicate inward example, not actual trained motion.')
b=rect(22,9,68,17,'geometry','fill')+path('M56 3 V30',aux=True,dashed=True)+circ(69,17,3,'innovation')+text(22,37,'Min',7)+text(56,37,'Ref',7)+text(90,37,'Max',7)+note(112,47)
add('safety_interval','06_geometry','Safety Interval',112,50,b,[],'Illustrative symmetric allowed range; point is actual selected offset, not model data.')
b=rect(8,4,96,24,'input','region')+path('M8 19 H104',aux=True)+''.join(circ(8+16*i,19,2,'feature') for i in range(7))+path('M8 1 V30 M104 1 V30',aux=True,dashed=True)+note(112,39,'Sampling schematic')
add('interpolation_samples','06_geometry','Interpolation Samples',112,42,b,[],'Equal-spaced sampling locations in an interval; no interpolation values asserted.')
# Wires, connectors, and regions. Ports specify signal endpoints, not layout decoration.
add('data_arrow','07_connection','Data Arrow',56,12,arrow([(3,6),(53,6)]),io(3,6,53),'Solid forward data flow.')
add('control_arrow','07_connection','Control Arrow',56,12,arrow([(3,6),(53,6)],True,dashed=True),io(3,6,53,'control'),'Dashed control line only when legend defines it.')
add('elbow_arrow','07_connection','Elbow Arrow',56,32,arrow([(3,27),(23,27),(23,6),(53,6)]),[port('in',3,27,'in'),port('out',53,6,'out')],'Orthogonal routing around objects.')
add('split','07_connection','Signal Split',56,34,path('M3 17 H22 V7 M22 17 V27')+arrow([(22,7),(53,7)])+arrow([(22,27),(53,27)])+el('circle',cx=22,cy=17,r=1.3,fill=line),[port('in',3,17,'in'),port('out_top',53,7,'out'),port('out_bottom',53,27,'out')],'One signal duplicated; not two different inputs.')
add('residual','07_connection','Residual Route',72,35,arrow([(3,30),(3,5),(69,5),(69,30)]),[port('in',3,30,'in'),port('out',69,30,'out')],'Bypass path; connect to explicit add or actual residual operation.')
add('crossing','07_connection','Unconnected Crossing',44,38,arrow([(3,19),(41,19)])+path('M22 3 V14 M22 24 V35')+path('M22 14 Q31 19 22 24',colour='#FFFFFF',width=2.8)+path('M22 14 Q31 19 22 24')+el('polygon',points='22,35 20.6,31.4 23.4,31.4',fill=line),[port('a_in',3,19,'in'),port('a_out',41,19,'out'),port('b_in',22,3,'in'),port('b_out',22,35,'out')],'Bridge denotes crossing without connection; prefer avoiding crossings.')
add('region','07_connection','Function Region',86,42,rect(2,2,82,38,'innovation','region',r=2,stroke_dasharray=dash)+text(43,12,'Region',9,True),[],'Functional grouping only, not a computation or a data port.')
# Export individual standalone assets. Group inherited font and stroke defaults are local to each SVG.
index=[]
for rec in A:
    r=dict(rec);body=r.pop('body');w=r['width_pt'];h=r['height_pt'];p=OUT/r['category']/f"{r['id']}.svg";p.parent.mkdir(exist_ok=True)
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}pt" height="{h}pt" viewBox="0 0 {w} {h}"><title>{esc(r["label"])}</title><desc>{esc(r["meaning"])}</desc><g font-family="{esc(font)}">{body}</g></svg>\n'
    ET.fromstring(svg);p.write_text(svg,encoding='utf-8');r['file']=str(p.relative_to(ROOT));index.append(r)
    for q in r['ports']:
        assert 0<=q['x']<=w and 0<=q['y']<=h, (r['id'],q)
assert len({r['id'] for r in index})==len(index)
(OUT/'index.json').write_text(json.dumps({'version':'2.0','units':'pt','coordinate_origin':'upper left','style':'assets/style-tokens.json','components':index},ensure_ascii=False,indent=2)+'\n')
print(f'{len(index)} SVGs generated')
