"""Small strict CSS subset: variables, simple/descendant/child selectors."""
from pathlib import Path
import re
from .parser import DiagramError

DEFAULT_CSS=Path(__file__).with_name('theme.css')
PROPS={'background-color','color','border-color','border-width','border-radius','width','height','min-height','min-width','padding','gap','row-gap','font-size','font-weight','font-family','stroke','stroke-width','shape','border-style','opacity','background-opacity','label-position','label-width','label-height','label-gap','text-align','vertical-align','border-bottom','border-top','border-left','border-right','border-collapse','border'}
NUM={'border-width','border-radius','width','height','min-height','min-width','padding','gap','row-gap','font-size','stroke-width','label-width','label-height','label-gap'}
SIMPLE=r'[\w-]*(?:\.[\w-]+)*(?::(?:first-child|nth-child\((?:odd|even|[1-9]\d*)\)))?'

def match_simple(selector, item):
    selector,sep,pseudo=selector.partition(':')
    tag,*classes=selector.split('.')
    if sep:
        index=item[2] if len(item)>2 else None
        if index is None:return False
        rule='1' if pseudo=='first-child' else pseudo[10:-1]
        if not (index%2==1 if rule=='odd' else index%2==0 if rule=='even' else index==int(rule)):return False
    return (not tag or tag==item[0]) and set(classes)<=set(item[1])

def matches(selector, ancestry):
    tokens=re.findall(r'[^\s>]+|>',selector)
    def rec(i,j):
        if j<0 or not match_simple(tokens[i],ancestry[j]): return False
        if i==0:return True
        if tokens[i-1]=='>': return i>=2 and rec(i-2,j-1)
        return any(rec(i-1,k) for k in range(j-1,-1,-1))
    return rec(len(tokens)-1,len(ancestry)-1)

class Style:
    def __init__(self, extra_css=''):
        self.rules=[]; self.variables={}
        css=re.sub(r'/\*.*?\*/','',DEFAULT_CSS.read_text(encoding='utf-8')+'\n'+extra_css,flags=re.S)
        cursor=0
        for m in re.finditer(r'([^{}]+)\{([^{}]*)\}',css):
            if css[cursor:m.start()].strip(): raise DiagramError('CSS構文エラー')
            cursor=m.end(); selectors=m[1].strip(); decl={}
            for d in m[2].split(';'):
                if not d.strip():continue
                k,sep,v=d.partition(':'); k=k.strip(); v=v.strip()
                if not sep or not v: raise DiagramError(f'CSS宣言エラー: {d}')
                if k.startswith('--') and selectors==':root': self.variables[k]=v; continue
                if k not in PROPS or selectors==':root': raise DiagramError(f'未対応CSS: {k}')
                decl[k]=v
            if selectors==':root':continue
            for selector in selectors.split(','):
                selector=selector.strip(); parts=re.findall(r'[^\s>]+|>',selector)
                if not parts or parts[0]=='>' or parts[-1]=='>' or '>>' in selector or any(p!='>' and (not p or not re.fullmatch(SIMPLE,p)) for p in parts): raise DiagramError(f'未対応CSSセレクター: {selector}')
                self.rules.append((selector,decl,(selector.count('.')+selector.count(':'),sum(bool(p.split('.')[0]) for p in parts if p!='>'))))
        if css[cursor:].strip(): raise DiagramError('CSS構文エラー')
        # Validate even selectors that do not match the current graph.
        for _, decl,_ in self.rules:
            for k,v in decl.items(): self.convert(k,v)
    def resolve(self,v,depth=0):
        if depth>20: raise DiagramError('CSS変数の循環参照')
        def substitute(m):
            key=m[1]; fallback=m[2]
            if key not in self.variables and fallback is None: raise DiagramError(f'未定義CSS変数: {key}')
            return self.resolve(self.variables.get(key,fallback).strip(),depth+1)
        return re.sub(r'var\(\s*(--[\w-]+)\s*(?:,\s*([^()]+))?\)',substitute,v)
    def convert(self,k,v):
        v=self.resolve(v)
        if k in ('opacity','background-opacity'):
            try: n=float(v)
            except ValueError: n=-1
            if not 0<=n<=1: raise DiagramError(f'{k}: 0～1のみ対応: {v}')
            return n
        if k in ('border','border-bottom','border-top','border-left','border-right'):
            if v=='none':return (0,None)
            m=re.fullmatch(r'(\d+(?:\.\d+)?)px\s+solid\s+(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})',v)
            if not m:raise DiagramError(f'{k}: none または Npx solid #RRGGBB のみ対応')
            return (float(m[1]),self.convert('border-color',m[2]))
        options={'text-align':('left','center','right'),'vertical-align':('top','middle','bottom'),'border-collapse':('collapse',),'shape':('rect','arrow','circle','square'), 'border-style':('solid','dashed','dotted','none'), 'label-position':('inside','bottom','top')}
        if k in options:
            if v not in options[k]: raise DiagramError(f'{k}: 未対応値: {v}')
            return v
        if k=='width' and re.fullmatch(r'(?:\d+(?:\.\d+)?|\.\d+)%',v):return v
        if k in NUM:
            if not re.fullmatch(r'(?:\d+(?:\.\d+)?|\.\d+)(?:px)?',v): raise DiagramError(f'{k}: pxの非負数のみ対応: {v}')
            return float(v.removesuffix('px'))
        if k in ('color','background-color','border-color','stroke'):
            if v in ('transparent','none'): return None
            if re.fullmatch('#[0-9a-fA-F]{3}',v): v='#'+''.join(c*2 for c in v[1:])
            if not re.fullmatch('#[0-9a-fA-F]{6}',v): raise DiagramError(f'未対応色: {v}')
            return v[1:].upper()
        if k=='font-weight' and v not in ('normal','bold','400','700'): raise DiagramError(f'未対応font-weight: {v}')
        return v.strip('"\'')
    def get(self, ancestry):
        result={}
        for _,decl,_ in sorted((r for r in self.rules if matches(r[0],ancestry)),key=lambda r:r[2]):
            for k,v in decl.items():
                value=self.convert(k,v)
                if k=='border':result.update({'border-width':value[0],'border-color':value[1]})
                else:result[k]=value
        return result
