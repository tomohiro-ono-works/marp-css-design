"""Logical pixel layout, shared by PPTX and JSON consumers."""
from collections import defaultdict, deque
from dataclasses import dataclass
import heapq, itertools, math, unicodedata
from .parser import DiagramError
from .style import Style
from .icons import IconRegistry

@dataclass
class Rect:
    x:float; y:float; w:float; h:float
    @property
    def right(self):return self.x+self.w
    @property
    def bottom(self):return self.y+self.h
    @property
    def cy(self):return self.y+self.h/2


def ranks(g):
    adj=defaultdict(list)
    for e in g.edges: adj[e.source].append(e.target)
    state={}; feedback=set(); order=[]
    def visit(n):
        state[n]=1
        for t in adj[n]:
            if state.get(t)==1: feedback.add((n,t))
            elif not state.get(t):visit(t)
        state[n]=2; order.append(n)
    incoming={e.target for e in g.edges}
    seeds=[n.id for n in g.nodes.values() if n.kind=='start']+[n for n in g.nodes if n not in incoming]+list(g.nodes)
    for n in seeds:
        if n not in state:visit(n)
    rank=dict.fromkeys(g.nodes,0)
    for n in reversed(order):
        for t in adj[n]:
            if (n,t) not in feedback:rank[t]=max(rank[t],rank[n]+1)
    main=set(); n=seeds[0]
    while n not in main:
        main.add(n)
        targets=[t for t in adj[n] if (n,t) not in feedback]
        if not targets:break
        # Prefer a branch that reaches an end without feedback.
        def reaches_end(t, seen):
            if g.nodes[t].kind=='end':return True
            if t in seen:return False
            return any(reaches_end(u,seen|{t}) for u in adj[t] if (t,u) not in feedback)
        n=next((t for t in targets if reaches_end(t,set())),targets[0])
    return rank,main,feedback


def simplify(points):
    out=[]
    for p in points:
        if out and p==out[-1]:continue
        if len(out)>1:
            a,b=out[-2:]; dx1=b[0]-a[0]; dx2=p[0]-b[0];dy1=b[1]-a[1];dy2=p[1]-b[1]
            if (dx1==dx2==0 and dy1*dy2>0) or (dy1==dy2==0 and dx1*dx2>0):out.pop()
        out.append(p)
    return out


def route_all(g, boxes, bounds, feedback):
    # A rectilinear visibility grid with an obstacle margin; all ports are fixed.
    c=8; stub=14; left,top,right,bottom=bounds
    obstacles=[(r.x-c,r.y-c,r.right+c,r.bottom+c) for r in boxes.values()]
    xs={left,right}; ys={top,bottom}
    for r in boxes.values():
        xs.update([r.x-stub,r.right+stub,r.x-c,r.right+c]);ys.update([r.y-c,r.bottom+c,r.cy])
    # Extra track in each channel to reduce edge sharing.
    def augment(v):
        a=sorted(v);return sorted(set(a+[(x+y)/2 for x,y in zip(a,a[1:]) if y-x>=24]))
    xs=augment(xs);ys=augment(ys)
    xi={x:i for i,x in enumerate(xs)};yi={y:i for i,y in enumerate(ys)}
    def blocked(p,q):
        x,y=p;u,v=q
        for a,b,d,e in obstacles:
            if y==v and b<y<e and min(x,u)<d and max(x,u)>a:return True
            if x==u and a<x<d and min(y,v)<e and max(y,v)>b:return True
        return False
    used=defaultdict(int); output=[]
    for edge in g.edges:
        a,b=boxes[edge.source],boxes[edge.target]
        start=(a.right,a.cy);end=(b.x,b.cy)
        s=(xi[a.right+stub],yi[a.cy]);t=(xi[b.x-stub],yi[b.cy]); goal=(xs[t[0]],ys[t[1]])
        loop=(edge.source,edge.target) in feedback
        lower=max(a.bottom,b.bottom)+c
        first=(*s,0,not loop);dist={first:0}; prev={}; queue=[(0,0,first)]; seq=itertools.count(1); found=None
        while queue:
            _,_,state=heapq.heappop(queue); i,j,di,passed=state; current=dist[state]
            if (i,j)==t and passed:found=state;break
            for ni,nj,nd in ((i+1,j,0),(i-1,j,0),(i,j+1,1),(i,j-1,1)):
                if not(0<=ni<len(xs) and 0<=nj<len(ys)):continue
                if state==first and ni<i:continue
                if (ni,nj)==t and ni<i:continue
                p=(xs[i],ys[j]);q=(xs[ni],ys[nj]);key=tuple(sorted((p,q)))
                if loop and ni<i and p[1]<lower:continue
                if blocked(p,q):continue
                length=abs(p[0]-q[0])+abs(p[1]-q[1]); cost=current+length+20*(di!=nd)+used[key]*60
                st=(ni,nj,nd,passed or q[1]>=lower)
                if cost>=dist.get(st,float('inf')):continue
                dist[st]=cost;prev[st]=state
                h=abs(q[0]-goal[0])+abs(q[1]-goal[1]);heapq.heappush(queue,(cost+h,next(seq),st))
        if found is None:raise DiagramError(f'経路を確保できません: {edge.source} -> {edge.target}。CSSの余白を広げてください。')
        points=[]; st=found
        while True:
            points.append((xs[st[0]],ys[st[1]]))
            if st==first:break
            st=prev[st]
        points.reverse()
        for p,q in zip(points,points[1:]):used[tuple(sorted((p,q)))]+=1
        output.append(simplify([start,*points,end]))
    return output


