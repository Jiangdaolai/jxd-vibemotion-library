"""公开版素材目录、声音索引与三维检索。选用记录和导入项仅写入本机。"""
import gzip
import hashlib
import json
import re
import sqlite3
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT
KINDS = ('template', 'style', 'font')  # 本地导入支持的类型
CATALOG_VERSION = (ROOT/'VERSION').read_text('utf8').strip()
DB = ROOT/'runtime/local/library.sqlite3'
LOCK = threading.Lock()
_READY = False

def dump(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))

def portable(obj):
    if isinstance(obj,dict):
        return {k: portable(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):
        return [portable(v) for v in obj]
    if isinstance(obj,str):
        for root in (str(ROOT), ROOT.as_posix()):
            if obj.startswith((root+'/',root+'\\')):
                return obj[len(root)+1:].replace('\\','/')
    return obj

def local_file(name):
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('素材必须位于库内')
    return str(path)

def expand(a):
    for key in ('source','mediaPath','publicPath','posterPath','paramsFile','pluginRoot'):
        if a.get(key):a[key]=local_file(a[key])
    if a.get('files'):a['files']=[local_file(p) for p in a['files']]
    for v in a.get('variations',[]):
        if v.get('source'):v['source']=local_file(v['source'])
    return a

def load_resources(c):
    """把三维归档的条目与检索词一次性写入本机。保留已删除标记和选用记录。"""
    assets=ROOT/'data/resources.jsonl.gz'
    terms=ROOT/'data/resource-terms.jsonl.gz'
    signature=hashlib.sha256(assets.read_bytes()+terms.read_bytes()).hexdigest()
    if c.execute('SELECT 1 FROM installed_resources WHERE signature=?',(signature,)).fetchone():
        return
    with gzip.open(assets,'rt',encoding='utf8') as rows:
        for line in rows:
            a=json.loads(line)
            if a['kind']!='resource' or a['origin']!='ludots' or not a['id'].startswith('ludots-'):
                raise ValueError('三维素材目录包含不支持的条目')
            c.execute("""INSERT INTO assets(id,kind,origin,body) VALUES(?,?,?,?)
                         ON CONFLICT(id) DO UPDATE SET body=excluded.body""",
                      (a['id'],a['kind'],a['origin'],line))
            c.execute('INSERT OR REPLACE INTO versions VALUES(?,?,?)',(a['id'],a['version'],line))
    ids=dict(c.execute("SELECT id,rowid FROM assets WHERE kind='resource' AND origin='ludots'"))
    c.execute('DELETE FROM resource_text')
    with gzip.open(terms,'rt',encoding='utf8') as rows:
        c.executemany('INSERT INTO resource_text(rowid,names,details) VALUES(?,?,?)',
                      ((ids[ident],names,details) for ident,names,details in map(json.loads,rows)))
    c.execute('DELETE FROM installed_resources')
    c.execute('INSERT INTO installed_resources VALUES(?)',(signature,))

def connect():
    global _READY
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=25,uri=True)
    c.row_factory=sqlite3.Row
    with LOCK:
        if _READY:return c
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, kind TEXT, origin TEXT, body TEXT, deleted INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS asset_kind ON assets(kind,deleted);
        CREATE VIRTUAL TABLE IF NOT EXISTS resource_text USING fts5(names,details);
        CREATE TABLE IF NOT EXISTS installed_resources(signature TEXT PRIMARY KEY);
        CREATE VIEW IF NOT EXISTS catalog_assets AS SELECT id,kind,origin,body FROM assets WHERE deleted=0;
        CREATE TABLE IF NOT EXISTS versions(asset TEXT, version TEXT, body TEXT, PRIMARY KEY(asset,version));
        CREATE TABLE IF NOT EXISTS choices(project TEXT, shot TEXT, asset TEXT, style TEXT DEFAULT '', context TEXT DEFAULT '', decision TEXT, note TEXT DEFAULT '', updated TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(project,shot,asset,style));
        CREATE INDEX IF NOT EXISTS choices_asset ON choices(asset,decision);
        """)
        with c:
            for a in json.loads((ROOT/'data/catalog.json').read_text('utf8')):
                if a['kind'] not in KINDS:raise ValueError('目录包含不支持的板块')
                body=dump(a)
                c.execute('INSERT OR IGNORE INTO versions VALUES(?,?,?)',(a['id'],a['version'],body))
                # 更新同一编号的内置模板，保留本地导入、删除标记和选用记录。
                c.execute("""INSERT INTO assets(id,kind,origin,body) VALUES(?,?,?,?)
                             ON CONFLICT(id) DO UPDATE SET
                                 kind=excluded.kind, origin=excluded.origin, body=excluded.body
                             WHERE assets.origin!='user' AND assets.body!=excluded.body""",
                          (a['id'],a['kind'],a['origin'],body))
            load_resources(c)
        _READY=True
    return c

def put(c,a,revive=False):
    if a.get("kind") not in KINDS or a.get('origin')!='user':raise ValueError('只能导入本地素材')
    body=dump(portable(a))
    c.execute("INSERT OR IGNORE INTO versions VALUES(?,?,?)",(a["id"],a["version"],body))
    c.execute("""INSERT INTO assets VALUES(?,?,?,?,0) ON CONFLICT(id) DO UPDATE SET
                 kind=excluded.kind,origin=excluded.origin,body=excluded.body,deleted=0""",
              (a["id"],a["kind"],a["origin"],body))

def get(c,id,version=None):
    if id.startswith('sfx-'):
        from sound_catalog import get as get_sound
        return get_sound(id,version)
    if id.startswith('objaverse-'):
        import objaverse
        return objaverse.get(c,id[len(objaverse.ID_PREFIX):],version)
    row=c.execute("SELECT body FROM assets WHERE id=? AND deleted=0",(id,)).fetchone()
    if not row: raise KeyError(id)
    a=json.loads(row[0])
    if version and a["version"]!=version:
        row=c.execute("SELECT body FROM versions WHERE asset=? AND version=?",(id,version)).fetchone()
        if not row:raise KeyError(id)
        a=json.loads(row[0])
    return expand(a)

ALIASES=[('账号 卡墙 多个 群体 挑中 点选 粉丝 穿过 主页 多到一 锁定','card wall parallax gallery stack focus'),('文字 标题 打字 字幕 输入','text title typewriter caption typography'),('图表 数字 增长 柱状 对比 数据','chart count comparison graph data'),('背景 网格 粒子 渐变 星云','background grid particle gradient'),('转场 切换 擦除','transition wipe reveal'),('音乐 背景音乐 配乐 节奏','music beat soundtrack'),('颗粒 胶片 老电影','grain film vintage'),('拉近 放大 鱼眼','fisheye zoom lens'),('波形 音乐频谱 可视化','waveform audio spectrum'),('相机 旋转 视差','camera orbit parallax'),('风格 色调 材质','style print color texture')]

def tokens(text):
    pieces=re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+",text.lower())
    return set(pieces)|{word[i:i+2] for word in pieces if len(word)>2 and '\u3400'<=word[0]<='\u9fff' for i in range(len(word)-1)}

ALIASES.extend([('印刷 纸张 朱砂 套色 孔版','print risograph paper ink halftone'),('暗青 青黑 细网格 科技','grid teal dark mesh'),('模糊 失焦 景深','blur depth focus rack'),('聊天 对话 输入 窗口 代码','chat editor terminal prompt typing'),('撞击 砸入 回弹','impact bounce spring slam'),('马赛克 像素 八位机','pixel mosaic 8bit'),('故障 噪点 色散','glitch noise chromatic'),('叠加 擦除 衔接','crossfade wipe transition'),('海报 时尚 衬线','editorial serif poster'),('万花筒 镜像 对称','kaleidoscope mirror symmetry'),('照相 摄影 曝光','camera photo exposure'),('统计 十几万 数字','metric counter data')])

def resource_match(query):
    # 单个后缀和编号保留在精确匹配中，单独的 a 不应命中几乎全部英文简介。
    raw=tokens(query)
    terms={w for w in raw if len(w)>1} or raw
    return ' OR '.join('"'+w+'"' + ('*' if w.isascii() and len(w)>=3 else '') for w in sorted(terms))

def evidence(query,a):
    q=query.strip().lower()
    hay=' '.join([a['id'],a['title'],a.get('category',''),a.get('description',''),*a.get('tags',[])]).lower()
    direct=sorted({w for w in [*tokens(q),*a.get('tags',[])] if w.lower() in q and w.lower() in hay})
    related=[]
    for cn,en in ALIASES:
        group=cn.split()+en.split();trigger=next((w for w in group if w in q),None)
        hits=[w for w in group if w in hay and w!=trigger]
        if trigger and hits:related.append({'query':trigger,'indexed':hits[:4]})
    return {'direct':direct,'related':related}

def search(c,query="",kind="",origin="",tag="",context="",status="",category="",offset=0,limit=48,style="",*,for_binding=False,mode=''):
    if mode and (mode!='semantic' or kind!='template' or not query.strip()):
        raise ValueError('纯向量检索需要 mode=semantic、kind=template 和非空的 q。')
    external=None
    if kind in ('','resource') and origin in ('','objaverse') and not for_binding:
        import objaverse
        external=objaverse.Results(c,query,tag,status,category)
        if origin=='objaverse' or (external.total and objaverse.identifier(query)):
            return external.total,external.page(offset,limit)
    sql="SELECT body FROM assets WHERE deleted=0" if for_binding else "SELECT body FROM catalog_assets WHERE 1=1"
    args=[]
    for col,v in [('kind',kind),('origin',origin)]:
        if v: sql+=" AND "+col+"=?";args.append(v)
    preferences={r[0]:(r[1],r[2]) for r in c.execute("""WITH used AS (
      SELECT asset AS id,project,shot,context,style FROM choices WHERE decision='adopted'
      UNION SELECT style AS id,project,shot,context,style FROM choices WHERE decision='adopted' AND style!='')
      SELECT id,count(*),sum(CASE WHEN context=? AND (?='' OR style=?) THEN 1 ELSE 0 END) FROM used GROUP BY id""",(context,style,style))}
    qs=query.lower().strip();words=tokens(qs)
    match=resource_match(qs) if qs and kind in ('','resource') else ''
    if match:
        sql+=" AND (kind!='resource' OR id IN (SELECT a.id FROM resource_text f JOIN assets a ON a.rowid=f.rowid WHERE resource_text MATCH ?))"
        args.append(match)
    from taxonomy import HAN,display
    translated=bool(HAN.search(qs))
    aliases=set()
    for zh,en in ALIASES:
        if any(w in qs for w in zh.split()+en.split()):
            aliases.update(zh.split()+en.split())
    rows=(json.loads(row[0]) for row in c.execute(sql,args))
    if kind in ('','sound') and not for_binding:
        from itertools import chain
        from sound_catalog import catalog,query_text,search_score
        sound_query=query_text(qs)
        sound_terms=tokens(sound_query)
        rows=chain(rows,(a for a in catalog().assets.values() if not origin or origin==a['origin']))
    assets=[]
    for a in rows:
        if tag and tag not in a.get("tags",[]):continue
        if status=="replica" and not a.get("replica"):continue
        if status and status!="replica" and a.get("status")!=status:continue
        if category and a.get("category")!=category:continue
        assets.append(a)
    motions={}
    if qs and kind=='template':
        from motion_search import descriptive,rank as rank_motion,NOISE
        if mode=='semantic':
            motions=rank_motion(qs,assets,semantic_only=True)
            assets.sort(key=lambda a:(-motions[a['id']][0],a['id']))
            return len(assets),[{**a,'searchEvidence':motions[a['id']][1],
                                  'adoptions':preferences.get(a['id'],(0,0))[0]}
                                for a in assets[offset:offset+limit]]
        if descriptive(qs):
            motions=rank_motion(qs,assets)
            words=words-NOISE
    best_similarity=max((v[1]['semantic'] for v in motions.values()),default=0)
    ordered=[]
    for a in assets:
        title=a["title"].lower();tags=" ".join(a.get("tags",[])).lower()
        hay=" ".join([title,tags,a.get("description",""),a.get("category",""),a["id"],a.get("packTerms",""),a.get("authorDescription","")]).lower()
        if translated:hay+=' '+' '.join(display(t) for t in [a.get('category',''),*a.get('tags',[])])
        points=(20 if qs and qs in title else 0)+sum(7 if w in title else 4 if w in tags else 2 if w in hay else 0 for w in words)
        if a['kind']=='sound':
            points=search_score(sound_query,sound_terms,a) if qs else 0
        else:
            points+=min(9,sum(w in hay for w in aliases))
        if qs and a['kind']=='resource':
            useful={w for w in words if len(w)>1} or words
            points=sum(8 if w in title else 5 if w in tags else 2 if w in hay else 0 for w in useful)
            if qs in (a['id'],a.get('nativeName','').casefold()):points+=100
            if qs in title:points+=20
            if qs in a.get('tags',[]):points+=15
            if qs==a['archiveEntry']['archive'].rsplit('/',1)[-1][:-4].lower() and a['category']=='素材包':points+=100
        if motions:
            movement,why=motions[a['id']]
            similar=why['semantic']>=max(.76,best_similarity-.036)
            if not (points or similar or why['actions']):continue
            exact=qs in (title,a['id'].lower())
            points=movement+min(10,points*.48)+(100 if exact else 0)
            a['searchEvidence']={**why,'description':a.get('description','')}
        elif qs and not points:continue
        n,same=preferences.get(a['id'],(0,0))
        affinity=min(same or 0,4) if context else 0
        rank=(points+affinity,points,a.get("status") in ("verified","local-audio"),min(n,6),a.get('origin')=='studio')
        ordered.append((rank,a['title'],a,n))
    ordered.sort(key=lambda v:v[1].casefold())
    ordered.sort(key=lambda v:v[0],reverse=True)
    if motions and ordered and len(qs)>=8 and not any(qs in (a['title'].lower(),a['id']) for a in assets):
        floor=ordered[0][0][1]-13
        ordered=[v for i,v in enumerate(ordered) if i<6 or v[0][1]>=floor]
    if external and external.total:
        return objaverse.mixed_page(ordered,external,offset,limit)
    return len(ordered),[{**v[2],"adoptions":v[3]} for v in ordered[offset:offset+limit]]

def record(c,d):
    for k in ("project","shot","asset","decision"):
        if not isinstance(d.get(k),str) or not d[k].strip():raise ValueError("使用记录缺少 "+k)
    if d["decision"] not in ("proposed","tested","rejected","adopted"):raise ValueError("使用状态无效")
    get(c,d['asset'])
    if d.get('style'):get(c,d['style'])
    if d.get('replaces') and d['decision']=='adopted':
        c.execute("UPDATE choices SET decision='rejected',updated=CURRENT_TIMESTAMP WHERE project=? AND shot=? AND asset=? AND decision='adopted'",(d['project'],d['shot'],d['replaces']))
    if d['decision']=='adopted':
        c.execute("""UPDATE choices SET decision='rejected',updated=CURRENT_TIMESTAMP
                     WHERE project=? AND shot=? AND asset=? AND style!=? AND decision='adopted'""",(d['project'],d['shot'],d['asset'],d.get('style','')))
    c.execute("""INSERT INTO choices(project,shot,asset,style,context,decision,note) VALUES(?,?,?,?,?,?,?)
      ON CONFLICT(project,shot,asset,style) DO UPDATE SET context=excluded.context, decision=excluded.decision,
      note=excluded.note,updated=CURRENT_TIMESTAMP""",
      [d.get(k,"") for k in ("project","shot","asset","style","context","decision","note")])

def config(a):
    if a['origin']=='objaverse':
        import objaverse
        return objaverse.config(a)
    if a['kind']=='resource':
        return {'asset':a['id'],'version':a['version'],**a['archiveEntry'],
                'fetch':{'method':'POST','url':'/api/source-fetch/'+a['id'],'body':{'version':a['version']}},
                'license':a['license'],'sha256':a['digest']}
    spec=dict(a.get('call') or {'asset':a['id'],'version':a['version'],'mode':a['status'],
                                'entry':a.get('symbol') or a['id'],'params':a.get('defaults',{})})
    if a.get('replica'):
        spec.setdefault('ratio','4:3')
        spec.setdefault('variant','original')
    return portable(spec)
