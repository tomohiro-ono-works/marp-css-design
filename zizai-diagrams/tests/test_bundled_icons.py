import tempfile, unittest
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
from zizai_diagrams import IconRegistry, compile_diagrams, export_pptx, register_icon, import_zip, DiagramError
from zizai_diagrams.icons import BUNDLED_DIR
IDS = {'ms.excel','ms.ppt','ms.word','ms.outlook','ms.pam','ms.onedrive','gcp','gcp.bigquery','gcp.storage','gcp.cloudrun','slack','tableau','python','duckdb','github','vscode','kiro'}
SVG='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24"/></svg>'
class BundledTests(unittest.TestCase):
    def test_exact_catalog(self):
        with tempfile.TemporaryDirectory() as d:
            r=IconRegistry(d);self.assertEqual(set(r.files),IDS)
            for k in IDS:
                p,w,h=r.get(k);self.assertEqual(p.suffix,'.svg');self.assertGreater(min(w,h),0)
    def test_namespace_override_and_validation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'sample.svg';p.write_text(SVG)
            out=register_icon(p,'gcp.bigquery',root/'icons');self.assertEqual(out,root/'icons'/'gcp'/'bigquery.svg')
            self.assertEqual(IconRegistry(root/'icons').get('GCP.BigQuery')[0],out)
            self.assertEqual(IconRegistry(root/'icons').get('bigquery')[0],out)
            for bad in ('../gcp.bigquery','gcp..bigquery','gcp/bigquery','gcp\\bigquery'):
                with self.assertRaises(DiagramError):IconRegistry(root/'icons').get(bad)
    def test_namespace_import(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);z=root/'icons.zip'
            with ZipFile(z,'w') as f:f.writestr('a/BigQuery.svg',SVG)
            self.assertEqual(import_zip(z,root/'icons','gcp'),[root/'icons'/'gcp'/'bigquery.svg'])
            self.assertEqual(import_zip(z,root/'icons','gcp'),[])
    def test_pptx_all_without_cairo(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source='\n'.join(f':: graph bpmn\nnode A label="{k}" icon={k}\n:: graph bpmn' for k in sorted(IDS));data=compile_diagrams(source,icon_dir=root/'icons')
            self.assertEqual(sum(len(x['images']) for x in data),17)
            out=root/'icons.pptx'
            with patch.dict('sys.modules',{'cairosvg':None}):export_pptx(data,out)
            with ZipFile(out) as z:
                self.assertEqual(len([x for x in z.namelist() if x.endswith('.svg')]),17)
                for i in range(1,18):self.assertIn(b'svgBlip',z.read(f'ppt/slides/slide{i}.xml'))
