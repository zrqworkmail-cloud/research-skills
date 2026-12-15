"""Check printed component sums without reconstructing unreported precision.

Only for an explicitly additive decomposition in the same units. This is not
a statistical test, an estimate of source accuracy, or a check of source rights.
"""
import argparse
from decimal import Decimal
import json
import re
from pathlib import Path
from draw import words, require

def keys(obj,names,where):
    require(type(obj)is dict and set(obj)==set(names.split()),'bad fields in '+where)

def precision(v):
    # Fixed decimals, not floating point, percentages, scientific notation,
    # parentheticals, rank columns or text such as "unavailable".
    require(type(v)is str and re.fullmatch(r'-?(?:0|[1-9]\d{0,9})(?:\.\d{1,10})?',v,re.ASCII),
            'supply printed fixed decimals as strings')
    x=Decimal(v)
    return x,Decimal(5).scaleb(x.as_tuple().exponent-1)

def check(d):
    keys(d,'schema source measure unit basis parts groups','input')
    require(d['schema']=='portable-component-sums/1','component version')
    for k in ('source','measure','unit','basis'):words(d[k])
    parts=d['parts']
    require(type(parts)is list and 2<=len(parts)<=32,'two to 32 named additive terms')
    for v in parts:words(v)
    require(len(set(parts))==len(parts),'duplicate component')
    groups=d['groups']
    require(type(groups)is list and 0<len(groups)<=2000,'no groups or too many')
    seen=set();failures=[];exact=0;checks=0
    for group in groups:
        keys(group,'series variant origin first length rows','group')
        key=tuple(words(group[k]) for k in ('series','variant','origin'))
        require(key not in seen,'duplicate series × variant × origin')
        seen.add(key)
        start,length,rows=group['first'],group['length'],group['rows']
        require(type(start)is int and type(length)is int and 0<length<=100000,'bad step range')
        require(type(rows)is list and len(rows)==length,'missing or extra rows')
        for k,row in enumerate(rows,start):
            keys(row,'step total components','row')
            require(type(row['step'])is int and row['step']==k,'unordered, repeated or missing step')
            components=row['components']
            require(type(components)is dict and set(components)==set(parts),'missing or extra named term')
            value,margin=precision(row['total'])
            for name in parts:
                x,slack=precision(components[name])
                value-=x
                margin+=slack
            checks+=1
            exact+=int(value.is_zero())
            if abs(value)>margin:
                failures.append({'key':key,'step':k,'absoluteError':str(abs(value)),'roundingBound':str(margin)})
    return dict(checked=checks,exact=exact,withinBound=checks-len(failures),
                inconsistent=failures,
                rule='Accept equality only up to the sum of half of each printed last place. Assumes nearest rounding, not truncation.',
                scope='Arithmetic compatibility only. Confirm the units, series IDs, mode, origin, missingness and unweighted sum from the primary source.')

def no_duplicates(pairs):
    data={}
    for key,value in pairs:
        require(key not in data,'duplicate JSON field')
        data[key]=value
    return data

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    a=parser.parse_args(argv)
    try:
        result=check(json.loads(a.input.read_text(encoding='utf-8'),object_pairs_hook=no_duplicates))
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return int(bool(result['inconsistent']))
    except (ValueError,KeyError,TypeError,OSError) as e:parser.error(str(e))

if __name__=='__main__':raise SystemExit(main())
