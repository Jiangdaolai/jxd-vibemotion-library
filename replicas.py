"""同一个模板内的两种形态和两个实际画幅。"""
import re
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote, urlencode

LAYOUTS={'4:3':[1440,1080],'3:4':[1080,1440]}
VARIANTS=['original','geometry']
COMPOSITIONS={
    'UiAeNeonPathSystem':'UiAeNeonPathPortrait','UiAeNeonPathReplicaV3':'UiAeNeonPathReplicaExactV3',
    'UiAeNeonMessageJourney':'UiAeNeonMessageWide','KnowledgeWorld':'WideKnowledgeWorld'
}

def shot(a):
    if a['origin']!='shots':return a
    a['composition']=COMPOSITIONS.get(a['symbol'],a['symbol'])
    if any('复刻' in label for label in [a['title'],*a.get('tags',[])]) or 'Replica' in a['symbol']:
        a.update(replica={'motion':a['source'],'adapter':'primitives','styleNames':{}},variants=VARIANTS,ratios=list(LAYOUTS),layouts=LAYOUTS)
        if a['version']=='1.0.0':a['version']='1.1.0'
        if a['symbol']=='UiAeNeonPathReplicaV3':a.update(frames=1967,fps=60)
    return a

def uploaded(body,files,entry):
    if 'replica' not in body:return {}
    declaration=body['replica']
    if not isinstance(declaration,dict) or body['kind']!='template':raise ValueError('复刻信息应附在模板源码包中')
    if declaration.get('approved') is not True:raise ValueError('复刻试样确认后才能登记成套预览')
    motion=declaration.get('motion','')
    if not motion or motion not in files:raise ValueError('需要登记源码包中实际使用的共享运动文件')
    if motion!=entry:
        import posixpath
        seen=set();pending=[entry]
        while pending:
            name=pending.pop()
            if name in seen:continue
            seen.add(name)
            links=re.findall(r'''(?:from\s+|import\s*(?:\(\s*)?|require\s*\(\s*)['"](\.[^'"]+)['"]''',files[name])
            for link in links:
                stem=posixpath.normpath(posixpath.join(posixpath.dirname(name),link))
                candidates=[stem,*[base+ext for base in (stem,stem+'/index') for ext in ('.js','.mjs','.jsx','.ts','.tsx')]]
                pending.extend(next(([p] for p in candidates if p in files),[]))
        if motion not in seen:raise ValueError('登记的运动文件应由复刻入口或其依赖引用')
    return {'replica':{'motion':motion,'adapter':'primitives','approved':True,'styleNames':{}},'variants':VARIANTS,'ratios':list(LAYOUTS),'layouts':LAYOUTS}

def views(a):
    spec=a.get('replica')
    if not spec:return []
    media=spec.get('media',{});rows=[]
    for variant in VARIANTS:
        for index,(ratio,size) in enumerate(a['layouts'].items()):
            for style,files in media.get(variant,{'':None}).items():
                args={'variant':variant,'ratio':ratio}
                if style:args['style']=style
                url='/files/previews/'+quote(files[index]) if files else '/preview/'+quote(a['id'])+'?'+urlencode(args)
                rows.append({**args,'style':style,'size':size,'url':url,'type':'video' if files else 'player'})
    return rows

def setup(a,spec):
    if not a.get('replica'):return a,{}
    if not spec.get('variant'):
        ratio=spec.get('ratio')
        if not ratio:return a,{}
        if ratio not in LAYOUTS and re.fullmatch(r'[1-9]\d*:[1-9]\d*',ratio):
            if Fraction(*map(int,ratio.split(':')))==Fraction(a['width'],a['height']):return a,{}
    ratio=spec.get('ratio') or '4:3';variant=spec.get('variant') or 'original'
    if ratio not in a['layouts'] or variant not in VARIANTS:raise ValueError('复刻模板仅支持横屏 4∶3、竖屏 3∶4 和两种已登记形态')
    width,height=a['layouts'][ratio]
    return {**a,'width':width,'height':height},{'variant':variant}
