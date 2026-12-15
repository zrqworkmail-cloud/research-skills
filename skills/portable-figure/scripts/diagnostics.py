"""Unglamorous checks that keep diagnostics, ablations and heatmaps honest."""
import json
from plate import *
from evidence import scalar,posint,keys,metric_value,phrase,token
from ledger_views import plate,nice
from statistics import mean
from itertools import groupby

def consistency(claims):
    """Require agreement or a documented conflict; do not silently choose a label."""
    require(isinstance(claims,dict) and len(claims)>=2,'compare at least two independently transcribed sources')
    for s in claims.values():phrase(s)
    unique=list(dict.fromkeys(claims.values()))
    return {'state':'consistent' if len(unique)==1 else 'source-conflict',
            'value':unique[0]if len(unique)==1 else None,'observations':dict(claims)}

def compare_pair(a,b):
    """Check exact coordinate IDs before comparing an estimate with an independent reference."""
    for z in (a,b):
        require(type(z)is list and z,'paired coordinates needed')
        for p in z:
            keys(p,'key value');token(p['key'])
            if p['value']is not None:scalar(p['value'])
        require(len({p['key']for p in z})==len(z),'duplicate coordinate')
    ref={p['key']:p['value']for p in b}
    require(set(ref)=={p['key']for p in a},'coordinate sets differ; never align by row number')
    out=[]
    for p in a:
        v=p['value'];r=ref[p['key']]
        out.append({'key':p['key'],'observed':v,'reference':r,'signed':v-r if None not in (v,r)else None,
                    'absolute':abs(v-r)if None not in(v,r)else None})
    return out

def checked_bar_domain(lo,hi,vals):
    scalar(lo);scalar(hi)
    require(lo<hi and lo<=0<=hi,'magnitude bars need a visible zero')
    require(vals,'empty bar series')
    for v in vals:
        if v is not None:
            scalar(v);require(lo<=v<=hi,'value clipped')
    return lo,hi

def segments(rows):
    """Never bridge a gap, and never interpolate a missing unit."""
    return [list(g)for usable,g in groupby(rows,key=lambda r:r is not None)if usable]

def calibration(d):
    keys(d,'schema origin epochs losses baseline ablations matrices')
    require(d['schema']=='portable-diagnostics/1','wrong diagnostic schema')
    keys(d['origin'],'kind citation rights')
    for v in d['origin'].values():phrase(v)
    require(d['origin']['kind']in('owner','synthetic','published'),'source kind')
    ep=d['epochs'];require(type(ep)is list and 2<=len(ep)<=40,'epoch sequence')
    for v in ep:posint(v,9999)
    require(ep==list(range(1,len(ep)+1)),'explicit epoch ledger required, mark unavailable epochs null')
    ls=d['losses'];keys(ls,'train validation')
    for row in ls.values():
        require(type(row)is list and len(row)==len(ep),'one loss or null per epoch')
        for v in row:
            if v is not None:metric_value(v,'MSE')
        require(any(v is not None for v in row),'cannot plot an empty history')
    b=d['baseline'];keys(b,'metric direction id unit run')
    require(b['metric']=='MSE'and b['direction']=='min','this example plots decreasing MSE')
    token(b['id']);token(b['run']);phrase(b['unit'])
    a=d['ablations']
    require(type(a)is list and 2<=len(a)<=6,'two to six scored variants')
    names=[]
    for z in a:
        keys(z,'id horizon baseline score')
        token(z['id'],10);posint(z['horizon'],9999);names.append((z['id'],z['horizon']))
        metric_value(z['baseline'],'MSE')
        if z['score']is not None:metric_value(z['score'],'MSE')
    require(len(set(names))==len(a),'duplicate ablation')
    for h,g in groupby(sorted(a,key=lambda r:r['horizon']),key=lambda r:r['horizon']):
        require(len({r['baseline']for r in g})==1,'inconsistent baseline within one horizon')
    z=d['matrices']
    keys(z,'axis rows labels unit mode panels')
    phrase(z['unit']);phrase(z['axis'])
    require(z['mode']in('common','separate'),'declare scale policy')
    for ls in (z['rows'],z['labels']):
        require(type(ls)is list and 2<=len(ls)<=8 and len(set(ls))==len(ls),'ordered unique row and column keys')
        for key in ls:token(key,5)
    require(isinstance(z['panels'],list)and len(z['panels'])==2,'two-panel heatmap')
    scales=[]
    for g in z['panels']:
        keys(g,'name range matrix');token(g['name'],9)
        require(type(g['range'])is list and len(g['range'])==2,'bad scale')
        a,b=g['range'];scalar(a);scalar(b);require(a<b,'invalid scale');scales.append((a,b))
        require(len(g['matrix'])==len(z['rows']),'wrong number of rows')
        for row in g['matrix']:
            require(len(row)==len(z['labels']),'wrong number of columns')
            for v in row:
                if v is not None:scalar(v);require(a<=v<=b,'heatmap outside display domain')
    require(z['mode']!='common'or len(set(scales))==1,'shared colour requires shared limits')
    require(z['panels'][0]['name']!=z['panels'][1]['name'],'duplicate panel')
    require(len(z['unit'])<=16,'short scale units only')
    return True

