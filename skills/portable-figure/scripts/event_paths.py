"""Two sequences with the same irregular event times. No interpolation of missing data."""
import argparse
import json
from pathlib import Path
from architecture import no_duplicates,check_keys
from draw import require,number,words,ENTRIES
from plate import Plate,axis,BLUE,INK,GRAY,MUTED,TEAL,PAPER

def verify(d):
    check_keys(d,'schema title source rights synthetic xLabel yLabel time ticks panels','event')
    require(d['schema']=='portable-event-paths/1','event version')
    for k in ('title','source','rights','xLabel','yLabel'):words(d[k])
    require(type(d['synthetic'])is bool,'state whether this is synthetic')
    t=d['time'];ticks=d['ticks']
    for seq,max_len in ((t,9),(ticks,7)):
        require(type(seq)is list and 3<=len(seq)<=max_len,'too many or too few time/axis ticks')
        for a in seq:number(a)
        require(all(a<b for a,b in zip(seq,seq[1:])),'ticks must be strictly increasing')
    p=d['panels']
    require(type(p)is list and len(p)==2,'exactly two matched panels')
    for s in p:
        check_keys(s,'name path before after','series')
        words(s['name'])
        require(s['path']in ('hold','segment'),'declare hold or straight connector')
        left,right=s['before'],s['after']
        require(all(type(z)is list and len(z)==len(t) for z in (left,right)),
                'one entry per time; no dropping the middle')
        require(left[0]is None and right[-1]is None,'no invented left state at start or right state at end')
        for v in left[1:]+right[:-1]:
            number(v)
            require(ticks[0]<v<ticks[-1],'endpoint clipped or on limiting axis')
        if s['path']=='hold':require(left[1:]==right[:-1],'held interval must remain constant until next event')
    require(p[0]['name']!=p[1]['name'],'distinguish the two series')
    return t,ticks,p

def displayed(x):
    s=str(x)
    require('e'not in s.lower(),'express the time or value in scaled units')
    return s.replace('-','−')

def chart(d,mm):
    require(mm in (85,160,178),'supply one prepared output width')
    t,vals,panels=verify(d)
    thin=mm==85
    a=Plate(mm,290 if thin else 179,d['title'],d['source'],d['rights'],
            'Original paired diagram. Segments connect specified endpoints only. No estimated confidence or unseen intermediate values.')
    W=a.w
    a.block('title','caption').label(5,12,d['title'],9.05,bold=True)
    a.label(W-6,12,'SYNTHETIC'if d['synthetic']else'SOURCE DATA',7.1,'end',MUTED)
    for i,s in enumerate(panels):
        name='row'+str(i)
        x=26 if thin else 26+i*W/2
        y=36+(i*115 if thin else 0)
        end=x+(W if thin else W/2)-36
        h=76
        X=lambda v:axis(v,t[0],t[-1],x,end)
        Y=lambda v:axis(v,vals[0],vals[-1],y+h,y)
        require(all(X(v)-X(u)>=10 for u,v in zip(t,t[1:])),
                'event times too close: keep time exact; enlarge or split the domain')
        require(all(Y(u)-Y(v)>=10 for u,v in zip(vals,vals[1:])),'reduce tick density')
        a.block(name+'Guides','guide').label(5 if thin else x-21,y-8,('ab'[i]+'   '+s['name']),8.1,bold=True)
        a.label(end,y-8,'Hold'if s['path']=='hold'else'Straight connectors',7.1,'end',MUTED)
        for level in vals:
            a.line(x,Y(level),end,Y(level),GRAY,.43)
            a.label(x-4,Y(level)+2.4,displayed(level),7.1,'end',MUTED)
        for u in t:
            if t[0]<u<t[-1]:a.line(X(u),y,X(u),y+h,'#8799A3',.5,(2.6,2.1))
            a.line(X(u),y+h,X(u),y+h+2,MUTED,.5)
            a.label(X(u),y+h+10,displayed(u),7.1,'middle',MUTED)
        a.line(x,y,x,y+h,MUTED,.6).line(x,y+h,end,y+h,MUTED,.6)
        a.block(name,'node')
        c=(BLUE,TEAL)[i]
        left,right=s['before'],s['after']
        for j,(u,v)in enumerate(zip(t,t[1:])):
            a.line(X(u),Y(right[j]),X(v),Y(left[j+1]),c,1.02)
        for j,u in enumerate(t[1:-1],1):
            p,q=Y(left[j]),Y(right[j]);at=X(u)
            require(y+2.6<=min(p,q)<=max(p,q)<=y+h-2.6,'give the markers more axis headroom')
            if p==q:
                a.mark(at,p,3,c,2,True)
                continue
            require(abs(p-q)>=4.6,'before and after are too close; increase physical height or add a detail')
            a.line(at,p,at,q,c,.64)
            a.circle(at,p,1.8,PAPER,c,.8).circle(at,q,1.95,c,PAPER,.32)
    o=a.h-41
    a.block('orientation','caption').label(5,o,'Horizontal: '+d['xLabel'],7.25,bold=True)
    a.label(5,o+12,'Vertical: '+d['yLabel'],7.25,bold=True)
    a.block('legend','legend').circle(7,o+25,1.8,PAPER,INK,.8).label(13,o+27,'Before',7.1)
    a.circle(55,o+25,1.95,INK).label(61,o+27,'After',7.1)
    a.mark(96,o+25,3,INK,2).label(103,o+27,'No jump',7.1)
    a.line(155,o+20,155,o+30,MUTED,.65,(2.6,1.6)).label(161,o+27,'Event time',7.1)
    return a

def field_tip(X,Y,t,y,slope,dt):
    """Endpoint in display coordinates; never treat data slope as an angle."""
    for f in (t,y,slope,dt):number(f)
    require(dt>0,'positive horizontal step')
    u,v=X(t),Y(y)
    return [(u,v),(X(t+dt),Y(y+slope*dt))]

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('--mm',type=int,choices=(85,160,178),required=True)
    p.add_argument('--entry',choices=ENTRIES,default='generic')
    p.add_argument('--out',type=Path,required=True)
    opt=p.parse_args(argv)
    try:
        d=json.loads(opt.input.read_text(encoding='utf-8'),object_pairs_hook=no_duplicates)
        a=chart(d,opt.mm);svg=a.svg(opt.entry)
        opt.out.mkdir(exist_ok=False)
        (opt.out/'figure.svg').write_bytes(svg)
        (opt.out/'figure.json').write_text(json.dumps(a.spec,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
        print('Input checked. Supply independent node/label inventory and proof both renderers before use.')
    except (ValueError,KeyError,TypeError,OSError)as e:p.error(str(e))
if __name__=='__main__':main()
