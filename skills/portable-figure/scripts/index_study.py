"""A compact, original index study: overlap, withheld tokens and phase grids.
The CLI renders one three-panel teaching plate, not a model architecture.
"""
import argparse
import json
from pathlib import Path
from architecture import no_duplicates,check_keys
from draw import require,words,ENTRIES
from plate import Plate,INK,BLUE,TEAL,RUST,MUTED,GRAY
from signal_geometry import windows,fold,unfold,tiles,integer

def ledger(d):
    check_keys(d,'schema title source rights length origin overlap masked phase','study')
    require(d['schema']=='portable-index-study/1','index study schema')
    for f in ('title','source','rights'):words(d[f])
    n=d['length']
    integer(n,6,30,'example length')
    integer(d['origin'],0,1,'display origin')
    a,b,c=[d[k]for k in ('overlap','masked','phase')]
    check_keys(a,'width stride repeat','window')
    check_keys(b,'width stride hidden','masked')
    check_keys(c,'period segments phaseDown','phase')
    left=windows(n,a['width'],a['stride'],a['repeat'])
    right=windows(n,b['width'],b['stride'],masked=b['hidden'])
    require(0<a['stride']<a['width'] and a['repeat']>0,'show overlap and a repeated tail')
    require(b['width']==b['stride'] and b['hidden'],'require a disjoint masked example')
    require(type(c['segments'])is int and c['segments']>1 and c['phaseDown']is True,
            'the provided template is phase-down; columns are segments')
    third=fold(n,c['period'],c['segments'],True)
    require(c['period']>1 and third[-1][-1]is None,'show the padding explicitly')
    assert unfold(third,n,c['period'],c['segments'],True)==list(range(n))
    require(max(len(t)for t in (left,right,third))<=6 and
            max(len(t[0])for t in (left,right,third))<=6,'split larger maps into separate plates')
    return dict(schema='portable-index-map/1',mapOrigin=0,displayOrigin=d['origin'],
                windows=left,beforeMask=right,hiddenRows=b['hidden'],phaseBySegment=third)

def chart(d,mm):
    integer(mm,85,178,'target width')
    require(mm in(85,160,178),'use a tested target')
    g=ledger(d)
    a=Plate(mm,252 if mm==85 else 160,d['title'],d['source'],d['rights'],
            'Synthetic positions only; three separate views. Padding is not an observation.')
    n=d['length'];base=d['origin'];w=a.w;thin=mm==85
    upper=w/(2 if thin else 3)
    a.block('title','caption').label(5,12,'Source indices %d to %d'%(base,n-1+base),8.5,bold=True)
    a.label(w-5,12,'Independent views',7.25,'end',MUTED)
    a.line(5,19,w-5,19,GRAY,.65)
    if thin:a.line(5,142,w-5,142,GRAY,.65)
    for j,(k,heading) in enumerate((('windows','a   Overlap'),('beforeMask','b   Mask'),('phaseBySegment','c   Phase grid'))):
        x=5+upper*j;y=32
        if j==2 and thin:x,y=5,154
        a.block('label'+str(j),'caption').label(x,y,heading,8.2,'start',INK,True)
        q=g[k]
        cols=len(q[0])
        extent=min(upper-12,cols*25)
        tiles(a,q,'p'+str(j),x,y+7,extent,12,g['hiddenRows']if j==1 else[],n,base)
        a.block('caption'+str(j),'caption')
        if j==0:
            a.label(x,y+91,'Stride = %d'%d['overlap']['stride'],7.25,'start',TEAL,True)
            a.label(x,y+103,'Bar = tail copy',7.2,'start',MUTED)
        elif j==1:
            a.label(x,y+91,'M = withheld',7.25,'start',RUST,True)
            a.label(x,y+103,'No shared positions',7.2,'start',MUTED)
        else:
            start=5+upper if thin else x
            v=y+17 if thin else y+91
            if thin:
                a.arrow([[start,v-4],[start,v+22]],BLUE,.75)
                a.label(start+7,v+2,'Phase down',7.3,'start',BLUE,True)
                a.label(start+7,v+17,'Read each column',7.3)
                a.arrow([[start,v+34],[start+84,v+34]],INK,.75)
                a.label(start,v+46,'Segments across',7.3,bold=True)
                a.label(start,v+69,'Slash = padding',7.3,'start',MUTED)
            else:
                a.label(x,v,'Phase down; segments across',7.2,'start',BLUE,True)
                a.label(x,v+12,'Slash = padding',7.2,'start',MUTED)
    return a,g

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('--mm',type=int,choices=(85,160,178),required=True)
    p.add_argument('--entry',choices=ENTRIES,default='generic')
    p.add_argument('--out',type=Path,required=True)
    opt=p.parse_args(argv)
    try:
        d=json.loads(opt.input.read_text(encoding='utf-8'),object_pairs_hook=no_duplicates)
        a,g=chart(d,opt.mm);svg=a.svg(opt.entry)
        opt.out.mkdir(exist_ok=False)
        (opt.out/'figure.svg').write_bytes(svg)
        for filename,doc in (('figure',a.spec),('indices',g)):
            (opt.out/(filename+'.json')).write_text(json.dumps(doc,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
        print('Check the source indices independently, then inspect the actual column proofs.')
    except (ValueError,KeyError,TypeError,OSError)as e:p.error(str(e))

if __name__=='__main__':main()
