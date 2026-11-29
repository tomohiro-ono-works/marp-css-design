import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from zizai_diagrams import compile_diagrams, export_pptx, DiagramError

ROOT=Path(__file__).parents[1]
SOURCE=(ROOT/'examples/gantt-reference.md').read_text(encoding='utf-8')
CSS=(ROOT/'examples/gantt-reference.css').read_text(encoding='utf-8')

def demo(source=SOURCE,css=CSS):
    return compile_diagrams(source,width=1376,height=450,css=css)[0]

class GanttStyleTests(unittest.TestCase):
    def test_fractional_positions(self):
        d=demo();p=d['periods'];n=d['nodes']
        self.assertAlmostEqual(n['gpu1']['x'],p['Y24Q3']['x']+p['Y24Q3']['w']*.05,places=2)
        self.assertAlmostEqual(n['gpu1']['x']+n['gpu1']['w'],p['Y25Q1']['x']+p['Y25Q1']['w']*.98,places=2)
        self.assertAlmostEqual(n['grant1']['x']+n['grant1']['w']/2,p['Y24Q1']['x']+p['Y24Q1']['w']*.78,places=2)
    def test_shapes_and_external_labels(self):
        d=demo();n=d['nodes'];self.assertEqual(n['gpu1']['kind'],'arrow');self.assertEqual(n['launch1']['kind'],'ellipse');self.assertEqual(n['grant1']['kind'],'rect')
        for key in ('launch1','grant1','grant2'):
            node=n[key];self.assertAlmostEqual(node['w'],node['h']);ts=[t for t in d['texts'] if t['name']==key]
            self.assertTrue(ts);self.assertTrue(all(t['y']>=node['y']+node['h'] for t in ts))
        self.assertEqual([t['text'] for t in d['texts'] if t['name']=='launch1'],['第1弾','ベアメタルシリーズ','提供開始'])
    def test_period_grid(self):
        d=demo();cells=[s for s in d['shapes'] if s['name'].startswith('Timeline cell ')]
        self.assertEqual(len(cells),56)
        self.assertEqual(sum(s['fill']=='FFF2F5' for s in cells),16)
        self.assertTrue(all(s['fill'] is None for s in cells if not s['name'].startswith('Timeline cell Y25')))
    def test_invalid_fraction_and_shape(self):
        for source,css in [(SOURCE.replace('Y24Q3:0.05','Y24Q3:1.2'),CSS),(SOURCE.replace('Y24Q3:0.05','Y24Q3:nan'),CSS),(SOURCE.replace('Y25Q1:0.98','Y24Q3:0.01'),CSS),(SOURCE.replace('Y25Q1:0.98','Y24Q3:0.05'),CSS),(SOURCE,CSS+'\nbar { shape: hexagon; }'),(SOURCE,CSS+'\nbar { background-opacity: 2; }')]:
            with self.subTest(source=source,css=css),self.assertRaises(DiagramError):demo(source,css)
    def test_native_pptx_style(self):
        d=demo(css=CSS+'\nbar.blue { opacity: 0.8; }')
        ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
        with TemporaryDirectory() as t:
            p=Path(t)/'gantt.pptx';export_pptx([d],p)
            with ZipFile(p) as z:r=ET.fromstring(z.read('ppt/slides/slide1.xml'))
        shapes=[s for s in r.findall('.//p:sp',ns) if s.find('./p:spPr/a:prstGeom',ns) is not None and s.find('./p:nvSpPr/p:cNvSpPr',ns).get('txBox')!='1']
        byname={s.find('./p:nvSpPr/p:cNvPr',ns).get('name'):s for s in shapes}
        self.assertEqual(byname['gpu2'].find('./p:spPr/a:prstGeom',ns).get('prst'),'rightArrow')
        self.assertEqual(byname['gpu2'].find('./p:spPr/a:ln/a:prstDash',ns).get('val'),'dash')
        self.assertEqual(byname['gpu2'].find('./p:spPr/a:solidFill/a:srgbClr/a:alpha',ns).get('val'),'38400')
        self.assertEqual(byname['gpu2'].find('./p:spPr/a:ln/a:solidFill/a:srgbClr/a:alpha',ns).get('val'),'80000')
        self.assertEqual(byname['launch1'].find('./p:spPr/a:prstGeom',ns).get('prst'),'ellipse')
        self.assertFalse(r.findall('.//p:pic',ns))
    def test_external_label_overlap_tracks(self):
        s=SOURCE.replace('Y25Q1:0.20','Y24Q2:0.1')
        d=demo(s);n=d['nodes'];self.assertNotEqual(n['grant1']['y'],n['grant2']['y'])
        first,second=sorted((n['grant1'],n['grant2']),key=lambda x:x['y'])
        texts=[t for t in d['texts'] if t['name']==first['name']]
        self.assertLessEqual(max(t['y']+t['h'] for t in texts),second['y'])

if __name__=='__main__':unittest.main()