def start(d,mm,h,title,comment):
    calibration(d)
    require(mm in (85,160,178),'unknown paper width')
    p=Plate(mm,h,title,d['origin']['kind']+' / '+d['origin']['citation'],d['origin']['rights'],comment)
    p.block('heading','caption').label(4,11,title,9.4,bold=True)
    p.label(p.w-5,11,d['origin']['kind'].upper(),7.2,'end',RUST,True)
    p.line(4,17,p.w-5,17,GRAY)
    return p
def loss(d,mm):
    p=start(d,mm,171,'Fitting and validation','One run, lower is better. Gaps are missing. No test curve or checkpoint selection.')
    x0=35;xf=p.w-15;top=44;bottom=132
    e=d['epochs']
    vals=[v for a in d['losses'].values()for v in a if v is not None]
    lo,hi=min(vals),max(vals);pad=max(.15*(hi-lo),.1*hi if hi==lo else 0,1e-5)
    lo,hi,ticks=nice(max(0,lo-pad),hi+pad)
    u=lambda i:axis(i,e[0],e[-1],x0,xf)
    f=lambda v:axis(v,lo,hi,bottom,top)
    p.block('axes','guide')
    for tv,txt in ticks:
        p.line(x0,f(tv),xf,f(tv),GRAY,.4).label(x0-4,f(tv)+2.5,txt,7.1,'end',MUTED)
    for i in sorted(set([e[0],*e[1:-1:max(1,len(e)//5)],e[-1]])):
        p.label(u(i),bottom+10,i,7.2,'middle')
    p.line(x0,top,x0,bottom,MUTED,.48).line(x0,bottom,xf,bottom,MUTED,.48)
    p.label(5,top-12,'MSE ↓',7.6,bold=True)
    for j,key in enumerate(('train','validation')):
        rows=d['losses'][key]
        col=[BLUE,RUST][j];dash=()if not j else(3,1.8)
        x=46+j*68
        p.block(key+'-key','legend').line(x,29.3,x+15,29.3,col,.95,dash)
        p.mark(x+7.5,29.3,j,col,1.7,False,.85).label(x+19,32,key.capitalize(),7.6,color=col)
        marks=[(u(i),f(v))if v is not None else None for i,v in zip(e,rows)]
        p.block(key)
        for seg in segments(marks):
            if len(seg)>1:p.path(seg,col,1.05,dash)
            for x,y in seg:p.mark(x,y,j,col,1.5,False,.82)
    p.block('note','caption').label((x0+xf)/2,154,'Epoch',7.4,'middle')
    p.label(4,166,'Single run. Broken lines indicate missing records.',7.15,color=MUTED)
    return p

def ablations(d,mm):
    p=start(d,mm,86+len(d['ablations'])*22,'Ablation · change in MSE','Baseline minus variant for the same horizon. Descriptive differences only.')
    arr=d['ablations']
    labs=[v['baseline']-v['score']if v['score']is not None else None for v in arr]
    require(any(t is not None for t in labs),'no comparable outcomes')
    u=max(abs(v)for v in labs if v is not None)or 1e-5
    a,b,ticks=nice(-1.07*u,1.07*u)
    checked_bar_domain(a,b,labs)
    x0=88;xf=p.w-13;F=lambda v:axis(v,a,b,x0,xf)
    y0=39;bt=y0+len(arr)*22
    p.block('guide','guide').label(4,31,'Variant',7.2,bold=True).label(57,31,'H',7.2,bold=True)
    p.label(F(0),31,'Improvement →',7.5,'middle',TEAL,True)
    for value,txt in ticks:
        x=F(value);p.line(x,y0,x,bt,INK if abs(value)<1e-11 else GRAY,.68 if abs(value)<1e-11 else .4)
        p.label(x,bt+10,txt,7.2,'middle',MUTED)
    for i,(v,z)in enumerate(zip(labs,arr)):
        y=y0+11+22*i
        p.block('variant'+str(i)).label(4,y+2.4,z['id'],7.4)
        p.label(57,y+2.4,z['horizon'],7.4)
        if v is None:
            p.rect(x0,y-8,xf-x0,16,'#ECF0F3').label(F(0),y+2.45,'NA',7.15,'middle',MUTED)
        elif abs(v)<1e-12:p.circle(F(0),y,1.8,INK)
        else:p.rect(min(F(v),F(0)),y-4,abs(F(v)-F(0)),8,TEAL if v>0 else RUST)
    p.block('note','caption')
    p.label(4,bt+25,'Reference minus variant within H. Gray means NA.',7.3)
    p.label(4,bt+37,'Each row is descriptive, not evidence of mechanism.',7.2,color=MUTED)
    return p

def thermal(d,mm):
    z=d['matrices']
    narrow=mm==85
    ih=14*len(z['rows'])
    gap=63
    h=ih+94 if not narrow else 2*ih+gap+94
    p=start(d,mm,h,'Matrix comparison','Missing values have an NA tag and a slash. Separate scales require within-panel interpretation.')
    left=30;spacing=41
    w=p.w-left-8 if narrow else(p.w-left-8-spacing)/2
    require(w/len(z['labels'])>=19,'facet instead of shrinking labels')
    a,b='#EEF4F8','#183F62'
    for j,g in enumerate(z['panels']):
        x=left if narrow else left+(w+spacing)*j
        y=41+j*(ih+gap)if narrow else 41
        dx=w/len(z['labels'])
        lo,hi=g['range']
        require(angle_safe(lo)!=angle_safe(hi),'indistinguishable scale labels; rescale or increase precision')
        p.block('panel'+str(j)).label(x,y-8,g['name'],8.45,bold=True)
        p.label(x+w,y-8,'Common scale' if z['mode']=='common'else'Local scale',7.4,'end',MUTED)
        for row,label in enumerate(z['rows']):
            yc=y+row*14
            p.label(x-3,yc+9.4,label,7.1,'end')
            for col,val in enumerate(g['matrix'][row]):
                xc=x+col*dx
                if val is None:
                    p.rect(xc,yc,dx-.6,13.4,'#ECF0F3')
                    p.line(xc+1,yc+11,xc+4,yc+2,MUTED,.65).label(xc+dx/2+1,yc+9.2,'NA',7.05,'middle',MUTED)
                else:
                    fill=blend(a,b,(val-lo)/(hi-lo))
                    p.rect(xc,yc,dx-.6,13.4,fill)
                    if dx>=28 and abs(val)<10 and all((v is None or v==round(v,2))for r in g['matrix']for v in r):
                        require(contrast(fill,ink_on(fill))>=4.5,'low contrast cell')
                        p.label(xc+dx/2,yc+9.2,'%.2f'%val,7.05,'middle',ink_on(fill))
        for jx,t in enumerate(z['labels']):
            p.label(x+(jx+.5)*dx,y+ih+9,t,7.15,'middle')
        yk=y+ih+17
        tile_band(p,'ramp'+str(j),x,yk,w,6,[blend(a,b,i/79)for i in range(80)])
        p.block('scale'+str(j),'legend').label(x,yk+16,angle_safe(lo),7.2)
        p.label(x+w,yk+16,angle_safe(hi),7.2,'end')
        p.label(x+w/2,yk+16,z['unit'],7.2,'middle',MUTED)
    p.block('notes','caption')
    p.label(4,h-5,'Same limits in both panels. NA = missing.'if z['mode']=='common'else'Local limits: compare patterns, not absolute shade.',7.15,color=MUTED)
    return p
def angle_safe(x):
    s='%.4g'%x
    require(len(s)<=8,'scale label too long')
    return s
