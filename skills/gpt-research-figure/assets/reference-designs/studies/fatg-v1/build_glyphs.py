from pathlib import Path
import json, math, html, zipfile, re
import numpy as np
import matplotlib as mpl
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MP
from PIL import Image
import cairosvg
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
S=json.loads((ROOT/'style-tokens.json').read_text())
G=json.loads((ROOT/'geometry_example.json').read_text())
P=S['palette']; ink=S['ink']; line=S['outline']; FONT='Times New Roman, Tinos, serif'
mpl.rcParams['mathtext.fontset']='stix'
W,H=240,142
entries=[]
def esc(s):return html.escape(str(s),quote=True)
def at(**kw):return ' '.join(f'{k.replace("_","-")}="{esc(v)}"' for k,v in kw.items() if v is not None)
class Panel:
 def __init__(self,num,module,title,source,rule,contract):
  self.num=num;self.module=module;self.title=title;self.source=source;self.rule=rule;self.contract=contract;self.a=[];self.maths=[]
  self.text(8,13,f'{num:02d}  {title}',9,True,'start');self.path([(8,19),(232,19)],'#A6A6A6',.4)
  self.text(8,135,source,6.5,False,'start','#595959')
 def add(self,s):self.a.append(s)
 def rect(self,x,y,w,h,fill='none',stroke=line,sw=.45,rx=0,dash=None):self.add('<rect '+at(x=x,y=y,width=w,height=h,fill=fill,stroke=stroke,stroke_width=sw,rx=rx,stroke_dasharray=dash) +'/>')
 def path(self,pts,stroke=line,sw=.65,dash=None):self.add('<polyline '+at(points=' '.join(f'{x:.3f},{y:.3f}' for x,y in pts),stroke=stroke,stroke_width=sw,stroke_dasharray=dash,fill='none',stroke_linecap='round',stroke_linejoin='round')+'/>')
 def poly(self,pts,fill,stroke=line,sw=.45):self.add('<polygon '+at(points=' '.join(f'{x:.3f},{y:.3f}' for x,y in pts),fill=fill,stroke=stroke,stroke_width=sw)+'/>')
 def arrow(self,pts,stroke=line,sw=.65,dash=None):
  a,b=pts[-2:];dx=b[0]-a[0];dy=b[1]-a[1];norm=math.hypot(dx,dy);assert norm>3.6
  ux,uy=dx/norm,dy/norm;z=(b[0]-3.6*ux,b[1]-3.6*uy);self.path(pts[:-1]+[z],stroke,sw,dash);self.poly([b,(z[0]-1.4*uy,z[1]+1.4*ux),(z[0]+1.4*uy,z[1]-1.4*ux)],stroke,'none')
 def dot(self,x,y,r=1.6,fill=line,stroke='none'):self.add('<circle '+at(cx=x,cy=y,r=r,fill=fill,stroke=stroke,stroke_width=.45)+'/>' )
 def text(self,x,y,t,size=8,bold=False,anchor='middle',color=ink,italic=False):self.add('<text '+at(x=x,y=y,font_family=FONT,font_size=size,font_weight='bold' if bold else 'normal',font_style='italic' if italic else 'normal',text_anchor=anchor,fill=color)+'>'+esc(t)+'</text>')
 def math(self,x,y,t,size=8,anchor='middle'):
  p=TextPath((0,0),'$'+t+'$',size=size,prop=FontProperties(family='STIXGeneral')); e=p.get_extents();sh=(e.x0+e.x1)/2 if anchor=='middle' else e.x0 if anchor=='start' else e.x1;d=[]
  for v,c in p.iter_segments(curves=True,simplify=False):
   if c==MP.CLOSEPOLY:d.append('Z');continue
   v=np.array(v).reshape(-1,2);v[:,0]+=x-sh;v[:,1]=y-v[:,1];d.append({MP.MOVETO:'M',MP.LINETO:'L',MP.CURVE3:'Q',MP.CURVE4:'C'}[c]+' '.join(f'{n:.3f}' for n in v.flatten()))
  self.add('<g '+at(fill=ink,data_tex=t)+'><desc>'+esc(t)+'</desc><path d="'+' '.join(d)+'"/></g>');self.maths.append(t)
 def block(self,x,y,w,h,label,role='feature'):
  self.rect(x,y,w,h,P[role]['fill'],line,.45,2);self.text(x+w/2,y+h/2+2.6,label)
 def cell(self,x,y,w=8,h=8,role='input',shade='token'):self.rect(x,y,w,h,P[role][shade],line,.4)
 def grid(self,x,y,rows,cols,w=8,h=8,role='input',g=1):
  for i in range(rows):
   for j in range(cols):self.cell(x+j*(w+g),y+i*(h+g),w,h,role)
  return x+cols*(w+g)-g,y+rows*(h+g)-g
 def circleop(self,x,y,op,r=7):self.dot(x,y,r,'#FFFFFF',line);self.text(x,y+3.1,op,10)
 def projection(self,x,y,w,h1,h2,role='feature'):
  c=y+(max(h1,h2))/2;self.poly([(x,c-h1/2),(x+w,c-h2/2),(x+w,c+h2/2),(x,c+h1/2)],P[role]['fill']);return c
 def region(self,x,y,w,h,role='reference'):self.rect(x,y,w,h,P[role]['region'],line,.45,2,'2.5 1.9')
 def finish(self):
  name=f'{self.num:02d}_{re.sub("[^a-z0-9]+","_",self.title.lower()).strip("_")}'
  svg='<svg xmlns="http://www.w3.org/2000/svg" width="240pt" height="142pt" viewBox="0 0 240 142"><title>'+esc(self.title)+'</title><desc>'+esc(self.contract+' Reference-inspired original glyph; not a copied source figure.')+'</desc><rect width="240" height="142" fill="#FFFFFF"/>'+''.join(self.a)+'</svg>'
  ET.fromstring(svg);(ROOT/(name+'.svg')).write_text(svg);cairosvg.svg2png(bytestring=svg.encode(),write_to=str(ROOT/(name+'.png')),dpi=216)
  entries.append(dict(id=self.num,module=self.module,title=self.title,source=self.source,transfer=self.rule,scientific_contract=self.contract,file=name+'.svg',math_source=self.maths,body=''.join(self.a)));return self

