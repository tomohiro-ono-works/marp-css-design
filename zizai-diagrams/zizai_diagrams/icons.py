"""Local SVG/PNG icon registry. No download or network access at render time."""
from pathlib import Path
import re
from zipfile import ZipFile
from PIL import Image
from defusedxml import ElementTree as ET
from io import BytesIO
from .parser import DiagramError

DEFAULT_DIR = Path.home() / '.zizai' / 'icons'
BUNDLED_DIR = Path(__file__).resolve().parent / 'assets' / 'icons'
ID_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9][A-Za-z0-9_-]*)*')

def validate_id(name):
    if not ID_RE.fullmatch(name):
        raise DiagramError(f'不正なアイコンID: {name}')
    return name.lower()


def key(value):
    return '.'.join(re.sub(r'[^a-z0-9]+', '', part.lower()) for part in value.split('.'))


def png_size(raw):
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.format != 'PNG':
                raise ValueError('PNG required')
            w,h=im.size
            im.verify()
        return w,h
    except Exception as e:
        raise DiagramError('有効なPNGアイコンではありません') from e


def svg_size(raw):
    if len(raw)>2*1024*1024: raise DiagramError('SVG容量超過')
    try:
        root=ET.fromstring(raw)
        if root.tag!='{http://www.w3.org/2000/svg}svg': raise ValueError('SVG required')
        for el in root.iter():
            if el.tag.split('}')[-1] in {'script','foreignObject','image','style'}: raise ValueError('unsupported SVG element')
            for k,v in el.attrib.items():
                if k.split('}')[-1]=='href' and not v.startswith('#'): raise ValueError('external reference')
                if k.split('}')[-1].lower().startswith('on') or re.search(r'url\s*\(\s*[\"\']?(?!#)',v,re.I):
                    # only local fragment references are permitted
                    if k.split('}')[-1].lower().startswith('on') or any(not u.strip(' \"\'').startswith('#') for u in re.findall(r'url\s*\((.*?)\)',v,re.I)): raise ValueError('external reference')
        def dim(v):
            if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:px)?',v or ''): return None
            return float(v.removesuffix('px'))
        w,h=dim(root.get('width')),dim(root.get('height'))
        vb=root.get('viewBox','').replace(',',' ').split()
        if not w or not h:
            if len(vb)!=4: raise ValueError('viewBox required')
            w,h=map(float,vb[2:])
        if not (0<w<=100000 and 0<h<=100000): raise ValueError('invalid dimensions')
        return w,h
    except Exception as e: raise DiagramError('有効な自己完結型SVGではありません') from e

def icon_size(raw,suffix):
    return svg_size(raw) if suffix=='.svg' else png_size(raw)


def scan(directory):
    files = {}
    if directory.is_dir():
        for p in sorted(directory.rglob('*')):
            if not p.is_file() or p.suffix.lower() not in {'.svg','.png'}: continue
            if not p.resolve().is_relative_to(directory.resolve()): continue
            ident = '.'.join(p.relative_to(directory).with_suffix('').parts)
            if not ID_RE.fullmatch(ident): continue
            k = key(ident)
            if k in files:
                old = files[k]
                if old.suffix.lower()==p.suffix.lower(): raise DiagramError(f'アイコンIDが重複: {ident}')
                if old.suffix.lower()=='.svg': continue
            files[k]=p.resolve()
    return files

class IconRegistry:
    def __init__(self, directory=None):
        self.directory = Path(directory or DEFAULT_DIR).expanduser().resolve()
        self.files = scan(BUNDLED_DIR)
        self.files.update(scan(self.directory))

    def get(self, name):
        validate_id(name)
        p=self.files.get(key(name))
        if p is None:
            # v0.3 aliases, explicit registrations always take precedence.
            aliases={'bigquery':'gcp.bigquery','cloudstorage':'gcp.storage','cloudrun':'gcp.cloudrun'}
            p=self.files.get(aliases.get(key(name),''))
        if p is None:
            raise DiagramError(f'未登録アイコン: {name}（登録先: {self.directory}）')
        w,h=icon_size(p.read_bytes(),p.suffix.lower())
        return p,w,h


def register_icon(source, name, directory=None):
    name=validate_id(name)
    suffix=Path(source).suffix.lower()
    if suffix not in {'.svg','.png'}: raise DiagramError('SVG/PNG required')
    raw=Path(source).read_bytes();icon_size(raw,suffix)
    d=Path(directory or DEFAULT_DIR).expanduser().resolve();d.mkdir(parents=True,exist_ok=True)
    old=scan(d).get(key(name))
    p=old if old and old.suffix.lower()==suffix else d.joinpath(*name.split('.')).with_suffix(suffix)
    if not p.resolve().is_relative_to(d): raise DiagramError('登録先がアイコンフォルダ外です')
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    return p

def register_png(source,name,directory=None):
    if Path(source).suffix.lower()!='.png': raise DiagramError('PNG required')
    return register_icon(source,name,directory)

def import_zip(source, directory=None, namespace=None):
    """Import PNG members by filename stem; reject ambiguous normalized names.
    No extraction of arbitrary paths; existing registrations are not overwritten.
    """
    d=Path(directory or DEFAULT_DIR).expanduser().resolve();d.mkdir(parents=True,exist_ok=True)
    existing=scan(d); entries={}
    if namespace is not None: namespace=validate_id(namespace)
    with ZipFile(source) as z:
        for info in z.infolist():
            p=Path(info.filename)
            if info.is_dir() or p.suffix.lower() not in {'.svg','.png'} or '__MACOSX' in p.parts or p.name.startswith('.'):
                continue
            k=key(p.stem)
            if not k or not ID_RE.fullmatch(k):continue
            if namespace: k=namespace+'.'+k
            if info.file_size>20*1024*1024:raise DiagramError(f'アイコン容量超過: {p.name}')
            raw=z.read(info);suffix=p.suffix.lower();w,h=icon_size(raw,suffix)
            score=(suffix=='.svg',w*h)
            # Resolution variants with identical stems: retain largest image.
            if k in entries and entries[k][0]==score and entries[k][1]!=raw:
                raise DiagramError(f'ZIP内の同名アイコンが曖昧です: {p.name}。個別登録してください。')
            if k not in entries or score>entries[k][0]:entries[k]=(score,raw,suffix)
    if not entries:raise DiagramError('ZIP内にSVG/PNGがありません')
    written=[]
    for k,(_,raw,suffix) in entries.items():
        if k in existing:continue
        p=d.joinpath(*k.split('.')).with_suffix(suffix)
        if not p.resolve().is_relative_to(d): raise DiagramError('登録先がアイコンフォルダ外です')
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);written.append(p)
    return written
