"""Create auditable paper-ready inputs from a planned run ledger; no hidden calls."""
import argparse,sys,hashlib,json,io,csv
from collections import Counter
from pathlib import Path
from draw import render,ENTRIES,require
from evidence import summarize,strict_load
from ledger_views import profile,grid,paired,costs,sheets
from panel_designs import candidates,efficiency
from diagnostics import calibration,ablations,loss,thermal

def dump(x):return (json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
def captions(d,r):
    p=d['protocol']
    flags='; '.join(k+': '+str(v) for k,v in sorted(r['statusCounts'].items()))
    terms='; '.join(m['id']+' ['+m['unit']+', '+m['direction']+']'for m in d['metrics'])
    ci=('Paired, pointwise 95% Student t intervals across independent seed differences, if eligible. No adjustment for multiple comparisons.'
        if d['inference']['mode']=='paired-t95'else'No inferential intervals; descriptive comparison only.')
    ci_zh=('合格的配对差值按种子计算逐行双侧 95% t 区间，未作多重比较校正。' if d['inference']['mode']=='paired-t95'else'仅作描述比较，不作推断区间。')
    prefix=d['origin']['kind'].upper()+' / '+d['dataset']+' / '+p['split']+' / '+p['metricSpace']+' / '+p['reduction']+' / '+terms+' / '+flags
    zh=prefix+'。\n按相同种子配对；先在同一种子内等权平均各预测长度，再跨完整种子块求均值。改善量大于零表示相对首个方法更优。'+ci_zh
    zh+=' 表内 SD 是样本标准差；仅一个值时不填 SD。灰色为不完整，F 失败、M 缺失、N 未跑、X 不适用；部分均值不排名。欠完整的一行、可见舍入冲突均不加粗。'
    en=prefix+'.\nPair by declared seed. Macro averages horizons within a seed, then complete seeds. Positive gains favor the alternative vs the first method. '+ci
    en+=' Table SD is the sample standard deviation (NA with one fit). Gray cells are incomplete: F failed, M missing, N not run, X inapplicable. Partial means are not ranked. No bolding on incomplete rows or display ties with a different score.'
    if d['hardware']:
        h=d['hardware']
        details=' / '.join([h['device'],h['software'],h['precision'],'batch '+str(h['batch']),'warmup '+str(h['warmup']),'repeats '+str(h['repeats']),'H '+str(h['horizon'])])
        en+='\nResource comparisons: '+details+'. Median synchronized forward latency per batch in ms. Rings mark nondominated complete points, not significant differences.'
        zh+='\n资源比较：'+details+'。批级同步前向延迟中位数，单位毫秒；圆环表示可比较且非支配的点，不表示显著性。'
    provenance=d['origin']['citation']+'\n'+d['origin']['rights']+'\n'
    return zh+'\n\n'+en+'\n\n'+provenance

def generate(d,mm,entry='generic',include_gallery=False):
    r=summarize(d)
    out={'summary.json':dump(r),'captions.txt':captions(d,r).encode('utf-8')}
    out.update({k:v.encode('utf-8')for k,v in sheets(d,r).items()})
    excluded={}
    def add(stem,art):
        out[stem+'.json']=dump(art.spec)
        out[stem+'.svg']=render(art.spec,entry)
    for w in mm:
        require(type(w)is int and w in(85,160,178),'use 85, 160, 178 mm')
        for m in d['metrics']:
            for k,fun in (('coverage',grid),('horizons',profile),('gain',paired),('cost',costs)):
                stem=str(w)+'mm/'+m['id']+'-'+k
                if k=='cost'and d['hardware']is None:
                    excluded[stem]='no common hardware ledger';continue
                try:add(stem,fun(d,r,m,w))
                except ValueError as e:excluded[stem]=str(e)
        if include_gallery:
            for label,fn in (('samples',candidates),('efficiency',efficiency)):
                art,ev=fn(w)
                stem=str(w)+'mm/synthetic-'+label
                add(stem,art)
                out[stem+'-ledger.json']=dump(ev)
    out['manifest.json']=dump({'schema':'portable-manifest/1','inputNormalizedSHA256':hashlib.sha256(dump(d)).hexdigest(),
        'outputs':{k:hashlib.sha256(v).hexdigest()for k,v in sorted(out.items())},'omissions':excluded,
        'warning':'Static compilation only. Inspect rejected views, counts, paired assumptions, ink, axes and grayscale separately. Never treat illustrative fixtures as results.'})
    return out,excluded

def diagnostics(d,mm,entry='generic'):
    calibration(d)
    out={}
    for w in mm:
        for label,fn in (('loss',loss),('ablation',ablations),('heatmap',thermal)):
            art=fn(d,w)
            stem=str(w)+'mm/'+label
            out[stem+'.json']=dump(art.spec)
            out[stem+'.svg']=render(art.spec,entry)
    out['manifest.json']=dump({'schema':'portable-manifest/1','inputNormalizedSHA256':hashlib.sha256(dump(d)).hexdigest(),
        'outputs':{k:hashlib.sha256(v).hexdigest()for k,v in sorted(out.items())},'omissions':{},
        'warning':'Static diagnostic illustrations. Validate source meaning, missing records and screen geometry separately.'})
    return out,{}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--entry',choices=ENTRIES,default='generic')
    p.add_argument('--mm',nargs='+',type=int,default=[85,160,178])
    p.add_argument('--gallery',action='store_true',help='add independent synthetic exemplars, never data from the input ledger')
    a=p.parse_args(argv)
    try:
        d=strict_load(a.ledger.read_text(encoding='utf-8'))
        require(type(d)is dict,'expected an object')
        if d.get('schema')=='portable-diagnostics/1':
            require(not a.gallery,'gallery is a separate synthetic run-ledger option')
            out,skips=diagnostics(d,a.mm,a.entry)
        else:out,skips=generate(d,a.mm,a.entry,a.gallery)
        a.out.mkdir(parents=True,exist_ok=False)
        for name,data in out.items():
            path=a.out/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        print('Static output:',len(out),'files; skipped views:',len(skips),'; inspect manifest.json before use.')
        return 1 if skips else 0
    except (ValueError,KeyError,TypeError,IndexError,ArithmeticError,OSError)as e:
        print('No approved output:',e,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
