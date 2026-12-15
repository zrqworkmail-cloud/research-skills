"""Build an original *synthetic* teaching SVG; no inferred real-world mechanism."""
from pathlib import Path
import sys, json, argparse, math
from draw import render, require

INK='#12263B'
BASE='#146855'
TRIAL='#A64A10'
FONT='Arial, Liberation Sans, sans-serif'

def analyze(data,trial=None):
    require(data.get('schema')=='cut-study/1','unknown cut fixture')
    ts=data['times']
    require(4<=len(ts)<=18 and all(type(s) in (float,int) and math.isfinite(s)and abs(s)<1e6 for s in ts),'4..18 finite timestamps')
    require(all(u<v for u,v in zip(ts,ts[1:])),'strictly increasing timestamps')
    xs=[104+535*(s-ts[0])/(ts[-1]-ts[0]) for s in ts]
    require(min(v-u for u,v in zip(xs,xs[1:]))>=19,'points too crowded; split or widen the teaching plate')
    if trial is not None:require(type(trial)is int and 1<=trial<len(ts),'trial is a count of points on the left')
    rows=[]
    require(2<=len(data['channels'])<=4,'two to four rows')
    require(len(set(r['label']for r in data['channels']))==len(data['channels']),'row names must be unique')
    for r in data['channels']:
        ys=r['values'];key=r['label']
        require(isinstance(key,str)and key.isascii() and key.isalnum()and 1<=len(key)<=3,'short alphanumeric labels')
        require(len(ys)==len(ts)and all(type(s)in (float,int)and 0<=s<=1 for s in ys),'normalized synthetic observations only')
        jumps=[abs(y-x)for x,y in zip(ys,ys[1:])]
        require(max(jumps)>0,'no jump to demonstrate')
        k=1+jumps.index(max(jumps)) # earliest maximum, count from 1
        center=lambda i:(xs[i-1]+xs[i])/2
        rows.append(dict(label=key,automatic=k,jump=jumps[k-1],automaticX=center(k),
                         trial=trial,trialX=None if trial is None else center(trial)))
    return xs,rows

def plate(data,trial=None):
    xs,rows=analyze(data,trial)
    white='#FFFFFF'
    def t(x,y,txt,size=22,weight=400,color=INK,anchor='start'):
        return ['t',x,y,txt,size,FONT,weight,color,anchor,'normal']
    def l(pts,color,thickness,dash=None):
        return ['l',pts,'none',color,thickness,dash or []]
    def rect(x,y,w,h,col):
        return ['r',x,y,w,h,0,col,'none',0,[]]
    h=153+114*len(rows)
    parts=[['paper','ink',[rect(0,0,680,h,white)]],
           ['head','caption',[t(20,39,data['title'],30,700),
            t(20,73,'Synthetic example · largest step per row',22,400,'#4F6074')]]]
    for j,row in enumerate(rows):
        y=145+j*114
        pts=[[x,y+44*(.5-v)] for x,v in zip(xs,data['channels'][j]['values'])]
        x=row['automaticX']
        items=[rect(17,y-48,646,96,'#F3F7FA'),t(29,y-5,row['label'],25,700),
               t(29,y+23,'k='+str(row['automatic']),21,400,BASE),
               l(pts,INK,2.65)]
        items.extend(['c',u,v,4.95,white,INK,2.65,[]]for u,v in pts)
        parts.append(['stream'+str(j+1),'node',items])
        parts.append(['auto'+str(j+1),'guide',[l([[x,y-34],[x,y+34]],BASE,3.6,[8,4]),
                      ['p',[[x-6,y-41],[x+6,y-41],[x,y-32]],BASE,'none',0,[]]]])
        if trial is not None:
            # Trial below the row, never over the automatic line even when the x values agree.
            z=row['trialX']
            parts.append(['trial'+str(j+1),'guide',[
                ['p',[[z,y+33],[z+5,y+40],[z,y+47],[z-5,y+40]],white,TRIAL,2,[]]]])
    last=h-21
    key=[l([[24,last-9],[59,last-9]],BASE,3.6,[8,4]),t(69,last,'Automatic cut',21,700,BASE)]
    if trial is None:
        key.append(t(282,last,'k = points before the cut',21))
    else:
        key.extend([['p',[[265,last-16],[271,last-9],[265,last-2],[259,last-9]],white,TRIAL,2,[]],
                    t(285,last,'Trial k='+str(trial)+' · automatic kept',21,700,TRIAL)])
    parts.append(['key','legend',key])
    return dict(schema='portable-figure/1',title=data['title'],mode='original',
        source='Original synthetic teaching fixture. Irregular sample times, normalized values, no learned results.',
        rights='Original component example; no third-party artwork or data.',
        change='One strongest absolute step per channel. Trial is a separate overlay.' if trial else 'One strongest absolute step per channel.',
        view=[680,h],mm=85,groups=parts)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture',type=Path)
    p.add_argument('--trial',type=int)
    p.add_argument('--out',type=Path,required=True,help='Base path; writes .json and .svg')
    a=p.parse_args(argv)
    try:
        require(not a.out.suffix,'supply a distinct extension-free base path')
        require(a.out.with_suffix('.json').resolve()!=a.fixture.resolve(),'preserve the source fixture')
        data=json.loads(a.fixture.read_text(encoding='utf-8'))
        spec=plate(data,a.trial)
        svg=render(spec)
        a.out.with_suffix('.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        a.out.with_suffix('.svg').write_bytes(svg)
        print(json.dumps(analyze(data,a.trial)[1],indent=2))
    except (ValueError,TypeError,IndexError,AttributeError,KeyError,OverflowError,OSError)as e:
        print('Cannot build teaching plate:',e,file=sys.stderr)
        return 2
    return 0
if __name__=='__main__':sys.exit(main())
