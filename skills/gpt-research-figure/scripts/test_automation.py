#!/usr/bin/env python3
"""Regression checks for V2 composition; run without editing library files."""
import copy, hashlib, json, tempfile, unittest
from pathlib import Path
from xml.etree import ElementTree as E
from compose_figure import compose,ROOT,NS,seg_hit,box
from validate_figure import audit

class TestAutomation(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.out=Path(self.tmp.name)/'test.svg'
        self.r=json.loads((ROOT/'assets/examples/residual.json').read_text());self.a=json.loads((ROOT/'assets/examples/cross_attention.json').read_text())
    def tearDown(self):self.tmp.cleanup()
    def good(self,s):compose(s,self.out);r=audit(self.out);self.assertEqual(r['errors'],[],r);return r
    def reject(self,s,msg):
        with self.assertRaisesRegex((ValueError,KeyError),msg):compose(s,self.out)
    def edit(self,fn):
        m=self.out.with_suffix('.manifest.json');data=json.loads(m.read_text());tree=E.parse(self.out);fn(tree.getroot());tree.write(self.out,encoding='utf-8',xml_declaration=True);data['sha256']=hashlib.sha256(self.out.read_bytes()).hexdigest();m.write_text(json.dumps(data))
    def test_residual(self):self.good(self.r)
    def test_attention(self):self.good(self.a)
    def test_obstacle_avoidance(self):
        s={'title':'Obstacle test','nodes':[{'id':'src','label':'Source','x':12,'y':56,'w':50,'ports':[{'name':'out','x':50,'y':12,'direction':'out','kind':'tensor'}]},{'id':'block','label':'Obstacle','x':105,'y':48,'w':60,'h':40,'ports':[]},{'id':'dst','label':'Target','x':210,'y':56,'w':50,'ports':[{'name':'in','x':0,'y':12,'direction':'in','kind':'tensor'}]}],'edges':[{'src':'src.out','dst':'dst.in'}],'height_pt':126}
        self.good(s);m=json.loads(self.out.with_suffix('.manifest.json').read_text());pts=m['edges'][0]['points'];self.assertGreater(len(pts),2);self.assertFalse(any(seg_hit(a,b,box(m['nodes']['block'])) for a,b in zip(pts,pts[1:])))
    def test_deterministic(self):
        compose(self.r,self.out);first=self.out.read_bytes();compose(self.r,self.out);self.assertEqual(first,self.out.read_bytes())
    def test_shape_mismatch(self):self.r['nodes'][1]['shapes']['in']=['B','N',99];self.reject(self.r,'shape mismatch')
    def test_missing_q(self):self.a['edges'].pop(0);self.reject(self.a,'Unconnected input attn.Q')
    def test_duplicate_input(self):self.r['edges'].append(copy.deepcopy(self.r['edges'][0]));self.reject(self.r,'Multiple drivers')
    def test_reversed(self):self.r['edges'][0]={'src':'map.in','dst':'input.out'};self.reject(self.r,'Reversed edge')
    def test_wrong_kind(self):self.r['nodes'][-1]['ports'][0]['kind']='geometry';self.reject(self.r,'Incompatible port kinds')
    def test_node_collision(self):
        for n in self.r['nodes']:n.update(x=20,y=40)
        self.reject(self.r,'Node collision')
    def test_partial_placement(self):self.r['nodes'][0]['x']=20;self.reject(self.r,'Both x and y')
    def test_small_font(self):self.r['nodes'][-1]['size_pt']=5;self.reject(self.r,'Font too small')
    def test_small_canvas(self):self.r['width_pt']=90;self.reject(self.r,'outside canvas')
    def test_text_overflow(self):
        self.r['nodes'][-1].update(w=12,label='Extremely long output label');compose(self.r,self.out);self.assertTrue(any('Text overflow' in x for x in audit(self.out)['errors']))
    def test_off_palette(self):
        self.good(self.r);self.edit(lambda root:root.find('{'+NS+'}rect').set('fill','#FF00FF'));self.assertTrue(any('outside V2 palette' in x for x in audit(self.out)['errors']))
    def test_tamper(self):
        self.good(self.r);self.out.write_bytes(self.out.read_bytes()+b'\n');self.assertTrue(any('hash mismatch' in x for x in audit(self.out)['errors']))
    def test_changed_edge(self):
        self.good(self.r);self.edit(lambda root:next(root.iter('{'+NS+'}path')).set('d','M0 0 L10 0'));self.assertTrue(any('SVG path differs' in x for x in audit(self.out)['errors']))
    def test_caption_collision(self):
        self.good(self.r)
        def change(root):
            t=next(x for x in root if x.tag.endswith('}text'));t.set('x','0');t.set('y','1')
        self.edit(change);self.assertTrue(any('Text clipped' in x for x in audit(self.out)['errors']))
if __name__=='__main__':unittest.main(verbosity=2)
