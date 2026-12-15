"""Compare two printed result tables by explicit keys and nearest-rounding bounds.
This is a compatibility screen, not a raw-data reconstruction or a correction.
"""
import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from component_sums import precision
from draw import require
from evidence import strict_load, phrase, token, keys, posint


def printed(text):
    nominal, error = (Fraction(x) for x in precision(text))
    return nominal - error, nominal + error


def intersects(left, right):
    return max(left[0], right[0]) <= min(left[1], right[1])


def bounds(values):
    # Rational strings are authoritative. Decimal approximations are for quick reading.
    return {'exact': [str(x) for x in values], 'approximate': [float(x) for x in values]}


def side(table):
    keys(table, 'location scope cells average')
    phrase(table['location'])
    scope = table['scope']
    keys(scope, 'method metric unit split transform protocol repeats')
    for key, text in scope.items():
        if key == 'protocol' and text is None:
            continue
        phrase(text)
    require(scope['split'] in ('test', 'validation', 'train'), 'split must be explicit')
    require(scope['protocol'] is None or scope['protocol'].lower() not in
            ('unknown', 'na', 'n/a', 'none', 'unverified', '?'), 'use null for unverified protocol')
    rows = table['cells']
    require(type(rows) is list and 1 <= len(rows) <= 10000, 'need one to 10000 primary rows')
    cells = {}
    for row in rows:
        keys(row, 'dataset horizon support status printed')
        token(row['dataset'])
        require(row['dataset'].lower() not in ('avg', 'average', 'macro', 'total', 'summary'),
                'do not use a summary as a primary row')
        posint(row['horizon'])
        if row['support'] is not None:
            posint(row['support'], 10**15)
        key = (row['dataset'], row['horizon'])
        require(key not in cells, 'a printed coordinate occurs twice')
        if row['status'] == 'ok':
            printed(row['printed'])
        else:
            require(row['status'] in ('not-run', 'inapplicable', 'missing', 'overflow',
                                      'timeout', 'out-of-memory', 'failed') and row['printed'] is None,
                    'status must be explicit with a null value; never impute zero')
        cells[key] = row
    avg = table['average']
    if avg is None:
        return cells, {'state': 'not-reported'}
    keys(avg, 'rule printed denominator')
    label = avg['rule']
    require(label in ('equal-cells', 'by-support', 'nonlinear', 'unspecified'), 'unknown averaging rule')
    value = printed(avg['printed'])
    if avg['denominator'] is not None:
        posint(avg['denominator'], 10**20)
    if label in ('nonlinear', 'unspecified'):
        return cells, {'state': 'unsupported-rule', 'rule': label}
    if any(row['status'] != 'ok' for row in rows):
        return cells, {'state': 'incomplete', 'rule': label}
    if label == 'by-support' and any(row['support'] is None for row in rows):
        return cells, {'state': 'unknown-weights', 'rule': label}
    weights = [1 if label == 'equal-cells' else row['support'] for row in rows]
    n = sum(weights)
    if avg['denominator'] is None:
        return cells, {'state': 'unknown-denominator', 'expected': n}
    if n != avg['denominator']:
        return cells, {'state': 'denominator-mismatch', 'expected': n, 'printed': avg['denominator']}
    ranges = [printed(r['printed']) for r in rows]
    band = tuple(sum(w * v[i] for w, v in zip(weights, ranges)) / n for i in (0, 1))
    ok = intersects(band, value)
    return cells, {'state': 'rounding-compatible' if ok else 'outside-rounding',
                   'rule': label, 'denominator': n, 'calculated': bounds(band), 'reported': bounds(value)}


def check(plan):
    keys(plan, 'schema origin rounding left right')
    require(plan['schema'] == 'portable-print-check/1' and plan['origin'] in ('synthetic', 'owner', 'published'),
            'version and provenance required')
    require(plan['rounding'] == 'nearest-fixed-decimals', 'truncation and significant figures need a different rule')
    a, b = plan['left'], plan['right']
    left, la = side(a)
    right, ra = side(b)
    require(a['location'] != b['location'], 'independent source locations required')
    differences = sorted(k for k in a['scope'] if a['scope'][k] != b['scope'][k])
    unknown = any(t['scope']['protocol'] is None for t in (a, b))
    details = []
    for key in sorted(set(left) | set(right)):
        first, second = left.get(key), right.get(key)
        if not first or not second:
            label = 'left-only' if first else 'right-only'
        elif differences:
            label = 'scope-mismatch'
        elif unknown:
            label = 'protocol-unverified'
        elif first['status'] != 'ok' or second['status'] != 'ok':
            label = 'unmeasured'
        elif first['support'] is None or second['support'] is None:
            label = 'support-unverified'
        elif first['support'] != second['support']:
            label = 'support-mismatch'
        elif intersects(printed(first['printed']), printed(second['printed'])):
            label = 'rounding-compatible'
        else:
            label = 'outside-rounding'
        details.append({'key': list(key), 'state': label, 'left': first, 'right': second})
    marks = dict(Counter(r['state'] for r in details))
    problems = any(k != 'rounding-compatible' for k in marks)
    problems |= any(r['state'] not in ('not-reported', 'rounding-compatible') for r in (la, ra))
    arules = [(t['average'] or {}).get('rule') for t in (a, b)]
    different_average = all(arules) and arules[0] != arules[1]
    return dict(schema='portable-print-report/1', origin=plan['origin'],
                locations=[a['location'], b['location']], scopes=[a['scope'], b['scope']],
                conflictingFields=differences, protocolUnverified=unknown, counts=marks, comparisons=details,
                averageBasisDiffers=different_average, leftAverage=la, rightAverage=ra,
                reviewRequired=problems or different_average,
                interpretation='Compatibility is not proof of shared observations, correct labels or a valid formula. '
                'Closed half-place intervals assume nearest decimal rounding. Do not repair printed results or assign causes.')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan', type=Path)
    args = p.parse_args(argv)
    try:
        result = check(strict_load(args.plan.read_text(encoding='utf-8')))
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return int(result['reviewRequired'])
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as exc:
        print('Cannot compare:', exc, file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
