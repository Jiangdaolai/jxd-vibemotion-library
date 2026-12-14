"""竖屏调用的唯一解析入口。原资产、版本和作者变体仍由目录管理。"""
import hashlib
from pathlib import Path
from urllib.parse import urlencode

from store import ROOT, get, portable

RATIO = '3:4'
SIZE = (1080, 1440)

# 作者镜头卡标出的区段，各自回到同一份原工程取景。
AUTHOR_SCENES = {
    'brand-ink-open': ('SceneOpen', 0, 83),
    'spotlight-hero-card': ('SceneOpen', 82, 138),
    'deck-deal-flyin': ('SceneFlyIn', 36, 78),
    'type-and-filter': ('SceneFlyIn', 118, 72),
    'document-typewriter-reveal': ('SceneWbr', 0, 110),
    'list-stack-press': ('ScenePapers', 18, 71),
    'row-embed': ('SceneDetail', 12, 57),
    'outro-group-photo-launch': ('SceneOutroLive', 0, 145),
    'paper-title-card': ('PaperTitleCard', 0, 55),
}
SKILL_SCENES = {
    '3d-chladni-render': ('Chladni', 180), 'brand-launch-video-star': ('BrandLaunch', 180),
    'colorize': ('ColorReveal', 84), 'disney-animation-rule-skill': ('Bounce', 120),
    'fisheye-motion': ('Fisheye', 90), 'light-spotlight-render': ('Spotlight', 126),
    'perspective-illusion': ('Perspective', 210), 'pixel2motion': ('LogoReveal', 90),
    'printed-curtain-render': ('Curtain', 120), 'remotion-3d-ticker': ('Gallery', 220),
    'remotion-candlestick': ('Candles', 180), 'remotion-code-motion-explainer': ('Rectifier', 180),
    'remotion-vinyl-player': ('RecordPlayer', 168), 'threejs-earth-render': ('EarthRoute', 150),
}

CONTROL_DEMOS = {
    'accordion':'closed','alert-dialog':'closed','blur-in':'hidden','button':'idle',
    'checkbox':'unchecked','combobox':'closed','command-menu':'closed','command-menu-item':'idle',
    'context-menu':'closed','dialog':'closed','drawer':'closed','dropdown-menu':'closed',
    'dropdown-menu-item':'idle','input':'idle','message-bubble':'hidden','popover':'closed',
    'radio':'unchecked','select':'closed','select-item':'idle','sheet':'closed','switch':'unchecked',
    'tabs':'Password','toast':'hidden','toggle-group':'Yearly','tooltip':'hidden',
}
NUMERIC_DEMOS = {
    'progress':('value',0,92), 'slider':('value',12,82), 'stepper':('activeIndex',0,2),
    'select-menu':('selectedIndex',0,2),'resizable':('ratio',.26,.72),
    'backdrop':('padding',0,13),'ascii-render':('intensity',0,1),
    'camera-lens':('distortion',0,.7),'pixelate-region':('cellSize',1,40),'halftone-print':('dotSize',4,24),
    'sustained-glitch':('intensity',0,1),'dynamic-grid':('opacity',.08,.88),
    'grain-overlay':('opacity',0,.15),'vignette':('intensity',.05,1),
}

def query_url(endpoint, asset, spec):
    values = {k:spec[k] for k in ('version','ratio','variant','variation','style') if spec.get(k)}
    return f'/{endpoint}/{asset["id"]}?' + urlencode(values)

def descriptor(a):
    if a.get('kind') != 'template':
        return None
    spec = {'version':a['version'],'ratio':RATIO,'variant':'original'}
    size = a.get('layouts',{}).get(RATIO,SIZE)
    return {'ratio':RATIO,'size':list(size),'publicDirectory':portable(public_directory(a)),
            'preview':query_url('preview',a,spec), 'code':query_url('api/code',a,spec),
            'config':query_url('api/config',a,spec)}

def cover_path(a):
    base=ROOT/'previews/portrait'
    revision=hashlib.sha256((a['version']+'|'+a.get('fingerprint','')).encode()).hexdigest()[:12]
    return base/(a['id']+'-'+revision+'.jpg')

def public_directory(a):
    return a.get('publicPath') or str(ROOT/'public')

def selected_config(a, base, spec):
    if spec.get('ratio') != RATIO or a['kind'] != 'template':
        return base
    result = {**base, 'asset':a['id'],'version':a['version'],'variant':spec.get('variant','original'),'ratio':RATIO}
    for k in ('variation','style'):
        if spec.get(k):result[k]=spec[k]
    if result['variant']=='geometry' and not spec.get('style'):result.pop('style',None)
    result['entry']='LibraryAsset'
    result['publicDirectory']=portable(public_directory(a))
    result['sourceEntry']=query_url('api/code',a,result)
    return result

