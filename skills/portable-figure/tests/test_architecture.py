import json
import sys
import unittest
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'assets'
sys.path.insert(0,str(ROOT/'scripts'))
from architecture import ENTRIES,check_layout,main,make,no_duplicates,review,semantics
from audit import css_review,frame_review,screen
from component_sums import check,precision
from event_paths import chart,field_tip

def sample(name):
    return json.loads((ASSETS/(name+'.json')).read_text(encoding='utf-8'))

class Graph(unittest.TestCase):
    def setUp(self):
        self.g=sample('network')
        self.d=sample('network-85')
        self.W=self.d['wires']
        self.B=self.d['boxes']
        self.n={n['id']:n for n in self.g['nodes']}
        self.e={n['id']:n for n in self.g['edges']}

    def rejects(self,why):
        with self.assertRaisesRegex(ValueError,why):
            check_layout(self.g,self.d)

    def test_profiles_have_identical_svg(self):
        for mm in (85,160,178):
            d=sample('network-'+str(mm))
            outcomes=[make(self.g,d,k)for k in ENTRIES]
            spec,inv,svg=outcomes[0]
            self.assertTrue(all(r==outcomes[0]for r in outcomes))
            self.assertEqual(svg,(ASSETS/f'network-{mm}.svg').read_bytes())
            doc=ET.fromstring(svg)
            self.assertTrue(any(x.tag.endswith('}text')for x in doc.iter()))
            self.assertFalse(any(x.tag.endswith('}image')for x in doc.iter()))
            self.assertEqual(7,len(inv['nodes']))
            self.assertEqual(8,len(inv['edges']))
            self.assertEqual(screen(spec,inv,svg)['screen'],'incomplete')

    def test_optional_json_schema(self):
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            self.skipTest('optional jsonschema unavailable')
        rules=json.loads((ROOT/'architecture.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator.check_schema(rules)
        checker=Draft202012Validator(rules)
        checker.validate(self.g)
        for mm in (85,160,178):
            checker.validate(sample('network-'+str(mm)))
        self.g['nodes'][0]['extra']=1
        self.assertFalse(checker.is_valid(self.g))

    def test_one_original_graph_at_all_sizes(self):
        data=[review(self.g,sample('network-'+str(mm)))for mm in (85,160,178)]
        for r in data:
            for item in r['ports']:item.pop('bends')
            r.pop('widthMM')
        self.assertEqual([data[0]]*3,data)

    def test_command_line(self):
        with TemporaryDirectory()as root:
            out=Path(root)/'new'
            main([str(ASSETS/'network.json'),str(ASSETS/'network-85.json'),'--entry','gpt','--out',str(out)])
            self.assertEqual((out/'figure.svg').read_bytes(),(ASSETS/'network-85.svg').read_bytes())
            data=json.loads((out/'review.json').read_text(encoding='utf-8'))
            self.assertEqual(review(self.g,self.d),data)
            self.assertEqual(data['status'],'manual review required')
            self.assertEqual(sum(p['lag'] for p in data['ports']),1)

    def test_projection_required(self):
        self.n['mix']['inputs']['start']='D × T'
        self.rejects('shape mismatch')

    def test_parallel_edges_need_separate_output_ports(self):
        self.e['direct']['from']=self.e['process']['from']
        self.rejects('fan-out')

    def test_no_unknown_shape(self):
        self.n['seed']['outputs']['value']='? × D'
        self.rejects('resolve shape')

    def test_direction(self):
        self.e['guide']['from']='mix.known'
        self.rejects('missing outputs port')

    def test_unbound_inputs(self):
        self.n['mix']['inputs']['other']='B'
        self.rejects('undriven input')

    def test_output_aliases(self):
        self.n['select']['outputs']['unneeded']='D'
        self.rejects('unconsumed output')

    def test_different_modes_still_need_separate_ports(self):
        self.e['initial']['mode']='infer'
        self.e['initial']['to']='select.teacher'
        self.rejects('two drivers')

    def test_zero_step_feedback_is_not_causal(self):
        self.e['reuse']['lag']=0
        self.rejects('delayed edge')

    def test_feedback_not_labeled_data(self):
        self.e['reuse']['kind']='data'
        self.rejects('delayed edge')

    def test_prune_each_mode_separately(self):
        self.e['reuse'].update(kind='data',lag=0,mode='infer')
        self.rejects('zero-lag cycle in infer')

    def test_train_truth_is_visible(self):
        self.n['prior']['label']=['Truth']
        self.rejects('show training only')

    def test_lag_n_is_visible(self):
        self.e['reuse']['lag']=2
        self.rejects('show lag 2')

    def test_train_truth_cannot_explain_inference_only(self):
        self.e['teaching']['mode']='infer'
        self.rejects('show inference only')

    def test_scope_has_repeat(self):
        self.g['scopes'][0]['copies']=13
        self.rejects('repeat count not printed')

    def test_repeat_and_ties_are_distinct(self):
        self.g['scopes'][0]['weights']='not-stated'
        self.rejects('state unknown sharing')

    def test_scope_members(self):
        self.g['scopes'][0]['members']=['mix','mix']
        self.rejects('unknown or repeated')

    def test_frozen_identity(self):
        self.g['nodes'][2]['id']=self.g['nodes'][1]['id']
        self.rejects('duplicate node')

    def test_colliding_boxes(self):
        self.B['seed']=list(self.B['prior'])
        self.rejects('boxes collide')

    def test_swap_endpoints(self):
        self.W['process'].reverse()
        self.rejects('not leaving source')

    def test_short_tail(self):
        p=self.W['initial'];p[-2][1]=p[-1][1]-3
        self.rejects('terminal arrow length')

    def test_reversal(self):
        x,y=self.W['process'][0]
        self.W['process'].insert(1,[x,y+7])
        self.rejects('redundant bend')

    def test_true_intersection(self):
        # Route guide around the outside then back into the side of Mix.
        # Its vertical leg cuts the delayed loop. No bridge is inferred.
        x,y=self.W['guide'][1]
        a,b,c,d=self.B['context']
        self.W['guide']=[[a+c,b+d/2],[236,b+d/2],[236,105],[x+8,105],[x+8,y],[x,y]]
        self.rejects('crossing')

    def test_moved_note(self):
        self.d['notes'][0]['x']=45
        self.d['notes'][0]['y']=80
        self.rejects('anchor inside')

    def test_box_frame_and_caption(self):
        frames={'box':['r',10,10,30,26,0,'#ffffff','#555555',.8,[]]}
        boxes={'label':[9,12,24,24],'foreign':[16,24,33,31]}
        self.assertEqual(frame_review(boxes,frames,[['label','box',1]],boxes),
                         ([['label','box']],[['foreign','box']]))

    def test_nominal_boxes_are_distinct_from_ink(self):
        spec={'groups':[['text','caption',[['t',5,10,'A'],['t',14,10,'B']]]]}
        data=[['item-text-1',0,0,12,10,'A'],['item-text-2',9,1,20,10,'B']]
        self.assertEqual(css_review(spec,None,data)['nominalOverlap'],[['item-text-1','item-text-2']])
        data[0][-1]='C'
        self.assertRaises(ValueError,css_review,spec,None,data)

    def test_no_repeated_json_keys(self):
        self.assertRaises(ValueError,no_duplicates,[('x',1),('x',2)])

class Components(unittest.TestCase):
    def setUp(self):
        self.d=sample('component-sums')
        self.g=self.d['groups'][0]
        self.rows=self.g['rows']

    def test_common_and_mixed_precision(self):
        r=check(self.d)
        self.assertEqual([r[k]for k in ('checked','exact','withinBound')],[3,1,3])
        self.assertEqual([],r['inconsistent'])

    def test_outside_last_place(self):
        self.rows[1]['total']='1.195'
        r=check(self.d)
        self.assertEqual(r['inconsistent'][0]['step'],2)

    def test_missing(self):
        self.rows[0]['components'].pop('offset')
        self.assertRaises(ValueError,check,self.d)

    def test_signed_component(self):
        self.rows[1]['components']['offset']='0.209'
        self.assertEqual(len(check(self.d)['inconsistent']),1)

    def test_non_decimal(self):
        for x in (True,1.4,'1e3','-','n/a','0.33%','1,200','3 (0.1)'):
            self.assertRaises(ValueError,precision,x)

    def test_keep_group_keys(self):
        self.d['groups'].append(deepcopy(self.g))
        self.assertRaises(ValueError,check,self.d)

    def test_gaps_are_not_zeros(self):
        self.rows[2]['step']=4
        self.assertRaises(ValueError,check,self.d)

    def test_step_rows(self):
        self.rows.pop()
        self.assertRaises(ValueError,check,self.d)


class Events(unittest.TestCase):
    def setUp(self):
        self.d=sample('event-pair')

    def test_three_physical_layouts(self):
        expected=sample('event-pair-truth')
        for mm in (85,160,178):
            a=chart(self.d,mm)
            self.assertFalse(screen(a.spec,expected,a.svg())['alerts'])
            self.assertEqual(1,len(set(a.svg(k)for k in ENTRIES)))
            for k in ('row0','row1'):
                items=next(g[2]for g in a.g if g[0]==k)
                self.assertEqual(6,sum(q[0]=='c'for q in items))
                self.assertEqual(1,sum(q[0]=='p'for q in items))
                first,second=items[:2]
                self.assertAlmostEqual(2*(first[1][1][0]-first[1][0][0]),second[1][1][0]-second[1][0][0])
                self.assertEqual(first[1][1][0],second[1][0][0])

    def test_zero_duration(self):
        self.d['time'][1]=0
        self.assertRaises(ValueError,chart,self.d,85)

    def test_not_enough_width(self):
        self.d['time'][1]=.01
        self.assertRaisesRegex(ValueError,'time.*too close',chart,self.d,85)

    def test_missing_is_not_hold(self):
        self.d['panels'][0]['before'][2]=None
        self.assertRaises(ValueError,chart,self.d,85)

    def test_hold_has_no_drift(self):
        self.d['panels'][0]['before'][1]=0
        self.assertRaisesRegex(ValueError,'held interval',chart,self.d,85)

    def test_no_hidden_small_jump(self):
        self.d['panels'][1]['before'][1]=.199
        self.assertRaisesRegex(ValueError,'too close',chart,self.d,85)

    def test_field_aspect_ratio(self):
        self.assertEqual(field_tip(lambda a:10*a,lambda b:100-4*b,2,3,2,.5),[(20,88),(25,84)])

if __name__=='__main__':unittest.main()
