"""对动作描述检索本地模板。目录证据、试播观察和跨语言相似度分别计分。"""
import hashlib
import json
import re
import sqlite3
import threading
from functools import lru_cache
from pathlib import Path

from store import ROOT

REVISION='614241f622f53c4eeff9890bdc4f31cfecc418b3'
MODEL_DIR=ROOT/'runtime/retrieval/multilingual-e5-small'
CACHE=ROOT/'runtime/local/motion-search.sqlite3'
MEDIA_NOTES=json.loads((ROOT/'taxonomy/motion-observations.json').read_text('utf8'))
LOCK=threading.RLock()
VECTORS={}
LOADED=False
MODEL=None

# The same vocabulary is applied to the brief and the evidence for every template.
VOCAB={
    '光斑': '光斑 光圈 光束 聚光 手电筒 手电光 追光灯 光池 一束光 一团光 spotlight roving-light',
    '寻找': '寻找 查找 搜寻 搜索 扫视 找一找 找来找去 找东西 到处找 四处找 来回找 游走 巡查 巡览 查看多个 扫过 依次飞到 逐个浏览 search searches searching roves roving inspect visits explores scan',
    '锁定': '找到 找出 挑出 挑中 选中 锁定 对准 瞄准 锁卡 框选 咬合 揪出 定位到 落在 停在 lock locks locked picks selects settles lands',
    '停留': '定格 停住 停在 停稳 停留 落稳 落定 刹住 急停 静止 悬停 停下 不动 冻结 freeze holds hold settles rests',
    '多项': '多个 多条 多个信息 多个区域 多行 多张 其中一个 其中一项 一堆 一批 一排 四个角落 列表 卡墙 dashboard options list grid entries cards',
    '滚动': '滚动 长卷 长列表 翻页 快速翻 日志 滚屏 往下滑 往下翻 scroll scrolling changelog',
    '光标': '光标 鼠标 指针 游标 点击 cursor pointer clicks click',
    '取景框': '准星 十字线 取景框 四角 角标 框住 reticle brackets crosshair viewfinder',
    '推近': '推近 拉近 放大 特写 怼近 镜头靠近 zoom zooms punch-in dolly magnify macro',
    '跟随': '跟随 跟着 跟到 追踪 跟拍 follow follows tracking tracked',
    '数字': '数字 读数 数值 计数 倒数 倒计时 统计 涨粉 counter count countdown number odometer metrics',
    '打字': '打字 键入 输入文字 逐字 敲字 打出来 typewriter typing types typed',
    '图表': '图表 柱状 折线 散点 饼图 仪表盘 chart charts diagram graph plot dashboard',
    '冲击': '砸入 砸下 撞击 砸进 撞停 猛撞 冲击 震屏 slam impact hit smash crash',
    '弹跳': '回弹 弹起 弹跳 过冲 弹性 bounce bounces spring overshoot',
    '交错': '逐个 错峰 交错 依次 轮流 stagger staggered successive cascade sequential',
    '模糊': '虚化 模糊 失焦 景深 拖影 blur blurred bokeh defocus',
    '清晰': '清晰 对焦 变清楚 锐利 sharp crisp focus resolve',
    '转场': '转场 切镜 切换 衔接 transition wipe cut dissolve',
    '高亮': '高亮 标亮 突出 发亮 亮起 highlight highlighted lights',
    '暗下': '压暗 变暗 淡下 退暗 暗下 dim dims darkens',
    '聊天': '聊天 消息 对话框 微信 chat message conversation',
    '旋转': '旋转 转动 环绕 绕行 orbit spin rotation rotating',
    '柱状图': '柱状图 条形图 柱形图 柱子 直方图 bars bar_chart bar_graph histogram',
    '长高': '长高 长起来 升起 生长 增高 逐根 长出 grow grows rise rises spring_up springy_bars',
    '纸张': '信纸 纸片 纸面 纸边 纸张 剪纸 paper papercraft fibrous',
    '撕开': '撕开 撕纸 撕下 撕掉 撕裂 撕破 撕成 torn tear tears ripped rip rips peel_apart',
    '色散故障': '颜色错位 通道偏移 红蓝分离 色散 错色 故障 分色 错位抖 glitch glitches chromatic aberration channel_split rgb_split displaced',
    '音频频谱': '音乐频谱 音频频谱 音波 波形 鼓点 节拍 声谱 频谱 waveform spectrum equalizer oscillator audio_reactive',
    '代码终端': '终端 命令行 控制台 命令 terminal console command shell',
}
CONCEPTS={name:re.compile('|'.join((r'(?<![a-z])'+re.escape(x).replace('_',r'[\s-]+')+r'(?![a-z])') if x.isascii() else re.escape(x)
                                    for x in sorted(terms.split(),key=len,reverse=True)),re.I)
          for name,terms in VOCAB.items()}
