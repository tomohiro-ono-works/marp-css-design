"""Editable native PowerPoint shapes, text boxes and line connectors."""
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor
from pptx.util import Emu, Pt
from pptx.oxml.xmlchemy import OxmlElement

from pathlib import Path
from io import BytesIO
from pptx.opc.package import Part
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import nsmap
from lxml import etree
from .icons import svg_size, BUNDLED_DIR
from .parser import DiagramError

SVG_NS='http://schemas.microsoft.com/office/drawing/2016/SVG/main'

def add_icon(slide,image):
    path=Path(image['path']); dims=[px(image[k]) for k in ('x','y','w','h')]
    if path.suffix.lower()!='.svg': return slide.shapes.add_picture(str(path),*dims)
    raw=path.read_bytes(); w,h=svg_size(raw)
    bundled = path.resolve().is_relative_to(BUNDLED_DIR)
    cached = BUNDLED_DIR.parent / 'fallback' / path.resolve().relative_to(BUNDLED_DIR).with_suffix('.png') if bundled else None
    if cached and cached.is_file():
        fallback = cached.read_bytes()
    else:
        try:
            import cairosvg
            ratio=256/max(w,h)
            fallback=cairosvg.svg2png(bytestring=raw,output_width=max(1,round(w*ratio)),output_height=max(1,round(h*ratio)))
        except Exception as e: raise DiagramError('独自SVGのPNG互換画像生成には CairoSVG と Cairo が必要です') from e
    picture=slide.shapes.add_picture(BytesIO(fallback),*dims)
    package=slide.part.package
    part=Part(package.next_partname('/ppt/media/icon%d.svg'),'image/svg+xml',package,raw)
    rid=slide.part.relate_to(part,RT.IMAGE)
    blip=picture._element.xpath('.//a:blip')[0]
    extlst=etree.SubElement(blip,'{'+nsmap('a')['a']+'}extLst')
    ext=etree.SubElement(extlst,'{'+nsmap('a')['a']+'}ext',uri='{96DAC541-7B7A-43D3-8B79-37D633B846F1}')
    svg=etree.SubElement(ext,'{'+SVG_NS+'}svgBlip',nsmap={'asvg':SVG_NS})
    svg.set('{'+nsmap('r')['r']+'}embed',rid)
    return picture

EMU=9525

def px(n):return Emu(round(n*EMU))
def rgb(s):return RGBColor.from_string(s)
def color_fill(fill,c):
    if c:fill.solid();fill.fore_color.rgb=rgb(c)
    else:fill.background()

def set_alpha(element, alpha):
    if alpha>=1:return
    for clr in element.xpath('.//a:solidFill/a:srgbClr'):
        for child in clr.xpath('./a:alpha'):clr.remove(child)
        a=OxmlElement('a:alpha');a.set('val',str(round(alpha*100000)));clr.append(a)

def no_shadow(s):
    s.shadow.inherit=False
    for ref in s._element.xpath("./p:style/a:effectRef"):ref.set("idx","0")

def draw_into(slide,data):
    def shape(item):
        k=item['kind']; kind=MSO_SHAPE.RIGHT_ARROW if k=='arrow' else MSO_SHAPE.OVAL if k=='ellipse' else MSO_SHAPE.DIAMOND if k=='diamond' else MSO_SHAPE.ROUNDED_RECTANGLE if item['radius'] else MSO_SHAPE.RECTANGLE
        s=slide.shapes.add_shape(kind,*[px(item[k]) for k in ('x','y','w','h')]);s.name=item['name'];no_shadow(s);color_fill(s.fill,item['fill'])
        if item['borderColor'] and item['borderWidth'] and item.get('borderStyle')!='none':
            s.line.color.rgb=rgb(item['borderColor']);s.line.width=px(item['borderWidth'])
            dash={'dashed':MSO_LINE_DASH_STYLE.DASH,'dotted':MSO_LINE_DASH_STYLE.ROUND_DOT}
            if item.get('borderStyle') in dash:s.line.dash_style=dash[item['borderStyle']]
        else:s.line.fill.background()
        if kind==MSO_SHAPE.ROUNDED_RECTANGLE:s.adjustments[0]=min(.5,item['radius']/min(item['w'],item['h']))
        if kind==MSO_SHAPE.RIGHT_ARROW:
            s.adjustments[0]=1.0;s.adjustments[1]=0.5
        sppr=s._element.spPr
        opacity=item.get('opacity',1)
        # Fill and line are separate: background-opacity never fades the border.
        fill_alpha=opacity*item.get('backgroundOpacity',1)
        if fill_alpha<1:
            for clr in sppr.xpath('./a:solidFill/a:srgbClr'):
                a=OxmlElement('a:alpha');a.set('val',str(round(fill_alpha*100000)));clr.append(a)
        for ln in sppr.xpath('./a:ln'):set_alpha(ln,opacity)
        return s
    for item in data['shapes']:
        if item['layer']=='background':shape(item)
    for i,c in enumerate(data['connectors']):
        # Each orthogonal segment is a native PowerPoint connector. Only the final segment has an arrow.
        for j,(p,q) in enumerate(zip(c['points'],c['points'][1:])):
            s=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,px(p[0]),px(p[1]),px(q[0]),px(q[1]));s.name=f"{c['source']} -> {c['target']} ({j+1})";no_shadow(s)
            if c['color']:s.line.color.rgb=rgb(c['color']);s.line.width=px(c['width'])
            else:s.line.fill.background()
            if j==len(c['points'])-2:
                tail=OxmlElement('a:tailEnd');tail.set('type','triangle');tail.set('w','sm');tail.set('len','sm');s.line._get_or_add_ln().append(tail)
    for item in data['shapes']:
        if item['layer']!='background':shape(item)
    for image in data['images']:
        picture=add_icon(slide,image);picture.name=image['name'];no_shadow(picture)
    for t in data['texts']:
        s=slide.shapes.add_textbox(*[px(t[k]) for k in ('x','y','w','h')]);s.name=t['name'];tf=s.text_frame;tf.clear();tf.word_wrap=False
        tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0;tf.vertical_anchor=MSO_ANCHOR.MIDDLE
        p=tf.paragraphs[0];p.alignment={'center':PP_ALIGN.CENTER,'right':PP_ALIGN.RIGHT,'left':PP_ALIGN.LEFT}[t.get('align','center' if t['center'] else 'left')];p.space_after=Pt(0);p.space_before=Pt(0)
        run=p.add_run();run.text=t['text'];run.font.name=t['fontFamily'];run.font.size=px(t['fontSize']);run.font.bold=t['bold'];run.font.color.rgb=rgb(t['color']);set_alpha(run._r,t.get('opacity',1))
    return slide

def export_pptx(layouts,path):
    if not layouts:raise ValueError('No layouts')
    prs=Presentation();prs.slide_width=px(layouts[0]['width']);prs.slide_height=px(layouts[0]['height'])
    for d in layouts:
        if (d['width'],d['height'])!=(layouts[0]['width'],layouts[0]['height']):raise ValueError('Slide dimensions must match')
        slide=prs.slides.add_slide(prs.slide_layouts[6]);color_fill(slide.background.fill,d['background']);draw_into(slide,d)
    prs.save(str(path))
