"""Secondary evidence screen, not a substitute for scripts/audit.py.
Check ordered sample centers against an independent ledger. Cluster, never waive,
proper crossing candidates. Python 3.10+, no optional modules or network.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from audit import screen
from draw import EDGE, number, require


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def transfer(doc, expected):
    require(isinstance(expected, dict) and set(expected) == {'schema','markers','graphEdges'},
            'expected schema, markers and graphEdges')
    require(expected['schema'] == 'portable-transfer/1', 'wrong transfer version')
    plan = expected['markers']
    graph = expected['graphEdges']
    require(isinstance(plan, dict) and isinstance(graph, list) and (plan or graph),
            'supply marker groups and/or an explicit list of graph edge IDs')
    raw = screen(doc)
    blocks = {key:(kind, items, ends) for key,kind,items,*ends in doc['groups']}
    ends = {key:set(tail) for key,(role,_,tail) in blocks.items() if role in EDGE}
    require(len(graph)==len(set(graph)) and set(graph) <= ends.keys(), 'unknown/duplicate graph edge')
    allowed = set(graph)
    delta = []
    count = 0
    for key, promised in plan.items():
        require(key in blocks and type(promised) is list and promised, 'unknown or empty marker row')
        # Account only for circular samples in explicitly annotated groups.
        centers = [r[1:3] for r in blocks[key][1] if r[0]=='c']
        for pair in promised:
            require(type(pair) is list and len(pair)==2,'expected [x,y] pair')
            for v in pair:
                number(v)
        count += len(promised)
        for j in range(max(len(centers),len(promised))):
            actual = centers[j] if j<len(centers) else None
            want = promised[j] if j<len(promised) else None
            if actual is None or want is None or math.dist(actual,want)>0.00001:
                delta.append({'group':key,'ordinal':j+1,'expected':want,'actual':actual})

    groups = {}
    for p,q in raw['issues']['properCrossings']:
        # Strip the stable item- prefix and final local index, not internal hyphens.
        a,b = sorted(u.removeprefix('item-').rsplit('-',1)[0] for u in (p,q))
        groups.setdefault((a,b),[]).append([p,q])
    pairs = []
    for (a,b),items in sorted(groups.items()):
        pairs.append({'edges':[a,b], 'types':[blocks[a][0],blocks[b][0]],
                      'sharedPorts':sorted(ends[a] & ends[b]),
                      'bothInDeclaredGraph':a in allowed and b in allowed,
                      'rawAlerts':items})
    bad = sum(not p['bothInDeclaredGraph'] for p in pairs)
    classes = Counter('+'.join(sorted(p['types'])) for p in pairs)
    total_raw = sum(len(p['rawAlerts']) for p in pairs)
    assert total_raw == len(raw['issues']['properCrossings'])
    markhash = hashlib.sha256(json.dumps(expected,sort_keys=True,ensure_ascii=False,
                                       separators=(',',':')).encode('utf-8')).hexdigest()
    return {
        'schema':'portable-transfer-result/1', 'svgSHA256':raw['svgSHA256'],
        'canonicalPlanSHA256':markhash, 'scope':'only listed groups and circular markers',
        'markerGroups':len(plan),'expectedCenters':count,'centerMismatches':delta,
        'primitiveAlerts':total_raw, 'edgeGroupPairs':len(pairs),
        'pairsWithSharedPorts':sum(bool(p['sharedPorts']) for p in pairs),
        'pairsOutsideGraph':bad,'pairClasses':dict(classes),'pairs':pairs,
        'status':'review' if pairs or delta else 'no_flags_in_scope',
        'limit':'Raw contact alerts are not intersection counts. No whitelist or automatic approval. '
                'Check samples and endpoints by eye. Full ink, labels and widths require audit.py.'
    }


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec',type=Path)
    p.add_argument('expected',type=Path)
    p.add_argument('--strict',action='store_true',help='exit 1 on any crossing or marker mismatch')
    k=p.parse_args(argv)
    try:
        answer=transfer(read(k.spec), read(k.expected))
        print(json.dumps(answer,indent=2,ensure_ascii=False))
        return int(k.strict and answer['status']=='review')
    except (KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError,OSError) as exc:
        print('Invalid transfer screen:',exc,file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