SPECIFIC={'柱状图','纸张','撕开','色散故障','音频频谱','代码终端'}
NOISE={'画面','视频','素材','动效','效果','镜头','里面','然后','一个','最后','最终','其中','需要','希望','中的','进行','之后','先在','在画','面上','录屏','可以','the','and','with','then','screen','video','effect'}

@lru_cache(maxsize=10000)
def concepts(text):
    hits=[(m.start(),name) for name,pattern in CONCEPTS.items() if (m:=pattern.search(text))]
    return tuple(name for _,name in sorted(hits))

def descriptive(query):
    if not query or query.startswith('#') or re.fullmatch(r'[\w.-]+',query,re.ASCII):return False
    return len(re.findall(r'[\u3400-\u9fff]',query))>=4 or len(query.split())>=2

@lru_cache(maxsize=500)
def shot_notes(path):
    if not path:return ''
    try:lines=(ROOT/path).read_text('utf-8-sig').splitlines()
    except (OSError,UnicodeError):return ''
    section='';parts=[]
    for line in lines:
        if line.startswith('## '):section=line[3:].strip()
        elif line and section in ('意图','动效核心') and not line.startswith('#'):
            parts.append(line.strip('- ')[:125])
            if len(parts)>=4:break
    return ' '.join(parts)

@lru_cache(maxsize=8000)
def documents(aid,title,description,category,tags,card):
    from taxonomy import display
    notes=MEDIA_NOTES.get(aid) or [{}]
    extra=shot_notes(card)
    out=[]
    for note in notes:
        stages=note.get('stages',[])
        move='。'.join(stages) or description
        body=' '.join(x for x in [title,move,note.get('use',''),description if stages else '',category,extra,' '.join(tags)] if x)
        indexed=concepts(body+' '+aid)
        gloss=' '.join(display(t) for t in (category,*tags) if re.search('[A-Za-z]',t))
        passage='passage: '+' '.join(indexed)+'。'+body[:480]+' '+gloss[:120]
        out.append((hashlib.sha256((REVISION+passage).encode()).hexdigest(),passage,indexed,concepts(move),note))
    return out

def material(a):
    card=next((p for p in a.get('files',[]) if p.lower().endswith('.md')),'') if a['origin']=='shotcraft' else ''
    return documents(a['id'],a['title'],a.get('description',''),a.get('category',''),tuple(a.get('tags',[])),card)

def encoder():
    global MODEL
    if MODEL:return MODEL
    if not all((MODEL_DIR/f).is_file() for f in ('model.onnx','tokenizer.json')):return None
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer
        import numpy as np
    except ImportError:return None
    opts=ort.SessionOptions();opts.intra_op_num_threads=4;opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(MODEL_DIR/'model.onnx'),opts,providers=['CPUExecutionProvider'])
    tokenizer=Tokenizer.from_file(str(MODEL_DIR/'tokenizer.json'))
    tokenizer.enable_truncation(max_length=112)
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id('<pad>'),pad_token='<pad>')
    MODEL=(session,tokenizer,np)
    return MODEL

def encode(texts):
    session,tokenizer,np=MODEL
    batch=tokenizer.encode_batch(texts)
    ids=np.asarray([x.ids for x in batch],dtype=np.int64)
    masks=np.asarray([x.attention_mask for x in batch],dtype=np.int64)
    values={'input_ids':ids,'attention_mask':masks,'token_type_ids':np.zeros_like(ids)}
    hidden=session.run(None,{i.name:values[i.name] for i in session.get_inputs()})[0]
    masked=masks[:,:,None].astype(np.float32)
    avg=(hidden*masked).sum(axis=1)/masked.sum(axis=1).clip(min=1)
    return avg/np.linalg.norm(avg,axis=1,keepdims=True).clip(min=1e-9)

@lru_cache(maxsize=128)
def query_vector(q):
    return encode(['query: '+q])[0]

