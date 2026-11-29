"""Optional integration with the existing zizai_slides package.

Preserves the slide engine's native layout/export for existing content, and
reserves diagram regions in its layout pass. No changes to VSIX are required
for this Python entry point; VSIX must explicitly call this entry point to use it.
"""
from pathlib import Path
import argparse, base64, html, re, shlex, tempfile
from . import compile_diagrams, draw_into, DiagramError

def _module_source(root, name):
    path=(root/name).resolve()
    if not path.is_relative_to(root):raise DiagramError('図の参照先はMarkdownのディレクトリ内に限定されます')
    return path.read_text(encoding='utf-8-sig')

def compile_deck(source, *, source_dir='.'):
    from zizai_slides.slide_engine import compile_deck as base_compile
    root=Path(source_dir).resolve(); lines=source.splitlines(); output=[]; modules={};i=0;fence=None
    prefix='ZIZAIDRAWEMBED'
    while prefix in source:prefix+='X'
    def add(md,height):
        if not 0<height<=720:raise DiagramError('図・表のheightは0より大きく720px以下で指定')
        token=f'{prefix}{len(modules)}END';modules[token]={'source':md,'height':height};output.extend(['',token,''])
    while i<len(lines):
        raw=lines[i];line=raw.strip();i+=1
        code=re.match(r'^(`{3,}|~{3,})',line)
        if code:
            mark=code[1]
            if fence is None:fence=mark
            elif mark[0]==fence[0] and len(mark)>=len(fence):fence=None
            output.append(raw);continue
        if fence:output.append(raw);continue
        if line.startswith(':::: graph '):
            args={}
            for t in shlex.split(line)[2:]:
                k,sep,v=t.partition('=')
                if not sep or k not in ('src','height') or k in args:raise DiagramError(':::: graph はsrcと任意のheightを指定してください')
                args[k]=v
            if 'src' not in args:raise DiagramError(':::: graph src が必要です')
            add(_module_source(root,args['src']),float(args.get('height','400').removesuffix('px')));continue
        if line=='::: table' or line.startswith('::: table '):
            chunk=[raw]
            while i<len(lines):
                value=lines[i];i+=1;chunk.append(value)
                if value.strip()==':::':break
            else:raise DiagramError('表の終了記法がありません')
            add('\n'.join(chunk),280);continue
        output.append(raw)
    deck=base_compile('\n'.join(output));deck['diagram_modules']=modules
    return deck

def layout_deck(deck, style=None, *, css='', icon_dir=None):
    from zizai_slides import layout as base
    modules=deck.get('diagram_modules',{})
    class IntegratedLayout(base.Layout):
        def __init__(self,*args,**kw):super().__init__(*args,**kw);self.embeds=[]
        def _module(self,node):
            return modules.get(base.plain(node).strip()) if node.tag=='p' else None
        def estimate(self,node,w,ink='111111',font=23):
            m=self._module(node)
            if m:return m['height']
            return super().estimate(node,w,ink,font)
        def item(self,node,x,y,w,ink='111111',font=23,top=False,parent_h=None):
            m=self._module(node)
            if m:
                result=compile_diagrams(m['source'],width=w,height=m['height'],origin=(x,y),css=css,icon_dir=icon_dir)
                if len(result)!=1:raise DiagramError('1つの埋め込みには1つの図または表を指定してください')
                self.embeds.extend(result)
                return m['height']
            return super().item(node,x,y,w,ink,font,top,parent_h)
        def compose(self):
            d=super().compose();d['diagram_embeds']=self.embeds;return d
    slides=deck.get('slides',[]);meta=deck.get('meta',{});theme=style or base.SlideStyle()
    paginate=str(meta.get('paginate','true')).strip().lower()
    if paginate not in ('true','false','yes','no','1','0','on','off'):raise DiagramError('paginateにはtrueまたはfalseを指定してください')
    first=str(meta.get('page_start','1')).strip()
    if not first.isdigit() or not 1<=int(first)<=9999:raise DiagramError('page_startは1〜9999の整数にしてください')
    return [IntegratedLayout({**slide,'show_page_number':paginate in ('true','yes','1','on'),'page_start':int(first)},i+1,len(slides),str(meta.get('footer','')),theme).compose() for i,slide in enumerate(slides)]