def p(n,m,t,s,r,c):return Panel(n,m,t,s,r,c)
def wave(f,x,y,w,h,phase=0,col=None):
 pts=[(x+i*w/23,y+h*(.52+.26*math.sin(i*.65+phase)+.12*math.cos(i*1.2+phase))) for i in range(24)];f.path(pts,col or P['input']['emphasis'],.65)
def win(f,x,y,w,h,role='innovation',dash=None):f.rect(x,y,w,h,P[role]['fill'],line,.45,0,dash)

f=p(1,1,'Multivariate History','PatchTST Fig. 1(a); TimeMixer Fig. 1','Independent waveform rows, consistent channel axis','Input [B,96,C]; post-RevIN if enabled; shown curves illustrative.')
for i in range(3):
 y=36+i*24;f.rect(38,y,160,17,'#FFFFFF',line,.4);wave(f,41,y+1,153,15,i*1.7);f.text(32,y+11,['1','2','C'][i],7,anchor='end',italic=i==2)
f.text(118,112,'channel excerpts',7);f.math(118,124,r'\mathsf{\mathbf{X}}\ [B,96,C]',8);f.finish()

f=p(2,1,'Overlapping Patch Extraction','HDMixer Fig. 3; PatchTST Fig. 1','Aligned point samples and rectangular windows; exact stride','First three patches have 4 samples, stride 1; partial excerpt; no padding.')
xs=[27+i*25 for i in range(8)];ys=[51,42,50,33,43,54,40,46]
f.path(list(zip(xs,ys)),P['input']['emphasis']);
for x,y in zip(xs,ys):f.dot(x,y,1.55,P['input']['emphasis'])
for i,x in enumerate(xs):f.text(x,64,str(i),7)
for i in range(3):
 y=73+i*13;f.rect(xs[i]-7,y,89,10,P['input']['fill'],P['input']['emphasis'],.55)
 for j in range(4):f.dot(xs[i+j],y+5,1.4,P['input']['emphasis'])
 f.text(xs[i]+88,y+8,f'P{i+1}',7,anchor='start')
f.text(120,124,'P = 4, stride = 1; 3 of 93 shown',7);f.finish()

