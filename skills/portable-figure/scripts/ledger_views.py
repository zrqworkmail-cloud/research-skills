"""Experiment plates and publication table exports from an already validated portfolio."""
from plate import *
from statistics import mean,median
from evidence import summarize,validate,token
from collections import Counter
import math,csv,io,json

INK2='#425461'
COL=(BLUE,RUST,TEAL,GRAPE)
PAT=((),(4,2),(.85,1.25),(4,1.5,.8,1.5))
STCODE={'failed':'F','missing':'M','not-run':'N','inapplicable':'X'}
def trend_domain(vs,padding=.22):
    require(vs,'no complete scores for this panel')
    lo,hi=min(vs),max(vs);span=hi-lo or max(1e-4,.2*abs(hi))
    a=lo-span*padding;b=hi+span*padding
    return a,b
def plain(value,d):
    return format(value,'.%df'%d)if value is not None else 'NA'
def nice(lo,hi):
    require(hi>lo,'constant axis requires declared padding')
    p=10**math.floor(math.log10((hi-lo)/4))
    step=next(k*p for k in (1,1.25,2,2.5,4,5,10)if k*p>=(hi-lo)/4-1e-14)
    a=math.floor(lo/step+1e-10)*step;b=math.ceil(hi/step-1e-10)*step
    x=[a+j*step for j in range(round((b-a)/step)+1)]
    label=[angle(z if abs(z)>step*1e-7 else 0.)for z in x]
    require(len(set(label))==len(x) and max(map(len,label))<=7,'tick precision ambiguous; rescale units')
    return a,b,list(zip(x,label))
def angle(v):
    if not v:return '0'
    return ('%.3g'%v).replace('-','−')
def visible(a,b):
    ticks=[a,(a+b)/2,b]
    labels=[angle(x) for x in ticks]
    require(len(set(labels))==3 and max(map(len,labels))<=7,'tick precision ambiguous; rescale or increase precision')
    return list(zip(ticks,labels))
def measure_label(m):return m['id']+(' ↓'if m['direction']=='min'else' ↑')
def case_id(d):
    return d['dataset']+'  /  '+d['protocol']['split']+'  /  '+d['protocol']['metricSpace']
def title(p,d,t):
    p.block('title','caption').label(4,10.5,t,9.2,bold=True)
    p.label(p.w-4,10.5,d['origin']['kind'].upper(),7.1,'end',RUST,True)
    p.label(4,22,case_id(d),7.3,color=MUTED)
    p.line(4,27,p.w-4,27,GRAY,.5)
def plate(d,w,h,m,t,s):
    o=d['origin']
    require(w in (85,160,178),'unknown paper width')
    require(2<=len(d['methods'])<=4 and 2<=len(d['horizons'])<=4,'use an explicitly reviewed manual facet plan outside 2–4 methods and 2–4 horizons')
    return Plate(w,h,t+' / '+m['id'],o['kind']+': '+o['citation'],o['rights'],s+' | '+m['unit']+' | '+d['protocol']['reduction'])
def ids(d):return [x['id']for x in d['methods']]
def heads(d):return [str(h)for h in d['horizons']]+['macro']

def legend(p,d,y):
    for i,m in enumerate(ids(d)):
        x=6+i*(p.w-6)/len(ids(d))
        p.line(x,y,x+12,y,COL[i],.88,PAT[i])
        p.mark(x+6,y,i,COL[i],1.95,False,.8)
        p.label(x+16,y+2.5,m,7.3,color=COL[i],bold=True)