def similarities(q,docs):
    global LOADED
    with LOCK:
        if not encoder():return {}
        np=MODEL[2]
        if not LOADED:
            CACHE.parent.mkdir(parents=True,exist_ok=True)
            with sqlite3.connect(CACHE,timeout=30) as db:
                db.execute('CREATE TABLE IF NOT EXISTS vectors (digest TEXT PRIMARY KEY, embedding BLOB NOT NULL)')
                VECTORS.update((key,np.frombuffer(raw,np.float32)) for key,raw in db.execute('SELECT * FROM vectors'))
            LOADED=True
        missing={d[0]:d[1] for d in docs if d[0] not in VECTORS}
        if missing:
            ids=list(missing)
            with sqlite3.connect(CACHE,timeout=90) as db:
                for start in range(0,len(ids),16):
                    batch=ids[start:start+16]
                    vecs=encode([missing[k] for k in batch])
                    db.executemany('INSERT OR IGNORE INTO vectors VALUES(?,?)',[(k,v.tobytes()) for k,v in zip(batch,vecs)])
                    VECTORS.update(zip(batch,vecs))
        if not q or not docs:return {}
        keys=list(dict.fromkeys(d[0] for d in docs))
        scores=np.einsum('ij,j->i',np.stack([VECTORS[k] for k in keys]),query_vector(q))
        return dict(zip(keys,map(float,scores)))

class SemanticUnavailable(RuntimeError):
    """调用方要求纯向量排序时，不能无声退回关键词检索。"""


def rank(q,assets,*,semantic_only=False):
    """相似度负责跨语言召回；局部动作、顺序和经过核对的试播事实负责重排。"""
    negative=set()
    for name in concepts(q):
        mentions=list(CONCEPTS[name].finditer(q))
        if all(re.search(r'(?:不要|不用|不想要|别用|去掉|without |no )[^，。；,、]{0,4}$',q[:m.start()],re.I) for m in mentions):
            negative.add(name)
    query_actions=[x for x in concepts(q) if x not in negative]
    groups=[(a,material(a)) for a in assets]
    try:
        sims=similarities(q,[d for _,docs in groups for d in docs])
    except Exception as exc:
        if not semantic_only:
            raise
        raise SemanticUnavailable('本机向量计算失败，请检查模型、依赖和缓存目录。') from exc
    if semantic_only and groups and not sims:
        raise SemanticUnavailable('本机语义模型或依赖未就绪，请先运行 search.py 或启动素材库。')
    ranked={}
    for a,docs in groups:
        best=None
        for key,_,indexed,sequence,note in docs:
            matched=[action for action in query_actions if action in indexed]
            stage_hits=[action for action in query_actions if action in sequence]
            pairs=list(zip(stage_hits,stage_hits[1:]))
            ordered=sum(sequence.index(x)<sequence.index(y) for x,y in pairs)
            sem=sims.get(key,0.)
            # Distinctive objects and movement sequences matter more than generic shot words.
            coverage=sum(4.5 if x in SPECIFIC else 2.3 if x in ('光斑','光标','取景框','滚动','打字','聊天','图表') else 1.5 for x in matched)
            score=(sem-.77)*110 if sims else 0.
            score+=coverage+min(3,ordered)*1.2
            if query_actions and len(matched)==len(query_actions):score+=2.5
            if note and len(stage_hits)>=2:score+=2.
            if '寻找' in query_actions and ('锁定' in query_actions or '停留' in query_actions):
                score+=3.5 if '寻找' in sequence and any(x in sequence for x in ('锁定','停留')) else -3.5
                if note.get('endFocus')=='target':score+=2
                elif note.get('endFocus')=='overview':score-=2
            score-=7*len(negative.intersection(indexed))
            if semantic_only:
                score=sem
            evidence={'actions':matched,'ordered':ordered,'semantic':round(sem,6 if semantic_only else 3),
                      'stages':note.get('stages',[]),'use':note.get('use',''),'variation':note.get('variation','')}
            if best is None or score>best[0]:best=(score,evidence)
        ranked[a['id']]=best
    return ranked

if __name__=='__main__':
    from store import connect
    with connect() as db:
        rows=[json.loads(r[0]) for r in db.execute("SELECT body FROM assets WHERE kind='template' AND deleted=0")]
    docs=[d for a in rows for d in material(a)]
    similarities('',docs)
    print(len(rows),'个模板，',len({d[0] for d in docs if d[0] in VECTORS}),'条当前动作向量。',flush=True)
