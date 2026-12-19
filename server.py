"""素材库本机网站与 JSON 接口。"""
import argparse
import hashlib
import html
import json
import mimetypes
import re
import sqlite3
import threading
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from store import CATALOG_VERSION, portable, ROOT, connect, config, dump, get, record, search
from operations import info, selection, source_text, import_item
from source_preview import bundle, resolve_spec, variation, playback_asset, portrait_entry
import atlas
SHOTS = ROOT / 'sources/local/remotion-code-motion-explainer/assets/shot-library'
from contextlib import closing
import replicas
import portrait
import taxonomy
import font_cache
import sound_catalog
from motion_search import SemanticUnavailable
import updates


WEB=ROOT/'web'
RUNNING_REVISION=updates.revision()
class LibraryServer(ThreadingHTTPServer):
    # A portrait gallery loads its covers and players concurrently.
    request_queue_size=64

BASES = {
    'shots':SHOTS/'public', 'effects':ROOT/'sources/effects/public',
    'remocn':ROOT/'sources/remocn/public','shotcraft':ROOT/'sources/shotcraft-installed/template/public',
    'shot-media':ROOT/'sources/shotcraft/media-cache','font-files':ROOT/'public/font-files','studio':ROOT/'public'
}
FEATURED=['account-wall','shotcraft-assemble-then-type-flyin','effects-claude-full-ui','skills-fisheye-motion',
          'shots-data-counter','remocn-soft-blur-in','effects-bar-chart-race','skills-procedural-fish-render']
FIELDS=('id','kind','title','version','tags','category','status','description','poster','preview','adoptions','mediaType','engine','tokens','family')

def card_previews(a):
    if a['kind']!='template':
        return {}
    version=a['version']
    def clip(url,kind):
        if url.startswith(('/preview/','/api/media/')):
            url+=('&' if '?' in url else '?')+'version='+quote(version,safe='')
        return {'url':url,'type':kind}

    views=replicas.views(a)
    if views:
        original=[r for r in views if r['variant']=='original']
        style=a.get('call',{}).get('style','')
        def replica_for(ratio):
            rows=[r for r in original if r['ratio']==ratio]
            row=next((r for r in rows if r['style']==style),rows[0])
            return clip(row['url'],row['type'])
        return {'native':replica_for('4:3'),'3:4':replica_for('3:4')}

    key=(a.get('searchEvidence') or {}).get('variation')
    variants=a.get('variations') or []
    previews={}
    if variants:
        row=next((r for r in variants if r['key']==key),variants[0])
        previews['native']=clip(row['url'],'player' if row['type']=='player' else 'video')
    else:
        url=a.get('preview') or ''
        suffix=Path(a.get('mediaPath') or urlsplit(url).path).suffix.lower()
        if url and (a.get('mediaType')=='video' or suffix in {'.mp4','.mov','.webm'}):
            previews['native']=clip(url,'video')
        elif url and suffix=='.gif':
            previews['native']=clip(url,'image')
        elif a.get('engine'):
            previews['native']=clip('/preview/'+quote(a['id']),'player')
    if a['kind']=='template':
        spec={'version':version,'ratio':portrait.RATIO,'variant':'original','variation':key}
        previews['3:4']={'url':portrait.query_url('preview',a,spec),'type':'player'}
    return previews

def brief(a):
    small={k:a[k] for k in FIELDS if k in a}
    small['categoryLabel']=taxonomy.display(a.get('category',''))
    small['tagLabels']=a.get('tagLabels') if 'tagLabels' in a else [taxonomy.display(v) for v in a.get('tags',[])]
    if a['kind'] in ('sound','resource'):
        small['origin']=a['origin']
    if a['origin']=='objaverse':
        small.update(packTitle=a['packTitle'],sourceUid=a['sourceUid'],author=a['author'],
                     animationCount=a['animationCount'],licenseLabel=a['licenseLabel'])
    elif a['kind']=='resource':
        small.update(packTitle=a['packTitle'],archiveEntry=a['archiveEntry'])
    elif a['kind']=='sound':
        small.update({k:a[k] for k in ('sourceKey','nativeName','durationSec','licenseLabel','url','remotePreview')})
    if a.get('replica'):small['hasReplica']=True
    if a.get('searchEvidence'):small['searchEvidence']=a['searchEvidence']
    if a['kind']=='template':small['hasPortrait']=True
    if previews:=card_previews(a):small['cardPreviews']=previews
    if a['kind']=='template' and not a.get('posterPath') and not a.get('poster'):
        small['customPreview']=True
    return small

