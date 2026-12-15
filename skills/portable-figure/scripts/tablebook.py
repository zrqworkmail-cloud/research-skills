"""Compose a shared print grid, CSV and TeX from a validated portable-runs/1 plan.
Python 3.10+, standard library. No network, TeX execution, or rendering by external apps here.
"""
import argparse
import csv
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
import re
from statistics import mean, median
import sys

from draw import ENTRIES, render, require
from evidence import describe, keys, phrase, strict_load, summarize, token, validate
from plate import Plate, INK, MUTED, BLUE, MONO, PT


def fixed(value, digits):
    if value is None:
        return 'NA'
    result = format(value, '.' + str(digits) + 'f')
    require(value == 0 or float(result) != 0,
            'nonzero value would print as zero; increase precision or rescale the unit')
    return result[1:] if result.startswith('-') and not float(result) else result


def fits(row):
    return str(row['n']) + '/' + str(row['planned'])


def record(plan, *, factors=None):
    """One numerical source; do not infer an ablation baseline from the first method."""
    summary = summarize(plan)
    methods = {m['id']: m for m in plan['methods']}
    # The benchmark ledger can be in acquisition order. Keep display and frontier
    # IDs in the declared method order, not the physical order of timing records.
    order = {key: i for i, key in enumerate(methods)}
    for costs in summary['cost'].values():
        costs['eligible'].sort(key=lambda row: order[row[0]])
        costs['front'].sort(key=order.__getitem__)
    summary['statusCounts'] = dict(sorted(summary['statusCounts'].items()))
    ablated = [m for m in methods if methods[m]['role'] == 'ablation']
    notes = ['No switch table: no explicit control ledger.'] if ablated and factors is None else []
    result = dict(schema='portable-table-record/1', summary=summary, switches=None,
                  measures={}, bench=[], notes=notes)
    if factors is not None:
        keys(factors, 'schema protocol control budget heldFixed changes')
        require(factors['schema'] == 'portable-switches/1' and factors['protocol'] == plan['protocol']['id'],
                'switch schema or protocol mismatch')
        control = factors['control']
        require(control in methods and methods[control]['role'] != 'ablation',
                'declare the full control method explicitly')
        phrase(factors['budget'])
        phrase(factors['heldFixed'])
        changes = factors['changes']
        require(type(changes) is list and len(changes) == len(ablated) and ablated,
                'include all planned ablations')
        off = {}
        for change in changes:
            keys(change, 'method disabled')
            m, f = change['method'], change['disabled']
            token(f, 8)
            require(m in ablated and m not in off and f not in off.values(),
                    'one distinct single removal per declared variant')
            off[m] = f
        rows = validate(plan)
        result['switches'] = factors
    if plan['hardware']:
        for m in methods:
            row = next(t for t in plan['costs'] if t['method'] == m)
            times = row['elapsedMs']
            result['bench'].append(dict(method=m, parameters=row['params'], peakMiB=row['peakMiB'],
                                        minMs=min(times), medianMs=median(times), maxMs=max(times),
                                        timedBatches=len(times)))
    else:
        result['notes'].append('No resource table: no common hardware protocol.')
    for k in plan['metrics']:
        name = k['id']
        records = result['measures'][name] = []
        sign = 1 if k['direction'] == 'max' else -1
        for h in [*plan['horizons'], 'macro']:
            key = str(h)
            group = summary['metrics'][name][key]
            for m in methods:
                u = dict(h=key, method=m, score=group['scores'][m],
                         paired=group['paired'].get(m), removal=None)
                records.append(u)
                if factors is None or m not in ablated:
                    continue
                # For a macro, each paired seed must be complete across all horizons on both sides.
                hs = plan['horizons'] if key == 'macro' else [h]
                diffs, seeds = [], []
                for seed in plan['seeds']:
                    a = [rows[control, x, seed]['values'][name] for x in hs]
                    b = [rows[m, x, seed]['values'][name] for x in hs]
                    if None not in a + b:
                        seeds.append(seed)
                        diffs.append(sign * (mean(a) - mean(b)))
                change = describe(diffs, len(plan['seeds']), plan['inference']['mode'] == 'paired-t95')
                change.update(control=control, disabled=off[m], seeds=seeds, improvements=diffs)
                u['removal'] = change
    # Enforce one printed precision per metric across every width; never round a nonzero
    # estimate or interval endpoint to zero. The exported report keeps raw values.
    result['decimals'] = {}
    for metric in plan['metrics']:
        values, limits = [], []
        for row in result['measures'][metric['id']]:
            for field in ('score', 'paired', 'removal'):
                r = row[field]
                if r is None:
                    continue
                values.append(r['mean'])
                if field == 'score':
                    values.append(r['sd'])
                if r['interval']:
                    values.extend(r['interval'])
                    limits.append(r['interval'])
        for digits in range(metric['decimals'], 7):
            if all(v is None or v == 0 or round(v, digits) != 0 for v in values) and all(
                    round(lo, digits) != round(hi, digits) for lo, hi in limits):
                result['decimals'][metric['id']] = digits
                break
        else:
            raise ValueError('rescale the metric; nonzero estimate or interval unresolved at six places')
    return result


