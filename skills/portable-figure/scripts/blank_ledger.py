"""Build a complete synthetic design fixture and a human planning scaffold."""
from pathlib import Path
import json
def toy():
    plan={'schema':'portable-runs/1',
    'origin':{'kind':'synthetic','citation':'Deterministic drawing exercise. No actual experiments or hidden measurements.','rights':'Original illustrative records. No third-party paper, artwork or target results.'},
    'dataset':'ToySeries','protocol':{'id':'fixedA','split':'test','splitKey':'fixed contiguous forecast blocks in a fictitious series',
      'history':120,'timeUnit':'step','targets':'all outputs','transform':'z-score on training only; inverse at scoring',
      'fitSpace':'train','metricSpace':'native','reduction':'micro-elements','selection':'validation','seedMeaning':'one-independent-fit'},
    'horizons':[96,192,336,720],'seeds':[13,23,37,43,53],
    'methods':[{'id':'Base','role':'reference','config':'Design A, fixed budget'},{'id':'Joint','role':'candidate','config':'Design B, fixed budget'},{'id':'NoMix','role':'ablation','config':'Design B with mixing removed'}],
    'metrics':[{'id':'MSE','direction':'min','unit':'quantity squared','decimals':3},{'id':'MAE','direction':'min','unit':'quantity','decimals':3}],
    'inference':{'mode':'paired-t95','pairing':'Synthetic aligned blocks by seed id; illustrative paired t intervals, not evidence.','normalDifferences':True},
    'scores':[],'hardware':{'id':'ToyBench','device':'fictional CPU','software':'fictional engine','batch':8,'precision':'float32',
                            'warmup':20,'repeats':7,'timing':'forward-ms-per-batch','sync':True,'horizon':720},'costs':[]}
    for j,m in enumerate(plan['methods']):
        for k,h in enumerate(plan['horizons']):
            for i,s in enumerate(plan['seeds']):
                noise=[.002,-.014,.010,-.006,.008][i]
                delta=[0,[-.04,-.018,.012,-.028][k]+[.007,-.012,.003,.008,-.009][i],.033+[-.011,.02,.003,-.004,.011][i]][j]
                mse=[.276,.327,.398,.457][k]+noise+delta
                ok=not(j==2 and k==1 and i==1)
                p={'method':m['id'],'horizon':h,'seed':s,'protocol':'fixedA','run':'run%dH%dS%d'%(j,h,s),
                   'status':'ok'if ok else'failed','reason':None if ok else'Illustrated non-convergence',
                   'values':{'MSE':round(mse,5)if ok else None,'MAE':round(.097+.674*mse+.2*noise+.001*j,6)if ok else None}}
                plan['scores'].append(p)
        plan['costs'].append({'method':m['id'],'hardware':'ToyBench','params':[26500,32100,29200][j],
                              'peakMiB':[24,36,32][j],'elapsedMs':[[1.82,1.75,1.90,1.77,1.83,1.81,1.8],
                                                              [2.34,2.4,2.28,2.38,2.45,2.41,2.39],
                                                              [2.1,2.15,2.18,2.19,2.16,2.12,2.23]][j]})
    return plan
def blank():
    p=toy()
    for k in ('origin','protocol','inference'):
        p[k]={field:None for field in p[k]}
    for k in ('horizons','seeds','methods','metrics','scores','costs'):p[k]=[]
    p.update(hardware=None,dataset=None)
    return p
if __name__=='__main__':
    for k,v in [('run-example',toy()),('run-blank',blank())]:
        (Path('assets')/(k+'.json')).write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
