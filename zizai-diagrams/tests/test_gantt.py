import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from zizai_diagrams import compile_diagrams, export_pptx, DiagramError

SOURCE=(Path(__file__).parents[1]/'examples/gantt.md').read_text(encoding='utf-8')
ALL=(Path(__file__).parents[1]/'examples/all-diagrams.md').read_text(encoding='utf-8')

class GanttTests(unittest.TestCase):
    def test_sibling_ratios(self):
        d=compile_diagrams(SOURCE)[0];p=d['periods']
        self.assertAlmostEqual(p['P01']['w'],p['P02']['w'],places=2)
        self.assertAlmostEqual(p['P03']['w']/p['P01']['w'],1.5,places=3)
        self.assertAlmostEqual(p['P02_2']['w']/p['P02_1']['w'],2,places=3)
        self.assertAlmostEqual(sum(p[f'P01_{i}']['w'] for i in range(1,5)),p['P01']['w'],places=2)
        self.assertNotEqual(p['P01_1']['w'],p['P02_1']['w'])
    def test_bar_bounds_inclusive(self):
        d=compile_diagrams(SOURCE)[0];p=d['periods']
        for b in d['nodes'].values():
            self.assertAlmostEqual(b['x'],p[b['attrs']['start']]['x'],places=2)
            e=p[b['attrs']['end']];self.assertAlmostEqual(b['x']+b['w'],e['x']+e['w'],places=2)
        self.assertEqual(d['connectors'],[])
    def test_lanes_and_overlap(self):
        d=compile_diagrams(SOURCE)[0];n=d['nodes']
        self.assertEqual(n['C']['y'],n['D']['y'])
        self.assertLessEqual(n['E']['y']+n['E']['h'],n['F']['y'])
    def test_icons_css_origin(self):
        d=compile_diagrams(SOURCE,width=1000,height=500,origin=(20,30),css='bar.important { background-color: #ff0000; }')[0]
        self.assertEqual(d['nodes']['C']['fill'],'FF0000')
        self.assertEqual({i['icon'] for i in d['images']},{'gcp.bigquery','python'})
        for s in d['shapes']:
            self.assertGreaterEqual(s['x'],20);self.assertGreaterEqual(s['y'],30)
            self.assertLessEqual(s['x']+s['w'],1020.01);self.assertLessEqual(s['y']+s['h'],530.01)
    def test_invalid(self):
        for source in [SOURCE.replace('weight=1','weight=0',1),SOURCE.replace('weight=1','weight=nan',1),SOURCE.replace('start=P01_1','start=UNKNOWN'),SOURCE.replace('start=P01_1','start=P03'),SOURCE.replace('bar A','arrow A'),SOURCE.replace('period P01_2','period P01_1',1),SOURCE.replace('bar A label="仕様策定"','bar A')]:
            with self.subTest(source=source),self.assertRaises(DiagramError):compile_diagrams(source)
    def test_parent_without_children(self):
        s=''':: graph gantt
::: period P1 label="2026"
:::
::: period P2 label="2027"
period P2a label="上期"
period P2b label="下期"
:::
::: lane L label="開発"
bar A label="作業" start=P1 end=P2a
:::
:: graph gantt'''
        d=compile_diagrams(s)[0];p=d['periods'];self.assertGreater(p['P1']['h'],p['P2']['h']);self.assertAlmostEqual(p['P1']['w'],p['P2']['w'],places=2)
    def test_three_native_slides(self):
        ds=compile_diagrams(ALL);self.assertEqual([d['type'] for d in ds],['swimlane','bpmn','gantt'])
        with TemporaryDirectory() as t:
            f=Path(t)/'out.pptx';export_pptx(ds,f)
            with ZipFile(f) as z:
                ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
                r=ET.fromstring(z.read('ppt/slides/slide3.xml'))
                self.assertTrue(r.findall('.//p:sp',ns));self.assertFalse(r.findall('.//p:cxnSp',ns));self.assertEqual(len(r.findall('.//p:pic',ns)),2)
                self.assertEqual(len([n for n in z.namelist() if n.endswith('.svg')]),2)

if __name__=='__main__': unittest.main()
