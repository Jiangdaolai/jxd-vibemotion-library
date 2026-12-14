"""从登记的源码生成浏览器播放器或成片。"""
import hashlib
import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import replicas
import portrait
from pathlib import Path

from store import ROOT, connect, get

ENGINES={'component','shots','shotcraft','plugin'}
CACHE=ROOT/'runtime/cache'
LOCKS={}
GUARD=threading.Lock()

def browser_path():
    """优先使用用户指定的浏览器，其次使用本机已经安装的浏览器。"""
    explicit = os.environ.get('REMOTION_BROWSER_EXECUTABLE')
    if explicit:
        return explicit
    if os.name == 'nt':
        for folder in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
            if base := os.environ.get(folder):
                for suffix in ('Google/Chrome/Application/chrome.exe', 'Microsoft/Edge/Application/msedge.exe'):
                    candidate = Path(base) / suffix
                    if candidate.is_file():
                        return str(candidate)
    return shutil.which('google-chrome') or shutil.which('chromium')

def variation(asset,key):
    if not key:return asset
    v=next((x for x in asset.get('variations',[]) if x['key']==key),None)
    if not v:raise ValueError('未登记此变体')
    if not v.get('source'):return portrait.prepare(None,asset,{'variation':key})
    return {**asset,'source':v['source'],'files':[v['source']],'symbol':v['symbol'],'engine':'shotcraft','version':asset['version'],'variantKey':key}

def resolve_spec(asset,spec):
    overrides=spec.get('params') or {}
    if not isinstance(overrides,dict):raise ValueError('参数必须是对象')
    if spec.get('style') and asset['id']!='account-wall':
        with connect() as c:s=get(c,spec['style'])
        if asset['id'] not in s.get('compatible',[]) and asset['origin'] not in s.get('compatibleOrigins',[]):raise ValueError('风格与模板不兼容')
        if asset['origin']=='effects':
            t=s['tokens']
            if t.get('scheme')=='light' and asset.get('ground','dark')=='dark':
                with connect() as c:house=get(c,'effects-theme-house')['tokens']
                t={**t,'scheme':'dark',**{k:house[k] for k in ('bg','bgDeep','surface','ink','body','muted')}}
            overrides={'theme':t,**overrides}
        else:overrides={**s['tokens'],**overrides}
    if asset['id'] in ('remocn-outline-trace','remocn-glyph-anatomy','remocn-stretch-in'):
        if not overrides.get('fontUrl') or overrides['fontUrl'].endswith('w2boKoduKmMEVuDyYMZg.ttf'):
            font='anton-outline.ttf' if asset['id']=='remocn-stretch-in' else 'inter-outline.ttf'
            path=ROOT/'public/font-files'/font
            overrides={**overrides,'fontUrl':'data:font/ttf;base64,'+base64.b64encode(path.read_bytes()).decode('ascii')}
    return overrides

def bundle(a,mode='player'):
    """仅在本库内编译。临时输入不写入可供下载的入口。"""
    if a.get('engine') not in ENGINES:
        raise ValueError('此项仅提供样片预览')
    code=ROOT/'bundle.mjs'
    files=[Path(a['source']),code,ROOT/'runtime/package-lock.json']
    if (a.get('replica') or {}).get('adapter')=='primitives':
        files.extend([ROOT/'templates/replica-surface.jsx',ROOT/'templates/replica-layout.css'])
    if a.get('portraitLayout'):
        files.append(ROOT/'templates/portrait-stage.jsx')
    if a['id']=='account-wall':
        files.extend((ROOT/'templates/account-wall').glob('*.*'))
    stamp=[(str(p),p.stat().st_mtime_ns) for p in files]
    payload=json.dumps(a,ensure_ascii=False,sort_keys=True)
    key=hashlib.sha256((payload+str(stamp)+mode).encode()).hexdigest()[:22]
    CACHE.mkdir(parents=True,exist_ok=True)
    out=CACHE/(key+('.js' if mode=='player' else '.mjs'))
    with GUARD:
        lock=LOCKS.setdefault(key,threading.Lock())
    with lock:
        if out.is_file():
            return out
        with tempfile.TemporaryDirectory(dir=CACHE) as work:
            job,output=Path(work)/'input.json',Path(work)/out.name
            job.write_text(payload,'utf8')
            done=subprocess.run(['node',str(code),str(job),str(output),mode],cwd=ROOT,capture_output=True,encoding='utf8',errors='replace',timeout=120)
            if done.returncode:
                error=(done.stderr or done.stdout).split('at failureErrorWithLog')[0]
                error=error.replace(str(ROOT),'.').replace(ROOT.as_posix(),'.')
                raise ValueError('编译失败。'+error[:1100])
            output.replace(out)
    return out