def search_response(c,query):
    """网页与命令行共用同一套筛选、向量排序和返回字段。"""
    mode=query.get('mode','')
    total,rows=search(c,query.get('q',''),*[query.get(k,'') for k in ('kind','origin','tag','context','status','category')],
                      offset=max(0,int(query.get('offset',0))),limit=max(1,min(80,int(query.get('limit',30)))),
                      style=query.get('style',''),mode=mode)
    result={'total':total,'items':[brief(a) for a in rows]}
    if mode=='semantic':
        result['mode']=mode
        for item,a in zip(result['items'],rows):
            item['config']=config(a)
            if key:=item['searchEvidence']['variation']:
                item['config']['variation']=key
    if query.get('kind')=='sound':
        result['sourceLinks']=sound_catalog.links(*(query.get(k,'') for k in ('q','origin','category','tag')))
    return result


def inside(base,rel):
    p=(base/rel).resolve()
    if not p.is_relative_to(base.resolve()) or not p.is_file():raise KeyError(rel)
    return p

def player_page(a,params,still=False,start=0,playing=True,script=None,card=False):
    pref='/public/'+a.get('publicOrigin',a['origin']) if a.get('publicPath') else ''
    opts=dump({'params':params,'still':still,'width':a['width'],'height':a['height'],'start':start,'playing':playing,'card':card}).replace('<','\\u003c')
    bridge='<script src="/web/card-player.js"></script>' if card else ''
    return '<!doctype html><html><meta charset=utf-8><style>*{box-sizing:border-box}html,body,#stage{height:100%;margin:0;background:#11151b;color:#f5f4ea;color-scheme:dark}#error{position:absolute;bottom:2%;font:14px system-ui;padding:8px;color:#f6caa1}</style><div id="stage"></div><div id="error"></div><script src="/web/canvas-compat.js"></script><script>window.sceneSettings='+opts+';window.remotion_staticBase='+dump(pref)+';window.addEventListener("error",e=>{document.querySelector("#error").textContent=e.message||"预览加载失败"})</script>'+bridge+'<script crossorigin="anonymous" src="'+html.escape(script or '/bundle/'+a['id'],quote=True)+'"></script></html>'