f=p(3,1,'Shared Patch MLP','Mamba Fig. 3; PatchTST Fig. 1','Trapezoid only for dimension change; activation as circle; shared weights','Linear 4 to 32, GELU, Linear 32 to 32, weights shared over all patches and channels.')
f.grid(12,62,4,1,8,6);f.arrow([(20,75),(38,75)]);c=f.projection(38,51,34,18,48);f.text(55,c+2.5,'Linear',7.5);f.arrow([(72,c),(90,c)]);f.circleop(98,c,'G',8);f.text(98,97,'GELU',7);f.arrow([(106,c),(122,c)]);f.block(122,60,44,30,'Linear');f.arrow([(166,c),(185,c)]);f.grid(185,52,6,2,8,6,role='input');f.math(16,111,r'4',8);f.math(55,111,r'4\to32',8);f.math(144,111,r'32\to32',8);f.math(194,111,r'32',8);f.text(120,124,'One shared MLP; token grids schematic',7);f.finish()

f=p(4,1,'Base Token Sequence','CVPR-Figure Attention Tokens; PatchTST Fig. 1','Token strips arranged by channel and time; persistent blue provenance','Base tokens Z [B,93,C,32]; each cell denotes one 32-D token; not 32 raw points.')
f.text(129,36,'patch index',8);f.arrow([(41,40),(214,40)]);
for i,lab in enumerate(['1','2','C']):
 y=48+i*18;f.text(32,y+9,lab,7,anchor='end',italic=lab=='C')
 for j in range(7):f.cell(41+j*17,y,14,12)
 f.text(168,y+9,'…',10);f.cell(193,y,14,12)
f.math(120,116,r'\mathsf{\mathbf{Z}}\ [B,93,C,32]',8);f.text(120,125,'Each cell: 32-D token (excerpt)',7);f.finish()

f=p(5,1,'Base Center Grid','HDMixer Fig. 3; original coordinate glyph','Point centers and a separate count-only dependency, not feature values','Coordinates c_i=i+1.5, i=0,...,92, from fixed P/stride and N0=93.')
f.block(12,31,62,20,'Patch Count','reference');f.arrow([(74,41),(90,41)],dash='2.5 1.9');f.block(90,31,82,20,'Center Grid','geometry');f.arrow([(131,51),(131,82)]);f.path([(20,82),(220,82)],line,.55)
for j,x in enumerate([25,55,85,115,205]):f.dot(x,82,2,P['geometry']['emphasis'],line);f.text(x,96,['1.5','2.5','3.5','4.5','93.5'][j],7)
f.text(159,81,'…',10);f.math(120,115,r'c_i=i+1.5,\quad i=0,\ldots,92',8);f.text(120,125,'Dashed: count only; center grid is fixed.',7);f.finish()

f=p(6,2,'Cross-Channel Statistics','HDMixer Fig. 2; original tensor reduction','Explicit axis-oriented reduction and concatenated mean/std vectors','At each base patch, reduce over C; mean/std both D=32, concatenate to 64.')
f.grid(14,43,4,5,9,9);f.rect(23,42,11,40,'none',P['input']['emphasis'],.65);f.text(36,36,'patch index',7);f.math(8,67,'C',7)
f.arrow([(62,62),(84,62)]);f.region(84,31,69,68,'reference');f.text(119,43,'Reduce over C',7.5,True);f.text(89,57,'Mean',7,anchor='start');f.grid(114,50,1,4,7,8,role='feature');f.text(89,79,'Std',7,anchor='start');f.grid(114,72,1,4,7,8,role='feature');f.arrow([(153,65),(170,65)]);f.grid(173,61,1,3,7,8,role='feature');f.grid(200,61,1,3,7,8,role='feature');f.text(184,58,'Mean',7);f.text(211,58,'Std',7);f.math(197,83,r'32+32',7);f.math(120,116,r'[B,93,C,32]\;\to\;[B,93,64]',8);f.text(120,125,'Schematic cells; concatenate along features.',7);f.finish()

f=p(7,2,'Position-Conditioned Features','CVPR-Figure Pipeline 4-stage','Parallel feature and position paths meet at a visible addition','Summary Linear 64 to 32; relative centers Linear 1 to 32; broadcast position across batch.')
f.grid(12,36,2,4,8,8,role='feature');f.arrow([(47,44),(62,44)]);cy=f.projection(62,31,40,26,18);f.text(82,cy+2.5,'Linear',7);f.arrow([(102,44),(175,44),(175,60)]);f.grid(14,90,1,4,8,8,role='geometry');f.arrow([(49,94),(64,94)]);cy=f.projection(64,81,39,14,26,'geometry');f.text(83,cy+2.5,'Linear',7);f.arrow([(103,94),(153,94),(153,68),(167,68)]);f.circleop(175,68,'+',8);f.arrow([(183,68),(200,68)]);f.grid(200,56,3,3,7,7,role='feature');f.math(122,37,r'64\to32',7);f.math(128,87,r'1\to32',7);f.text(129,107,'Broadcast B',7);f.math(120,123,r'\mathbf{F}\ [B,93,32]',8);f.finish()

