"""Transfer fixtures contain only invented data."""
from pathlib import Path
import json
import sys
import unittest

K=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(K/'scripts'))
from draw import render
from transfer import transfer


def example(key):
    return json.loads((K/'assets'/(key+'.json')).read_text(encoding='utf-8'))


def crossing():
    d=example('template')
    def l(pts):
        return ['l',pts,'none','#222222',1.2,[]]
    d['groups']=[
        ['a','node',[['t',20,20,'A',12,'serif',400,'#000000','start','normal']]],
        ['b','node',[['t',100,20,'B',12,'serif',400,'#000000','start','normal']]],
        ['c','node',[['t',20,100,'C',12,'serif',400,'#000000','start','normal']]],
        ['one-a','data',[l([[20,25],[95,90]]),l([[20,27],[95,92]])],'a','b'],
        ['two-b','undirected',[l([[95,25],[20,90]])],'b','c']]
    return d,dict(schema='portable-transfer/1',markers={},graphEdges=['one-a','two-b'])


class TransferReview(unittest.TestCase):
    def setUp(self):
        self.d=example('teaching')
        self.e=example('teaching-centers')

    def test_all_rows_and_trial(self):
        for spec in (self.d,example('trial')):
            q=transfer(spec,self.e)
            self.assertEqual((3,36,[]),(q['markerGroups'],q['expectedCenters'],q['centerMismatches']))

    def test_same_count_moved_sample(self):
        row=next(g[2] for g in self.d['groups'] if g[0]=='stream1')
        next(x for x in row if x[0]=='c')[1]+=.02
        q=transfer(self.d,self.e)
        self.assertEqual((1,'review'),(len(q['centerMismatches']),q['status']))

    def test_insertion_is_not_a_sample(self):
        row=next(g[2] for g in self.d['groups'] if g[0]=='stream2')
        line=next(x for x in row if x[0]=='l')
        line[1].insert(1,[120,240])
        self.assertFalse(transfer(self.d,self.e)['centerMismatches'])

    def test_order_and_count_are_independent(self):
        row=self.e['markers']['stream1']
        row[:2]=row[:2][::-1]
        row.pop()
        self.assertEqual(3,len(transfer(self.d,self.e)['centerMismatches']))

    def test_unknown_center_or_unbounded_value(self):
        self.e['markers']['stream3'][0][1]=float('nan')
        self.assertRaises(ValueError,transfer,self.d,self.e)
        self.e['markers']={'bad':[[3,4]]}
        self.assertRaises(ValueError,transfer,self.d,self.e)

    def test_classification_keeps_all_alerts(self):
        d,e=crossing()
        q=transfer(d,e)
        self.assertEqual((2,1,1,0,'review'),tuple(q[x] for x in
            ('primitiveAlerts','edgeGroupPairs','pairsWithSharedPorts','pairsOutsideGraph','status')))
        self.assertEqual(2,len(q['pairs'][0]['rawAlerts']))

    def test_no_graph_exception(self):
        d,e=crossing()
        e['graphEdges'].pop()
        self.assertEqual(1,transfer(d,e)['pairsOutsideGraph'])
        e['graphEdges'].append('absent')
        self.assertRaises(ValueError,transfer,d,e)

    def test_non_edges_do_not_qualify(self):
        d,e=crossing()
        e['graphEdges']=['a']
        self.assertRaises(ValueError,transfer,d,e)
        e['graphEdges']=[]
        self.assertRaises(ValueError,transfer,d,e)


if __name__=='__main__':
    unittest.main()
