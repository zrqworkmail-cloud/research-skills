from pathlib import Path
import importlib.util
import sys
import unittest
import json
import math
import xml.etree.ElementTree as ET
from copy import deepcopy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from draw import render, resolve, ENTRIES
from geometry import crosses, overlap, touches, tip, map_group, map_item, inside, path_samples
from audit import screen
from teaching import analyze,plate
from legacy_preflight import checklist

def asset(key):
    return json.loads((ROOT/'assets'/(key+'.json')).read_text(encoding='utf-8'))
def subset_report(doc):
    return checklist(doc.encode())['findings']
def badge(names):
    return {r['issue']for r in names}

class Corpus(unittest.TestCase):
    def setUp(self):
        self.d=asset('template');self.truth=asset('template-truth')
    def test_default_examples(self):
        for n in ('template','teaching','trial'):
            d=asset(n);svg=render(d)
            self.assertEqual(svg,(ROOT/'assets'/(n+'.svg')).read_bytes())
            self.assertFalse(screen(d,asset(n+'-truth'),svg)['alerts'])
    def test_entry_convergence(self):
        if not all((ROOT/'entrypoints'/(k+'.json')).is_file()for k in ENTRIES):
            self.skipTest('Optional adapters not installed')
        for d in [asset(k)for k in('template','teaching','trial')]:
            self.assertEqual(1,len({render(d,k)for k in ENTRIES}))
    def test_not_a_provider(self):
        self.assertFalse(resolve('generic')['providers'])
        self.assertRaises(ValueError,render,self.d,'unknown')
    def test_xml_escaping_and_stable_ids(self):
        label='A < B & C'
        self.d['groups'][1][2][0][3]=label
        root=ET.fromstring(render(self.d))
        self.assertEqual(root.find('.//{*}text').text,label)
        ids=[e.get('id')for e in root.iter()]
        self.assertFalse(None in ids)
        self.assertEqual(len(ids),len(set(ids)))
        self.assertFalse(root.findall('.//{*}image'))
    def test_unsupported_part(self):
        self.d['groups'][1][2][0][0]='raster'
        self.assertRaises(ValueError,render,self.d)
    def test_noncanonical_paint(self):
        for paint in ('white','#fff','none'):
            self.d['groups'][1][2][0][7]=paint
            self.assertRaises(ValueError,render,self.d)
    def test_nonfinite_and_negative(self):
        for x in (True,-1,0,float('nan'),float('inf')):
            self.d['mm']=x
            self.assertRaises(ValueError,render,self.d)
    def test_unresolved_target(self):
        self.d['groups'][2][-1]='gone'
        self.assertRaises(ValueError,render,self.d)
    def test_duplicate_group_rejected(self):
        self.d['groups'].append(self.d['groups'][0])
        self.assertRaises(ValueError,render,self.d)
    def test_role_reversal(self):
        self.d['groups'][2][-2:]=['map','in']
        out=screen(self.d,self.truth)
        self.assertIn('edgesMismatch',out['alerts'])
    def test_repeated_link(self):
        self.truth['edges'].append(self.truth['edges'][0])
        self.assertIn('edgesMismatch',screen(self.d,self.truth)['alerts'])
    def test_label_multiplicity(self):
        self.truth['labels'].append('Add')
        self.assertIn('labelsMismatch',screen(self.d,self.truth)['alerts'])
    def test_missing_measurement_is_not_success(self):
        self.assertEqual(screen(self.d,self.truth,render(self.d))['screen'],'incomplete')
    def test_edited_svg_not_equated_to_spec(self):
        self.assertRaises(ValueError,screen,self.d,self.truth,render(self.d).replace(b'Bypass',b'Else'))
    def test_type_reduction_is_independent(self):
        # A large-only check misses 18-unit labels at 85 mm on 720 design units.
        a=deepcopy(self.d);a['mm']=160;a['view']=[720,310];a['groups'][1][2][0][4]=18.
        l,s=screen(a,widths=[160,85])['proofs']
        self.assertFalse(l['bodyTooSmall'])
        self.assertTrue(s['bodyTooSmall'])
        self.assertAlmostEqual(s['bodyMinPt'],6.024,3)
        a['groups'][1][2][0][4]=21.6
        # Isolate a corrected type floor, not a statement about painted ink.
        for _,_,items,*_ in a['groups']:
            for t in items:
                if t[0]=='t':t[4]=max(t[4],21.6)
        l,s=screen(a,widths=[160,85])['proofs']
        self.assertAlmostEqual(s['bodyMinPt'],7.228,3)
        self.assertAlmostEqual(l['bodyMinPt'],13.606,3)
        self.assertFalse(s['bodyTooSmall'])
    def test_actual_bounds_vs_nominal(self):
        # Deliberately incomplete fake Ink CSV; never produces a clear proof.
        a=screen(self.d,self.truth,render(self.d),'item-in-2,0,0,20,15\nitem-map-2,5,5,45,20\n')
        self.assertIn('textOverlap',a['alerts'])
        self.assertIn('outsideCell',a['alerts'])
        self.assertIn('missingInk',a['alerts'])
    def test_rotated_text(self):
        self.d['groups'][1][2][0].append(90)
        self.assertIn(b'rotate(90',render(self.d))
        self.d['groups'][1][2][0][-1]=36
        self.assertRaises(ValueError,render,self.d)
    @unittest.skipUnless(importlib.util.find_spec('jsonschema'),'optional schema validation')
    def test_formal_contract(self):
        from jsonschema import Draft202012Validator
        s=json.loads((ROOT/'spec.schema.json').read_text(encoding='utf-8'));Draft202012Validator.check_schema(s)
        v=Draft202012Validator(s)
        for key in ('template','teaching','trial'):v.validate(asset(key))
    @unittest.skipUnless(all(importlib.util.find_spec(n) for n in ('scipy','PIL','numpy')),'optional raster metrics')
    def test_registered_ink_metrics(self):
        from compare import evaluate
        import numpy as np
        a=np.ones((200,200,3),np.float32);a[20:50,60:95]=0
        self.assertEqual(evaluate(a,a)['layoutProxy100'],100)
        moved=np.roll(a,65,axis=1)
        self.assertLess(evaluate(a,moved)['darkF1'],.02)
        self.assertRaises(ValueError,evaluate,a,a[:100])
        self.assertRaises(ValueError,evaluate,a,np.ones_like(a))

