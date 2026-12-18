"""三维模型目录的只读索引。模型文件和预览图均留在来源站。"""
import json
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import store

ORIGIN = 'objaverse'
TITLE = 'Objaverse 1.0（三维模型总目录）'
REVISION = '556637099bf4fa79ea7b239d0d9c328b8a2e9ac8'
REPO = 'https://huggingface.co/datasets/allenai/objaverse'
API = 'https://huggingface.co/api/datasets/allenai/objaverse'
SCHEMA = 1
ID_PREFIX = 'objaverse-'
LICENSES = {
    'cc0': ('CC0（公共领域贡献声明）', 'https://creativecommons.org/publicdomain/zero/1.0/'),
    'by': ('CC BY（署名）', 'https://creativecommons.org/licenses/by/4.0/'),
    'by-sa': ('CC BY-SA（署名、相同方式共享）', 'https://creativecommons.org/licenses/by-sa/4.0/'),
    'by-nc': ('CC BY-NC（署名、非商业）', 'https://creativecommons.org/licenses/by-nc/4.0/'),
    'by-nc-sa': ('CC BY-NC-SA（署名、非商业、相同方式共享）', 'https://creativecommons.org/licenses/by-nc-sa/4.0/'),
}
HAN = re.compile(r'[\u3400-\u9fff]+')
UID = re.compile(r'^[A-Za-z0-9]{25,32}$')


def directory():
    return store.ROOT / 'data' / 'objaverse'


def attach(c):
    if any(row[1] == 'objcat' for row in c.execute('PRAGMA database_list')):
        return True
    pointer = directory() / 'active.json'
    if not pointer.is_file():
        return False
    active = json.loads(pointer.read_text('utf8'))
    if active['schema'] != SCHEMA or active['revision'] != REVISION:
        raise ValueError('三维对象目录版本不匹配，请重建目录')
    filename = active['index']
    if not re.fullmatch(r'catalog-[a-f0-9]{12}\.sqlite3', filename):
        raise ValueError('三维对象目录索引路径无效')
    file = (directory() / REVISION / filename).resolve()
    if not file.is_file():
        return False
    c.execute('ATTACH DATABASE ? AS objcat', (file.as_uri() + '?mode=ro&immutable=1',))
    return True


def metadata(c):
    return json.loads(c.execute("SELECT value FROM objcat.summary WHERE key='catalog'").fetchone()[0])


def curated_terms():
    for name in ('ludots-terms.tsv', 'objaverse-terms.tsv'):
        for line in (store.ROOT / 'taxonomy' / name).read_text('utf8').splitlines():
            if line.strip():
                en, zh, *other = line.split('\t')
                for term in [zh, *(other[0].split() if other else [])]:
                    yield term, en


@lru_cache(maxsize=2)
def read_vocabulary(filename):
    """同一个目录版本的译名可供所有只读检索连接复用。"""
    by_zh, by_en = {}, {}
    def add(zh, en, priority):
        en = en.replace('-', ' ').replace('_', ' ').casefold()
        if not HAN.fullmatch(zh):
            return
        best, words = by_zh.get(zh, (-1, []))
        if priority > best:
            words = []
            by_zh[zh] = priority, words
        if priority >= best and en not in words and len(words) < 4:
            words.append(en)
        by_en.setdefault(en, zh)
    for zh, en in curated_terms():
        add(zh, en, 4)
    uri = Path(filename).as_uri() + '?mode=ro&immutable=1'
    with closing(sqlite3.connect(uri, uri=True)) as catalog:
        for zh, en, priority in catalog.execute('SELECT zh,en,priority FROM aliases ORDER BY priority DESC,en,length(zh),zh'):
            add(zh, en, priority)
    return {zh: words for zh, (_, words) in by_zh.items()}, by_en


def vocabulary(c):
    filename = next(row[2] for row in c.execute('PRAGMA database_list') if row[1] == 'objcat')
    return read_vocabulary(filename)