def prepare(c, a, spec):
    """返回可运行的实际组件。读取时间线、浏览器和导出走相同的布局与截取区段。"""
    from source_preview import variation
    key = spec.get('variation','')
    if key and not any(v['key']==key for v in a.get('variations',[])):
        raise ValueError('未登记此作者变体')
    if a.get('engine')=='example':
        a=get(c,a['exampleAsset'])
    ident=a['id'].removeprefix(a['origin']+'-')
    start=0
    if a['origin']=='shotcraft' and ident in AUTHOR_SCENES:
        symbol,start,frames=AUTHOR_SCENES[ident]
        source=next(Path(f) for f in a['files'] if Path(f).stem==symbol)
        props={'duration':frames,'words':[{'text':w,'accent':w=='research,'} for w in 'All your team’s research, one place to go.'.split()]} if symbol=='PaperTitleCard' else {}
        a={**a,'source':str(source),'symbol':symbol,'engine':'component','frames':frames,'defaults':props}
    elif a['origin']=='skills' and ident in SKILL_SCENES:
        symbol,frames=SKILL_SCENES[ident]
        a={**a,'engine':'component','symbol':symbol,'source':str(ROOT/'templates/portrait-skills.jsx'),
           'frames':frames,'fps':30,'width':1080,'height':1440,'publicPath':str(ROOT/'public'),'publicOrigin':'studio'}
    elif key:
        v=next(v for v in a['variations'] if v['key']==key)
        if v.get('source'):
            a=variation(a,key)
        else:
            names={'crash-zoom-punch':('CrashZoomReal',120),'flash-cut':('FlashCut',12),'input-morph-assemble':('InputMorphsIntoLogo',90)}
            if key not in names:raise ValueError('此作者变体缺少可运行的源码，使用主镜头源码')
            symbol,frames=names[key]
            source=next(Path(f) for f in a['files'] if Path(f).stem==symbol)
            a={**a,'source':str(source),'symbol':symbol,'engine':'component','frames':frames}
    if spec.get('ratio')!=RATIO:
        if start:
            a={**a,'sceneStart':start}
        return a
    if a.get('replica'):
        return a
    native_width,native_height=a['width'],a['height']
    # 固定舞台的相机使用作者的设计坐标。一般组件则收到真实竖屏逻辑高度，自行换行和重排。
    if a['origin']=='shotcraft' and (ident in AUTHOR_SCENES or ident in ('crash-zoom-punch','type-rhythm-sync') or key=='input-morph-assemble'):
        mode='stage'
    elif native_width<=96 and native_height<=96:
        mode='icon'
    else:
        mode='flow'
    logical_width = 82 if mode=='icon' else min(1440,native_width)
    if a['origin']=='shots' and native_width>native_height:logical_width=native_width
    if ident in ('brand-ink-open','paper-title-card'):mode='flow';logical_width=1820
    camera_focus={'spotlight-hero-card':.5,'deck-deal-flyin':.5,'type-and-filter':.5,'document-typewriter-reveal':.54,
                  'list-stack-press':.5,'row-embed':.5,'crash-zoom-punch':.5}
    if a['origin']=='shotcraft' and ident in camera_focus:mode='camera'
    if a['origin']=='shotcraft' and ident=='crash-zoom-punch' and not key:start=39
    layout={'mode':mode,'width':logical_width,'nativeWidth':native_width,'nativeHeight':native_height,'start':start}
    if mode=='camera':layout['focus']=camera_focus[ident]
    if a['origin']=='remocn' and 'remocn-ui' in Path(a['source']).parts:
        layout['width']=220 if ident in {'checkbox','radio','switch','caret','spinner','cursor','typing-indicator'} else 610
        if a.get('previewBackdrop',{}):layout['ground']=a['previewBackdrop'].get('value')
    if a['origin']=='remocn' and ident in CONTROL_DEMOS:
        layout['demo']={'id':ident,'initial':CONTROL_DEMOS[ident]}
        if Path(a['source']).stem=='index':
            mod=Path(a['source']).parent/('use-'+ident+'-transition.ts')
            if mod.is_file() and 'steps: Step<' in mod.read_text('utf8'):
                layout['hook']=str(mod)
    elif a['origin']=='remocn' and ident in NUMERIC_DEMOS:
        layout['demo']={'id':ident,'numeric':NUMERIC_DEMOS[ident]}
    return {**a,'width':SIZE[0],'height':SIZE[1],'portraitLayout':layout}