class Geometry(unittest.TestCase):
    def test_curve_and_terminal_tangent(self):
        points=[[0,0],[0,12],[25,12],[25,0]]
        line=list(path_samples(points))
        self.assertAlmostEqual(line[12][1],9)
        self.assertEqual(tip(points,4,2)[1],tip(points+[points[-1]],4,2)[1])
        self.assertRaises(ValueError,tip,[[1,1],[1,1]],4,2)
        self.assertRaises(ValueError,list,path_samples(points[:-1]))
    def test_proper_crossing_not_a_join(self):
        self.assertTrue(crosses((0,0),(4,4),(4,0),(0,4)))
        self.assertFalse(crosses((0,0),(4,4),(4,4),(4,1)))
    def test_dogleg_not_a_box(self):
        self.assertFalse(touches((0,0),(0,12),(2,2,8,8)))
        self.assertFalse(touches((0,12),(12,12),(2,2,8,8)))
        self.assertTrue(touches((0,0),(12,12),(2,2,8,8)))
        self.assertTrue(touches((0,8.1),(10,8.1),(2,2,8,8),.2))
    def test_filled_tip_can_hide_text(self):
        self.assertTrue(inside([2,3],[[0,0],[8,0],[0,8]]))
        self.assertFalse(overlap([2,0,4,4],[4,0,8,4]))
    def test_uniform_scaling(self):
        a=asset('template')['groups'][4];b=map_group(a,3,4,2)
        self.assertEqual(b[2][0][-1],[16,12]);self.assertEqual(b[2][0][-2],5.2)
        self.assertEqual(b[-2:],a[-2:]);self.assertNotEqual(a,b)
        self.assertRaises(ValueError,map_item,a[2][0],0,0,-1)

class Teaching(unittest.TestCase):
    def test_irregular_cut_geometry(self):
        fixture=asset('cuts');xs,rows=analyze(fixture)
        self.assertEqual([r['automatic']for r in rows],[3,8,5])
        # Independent expected time midpoints, not counts at equally spaced positions.
        for j,mid in enumerate((2.5,10.5,6.0)):
            self.assertAlmostEqual(rows[j]['automaticX'],104+535*mid/17)
            self.assertAlmostEqual(rows[j]['jump'],[.73,.65,.55][j])
    def test_flat_shared_projection(self):
        fixture=asset('cuts')
        d=plate(fixture);nodes={q[0]:q for q in d['groups']}
        common=[104+535*t/17 for t in fixture['times']]
        for i in (1,2,3):
            row=nodes['stream'+str(i)][2]
            coords=row[3][1]
            self.assertEqual([p[0]for p in coords],common)
            self.assertEqual([q[1]for q in row if q[0]=='c'],common)
            line=nodes['auto'+str(i)][2][0][1]
            self.assertEqual(line[0][0],line[1][0])
            self.assertLess(line[0][1],line[1][1])
            self.assertEqual(line[1][1]-line[0][1],68)
            self.assertGreater(line[0][1],row[0][2])
            self.assertLess(line[1][1],row[0][2]+row[0][4])
        self.assertNotIn(b'transform=',render(d))
    def test_every_trial_preserves_real_points_and_choice(self):
        fixture=asset('cuts');d=plate(fixture)
        base={b[0]:b for b in d['groups']}
        for k in range(1,len(fixture['times'])):
            changed=plate(fixture,k)
            observed={b[0]:b for b in changed['groups']}
            for j in (1,2,3):
                for key in ('auto','stream'):
                    self.assertEqual(observed[key+str(j)],base[key+str(j)])
                pts=observed['stream'+str(j)][2][3][1]
                tip=observed['trial'+str(j)][2][0][1][0]
                self.assertAlmostEqual(tip[0],(pts[k-1][0]+pts[k][0])/2)
            self.assertEqual(len(ET.fromstring(render(changed)).findall('.//{*}circle')),36)
        self.assertEqual(render(plate(fixture)),render(d))
    def test_bad_indices_and_time(self):
        a=asset('cuts')
        for k in (-1,0,True,12):self.assertRaises(ValueError,plate,a,k)
        a['times'][2]=a['times'][1];self.assertRaises(ValueError,analyze,a)
    def test_tie_and_flat_series(self):
        a=asset('cuts');a['channels'][0]['values']=[0,1,0]+[0]*9
        self.assertEqual(analyze(a)[1][0]['automatic'],1)
        a['channels'][0]['values']=[.5]*12
        self.assertRaises(ValueError,analyze,a)
    def test_aggregate_readonly_preflight(self):
        findings=subset_report('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#fff" stroke="white"/><path d="M 1 0 L 2 1"/><text>X</text></svg>')
        self.assertTrue({'kind','evidence','source','stable-id','element','paint','type','label','view','dimension'}<=badge(findings))
        self.assertEqual(len([f for f in findings if f['issue']=='paint']),2)
        self.assertRaises(ValueError,subset_report,'<!-- test --><svg/>')

if __name__=='__main__':unittest.main()