def label(raw, translations):
    import taxonomy
    existing = taxonomy.display(raw)
    zh = translations.get(re.sub(r'[-_]+', ' ', raw.casefold()))
    return raw + '（' + zh + '）' if existing == raw and zh else existing


def identifier(text):
    value = text.strip().removeprefix(ID_PREFIX)
    if '/' in value:
        path = value.split('?',1)[0].split('#',1)[0].rstrip('/').removesuffix('/embed')
        value = path.rsplit('/',1)[-1].removesuffix('.glb').split('-')[-1]
    if UID.fullmatch(value):
        return value.lower() if re.fullmatch(r'[0-9a-fA-F]{32}',value) else value
    return None


# 公开模型描述可能夹有作者本机的文件位置，展示时省去对应路径。
_MACHINE_PATH = re.compile(r"(?i)(?<![a-z0-9])(?:[a-z]:[\\/]|file:/+|/(?:Users|home)/)[^\r\n)\]<>]*")


def asset(row, translations):
    uid = row['uid']
    license_name, license_url = LICENSES.get(row['license'], (row['license'] or '未标明许可',''))
    tags = json.loads(row['tags'])
    return {
        'id':ID_PREFIX+uid, 'kind':'resource', 'origin':ORIGIN, 'version':REVISION,
        'title':row['name'], 'nativeName':row['name'], 'category':'三维模型', 'status':'indexed',
        'description':_MACHINE_PATH.sub('…', row['description']), 'tags':tags, 'tagLabels':[label(tag, translations) for tag in tags], 'sourceUid':uid,
        'sourceCategories': json.loads(row['categories']), 'classes':json.loads(row['classes']),
        'animationCount':row['animations'], 'author':row['author'] or row['username'], 'username':row['username'],
        'license':row['license'], 'licenseLabel':license_name, 'licenseUrl':license_url,
        'url':'https://sketchfab.com/3d-models/'+quote(uid), 'source':row['path'], 'packTitle':TITLE,
        'annotated':bool(row['annotated']),
    }


def get(c, uid, version=None):
    if version and version != REVISION or not attach(c):
        raise KeyError(uid)
    row = c.execute('SELECT * FROM objcat.objects WHERE uid=?',(uid,)).fetchone()
    if row is None:
        raise KeyError(uid)
    return asset(row, vocabulary(c)[1])


def config(a):
    return {'asset':a['id'],'version':REVISION,'sourceUid':a['sourceUid'],'member':a['source'],
            'author':a['author'],'license':a['license'],'licenseUrl':a['licenseUrl'],
            'animationCount':a['animationCount'],'sourcePage':a['url'],'dataset':REPO}


def quoted(text):
    return '"' + text.replace('"','""') + '"'


def search_groups(c, text):
    raw = text.strip()[:240]
    groups = []
    runs = HAN.findall(raw)
    translations = vocabulary(c)[0] if runs else {}
    for run in runs:
        parts = []
        i = 0
        while i<len(run):
            found = next((run[i:i+n] for n in range(min(14,len(run)-i),0,-1) if run[i:i+n] in translations),None)
            if not found:
                i += 1
                continue
            english = translations[found]
            parts.append('('+' OR '.join([quoted(' '.join(found)),*(quoted(t) for t in english)])+')')
            i += len(found)
        groups.extend(parts or [quoted(' '.join(run))])
    other = HAN.sub(' ',raw.casefold())
    words = re.findall(r'[^\W_]+',other,re.UNICODE)
    ignored = {'the','of','and','with','a','an','for','3d','model','models'}
    groups.extend(quoted(w) for w in words if w not in ignored or (len(words)==1 and not runs))
    return list(dict.fromkeys(groups))[:8]


