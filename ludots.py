"""开放素材归档的固定版本、可复用文件与按需拉取。"""
import gzip
import hashlib
import io
import json
import re
import shutil
import stat
import tempfile
import threading
import time
import zipfile
from collections import defaultdict
from functools import lru_cache
from pathlib import Path, PurePosixPath
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from store import DB, ROOT

REPOSITORY = 'MightyBubble/Ludots-Assets'
REVISION = 'fab331eff1cb9c552c60399ea10186ef675cd460'
CATALOG = ROOT / 'taxonomy' / 'ludots-index.json.gz'
CACHE = DB.parent / 'ludots-files'
ORIGIN = 'ludots'
KIND = 'resource'
LOCKS = defaultdict(threading.Lock)


def archive_url(revision, archive):
    return f'https://media.githubusercontent.com/media/{REPOSITORY}/{revision}/{quote(archive)}'


def read_url(url, limit, timeout=30):
    for attempt in range(3):
        try:
            request = Request(url, headers={'User-Agent': 'JiangXiaodao-Motion-Library/1.0'})
            with urlopen(request, timeout=timeout) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError('来源返回的文件超过预期大小')
            return data
        except (OSError, URLError) as exc:
            if attempt == 2:
                raise ValueError('暂时无法下载素材包，请联网后重试') from exc
            time.sleep(attempt + 1)


def verified_zip(pack, revision):
    data = read_url(archive_url(revision, pack['archive']), pack['bytes'])
    if len(data) != pack['bytes'] or hashlib.sha256(data).hexdigest() != pack['sha256']:
        raise ValueError('原始包的大小或校验值与固定版本不符，请重试或更新索引')
    return zipfile.ZipFile(io.BytesIO(data))


@lru_cache(maxsize=1)
def packs():
    with gzip.open(CATALOG, 'rt', encoding='utf8') as stream:
        catalog = json.load(stream)
    if catalog['revision'] != REVISION:
        raise ValueError('归档目录版本与本地程序不匹配')
    return {row['archive']: row for row in catalog['packs']}


def safe_member(name):
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
        raise ValueError('原始包成员路径无效')
    if any(part.endswith((' ', '.')) or re.match(r'^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)', part, re.I)
           for part in path.parts):
        raise ValueError('原始包包含本机不可用的路径')
    return path


def unpack(pack, revision, target):
    with tempfile.TemporaryDirectory(prefix='.fetch-', dir=target.parent) as temporary:
        folder = Path(temporary) / 'payload'
        folder.mkdir()
        with verified_zip(pack, revision) as archive:
            for item in archive.infolist():
                path = safe_member(item.filename)
                if item.is_dir() or '__MACOSX' in path.parts:
                    continue
                if stat.S_ISLNK(item.external_attr >> 16):
                    continue
                output = folder / path
                output.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, output.open('wb') as out:
                    shutil.copyfileobj(source, out)
        (folder / '.ludots-source.json').write_text(json.dumps({
            'revision': revision, 'archive': pack['archive'], 'sha256': pack['sha256'],
            'source': pack['source'], 'license': 'CC0-1.0',
        }, ensure_ascii=False, indent=2), encoding='utf8')
        try:
            folder.rename(target)
        except OSError:
            if not (target / '.ludots-source.json').is_file():
                raise


def source_location(asset, cache=None):
    if (asset.get('kind') != KIND or asset.get('origin') != ORIGIN
            or asset.get('version') != REVISION):
        raise ValueError('此条目没有该版本的公开素材包')
    spec = asset['archiveEntry']
    archive = safe_member(spec['archive'])
    if len(archive.parts) != 2 or archive.parts[0] not in ('kenney','kaykit','animations') or archive.suffix != '.zip':
        raise ValueError('素材包的归档位置无效')
    if not re.fullmatch('[0-9a-f]{64}', asset['digest']) or not isinstance(asset['packBytes'],int) or asset['packBytes'] <= 0:
        raise ValueError('素材包缺少版本校验资料')
    # 下载入口只接受本版本的固定原包，拒绝条目中被篡改的大小、地址或校验值。
    expected = packs().get(spec['archive'])
    if (not expected or expected['bytes'] != asset['packBytes']
            or expected['sha256'] != asset['digest'] or expected['source'] != asset['url']
            or expected['license'] != asset['licenseUrl']):
        raise ValueError('当前条目与素材包索引不一致')
    pack = {'archive': spec['archive'], 'sha256': asset['digest'], 'bytes': asset['packBytes'],
            'source': asset['url'], 'license': asset['licenseUrl']}
    target = (Path(cache) if cache else CACHE) / pack['sha256'][:20]
    member = spec.get('member')
    source = target / safe_member(member) if member else target
    return pack, target, source


def receipt(asset, pack, target, source, cached):
    spec = asset['archiveEntry']
    return {
        'asset': asset['id'], 'version': asset['version'], 'sourcePath': str(source.resolve()),
        'packDirectory': str(target.resolve()), 'member': spec.get('member'), 'clip': spec.get('clip'),
        'rig': spec.get('rig'), 'alternatives': spec.get('alternatives', []),
        'license': 'CC0-1.0', 'licenseUrl': pack['license'], 'sha256': pack['sha256'],
        'archiveUrl': archive_url(asset['version'], pack['archive']), 'cached': cached,
    }


def local_source(asset):
    pack, target, source = source_location(asset)
    if (target / '.ludots-source.json').is_file() and source.exists():
        return receipt(asset, pack, target, source, True)


def fetch_source(asset, cache=None):
    pack, target, source = source_location(asset, cache)
    with LOCKS[pack['sha256']]:
        cached = (target / '.ludots-source.json').is_file()
        if not cached:
            target.parent.mkdir(parents=True, exist_ok=True)
            unpack(pack, asset['version'], target)
    if asset['archiveEntry'].get('member') and not source.is_file():
        raise FileNotFoundError(source)
    return receipt(asset, pack, target, source, cached)
