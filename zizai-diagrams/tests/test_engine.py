import unittest, tempfile, json
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from zizai_diagrams import compile_diagrams, export_pptx, DiagramError, parse

SOURCE=(Path(__file__).parents[1]/'examples'/'workflow.md').read_text(encoding='utf-8')

class EngineTests(unittest.TestCase):
    def test_ports_and_collision(self):
        for d in compile_diagrams(SOURCE):
            for e in d['connectors']:
                a,b=d['nodes'][e['source']],d['nodes'][e['target']];p=e['points']
                self.assertAlmostEqual(p[0][0],a['x']+a['w'],places=2)
                self.assertAlmostEqual(p[-1][0],b['x'],places=2)
                self.assertAlmostEqual(p[0][1],a['y']+a['h']/2,places=2)
                self.assertAlmostEqual(p[-1][1],b['y']+b['h']/2,places=2)
                self.assertGreater(p[1][0],p[0][0]);self.assertGreater(p[-1][0],p[-2][0])
                for (x,y),(u,v) in zip(p,p[1:]):
                    self.assertTrue(x==u or y==v)
                    for n in d['nodes'].values():
                        if y==v and n['y']+.01<y<n['y']+n['h']-.01:self.assertFalse(min(x,u)<n['x']+n['w']-.01 and max(x,u)>n['x']+.01)
                        if x==u and n['x']+.01<x<n['x']+n['w']-.01:self.assertFalse(min(y,v)<n['y']+n['h']-.01 and max(y,v)>n['y']+.01)
    def test_order_and_feedback(self):
        a,b=compile_diagrams(SOURCE)
        self.assertGreater(a['nodes']['T06']['x'],a['nodes']['T05']['x'])
        self.assertEqual(a['nodes']['T01']['y'],a['nodes']['T06']['y'])
        self.assertTrue(next(e for e in b['connectors'] if e['source']=='D04')['feedback'])
        self.assertGreater(b['nodes']['D04']['y'],b['nodes']['D05']['y'])
    def test_arrow_in_quotes(self):
        s=':: graph bpmn\nnode X label="A -> B"\nnode Y label="test"\nX->Y\n:: graph bpmn'
        g=parse(s)[0];self.assertEqual(g.nodes['X'].attrs['label'],'A -> B');self.assertEqual(len(g.edges),1)
    def test_invalid(self):
        for s in [':: graph bpmn\nnode X\nX -> Y\n:: graph bpmn',':: graph swimlane\nnode X\n:: graph swimlane',':: graph bpmn\nnode X\nnode X\n:: graph bpmn']:
            with self.assertRaises(DiagramError):compile_diagrams(s)
        with self.assertRaises(DiagramError):compile_diagrams(SOURCE,css='node { transform: rotate(2deg); }')
    def test_css(self):
        d=compile_diagrams(SOURCE,css=':root { --custom: #ff0000; } graph.swimlane > lane node.important { background-color: var(--custom); }')[0]
        self.assertEqual(d['nodes']['T03']['fill'],'FF0000')
    def test_pptx_native(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'out.pptx';export_pptx(compile_diagrams(SOURCE),f)
            with ZipFile(f) as z:
                ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
                for i in (1,2):
                    r=ET.fromstring(z.read(f'ppt/slides/slide{i}.xml'));self.assertTrue(r.findall('.//p:sp',ns));self.assertTrue(r.findall('.//p:cxnSp',ns));self.assertFalse(r.findall('.//p:pic',ns));self.assertTrue(r.findall('.//a:tailEnd',ns))
    def test_parallel_and_self_loop(self):
        s=''':: graph bpmn
start S
parallel P
node A
node B
parallel J
end E
S -> P
P -> A -> J
P -> B -> J
J -> E
B -> B
:: graph bpmn'''
        d=compile_diagrams(s)[0];self.assertEqual(d['nodes']['A']['rank'],d['nodes']['B']['rank']);self.assertNotEqual(d['nodes']['A']['y'],d['nodes']['B']['y'])
        self.assertTrue(next(e for e in d['connectors'] if e['source']==e['target'])['feedback'])

if __name__=='__main__':unittest.main()