def profile(d,r,m,mm):
    p=plate(d,mm,265,m,'Horizon comparison','Means of complete sets; no interpolation through incomplete runs.')
    title(p,d,'Mean '+measure_label(m)+' by horizon')
    p.block('methods','legend');legend(p,d,36)
    data=r['metrics'][m['id']]
    h=d['horizons'];M=ids(d)
    lo,hi=trend_domain([g['mean']for z in map(str,h)for g in data[z]['scores'].values()if g['complete']],.10)
    if m['id'] in ('MSE','MAE','RMSE','MIS','F1','Accuracy'):lo=max(0,lo)
    if m['id'] in ('F1','Accuracy','R2'):hi=min(1,hi)
    lo,hi,y_ticks=nice(lo,hi)
    x0=35;xf=p.w-15;t=49;b=223
    ax=lambda i:axis(i,h[0],h[-1],x0,xf)
    ay=lambda v:axis(v,lo,hi,b,t)
    require(all(ax(j)-ax(i)>5+4*max(len(str(i)),len(str(j))) for i,j in zip(h,h[1:])),'crowded horizons; use more room, facet or table')
    p.block('axes','guide')
    for v,txt in y_ticks:
        y=ay(v);p.line(x0,y,xf,y,GRAY,.45).label(x0-4,y+2.5,txt,7.4,'end',INK2)
    p.line(x0,t,x0,b,INK2,.55).line(x0,b,xf,b,INK2,.55)
    # Reserve a full nominal line below the lowest y tick, including descenders.
    for i in h:p.label(ax(i),b+13,i,7.6,'middle')
    locations=[]
    for index,method in enumerate(M):
        prev=None
        p.block('curve'+str(index))
        for horizon in h:
            s=data[str(horizon)]['scores'][method]
            if not s['complete']:
                prev=None
                continue
            q=ax(horizon),ay(s['mean'])
            if prev:p.line(*prev,*q,COL[index],1.05,PAT[index])
            prev=q
            locations.append((q,index,horizon))
    for i,(q,_,_) in enumerate(locations):
        require(all(math.dist(q,v[0])>4.42 for v in locations[:i]),'coincident scores; use the visibility table or facets, not jitter')
    p.block('markers','ink')
    for q,index,horizon in locations:p.mark(*q,index,COL[index],1.77,False,.76)
    p.block('notes','caption').label((x0+xf)/2,247,'Forecast horizon (steps)',7.5,'middle')
    p.label(4,259,'Gaps: incomplete sets. Check counts in the table.',7.2,color=MUTED)
    return p

def paired(d,r,m,mm):
    names=ids(d)[1:];hs=heads(d);n=len(names)*len(hs)
    dat=r['metrics'][m['id']]
    L=[(t,i+1,method,dat[t]['paired'][method])for t in hs for i,method in enumerate(names)]
    allvalues=[abs(v)for *_,z in L for v in z['improvements']+(z['interval']or[])]
    require(allvalues,'no pairs: use status table')
    lim=max(allvalues)or 1e-4
    lim=math.ceil(1.13*lim/(10**(math.floor(math.log10(lim))-1)))*(10**(math.floor(math.log10(lim))-1))
    p=plate(d,mm,109+16*n,m,'Paired improvement','Positive favors candidate. Seed differences; intervals only for complete, eligible groups.')
    title(p,d,'Paired '+m['id']+' gain vs '+ids(d)[0])
    x0=82;xf=p.w-34;f=lambda v:axis(v,-lim,lim,x0,xf)
    p.block('axes','guide').label(5,39,'H',7.3,bold=True).label(35,39,'Method',7.3,bold=True)
    p.label(p.w-5,39,'Pairs',7.3,'end',bold=True)
    mid=(x0+xf)/2
    p.label(mid,39,'Better →',7.4,'middle',TEAL,True)
    b=46+16*n
    for x,txt in visible(-lim,lim):
        a=f(x);p.line(a,45,a,b,INK if x==0 else GRAY,.7 if x==0 else .35)
        p.label(a,b+10,txt,7.25,'middle',INK2)
    for j,(t,index,method,z) in enumerate(L):
        y=54+16*j
        p.block('pair'+str(j))
        if index==1:
            p.line(4,y-8,p.w-4,y-8,GRAY,.41)
            p.label(5,y+2.5,t,7.35,bold=True)
        p.label(35,y+2.5,method,7.4,color=COL[index])
        p.label(p.w-5,y+2.5,str(z['n'])+'/'+str(z['planned']),7.25,'end',INK2)
        if not z['n']:
            p.rect(mid-8,y-5,16,10,'#F1F3F4').label(mid,y+2.5,'NA',7.1,'middle',MUTED)
            continue
        if z['interval']:
            l,u=map(f,z['interval'])
            p.line(l,y,u,y,COL[index],.9).line(l,y-2.5,l,y+2.5,COL[index],.7).line(u,y-2.5,u,y+2.5,COL[index],.7)
        for k,v in enumerate(z['improvements'][:12]):
            if z['n']<=12:p.circle(f(v),y+(-4 if k%2==0 else 4),.92,MUTED)
        p.mark(f(z['mean']),y,index,COL[index],2.15,z['complete'],.82)
    p.block('notes','caption')
    p.label(4,b+24,('Whiskers: paired 95% t CI, per row.'if d['inference']['mode']=='paired-t95'else'Descriptive only. No confidence intervals.'),7.25)
    p.label(4,b+35,'Hollow: incomplete. Tiny dots: seeds (if n ≤ 12).',7.25,color=MUTED)
    p.label(4,b+46,'Macro: average horizons within each seed first.',7.25,color=MUTED)
    p.label(4,b+57,'No interval for missing, single or constant pairs.',7.25,color=MUTED)
    return p

