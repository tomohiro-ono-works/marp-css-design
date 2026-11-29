import argparse, json, sys
from pathlib import Path
from . import compile_diagrams, export_pptx, DiagramError, IconRegistry, register_png, register_icon, import_zip

def main():
    if len(sys.argv)>1 and sys.argv[1]=='icons':
        p=argparse.ArgumentParser(description='Local icon registry');p.add_argument('action',choices=['register','import','list']);p.add_argument('source',nargs='?');p.add_argument('--name');p.add_argument('--namespace');p.add_argument('--icon-dir',type=Path)
        a=p.parse_args(sys.argv[2:])
        try:
            if a.action=='list':
                for k,path in IconRegistry(a.icon_dir).files.items():print(k,path)
            elif a.action=='register':
                if not a.source or not a.name:p.error('register requires source and --name')
                print(register_icon(a.source,a.name,a.icon_dir))
            else:
                if not a.source:p.error('import requires ZIP source')
                paths=import_zip(a.source,a.icon_dir,a.namespace);print(f'{len(paths)} icons registered')
        except (DiagramError,OSError,ValueError) as e:p.exit(2,f'ERROR: {e}\n')
        return
    p=argparse.ArgumentParser(description='Zizai diagram engine')
    p.add_argument('input',type=Path);p.add_argument('-o','--output',type=Path,required=True);p.add_argument('--css',type=Path);p.add_argument('--width',type=int,default=1280);p.add_argument('--height',type=int,default=720);p.add_argument('--json',type=Path,dest='json_path')
    p.add_argument('--icon-dir',type=Path)
    a=p.parse_args()
    try:
        data=compile_diagrams(a.input.read_text(encoding='utf-8-sig'),width=a.width,height=a.height,css=a.css.read_text(encoding='utf-8-sig') if a.css else '',icon_dir=a.icon_dir)
        export_pptx(data,a.output)
        if a.json_path:a.json_path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        for d in data:
            for w in d['warnings']:print('WARNING:',w,file=sys.stderr)
    except (DiagramError,OSError,ValueError) as e:p.exit(2,f'ERROR: {e}\n')
if __name__=='__main__':main()
