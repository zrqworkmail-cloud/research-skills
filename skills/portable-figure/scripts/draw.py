"""Generate a closed, editable SVG from a portable-figure/1 JSON file. Python 3.10+."""
import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ENTRIES = ('generic','astra','gpt','gemini')
SKIN = Path(__file__).resolve().parent.parent
EDGE = ('data','control','residual','axis','leader','undirected')
ROLES = ('node','ink','caption','legend','guide','tiles') + EDGE

def require(ok, why):
    if not ok:
        raise ValueError(why)

def number(x, positive=False):
    require(type(x) in (int,float) and abs(x) < 10**7 and math.isfinite(x), 'finite number required')
    require(not positive or x >= 0.000001, 'positive dimension required')
    return ('%.6f' % (0 if x == 0 else x)).rstrip('0').rstrip('.') or '0'

def name(x):
    require(type(x) is str and re.fullmatch('[A-Za-z][A-Za-z0-9_.-]{0,95}', x), 'invalid id')
    return x

def colour(x):
    require(type(x) is str and re.fullmatch('none|#[0-9a-fA-F]{6}',x),'hex paint or none required')
    return x

def words(x):
    require(type(x) is str and x.strip() and not re.search('[\x00-\x1f\ud800-\udfff\ufffe\uffff]',x),'plain one-line text required')
    return x

def points(p, count=2):
    require(type(p) is list and len(p)>=count, 'too few points')
    return ' '.join(number(x)+','+number(y) for x,y in p)

def shape(group, row, key):
    require(type(row) is list and row,'primitive required')
    op,*v=row
    a={'id':key}
    if op=='t':
        x,y,s,fs,ff,wt,fill,anchor,slant,*turn=v
        if turn:
            require(len(turn)==1 and type(turn[0]) is int and turn[0] in (-90,90,180),'rotation must be 90, -90, or 180')
            a['transform']='rotate('+str(turn[0])+' '+number(x)+' '+number(y)+')'
        require(anchor in ('start','middle','end') and type(wt) is int and wt in range(100,901,100) and slant in ('normal','italic'),'invalid type style')
        require(re.fullmatch(r'[a-zA-Z0-9 ,_-]+',ff),'font list not allowed')
        a.update({'x':number(x),'y':number(y),'font-size':number(fs,True),'font-family':ff,
                  'font-weight':str(wt),'font-style':slant,'text-anchor':anchor,'fill':colour(fill),
                  '{http://www.w3.org/XML/1998/namespace}space':'preserve'})
        require(fill!='none','invisible text')
        ET.SubElement(group,'text',a).text=words(s)
        return
    if op=='r':
        x,y,w,h,r,*paint=v
        number(r)
        require(0<=r<=min(w,h)/2+1e-8,'rectangle corner radius out of range')
        a.update(x=number(x),y=number(y),width=number(w,True),height=number(h,True))
        if r!=0: a['rx']=number(r,True)
        tag='rect'
    elif op=='c':
        x,y,r,*paint=v
        a.update(cx=number(x),cy=number(y),r=number(r,True))
        tag='circle'
    elif op in ('l','p'):
        p,*paint=v
        a['points']=points(p,2 if op=='l' else 3)
        tag='polyline' if op=='l' else 'polygon'
    elif op=='b':
        p,*paint=v
        require(len(p)>=4 and len(p)%3==1,'cubic: start then control/control/end triples')
        a['d']='M '+points(p[:1],1)+' C '+points(p[1:],3)
        tag='path'
    else:
        raise ValueError('unknown primitive')
    fill,stroke,sw,dash=paint
    require(type(dash) is list and (not dash or len(dash)>=2),'dash arrays require at least two entries')
    number(sw)
    require(sw>=0,'negative stroke')
    a['fill']=colour(fill)
    # Only non-text strokes may carry alpha. Preserve SVG 1.1 by splitting it off.
    if isinstance(stroke,str) and re.fullmatch('#[0-9a-fA-F]{8}',stroke):
        alpha=int(stroke[-2:],16)
        require(alpha>0,'invisible stroke')
        a['stroke-opacity']=number(alpha/255)
        stroke=stroke[:7]
    a['stroke']=colour(stroke)
    require(fill!='none' or stroke!='none','empty paint')
    if stroke!='none':
        a['stroke-width']=number(sw,True)
        a['stroke-linejoin']='round'
        if dash:
            require(type(dash) is list and len(dash)>=2,'dash values')
            a['stroke-dasharray']=' '.join(number(x,True) for x in dash)
    ET.SubElement(group,tag,a)

