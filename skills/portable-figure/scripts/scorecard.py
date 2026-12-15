"""Count *displayed* winners of matched rows. Not significance or independent replicates.
A row contributes only if every method has every metric. Summary rows never contribute.
"""
import argparse
import json
import re
from decimal import Decimal
from pathlib import Path
from architecture import check_keys, no_duplicates
from draw import name, words, require

def value(s):
    require(type(s)is str and re.fullmatch(r'-?(0|[1-9][0-9]{0,15})(\.[0-9]{1,16})?',s),
            'supply plain decimal strings at the declared precision')
    return Decimal(s)

def tally(d):
    check_keys(d,'schema source split protocol precision methods metrics ties rows','comparison')
    require(d['schema']=='portable-scorecard/1','scorecard schema')
    for f in ('source','protocol'):words(d[f])
    require(d['split']in('train','validation','test','synthetic'),'single declared split')
    require(d['precision']in('printed','unrounded'),'supply score precision')
    require(d['ties']=='credit-each','do not break ties using order')
    m=d['methods'];metrics=d['metrics'];rows=d['rows']
    require(type(m)is list and 2<=len(m)<=64,'method list')
    for method in m:name(method)
    require(len(set(m))==len(m),'repeated method')
    require(type(metrics)is dict and 1<=len(metrics)<=16,'metric names required')
    for metric,opts in metrics.items():
        name(metric);check_keys(opts,'direction unit','metric')
        words(opts['unit']);require(opts['direction']in ('min','max'),'metric direction')
    require(type(rows)is list and 1<=len(rows)<=5000,'comparison rows required')
    zeros=lambda:{key:0 for key in m}
    by={k:zeros()for k in metrics}
    any_count=zeros();all_count=zeros()
    used=[];skipped=[];seen=set()
    for row in rows:
        check_keys(row,'key kind cells','row')
        key=name(row['key'])
        require(key not in seen,'duplicate observation ID');seen.add(key)
        require(row['kind']in ('detail','summary'),'mark summary rows explicitly')
        cells=row['cells']
        require(type(cells)is dict and set(cells)==set(m),'must include every method')
        scores={};unavailable={}
        for method,cell in cells.items():
            check_keys(cell,'status values','cell')
            if cell['status']=='ok':
                data=cell['values']
                require(type(data)is dict and set(data)==set(metrics),'missing or hidden metric')
                scores[method]={metric:value(v) for metric,v in data.items()}
            else:
                require(cell['status']in ('missing','failed','timeout','oom','unavailable','not-run')and
                        cell['values']is None,'no invented values for failed conditions')
                unavailable[method]=cell['status']
        if row['kind']=='summary' or unavailable:
            skipped.append(dict(key=key,reason='summary'if row['kind']=='summary'else'incomplete',
                                unavailable=unavailable))
            continue
        winners={}
        for metric,opts in metrics.items():
            best=(min if opts['direction']=='min'else max)(scores[method][metric]for method in m)
            winners[metric]=[method for method in m if scores[method][metric]==best]
            for method in winners[metric]:by[metric][method]+=1
        for method in m:
            marks=[method in methods for methods in winners.values()]
            any_count[method]+=int(any(marks));all_count[method]+=int(all(marks))
        used.append(dict(key=key,winners=winners))
    require(used,'no complete detail row')
    return dict(schema='portable-score-tally/1',source=d['source'],split=d['split'],protocol=d['protocol'],
                precision=d['precision'],metrics=metrics,ties=d['ties'],denominator=len(used),
                perMetric=by,anyMetric=any_count,allMetrics=all_count,used=used,excluded=skipped,
                warning='Credit each tied method. Totals may exceed row count. Not a significance test. '
                        'Printed values cannot establish an unrounded rank.')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    opt=p.parse_args(argv)
    try:
        d=json.loads(opt.input.read_text(encoding='utf-8'),object_pairs_hook=no_duplicates)
        print(json.dumps(tally(d),ensure_ascii=False,indent=2))
    except (KeyError,TypeError,ValueError,OSError)as e:p.error(str(e))

if __name__=='__main__':main()
