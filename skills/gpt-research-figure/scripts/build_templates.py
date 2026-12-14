#!/usr/bin/env python3
"""Build ten editable V2 paper-architecture SVG templates from existing primitives.
All coordinates are final-print pt. Layouts are illustrative, not trained models.
Run from any directory: python scripts/build_templates.py
"""
from pathlib import Path
from xml.etree import ElementTree as ET
import json, math, html
ROOT = Path(__file__).resolve().parents[1]
STYLE = json.loads((ROOT/'assets/style-tokens.json').read_text(encoding='utf-8'))
LIB = {v['id']:v for v in json.loads((ROOT/'assets/primitives/index.json').read_text(encoding='utf-8'))['components']}
OUT = ROOT/'assets/templates'; OUT.mkdir(parents=True, exist_ok=True)
P=STYLE['palette']; INK=STYLE['ink']; LINE=STYLE['outline']; SW=STYLE['stroke_pt']; FS=STYLE['font']['size_pt']; FONT=STYLE['font']['latin']+', Tinos, Liberation Serif, serif'
DASH=' '.join(map(str,STYLE['dash_pt'])); RECORDS=[]
def esc(x):return html.escape(str(x),quote=True)
def tag(n,body='',**a):return '<'+n+''.join(f' {k.replace("_","-")}="{esc(v)}"' for k,v in a.items())+'>'+body+'</'+n+'>'
def text(x,y,s,size=None,bold=False,anchor='middle'):
    return tag('text',esc(s),x=x,y=y,font_size=size or FS['node'],font_weight='bold' if bold else 'normal',text_anchor=anchor,fill=INK)
def rect(x,y,w,h,role='feature',shade='fill',dashed=False):
    return tag('rect',x=x,y=y,width=w,height=h,rx=STYLE['radius_pt'],fill=P[role][shade],stroke=LINE,stroke_width=SW['group' if dashed else 'node'],**({'stroke_dasharray':DASH} if dashed else {}))
def arrow(points,aux=False,head=True):
    points=[tuple(p) for p in points]; assert len(points)>=2 and all(a!=b for a,b in zip(points,points[1:])),points
    d='M'+' L'.join(f'{x:g} {y:g}' for x,y in points)
    out=tag('path',d=d,fill='none',stroke=LINE,stroke_width=SW['auxiliary' if aux else 'data'],stroke_linecap='round',stroke_linejoin='round',**({'stroke_dasharray':DASH} if aux else {}))
    if head:
        x,y=points[-1]; a,b=points[-2]; ang=math.atan2(y-b,x-a); L=STYLE['arrow_pt']['length']; r=STYLE['arrow_pt']['width']/2
        bx=x-L*math.cos(ang); by=y-L*math.sin(ang)
        out+=tag('polygon',points=f'{x:g},{y:g} {bx-r*math.sin(ang):.3f},{by+r*math.cos(ang):.3f} {bx+r*math.sin(ang):.3f},{by-r*math.cos(ang):.3f}',fill=LINE)
    return out
