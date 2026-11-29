"""Markdown tables rendered through the shared diagram geometry and icon registry."""
from dataclasses import dataclass
import math, re, shlex, unicodedata
from .parser import DiagramError, attrs
from .layout import Rect, drawing_helpers
from .style import Style
from .icons import IconRegistry

@dataclass
class Cell:
    row:int; col:int; text:str; colspan:int=1; rowspan:int=1; classes:str=''; icon:str=''

def split_row(line):
    # Escaped pipes are literal; outer pipes are optional.
    line=line.strip()
    if line.startswith('|'):line=line[1:]
    if line.endswith('|') and not line.endswith(r'\|'):line=line[:-1]
    return [s.strip().replace(r'\|','|') for s in re.split(r'(?<!\\)\|',line)]

def parse_table(source):
    lines=[x.strip() for x in source.splitlines() if x.strip()]
    if len(lines)<4 or not lines[0].startswith('::: table') or lines[-1]!=':::':raise DiagramError('::: table ... ::: の形式が必要です')
    tokens=shlex.split(lines[0]); classes=[]; options=[]
    for token in tokens[2:]:
        if '=' in token:options.append(token)
        elif re.fullmatch(r'[\w-]+',token):classes.append(token)
        else:raise DiagramError('不正な表のクラス')
    a=attrs(options,{'width','columns'});classes=classes or ['standard']
    headers=split_row(lines[1]); marks=split_row(lines[2]); cols=len(marks)
    if not cols or any(not re.fullmatch(r':?-{3,}:?',m) for m in marks):raise DiagramError('Markdown表の区切り行が不正です')
    align=['center' if m.startswith(':') and m.endswith(':') else 'right' if m.endswith(':') else 'left' if m.startswith(':') else None for m in marks]
    weights=a.get('columns',':'.join(['1']*cols)).split(':')
    try:weights=[float(x) for x in weights]
    except ValueError:raise DiagramError('columnsは正数の比率が必要です') from None
    if len(weights)!=cols or any(not math.isfinite(x) or x<=0 for x in weights):raise DiagramError('columnsの数・比率が不正です')
    raw=[headers]+[split_row(l) for l in lines[3:-1]]; cells=[]; used=set()
    for r,row in enumerate(raw):
        c=0
        for value in row:
            while (r,c) in used:c+=1
            # Optional suffix, distinct from existing [label]{.class} syntax.
            match=re.search(r'\s*\{((?:\w+=\S+\s*)+)\}$',value); meta={}
            if match:
                meta=attrs(shlex.split(match[1]),{'colspan','rowspan','class','icon'});value=value[:match.start()].strip()
            try:cs=int(meta.get('colspan',1));rs=int(meta.get('rowspan',1))
            except ValueError:raise DiagramError('colspan/rowspanは正整数が必要です') from None
            if cs<1 or rs<1 or c+cs>cols or r+rs>len(raw) or (r==0 and rs>1):raise DiagramError('セル結合の範囲が不正です（見出しと本文の縦結合は不可）')
            area={(i,j) for i in range(r,r+rs) for j in range(c,c+cs)}
            if used&area:raise DiagramError('セル結合が重複しています')
            used|=area;cells.append(Cell(r,c,value.replace(r'\n','\n'),cs,rs,meta.get('class',''),meta.get('icon','')));c+=cs
        if any((r,j) not in used for j in range(cols)):raise DiagramError(f'表の{r+1}行目の列数が不足しています')
    return classes,a,align,weights,cells,len(raw)

