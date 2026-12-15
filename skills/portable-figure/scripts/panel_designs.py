"""Two fully synthetic design fixtures. No jobs, real logs, external I/O or provider calls."""
from plate import *
from itertools import combinations
from statistics import mean
import hashlib
import random

SOURCE='Deterministic, artificial design example. No reported experiments or reconstructed source arrays.'
OWN='Original synthetic example; no third-party artwork or data.'
TIMING='Wall-clock seconds in a hypothetical setting. No hardware claim.'
H=(96,192,336,720)
BUDGET=(3,7,15,31,63)
METRICS=('RMSE','MAE','MIS 95%')
SERIES=('A','B','C')
COLORS=(BLUE,RUST,TEAL)
DASHES=((),(3.4,1.6),(.9,1.4))

def efficiency_data():
    rows=[]
    for case in range(6):
        for method in range(3):
            j=(case+method)%3
            for level,size in enumerate(BUDGET):
                sec=[6,24,43,63,86][level]+method*3+case*.44
                # This is not a statistical model. Each panel deliberately shows a different trade-off.
                val=(.43+.14*j-.038*case/5)+.245*math.exp(-.87*level)+(.021*math.sin(3*case+j+level))
                mae=.7*val+.01*math.sin(3*case+j+level)
                mis=2.8*val+.07*math.cos(2*level+j)
                rows.append(dict(case=case,method=method,level=level,size=size,sec=round(sec,2),
                                 values=[round(v,4)for v in (val,mae,mis)]))
    return rows

def efficiency(mm=85):
    narrow=mm==85
    require(mm in (85,160,178),'use a supported paper width')
    W=PT*mm
    row_h=56 if narrow else 58
    h=81+row_h*6
    p=Plate(mm,h,'Cost and error across six scenarios',SOURCE,OWN,TIMING)
    rows=efficiency_data()
    p.block('explanation','caption')
    p.label(4,11,'Runtime versus error',10,bold=True).label(W-5,11,'SYNTHETIC',7.5,'end',RUST,True)
    p.label(4,23,'Method',7.5,bold=True)
    for j,m in enumerate(SERIES):
        x=49+j*48
        p.line(x,20.4,x+18,20.4,COLORS[j],1.05,DASHES[j]).label(x+22,23,m,7.6,color=COLORS[j],bold=True)
    p.block('size','legend').label(4,35,'Members',7.5,bold=True)
    for j,b in enumerate(BUDGET):
        x=51+j*35
        p.mark(x,32.2,j,INK,2.25,False,.93).label(x+5,35,b,7.6)
    p.line(4,41,W-4,41,GRAY,.5)
    left=26 if narrow else 36
    gap=20 if narrow else 28
    pw=(W-7-left-gap*2)/3
    hh=46.5 if narrow else 48
    domains=[(.2,1.0,[.2,.6,1.0]),(0,.8,[0,.4,.8]),(.5,3.0,[.5,1.75,3.0])]
    registry=[]
    for k,metric in enumerate(METRICS):
        x=left+k*(pw+gap)
        p.block('metric'+str(k),'caption').label(x+pw/2,52,metric,8.25,'middle',INK,True)
        lo,hi,ticks=domains[k]
        for case in range(6):
            y=57+row_h*case
            tag='case%d-metric%d'%(case,k)
            p.block(tag)
            if k==0:p.label(7,y+hh/2,'S%d'%(case+1),7.4,'middle',MUTED,True,angle=-90)
            for t in ticks:
                yy=axis(t,lo,hi,y+hh,y)
                p.line(x,yy,x+pw,yy,GRAY,.39)
                p.label(x-3,yy+2.3,'%.2f'%t if t==1.75 else '%.1f'%t,7.05,'end',MUTED)
            for sec in (0,50,100):
                xx=axis(sec,0,100,x,x+pw)
                p.line(xx,y+hh,xx,y+hh+1.8,MUTED,.45)
                if case==5:p.label(xx,y+hh+10,sec,7.4,'middle',MUTED)
            p.line(x,y,x,y+hh,MUTED,.5).line(x,y+hh,x+pw,y+hh,MUTED,.5)
            panel=[]
            for j,series in enumerate(SERIES):
                rr=[r for r in rows if r['case']==case and r['method']==j]
                coords=[(axis(r['sec'],0,100,x,x+pw),axis(r['values'][k],lo,hi,y+hh,y)) for r in rr]
                panel.extend(coords)
                p.block(tag+'-method'+series,'ink').path(coords,COLORS[j],.8,DASHES[j])
                for u,(xx,yy)in enumerate(coords):
                    p.mark(xx,yy,u,COLORS[j],1.55 if narrow else 1.98,False,.8)
            registry.append(dict(panel=tag,n=len(panel),minimumGap=round(min(math.dist(a,b)for a,b in combinations(panel,2)),4)))
    p.block('notes','caption').label(W/2,h-14,'Wall time (s)   /   lower error is better',7.7,'middle')
    p.label(W/2,h-4.5,'Lines join budgets within a method, not a Pareto front.',7.25,'middle',MUTED)
    return p,dict(rows=rows,panels=registry,source=SOURCE,units='seconds; errors in synthetic response units',budget=list(BUDGET),metrics=list(METRICS))

