"""界面和命令行共用的选型、导入和偏好操作。"""
import base64
import hashlib
import json
import mimetypes
import os
import re
import subprocess
import sys
from pathlib import Path
from store import ROOT, connect, config, dump, evidence, get, put, search
from source_preview import ENGINES
import taxonomy
import replicas
import portrait

def info(c):
    counts=dict(c.execute('SELECT kind,count(*) FROM catalog_assets GROUP BY kind'))
    import ludots
    sources=[{'id':ludots.ORIGIN, 'label':'开放素材归档库', 'kind':'resource',
              'url':f'https://github.com/{ludots.REPOSITORY}/tree/{ludots.REVISION}',
              'version':ludots.REVISION,'count':counts.get('resource',0)}]
    facets={}; tags={}
    for kind in counts:
        facets[kind]=[r[0] for r in c.execute("SELECT DISTINCT json_extract(body,'$.category') FROM catalog_assets WHERE kind=? ORDER BY 1",(kind,))]
        tags[kind]=[r[0] for r in c.execute("SELECT t.value FROM catalog_assets a,json_each(a.body,'$.tags') t WHERE a.kind=? GROUP BY t.value ORDER BY count(*) DESC,t.value LIMIT 60",(kind,))]
    import objaverse
    remote=None
    if objaverse.attach(c):
        remote=objaverse.metadata(c)
        counts['resource']=counts.get('resource',0)+remote['count']
        sources.append({'kind':'resource','id':objaverse.ORIGIN,'label':objaverse.TITLE,'url':objaverse.REPO,
                        'version':objaverse.REVISION,'count':remote['count']})
        facets['resource']=list(dict.fromkeys([*facets.get('resource',[]),'三维模型','带动画模型']))
        tags['resource']=list(dict.fromkeys([*tags.get('resource',[]),*remote['topTags']]))
    from sound_catalog import catalog as sound_catalog
    sounds=sound_catalog()
    counts['sound']=len(sounds.assets)
    sources.extend(sounds.sources)
    facets['sound']=sorted({a['category'] for a in sounds.assets.values()})
    tags['sound']=sorted({t for a in sounds.assets.values() for t in a['tags']})
    labels={v:taxonomy.display(v) for group in [*facets.values(),*tags.values()] for v in group}
    if remote:
        translations=objaverse.vocabulary(c)[1]
        labels.update({v:objaverse.label(v,translations) for v in remote['topTags']})
    states={k:[r[0] for r in c.execute("SELECT DISTINCT json_extract(body,'$.status') FROM catalog_assets WHERE kind=? ORDER BY 1",(k,))] for k in counts}
    states['sound']=sorted({a['status'] for a in sounds.assets.values()})
    if remote and 'indexed' not in states['resource']:states['resource'].append('indexed')
    return {'counts':counts,'sources':sources,'soundIndexWarnings':sounds.warnings,'categories':facets,'tags':tags,'statuses':states,'facetLabels':labels,'total':sum(counts.values())}