class Scene:
    def __init__(self,id,title,w,h,usage,note):
        self.id=id; self.title=title; self.w=w; self.h=h; self.usage=usage; self.note=note
        self.bg=[]; self.shapes=[]; self.wires=[]; self.labels=[]; self.nodes={}; self.edges=[]; self.regions=[]; self.annotations=[]
    def _check_box(self,x,y,w,h):
        assert w>0 and h>0 and x>=0 and y>=0 and x+w<=self.w and y+h<=self.h,(self.id,x,y,w,h)
    def region(self,x,y,w,h,title,role='innovation'):
        self._check_box(x,y,w,h); self.bg.append(rect(x,y,w,h,role,'region',True)); self.label(x+w/2,y+11,title,FS['stage_title'],True); self.regions.append(dict(x=x,y=y,width_pt=w,height_pt=h,title=title,role=role))
    def label(self,x,y,s,size=None,bold=False,anchor='middle'):
        assert 0<=x<=self.w and 0<=y<=self.h,(self.id,s,x,y); self.labels.append(text(x,y,s,size,bold,anchor)); self.annotations.append(dict(x=x,y=y,text=s,size_pt=size or FS['node'],bold=bold,anchor=anchor))
    def _node(self,n,x,y,w,h,ports,svg,**kw):
        assert n not in self.nodes,(self.id,n); self._check_box(x,y,w,h)
        for a in ports:
            assert 0<=a['x']<=w and 0<=a['y']<=h,(n,a)
        self.nodes[n]=dict(x=x,y=y,width_pt=w,height_pt=h,ports=ports,**kw); self.shapes.append(tag('g',svg,id=n,transform=f'translate({x:g} {y:g})'))
    def place(self,n,primitive,x,y,role=None,label=None):
        r=LIB[primitive]; raw=(ROOT/r['file']).read_text(encoding='utf-8'); root=ET.fromstring(raw)
        assert root.tag.endswith('svg'); body=raw[raw.index('<g '):raw.rindex('</svg>')]
        # Only presentation overrides for token strips; coordinates remain unchanged.
        if role is not None or label is not None:
            assert primitive=='token_strip'
            if role is not None: body=body.replace(P['input']['token'],P[role]['token'])
            if label is not None: body=body.replace('>Tokens</text>','>'+esc(label)+'</text>')
        self._node(n,x,y,r['width_pt'],r['height_pt'],r['ports'],body,primitive=primitive,**({'role_override':role} if role else {}),**({'label_override':label} if label else {}))
    def block(self,n,label,x,y,w,h=24,role='feature',ports=None):
        if ports is None:ports=[('in',0,h/2,'in'),('out',w,h/2,'out')]
        p=[dict(name=k,x=a,y=b,direction=d,kind='context-dependent') for k,a,b,d in ports]
        self._node(n,x,y,w,h,p,rect(0,0,w,h,role)+text(w/2,h/2+2.7,label),label=label,role=role)
    def point(self,ref):
        n,k=ref.split('.'); a=self.nodes[n]; p=next(p for p in a['ports'] if p['name']==k); return (a['x']+p['x'],a['y']+p['y']),p
    def wire(self,src,dst,via=(),aux=False):
        a,pa=self.point(src); b,pb=self.point(dst); assert pa['direction']=='out' and pb['direction']=='in',(self.id,src,dst)
        pts=[a,*via,b]; self.line(pts,aux,True,src=src,dst=dst)
    def line(self,pts,aux=False,head=True,**kw):
        for x,y in pts: assert 0<=x<=self.w and 0<=y<=self.h,(self.id,x,y)
        self.wires.append(arrow(pts,aux,head)); self.edges.append(dict(points=pts,auxiliary=aux,arrowhead=head,**kw))
    def dot(self,x,y):self.wires.append(tag('circle',cx=x,cy=y,r=1.2,fill=LINE))
    def save(self):
        for e in self.edges:
            if 'src' in e: assert tuple(e['points'][0])==self.point(e['src'])[0],(self.id,e)
            if 'dst' in e: assert tuple(e['points'][-1])==self.point(e['dst'])[0],(self.id,e)
            if 'branch_from' in e: assert self.point(e['branch_from'])[1]['direction']=='out'
        body=''.join(self.bg+self.wires+self.shapes+self.labels)
        body=text(8,12,self.title,FS['stage_title'],True,'start')+body+text(8,self.h-5,self.note,FS['auxiliary'],False,'start')
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}pt" height="{self.h}pt" viewBox="0 0 {self.w} {self.h}">'+tag('title',esc(self.title))+tag('desc',esc(self.usage))+tag('g',body,font_family=FONT)+'</svg>\n'
        ET.fromstring(svg); file=OUT/(self.id+'.svg'); file.write_text(svg,encoding='utf-8')
        RECORDS.append(dict(id=self.id,title=self.title,usage=self.usage,note=self.note,file=str(file.relative_to(ROOT)),width_pt=self.w,height_pt=self.h,nodes=self.nodes,edges=self.edges,regions=self.regions,annotations=self.annotations))
