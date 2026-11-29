"""Public API. No VS Code or slide-engine dependency."""
from .parser import parse, DiagramError
from .layout import layout
from .icons import IconRegistry, register_png, register_icon, import_zip

def compile_diagrams(source, *, width=1280, height=720, css='', origin=(0,0), icon_dir=None):
    from .table import layout_table
    # Graph and table blocks can coexist in one document (one block per slide).
    blocks=[]; current=[]; mode=None
    for raw in source.splitlines():
        line=raw.strip()
        if mode is None:
            if not line or (line.startswith('<!--') and line.endswith('-->')):continue
            if line.startswith(':: graph '):mode=line
            elif line=='::: table' or line.startswith('::: table '):mode='table'
            else:raise DiagramError('図または表の開始記法が必要です')
            current=[raw];continue
        current.append(raw)
        if line==(':::' if mode=='table' else mode):
            chunk='\n'.join(current)
            blocks.extend([layout_table(chunk,width,height,css,origin,icon_dir)] if mode=='table' else [layout(g,width,height,css,origin,icon_dir) for g in parse(chunk)])
            current=[];mode=None
    if mode is not None:raise DiagramError('図または表の終了記法がありません')
    if not blocks:raise DiagramError('図または表がありません')
    return blocks

def export_pptx(layouts,path):
    from .export_pptx import export_pptx as write
    return write(layouts,path)

def draw_into(slide,data):
    from .export_pptx import draw_into as draw
    return draw(slide,data)
