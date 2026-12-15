"""Validate a balanced, paired run ledger. No data downloads. No inference over samples/epochs."""
from __future__ import annotations
from collections import Counter
from statistics import mean,stdev,median
from functools import lru_cache
import csv,math,json,re,io,hashlib
from draw import require

SPLITS=('train','validation','test')
STATUSES=('ok','failed','missing','not-run','inapplicable')
TERMS={'MSE':'min','MAE':'min','RMSE':'min','Accuracy':'max','F1':'max','R2':'max','MIS':'min'}
MODES=('descriptive','paired-t95')

def strict_load(s):
    def hook(entries):
        d=dict(entries)
        require(len(d)==len(entries),'duplicate JSON key')
        return d
    def invalid(value):
        raise ValueError('non-finite JSON value')
    return json.loads(s,object_pairs_hook=hook,parse_constant=invalid)

def keys(obj,required):
    require(isinstance(obj,dict) and set(obj)==set(required.split()),'expected fields: '+required)

def phrase(s):
    require(type(s)is str and len(s)<=200 and s.strip()==s and s and not any(ord(z)<32 for z in s),'nonempty plain text needed')

def token(s,limit=20):
    require(type(s)is str and len(s)<=limit and re.fullmatch('[A-Za-z][A-Za-z0-9.-]*',s),'use short ASCII IDs; put long labels in the caption')

def scalar(x):
    require(type(x) in (int,float) and abs(x)<1e12 and math.isfinite(x),'finite signed numbers, not bool or formatted text')

def posint(n,limit=10**9):require(type(n)is int and 0<n<=limit,'positive integer required')

def metric_value(v,metric):
    scalar(v)
    if metric in ('MSE','MAE','RMSE','MIS'):require(v>=0,'negative nonnegative metric')
    elif metric in ('Accuracy','F1'):require(0<=v<=1,'fraction, not percent')
    elif metric=='R2':require(v<=1,'R2 cannot exceed 1')
    return float(v)

