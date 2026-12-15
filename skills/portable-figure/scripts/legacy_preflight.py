"""Read-only advisory checklist for legacy *original study* SVG. Never execute it, render it, or alter a file. Not a sanitizer."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse, json, math, re, sys

NS='{http://www.w3.org/2000/svg}'
SHAPES={'rect':'x y width height','circle':'cx cy r','line':'x1 y1 x2 y2','polygon':'points','polyline':'points'}
FIELDS={'svg':'width height viewBox data-kind data-evidence aria-labelledby role','g':'data-node data-from data-to data-role data-edge',
        'title':'','desc':'','text':'x y fill font-size text-anchor font-family font-weight',
        **{op:args+' fill stroke stroke-width stroke-dasharray stroke-linejoin'for op,args in SHAPES.items()}}
def decimal(x):
    if not re.fullmatch(r'-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)',str(x)):return False
    return math.isfinite(float(x))
def checklist(raw):
    if len(raw)>2_000_000:
        raise ValueError('narrow legacy profile: at most 2 MB')
    text=raw.decode('utf-8-sig')
    text=re.sub(r'^\s*<\?xml\s+version=["\x27]1\.0["\x27](?:\s+encoding=["\x27]utf-8["\x27])?\s*\?>','',text,count=1,flags=re.I)
    if '<!' in text or '<?' in text or '\x00' in text:
        raise ValueError('remove XML directives, comments or processing instructions before checking')
    root=ET.fromstring(text)
    found=[];seen=set();marks=0;labels=0
    def flag(issue,where,fix):
        found.append(dict(issue=issue,where=where,fix=fix))
    if root.tag!=NS+'svg':flag('root','svg','Use the SVG namespace')
    if root.get('data-kind')!='inspired':
        flag('kind','svg','Only new original studies use data-kind="inspired"; never relabel a reproduction')
    if root.get('data-evidence')not in ('analytic','synthetic','traceable'):
        flag('evidence','svg','State analytic, synthetic or traceable according to actual evidence')
    shape=root.get('viewBox','').split()
    if len(shape)!=4 or not all(decimal(v)for v in shape) or float(shape[0]) or float(shape[1]) or min(map(float,shape[2:]))<=0:
        flag('view','svg','Use 0 0 W H with positive decimals')
    dims=[]
    for key in ('width','height'):
        z=root.get(key,'')
        if not z.endswith('mm') or not decimal(z[:-2]) or float(z[:-2])<=0:flag('dimension',key,'Use a positive mm value')
        else:dims.append(float(z[:-2]))
    if len(dims)==2 and not any(x['issue']=='view'for x in found) and not math.isclose(dims[0]/dims[1],float(shape[2])/float(shape[3]),rel_tol=1e-5):
        flag('aspect','svg','Use the same physical and viewBox aspect ratio')
    for i,e in enumerate(root.iter()):
        tag=e.tag.removeprefix(NS)
        ident=e.get('id','')
        who=ident or f'{tag}[{i}]'
        if not re.fullmatch('[A-Za-z_][A-Za-z0-9_.-]*',ident) or ident in seen:flag('stable-id',who,'Assign a unique ASCII ID to every element, including title, desc and text')
        seen.add(ident)
        if e.tag!=NS+tag or tag not in FIELDS or (tag=='svg'and e is not root):
            flag('element',who,'Legacy: use native line, polygon, polyline, rect or circle. Cubics belong to the separate portable profile.')
            continue
        for key,value in e.attrib.items():
            if key!='id'and key not in FIELDS[tag].split():flag('attribute',who,key+' is outside this legacy subset')
            if re.search(r'url\s*\(|(?:data|https?|javascript):',value,re.I):flag('resource',who,'No referenced resources or remote attributes')
            if key in ('fill','stroke') and not re.fullmatch('none|#[a-fA-F0-9]{6}',value):
                flag('paint',who,'Write six-digit hex, for example #FFFFFF instead of white or #fff')
            if key=='stroke-width'and(not decimal(value)or float(value)<=0):flag('stroke',who,'Positive stroke required')
        if tag in SHAPES:
            marks+=1
            for key in SHAPES[tag].split():
                s=e.get(key,'')
                if key=='points':
                    z=s.replace(',',' ').split()
                    if len(z)%2 or len(z)<(6 if tag=='polygon'else 4)or not all(map(decimal,z)):flag('points',who,'Use complete x,y pairs')
                elif not decimal(s)or (key in ('width','height','r')and float(s)<=0):flag('geometry',who,'Check '+key)
        if tag=='text':
            labels+=1
            if not (e.text or '').strip() or not e.get('font-family','').strip()or e.get('fill')=='none':flag('label',who,'Supply live text and a font family')
            for k in ('x','y','font-size'):
                if not decimal(e.get(k))or(k=='font-size'and float(e.get(k))<=0):flag('type',who,'Check '+k)
        if tag not in ('svg','g')and len(e):flag('nested',who,'Leaf elements cannot contain nested children')
        if (e.tail or '').strip()or (tag not in ('title','desc','text')and(e.text or '').strip()):flag('stray',who,'Move stray text to a live text element')
    if not marks or not labels:flag('content','svg','Include geometry and live text')
    for tag in ('title','desc'):
        items=root.findall(NS+tag)
        if len(items)!=1 or not (items[0].text or '').strip():flag('metadata',tag,'Use one nonempty direct child')
    if not re.search(r'https://[^\s]+|doi:10\.\d{4,9}/\S+',root.findtext(NS+'desc')or'',re.I):
        flag('source','desc','The narrow old check asks for an existing source pointer. Never invent a URL for original internal work; describe its actual fixture in the portable profile.')
    return dict(status='review'if found else'advisory-clean',findings=found,
                scope='Not a pass. Still run the intended original checker, measured SVG audit and human review. A parser-level stop cannot list later findings.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('svg',type=Path);a=p.parse_args()
    try:
        with a.svg.open('rb')as f:report=checklist(f.read(2_000_001))
        print(json.dumps(report,ensure_ascii=False,indent=2));sys.exit(int(bool(report['findings'])))
    except (OSError,ValueError,ET.ParseError)as e:
        print('Cannot preflight:',e,file=sys.stderr);sys.exit(2)