# 01: compact full-model pipeline.
s=Scene('01_pipeline','Pipeline',426,90,'Overview: token input, projection, sequence backbone and prediction head.','Illustrative topology; token strips are schematic.')
s.place('input','token_strip',10,40,label='Input'); s.place('embed','linear',86,34); s.region(159,22,76,46,'Backbone'); s.place('core','ssm',172,34); s.place('head','mlp',258,34); s.place('output','token_strip',350,40,role='feature',label='Output')
for a,b in [('input.out','embed.in'),('embed.out','core.in'),('core.out','head.in'),('head.out','output.in')]:s.wire(a,b)
s.label(111,29,'Projection',7); s.label(283,29,'Prediction head',7); s.save()
# 02: two distinct inputs, not a fake shared split.
s=Scene('02_dual_branch','Dual-Branch Fusion',430,136,'Two independent features are transformed, aligned and concatenated.','Illustrative; align batch, sequence and other non-concatenated axes.')
s.place('content','token_strip',10,28,label='Content'); s.place('content_map','mlp',96,22); s.place('geometry','geometry_pair',10,86); s.block('geometry_map','Normalize',96,80,70,24,'geometry'); s.place('join','concat',224,80); s.place('mix','linear',278,80); s.place('output','token_strip',356,86,role='feature',label='Fused')
s.wire('content.out','content_map.in'); s.wire('content_map.out','join.b',[(236,34)]); s.wire('geometry.out','geometry_map.in'); s.wire('geometry_map.out','join.a'); s.wire('join.out','mix.in'); s.wire('mix.out','output.in'); s.label(178,28,'Content',7); s.label(195,87,'Geometry',7); s.label(236,111,'Concat',7); s.save()
# 03: actual skip route to second input of add.
s=Scene('03_residual','Residual Connection',330,100,'Residual addition of transformed and original compatible tensors.','Illustrative; residual addition requires compatible tensor shapes.')
s.place('input','token_strip',10,52,label='Input');s.place('transform','mlp',104,46);s.place('add','add',198,46);s.place('output','token_strip',256,52,role='feature',label='Output')
s.wire('input.out','transform.in');s.wire('transform.out','add.a');s.wire('add.out','output.in');s.line([(80,58),(80,26),(210,26),(210,49)],branch_from='input.out',dst='add.b');s.dot(80,58);s.label(145,23,'Skip',7);s.save()
# 04: Q K V each enters its own declared port.
s=Scene('04_cross_attention','Cross-Attention',304,149,'Separate Q/K/V sources with query-aligned output.','Illustrative; output sequence length follows Q, not K or V.')
for name,kind,y in [('query','query_strip',24),('key','key_strip',62),('value','value_strip',100)]:s.place(name,kind,10,y)
s.place('attn','cross_attention',118,49);s.place('output','token_strip',234,62,role='feature',label='Output')
s.wire('query.out','attn.Q',[(96,30),(96,56)]);s.wire('key.out','attn.K');s.wire('value.out','attn.V',[(96,106),(96,80)]);s.wire('attn.out','output.in');s.save()
# 05: recurrent cells expose actual state and vertical sample ports.
s=Scene('05_state_scan','Recurrent State Scan',390,136,'Three illustrative state updates with shared parameters and one input/output at each step.','Schematic unrolling; the state length and sequence length are not specified.')
for i,x in enumerate((42,166,290),1):
    s.block('cell'+str(i),'SSM',x,55,50,24,ports=[('state_in',0,12,'in'),('state_out',50,12,'out'),('input',25,0,'in'),('output',25,24,'out')]);s.block('x'+str(i),'Input',x+3,25,44,17,'input',ports=[('out',22,17,'out')]);s.block('y'+str(i),'Output',x+3,94,44,17,'feature',ports=[('in',22,0,'in')]);s.wire('x'+str(i)+'.out','cell'+str(i)+'.input');s.wire('cell'+str(i)+'.output','y'+str(i)+'.in')
s.line([(8,67),(42,67)]);s.label(22,60,'Initial',7);s.wire('cell1.state_out','cell2.state_in');s.wire('cell2.state_out','cell3.state_in');s.label(129,61,'State',7);s.label(253,61,'State',7);s.line([(340,67),(382,67)]);s.label(360,60,'State',7);s.label(195,121,'Shared cell parameters',7);s.save()
# 06: a schematic gated SSM (not a claim to reproduce a specific Mamba implementation).
s=Scene('06_gated_ssm','Gated SSM',468,126,'A Mamba-style illustrative sequence branch and an independent gate with explicit elementwise product.','Illustrative; exact Mamba version, projections and residuals must be verified.')
s.place('input','token_strip',8,79,label='Input');s.place('p1','linear',100,31);s.place('conv','conv1d',160,31);s.place('act','silu',220,31);s.place('ssm','ssm',280,31);s.place('p2','linear',100,73);s.place('gate','silu',170,73);s.place('mul','multiply',352,73);s.place('output','linear',400,73)
s.wire('input.out','p2.in');s.line([(80,85),(80,43),(102,43)],branch_from='input.out',dst='p1.in');s.dot(80,85)
for a,b in [('p1.out','conv.in'),('conv.out','act.in'),('act.out','ssm.in'),('p2.out','gate.in'),('gate.out','mul.a'),('mul.out','output.in')]:s.wire(a,b)
s.wire('ssm.out','mul.b',[(364,43)]);s.label(230,27,'Sequence branch',7);s.label(245,81,'Gate',7);s.save()
# 07: independent branch outputs and explicit 3-input fusion.
s=Scene('07_multiscale','Multi-Scale Fusion',474,165,'Three input scales, each with an independent encoder and sequence block, then a fusion operator.','Illustrative; resampling/alignment and the real fusion operation must be specified.')
s.place('scales','multiscale',10,50)
for i,(y,label) in enumerate([(26,'Fine'),(65,'Medium'),(104,'Coarse')]):
    s.place('patch'+str(i),'patch_encoder',154,y);s.place('ssm'+str(i),'ssm',246,y);s.wire('patch'+str(i)+'.out','ssm'+str(i)+'.in');s.label(190,y-3,label,7)
