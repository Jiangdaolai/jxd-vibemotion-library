"""从库内相对路径读取本地音效和外站索引。列出、筛选和试听本地条目均可离线使用。"""
import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from store import ROOT

HUB = ROOT / "support/sound"
SHARED = ROOT / "runtime/local/sound/index.json"
LOCAL = "sfx-local"
SITES = {
    "fs": ("freesound", "Freesound（开放录音社区）", "https://freesound.org/"),
    "mk": ("mixkit", "Mixkit（免版税素材站）", "https://mixkit.co/free-sound-effects/"),
    "kn": ("kenney", "Kenney（游戏音效库）", "https://kenney.nl/assets/category:Audio"),
    "px": ("pixabay", "Pixabay（免版税音效站）", "https://pixabay.com/sound-effects/"),
}
AUDIO = {".mp3", ".ogg", ".wav", ".m4a", ".flac", ".aif", ".aiff", ".opus"}
LICENSES = {"CC0": "公共领域贡献", "BY": "署名许可", "Attribution": "署名许可",
            "BY-NC": "署名、非商业使用", "Mixkit": "站点免版税许可", "Pixabay": "站点内容许可"}
FOLDERS = {
    "transition":"转场与掠过","impact":"撞击与制动","riser":"上升与蓄力","camera":"相机与推镜",
    "ui":"界面反馈","text":"键盘与书写","paper":"纸张与翻页","film":"胶片与磁带",
    "light":"点亮与闪光","data":"数据与电流","scifi":"科幻与空间","mech":"机械动作",
    "glass":"玻璃与晶体","fluid":"流体与水声","crowd":"人物与人群","counter":"时钟与节拍",
}
# 分类与动作标签各自保留。例如机械开关也可以按“锁位”或“点击”找到。
CUES = [
    ("机械动作","锁位 制动 锁定 卡扣","latch lock locking switch bolt vault"),
    ("转场与掠过","风声 穿越 气流","wind winds windy gust gusts air airy woosh whoosh swoosh swish"),
    ("转场与掠过","转场 掠过 逐环 滑动","woosh whoosh swoosh swish sweep sweeps sweeping swipe slide rollover scroll transition pass passby flyby"),
    ("点亮与闪光","点亮 提示音 音阶","chime chimes crystal sparkle sparkling shimmer glitter twinkle bell ping"),
    ("界面反馈","点击 按键","click clicks clicking button switch tap select selection mouse"),
    ("界面反馈","提示 回复 通知","beep bleep bleeps tone notification notify confirmation confirm alert message pop success"),
    ("键盘与书写","键盘 打字 输入 输出","keyboard keystroke typing typewriter"),
    ("键盘与书写","书写 描边 收笔","pencil pen marker chalk write writing stroke"),
    ("纸张与翻页","翻页 纸张","page pages book browse"),
    ("纸张与翻页","揉纸 纸张","crumple crinkle"),
    ("纸张与翻页","剪纸 裁纸 纸张","scissors slice"),
    ("纸张与翻页","装订 纸张","staple stapler"),
    ("纸张与翻页","纸张","paper"),
    ("时钟与节拍","节拍 律动 计时","clock tick ticker countdown rhythmic"),
    ("撞击与制动","撞击 落地 重音","impact hit hammer stomp slam thud collision"),
    ("上升与蓄力","上升 蓄力 升调","riser rising rise powerup buildup"),
    ("相机与推镜","快门 相机 推镜","shutter camera lens autofocus zoom"),
    ("胶片与磁带","磁带 胶片 倒带","cassette tape projector reel vinyl rewind"),
    ("数据与电流","故障 电流 数据","data glitch electric electricity static scan compute"),
    ("科幻与空间","科幻 空间","scifi sci space forcefield futuristic laser"),
    ("机械动作","机械 齿轮","metal metallic mech mechanical gear machine motor"),
    ("玻璃与晶体","玻璃","glass"),
    ("玻璃与晶体","碎裂","shatter shards debris"),
    ("流体与水声","水声 液体","liquid water drip splash bubble"),
    ("流体与水声","水滴 滴水","drip dripping"),
    ("人物与人群","掌声 拍手","applause clap"),
    ("人物与人群","人群","crowd"),
    ("人物与人群","心跳","heartbeat"),
]
HAN = re.compile(r"[\u3400-\u9fff]")
LOOKUP_KEY = re.compile(r"^(?:(?:fs|mk|kn|px|local):|sfx-)", re.I)
GENERIC = re.compile(r"音效|拟音|试听|声音|\bsound\s+effects?\b|\bsfx\b", re.I)
with (ROOT/"taxonomy/sound-titles.tsv").open(encoding="utf-8") as source:
    GLOSSES = dict(line.rstrip("\n").split("\t", 1) for line in source if line.strip())


