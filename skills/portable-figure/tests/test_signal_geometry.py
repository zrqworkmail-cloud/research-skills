import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout,redirect_stderr

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'assets'
sys.path.insert(0,str(ROOT/'scripts'))
from draw import ENTRIES
from plate import Plate
from index_study import chart,ledger,main
from signal_geometry import fold,unfold,tiles,windows,gather,lag_mix,nested_pair,check_pair

class Maps(unittest.TestCase):
    def setUp(self):
        self.path=ASSETS/'index-example.json'
        self.d=json.loads(self.path.read_text(encoding='utf-8'))
        self.a=Plate(85,120,'Test','Fixture','Original','QA')

    def test_direct_source_identity(self):
        g=ledger(self.d)
        self.assertEqual(g['windows'],[[0,1,2],[2,3,4],[4,5,6],[6,7,8],[8,9,9]])
        self.assertEqual(g['beforeMask'],[[0,1],[2,3],[4,5],[6,7],[8,9]])
        self.assertEqual(g['phaseBySegment'],[[0,3,6,9],[1,4,7,None],[2,5,8,None]])

    def test_no_missing_or_extra_fields(self):
        self.d['phase']['label']='unknown'
        self.assertRaises(ValueError,ledger,self.d)

    def test_zero_based_option(self):
        self.d['origin']=0
        p,_=chart(self.d,85)
        self.assertIn('Source indices 0 to 9',p.svg().decode())
        self.assertIn('>0</text>',p.svg().decode())

    def test_no_hidden_overlap(self):
        self.assertRaisesRegex(ValueError,'visible',windows,10,4,2,0,[0])

    def test_no_hidden_replicated_tail(self):
        self.assertRaisesRegex(ValueError,'visible',windows,7,3,1,2,[6])

    def test_reject_orphans_and_boolean_dimensions(self):
        for data in ((True,1,1),(6,2,3),(6,3,2),(6,4,0),(4,2,1,2)):
            self.assertRaises(ValueError,windows,*data)

    def test_mask_bounds_and_uniqueness(self):
        for mask in ([False],[0,0],[0,1,2],[-1],[3]):
            self.assertRaises(ValueError,windows,6,2,2,0,mask)

    def test_no_tile_backdoor(self):
        self.assertRaisesRegex(ValueError,'outside',tiles,self.a,[[1,2],[2,3]],'data',0,5,70,15,[1])
        self.assertRaisesRegex(ValueError,'padding',tiles,self.a,[[0,1],[2,None]],'data',0,5,70,15,[1])

    def test_round_trip_both_directions(self):
        for n in range(1,29):
            for p in range(1,n+1):
                for down in (False,True):
                    rows=fold(n,p,phase_down=down)
                    self.assertEqual(list(range(n)),unfold(rows,n,p,phase_down=down))

    def test_intentional_empty_segment_is_not_dropped(self):
        self.assertEqual(fold(5,2,4),[[0,1],[2,3],[4,None],[None,None]])
        self.assertRaises(ValueError,unfold,fold(5,2,4),5,2)

    def test_column_major_is_not_row_major(self):
        self.assertRaises(ValueError,unfold,fold(9,3),9,3,None,True)

    def test_zero_is_not_padding(self):
        g=fold(7,3)
        g[-1][-1]=0
        self.assertRaises(ValueError,unfold,g,7,3)

    def test_boolean_identity(self):
        g=fold(8,4);g[0][0]=False
        self.assertRaises(ValueError,unfold,g,8,4)

    def test_first_and_last_index(self):
        self.assertEqual(gather(5,2),[2,3,4,0,1])
        self.assertEqual(gather(5,-1),[4,0,1,2,3])
        self.assertRaises(ValueError,gather,5,5)

    def test_sign_of_correlation_and_read(self):
        m=lag_mix([0,1,0,0],[2,0,0,1],[7,5,2,1],2)
        self.assertEqual(m['order'],[1,2])
        self.assertEqual(m['reads'],[[5,2,1,7],[2,1,7,5]])
        self.assertAlmostEqual(m['weights'][0],.7310585786300049)
        self.assertAlmostEqual(sum(m['weights']),1)
        self.assertAlmostEqual(m['merged'][0],4.193175735890015)

    def test_stable_softmax_and_tie(self):
        m=lag_mix([0,1,0],[2000,2000,-2000],[4,2,8],2)
        self.assertEqual(m['order'],[0,1])
        self.assertEqual(m['weights'],[.5,.5])
        self.assertEqual(m['merged'],[3,5,6])

    def test_no_silent_lag_resize(self):
        self.assertRaises(ValueError,lag_mix,[1,0],[1],[2,3],1)
        self.assertRaises(ValueError,lag_mix,[1,0],[1,False],[2,3],1)

    def test_outer_painted_first(self):
        nested_pair(self.a.block('hit'),32,35)
        self.assertTrue(check_pair(self.a.now))
        self.assertRaisesRegex(ValueError,'outer first',check_pair,list(reversed(self.a.now)))

    def test_nested_center_alignment(self):
        nested_pair(self.a.block('hit'),34,32)
        self.a.now[1][1]+=.1
        self.assertRaisesRegex(ValueError,'centers',check_pair,self.a.now)

    def test_no_oversized_inner(self):
        nested_pair(self.a.block('hit'),34,32)
        self.a.now[1][3]=2.8
        self.assertRaisesRegex(ValueError,'negative space',check_pair,self.a.now)

    def test_unreadable_grid_requires_reflow(self):
        self.assertRaisesRegex(ValueError,'split',tiles,self.a,[[9,10,11]],'data',0,5,20,13)

    def test_profiles_and_widths(self):
        for mm in (85,160,178):
            z,g=chart(self.d,mm)
            self.assertEqual(1,len({z.svg(k)for k in ENTRIES}))
            doc=ET.fromstring(z.svg())
            marks=[k.text for k in doc.iter() if k.tag.endswith('}text')]
            self.assertEqual(4,marks.count('M'))
            self.assertEqual(4,marks.count('10'))
            self.assertFalse(any(k.tag.endswith('}image') for k in doc.iter()))
            if mm==85:self.assertEqual(z.svg(),(ASSETS/'index-example-85.svg').read_bytes())

    def test_cli_is_offline_and_does_not_replace(self):
        with TemporaryDirectory()as td,redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            out=Path(td)/'panel'
            args=[str(self.path),'--mm','85','--out',str(out)]
            main(args)
            self.assertEqual(ledger(self.d),json.loads((out/'indices.json').read_text(encoding='utf-8')))
            self.assertRaises(SystemExit,main,args)
            self.assertEqual((out/'figure.svg').read_bytes(),(ASSETS/'index-example-85.svg').read_bytes())