def statuses(d,h,m):
    hs=d['horizons']if h=='macro'else[int(h)]
    return ''.join(sorted(set(STCODE[r['status']]for r in d['scores']if r['method']==m and r['horizon']in hs and r['status']!='ok')))
def shown(z,dec,code=''):
    if z['n']==0:return 'NA '+code
    return plain(z['mean'],dec)+(' '+code if code else '')
def grid(d,r,m,mm):
    M=ids(d);hh=heads(d);data=r['metrics'][m['id']];dec=m['decimals']
    top=47;row=29;bt=top+len(hh)*row
    p=plate(d,mm,bt+58,m,'Run coverage','Gray means incomplete, not zero. Scores use available observations and n, not imputation.')
    title(p,d,measure_label(m)+' and fit coverage')
    x0=31;x1=p.w-4;cw=(x1-x0)/len(M)
    p.block('header','caption').label(4,40,'H',7.4,bold=True)
    for j,method in enumerate(M):p.label(x0+(j+.5)*cw,40,method,7.65,'middle',INK,bold=True)
    for i,t in enumerate(hh):
        y=top+i*row
        g=data[t]
        p.block('row'+str(i)).line(4,y,x1,y,INK if i in(0,len(hh)-1)else GRAY,.55)
        p.label(4,y+16,t,7.4,color=INK,bold=True)
        for j,method in enumerate(M):
            z=g['scores'][method];x=x0+(j+.5)*cw
            if not z['complete']:p.rect(x-cw/2+.5,y+.8,cw-1,row-1.6,'#EBEFF2')
            good=method in g['rank1']and not g['tiesAtPrint']
            val=shown(z,dec,statuses(d,t,method))
            require(len(val)*4.8<=cw-2,'cell text too long; facet the table or increase width')
            p.label(x,y+11,val,7.55,'middle',TEAL if good else INK,good,MONO)
            p.label(x,y+22,str(z['n'])+'/'+str(z['planned']),7.05,'middle',MUTED)
    p.block('foot','caption').line(4,bt,x1,bt,INK,.6)
    for j,t in enumerate(('Top: mean if available. Below: completed / planned.',
                           'Gray: partial or unavailable. No ranking in that row.',
                           'F failed   M missing   N not run   X inapplicable',
                           'Bold: best when unambiguous at printed precision.')):
        p.label(4,bt+12+j*12,t,7.15,color=MUTED)
    return p