def validate(d):
    keys(d,'schema origin dataset protocol horizons seeds methods metrics inference scores hardware costs')
    require(d['schema']=='portable-runs/1','unknown run schema')
    keys(d['origin'],'kind citation rights')
    o=d['origin']
    require(o['kind']in('synthetic','owner','published'),'unknown provenance')
    phrase(o['citation']);phrase(o['rights'])
    token(d['dataset'],15)
    p=d['protocol']
    keys(p,'id split history timeUnit targets transform fitSpace metricSpace reduction selection seedMeaning splitKey')
    for k,v in p.items():
        if k!='history':phrase(v)
    token(p['id']);posint(p['history'])
    require(p['split'] in SPLITS and p['selection'] in ('fixed','validation'),'do not select on test or mix splits')
    require(p['metricSpace'] in ('native','normalized','standardized'),'score scale required')
    require(p['fitSpace'] in ('train','past-only','not-fitted'),'fit transformations on allowed history only')
    require(p['reduction'] in ('micro-elements','macro-windows','macro-channels'),'declare reduction')
    require(p['seedMeaning']=='one-independent-fit','this ledger covers one independent fit per seed, not overlapping windows or repeated decoding')
    h,s,M,K=d['horizons'],d['seeds'],d['methods'],d['metrics']
    require(all(type(x)is list for x in (h,s,M,K)),'planned arrays required')
    require(1<=len(h)<=12 and 1<=len(s)<=500 and 2<=len(M)<=12 and 1<=len(K)<=6,'use separate plates for larger plans')
    for z in h:posint(z,99999)
    for z in s:require(type(z)is int and 0<=z<2**63,'seed must be a nonnegative integer')
    require(sorted(set(h))==h and len(set(s))==len(s),'strict horizon order and unique seeds required')
    for x in M:
        keys(x,'id role config')
        token(x['id'],10);phrase(x['config'])
        require(x['role'] in ('reference','candidate','ablation'),'unknown method role')
    methods=[x['id']for x in M]
    require(len(set(methods))==len(M) and M[0]['role']=='reference' and all(x['role']!='reference'for x in M[1:]),'unique method IDs, first and sole reference')
    for x in K:
        keys(x,'id direction unit decimals')
        token(x['id'],10);phrase(x['unit'])
        require(x['direction']in('min','max') and TERMS.get(x['id'],x['direction'])==x['direction'],'metric direction mismatch')
        if x['id']in('Accuracy','F1'):require(x['unit']=='fraction','accuracy and F1 must be expressed as fractions')
        require(type(x['decimals'])is int and 0<=x['decimals']<=6,'set display precision 0..6')
    metrics=[x['id']for x in K]
    require(len(set(metrics))==len(metrics),'duplicate metric')
    q=d['inference']
    keys(q,'mode pairing normalDifferences')
    require(q['mode']in MODES and type(q['normalDifferences'])is bool,'choose explicit inference mode')
    phrase(q['pairing'])
    require(q['mode']!='paired-t95'or (q['normalDifferences'] and len(s)>=2),'paired t intervals require justified approximately normal independent differences')
    require(type(d['scores'])is list and len(d['scores'])==len(h)*len(s)*len(M),'require one explicit row per planned method, horizon and seed, including failures')
    records={}; fitted=set()
    for r in d['scores']:
        keys(r,'method horizon seed protocol run status values reason')
        token(r['run'],64);token(r['method'],10)
        require(type(r['horizon'])is int and type(r['seed'])is int,'integer keys only')
        tag=(r['method'],r['horizon'],r['seed'])
        require(tag not in records and r['run'] not in fitted,'duplicate objective cell or reused fit identifier')
        require(r['method']in methods and r['horizon']in h and r['seed']in s and r['protocol']==p['id'],'off-plan result or protocol mismatch')
        fitted.add(r['run'])
        require(r['status']in STATUSES,'unknown outcome state')
        vals=r['values'];require(type(vals)is dict and set(vals)==set(metrics),'missing or undeclared metric: no selective suppression')
        if r['status']=='ok':
            require(r['reason'] is None,'completed run cannot include a failure reason')
            for m,v in vals.items():metric_value(v,m)
            if 'MAE'in vals and 'RMSE'in vals:require(vals['RMSE']+1e-12>=vals['MAE'],'inconsistent scores for same support')
        else:
            phrase(r['reason'])
            require(all(v is None for v in vals.values()),'missing outcomes require explicit null, not a number')
        records[tag]=r
    hw=d['hardware'];costs=d['costs']
    if hw is None:
        require(costs==[],'no time or memory comparison without a common benchmark protocol')
    else:
        keys(hw,'id device software batch precision warmup repeats timing sync horizon')
        token(hw['id'])
        for k in ('device','software','precision'):phrase(hw[k])
        for k in ('batch','warmup','repeats'):posint(hw[k])
        require(hw['timing']=='forward-ms-per-batch' and hw['sync'] is True and hw['repeats']>=3,'fixed synchronized forward timing in ms, at least three repeats')
        require(type(hw['horizon'])is int and hw['horizon']in h,'benchmark a specified horizon')
        require(type(costs)is list and len(costs)==len(M),'one cost record per method')
        names=set()
        for item in costs:
            keys(item,'method hardware params peakMiB elapsedMs')
            require(item['hardware']==hw['id'] and item['method']in methods and item['method']not in names,'mixed benchmark or duplicate method')
            names.add(item['method'])
            posint(item['params'],10**15);scalar(item['peakMiB']);require(item['peakMiB']>0,'peak memory in MiB')
            require(type(item['elapsedMs'])is list and len(item['elapsedMs'])==hw['repeats'],'do not drop slow times or fabricate repeats')
            for t in item['elapsedMs']:
                scalar(t);require(t>0,'nonpositive latency')
    return records

def _cf(a,b,x):
    """Continued fraction for the incomplete beta; positive shape parameters only."""
    tiny=1e-260
    def nn(v):return v if abs(v)>tiny else tiny
    d=1/nn(1-(a+b)*x/(a+1));c=1.;r=d
    for j in range(1,361):
        for q in (j*(b-j)*x/((a-1+2*j)*(a+2*j)),
                  -(a+j)*(a+b+j)*x/((a+2*j)*(a+1+2*j))):
            d=1/nn(1+q*d);c=nn(1+q/c);r*=d*c
        if abs(d*c-1)<2e-14:return r
    raise ArithmeticError('beta convergence; do not print an interval')