def drawing_helpers(data,X,Y,S):
    def shape(r,st,name,kind='rect',layer='node'):
        item={'kind':kind,'x':X(r.x),'y':Y(r.y),'w':S(r.w),'h':S(r.h),'fill':st.get('background-color'),'radius':S(st.get('border-radius',0)),'borderColor':st.get('border-color'),'borderWidth':S(st.get('border-width',0)),'shadow':False,'name':name,'layer':layer};item.update(borderStyle=st.get('border-style','solid'),opacity=st.get('opacity',1),backgroundOpacity=st.get('background-opacity',1));data['shapes'].append(item);return item
    def text(label,r,st,name,center=True):
        if not label:return
        size=st.get('font-size',15);bold=st.get('font-weight') in ('bold','700');p=st.get('padding',0)
        # Deterministic wrap based on East Asian character width.
        lines=[]
        for para in label.split('\n'):
            line='';acc=0
            for ch in para:
                cw=size*(1.03 if unicodedata.east_asian_width(ch) in ('W','F','A') else .6)
                if line and acc+cw>max(1,r.w-2*p):lines.append(line);line='';acc=0
                line+=ch;acc+=cw
            lines.append(line)
        lh=size*1.23
        available=max(1,r.h-2*p) if 'vertical-align' in st else r.h
        if len(lines)*lh>available+1e-8: data['warnings'].append(f'{name}: 文字を枠内に収めるため縮小');size*=available/(len(lines)*lh);lh=size*1.23
        valign=st.get('vertical-align','middle'); ty=r.y+p if valign=='top' else r.y+r.h-p-len(lines)*lh if valign=='bottom' else r.y+(r.h-len(lines)*lh)/2
        align=st.get('text-align','center' if center else 'left')
        for i,line in enumerate(lines):
            data['texts'].append({'x':X(r.x+p),'y':Y(ty+i*lh),'w':S(max(1,r.w-2*p)),'h':S(lh),'fontSize':S(size),'text':line,'bold':bold,'color':st.get('color') or '000000','fontFamily':st.get('font-family','Meiryo'),'name':name,'center':align=='center','align':align,'opacity':st.get('opacity',1)})
    return shape,text