class Results:
    def __init__(self,c,query,tag,status,category):
        self.c = c
        self.total = 0
        self.fulltext = ''
        self.conditions = []
        self.values = []
        if category not in ('','三维模型','带动画模型') or status not in ('','indexed') or not attach(c):
            return
        if category=='带动画模型':
            self.conditions.append('o.animations>0')
        if tag:
            self.conditions.append('EXISTS (SELECT 1 FROM json_each(o.tags) WHERE value=?)')
            self.values.append(tag)
        query = query.strip()
        uid = identifier(query)
        if uid and c.execute('SELECT 1 FROM objcat.objects WHERE uid=?',(uid,)).fetchone():
            self.conditions.append('o.uid=?')
            self.values.append(uid)
            self.total=self.count()
            return
        if query.startswith(ID_PREFIX):
            return
        # 动画条数来自文件的原始发布记录，和作者是否在标题使用“动画”一词无关。
        if re.search('带动画|有动画|会动的|带动作的|会动$',query):
            self.conditions.append('o.animations>0')
            query = re.sub('带动画的?|有动画的?|会动的?|带动作的','',query).strip()
        if query.endswith('模型') and (query in ('模型','三维模型','3D模型','3d模型') or query not in vocabulary(c)[0]):
            query = re.sub(r'(?:三维|3[Dd])?模型$', '', query).strip()
        groups = search_groups(c,query)
        if tag:
            tag_tokens = re.findall(r'[^\W_]+',tag,re.UNICODE)
            if tag_tokens:
                self.fulltext = 'tags:'+quoted(' '.join(tag_tokens))
        tag_match = self.fulltext
        if groups:
            strict = ' AND '.join(groups)
            # 保留作者原名的直接匹配，即使中文译名把同一串字拆成了多个搜索词。
            title_match = 'name:' + quoted(query[:240])
            # 物体和动作都写在标题中的素材优先于只在简介里提到主体的条目。
            ranked = '((' + strict + ') OR name:(' + strict + ') OR ' + title_match + ')'
            self.fulltext = ' AND '.join(filter(None, (tag_match, ranked)))
        elif query:
            return
        self.total = self.count()

    def sql(self):
        source = 'objcat.objects o'
        values = []
        if self.fulltext:
            source = 'objcat.model_fts(?) f JOIN objcat.objects o ON o.id=f.rowid'
            values.append(self.fulltext)
        where = ' WHERE '+' AND '.join(self.conditions) if self.conditions else ''
        return ' FROM '+source+where, values+self.values

    def count(self):
        if not self.conditions:
            if self.fulltext:
                return self.c.execute('SELECT count(*) FROM objcat.model_fts(?)',(self.fulltext,)).fetchone()[0]
            return metadata(self.c)['count']
        sql,args=self.sql()
        return self.c.execute('SELECT count(*)'+sql,args).fetchone()[0]

    def page(self,offset,limit):
        if not limit or offset>=self.total:
            return []
        if not self.fulltext and not self.conditions:
            rows=self.c.execute('SELECT * FROM objcat.objects WHERE id>? ORDER BY id LIMIT ?',(offset,limit))
        else:
            sql,args=self.sql()
            order='f.rank, f.rowid' if self.fulltext else 'o.id'
            rows=self.c.execute('SELECT o.*'+sql+' ORDER BY '+order+' LIMIT ? OFFSET ?',[*args,limit,offset])
        translations = vocabulary(self.c)[1]
        return [asset(r, translations) for r in rows]


def mixed_page(local,remote,offset,limit):
    """两份独立排序的目录交替显示，分页仅取本页需要的远端索引行。"""
    n,m=len(local),remote.total
    shared=min(n,m)
    positions=[]
    for pos in range(offset,min(offset+limit,n+m)):
        if pos<2*shared:
            positions.append((bool(pos%2),pos//2))
        else:
            positions.append((m>n,pos-shared))
    indices=[idx for external,idx in positions if external]
    first=indices[0] if indices else 0
    rows=remote.page(first,len(indices))
    page=[]
    for external,idx in positions:
        if external:
            page.append(rows[idx-first])
        else:
            record=local[idx]
            page.append({**record[2],'adoptions':record[3]})
    return n+m,page
