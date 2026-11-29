"""Two-level weighted timeline. Geometry is independent of calendar duration."""
import math
from .layout import Rect, drawing_helpers
from .style import Style
from .parser import DiagramError, period_ref
from .icons import IconRegistry


def split(x, width, periods):
    """Normalize weights among siblings only; last endpoint closes exactly."""
    largest=max(p.weight for p in periods)
    weights=[p.weight/largest for p in periods]
    total=math.fsum(weights); start=x; acc=0
    for i,(p,w) in enumerate(zip(periods,weights)):
        acc+=w
        end=x+width if i==len(periods)-1 else x+width*acc/total
        if end-start < .01:
            raise DiagramError(f'{p.id}: ピリオド幅が小さすぎます。weightを調整してください')
        yield p,start,end
        start=end


def layout_gantt(g,width,height,css,origin,icon_dir):
    style=Style(css); base=[('graph',['gantt'])]; gs=style.get(base)
    pad=gs['padding']; title_style=style.get(base+[('title',[])])
    title_h=title_style['height'] if g.title else 0
    label_style=style.get(base+[('lane-label',[])])
    label_w=label_style['width']; x0=pad+label_w; tw=width-2*pad-label_w
    if tw<=0 or label_w<=0: raise DiagramError('ガントチャートの描画幅が不足しています')
    parents=[p for p in g.periods.values() if p.parent is None]
    has_children=any(p.parent is not None for p in g.periods.values())
    major_h=style.get(base+[('period',['major'])])['height']
    minor_h=style.get(base+[('period',['minor'])])['height'] if has_children else 0
    if major_h<=0 or (has_children and minor_h<=0): raise DiagramError('ピリオドの高さは正数が必要です')
    headers=[]; periods={}; leaves=[]; y0=pad+title_h
    def put(p,a,b,y,h,classes,ancestry):
        st=style.get(ancestry+[('period',classes+p.attrs.get('class','').split())]); r=Rect(a,y,b-a,h)
        periods[p.id]=(a,b,p.parent,p.weight,r);headers.append((p,r,st))
    for p,a,b in split(x0,tw,parents):
        children=[c for c in g.periods.values() if c.parent==p.id]
        put(p,a,b,y0,major_h if children else major_h+minor_h,['major'],base)
        if children:
            for c,u,v in split(a,b-a,children):
                put(c,u,v,y0+major_h,minor_h,['minor'],base+[('period',['major',*p.attrs.get('class','').split()])]);leaves.append((u,v,c,p))
        else: leaves.append((a,b,p,None))
    lane_rows=[]; bars={}; registry=None; y=y0+major_h+minor_h
    for lid,l in g.lanes.items():
        ctx=base+[('lane',l.attrs.get('class','').split())]; ls=style.get(ctx)
        lp=ls['padding']; rowgap=gs['row-gap']; track_ends=[]; pending=[]
        def position(value, default):
            pid,fraction=period_ref(value,default)
            a,b,*_=periods[pid]
            return a+(b-a)*fraction
        members=[]
        for n in g.nodes.values():
            if n.lane!=lid:continue
            a,b=position(n.attrs['start'],0),position(n.attrs['end'],1)
            st=style.get(ctx+[('bar',n.attrs.get('class','').split())]); bh=st['height']; icon=None
            kind=st.get('shape','rect'); marker=kind in ('circle','square')
            if b<a-1e-8 or (not marker and b-a<.01):raise DiagramError(f'{n.id}: barの開始・終了位置が不正です（期間バーは正の幅が必要）')
            if bh<=0:raise DiagramError('bar height は正数が必要です')
            if marker:
                # Markers are fixed-size, centered on the selected range or point.
                if bh>tw:raise DiagramError(f'{n.id}: マーカーが時間軸より大きすぎます')
                cx=(a+b)/2; a=max(x0,min(cx-bh/2,x0+tw-bh));b=a+bh
            label=n.attrs['label'].replace('\\n','\n')
            label_pos=st.get('label-position','bottom' if marker else 'inside')
            gap=st.get('label-gap',3); lh_text=st.get('label-height',st['font-size']*2.6)
            if n.attrs.get('icon'):
                if registry is None: registry=IconRegistry(icon_dir)
                ist=style.get(ctx+[('bar',n.attrs.get('class','').split()),('icon',[])])
                path,iw,ih=registry.get(n.attrs['icon']); size=ist['width']; ig=ist['gap']
                if size<=0: raise DiagramError('icon width は正数が必要です')
                if label_pos=='inside' and not marker: bh=max(bh,size+2*st['padding'])
                icon=(path,iw,ih,size,ig)
            if label_pos!='inside':
                lw=min(tw,st.get('label-width',200 if marker else b-a))
                if lw<=0 or lh_text<=0:raise DiagramError(f'{n.id}: 外部ラベルの幅・高さは正数が必要です')
                lx=max(x0,min((a+b-lw)/2,x0+tw-lw));foot_a=min(a,lx);foot_b=max(b,lx+lw)
                total_h=bh+gap+lh_text
            else:
                lx=a;lw=b-a;foot_a=a;foot_b=b;total_h=bh
            members.append((foot_a,foot_b,n,a,b,bh,total_h,st,icon,label,label_pos,lx,lw,lh_text,gap,kind))
        track_heights=[]
        for member in sorted(members,key=lambda m:(m[0],m[1])):
            fa,fb,*_=member;total_h=member[6]
            slot=next((i for i,e in enumerate(track_ends) if e<=fa+1e-8),len(track_ends))
            if slot==len(track_ends):track_ends.append(fb);track_heights.append(total_h)
            else:track_ends[slot]=fb;track_heights[slot]=max(track_heights[slot],total_h)
            pending.append((slot,member))
        content_h=sum(track_heights)+max(0,len(track_heights)-1)*rowgap
        lh=max(ls['min-height'],content_h+2*lp)
        lane_rows.append((l,Rect(pad,y,width-2*pad,lh),ls)); top=y+(lh-content_h)/2
        for slot,member in pending:
            _,_,n,a,b,bh,total_h,st,icon,label,label_pos,lx,lw,lh_text,gap,kind=member
            by=top+sum(track_heights[:slot])+slot*rowgap+(track_heights[slot]-total_h)/2
            # Outside labels occupy their own measured region (included in collision packing).
            if label_pos=='top':
                lr=Rect(lx,by,lw,lh_text);by+=lh_text+gap
            elif label_pos=='bottom':lr=Rect(lx,by+bh+gap,lw,lh_text)
            else:lr=Rect(a,by,max(1,b-a-(min(b-a,bh)*.5 if kind=='arrow' else 0)),bh)
            bars[n.id]=(n,Rect(a,by,b-a,bh),st,icon,label,lr,kind)
        y+=lh
    natural_h=y+pad; scale=min(1,height/natural_h); ox=origin[0]+(width-width*scale)/2; oy=origin[1]+(height-natural_h*scale)/2
    X=lambda v:round(ox+v*scale,3);Y=lambda v:round(oy+v*scale,3);S=lambda v:round(v*scale,3)
    data={'width':width,'height':height,'shapes':[],'texts':[],'images':[],'connectors':[],'warnings':[],'nodes':{},'periods':{},'type':'gantt','title':g.title,'background':gs['background-color'],'scale':scale}
    shape,text=drawing_helpers(data,X,Y,S)
    if g.title:
        tr=Rect(pad,pad,min(width-2*pad,title_style.get('width',width-2*pad)),title_h)
        if title_style.get('background-color'):shape(tr,title_style,'Title background',layer='background')
        text(g.title,tr,title_style,'Title',bool(title_style.get('background-color')))
    shape(Rect(pad,y0,label_w,major_h+minor_h),label_style,'Timeline corner',layer='background')
    for p,r,st in headers:
        item=shape(r,st,p.id,layer='background');text(p.attrs.get('label',p.id).replace('\\n','\n'),r,st,p.id)
        data['periods'][p.id]={**item,'parent':p.parent,'weight':p.weight,'label':p.attrs.get('label',p.id)}
    for l,r,st in lane_rows:
        shape(r,st,'Lane '+l.id,layer='background')
        lr=Rect(r.x,r.y,label_w,r.h);ls=style.get(base+[('lane',l.attrs.get('class','').split()),('lane-label',[])])
        shape(lr,ls,'Lane label '+l.id,layer='background');text(l.attrs.get('label',l.id).replace('\\n','\n'),lr,ls,'Lane label '+l.id)
        for a,b,leaf,parent in leaves:
            ctx=base+[('lane',l.attrs.get('class','').split())]
            if parent:ctx+=[('period',['major',*parent.attrs.get('class','').split()])]
            ctx+=[('period',['minor' if parent else 'major',*leaf.attrs.get('class','').split()]),('grid',[])]
            grid=style.get(ctx)
            shape(Rect(a,r.y,b-a,r.h),grid,'Timeline cell '+leaf.id,layer='background')
    for n,r,st,icon,label,lr,kind in bars.values():
        if kind in ('circle','square','arrow'):st={**st,'border-radius':0}
        item=shape(r,st,n.id,kind={'circle':'ellipse','square':'rect'}.get(kind,kind));data['nodes'][n.id]={**item,'type':'bar','lane':n.lane,'attrs':n.attrs}
        if icon:
            path,iw,ih,size,ig=icon;p=st['padding']; external=st.get('label-position','bottom' if kind in ('circle','square') else 'inside')!='inside'
            if external:
                # External label and icon share the measured label region.
                target=lr; size=min(size,lr.h,max(0,lr.w-2*p-ig-st['font-size']))
            elif kind in ('circle','square'):
                # Keep marker geometry and center the icon; put its label below by default.
                target=Rect(r.x,r.y,r.w,r.h*.55); size=min(size,r.w*.75,target.h*.9);p=(r.w-size)/2;ig=0
            else:
                target=lr;size=min(size,lr.h,max(0,lr.w-2*p-ig-st['font-size']))
            if size<=0: raise DiagramError(f'{n.id}: アイコンを配置する幅が不足しています')
            f=size/max(iw,ih);dw,dh=iw*f,ih*f
            data['images'].append({'path':str(path),'x':X(target.x+p+(size-dw)/2),'y':Y(target.cy-dh/2),'w':S(dw),'h':S(dh),'name':n.id+' icon','node':n.id,'icon':n.attrs['icon']})
            offset=p+size+ig
            if not external and kind in ('circle','square'):
                text(label,Rect(r.x,r.y+r.h*.55,r.w,r.h*.45),{**st,'padding':0},n.id)
            else:text(label,Rect(lr.x+offset,lr.y,lr.w-offset-p,lr.h),{**st,'padding':0},n.id)
        else:text(label,lr,st,n.id)
    if scale<.65:data['warnings'].append('図が縮小されています。描画領域を広げるか図を分割してください。')
    return data