class Scorecard(unittest.TestCase):
    def setUp(self):
        self.d=json.loads((ASSETS/'scorecard.json').read_text(encoding='utf-8'))
        from scorecard import tally
        self.tally=tally

    def test_any_both_and_ties(self):
        x=self.tally(self.d)
        self.assertEqual(x['denominator'],3)
        self.assertEqual(x['perMetric']['Loss'],dict(North=2,South=2))
        self.assertEqual(x['perMetric']['Correct'],dict(North=1,South=2))
        self.assertEqual(x['anyMetric'],dict(North=2,South=3))
        self.assertEqual(x['allMetrics'],dict(North=1,South=1))
        self.assertEqual(x['excluded'][0]['unavailable'],dict(South='timeout'))
        self.assertEqual(x['excluded'][1]['reason'],'summary')

    def test_do_not_count_a_row_twice(self):
        self.d['rows'].append(self.d['rows'][0])
        self.assertRaisesRegex(ValueError,'duplicate',self.tally,self.d)

    def test_no_metric_disappears(self):
        del self.d['rows'][2]['cells']['North']['values']['Loss']
        self.assertRaisesRegex(ValueError,'metric',self.tally,self.d)

    def test_failure_has_no_number(self):
        self.d['rows'][0]['cells']['North']['status']='failed'
        self.assertRaisesRegex(ValueError,'invented',self.tally,self.d)

    def test_split_cannot_be_redefined_for_a_single_row(self):
        self.d['rows'][0]['split']='train'
        self.assertRaisesRegex(ValueError,'field',self.tally,self.d)

    def test_no_undefined_tie_breaker(self):
        self.d['ties']='alphabetical'
        self.assertRaisesRegex(ValueError,'ties',self.tally,self.d)

    def test_no_zero_denominator(self):
        self.d['rows']=self.d['rows'][-2:]
        self.assertRaisesRegex(ValueError,'complete',self.tally,self.d)

    def test_decimals_not_invalid_floats(self):
        for v in (0.1,'NaN','1e4','42%','—',None):
            self.d['rows'][0]['cells']['South']['values']['Loss']=v
            self.assertRaisesRegex(ValueError,'decimal',self.tally,self.d)

if __name__=='__main__':unittest.main()
