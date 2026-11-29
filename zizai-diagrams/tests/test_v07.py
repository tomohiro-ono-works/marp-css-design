import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from zizai_diagrams import compile_diagrams, export_pptx, DiagramError

ROOT=Path(__file__).parents[1]
class NewFeatures(unittest.TestCase):
    def test_table_styles(self):
        src=(ROOT/'examples/tables.md').read_text(encoding='utf-8');a,b,c=compile_diagrams(src)
        self.assertEqual([x['type'] for x in (a,b,c)],['table']*3)
        self.assertEqual(len(a['images']),3)
        self.assertTrue(any(x['name'].endswith('bottom') for x in b['shapes']))
        cells={x['name']:x for x in c['shapes']}
        self.assertEqual(cells['Table R2C1']['fill'],'EDF1F5')
        self.assertGreater(cells['Table R2C1']['h'],cells['Table R2C2']['h'])
        self.assertEqual(cells['Table R1C2']['w'],cells['Table R2C2']['w']+cells['Table R2C3']['w'])
    def test_marker_and_external_icons(self):
        source=''':: graph gantt
::: period P label="年"
period A label="上期"
period B label="下期"
:::
::: lane L label="業務"
bar A1 label="円" start=A:0.3 end=A:0.3 class=round icon=gcp.bigquery
bar A2 label="四角" start=B:0.6 end=B:0.6 class=square icon=ms.excel
bar A3 label="上" start=A end=B class=top icon=ms.ppt
bar A4 label="下" start=A end=B class=bottom icon=slack
:::
:: graph gantt'''
        css='bar.round {shape:circle; height:14px; label-position:bottom;} bar.square {shape:square; height:14px; label-position:top;} bar.top {label-position:top;} bar.bottom {label-position:bottom;}'
        d=compile_diagrams(source,css=css)[0];self.assertEqual(len(d['images']),4)
        for im in d['images']:
            node=d['nodes'][im['node']]
            self.assertTrue(im['y']+im['h']<=node['y']+.01 or im['y']>=node['y']+node['h']-.01)
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'x.pptx';export_pptx([d],p)
            with ZipFile(p) as z:self.assertEqual(len([n for n in z.namelist() if n.endswith('.svg')]),4)
    def test_invalid_merge(self):
        with self.assertRaises(DiagramError):compile_diagrams('::: table\n| a | b |\n|---|---|\n| c {colspan=3} |\n:::')