def query_text(value):
    value = value.casefold().strip()
    return value if LOOKUP_KEY.match(value) else GENERIC.sub(" ", value).strip()


def search_score(query, tokens, asset):
    if not query:
        return 1
    if LOOKUP_KEY.match(query):
        return 100 if query in (asset["sourceKey"].casefold(), asset["id"].casefold()) else 0
    title = asset["title"].casefold()
    tags = " ".join(asset["tags"])
    metadata = " ".join([asset["category"], asset["description"], asset["packTerms"]]).casefold()
    score = sum(8 if t in title else 5 if t in tags else 2 if t in metadata else 0 for t in tokens)
    if query in title:
        score += 20
    if query == asset["nativeName"].casefold():
        score += 70
    if query in asset.get("sourceQueries", ()):
        position = asset.get("queryRanks", {}).get(query, 9)
        score += 36 + max(0, 9 - position) * 3
    return score


def words(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return set(re.findall(r"[a-z]+", text.casefold()))


def public_url(value):
    if not isinstance(value, str):
        return ""
    try:
        p = urlsplit(value)
        return value if p.scheme == "https" and p.hostname and not p.username and not p.password else ""
    except ValueError:
        return ""


def duration(value):
    try:
        parts = str(value).removesuffix("s").split(":")
        n = sum(float(p) * 60**i for i,p in enumerate(reversed(parts)))
        return round(n, 3) if n > 0 and math.isfinite(n) else None
    except ValueError:
        return None


def file_for(row, roots):
    name = row.get("file")
    if not isinstance(name, str) or not name or Path(name).anchor:
        return None
    p = (ROOT / name).resolve()
    if (p.suffix.lower() in AUDIO and p.is_relative_to(ROOT)
            and any(p.is_relative_to(folder) for folder in roots) and p.is_file()):
        return p
    return None


def metadata(path, default, warnings):
    if not path.is_file():
        warnings.append(f"缺少索引文件 {path.name}")
        return default
    try:
        result = json.loads(path.read_text("utf-8-sig"))
        if not isinstance(result, dict):
            raise ValueError("格式应为对象")
        return result
    except (OSError, ValueError) as exc:
        warnings.append(f"{path.name} 读取失败 · {exc}")
        return default


@dataclass
class Catalog:
    assets: dict
    sources: list
    warnings: list
    roots: tuple


def describe(row, local_path, folder):
    native = str(row.get("title") or row["key"]).strip()
    terms = words(native)
    # 材质和录制说明保留给全文检索，分类优先根据音效本身的名称。
    hits = [(category,tags.split()) for category,tags,en in CUES if terms.intersection(en.split())]
    category = FOLDERS.get(folder) or (hits[0][0] if hits else "其他音效")
    tags = list(dict.fromkeys(tag for _,group in hits for tag in group))
    gloss = GLOSSES.get(native.casefold()) or category
    title = native if HAN.search(native) else f"{native}（{gloss}）"
    key = row["key"]
    prefix, ref = key.split(":",1)
    # 使用固定、可置入网址的条目标识，完整制作键另存。
    safe_ref = ref if re.fullmatch(r"[A-Za-z0-9_-]{1,72}", ref) else hashlib.sha256(key.encode()).hexdigest()[:24]
    aid = f"sfx-{prefix}-{safe_ref}"
    local = prefix == "local"
    origin = LOCAL if local else SITES[prefix][0]
    page = public_url(row.get("page"))
    if not page and not local:
        if prefix=="fs" and ref.isdecimal():
            page=f"https://freesound.org/s/{ref}/"
        else:
            page=SITES[prefix][2]
    license_key = str(row.get("license") or "待核验")
    label = LICENSES.get(license_key,license_key)
    license_url=public_url(row.get("licenseUrl"))
    if not license_url and license_key=="CC0":
        license_url="https://creativecommons.org/publicdomain/zero/1.0/"
    measure = row.get("measure") or {}
    seconds = duration(measure.get("durationSec")) or duration(row.get("dur"))
    preview = "/api/media/"+aid if local_path else ""
    desc = str(row.get("desc") or "")
    asset = dict(id=aid,kind="sound",version="1",origin=origin,title=title,nativeName=native,
                 category=category,tags=tags,status="local-audio" if local_path else ("unavailable" if local else "indexed"),
                 sourceKey=key,description=desc,license=license_key,licenseLabel=label,licenseUrl=license_url,
                 durationSec=seconds,author=str(row.get("author") or ""),credit=str(row.get("credit") or ""),
                 url=page,mediaType="audio",preview=preview,remotePreview=public_url(row.get("preview")) if not local else "",
                 packTerms=" ".join([key, origin, str(row.get("author") or ""),native,folder,label,license_key]),
                 call={"sourceKey":key,"sourceUrl":page,"license":license_key})
    if local_path:
        asset["mediaPath"] = local_path.relative_to(ROOT).as_posix()
        asset["call"]["file"] = asset["mediaPath"]
    if prefix == "px":
        asset["sourceQueries"] = row.get("queries", [])
        asset["queryRanks"] = row.get("queryRanks", {})
        asset["call"].update(sourceUrl=page, author=asset["author"], licenseUrl=license_url,
                             retrieval="source-page")
    return asset


def signature(path):
    try:
        s=path.stat()
        return s.st_mtime_ns,s.st_size
    except FileNotFoundError:
        return None


def catalog():
    files = (HUB/"catalog/local_index.json", HUB/"online.json", SHARED)
    return _read(files, tuple(signature(p) for p in files))


@lru_cache(maxsize=1)
def _read(files, stamps):
    local_file, online_file, cache_file = files
    warnings = []
    roots = (HUB/"audio/sfx", ROOT/"public/audio/cues")
    local = metadata(local_file, {}, warnings)
    shared = metadata(online_file, {}, warnings)
    if cache_file.is_file() and cache_file.resolve().is_relative_to(ROOT/"runtime/local"):
        for key, row in metadata(cache_file, {}, warnings).items():
            if (isinstance(row, dict) and re.fullmatch(r"px:\d+", key) and row.get("key") == key):
                shared[key] = {**shared.get(key, {}), **row}
    local_rows = local.get("items", [])
    if not isinstance(local_rows, list):
        warnings.append("本地音效清单格式无效")
        local_rows = []
    online = [r for k,r in shared.items() if k.partition(":")[0] in SITES]
    assets={}
    for row in [*local_rows,*online]:
        if not isinstance(row,dict) or not isinstance(row.get("key"),str):
            continue
        prefix,_,ref=row["key"].partition(":")
        if not ref or prefix not in {*SITES,"local"}:
            continue
        p = file_for(row,roots) if prefix=="local" else None
        folder = (p or Path(row.get("file",""))).parent.name if prefix=="local" else ""
        a=describe(row,p,folder)
        assets[a["id"]]=a
    counts=Counter(a["origin"] for a in assets.values())
    sources=[dict(id=LOCAL,label="本地音效库",kind="sound",count=counts[LOCAL])]
    sources += [dict(id=origin,label=label,url=url,kind="sound",count=counts[origin])
                for origin,label,url in SITES.values()]
    return Catalog(assets,sources,warnings,roots)


def get(aid, version=None):
    a=catalog().assets[aid]
    if version and version != a["version"]:
        raise KeyError(aid)
    return dict(a)


def local_media(a):
    current = catalog()
    registered = current.assets.get(a.get("id"))
    if not registered or registered.get("origin") != LOCAL:
        raise KeyError(a.get("id"))
    p = file_for({"file": registered.get("mediaPath")}, current.roots)
    if not p:
        raise KeyError(a["id"])
    return p


def links(query, origin="", category="", tag=""):
    if origin==LOCAL:
        return []
    term=query_text(query) or tag or category
    if HAN.search(term):
        terms=[en.split()[0] for cat,tags,en in CUES if any(w in term for w in tags.split()) or cat==term]
        term=" ".join(dict.fromkeys(terms)) or term
    term=term[:220]
    encoded=quote(term,safe="")
    urls={"fs":"https://freesound.org/search/?"+urlencode({"q":term}),
          "mk":SITES["mk"][2]+("discover/"+quote(term.replace(" ","-"),safe="-")+"/" if term else ""),
          "kn":SITES["kn"][2],
          "px":SITES["px"][2]+("search/"+encoded+"/" if term else "")}
    return [dict(origin=ident,label=label,url=urls[key]) for key,(ident,label,_) in SITES.items() if not origin or origin==ident]
