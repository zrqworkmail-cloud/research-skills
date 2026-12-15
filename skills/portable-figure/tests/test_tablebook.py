"""The data and labels below are synthetic; no TeX, UI, downloads or training required."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout, redirect_stderr
import csv
import hashlib
import io
import json
import sys
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from draw import ENTRIES, render
from evidence import strict_load
from tablebook import build, fixed, grids, main as table_main, pieces, record, safe
from print_check import check, intersects, printed, main as print_main
from glyph_review import level, pixel_test, validate_pairs


def data(name):
    return strict_load((ROOT / 'assets' / (name + '.json')).read_text(encoding='utf-8'))


class Contrast(unittest.TestCase):
    def setUp(self):
        self.plan, self.off = data('run-example'), data('switch-example')
        self.rec = record(self.plan, factors=self.off)

    def row(self, h, model='NoMix', metric='MSE'):
        return next(z for z in self.rec['measures'][metric] if z['h'] == str(h) and z['method'] == model)

    def test_not_the_first_control(self):
        r = self.row(96)
        self.assertEqual(r['removal']['control'], 'Joint')
        self.assertAlmostEqual(r['paired']['mean'], -.0368)
        self.assertAlmostEqual(r['removal']['mean'], .0774)
        self.assertEqual(r['removal']['disabled'], 'Mix')

    def test_partial_pairs_are_not_marginal_means(self):
        r = self.row(192)
        self.assertEqual(r['removal']['seeds'], [13, 37, 43, 53])
        self.assertIsNone(r['removal']['interval'])
        self.assertAlmostEqual(r['removal']['mean'], .0485)
        self.assertNotAlmostEqual(r['removal']['mean'], r['score']['mean'] - self.row(192, 'Joint')['score']['mean'])

    def test_balanced_macro(self):
        x = self.row('macro')['removal']
        self.assertEqual((x['n'], x['planned']), (4, 5))
        self.assertEqual(x['seeds'], self.row(192)['removal']['seeds'])
        self.assertIsNone(x['interval'])
        self.assertAlmostEqual(x['mean'], .049)

    def test_pairing_reversal(self):
        self.plan['metrics'][0] = dict(id='Accuracy', direction='max', unit='fraction', decimals=3)
        for row in self.plan['scores']:
            row['values']['Accuracy'] = row['values'].pop('MSE')
        self.rec = record(self.plan, factors=self.off)
        self.assertAlmostEqual(self.row(96, metric='Accuracy')['removal']['mean'], -.0774)

    def test_descriptive_only(self):
        self.plan['inference']['mode'] = 'descriptive'
        self.rec = record(self.plan, factors=self.off)
        self.assertIsNone(self.row(96)['removal']['interval'])
        self.assertIn('Descriptive only', build(self.plan, self.off)['captions.txt'].decode())

    def test_no_implicit_removals(self):
        self.assertIsNone(record(self.plan)['switches'])
        self.assertFalse(any('switch-' in key for key in build(self.plan)))

    def test_bad_control(self):
        for m in ('NoSuchModel', 'NoMix'):
            with self.assertRaises(ValueError):
                record(self.plan, factors=dict(self.off, control=m))

    def test_control_protocol(self):
        with self.assertRaises(ValueError):
            record(self.plan, factors=dict(self.off, protocol='different'))

    def test_no_omitted_or_extra_removal(self):
        for changes in ([], self.off['changes'] * 2, [dict(method='Base', disabled='Mix')]):
            with self.assertRaises(ValueError):
                record(self.plan, factors=dict(self.off, changes=changes))

    def test_no_hardware_no_table(self):
        self.plan.update(hardware=None, costs=[])
        bundle = build(self.plan, self.off)
        self.assertNotIn('85mm/resources.svg', bundle)
        self.assertIn('No resource table', bundle['record.json'].decode())

    def test_repeats_not_seeds(self):
        a, b, c = self.rec['bench']
        self.assertEqual(a['timedBatches'], 7)
        self.assertAlmostEqual(a['medianMs'], 1.81)
        self.assertEqual(b['parameters'], 32100)
        self.assertEqual(c['peakMiB'], 32)
        self.assertEqual(self.row(96)['score']['n'], 5)

    def test_order(self):
        self.plan['costs'].reverse()
        self.plan['scores'].reverse()
        self.assertEqual(record(self.plan, factors=self.off), self.rec)

    def test_near_zero_interval(self):
        self.assertEqual(self.rec['decimals'], {'MSE': 4, 'MAE': 4})
        row = self.row(336, 'Joint')
        self.assertGreater(row['paired']['interval'][1], 0)
        self.assertLess(row['paired']['interval'][0], 0)
        self.assertEqual(fixed(row['paired']['interval'][1], 4), '0.0001')

    def test_zero_is_not_missing(self):
        self.assertEqual(fixed(-0., 2), '0.00')
        self.assertEqual(fixed(None, 2), 'NA')
        with self.assertRaises(ValueError):
            fixed(-.00001, 3)

    def test_tiny_scale(self):
        for x in self.plan['scores']:
            if x['values']['MAE'] is not None:
                x['values']['MAE'] *= 1e-8
        with self.assertRaises(ValueError):
            build(self.plan, self.off)

    def test_one_fit(self):
        self.plan.update(seeds=[13], inference=dict(self.plan['inference'], mode='descriptive'))
        self.plan['scores'] = [r for r in self.plan['scores'] if r['seed'] == 13]
        self.rec = record(self.plan, factors=self.off)
        self.assertIsNone(self.row(96)['score']['sd'])
        self.assertIsNone(self.row(96)['removal']['interval'])


class TableSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.off = data('run-example'), data('switch-example')
        cls.book = build(cls.plan, cls.off)

    def test_entries(self):
        for entry in ENTRIES:
            self.assertEqual(build(self.plan, self.off, entry=entry), self.book)

    def test_permuted_measurements_match_except_input_digest(self):
        p = deepcopy(self.plan)
        p['scores'].reverse()
        p['costs'].reverse()
        reordered = build(p, self.off)
        self.assertNotEqual(reordered.pop('manifest.json'), self.book['manifest.json'])
        self.assertEqual(reordered, {k: v for k, v in self.book.items() if k != 'manifest.json'})

    def test_widths(self):
        for bad in ([90], [85, 85], [True], [85.0], []):
            with self.assertRaises(ValueError):
                build(self.plan, widths=bad)

    def test_example(self):
        s = self.book['85mm/m1-MSE-paired-1.svg']
        self.assertEqual(s, (ROOT / 'assets/paired-table-85.svg').read_bytes())
        self.assertIn(b'0.0001', s)

    def test_exact_cells_every_width(self):
        n = 0
        for f, content in self.book.items():
            if not f.endswith('.csv'):
                continue
            n += 1
            name = f[:-4]
            rows = list(csv.reader(io.StringIO(content.decode('ascii'))))
            spec = json.loads(self.book[name + '.json'])
            svg = self.book[name + '.svg']
            self.assertEqual(svg, render(spec))
            tree = ElementTree.fromstring(svg)
            tags = [e.tag.split('}')[-1] for e in tree.iter()]
            self.assertNotIn('image', tags)
            self.assertNotIn('script', tags)
            cells = [e.text.replace('−', '-') for e in tree.iter() if e.tag.endswith('}text')][2:]
            expected = [v for row in rows for v in row]
            self.assertEqual(cells[:len(expected)], expected)
            tex = self.book[name + '.tex'].decode('ascii').replace(r'\ensuremath{-}', '-')
            visible = [s.split(' & ') for s in tex.replace(r' \\', '').splitlines() if ' & ' in s]
            self.assertEqual(rows, visible)
        self.assertEqual(n, 17)

    def test_main_and_pair_layout_are_equivalent(self):
        def cells(f):
            return list(csv.DictReader(io.StringIO(self.book[f].decode('ascii'))))
        small = cells('85mm/m1-MSE-paired-1.csv')
        large = [v for v in cells('178mm/m1-MSE-main-1.csv') if v['Method'] != 'Base']
        self.assertEqual(small, [{k: v[k] for k in small[0]} for v in large])

    def test_no_unsafe_text_commands(self):
        for x in ('=10', '+12', '@tag', r'\alpha', '{x}', 'x&y', '-1+2', 'S_1', 'X#2', '\t'):
            with self.assertRaises(ValueError):
                safe(x)
        self.assertEqual(safe('-0.782'), '-0.782')

    def test_no_free_text_in_tex(self):
        p = deepcopy(self.plan)
        p['metrics'][0]['unit'] = '秒/次'
        p['origin']['citation'] = 'A short multiword note.'
        b = build(p)
        self.assertIn('秒/次', b['captions.txt'].decode())
        self.assertNotIn(b'A short multiword note.', b['85mm/m1-MSE-main-1.tex'])
        self.assertIn(b'captions.txt', b['85mm/m1-MSE-main-1.tex'])

    def test_block_splitting(self):
        self.assertEqual([len(x) for x in pieces(list(range(45)), 9)], [18, 18, 9])

    def test_fail_closed_when_wide(self):
        row = next(grids(self.plan, record(self.plan), 85))[1]
        row.values[0][1] = 'W' * 42
        with self.assertRaises(ValueError):
            row.plate(self.plan, 85)

    def test_all_outputs_hashed(self):
        hashes = json.loads(self.book['manifest.json'])['outputs']
        self.assertEqual(set(hashes), set(self.book) - {'manifest.json'})
        for key in hashes:
            self.assertEqual(hashlib.sha256(self.book[key]).hexdigest(), hashes[key])

    def test_new_directory_only(self):
        with TemporaryDirectory() as name, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            args = [str(ROOT / 'assets/run-example.json'), '--out', str(Path(name) / 'new')]
            self.assertEqual(table_main(args), 0)
            self.assertEqual(table_main(args), 2)


class PrintedChecks(unittest.TestCase):
    def setUp(self):
        self.p = data('print-example')

    def test_synthetic_weighted_example(self):
        result = check(self.p)
        self.assertFalse(result['reviewRequired'])
        self.assertEqual(result['counts'], {'rounding-compatible': 3})
        self.assertEqual(result['leftAverage']['denominator'], 40)

    def test_one_extra_horizon_not_relabelled(self):
        self.p['left']['cells'][1]['horizon'] = 32
        result = check(self.p)
        self.assertEqual(result['counts'], {'rounding-compatible': 2, 'left-only': 1, 'right-only': 1})
        self.assertTrue(result['reviewRequired'])

    def test_half_place_touching(self):
        self.assertEqual(printed('0.20'), (Fraction(39, 200), Fraction(41, 200)))
        self.assertTrue(intersects(printed('0.201'), printed('0.202')))
        self.assertFalse(intersects(printed('0.201'), printed('0.203')))

    def test_wrong_weight_and_mean(self):
        self.p['left']['average']['printed'] = '0.333'
        self.assertEqual(check(self.p)['leftAverage']['state'], 'outside-rounding')

    def test_different_aggregation(self):
        self.p['left']['average'].update(rule='equal-cells', denominator=3, printed='0.333')
        r = check(self.p)
        self.assertEqual(r['leftAverage']['state'], 'rounding-compatible')
        self.assertTrue(r['averageBasisDiffers'])
        self.assertTrue(r['reviewRequired'])

    def test_within_support_tolerance_not_exact_equality(self):
        res = check(self.p)
        self.assertEqual(res['leftAverage']['calculated']['exact'], ['579/2000', '581/2000'])
        self.assertEqual(res['leftAverage']['reported']['exact'], ['579/2000', '581/2000'])

    def test_wrong_units(self):
        for k, v in [('unit', 'different'), ('method', 'other'), ('split', 'validation'), ('repeats', 'one fit')]:
            d = deepcopy(self.p)
            d['left']['scope'][k] = v
            self.assertEqual(check(d)['counts'], {'scope-mismatch': 3})

    def test_same_value_unknown_protocol(self):
        for part in ('left', 'right'):
            self.p[part]['scope']['protocol'] = None
        self.assertEqual(check(self.p)['counts'], {'protocol-unverified': 3})

    def test_two_missing_is_not_a_match(self):
        for side in ('left', 'right'):
            for row in self.p[side]['cells']:
                row.update(status='overflow', printed=None)
        r = check(self.p)
        self.assertEqual(r['counts'], {'unmeasured': 3})
        self.assertEqual(r['leftAverage']['state'], 'incomplete')

    def test_reason_is_not_zero(self):
        self.p['left']['cells'][0].update(status='timeout', printed='0.000')
        with self.assertRaises(ValueError):
            check(self.p)

    def test_unknown_weight(self):
        self.p['left']['cells'][0]['support'] = None
        r = check(self.p)
        self.assertEqual(r['counts']['support-unverified'], 1)
        self.assertEqual(r['leftAverage']['state'], 'unknown-weights')

    def test_weight_changed(self):
        self.p['left']['cells'][0]['support'] = 11
        r = check(self.p)
        self.assertEqual(r['counts']['support-mismatch'], 1)
        self.assertEqual(r['leftAverage']['state'], 'denominator-mismatch')

    def test_denominator_absent(self):
        self.p['left']['average']['denominator'] = None
        self.assertEqual(check(self.p)['leftAverage']['state'], 'unknown-denominator')

    def test_average_not_recomputed_for_ratios(self):
        self.p['left']['average']['rule'] = 'nonlinear'
        self.assertEqual(check(self.p)['leftAverage']['state'], 'unsupported-rule')

    def test_unsupported_rounding(self):
        self.p['rounding'] = 'truncated'
        with self.assertRaises(ValueError):
            check(self.p)

    def test_bad_dataset_rows(self):
        for name in ('Avg', 'macro', 'total'):
            self.p['left']['cells'][0]['dataset'] = name
            with self.assertRaises(ValueError):
                check(self.p)

    def test_duplicate_key(self):
        self.p['left']['cells'].append(self.p['left']['cells'][0])
        with self.assertRaises(ValueError):
            check(self.p)

    def test_refuse_fake_values(self):
        for v in ('<1', '1.2(2)', '1,000', '1e5', 'missing', True, 7):
            self.p['left']['cells'][0]['printed'] = v
            with self.assertRaises(ValueError):
                check(self.p)

    def test_conflict_and_unresolved_exit(self):
        with TemporaryDirectory() as td, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            path = Path(td) / 'paper.json'
            for text, code in [('0.200', 0), ('0.260', 1), ('not-run', 2)]:
                self.p['left']['cells'][0]['printed'] = text
                path.write_text(json.dumps(self.p), encoding='utf-8')
                self.assertEqual(print_main([str(path)]), code)

    def test_no_double_count_duplicates(self):
        with self.assertRaises(ValueError):
            strict_load('{"protocol": "A", "protocol": "A"}')


class GlyphCoverage(unittest.TestCase):
    def test_empty_mask(self):
        with self.assertRaises(ValueError):
            pixel_test(set(), {(1, 1)})

    def test_core_not_adjacency(self):
        self.assertEqual(pixel_test({(8, 7), (9, 7)}, {(8, 7), (10, 7)}), (1, 1))
        self.assertEqual(level(1, 2, 1), 'paint-overlap')

    def test_fringe_only(self):
        self.assertEqual(level(0, 1, 1), 'antialias-overlap')
        self.assertEqual(level(0, 0, 1), 'adjacent-pixels')
        self.assertEqual(level(0, 0, 0), 'separate-at-this-resolution')

    def test_wrong_levels(self):
        with self.assertRaises(ValueError):
            level(2, 1, 0)

    def test_repeated_pair(self):
        for x in ([['a', 'b'], ['b', 'a']], [['a', 'c']], [['a', 'a']]):
            with self.assertRaises(ValueError):
                validate_pairs(x, {'a', 'b'})


if __name__ == '__main__':
    unittest.main()