def safe(s):
    # Restricted output vocabulary: no author strings, TeX syntax, formulas or CSV expressions.
    require(type(s) is str and re.fullmatch(r'[ A-Za-z0-9.,:()/=-]+', s) and
            (s[0] not in '=-' or re.fullmatch(r'-[0-9]+(?:\.[0-9]+)?', s)),
            'nonliteral table token')
    return s


@dataclass
class Grid:
    title: str
    subtitle: str
    fields: list
    values: list
    left: set
    notes: list
    period: int = 0

    def validate(self):
        n = len(self.fields)
        require(self.values and n and len(self.values) <= 30, 'empty or tall grid; split by stated blocks')
        require(all(len(row) == n for row in self.values), 'ragged table')
        require(len(set(self.fields)) == n and self.left <= set(range(n)), 'ambiguous headings')
        for row in [self.fields, *self.values, [self.title, self.subtitle], self.notes]:
            for part in row:
                safe(part)

    def csv(self):
        self.validate()
        stream = io.StringIO(newline='')
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerows([self.fields, *self.values])
        return stream.getvalue()

    def tex(self, mm):
        """Literal table fragment; fixed line breaks. The caller checks a trusted no-shell build."""
        self.validate()
        require(mm in (85, 160, 178), 'use a supported physical width')
        cols = ''.join('l' if i in self.left else 'r' for i in range(len(self.fields)))
        out = [r'%' + ' Table fragment; see captions.txt for units, scope, failures and interval semantics.',
               r'\begin{minipage}{' + str(mm) + r'mm}\raggedright\sffamily',
               r'\fontsize{9}{11}\selectfont\textbf{' + self.title + r'}\par',
               r'\fontsize{8}{10}\selectfont ' + self.subtitle + r'\par\smallskip',
               r'\setlength{\tabcolsep}{1.7pt}\ttfamily\fontsize{8}{10.8}\selectfont',
               r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}' + cols + r'@{}}',
               r'\hline', ' & '.join(self.fields) + r' \\', r'\hline']
        for i, row in enumerate(self.values):
            if i and self.period and i % self.period == 0:
                out.append(r'\noalign{\vskip 2pt}')
            vals = [r'\ensuremath{-}' + v[1:] if v.startswith('-') else v for v in row]
            out.append(' & '.join(vals) + r' \\')
        out.extend([r'\hline', r'\end{tabular*}\par\smallskip\sffamily\fontsize{8}{10}\selectfont'])
        out.extend(note + r'\par' for note in self.notes)
        return '\n'.join(out + [r'\end{minipage}', ''])

    def plate(self, plan, mm):
        self.validate()
        require(mm in (85, 160, 178), 'physical width')
        h = len(self.values)
        pad = 5
        gap = 5.6 if mm == 85 else 9
        line = 12 if mm == 85 else 13
        extra = 4
        groups = ((h - 1) // self.period) if self.period else 0
        note_rows = (len(self.notes) + 1) // 2 if mm != 85 else len(self.notes)
        height = 61 + line * h + extra * groups + 11.5 * note_rows
        p = Plate(mm, height, self.title, plan['origin']['citation'], plan['origin']['rights'],
                  'New typesetting from declared ledger. Values rounded for display; see record and caption.')
        fs = 8.1 if mm == 85 else 8.7
        w = p.w - 2 * pad
        columns = list(zip(self.fields, *self.values))
        sizes = [max(len(s) for s in col) * fs * .604 for col in columns]
        slack = w - sum(sizes) - gap * (len(sizes) - 1)
        require(slack >= 0, 'grid too dense: shorten method IDs, split panels, or rescale units, not type')
        marks = [pad + sum(sizes[:i]) + i * (gap + slack / (len(sizes) - 1))
                 for i in range(len(sizes))]
        require(len(self.title) * 5.4 < w and len(self.subtitle) * 4.6 < w and
                all(len(s) * 4.25 < (w if mm == 85 else w / 2 - pad) for s in self.notes), 'caption too long; move detail to the caption file')
        p.block('intro', 'caption').label(pad, 12, self.title, 9.4, bold=True)
        p.label(pad, 24, self.subtitle, 8, color=MUTED)
        p.block('headers', 'caption').line(pad, 30, p.w - pad, 30, INK, .85)

        def cells(row, base, color=INK, bold=False):
            for i, value in enumerate(row):
                start = i in self.left
                anchor = marks[i] if start else marks[i] + sizes[i]
                label = '−' + value[1:] if value.startswith('-') else value
                p.label(anchor, base, label, fs, 'start' if start else 'end',
                        color if value != 'NA' else MUTED, bold, MONO)

        cells(self.fields, 42, BLUE, True)
        p.line(pad, 47, p.w - pad, 47, INK, .55)
        y = 47
        for i, row in enumerate(self.values):
            p.block('record' + str(i + 1))
            if i and self.period and i % self.period == 0:
                p.line(pad, y + 2, p.w - pad, y + 2, '#ADBDC6', .35)
                y += extra
            y += line
            cells(row, y)
        y += 5
        p.block('notes', 'caption').line(pad, y, p.w - pad, y, INK, .85)
        for i, note in enumerate(self.notes):
            col, row = divmod(i, note_rows)
            p.label(pad + col * p.w / 2, y + (row + 1) * 11.5, note, 8, color=MUTED)
        return p


def pieces(lines, stride):
    """Split only between groups; neither the macro nor a horizon may be half on another page."""
    span = max(1, 24 // stride) * stride
    return [lines[i:i + span] for i in range(0, len(lines), span)]


def grids(plan, book, mm):
    wide = mm != 85
    base = book['summary']['reference']
    p = plan['protocol']
    where = ' / '.join([plan['origin']['kind'].upper(), plan['dataset'], p['split'], p['metricSpace']])
    count = len(plan['methods'])
    other = count - 1
    ports = len((book['switches'] or {}).get('changes', []))
    is_t = plan['inference']['mode'] == 'paired-t95'
    ci = 'Pointwise 95 pct t limits if eligible.' if is_t else 'Descriptive only. No confidence limits.'
    mainnotes = ['Sample SD across fits. Fits = observed/planned.', 'Macro uses seeds complete at every H.']
    gainnotes = ['Positive gain favors method over ' + base + '.', ci,
                 'Pairs = aligned/planned seeds. NA = unavailable.']
    for idx, k in enumerate(plan['metrics'], 1):
        key = k['id']
        digits = book['decimals'][key]
        unit = k['unit']
        unit_note = ('Unit: ' + unit if len(unit) <= 30 and re.fullmatch(r'[A-Za-z0-9 ./()-]+', unit)
                     else 'Unit: see accompanying captions.txt.')
        label = key + ' / ' + ('lower' if k['direction'] == 'min' else 'higher') + ' is better'
        lines = book['measures'][key]
        rows, pairs, changes = [], [], []

        def paired(z):
            bounds = z['interval'] or [None, None]
            return [fixed(v, digits) for v in [z['mean'], *bounds]] + [fits(z)]

        for u in lines:
            a, b, c = u['score'], u['paired'], u['removal']
            row = [u['h'], u['method'], fixed(a['mean'], digits), fixed(a['sd'], digits), fits(a)]
            if wide:
                row.extend(paired(b) if b else ['NA'] * 4)
            rows.append(row)
            if b:
                pairs.append([u['h'], u['method'], *paired(b)])
            if c:
                changes.append([u['h'], u['method'], c['disabled'], *(
                    paired(c) if wide else [fixed(c['mean'], digits), fits(c)])])

        def panels(stem, title, heads, body, left, notes, stride):
            blocks = pieces(body, stride)
            for j, group in enumerate(blocks):
                part = ' (' + str(j + 1) + '/' + str(len(blocks)) + ')' if len(blocks) > 1 else ''
                name = 'm' + str(idx) + '-' + key + '-' + stem + '-' + str(j + 1)
                yield name, Grid(title + part, where, heads, group, left, [unit_note, *notes], stride)

        fields = ['H', 'Method', 'Mean', 'SD', 'Fits']
        change = ['Gain', 'Lo95', 'Hi95', 'Pairs']
        yield from panels('main', 'Scores: ' + label, fields + (change if wide else []),
                          rows, {0, 1}, mainnotes + (gainnotes if wide else ['NA = unavailable.']), count)
        if not wide:
            yield from panels('paired', 'Paired gain in ' + key, ['H', 'Method', *change],
                              pairs, {0, 1}, gainnotes + ['Macro uses complete seed blocks.'], other)
        if ports:
            control = book['switches']['control']
            notes = ['Positive loss favors ' + control + ' over variant.',
                     'Off = disabled component. No causal claim.',
                     'Pairs = aligned/planned seeds. NA = unavailable.', 'Macro uses complete seed blocks.']
            if wide:
                notes.append(ci)
            fields = ['H', 'Variant', 'Off', 'Loss'] + (['Lo95', 'Hi95'] if wide else []) + ['Pairs']
            yield from panels('switch', key + ' loss after removal', fields, changes, {0, 1, 2}, notes, ports)
    if book['bench']:
        hw = plan['hardware']
        rows = []
        for r in book['bench']:
            row = [r['method'], str(r['parameters']), fixed(r['peakMiB'], 2), fixed(r['medianMs'], 3)]
            if wide:
                row.extend([fixed(r['minMs'], 3), fixed(r['maxMs'], 3)])
            rows.append(row)
        labels = ['Method', 'Params', 'MiB', 'ms'] + (['Min ms', 'Max ms'] if wide else [])
        notes = ['Peak memory and median forward ms per batch.',
                 'Batch %d / H %d / warmup %d / timed %d.' %
                 (hw['batch'], hw['horizon'], hw['warmup'], hw['repeats']),
                 'Timed batches are not independent fits.']
        yield 'resources', Grid('Resources / ' + hw['id'], where, labels, rows, {0}, notes)


def serialize(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')


def build(plan, factors=None, widths=(85, 160, 178), entry='generic'):
    require(type(widths) in (list, tuple) and widths and
            all(type(w) is int and w in (85, 160, 178) for w in widths) and len(set(widths)) == len(widths),
            'choose distinct widths, 85, 160 or 178 mm')
    require(entry in ENTRIES, 'unknown entry')
    report = record(plan, factors=factors)
    p = plan['protocol']
    terms = '; '.join(k['id'] + ' [' + k['unit'] + ', ' + k['direction'] + ', ' +
                      str(report['decimals'][k['id']]) + ' decimals]' for k in plan['metrics'])
    legends = ' / '.join([plan['origin']['kind'].upper(), plan['dataset'], p['split'], p['metricSpace'],
                           p['reduction'], terms])
    legends += '\n' + plan['origin']['citation'] + '\n' + plan['origin']['rights']
    legends += '\nProtocol / 协议：' + p['id'] + ' / ' + p['splitKey'] + ' / ' + p['transform']
    legends += '\nHistory / 历史长度：' + str(p['history']) + ' ' + p['timeUnit'] + ' / ' + p['targets']
    legends += '\nPairing / 配对依据：' + plan['inference']['pairing']
    legends += '\nSD is sample SD across fits. Positive Gain favors the listed method over ' + report['summary']['reference'] + '.'
    legends += '\nSD 是跨拟合的样本标准差。Gain 为同种子有符号差值的均值，正数表示比 ' + report['summary']['reference'] + ' 更优。'
    if plan['inference']['mode'] == 'paired-t95':
        legends += '\nPointwise 95% paired t intervals, no multiplicity adjustment. No interval on incomplete or constant pairs.'
        legends += '\n满足假设时给逐行 95% 配对 t 区间，不校正多重比较。配对不全或差值恒定不报区间。'
    else:
        legends += '\nDescriptive only. / 仅描述，不给推断区间。'
    if plan['hardware']:
        h = plan['hardware']
        legends += '\nHardware / 资源：' + ' / '.join([h['device'], h['software'], h['precision']])
        legends += '\nSynchronized forward latency per batch. Median plus range in wide format, not confidence limits.'
        legends += '\n同步前向每批毫秒。宽表补充最小、最大观测值，不是置信区间。'
    legends += '\n\nTables / 表格：表中每个指标单独成表，数值相同的图与表不重复计票。'
    legends += '\nH = 预测长度；macro 是种子内先平均 H，缺一个 H 的种子不计入此行。'
    legends += '\nFits = 可用拟合数/计划数；Pairs = 有效配对/计划数。Lo95 和 Hi95 是适用时的逐行区间端点。'
    legends += '\nH denotes horizon. Fits and pairs use the planned count as denominator.'
    legends += '\nNo ranks or significance markers in these tables. Units and split as above.'
    legends += '\nNA on reference contrasts means not applicable; other NA cells lack eligible data or inference.'
    legends += '\n参照行的配对栏 NA 表示不适用，其他 NA 是可用数据或区间条件不足。'
    legends += '\nNo color-coded failures in tables; consult coverage.json for non-ok slots.'
    legends += '\n表格不以颜色编码缺失。失败状态见 coverage.json；不凭缺失行排名或作显著性判断。'
    if factors is not None:
        legends += '\n删除项表（Loss）改用显式完整对照 ' + factors['control'] + '；正值表示完整对照更好。'
        legends += '\nRemoval Loss is the paired advantage of ' + factors['control'] + ' over its variant.'
        legends += '\nBudget / 预算：' + factors['budget'] + '\nHeld fixed / 固定项：' + factors['heldFixed']
        legends += '\nOnly stated removals are shown; other differences can confound interpretation.'
    coverage = [{k: r[k] for k in ('method', 'horizon', 'seed', 'status')} for r in plan['scores']]
    method_order = {m['id']: i for i, m in enumerate(plan['methods'])}
    seed_order = {seed: i for i, seed in enumerate(plan['seeds'])}
    coverage.sort(key=lambda r: (method_order[r['method']], r['horizon'], seed_order[r['seed']]))
    out = {'record.json': serialize(report), 'coverage.json': serialize(coverage),
           'captions.txt': (legends + '\n').encode('utf-8')}
    for mm in widths:
        for tag, grid in grids(plan, report, mm):
            root = str(mm) + 'mm/' + tag
            plate = grid.plate(plan, mm)
            out[root + '.svg'] = render(plate.spec, entry)
            out[root + '.json'] = serialize(plate.spec)
            out[root + '.tex'] = grid.tex(mm).encode('ascii')
            out[root + '.csv'] = grid.csv().encode('ascii')
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in out.items()}
    out['manifest.json'] = serialize(dict(schema='portable-table-package/1', outputs=hashes,
        inputSHA256=hashlib.sha256(serialize([plan, factors])).hexdigest(),
        note='Compiled cells, not approval. Check captions, permissions, fixed units, hardware and actual ink.'))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger', type=Path)
    p.add_argument('--switches', type=Path)
    p.add_argument('--mm', nargs='+', type=int, default=[85, 160, 178])
    p.add_argument('--entry', choices=ENTRIES, default='generic')
    p.add_argument('--out', type=Path, required=True, help='New local directory; never reused')
    args = p.parse_args(argv)
    try:
        plan = strict_load(args.ledger.read_text(encoding='utf-8'))
        changes = strict_load(args.switches.read_text(encoding='utf-8')) if args.switches else None
        result = build(plan, changes, args.mm, args.entry)
        args.out.mkdir(parents=True, exist_ok=False)
        for name, payload in result.items():
            path = args.out / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        print('Static package:', len(result), 'files. Validate on paper; macro and individual scores are not independent.')
        return 0
    except (OSError, TypeError, ArithmeticError, KeyError, IndexError, ValueError) as exc:
        print('No approved output:', exc, file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