def selection(c,voice='',shot='',style='',context='',limit=6,ratio='',render_only=False):
    if bool(voice)==bool(shot):raise ValueError('请选择口播或分镜描述作为输入')
    brief=voice or shot; _,rows=search(c,brief,kind='template',context=context,style=style,limit=10000)
    skin=get(c,style) if style else {}
    _,looks=search(c,brief,kind='style',context=context,limit=10000,for_binding=True) if not skin else (0,[])
    out=[]
    for a in rows:
        runnable=ratio==portrait.RATIO or a.get('engine') in ENGINES or a['id']=='account-wall'
        if not runnable and (render_only or not (a.get('preview') or a.get('variations'))):continue
        if skin and a['id'] not in skin.get('compatible',[]) and a['origin'] not in skin.get('compatibleOrigins',[]):continue
        matching=[s for s in looks if a['id'] in s.get('compatible',[]) or a['origin'] in s.get('compatibleOrigins',[])]
        if skin:chosen=style
        elif matching:chosen=matching[0]['id']
        elif a['id']=='account-wall':chosen='style-grid'
        else:chosen=''
        use={**config(a),'params':dict(config(a).get('params',{}))}
        if chosen:use['style']=chosen
        motion=a.get('searchEvidence',{})
        variation=next((v for v in a.get('variations',[]) if v.get('key')==motion.get('variation')),None)
        if variation:use['variation']=variation['key']
        if ratio==portrait.RATIO:use=portrait.selected_config(a,use,{**use,'ratio':ratio})
        hits=evidence(brief,a);reasons=[]
        if motion.get('stages'):reasons.append('试播动作　'+' → '.join(motion['stages']))
        elif motion.get('actions'):reasons.append('动作线索　'+'、'.join(motion['actions']))
        elif motion.get('semantic'):reasons.append('按中英文镜头说明的语义匹配')
        else:
            if hits['direct']:reasons.append('直接命中「'+'、'.join(map(taxonomy.display,hits['direct'][:4]))+'」')
            for match in hits['related'][:2]:reasons.append('「'+match['query']+'」关联库中「'+'、'.join(map(taxonomy.display,match['indexed']))+'」')
        appearance=(get(c,chosen)['title'] if chosen else '默认外观')
        reasons.append('外观采用「'+appearance+'」')
        preview=portrait.query_url('preview',a,use) if ratio==portrait.RATIO else (variation or {}).get('url') or a.get('preview') or '/preview/'+a['id']
        if motion:hits['motion']=motion
        out.append({'asset':a['id'],'title':a['title'],'reason':'。'.join(reasons),'evidence':hits,'style':appearance,'compatibleCandidates':[s['id'] for s in matching[:3]],'description':a.get('description',''),'adoptions':a.get('adoptions',0),'category':a['category'],'config':use,'preview':preview})
        if len(out)>=limit:break
    result={'mode':'voice' if voice else 'shot','brief':brief,'style':style,'matchedBeforeCompatibility':len(rows),'candidates':out}
    if not render_only:
        count,resources=search(c,brief,kind='resource',limit=limit)
        result['resourceTotal']=count
        result['resources']=[{'asset':a['id'],'title':a['title'],'category':a['category'],'config':config(a)} for a in resources]
    return result

def source_text(a):
    if a['kind'] in ('font','resource','sound'):return json.dumps(config(a),ensure_ascii=False,indent=2)
    if a.get('sourceText'):return a['sourceText']
    if a['id']=='account-wall':
        files=[Path(a['source']).parent/'AccountWall.jsx',Path(a['source']).parent/'motion.js',Path(a['source']).parent/'styles.json']
        files.append(Path(a['source']).parent/'FisheyeStill.jsx')
    else:files=list(dict.fromkeys(Path(s) for s in a.get('files',[a.get('source','')]) if s))
    if a.get('replica',{}).get('adapter')=='primitives':

        files.extend([ROOT/'templates/replica-surface.jsx',ROOT/'templates/replica-layout.css'])
    if a.get('origin')=='shots' and a.get('paramsFile'):files.append(Path(a['paramsFile']))
    if a.get('source','').endswith('.md'):return Path(a['source']).read_text('utf-8-sig')
    result=[]
    for p in dict.fromkeys(files):
        if not p.resolve().is_relative_to(ROOT) or not p.is_file() or p.suffix.lower() not in ('.tsx','.ts','.jsx','.js','.mjs','.py','.html','.css','.json','.sh','.glsl','.frag','.vert','.wgsl','.svg','.txt'):continue
        result.append((p.name,p.read_text('utf-8-sig',errors='replace')))
    if len(result)==1:return result[0][1]
    return '\n\n'.join('/* '+label+' */\n'+body for label,body in result)