def export_pptx(deck,layouts,output,*,source_dir='.'):
    from zizai_slides.export_pptx import export_editable
    from pptx import Presentation
    # Existing slide content retains its native OOXML; append native diagram objects.
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'base.pptx';base=[]
        for layout in layouts:
            d={k:v for k,v in layout.items() if k!='diagram_embeds'}
            if layout.get('diagram_embeds') and not d['texts'] and not d['images']:
                d['texts']=[dict(x=0,y=0,w=1,h=1,fontSize=1,text=' ',bold=False,color='FFFFFF',name='Diagram placeholder',center=False)]
            base.append(d)
        export_editable(deck,path,str(source_dir),layout=base)
        prs=Presentation(path)
        for slide,layout in zip(prs.slides,layouts):
            for data in layout.get('diagram_embeds',[]):draw_into(slide,data)
        prs.save(str(output))

def _svg(data):
    """Preview at the same canonical coordinates. Fonts depend on the host."""
    esc=lambda s:html.escape(str(s),quote=True)
    color=lambda c:'#'+c if c else 'none'
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" style="position:absolute;inset:0;pointer-events:none">']
    def shape(s):
        x,y,w,h=(s[k] for k in ('x','y','w','h'));k=s['kind'];opacity=s.get('opacity',1)
        attrs=f'fill="{color(s["fill"])}" fill-opacity="{opacity*s.get("backgroundOpacity",1)}" stroke="{color(s["borderColor"]) if s.get("borderStyle")!="none" else "none"}" stroke-width="{s["borderWidth"]}" stroke-opacity="{opacity}"'
        if s.get('borderStyle') in ('dashed','dotted'):attrs+=' stroke-dasharray="'+('5 3' if s['borderStyle']=='dashed' else '1 3')+'"'
        if k=='ellipse':return f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}" {attrs}/>'
        if k=='diamond':return f'<polygon points="{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}" {attrs}/>'
        if k=='arrow':
            tip=min(w,h)*.5;return f'<polygon points="{x},{y} {x+w-tip},{y} {x+w},{y+h/2} {x+w-tip},{y+h} {x},{y+h}" {attrs}/>'
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{s["radius"]}" {attrs}/>'
    out.extend(shape(s) for s in data['shapes'] if s['layer']=='background')
    for c in data['connectors']:
        pts=c['points'];stroke=color(c['color']);sw=c['width'];out.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in pts)}" fill="none" stroke="{stroke}" stroke-width="{sw}"/>')
        if len(pts)>=2 and c['color']:
            x,y=pts[-1];u,v=pts[-2];dist=((x-u)**2+(y-v)**2)**.5
            if dist:
                dx,dy=(x-u)/dist,(y-v)/dist;length=max(5,sw*3);half=length*.45
                out.append(f'<polygon points="{x},{y} {x-dx*length-dy*half},{y-dy*length+dx*half} {x-dx*length+dy*half},{y-dy*length-dx*half}" fill="{stroke}"/>')
    out.extend(shape(s) for s in data['shapes'] if s['layer']!='background')
    for im in data['images']:
        p=Path(im['path']);mime='image/svg+xml' if p.suffix.lower()=='.svg' else 'image/png';src=base64.b64encode(p.read_bytes()).decode('ascii');out.append(f'<image x="{im["x"]}" y="{im["y"]}" width="{im["w"]}" height="{im["h"]}" href="data:{mime};base64,{src}"/>')
    for t in data['texts']:
        a=t.get('align','center' if t['center'] else 'left');x=t['x']+t['w']*{'left':0,'center':.5,'right':1}[a];anchor={'left':'start','center':'middle','right':'end'}[a]
        out.append(f'<text x="{x}" y="{t["y"]+t["h"]/2}" dominant-baseline="central" text-anchor="{anchor}" font-size="{t["fontSize"]}" font-family="{esc(t["fontFamily"])}" font-weight="{700 if t["bold"] else 400}" fill="{color(t["color"])}" opacity="{t.get("opacity",1)}" xml:space="preserve">{esc(t["text"])}</text>')
    return ''.join(out)+'</svg>'

def document_html(deck,layouts,style=None):
    from zizai_slides.layout import document_html as base_html
    document=base_html(deck,layouts,style);parts=iter(layouts)
    return re.sub(r'</section>',lambda m:''.join(_svg(d) for d in next(parts,{}).get('diagram_embeds',[]))+m[0],document)

def main():
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('-o','--output',type=Path,required=True);p.add_argument('--css',type=Path);p.add_argument('--html',type=Path);args=p.parse_args()
    deck=compile_deck(args.input.read_text(encoding='utf-8-sig'),source_dir=args.input.parent);layouts=layout_deck(deck,css=args.css.read_text(encoding='utf-8-sig') if args.css else '')
    export_pptx(deck,layouts,args.output,source_dir=args.input.parent)
    if args.html:args.html.write_text(document_html(deck,layouts),encoding='utf-8')
if __name__=='__main__':main()