f=p(8,2,'Learned Queries and Cross-Attention','CVPR-Figure Attention Tokens; FigGenie AI','Colored source tokens flank a narrow attention region; outputs follow queries','Learned Q [32,32] expands to [B,32,32]; F supplies K and V [B,93,32]; four heads; output [B,32,32].')
f.text(39,33,'Learned Q',8,True);f.grid(21,39,1,4,8,8,role='geometry');f.math(39,57,r'[32,32]',7);f.arrow([(56,43),(73,43)]);f.grid(76,34,2,4,8,8,role='geometry');f.text(94,62,'Expand B',7);f.arrow([(111,43),(139,43)]);f.region(139,27,31,80,'input');f.text(154,63,'Cross',7.5,True);f.text(154,74,'Attn.',7.5,True);f.grid(12,79,2,5,8,8,role='feature');f.text(34,105,'Shared F',7);f.path([(56,87),(67,87),(67,74),(122,74)],line,.65);f.dot(67,87,1.4);f.arrow([(122,74),(139,74)]);f.arrow([(67,87),(67,98),(139,98)]);f.text(124,70,'K',7);f.text(124,94,'V',7);f.arrow([(170,67),(185,67)]);f.grid(187,58,2,4,8,8,role='geometry');f.text(205,84,'32 queries',7);f.math(120,118,r'Q:[B,32,32]\quad K,V:[B,93,32]',7.5);f.text(120,126,'4 heads; token strips schematic.',6.5);f.finish()

f=p(9,2,'Two Geometry Scores','CVPR-Figure Module Detail; Mamba Fig. 3','Projection to paired output strips; avoid generic long text blocks','Linear 32 to 2; slope and overlap logits for each of 32 queries; zero initialized head.')
f.grid(13,53,4,4,8,8,role='geometry');f.arrow([(48,70),(70,70)]);cy=f.projection(70,48,46,44,22,'innovation');f.text(93,cy+2.5,'Linear',8);f.arrow([(116,70),(137,70)]);f.path([(137,70),(137,50),(155,50)]);f.dot(137,70);f.arrow([(155,50),(167,50)]);f.arrow([(137,70),(137,87),(167,87)]);f.grid(169,46,1,5,8,8,role='innovation');f.grid(169,83,1,5,8,8,role='innovation');f.text(191,42,'Slope',8);f.text(191,79,'Overlap',8);f.math(93,108,r'32\to2',8);f.math(120,122,r'[B,32,2]\;\;\mathrm{(logits)}',8);f.finish()

l=np.array(G['left']);r=np.array(G['right']);j=G['local_zero_based_index'];idx=[j-1,j,j+1]; lo=float(l[j-1]-.5);hi=float(r[j+1]+.5); X=lambda v:16+(float(v)-lo)/(hi-lo)*208
f=p(10,2,'Right-Boundary Advancement','HDMixer Fig. 3; original FATG geometry','Same-coordinate windows and measured right-boundary step','Three actual synthetic windows from 32; d^R is distance between consecutive right edges, not width.')
for ii,k in enumerate(idx):
 y=42+ii*19;win(f,X(l[k]),y,X(r[k])-X(l[k]),12);f.path([(X(r[k]),y+12),(X(r[k]),104)],P['innovation']['emphasis'],.55,'2.5 1.9');f.dot(X(r[k]),104,1.6,P['innovation']['emphasis'])
a,b=X(r[j-1]),X(r[j]);f.path([(a,32),(b,32)],line,.55);f.path([(a,29),(a,35)],line,.55);f.path([(b,29),(b,35)],line,.55);f.math((a+b)/2,29,r'd_k^R',8);f.path([(16,104),(224,104)],line,.55);f.math(a,115,r'r_{k-1}',7);f.math(b,115,r'r_k',7);f.text(120,125,'Local excerpt; shared coordinate scale.',7);f.finish()