def layout(g, width=1280, height=720, css='', origin=(0,0), icon_dir=None):
    if not all(math.isfinite(v) and v>0 for v in (width,height)):raise DiagramError('描画領域の寸法は正数が必要です')
    if g.kind=='gantt':
        from .gantt import layout_gantt
        return layout_gantt(g,width,height,css,origin,icon_dir)
    style=Style(css); base=[('graph',[g.kind])]; gs=style.get(base)
    pad=max(22,gs['padding']); gap=max(38,gs['gap']);rowgap=max(32,gs['row-gap'])
    title_style=style.get(base+[('title',[])])
    title_h=title_style['height'] if g.title else 0
    lane_label=style.get(base+[('lane-label',[])])
    lane_width=lane_label['width'] if g.lanes else 0
    rank,main,feedback=ranks(g);node_styles={}; sizes={};lane_styles={};icons={}
    registry=IconRegistry(icon_dir) if any(n.attrs.get('icon') for n in g.nodes.values()) else None
    def context(n):
        if not n.lane:return base
        l=g.lanes[n.lane];return base+[('lane',l.attrs.get('class','').split())]
    for n in g.nodes.values():
        st=style.get(context(n)+[('node',[n.kind,*n.attrs.get('class','').split()])]);node_styles[n.id]=st
        w=max(st['width'],st.get('min-width',0)); h=max(st['height'],st.get('min-height',0))
        if n.attrs.get('icon'):
            ist=style.get(context(n)+[('node',[n.kind,*n.attrs.get('class','').split()]),('icon',[])])
            path,iw,ih=registry.get(n.attrs['icon']); size=ist['width']; ig=ist['gap']; p=st['padding']
            if size<=0:raise DiagramError('icon width は正数が必要です')
            w=max(w,2*p+size+ig+st['font-size']*4);h=max(h,2*p+size)
            icons[n.id]=(path,iw,ih,size,ig)
        if w<12 or h<12:raise DiagramError('ノードの幅・高さは12px以上必要です')
        sizes[n.id]=(w,h)
    maxrank=max(rank.values()); colw=[max(sizes[n][0] for n in g.nodes if rank[n]==i) for i in range(maxrank+1)]
    # Columns follow graph topology, not node definition order.
    xcols=[]; x=pad+lane_width+24
    for w in colw:xcols.append(x+w/2);x+=w+gap
    inner_right=x-gap+pad; natural_w=inner_right+pad
    boxes={};lane_rects={}; slot=defaultdict(list)
    if g.lanes:
        y=pad+title_h+14
        for lid,l in g.lanes.items():
            ls=style.get(base+[('lane',l.attrs.get('class','').split())]);lane_styles[lid]=ls
            members=[n for n in g.nodes if g.nodes[n].lane==lid]
            byrank=defaultdict(list)
            for n in members:byrank[rank[n]].append(n)
            rh=max((sizes[n][1] for n in members),default=54); count=max((len(v) for v in byrank.values()),default=1)
            p=max(22,ls['padding']);lh=max(ls['min-height'],count*rh+(count-1)*rowgap+2*p)
            lane_rects[lid]=Rect(pad,y,natural_w-2*pad,lh)
            for r,ids in byrank.items():
                for i,n in enumerate(ids):
                    w,h=sizes[n]; cy=y+lh/2+(i-(len(ids)-1)/2)*(rh+rowgap);boxes[n]=Rect(xcols[r]-w/2,cy-h/2,w,h)
            y+=lh
        natural_h=y+pad
        routing_top=pad+title_h+3; routing_bottom=natural_h-7
    else:
        rh=max(h for w,h in sizes.values()); y=pad+title_h+40
        for n in sorted(g.nodes,key=lambda n:(n not in main,rank[n],n)):
            r=rank[n]; i=0 if n in main else 1
            while i in slot[r]:i+=1
            slot[r].append(i);w,h=sizes[n];boxes[n]=Rect(xcols[r]-w/2,y+i*(rh+rowgap)+(rh-h)/2,w,h)
        natural_h=max(r.bottom for r in boxes.values())+pad+44
        routing_top=pad+title_h+8;routing_bottom=natural_h-10
    paths=route_all(g,boxes,(pad+lane_width+5,routing_top,natural_w-10,routing_bottom),feedback)
    scale=min(width/natural_w,height/natural_h); ox=origin[0]+(width-natural_w*scale)/2;oy=origin[1]+(height-natural_h*scale)/2
    X=lambda x:round(ox+x*scale,3);Y=lambda y:round(oy+y*scale,3);S=lambda x:round(x*scale,3)
    data={'width':width,'height':height,'shapes':[],'texts':[],'images':[],'connectors':[],'warnings':[],'nodes':{},'type':g.kind,'title':g.title,'background':gs['background-color'],'scale':scale}
    shape,text= drawing_helpers(data,X,Y,S)
    if g.title:text(g.title,Rect(pad,pad,natural_w-2*pad,title_h),title_style,'Title',False)
    for lid,r in lane_rects.items():
        shape(r,lane_styles[lid],f'Lane {lid}',layer='background')
        lr=Rect(r.x,r.y,lane_width,r.h);shape(lr,lane_label,f'Lane label {lid}',layer='background');text(g.lanes[lid].attrs.get('label',lid),lr,lane_label,f'Lane label {lid}')
    for n in g.nodes.values():
        r=boxes[n.id];st=node_styles[n.id];kind='ellipse' if n.kind in ('start','end') else 'diamond' if n.kind in ('check','parallel') else 'rect'
        item=shape(r,st,n.id,kind);data['nodes'][n.id]={**item,'rank':rank[n.id],'lane':n.lane,'type':n.kind,'attrs':n.attrs}
        label=n.attrs.get('label',n.id if n.kind=='node' else '')
        if n.kind=='node':
            if n.id in icons:
                path,iw,ih,size,ig=icons[n.id]; p=st['padding']; f=size/max(iw,ih); dw,dh=iw*f,ih*f
                data['images'].append({'path':str(path),'x':X(r.x+p+(size-dw)/2),'y':Y(r.cy-dh/2),'w':S(dw),'h':S(dh),'name':n.id+' icon','node':n.id,'icon':n.attrs['icon']})
                offset=p+size+ig
                text(label,Rect(r.x+offset,r.y,r.w-offset-p,r.h),{**st,'padding':0},n.id)
            else:text(label,r,st,n.id)
        else:
            if n.kind in ('check','parallel'):text('×' if n.kind=='check' else '+',r,st,n.id+' symbol')
            if label:text(label,Rect(r.x+r.w/2-83,r.y-25,166,24),style.get(base+[('label',[])]),n.id+' label')
    for i,(e,points) in enumerate(zip(g.edges,paths)):
        st=style.get(base+[('edge',e.attrs.get('class','').split())]); data['connectors'].append({'source':e.source,'target':e.target,'points':[[X(x),Y(y)] for x,y in points],'color':st['stroke'],'width':S(st['stroke-width']),'arrow':'end','feedback':(e.source,e.target) in feedback,'label':e.attrs.get('label','')})
        if e.attrs.get('label'):
            segs=[(p,q) for p,q in zip(points,points[1:]) if p[1]==q[1]]
            p,q=max(segs,key=lambda z:abs(z[1][0]-z[0][0]));mid=(p[0]+q[0])/2
            text(e.attrs['label'],Rect(mid-35,p[1]-22,70,20),st,f'Edge {i+1} label')
    if scale<.65:data['warnings'].append('図が縮小されています。描画領域を広げるか図を分割してください。')
    return data