def costs(d,r,m,mm):
    rr=r['cost'][m['id']];pts=rr['eligible'];names=ids(d)
    require(pts,'no eligible measurements for the resource panel')
    p=plate(d,mm,202,m,'Measured trade-off','Forward time median per batch. Only eligible, complete model scores. No interpolated front.')
    title(p,d,m['id']+' vs latency, H = '+str(rr['horizon']))
    p.block('method-key','legend')
    for i,n in enumerate(names):
        x=7+i*(p.w-8)/len(names);p.mark(x,36,i,COL[i],2,False,.85).label(x+5,38.5,n,7.35,color=COL[i])
    u=max(q[1]for q in pts)*1.12
    a,b=trend_domain([q[2]for q in pts])
    if m['id']in('MSE','MAE','RMSE','MIS','Accuracy','F1'):a=max(a,0)
    if m['id']in('Accuracy','F1','R2'):b=min(b,1)
    a,b,yticks=nice(a,b);_,u,xticks=nice(0.,u)
    x0=35;xf=p.w-19;top=48;bottom=143
    fx=lambda c:axis(c,0,u,x0,xf)
    fy=lambda v:axis(v,a,b,bottom,top)
    p.block('scale','guide')
    for t,txt in yticks:
        y=fy(t);p.line(x0,y,xf,y,GRAY,.4).label(x0-4,y+2.5,txt,7.3,'end',MUTED)
    for t,txt in xticks:p.label(fx(t),bottom+10,txt,7.3,'middle',MUTED)
    p.line(x0,top,x0,bottom,INK2,.55).line(x0,bottom,xf,bottom,INK2,.55)
    positions=[]
    for method,x,y in pts:
        j=names.index(method);X=fx(x);Y=fy(y)
        require(all(math.hypot(X-c,Y-v)>12.5 for c,v in positions),'coincident resource marks; use a table or split facets')
        positions.append((X,Y))
        p.block('method'+str(j)).mark(X,Y,j,COL[j],2.7,False,1.0)
        if method in rr['front']:p.circle(X,Y,5.6,'none',INK,.6)
    p.block('note','caption').label((x0+xf)/2,165,'Median forward latency (ms / batch)',7.4,'middle')
    p.label(4,179,'Ring: nondominated among complete points only.',7.25)
    p.label(4,190,measure_label(m)+'    /    latency ↓    /    n = '+str(len(pts))+' eligible methods',7.2,color=MUTED)
    return p

def sheets(d,r):
    out={}
    rows=[['dataset','split','protocol','scale','metric','unit','direction','horizon','method','mean','sample_sd','n','planned','status','valid_full_ranking','at_print_tie','paired_gain','n_pairs','ci95_lo','ci95_hi','ci_note']]
    for m in d['metrics']:
        name=m['id'];dec=m['decimals'];score=r['metrics'][name]
        # Panels in long form keep actual type size independent of how many horizons were measured.
        title=name+(' (lower)' if m['direction']=='min' else ' (higher)')
        tex=[r'% Requires booktabs. One observation is a fitted seed, not a timestamp.',
             r'\begingroup',r'\fontsize{8}{10}\selectfont',r'\setlength{\tabcolsep}{3pt}',
             r'\begin{tabular}{llrrr}',r'\toprule',
             r'\multicolumn{5}{l}{'+d['dataset']+': '+title+' / '+d['protocol']['split']+' / '+d['origin']['kind']+r'} \\',
             r'H & Method & Mean & Sample SD & Fits \\',r'\midrule']
        for h in heads(d):
            s=score[h]
            if h=='macro':tex.append(r'\midrule')
            for j,method in enumerate(ids(d)):
                z=s['scores'][method];u=s['paired'].get(method,{})
                why=statuses(d,h,method)
                c=u.get('interval')or [None,None]
                row=[d['dataset'],d['protocol']['split'],d['protocol']['id'],d['protocol']['metricSpace'],name,m['unit'],m['direction'],h,method,z['mean'],z['sd'],z['n'],z['planned'],why or 'ok',bool(s['rank1']),bool(s['tiesAtPrint']),u.get('mean'),u.get('n'),c[0],c[1],u.get('reason')or('reference' if not u else 'paired-t95')]
                rows.append(row)
                val=shown(z,dec,why)
                if method in s['rank1']and not s['tiesAtPrint']:val=r'\textbf{'+val+'}'
                tex.append(' & '.join([h if not j else '',method,val,plain(z['sd'],dec),str(z['n'])+'/'+str(z['planned'])])+r' \\')
        tex.extend([r'\bottomrule',r'\end{tabular}',r'\endgroup',
              '% NA: not available. F failed, M missing, N not run, X inapplicable.',
              '% Macro: within-seed mean across all horizons, then across complete seeds.',
              '% A complete, unambiguous winning mean is bold; no significance claim.'])
        out[name+'.tex']='\n'.join(tex)+'\n'
    b=io.StringIO(newline='')
    for row in rows:
        # Only metric units are free text in the CSV. Prevent ambiguous spreadsheet evaluation.
        require(not any(type(z)is str and z.lstrip().startswith(('=','+','-','@'))for z in row),'use a plain metric unit without a leading operator')
        csv.writer(b,lineterminator='\n').writerow(row)
    out['summary.csv']=b.getvalue()
    return out