s.block('fusion','Fusion',340,52,56,50,'innovation',ports=[('fine',0,10,'in'),('medium',0,25,'in'),('coarse',0,40,'in'),('out',56,25,'out')]);s.block('output','Output',414,65,50,24,'feature')
# The input glyph represents a scale bundle; fan-out is scale selection, not replication.
s.line([(118,77),(136,77),(136,38),(156,38)],src='scales.out',dst='patch0.in',selection='fine');s.line([(136,77),(156,77)],branch_from='scales.out',dst='patch1.in',selection='medium');s.line([(136,77),(136,116),(156,116)],branch_from='scales.out',dst='patch2.in',selection='coarse');s.dot(136,77);s.label(136,23,'Select scales',7)
s.wire('ssm0.out','fusion.fine',[(320,38),(320,62)]);s.wire('ssm1.out','fusion.medium');s.wire('ssm2.out','fusion.coarse',[(320,116),(320,92)]);s.wire('fusion.out','output.in');s.save()
# 08: inset leader is not a computational arrow; inset deliberately shows partial detail.
s=Scene('08_overview_inset','Overview and Inset',450,204,'Compact overview with a clearly marked partial detail of one component.','Illustrative; dashed leaders mark the inset, not data flow.')
s.place('input','token_strip',12,44,label='Input');s.block('adaptive','Adaptive Patching',105,38,96,24,'innovation');s.place('backbone','ssm',246,38);s.place('head','mlp',338,38)
s.wire('input.out','adaptive.in');s.wire('adaptive.out','backbone.in');s.wire('backbone.out','head.in');s.region(72,91,306,94,'Offset Prediction (Partial Detail)','innovation')
s.line([(105,62),(72,91)],True,False);s.line([(201,62),(378,91)],True,False)
s.place('features','token_strip',84,130,label='Features');s.place('offset','offset_head',162,124);s.place('tanh','tanh',242,124);s.place('controls','offset_pair',310,130);s.wire('features.out','offset.features');s.wire('offset.logits','tanh.in');s.wire('tanh.out','controls.in');s.label(338,174,'Normalized',7);s.save()
# 09: windows shown in the same pt scale and with fixed illustrative count.
s=Scene('09_before_after','Adaptive Windows: Before / After',304,117,'Compare reference and updated overlapping windows on identical schematic time axes.','Same illustrative time scale and count; these are not trained boundaries.')
s.label(72,26,'Reference',8,True);s.label(232,26,'Adaptive',8,True);s.place('reference','overlap_windows',16,32);s.place('adaptive','adaptive_windows',176,32);s.line([(132,56),(168,56)]);s.save()
# 10: offset logits, Tanh, safety budget multiplication and real reference bypass.
s=Scene('10_bounded_deformation','Bounded Boundary Deformation',478,167,'Generic bounded signed offsets multiplied by a geometric budget, then applied to the unchanged reference.','Schematic; dashed arrow = budget; anchor/config inputs to budget are omitted here.')
s.block('reference','Reference',16,30,70,24,'reference',ports=[('out',70,12,'out')]);s.block('features','Fused Features',10,105,72,24,'input',ports=[('out',72,12,'out')]);s.place('budget','safety_box',142,50);s.place('offset','offset_head',98,105);s.place('tanh','tanh',180,105);s.place('mul','multiply',276,105);s.place('deform','deformation',360,105);s.block('output','Output',436,105,36,24,'feature',ports=[('in',0,12,'in')])
s.line([(86,42),(104,42),(104,62),(144,62)],src='reference.out',dst='budget.geometry');s.line([(104,42),(338,42),(338,113),(362,113)],branch_from='reference.out',dst='deform.reference');s.dot(104,42);s.wire('features.out','offset.features');s.wire('offset.logits','tanh.in');s.wire('tanh.out','mul.a');s.wire('budget.budget','mul.b',[(288,62)],True);s.wire('mul.out','deform.offset',[(322,117),(322,121)]);s.wire('deform.geometry','output.in');s.label(218,37,'Unmodified reference',7);s.label(241,57,'Budget',7);s.label(254,112,'Signed',7);s.label(288,137,'Actual offsets',7);s.save()
assert len(RECORDS)==10 and len({r['id'] for r in RECORDS})==10
(OUT/'index.json').write_text(json.dumps(dict(version='2.0',units='pt',style='assets/style-tokens.json',templates=RECORDS),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'{len(RECORDS)} templates built and XML/port bounds validated')
