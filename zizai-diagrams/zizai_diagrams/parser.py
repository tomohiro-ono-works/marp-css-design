"""Line-oriented Zizai graph notation; no execution of input."""
from dataclasses import dataclass, field
import re, shlex, math

class DiagramError(ValueError): pass
@dataclass
class Node:
    id: str
    kind: str
    attrs: dict
    lane: str | None = None
@dataclass
class Edge:
    source: str
    target: str
    attrs: dict = field(default_factory=dict)
@dataclass
class Lane:
    id: str
    attrs: dict
@dataclass
class Period:
    id: str
    attrs: dict
    parent: str | None = None
    weight: float = 1.0

@dataclass
class Graph:
    kind: str
    title: str = ''
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    lanes: dict[str, Lane] = field(default_factory=dict)
    periods: dict[str, Period] = field(default_factory=dict)

ID = re.compile(r'^[\w.-]+$', re.UNICODE)

def attrs(tokens, allowed):
    result = {}
    for token in tokens:
        key, sep, val = token.partition('=')
        if not sep or key not in allowed or key in result or not val:
            raise DiagramError(f'不正または未対応の属性: {token}')
        result[key] = val
    return result

def arrow_tokens(line):
    # Separate arrows outside quoted strings, including A->B.
    out=[]; quote=None; escaped=False; i=0
    while i<len(line):
        c=line[i]
        if escaped: out.append(c); escaped=False
        elif c=='\\' and quote!='\'': out.append(c); escaped=True
        elif quote:
            out.append(c)
            if c==quote: quote=None
        elif c in ('"', "'"): quote=c; out.append(c)
        elif line[i:i+2]=='->': out.append(' -> '); i+=1
        else: out.append(c)
        i+=1
    return shlex.split(''.join(out), comments=False, posix=True)

def has_arrow(line):
    quote=None; escaped=False
    for i,c in enumerate(line):
        if escaped: escaped=False; continue
        if c=='\\' and quote!='\'': escaped=True; continue
        if quote:
            if c==quote: quote=None
        elif c in ('"', "'"): quote=c
        elif line[i:i+2]=='->': return True
    return False

def parse(source: str) -> list[Graph]:
    graphs=[]; graph=None; lane=None; period=None
    for lineno, raw in enumerate(source.splitlines(),1):
        line=raw.strip()
        if not line or line.startswith('<!--') and line.endswith('-->'): continue
        try:
            if line.startswith(':: graph '):
                tokens=shlex.split(line)
                if len(tokens)!=3 or tokens[2] not in ('bpmn','swimlane','gantt'): raise DiagramError(':: graph bpmn / swimlane / gantt のみ対応')
                kind=tokens[2]
                if graph is None: graph=Graph(kind)
                else:
                    if graph.kind!=kind or lane or period: raise DiagramError('閉じる図の種類またはレーンが不一致')
                    validate(graph); graphs.append(graph); graph=None
                continue
            if graph is None: raise DiagramError('図の外側に記述があります')
            if line.startswith('# '):
                if graph.title: raise DiagramError('タイトルは1つのみ')
                graph.title=line[2:].strip(); continue
            if line==':::':
                if lane is None and period is None: raise DiagramError('閉じるコンテナがありません')
                lane=None; period=None; continue
            if line.startswith('::: lane '):
                if lane or period: raise DiagramError('コンテナの入れ子は未対応')
                tokens=shlex.split(line); ident=tokens[2]
                if not ID.fullmatch(ident) or ident in graph.lanes: raise DiagramError('不正または重複のレーンID')
                graph.lanes[ident]=Lane(ident,attrs(tokens[3:],{'label','class'})); lane=ident; continue
            if graph.kind=='gantt':
                tokens=shlex.split(line)
                if line.startswith('::: period '):
                    if lane or period: raise DiagramError('大ピリオドは図の直下に定義してください')
                    ident=tokens[2]; add_period(graph,ident,tokens[3:],None); period=ident
                elif tokens[0]=='period':
                    if period is None or len(tokens)<2: raise DiagramError('中ピリオドは大ピリオド内に定義してください')
                    add_period(graph,tokens[1],tokens[2:],period)
                elif tokens[0]=='bar':
                    if lane is None or len(tokens)<2: raise DiagramError('bar はレーン内に定義してください')
                    ident=tokens[1]
                    if not ID.fullmatch(ident) or ident in graph.nodes: raise DiagramError('不正または重複のbar ID')
                    a=attrs(tokens[2:],{'label','start','end','class','icon'})
                    if not {'label','start','end'} <= a.keys(): raise DiagramError('barにはlabel、start、endが必要です')
                    graph.nodes[ident]=Node(ident,'bar',a,lane)
                else: raise DiagramError('ガントチャートはperiod / lane / bar のみ対応')
                continue
            if has_arrow(line):
                tokens=arrow_tokens(line); ids=[]; i=0
                while i<len(tokens):
                    if not ID.fullmatch(tokens[i]): raise DiagramError('不正な接続先ID')
                    ids.append(tokens[i]); i+=1
                    if i==len(tokens) or tokens[i]!='->': break
                    i+=1
                    if i==len(tokens): raise DiagramError('接続先がありません')
                if len(ids)<2: raise DiagramError('エッジ構文が不正です')
                a=attrs(tokens[i:],{'label','class'})
                if len(ids)>2 and a: raise DiagramError('連鎖エッジの属性は個別エッジで指定してください')
                graph.edges.extend(Edge(s,t,dict(a)) for s,t in zip(ids,ids[1:])); continue
            tokens=shlex.split(line)
            if len(tokens)<2 or tokens[0] not in ('node','start','end','check','parallel'): raise DiagramError('未対応のノード定義')
            kind,ident=tokens[:2]
            if not ID.fullmatch(ident) or ident in graph.nodes: raise DiagramError('不正または重複のノードID')
            graph.nodes[ident]=Node(ident,kind,attrs(tokens[2:],{'label','description','detail','class','icon'}),lane)
            if kind!='node' and 'icon' in graph.nodes[ident].attrs: raise DiagramError('icon は通常ノードのみ対応')
        except ValueError as e: raise DiagramError(f'{lineno}行目: {e}') from e
    if graph is not None: raise DiagramError('図の終了記法がありません')
    if not graphs: raise DiagramError('図がありません')
    return graphs

