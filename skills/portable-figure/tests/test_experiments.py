"""Observable numerical, archival, and geometric invariants. Standard library only."""
import copy,csv,io,json,math,os,pathlib,sys,subprocess,tempfile,unittest,xml.etree.ElementTree as E
from statistics import mean,stdev
from itertools import combinations
P=pathlib.Path
CORE=P(__file__).resolve().parents[1]
sys.path.insert(0,str(CORE/'scripts'))
from blank_ledger import toy,blank
from evidence import *
from experiments import generate,diagnostics,dump
from diagnostics import calibration,segments,compare_pair,checked_bar_domain,consistency,loss,thermal
from ledger_views import profile,grid,paired,costs,sheets
from panel_designs import efficiency,candidates,swarm
from draw import render,ENTRIES
from plate import *
def ex():return strict_load((CORE/'assets'/'diagnostics-example.json').read_text(encoding='utf-8'))
def mark(a,k):return next(g[2]for g in a.g if g[0]==k)
class Runs(unittest.TestCase):
    def setUp(self):
        self.d=toy();self.res=summarize(self.d)
        self.x=self.res['metrics']['MSE']
    def test_t_quantiles(self):
        for df,q in [(1,12.706204736),(2,4.302652730),(4,2.776445105),(10,2.228138852),(29,2.045229642),(99,1.984216952),(499,1.964729390)]:
            self.assertAlmostEqual(t95(df),q,places=6)
    def test_hand_numbers(self):
        r=describe([1,2,3],3,True)
        self.assertEqual(r['mean'],2)
        self.assertEqual(r['sd'],1)
        self.assertAlmostEqual(r['interval'][0],2-4.302652730/math.sqrt(3),places=6)
    def test_n1_incomplete_constant(self):
        for v,n,k in [([1],1,'single-fit'),([1,1],2,'constant-differences'),([2,3],3,'incomplete')]:
            r=describe(v,n,True)
            self.assertIsNone(r['interval']);self.assertEqual(r['reason'],k)
        self.assertIsNone(describe([2],1)['sd'])
        self.assertIsNone(describe([],3)['mean'])
    def test_known_pair(self):
        self.assertAlmostEqual(self.x['96']['paired']['Joint']['mean'],.0406)
        self.assertTrue(self.x['96']['paired']['Joint']['interval'][0]>0)
        self.assertLess(self.x['336']['paired']['Joint']['mean'],0)
    def test_sign_higher_is_better(self):
        self.d['metrics'][0]={'id':'Accuracy','direction':'max','unit':'fraction','decimals':3}
        for s in self.d['scores']:
            s['values']['Accuracy']=s['values'].pop('MSE')
        self.assertAlmostEqual(summarize(self.d)['metrics']['Accuracy']['96']['paired']['Joint']['mean'],-.0406)
    def test_macro_not_n_times_h(self):
        self.assertEqual(self.x['macro']['paired']['Joint']['n'],5)
        self.assertEqual(self.x['macro']['paired']['NoMix']['seeds'],[13,37,43,53])
        self.assertEqual(self.x['macro']['scores']['NoMix']['n'],4)
        self.assertIsNone(self.x['macro']['paired']['NoMix']['interval'])
        self.assertAlmostEqual(self.x['macro']['scores']['Base']['mean'],.3645)
        self.assertEqual(self.x['192']['rank1'],[])
    def test_actual_pairs_not_difference_of_marginals(self):
        z=self.x['192']
        self.assertNotAlmostEqual(z['paired']['NoMix']['mean'],z['scores']['Base']['mean']-z['scores']['NoMix']['mean'])
        self.assertAlmostEqual(z['paired']['NoMix']['mean'],-.03275)
    def test_permutations(self):
        self.d['scores'].reverse();self.d['costs'].sort(key=lambda z:z['method'])
        self.assertEqual(self.x,summarize(self.d)['metrics']['MSE'])
    def test_no_black_box_selection(self):
        for k,v in [('split','mixed'),('fitSpace','test'),('selection','test'),('seedMeaning','decode'),('metricSpace','mixed'),('reduction','unknown')]:
            f=copy.deepcopy(self.d);f['protocol'][k]=v
            with self.assertRaises(ValueError):validate(f)
    def test_unknown_or_concealed_metric(self):
        for fn in [lambda r:r['values'].pop('MAE'),lambda r:r['values'].update(hidden=.32),lambda r:r.update(extra=12),lambda r:r.update(protocol='other'),lambda r:r.update(seed=13.0)]:
            f=copy.deepcopy(self.d);fn(f['scores'][0])
            with self.assertRaises(ValueError):validate(f)
    def test_no_tuning_test(self):
        self.d['protocol']['selection']='test'
        with self.assertRaises(ValueError):summarize(self.d)
    def test_same_run_rejected_even_if_method_differs(self):
        self.d['scores'][-1]['run']=self.d['scores'][0]['run']
        with self.assertRaises(ValueError):summarize(self.d)
    def test_failure_not_zero(self):
        next(s for s in self.d['scores']if s['status']=='failed')['values']['MAE']=0
        with self.assertRaises(ValueError):validate(self.d)
    def test_omitted_or_repeated_records(self):
        for v in ('pop','twice','duplicate','seed'):
            f=copy.deepcopy(self.d)
            if v=='pop':f['scores'].pop()
            elif v=='twice':f['scores'].append(f['scores'][0])
            elif v=='duplicate':f['scores'][-1]=f['scores'][0]
            else:f['seeds'][0]=f['seeds'][1]
            with self.assertRaises(ValueError):validate(f)
    def test_no_nan_boolean_negative(self):
        for val in (True,float('nan'),float('inf'),-1,'0.4'):
            self.d['scores'][0]['values']['MSE']=val
            with self.assertRaises(ValueError):validate(self.d)
    def test_duplicate_keys_invalid(self):
        for v in ('{"h":1,"h":1}','{"b":NaN}'):
            with self.assertRaises(ValueError):strict_load(v)
    def test_units_and_directions(self):
        self.d['metrics'][1]['direction']='max'
        with self.assertRaises(ValueError):validate(self.d)
    def test_descriptive_opt_out(self):
        self.d['inference'].update(mode='descriptive',normalDifferences=False)
        self.assertIsNone(summarize(self.d)['metrics']['MAE']['96']['paired']['Joint']['interval'])
        self.d['inference']['mode']='paired-t95'
        with self.assertRaises(ValueError):validate(self.d)
    def test_cost_axis_confounds(self):
        for edit in [lambda d:d['hardware'].update(sync=False),lambda d:d['hardware'].update(warmup=0),
                     lambda d:d['costs'][0].update(hardware='other'),lambda d:d['costs'][0]['elapsedMs'].pop(),
                     lambda d:d['hardware'].update(timing='throughput'),lambda d:d['costs'][0].update(peakMiB=0)]:
            d=copy.deepcopy(self.d);edit(d)
            with self.assertRaises(ValueError):validate(d)
    def test_front(self):
        self.assertEqual(set(self.res['cost']['MSE']['front']),{'Base','Joint'})
        a=[('a',1,.8),('b',1,.8),('c',3,.89),('d',5,.65)]
        self.assertEqual(pareto(a,'max'),['a','b','c'])
        self.assertEqual(pareto(a,'min'),['a','b','d'])
    def test_ties(self):
        for row in self.d['scores']:
            if row['method']=='Joint'and row['horizon']==96:
                base=next(i for i in self.d['scores']if i['method']=='Base' and i['seed']==row['seed']and i['horizon']==96)
                row['values']['MSE']=base['values']['MSE']-.00006
        q=summarize(self.d)['metrics']['MSE']['96']
        self.assertEqual(q['rank1'],['Joint'])
        self.assertEqual(q['tiesAtPrint'],['Base'])
    def test_csv_tex(self):
        x=sheets(self.d,self.res)
        rows=list(csv.DictReader(io.StringIO(x['summary.csv'])))
        self.assertEqual(len(rows),30)
        self.assertEqual({r['metric']for r in rows},{'MSE','MAE'})
        self.assertEqual(len([r for r in rows if r['status']=='F']),4)
        self.assertNotIn('nan', x['MSE.tex'].lower())
        self.assertIn('0.363 F',x['MSE.tex'])
        self.assertIn('0.010',x['MSE.tex'])
    def test_chart_missing_means_no_bridge(self):
        p=profile(self.d,self.res,self.d['metrics'][0],85)
        self.assertEqual(len(mark(p,'curve2')),1)
        xx=mark(p,'curve2')[0][1][0][0]
        self.assertGreater(xx,50)
        self.assertEqual(len(mark(p,'curve0')),3)
    def test_coincident_marks_never_hidden(self):
        for row in self.d['scores']:
            if row['horizon']==96:row['values']['MSE']=.4
        out,skip=generate(self.d,[85])
        self.assertIn('85mm/MSE-horizons',skip)
        self.assertNotIn('85mm/MSE-horizons.svg',out)
        self.assertIn('MSE.tex',out)
    def test_no_missing_equipment_pareto(self):
        self.d.update(hardware=None,costs=[])
        out,skip=generate(self.d,[85]);self.assertNotIn('85mm/MSE-cost.svg',out)
        self.assertIn('85mm/MSE-cost',skip)
    def test_no_blank_as_results(self):
        with self.assertRaises(ValueError):validate(blank())
    def test_raw_replication(self):
        self.assertEqual(toy(),strict_load((CORE/'assets/run-example.json').read_text()))
    def test_entry_replay(self):
        files=None
        if not all((CORE/'entrypoints'/(k+'.json')).exists()for k in ENTRIES):
            self.skipTest('entry profiles absent')
        for entry in ENTRIES:
            pkg,miss=generate(self.d,[85,160,178],entry,True)
            self.assertFalse(miss)
            diag,s=diagnostics(ex(),[85,160,178],entry)
            self.assertFalse(s)
            native={k:v for k,v in [*pkg.items(),*diag.items()]if k.endswith('.svg')}
            self.assertEqual(len(native),39)
            if files is not None:self.assertEqual(native,files)
            files=native
    def test_cli_reject_overwrite(self):
        with tempfile.TemporaryDirectory()as td:
            dest=P(td)/'plate'
            cmd=[sys.executable,'-B','scripts/experiments.py','assets/run-example.json','--out',str(dest),'--mm','85']
            self.assertEqual(subprocess.run(cmd,cwd=CORE,capture_output=True).returncode,0)
            (dest/'summary.json').write_text('keep')
            self.assertNotEqual(subprocess.run(cmd,cwd=CORE,capture_output=True).returncode,0)
            self.assertEqual((dest/'summary.json').read_text(),'keep')