f=p(11,2,'Left Step and Width Recurrence','HDMixer Fig. 3; original FATG geometry','Aligned window bars; bracket for width and separate left-step measure','Left advance beta times previous width; new width = previous width - left advance + right advance.')
for ii,k in enumerate([j-1,j]):
 y=44+ii*30;win(f,X(l[k]),y,X(r[k])-X(l[k]),15,'reference' if ii==0 else 'innovation');f.text(X(l[k])+3,y+10,'Prev.' if ii==0 else 'Next',7,anchor='start')
a,b=X(l[j-1]),X(l[j]);f.path([(a,36),(b,36)],line,.55);f.path([(a,33),(a,39)],line,.55);f.path([(b,33),(b,39)],line,.55);f.math((a+b)/2,31,r'd_k^L',7.5)
a,b=X(l[j]),X(r[j]);f.path([(a,96),(b,96)],line,.55);f.path([(a,93),(a,99)],line,.55);f.path([(b,93),(b,99)],line,.55);f.math((a+b)/2,108,r'W_k',8);f.math(120,124,r'W_k=(1-\beta_k)W_{k-1}+d_k^R',8);f.finish()

f=p(12,3,'Temporal Context per Channel','HDMixer Fig. 2; original tensor reduction','Long token rows collapse along time while channel identity remains','Temporal mean over N0=93, preserves C and D=32; not channel mean or local context.')
f.text(63,34,'patch index',7);f.arrow([(24,39),(114,39)]);
for i in range(3):
 y=49+i*18;f.text(16,y+8,['1','2','C'][i],7,anchor='end')
 for t in range(6):f.cell(24+t*14,y,12,10)
 f.arrow([(106,y+5),(133,y+5)]);f.cell(137,y,32,10,'feature');f.text(185,y+8,'Mean',7,anchor='start')
f.math(120,116,r'[B,93,C,32]\to[B,C,32]',8);f.text(120,125,'Reduce patch axis only; schematic.',7);f.finish()

f=p(13,3,'Geometry-Conditioned Concatenation','HDMixer Fig. 2; CVPR-Figure Pipeline','Parallel tensor strips converge along feature axis; show replicated positions','Broadcast context across K=32 and normalized center/width across C; concat 32+2=34.')
f.grid(13,39,2,4,8,8,role='feature');f.text(30,68,'Context',7);f.grid(13,86,2,2,8,8,role='geometry');f.text(30,111,'Position',7);f.arrow([(48,47),(69,47)]);f.arrow([(30,94),(69,94)]);f.grid(73,35,3,5,7,7,role='feature');f.grid(73,82,3,2,7,7,role='geometry');f.text(94,67,'Expand K',7);f.text(94,112,'Expand C',7);f.arrow([(112,47),(140,47),(140,62)]);f.arrow([(88,94),(140,94),(140,78)]);f.circleop(140,70,'C',8);f.arrow([(148,70),(169,70)]);
for i in range(3):
 for a in range(5):f.cell(169+a*8,59+i*8,7,7,'feature')
 for a in range(2):f.cell(209+a*8,59+i*8,7,7,'geometry')
f.math(120,124,r'[B,C,32,34]\quad (32+2)',8);f.finish()

f=p(14,3,'Shared Offset Head','Mamba Fig. 3; CVPR-Figure Module Detail','Compact projection blocks and circular activation; two signed outputs','Shared Linear 34 to 32, GELU, Linear 32 to 2, Tanh; not actual offsets until scaled by caps.')
f.grid(10,58,3,3,7,7,role='feature');f.arrow([(33,69),(47,69)]);cy=f.projection(47,50,32,38,32,'innovation');f.text(63,cy+2.5,'Linear',7);f.arrow([(79,69),(92,69)]);f.circleop(99,69,'G',7);f.arrow([(106,69),(119,69)]);cy=f.projection(119,53,34,32,18,'innovation');f.text(136,cy+2.5,'Linear',7);f.arrow([(153,69),(166,69)]);f.circleop(173,69,'t',7);f.arrow([(180,69),(195,69)]);f.grid(195,61,2,2,7,7,role='innovation');f.text(99,88,'GELU',7);f.text(173,88,'Tanh',7);f.math(63,108,r'34\to32',7);f.math(136,108,r'32\to2',7);f.math(120,123,r'(u_l,u_r)\in[-1,1]^2',8);f.finish()