def add_period(g, ident, tokens, parent):
    if not ID.fullmatch(ident) or ident in g.periods: raise DiagramError('不正または重複のピリオドID')
    a=attrs(tokens,{'label','weight','class'})
    try: w=float(a.get('weight',1))
    except ValueError: raise DiagramError('weightは有限の正数が必要です') from None
    if not math.isfinite(w) or w<=0: raise DiagramError('weightは有限の正数が必要です')
    g.periods[ident]=Period(ident,a,parent,w)

def period_order(g):
    """Map each ID to inclusive leaf indices, supporting parent references too."""
    out={}; i=0
    for p in g.periods.values():
        if p.parent is not None: continue
        children=[c for c in g.periods.values() if c.parent==p.id]
        start=i
        for c in children:
            out[c.id]=(i,i); i+=1
        if not children: i+=1
        out[p.id]=(start,i-1)
    return out

def period_ref(value, default):
    """ID[:fraction], start defaults to 0 and end to 1."""
    ident, sep, fraction = value.partition(':')
    if not ID.fullmatch(ident): raise DiagramError(f'不正なピリオド参照: {value}')
    if not sep: return ident, default
    try: f=float(fraction)
    except ValueError: f=-1
    if not math.isfinite(f) or not 0<=f<=1: raise DiagramError(f'ピリオド内の位置は0～1: {value}')
    return ident,f


def validate(g):
    if g.kind=='gantt':
        if not g.periods or not g.lanes or not g.nodes: raise DiagramError('ガントチャートにはperiod、lane、barが必要です')
        order=period_order(g)
        for n in g.nodes.values():
            a=n.attrs; start,_=period_ref(a['start'],0); end,_=period_ref(a['end'],1)
            if start not in order or end not in order: raise DiagramError(f'{n.id}: 未定義ピリオド')
            if order[start][0]>order[end][1]: raise DiagramError(f'{n.id}: 開始が終了より後です')
        return
    if not g.nodes: raise DiagramError('ノードがありません')
    if g.kind=='swimlane' and (not g.lanes or any(n.lane is None for n in g.nodes.values())): raise DiagramError('スイムレーンではすべてのノードにレーンが必要です')
    if g.lanes and any(n.lane is None for n in g.nodes.values()): raise DiagramError('レーン使用時は全ノードの所属が必要です')
    for e in g.edges:
        if e.source not in g.nodes or e.target not in g.nodes: raise DiagramError(f'未定義ノード: {e.source} -> {e.target}')