def import_item(c,body):
    ident=body.get('id','')
    if not re.fullmatch(r'[\w.-]{1,80}',ident,re.ASCII):raise ValueError('标识只支持字母、数字、点、短横线和下划线')
    key='user-'+ident.removeprefix('user-');ver=str(body.get('version','1.0.0'))
    if ver in ('.','..') or not re.fullmatch(r'[A-Za-z0-9_.-]{1,60}',ver):raise ValueError('版本号无效')
    title=str(body.get('title','')).strip();kind=body.get('kind')
    if not title or kind not in ('template','style','font'):raise ValueError('请选择类型并填写标题')
    tags=body.get('tags',[])
    if not isinstance(tags,list) or not all(isinstance(t,str) for t in tags):raise ValueError('标签应为文字数组')
    archive=(ROOT/'runtime/local/imports')/key/ver
    source=str(body.get('code',''))
    files=body.get('files',{}); media=body.get('media');entry=str(body.get('entry','main.jsx'))
    if not isinstance(files,dict) or len(files)>100:raise ValueError('文件清单无效')
    if source:files={**files,entry:source}
    if any(not isinstance(v,str) or not re.fullmatch(r'[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*',n) or any(part in ('.','..') for part in n.split('/')) or Path(n).suffix not in ('.js','.mjs','.jsx','.ts','.tsx','.json','.css','.md','.glsl','.frag','.vert') for n,v in files.items()):raise ValueError('源码文件名或内容无效')
    if kind=='template' and entry not in files:raise ValueError('模板需要入口源码')
    replica=replicas.uploaded(body,files,entry)
    taxonomy.ensure([body.get('category',''),*tags],True)
    payload={n:v.encode('utf8') for n,v in files.items()}
    ext=''
    if media:
        ext=Path(str(media['name'])).suffix.lower()
        if ext not in ('.mp4','.webm','.gif','.jpg','.jpeg','.png','.webp','.woff2','.ttf','.otf'):raise ValueError('不支持此媒体格式')
        payload['media'+ext]=base64.b64decode(media['base64'],validate=True)
    if kind=='style' and not isinstance(body.get('tokens'),dict):raise ValueError('风格需要提供外观字段')
    if kind=='style':
        for id in body.get('compatible',[]):get(c,id)
    if kind=='font' and media and ext not in ('.woff2','.ttf','.otf'):raise ValueError('请选择字体文件')
    if kind=='style' and media and ext not in ('.jpg','.jpeg','.webp','.png','.gif'):raise ValueError('请选择图片文件')
    if not payload:payload['asset.json']=dump({k:v for k,v in body.items() if k!='media'}).encode()
    fingerprint=hashlib.sha256(dump(body).encode()).hexdigest()
    numeric={k:int(body.get(k,v)) for k,v in [('width',960),('height',720),('fps',30),('frames',120)]}
    if not (1<=numeric['fps']<=120 and 1<=numeric['frames']<=72000 and all(2<=numeric[k]<=8192 for k in ('width','height'))):raise ValueError('画幅或时长无效')
    if not c.in_transaction:c.execute('BEGIN IMMEDIATE')
    old=c.execute('SELECT body FROM versions WHERE asset=? AND version=?',(key,ver)).fetchone()
    if old:
        prev=json.loads(old[0])
        if prev.get('fingerprint')!=fingerprint:raise ValueError('此版本已有不同的内容，请提高版本号')
        put(c,prev,revive=True);return prev
    for n,b in payload.items():
        p=(archive/n).resolve()
        if not p.is_relative_to(archive.resolve()) or not p.is_relative_to(ROOT):raise ValueError('无效的文件名')
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    file=archive/(entry if entry in files else next(iter(payload)))
    a={'id':key,'version':ver,'kind':kind,'origin':'user','title':title,'tags':tags,'description':str(body.get('description','')),'category':body.get('category') or '导入素材',
       'prompt':str(body.get('prompt') or body.get('description') or title),'instructions':str(body.get('instructions') or '按复制的配置使用。'),'source':str(file),'files':[str(archive/n) for n in files] or [str(file)],'fingerprint':fingerprint,
       'status':'source' if files else 'media' if media else 'reference','deps':body.get('deps',{}),'defaults':body.get('params',{}),'params':body.get('parameters',{}),
       'compatible':body.get('compatible',[]),'tokens':body.get('tokens',{}),'family':body.get('family',''),'usedIn':body.get('usedIn',[])}
    if media:a.update(mediaPath=str(archive/('media'+ext)),preview='/api/media/'+key,mediaType='image' if ext in ('.jpg','.jpeg','.webp','.png','.gif') else 'video' if ext in ('.mp4','.webm') else 'font')
    if kind=='template':
        a.update(**numeric,**replica,engine='component',symbol=body.get('symbol','default'),call={'asset':key,'version':ver,'params':a['defaults']})
    elif kind=='style':a['call']={'style':key,'tokens':a['tokens']}
    if not files:a['sourceText']=dump(a.get('call') or {'kind':kind,'asset':key})
    put(c,a,revive=True);return a