def layout_table(source,width=1280,height=720,css='',origin=(0,0),icon_dir=None):
    if not all(math.isfinite(v) and v>0 for v in (width,height)):raise DiagramError('描画領域の寸法は正数が必要です')
    classes,a,align,weights,cells,nrows=parse_table(source);style=Style(css);base=[('table',classes)];ts=style.get(base);pad=ts.get('padding',0)
    available=width-2*pad;spec=a.get('width')
    if spec:
        try:tw=available*float(spec[:-1])/100 if spec.endswith('%') else float(spec.removesuffix('px'))
        except ValueError:raise DiagramError('widthはpxまたは%で指定してください') from None
    else:
        tw=ts.get('width',available)
        if isinstance(tw,str):tw=available*float(tw[:-1])/100
    if not math.isfinite(tw) or not 0<tw<=available:raise DiagramError('表の幅が描画領域を超えています')
    weights=[v/max(weights) for v in weights];xs=[(width-tw)/2]
    for v in weights:xs.append(xs[-1]+tw*v/sum(weights))
    reg=IconRegistry(icon_dir) if any(c.icon for c in cells) else None
    rows=[1.0]*nrows; records=[]
    for c in cells:
        tag='th' if c.row==0 else 'td';ctx=base+[('thead' if c.row==0 else 'tbody',[]),('tr',[],max(1,c.row)),(tag,c.classes.split(),c.col+1)]
        st=style.get(ctx);st={**st,'text-align':align[c.col] or st.get('text-align','left'),'vertical-align':st.get('vertical-align','middle')}
        label=re.fullmatch(r'\[(.*?)\]\{\.([\w.-]+)\}',c.text,flags=re.S);label_st=None
        value=c.text
        if label:
            value=label[1];label_st=style.get(ctx+[('label',label[2].split('.'))]);label_st={**label_st,'text-align':'center','vertical-align':'middle'}
        elif value.startswith('**') and value.endswith('**'):value=value[2:-2];st['font-weight']='bold'
        p=st['padding'];cw=xs[c.col+c.colspan]-xs[c.col];icon=None; offset=0
        if c.icon:
            path,iw,ih=reg.get(c.icon);ist=style.get(ctx+[('icon',[])]);size=ist['width'];gap=ist['gap'];offset=size+gap;icon=(path,iw,ih,size,gap)
        if cw-2*p-offset<=0:raise DiagramError('セルの内容幅が不足しています')
        measure=label_st or st; size=measure['font-size'];lp=measure.get('padding',0) if label_st else 0;usable=cw-2*p-offset-2*lp
        lines=0
        for para in value.split('\n'):
            run=0;lines+=1
            for ch in para:
                advance=size*(1.03 if unicodedata.east_asian_width(ch) in ('W','F','A') else .6)
                if run and run+advance>max(1,usable):lines+=1;run=0
                run+=advance
        need=max(st['min-height'],2*p+max(lines*size*1.23+2*lp+2,icon[3] if icon else 0))
        if c.rowspan==1:rows[c.row]=max(rows[c.row],need)
        records.append((c,st,label_st,value,icon,need))
    for c,st,ls,value,icon,need in records:
        deficit=need-sum(rows[c.row:c.row+c.rowspan])
        if deficit>0:
            for i in range(c.row,c.row+c.rowspan):rows[i]+=deficit/c.rowspan
    natural=sum(rows)+2*pad;scale=min(1,height/natural);ox=origin[0]+(width-width*scale)/2;oy=origin[1]+(height-natural*scale)/2
    X=lambda x:round(ox+x*scale,3);Y=lambda y:round(oy+y*scale,3);S=lambda v:round(v*scale,3)
    data=dict(width=width,height=height,shapes=[],texts=[],images=[],connectors=[],warnings=[],nodes={},type='table',title='',background=ts.get('background-color'),scale=scale)
    shape,text=drawing_helpers(data,X,Y,S);ys=[pad]
    for rh in rows:ys.append(ys[-1]+rh)
    for c,st,ls,value,icon,_ in records:
        r=Rect(xs[c.col],ys[c.row],xs[c.col+c.colspan]-xs[c.col],ys[c.row+c.rowspan]-ys[c.row]);name=f'Table R{c.row+1}C{c.col+1}';shape(r,st,name,layer='background')
        for side in ('top','bottom','left','right'):
            if 'border-'+side in st:
                bw,color=st['border-'+side]
                if bw and color:
                    edge=Rect(r.x,r.y if side=='top' else r.bottom-bw,r.w,bw) if side in ('top','bottom') else Rect(r.x if side=='left' else r.right-bw,r.y,bw,r.h)
                    shape(edge,{'background-color':color},name+' '+side,layer='background')
        p=st['padding'];tr=r
        if icon:
            path,iw,ih,size,gap=icon;f=size/max(iw,ih);dw,dh=iw*f,ih*f
            data['images'].append(dict(path=str(path),x=X(r.x+p+(size-dw)/2),y=Y(r.cy-dh/2),w=S(dw),h=S(dh),name=name+' icon',icon=c.icon));tr=Rect(r.x+size+gap,r.y,r.w-size-gap,r.h)
        if ls:
            sz=ls['font-size'];lp=ls['padding'];lw=min(tr.w-2*p,sum(sz*(1.03 if unicodedata.east_asian_width(ch) in ('W','F','A') else .6) for ch in value)+2*lp+4);lh=min(tr.h-2*p,sz*1.23+2*lp)
            # Long labels fill the available region and wrap rather than drawing beyond a cell.
            lh=min(tr.h-2*p,max(lh,math.ceil(sum(sz*(1.03 if unicodedata.east_asian_width(ch) in ('W','F','A') else .6) for ch in value)/max(1,lw-2*lp))*sz*1.23+2*lp))
            lx=tr.x+p if st['text-align']=='left' else tr.right-p-lw if st['text-align']=='right' else tr.x+(tr.w-lw)/2
            lr=Rect(lx,tr.cy-lh/2,lw,lh);shape(lr,ls,name+' label');text(value,lr,ls,name)
        else:text(value,tr,st,name)
    if scale<.65:data['warnings'].append('表が縮小されています。描画領域を広げるか分割してください。')
    return data