f=p(15,3,'Certified Offset Box','HDMixer Fig. 3; original FATG safety-box glyph','True Cartesian allowed displacement domain with actual point and zero center','Local certified example: per-window left/right cap from source-replicated FP64 test; not checkpoint output.')
bl,br=float(G['left_cap'][j]),float(G['right_cap'][j]);dx=float(G['channels'][0]['left'][j]-l[j]);dy=float(G['channels'][0]['right'][j]-r[j]);scale=66/max(bl,br);cx,cy=119,74
f.rect(cx-bl*scale,cy-br*scale,2*bl*scale,2*br*scale,P['geometry']['fill'],line,.65,0,'2.5 1.9');f.arrow([(29,cy),(211,cy)],line,.55);f.arrow([(cx,110),(cx,27)],line,.55);f.math(215,69,'x',8);f.math(126,30,'y',8);f.dot(cx,cy,1.5,line);f.dot(cx+dx*scale,cy-dy*scale,2.4,P['innovation']['emphasis'],line);f.text(119,119,'Synthetic certified example',7);f.math(120,127,r'|x|\leq b_l,\quad |y|\leq b_r',7);f.finish()

f=p(16,3,'Scale Offsets and Update','CVPR-Figure Module Detail; Mamba Fig. 3','Circle operators with explicit cap input and visible reference bypass','Broadcast caps across C; multiply Tanh outputs by cap; add to reference boundaries; recompute all six fields.')
f.grid(14,36,1,4,8,8,role='innovation');f.text(32,31,'Tanh',7);f.arrow([(49,40),(78,40)]);f.circleop(85,40,'×');f.grid(71,73,1,4,8,8,role='geometry');f.text(88,93,'Caps',7);f.arrow([(85,73),(85,47)]);f.arrow([(92,40),(148,40),(148,61)]);f.circleop(148,68,'+',7);f.grid(14,106,1,4,8,8,role='reference');f.text(32,101,'Reference',7);f.arrow([(49,110),(148,110),(148,75)]);f.arrow([(155,68),(181,68)]);f.grid(184,60,2,4,8,8,role='innovation');f.text(201,87,'New edges',7);f.math(154,125,r'l^{\prime}=l+x,\quad r^{\prime}=r+y',8);f.finish()

f=p(17,3,'Channel-Wise Geometry','HDMixer Fig. 3; original FATG before/after','Reference and two channel rows on one time axis; no magnified fake changes','All 32 windows plotted with identical scale; fixed first-left and last-right; synthetic data, not a checkpoint.')
Ls=[l]+[np.array(a['left']) for a in G['channels']];Rs=[r]+[np.array(a['right']) for a in G['channels']];lo,hi=float(l[0]),float(r[-1]); X2=lambda v:52+(float(v)-lo)/(hi-lo)*173
for i,(ll,rr) in enumerate(zip(Ls,Rs)):
 y=41+i*24;f.text(45,y+8,['Ref.','Ch. 1','Ch. 2'][i],7,anchor='end')
 for k in range(32):f.rect(X2(ll[k]),y+(k%3)*4,X2(rr[k])-X2(ll[k]),4,P['reference' if i==0 else 'innovation']['fill'],line,.35)
for x in [52,225]:f.path([(x,32),(x,111)],line,.55,'2.5 1.9');f.dot(x,111,2,line)
f.text(138,119,'Same axis; 32 windows per row',7);f.text(120,127,'Local offsets are small at full-domain scale.',6.5);f.finish()

# Render 3 sheets; every panel is 240 pt at final intended physical size.
for m in (1,2,3):
 es=[e for e in entries if e['module']==m];hh=22+math.ceil(len(es)/2)*146;parts=[f'<rect width="496" height="{hh}" fill="#FFFFFF"/>',f'<text x="8" y="14" font-family="{FONT}" font-size="10" font-weight="bold" fill="{ink}">Module {m} | Reference-derived component studies</text>']
 for i,e in enumerate(es):
  x=4+(i%2)*248;y=22+(i//2)*146;parts.append(f'<g transform="translate({x},{y})">'+e['body']+'</g>')
 svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="496pt" height="{hh}pt" viewBox="0 0 496 {hh}">'+''.join(parts)+'</svg>';ET.fromstring(svg);(ROOT/f'module{m}_atlas.svg').write_text(svg);cairosvg.svg2png(bytestring=svg.encode(),write_to=str(ROOT/f'module{m}_atlas.png'),dpi=216)
for e in entries:e.pop('body')
(ROOT/'index.json').write_text(json.dumps(entries,indent=2,ensure_ascii=False))
print('Generated',len(entries),'individual studies and 3 atlases')