class Components(unittest.TestCase):
    def test_crisp_edges_and_opaque_cell_topology(self):
        a=Plate(85,85,'Test','Artificial','Original','No paper source')
        a.block('rows').label(1,10,'Row');tile_band(a,'row',8,15,40,8,['#172626','#206373','#17787C','#319AAA'])
        x=E.fromstring(a.svg());g=next(n for n in x if n.get('id')=='group-row')
        self.assertEqual(g.get('shape-rendering'),'crispEdges')
        self.assertEqual([float(n.get('x'))for n in g],[8,18,28,38])
        self.assertEqual(len(g),4)
        self.assertEqual([float(n.get('width'))for n in g],[10]*4)
    def test_no_cell_undercoat_for_gap(self):
        a=Plate(85,85,'Test','Artificial','Original','No paper source')
        with self.assertRaises(ValueError):tile_band(a,'bad',4,12,80,9,['#125577','none'])
    def test_alpha_only_on_stroke(self):
        a=Plate(85,85,'X','x','x','x')
        a.block('data').label(3,5,'x').line(3,8,45,8,'#12334433')
        self.assertIn(b'stroke-opacity="0.2"',a.svg())
        for v in ('#12334400','#abc','none'):
            a.now[-1][-3]=v
            with self.assertRaises(ValueError):a.svg()
        a.now[-1][-3]=BLUE;a.now[0][7]='#00000033'
        with self.assertRaises(ValueError):a.svg()
    def test_source_conflict(self):
        issue=consistency({'header':'B','note':'A','caption':'A'})
        self.assertIsNone(issue['value'])
        self.assertEqual(issue['state'],'source-conflict')
        self.assertEqual(consistency({'a':'a','b':'a'})['value'],'a')
    def test_pair_reference_by_key(self):
        a=[{'key':'a','value':4},{'key':'b','value':8}]
        b=[{'key':'b','value':9},{'key':'a','value':0}]
        z=compare_pair(a,b)
        self.assertEqual([q['signed']for q in z],[4,-1]);self.assertEqual([q['absolute']for q in z],[4,1])
        b[1]['value']=None
        self.assertIsNone(compare_pair(a,b)[0]['signed'])
        with self.assertRaises(ValueError):compare_pair(a,b[:-1])
    def test_zero_axis(self):
        for a,b,v in [(1,5,[2]),(-4,-1,[-2]),(-1,1,[2])]:
            with self.assertRaises(ValueError):checked_bar_domain(a,b,v)
    def test_train_validation(self):
        p=loss(ex(),85)
        self.assertEqual([len(q[1])for q in mark(p,'validation')if q[0]=='l'],[5,4])
        d=ex();d['losses']['test']=[0]*10
        with self.assertRaises(ValueError):calibration(d)
    def test_hole(self):
        self.assertEqual(segments([None,2,3,None,5,None,None]),[[2,3],[5]])
    def test_never_per_panel_scale_if_advertised_as_shared(self):
        d=ex();d['matrices']['panels'][1]['range']=[0,2]
        with self.assertRaises(ValueError):thermal(d,85)
        d['matrices']['mode']='separate'
        self.assertIn(b'Local scale',thermal(d,85).svg())
    def test_na_heat(self):
        d=ex()
        self.assertEqual(sum(z[0]=='t'and z[3]=='NA'for _,_,g,*_ in thermal(d,85).g for z in g),1)
        d['matrices']['panels'][1]['matrix'][0][0]=2
        with self.assertRaises(ValueError):thermal(d,85)
    def test_swarm_y_exact(self):
        vals=[.3,.4,.3,.29,.31,.4]
        p=swarm(vals,lambda v:100*v,2.,20)
        self.assertEqual([v[1]for v in p],[100*v for v in vals])
        self.assertTrue(all(math.dist(a,b)>=1.99999 for a,b in combinations(p,2)))
        with self.assertRaises(ValueError):swarm([.1]*300,lambda v:v,3,6)
    def test_swarm_denominators(self):
        p,d=candidates(85)
        self.assertEqual(sum(v['n']for v in d['panels']),400)
        self.assertEqual(d['independentFitsPerGroup'],1)
        self.assertTrue(all(item['maxShiftY']==0 for item in d['panels']))
    def test_efficiency_ledger(self):
        for w in (85,160,178):
            p,d=efficiency(w)
            self.assertEqual(len(d['panels']),18)
            self.assertTrue(all(it['n']==15 and it['minimumGap']>3.6 for it in d['panels']))
            self.assertTrue(all(z['values'][1]<=z['values'][0] for z in d['rows']))
    def test_type_contrast(self):
        self.assertTrue(all(contrast(c,PAPER)>=4.5 for c in (INK,BLUE,MUTED,TEAL,GRAPE,RUST)))
        for i in range(256):
            c=blend('#EEF4F8','#183F62',i/255)
            self.assertGreaterEqual(contrast(c,ink_on(c)),4.5)
if __name__=='__main__':unittest.main()