def resolve(entry):
    require(type(entry) is str and entry in ENTRIES,'unknown entry')
    deploy=json.loads((SKIN/'entrypoints'/(entry+'.json')).read_text(encoding='utf-8'))
    require(deploy=={'schema':'portable-entry/1','name':entry,'policy':'portable-figure-policy/1','spec':'portable-figure/1'},
            'entry does not pin the shared contract')
    rules=json.loads((SKIN/'policy.json').read_text(encoding='utf-8'))
    require(rules['schema']==deploy['policy'] and rules['spec']==deploy['spec'] and rules['offline'] is True and rules['providers']==[],
            'unexpected policy or provider configuration')
    return rules

def render(spec, entry='generic'):
    policy=resolve(entry)
    require(spec.get('schema')==policy['spec'],'unknown schema')
    require(set(spec)=={'schema','title','mode','source','rights','change','view','mm','groups'},'missing or extra top-level field')
    require(isinstance(spec['groups'],list) and 1<=len(spec['groups'])<=5000,'group count')
    require(isinstance(spec['view'],list) and len(spec['view'])==2,'view must be [width,height]')
    w,h=spec['view']
    mm=spec['mm']
    require(spec['mode'] in policy['evidence'],'missing evidence mode')
    for i in (w,h,mm): number(i,True)
    root=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','version':'1.1','id':'artboard',
        'width':number(mm,True)+'mm','height':number(mm*h/w,True)+'mm','viewBox':'0 0 '+number(w)+' '+number(h),
        'role':'img','aria-labelledby':'title description','data-kind':spec['mode']})
    ET.SubElement(root,'title',id='title').text=words(spec['title'])
    ET.SubElement(root,'desc',id='description').text=' | '.join(words(spec[k]) for k in ('source','rights','change'))
    semantic=set();links=[];seen=set()
    for block in spec['groups']:
        bid,role,items,*ends=block
        require(name(bid) not in seen and role in ROLES and items,'invalid/duplicate group: '+str(bid))
        seen.add(bid)
        attrs={'id':('arrow-' if role in EDGE else 'group-')+bid,'data-role':role}
        if role in EDGE:
            x,y=ends
            attrs.update({'data-role':'arrow','data-kind':role,'data-source':name(x),'data-target':name(y)})
            links.extend(ends)
        else:
            require(not ends,'extra endpoints on non-edge group')
            if role=='node':semantic.add(bid);attrs['data-node']=bid
        if role=='tiles':
            require(all(q[0]=='r' and len(q)==10 and q[5]==0 and q[6]!='none' and q[7]=='none' for q in items),
                    'tiles require square-cornered, opaque, unstroked rectangles')
            attrs['shape-rendering']='crispEdges'
        g=ET.SubElement(root,'g',attrs)
        for j,row in enumerate(items,1):
            shape(g,row,'item-'+bid+'-'+str(j))
    require(semantic and set(links)<=semantic,'unresolved semantic node')
    require(any(e.tag=='text' for e in root.iter()),'no live text')
    ET.indent(root,space='  ')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)+b'\n'

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec',type=Path)
    parser.add_argument('-o','--out',required=True,type=Path)
    parser.add_argument('--entry',choices=ENTRIES,default='generic')
    args=parser.parse_args(argv)
    try:
        require(args.out.suffix.lower()=='.svg' and args.out.resolve()!=args.spec.resolve(),'use a distinct .svg output')
        raw=render(json.loads(args.spec.read_text(encoding='utf-8')),args.entry)
        args.out.write_bytes(raw)
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OSError,OverflowError) as exc:
        print('Invalid figure:',exc,file=sys.stderr)
        return 2
    return 0

if __name__=='__main__':
    sys.exit(main())