class LibraryHandler(BaseHTTPRequestHandler):
    server_version='MotionDesk/'+CATALOG_VERSION
    def log_message(self,*args):pass
    def emit(self,status,content=b'',mime='application/json; charset=utf-8'):
        if not isinstance(content,bytes):content=content.encode('utf8')
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers()
        if self.command!='HEAD':self.wfile.write(content)
    def json(self,v,status=200):self.emit(status,dump(v))
    def file(self,path,mime=None):
        size=path.stat().st_size;start=0;end=size-1;status=200
        if byte_range:=self.headers.get('Range'):
            m=re.fullmatch(r'bytes=(\d*)-(\d*)',byte_range)
            if not m or not (m[1] or m[2]):return self.emit(416)
            if m[1]:start=int(m[1]);end=min(end,int(m[2]) if m[2] else end)
            else:start=max(0,size-int(m[2]))
            if start>end or start>=size:return self.emit(416)
            status=206
        self.send_response(status);self.send_header('Content-Type',mime or {'.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.woff2':'font/woff2','.webp':'image/webp'}.get(path.suffix) or mimetypes.guess_type(path.name)[0] or 'application/octet-stream');self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1));self.send_header('Access-Control-Allow-Origin','null');self.send_header('X-Content-Type-Options','nosniff')
        if status==206:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        if self.command!='HEAD':
            with path.open('rb') as stream:
                stream.seek(start);remain=end-start+1
                while remain>0:
                    chunk=stream.read(min(131072,remain))
                    if not chunk:break
                    self.wfile.write(chunk);remain-=len(chunk)
    def serve(self):
        host=self.headers.get('Host','').split(':')[0]
        if host not in ('localhost','127.0.0.1'):return self.emit(403)
        u=urlsplit(self.path);path=unquote(u.path);query={k:v[-1] for k,v in parse_qs(u.query,keep_blank_values=True).items()}
        if path=='/api/updates':
            if RUNNING_REVISION!=updates.revision():
                return self.json({'status':'restart'})
            try:
                return self.json(updates.check(force=query.get('refresh')=='1'))
            except updates.UpdateError as exc:
                return self.json({'status':'error','error':str(exc)},503)
        with closing(connect()) as c:
            if path=='/api/edition':
                return self.json({'name':'江小道动效素材库','edition':'public','catalogVersion':CATALOG_VERSION,
                                  'revision':RUNNING_REVISION,'instance':hashlib.sha256(str(ROOT).encode()).hexdigest()})
            if path=='/':return self.file(WEB/'index.html','text/html; charset=utf-8')
            if path.startswith('/web/'):return self.file(inside(WEB,path[5:]))
            if path.startswith('/font-face/') and path.endswith('.woff2'):
                return self.file(font_cache.get(path[11:-6]),'font/woff2')
            if path.startswith('/files/previews/'):return self.file(inside(ROOT/'previews',path[16:]))
            if path.startswith('/public/'):
                _,_,origin,rel=path.split('/',3);return self.file(inside(BASES[origin],rel))
            if path=='/api/model-directory':
                import objaverse
                return self.file(objaverse.directory()/'active.json','application/json; charset=utf-8')
            if path=='/api/stats':return self.json(info(c))
            if path=='/api/featured':return self.json([brief(get(c,id)) for id in FEATURED if c.execute('SELECT 1 FROM assets WHERE id=? AND deleted=0',(id,)).fetchone()])
            if path=='/api/search':return self.json(search_response(c,query))
            if path=='/api/select':return self.json(selection(c,**{k:v for k,v in query.items() if k in ('voice','shot','style','context','ratio')}))
            if re.fullmatch(r'/(?:api/(?:assets|config|code|media|poster|portrait-poster)|preview|bundle)/[^/]+',path):
                id=path.rsplit('/',1)[-1];a=get(c,id,query.get('version'));op=path.split('/')[-2]
                if query.get('variation') and op=='code' and query.get('ratio')!='3:4':
                    a=variation(a,query['variation'])
                if a['origin']=='atlas' and op in ('assets','code'):a=atlas.enrich(a)
                if op=='assets':
                    rows=dict(c.execute("SELECT decision,count(*) FROM choices WHERE asset=? GROUP BY decision",(id,)))
                    if a['kind'] in ('sound','resource'):
                        detail=portable({**a,**brief(a),'decisions':rows,'versions':[a['version']]})
                        if a['origin']=='ludots':
                            from ludots import local_source
                            detail['localSource']=local_source(a)
                        return self.json(detail)
                    extra={k:a[k] for k in ('instructions','prompt','params','defaults','symbol','deps','styles','palette','paletteDemo','stylesheet','motionDesign','compareOriginal','compatible','nativePreviewLabel','replica','fps','width','height') if k in a}
                    if a.get('variations'):
                        extra['variations']=[{k:v[k] for k in ('key','type','label','url') if k in v}|{'hasCode':bool(v.get('source'))} for v in a['variations']]
                    return self.json({**brief(a),**extra,'portrait':portrait.descriptor(a),'versionsToPreview':replicas.views(a),'decisions':rows})
                if op=='config':return self.json(portrait.selected_config(a,config(a),query))
                if op=='code':
                    if query.get('ratio')=='3:4' and a['kind']=='template':return self.file(portrait_entry(c,a,query),'text/plain; charset=utf-8')
                    return self.emit(200,source_text(a),'text/plain; charset=utf-8')
                if op=='poster':
                    if a['origin']=='atlas':return self.file(atlas.poster(a))
                    return self.file(Path(a['posterPath']))
                if op=='portrait-poster' and a['kind']=='template':
                    return self.file(portrait.cover_path(a),'image/jpeg')
                if op=='media':return self.file(sound_catalog.local_media(a) if a['kind']=='sound' else Path(a['mediaPath']))
                if op=='preview':
                    if a.get('engine')=='binding':query['style']=a['id'];a=get(c,a['target'])
                    script=portrait.query_url('bundle',a,query)
                    a,shape=playback_asset(c,a,query)
                    params={**resolve_spec(a,{**query,'_browser':True}),**shape}
                    return self.emit(200,player_page(a,params,query.get('still')=='1',max(0,min(a['frames']-1,int(query.get('frame',0)))),query.get('playing')!='0',script,card=query.get('card')=='1'),'text/html; charset=utf-8')
                if op=='bundle':
                    a,_=playback_asset(c,a,query)
                    try:return self.file(bundle(a),'text/javascript; charset=utf-8')
                    except ValueError as e:return self.emit(200,'document.getElementById("error").textContent='+dump(str(e)),'text/javascript; charset=utf-8')
            raise KeyError(path)
    def write(self):
        host=self.headers.get('Host','')
        if host.split(':')[0] not in ('localhost','127.0.0.1') or self.headers.get('Origin','http://'+host)!='http://'+host:return self.emit(403)
        path=urlsplit(self.path).path
        if path=='/api/updates':
            if self.command!='POST' or self.headers.get('Origin')!='http://'+host:
                return self.emit(403)
            if self.headers.get_content_type()!='application/json':
                return self.emit(415)
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=1024:
                return self.emit(400)
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict) or data.get('confirm') is not True:
                return self.json({'error':'需要确认更新。'},400)
            if RUNNING_REVISION!=updates.revision():
                return self.json({'status':'restart'})
            try:
                return self.json(updates.apply(data.get('latest')))
            except updates.UpdateError as exc:
                return self.json({'error':str(exc)},409)
        with closing(connect()) as c:
            if self.command=='DELETE' and path.startswith('/api/assets/'):
                id=path.rsplit('/',1)[-1]
                a=get(c,id)
                if a['kind'] in ('sound','resource'):
                    return self.json({'error':'音效和模型目录为只读索引'},405)
                c.execute('UPDATE assets SET deleted=1 WHERE id=?',(id,));c.commit();return self.json({'deleted':id})
            if self.headers.get_content_type()!='application/json':return self.emit(415)
            size=int(self.headers.get('Content-Length','0'))
            if size<=0 or size>90*1024*1024:raise ValueError('导入文件超过限制或为空')
            d=json.loads(self.rfile.read(size))
            if path=='/api/pixabay-search' and self.command=='POST':
                import pixabay_bridge
                if not isinstance(d,dict):
                    raise ValueError("检索请求缺少关键词")
                try:
                    return self.json(pixabay_bridge.discover(d.get('q')))
                except (RuntimeError, TimeoutError) as exc:
                    return self.json({'error':str(exc)},503)
            if path.startswith('/api/source-fetch/') and self.command=='POST':
                from ludots import fetch_source
                if not isinstance(d,dict):raise ValueError('需要提供素材版本')
                asset=get(c,path.rsplit('/',1)[-1],d.get('version'))
                if asset['origin']!='ludots':raise ValueError('本条目不支持拉取素材包')
                try:
                    return self.json(fetch_source(asset))
                except (OSError,RuntimeError,TimeoutError) as exc:
                    return self.json({'error':'无法获取原始素材包，请检查网络并重试。'},503)
            if path=='/api/import':
                imported=import_item(c,d);c.commit()
                return self.json(brief(imported),201)
            if path=='/api/choices':
                record(c,d);c.commit();return self.json({'saved':True})
            raise KeyError(path)
    def run_route(self):
        try:
            if self.command in ('GET','HEAD'):self.serve()
            else:self.write()
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        except SemanticUnavailable as e:self.json({'error':str(e)},503)
        except (KeyError,FileNotFoundError,IsADirectoryError):self.json({'error':'未找到条目或文件'},404)
        except (ValueError,TypeError,OverflowError,sqlite3.IntegrityError) as e:self.json({'error':str(e)},400)
        except Exception:
            import traceback
            traceback.print_exc()
            self.json({'error':'本地处理失败，请检查运行环境'},500)
    do_GET=do_HEAD=do_POST=do_DELETE=run_route

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=4398);args=p.parse_args()
    with LibraryServer(('127.0.0.1',args.port),LibraryHandler) as server:
        print('http://127.0.0.1:'+str(args.port),flush=True);server.serve_forever()