def playback_asset(c,asset,spec):
    if asset['id']=='account-wall':
        variant=spec.get('variant','original')
        ratio=spec.get('ratio') or '4:3'
        if ratio not in asset['layouts'] or variant not in asset['variants']:
            raise ValueError('模板不支持该画幅或形态')
        neutral=variant=='geometry' and not spec.get('style')
        style=None if neutral else get(c,spec.get('style') or 'style-grid')
        if style and asset['id'] not in style.get('compatible',[]):
            raise ValueError('风格与模板不兼容')
        width,height=asset['layouts'][ratio]
        item={**asset,'width':width,'height':height,'engine':'component','symbol':'AccountWall','publicPath':str(ROOT/'public')}
        return item,{'variant':variant,'skin':'neutral' if neutral else 'grid','skinTokens':style['tokens'] if style else {}}
    if asset['kind']=='template':
        if spec.get('variant','original')!='original' and not asset.get('replica'):
            raise ValueError('此模板仅支持原风格')
        if (spec.get('ratio')==portrait.RATIO or asset['origin']=='shotcraft'
            or (asset['origin']=='skills' and not asset.get('engine'))):
            asset=portrait.prepare(c,asset,spec)
        elif asset.get('engine')=='example':
            asset=get(c,asset['exampleAsset'])
    return replicas.setup(asset,spec)

def portrait_entry(c,asset,spec):
    """提供与播放器相同的场景和默认参数，合并依赖项目内的动画源码。"""
    entry,shape=playback_asset(c,asset,spec)
    props={**resolve_spec(entry,spec),**shape}
    return bundle({**entry,'entryProps':props},'render')

def render_asset(asset,spec,destination):
    if asset.get('engine')=='atlas-study':return render_study(asset,spec,destination)
    requested=asset
    with connect() as c:asset,shape=playback_asset(c,asset,spec)
    if spec.get('ratio') and spec['ratio']!=f"{asset['width']}:{asset['height']}":
        from fractions import Fraction
        x,y=map(int,spec['ratio'].split(':'))
        if Fraction(x,y)!=Fraction(asset['width'],asset['height']):raise ValueError('这个外部组件只登记了作者的原始画幅')
    overrides={**resolve_spec(asset,spec),**shape}
    entry=bundle({**asset,'entryProps':overrides},'render')
    dst=Path(destination).resolve();dst.parent.mkdir(parents=True,exist_ok=True)
    cli=ROOT/'runtime/node_modules/@remotion/cli/remotion-cli.js'
    with tempfile.TemporaryDirectory(dir=dst.parent) as folder:
        tmp=Path(folder);props=tmp/'props.json';props.write_text(json.dumps(overrides,ensure_ascii=False),'utf8');vid=tmp/'render.mp4'
        args=['node',str(cli),'render',str(entry),'LibraryAsset',str(vid),'--props='+str(props),'--concurrency=3','--gl=angle','--log=error','--public-dir='+str(asset.get('publicPath') or ROOT/'public')]
        chrome=browser_path()
        if chrome:args+=['--browser-executable='+str(chrome)]
        if spec.get('scale'):args+=['--scale='+str(min(2,max(.1,float(spec['scale']))))]
        result=subprocess.run(args,cwd=ROOT/'runtime',capture_output=True,encoding='utf8',errors='replace')
        if result.returncode:raise RuntimeError((result.stderr or result.stdout)[-2500:])
        vid.replace(dst)
    return {'asset':requested['id'],'version':requested['version'],'path':str(dst),'engine':'remotion','style':spec.get('style'),'variant':spec.get('variant') or shape.get('variant'),'ratio':spec.get('ratio'),'sourceSha256':hashlib.sha256(Path(asset['source']).read_bytes()).hexdigest()}

def render_study(asset,spec,destination):
    """导出有对照素材的风格使用擦除对比，其余风格推近展示。"""
    result=Path(destination).resolve();result.parent.mkdir(parents=True,exist_ok=True)
    import atlas
    img=Path(atlas.poster(asset))
    same=asset.get('compareOriginal',False)
    if not img.is_file() or img.suffix.lower()=='.svg':
        raise ValueError('请联网载入风格原图后重试')
    w,h=(720,960) if spec.get('ratio')=='3:4' else (960,720)
    normalize=f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x11211e,setsar=1'
    if not shutil.which('ffmpeg'):
        raise RuntimeError('导出视觉风格演示需要先安装 FFmpeg（音视频处理工具）。')
    args=['ffmpeg','-hide_banner','-v','error','-y','-filter_complex_threads','1','-loop','1','-framerate','30','-i',str(img)]
    if same:
        args+=['-loop','1','-framerate','30','-i',str(ROOT/'web/astronaut.webp')]
        filters=f"[0:v]{normalize}[out];[1:v]{normalize}[src];[out][src]blend=all_expr='if(lt(X,W*(0.5-0.5*cos(2*PI*T/6.5))),A,B)'[v]"
    else:
        filters=f"[0:v]{normalize},zoompan=z='1+.095*(1-cos(2*PI*on/195))':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps=30[v]"
    with tempfile.TemporaryDirectory(dir=result.parent) as work:
        tmp=Path(work)/'study.mp4'
        subprocess.run(args+['-filter_complex',filters,'-map','[v]','-t','6.5','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-movflags','+faststart',str(tmp)],check=True)
        tmp.replace(result)
    return {'asset':asset['id'],'path':str(result),'version':asset['version'],'mode':'原例对照' if same else '原例局部推近'}