def _ib(a,b,x):
    if x<=0:return 0.
    if x>=1:return 1.
    f=math.exp(math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b)+a*math.log(x)+b*math.log1p(-x))
    return f*_cf(a,b,x)/a if x<(a+1)/(a+b+2) else 1-f*_cf(b,a,1-x)/b

@lru_cache(maxsize=512)
def t95(df):
    posint(df,499)
    lo,hi=0.,16.
    for _ in range(65):
        t=(lo+hi)/2
        if _ib(df/2,.5,df/(df+t*t))>.05:lo=t
        else:hi=t
    return (lo+hi)/2

def describe(values,planned,ci=False):
    n=len(values)
    r={'n':n,'planned':planned,'complete':n==planned,'mean':mean(values)if n else None,
       'sd':stdev(values)if n>1 else None,'interval':None,'reason':None}
    if n!=planned:r['reason']='incomplete'
    elif n<2:r['reason']='single-fit'
    elif not ci:r['reason']='descriptive'
    elif r['sd']==0:r['reason']='constant-differences'
    else:
        width=t95(n-1)*r['sd']/math.sqrt(n)
        r['interval']=[r['mean']-width,r['mean']+width]
    return r

def pareto(points,direction):
    """Rows are (id, lower-is-better cost, score). Ties are co-efficient."""
    require(direction in ('min','max'),'direction')
    labels=set()
    for name,cost,score in points:
        scalar(cost);scalar(score);require(name not in labels and cost>=0,'unique labels; nonnegative cost')
        labels.add(name)
    sign=1 if direction=='min'else -1
    return [n for n,x,y in points if not any(c<=x and sign*s<=sign*y and (c<x or sign*s<sign*y)for k,c,s in points)]

def summarize(plan):
    rec=validate(plan)
    seeds=plan['seeds'];horizons=plan['horizons'];methods=[m['id']for m in plan['methods']]
    ref=methods[0]
    result={'schema':'portable-summary/1','reference':ref,'statusCounts':dict(Counter(r['status']for r in rec.values())),'metrics':{},'cost':{}}
    for k in plan['metrics']:
        metric=k['id'];sign=1 if k['direction']=='max'else -1
        rows=result['metrics'][metric]={}
        for h in [*horizons,'macro']:
            hs=horizons if h=='macro'else [h]
            # Unit of replication = a seed block. Drop that block from the macro if any horizon is missing.
            byseed={}
            for m in methods:
                group=byseed[m]={}
                for s in seeds:
                    v=[rec[m,i,s]['values'][metric]for i in hs]
                    if None not in v:group[s]=mean(v)
            r=rows[str(h)]={'scores':{},'paired':{},'rank1':[]}
            for m in methods:
                score=r['scores'][m]=describe(list(byseed[m].values()),len(seeds))
                if m==ref:continue
                keys_=[s for s in seeds if s in byseed[m]and s in byseed[ref]]
                diffs=[sign*(byseed[m][s]-byseed[ref][s])for s in keys_]
                z=r['paired'][m]=describe(diffs,len(seeds),plan['inference']['mode']=='paired-t95')
                z['seeds']=keys_;z['improvements']=diffs
            complete=[m for m in methods if r['scores'][m]['complete']]
            if len(complete)==len(methods):
                best=max(sign*r['scores'][m]['mean']for m in methods)
                r['rank1']=[m for m in complete if sign*r['scores'][m]['mean']==best]
            r['tiesAtPrint']=[]
            if r['rank1']:
                first=r['scores'][r['rank1'][0]]['mean'];fmt=lambda x:format(x,'.%df'%k['decimals'])
                r['tiesAtPrint']=[m for m in complete if m not in r['rank1'] and fmt(r['scores'][m]['mean'])==fmt(first)]
        if plan['hardware']:
            h=str(plan['hardware']['horizon']);pts=[]
            for c in plan['costs']:
                m=c['method'];score=rows[h]['scores'][m]
                if score['complete']:pts.append((m,median(c['elapsedMs']),score['mean']))
            result['cost'][metric]={'horizon':int(h),'eligible':pts,'front':pareto(pts,k['direction'])}
    return result