def swarm(values,ymap,diameter,maxspan):
    """Stable 1-D de-overlap. Shift only x; fail if the strip cannot fit."""
    require(diameter>0 and maxspan>diameter,'bad swarm limits')
    out={}
    for idx,v in sorted(enumerate(values),key=lambda z:(z[1],z[0])):
        y=ymap(v)
        close=[(x,a)for x,a in out.values()if abs(a-y)<diameter]
        candidates=[0.0]
        for x,a in close:
            u=math.sqrt(max(0,diameter**2-(a-y)**2))+.002
            candidates.extend((x+u,x-u))
        valid=[v for v in candidates if abs(v)+diameter/2<=maxspan and
               all(math.hypot(x-v,a-y)>=diameter-1e-8 for x,a in close)]
        require(valid,'points do not fit; enlarge, facet or show counts')
        out[idx]=(min(valid,key=lambda v:(abs(v),v)),y)
    return [out[i]for i in range(len(out))]

def candidate_data():
    rng=random.Random(2087)
    data=[]
    for j,h in enumerate(H):
        randoms=[.405+j*.023+(.019+.0018*j)*(sum(rng.random() for t in range(12))-6)for _ in range(100)]
        controls=[.439,.431,.463,.450]
        targeted=[.396+.021*j+.013*math.sin(4*j+t*2)+.006*t for t in range(4)]
        data.append(dict(h=h,draws=[round(x,5) for x in randoms],reference=controls[j],choices=[round(x,5)for x in targeted]))
    return data

def candidates(mm=85):
    """A sampling distribution is not a seed-replication distribution."""
    require(mm in (85,160,178),'use a supported paper width')
    narrow=mm==85
    W=mm*PT
    h=369 if narrow else 224
    p=Plate(mm,h,'Path candidates at four forecast horizons',SOURCE,OWN,
            'Synthetic draws, not independent training repetitions. Only horizontal jitter. MSE grows upward.')
    p.block('key','legend').label(4,11,'Path scores by horizon',10,bold=True)
    p.label(W-5,11,'SYNTHETIC',7.5,'end',RUST,True)
    p.circle(7,21,1.3,MUTED).label(13,23.4,'Random path',7.4)
    p.line(73,21,87,21,INK,.8,(2.5,1.5)).label(91,23.4,'Reference',7.4)
    p.label(W-5,23.4,'MSE   /   lower is better',7.3,'end')
    names=['Rule A','Rule B','Rule C','Rule D'];colors=[BLUE,RUST,TEAL,GRAPE]
    for i,label in enumerate(names):
        x=7+i*W/4
        p.mark(x,34,i+1,colors[i],2.2,False,.97).label(x+5,36.5,label,7.65)
    p.line(4,42,W-4,42,GRAY)
    rows=candidate_data()
    cols=2 if narrow else 4
    gap=27
    pw=(W-23-7-(cols-1)*gap)/cols;ph=107
    panels=[]
    for i,g in enumerate(rows):
        row,col=divmod(i,cols);x=23+col*(pw+gap);y=60+row*145
        fy=lambda v:axis(v,.32,.56,y+ph,y)
        p.block('h'+str(g['h']))
        p.label(x+pw/2,y-6,'H = '+str(g['h']),8.4,'middle',INK,True)
        for t in (.32,.38,.44,.50,.56):
            yy=fy(t);p.line(x,yy,x+pw,yy,GRAY,.38).label(x-3,yy+2.5,'%.2f'%t,7.15,'end',MUTED)
        p.line(x,y,x,y+ph,MUTED,.5).line(x,y+ph,x+pw,y+ph,MUTED,.5)
        p.line(x,fy(g['reference']),x+pw,fy(g['reference']),INK,.86,(2.5,1.5))
        p.line(x+.515*pw,y,x+.515*pw,y+ph,GRAY,.5)
        p.label(x+pw*.256,y+ph+10,'100 paths',7.25,'middle',MUTED)
        p.label(x+pw*.77,y+ph+10,'4 rules',7.25,'middle',MUTED)
        coords=swarm(g['draws'],fy,2.34,pw*.24)
        p.block('cloud'+str(g['h']),'ink')
        for dx,yy in coords:p.circle(x+pw*.256+dx,yy,1.035,'#576D7D')
        p.block('rules'+str(g['h']),'ink')
        for k,v in enumerate(g['choices']):p.mark(x+pw*(.61+.108*k),fy(v),k+1,colors[k],2.35,False,1.05)
        panels.append(dict(h=g['h'],n=len(coords),ratings=len(g['choices']),
                           minSpacing=round(min(math.dist(a,b)for a,b in combinations(coords,2)),5),
                           maxShiftY=max(abs(fy(t)-y2)for t,(x2,y2) in zip(g['draws'],coords))))
    p.block('boundary','caption').line(4,h-31,W-4,h-31,GRAY,.55)
    p.label(4,h-19,'One fixed fit per horizon; marks show sampled paths.',7.7)
    p.label(4,h-7,'Horizontal spread prevents overlap. It is not uncertainty.',7.5,color=MUTED)
    return p,dict(rows=rows,panels=panels,source=SOURCE,unit='MSE; illustrative values only',independentFitsPerGroup=1)
