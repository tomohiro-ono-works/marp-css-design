import tempfile, unittest
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
from zizai_diagrams import compile_diagrams, export_pptx, register_png, import_zip, DiagramError
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

SOURCE=':: graph bpmn\nnode A label="データ抽出" icon=bigquery\nnode B label="分析"\nA -> B\n:: graph bpmn'

class IconTests(unittest.TestCase):
    def test_register_layout_pptx(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); p=root/'test.png'; Image.new('RGBA',(80,40),(30,80,120,255)).save(p)
            d=root/'icons';register_png(p,'BigQuery',d)
            a=compile_diagrams(SOURCE,icon_dir=d)[0]; im=a['images'][0];n=a['nodes']['A']
            self.assertAlmostEqual(im['w']/im['h'],2,places=3)
            self.assertGreater(im['x'],n['x']);self.assertLess(im['x']+im['w'],n['x']+n['w'])
            label=next(x for x in a['texts'] if x['name']=='A');self.assertGreater(label['x'],im['x']+im['w'])
            self.assertEqual(len(a['connectors']),1)
            b=compile_diagrams(SOURCE,icon_dir=d,css='node icon {width: 48px;}')[0];self.assertGreater(b['images'][0]['w']/b['scale'],im['w']/a['scale'])
            out=root/'a.pptx';export_pptx([a],out);s=Presentation(out).slides[0]
            self.assertEqual(sum(x.shape_type==MSO_SHAPE_TYPE.PICTURE for x in s.shapes),1)
            self.assertTrue(any(x.shape_type==MSO_SHAPE_TYPE.AUTO_SHAPE for x in s.shapes))
    def test_missing(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(DiagramError,'未登録アイコン'):compile_diagrams(SOURCE.replace('icon=bigquery','icon=unknown.example'),icon_dir=t)
    def test_zip(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);p=r/'x.png';Image.new('RGBA',(30,30),(0,0,0,0)).save(p)
            z=r/'test.zip'
            with ZipFile(z,'w') as f:f.write(p,'sub/BigQuery.png');f.write(p,'sub/Cloud Storage.png')
            self.assertEqual(len(import_zip(z,r/'icons')),2);self.assertEqual(len(import_zip(z,r/'icons')),0)
            self.assertEqual(len(compile_diagrams(SOURCE,icon_dir=r/'icons')[0]['images']),1)

class SvgTests(unittest.TestCase):
    def test_svg_pptx(self):
        from zizai_diagrams import register_icon
        with tempfile.TemporaryDirectory() as t:
            r=Path(t); p=r/'x.svg'; raw=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 24"><rect width="48" height="24" fill="#176b9c"/></svg>';p.write_bytes(raw)
            d=r/'icons';register_icon(p,'bigquery',d)
            data=compile_diagrams(SOURCE,icon_dir=d);im=data[0]['images'][0];self.assertAlmostEqual(im['w']/im['h'],2)
            out=r/'test.pptx';export_pptx(data,out)
            with ZipFile(out) as z:
                names=[n for n in z.namelist() if n.endswith('.svg')];self.assertEqual(len(names),1);self.assertEqual(z.read(names[0]),raw)
                self.assertIn(b'svgBlip',z.read('ppt/slides/slide1.xml'))
                self.assertIn(b'image/svg+xml',z.read('[Content_Types].xml'))
            self.assertEqual(len(Presentation(out).slides),1)
    def test_svg_zip_priority(self):
        from zizai_diagrams import IconRegistry
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);p=r/'a.png';Image.new('RGBA',(100,100)).save(p);z=r/'a.zip'
            with ZipFile(z,'w') as f:
                f.write(p,'BigQuery.png');f.writestr('BigQuery.svg','<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"/>')
            d=r/'icons';import_zip(z,d);self.assertEqual(IconRegistry(d).get('bigquery')[0].suffix,'.svg')
    def test_external_rejected(self):
        from zizai_diagrams import register_icon
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);p=r/'a.svg';p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><use href="https://example.com/a.svg#x"/></svg>')
            with self.assertRaises(DiagramError):register_icon(p,'bigquery',r/'icons')
