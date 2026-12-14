"""视觉风格按条目读取资料。缓存和原始元数据只留在本机。"""

from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import tempfile
import threading
from time import monotonic
from urllib.request import HTTPRedirectHandler, Request, build_opener


CACHE = Path(__file__).resolve().parent / "runtime" / "atlas-local"
BASE = "https://atlas.letz.ai"
_locks = [threading.RLock() for _ in range(67)]
_retry_after = {}
_offline = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" width="640" height="360">
<rect width="640" height="360" fill="#17191e"/>
<g text-anchor="middle" font-family="system-ui,sans-serif">
<text x="320" y="166" font-size="28" fill="white">预览暂不可用</text>
<text x="320" y="211" font-size="21" fill="#c2c5cc">请联网后刷新重试</text>
</g></svg>""".encode()


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _slug(a):
    match = re.fullmatch(r"atlas-([a-z0-9][a-z0-9-]{0,99})", a["id"])
    if not match:
        raise ValueError("无效的视觉风格编号")
    return match.group(1)


def _download(path, limit):
    request = Request(BASE + path, headers={"User-Agent": "MotionCatalog/1.0"})
    try:
        with build_opener(_NoRedirects()).open(request, timeout=7) as response:
            data = response.read(limit + 1)
    except HTTPException as error:
        raise OSError("未能完整读取风格资料") from error
    if not data or len(data) > limit:
        raise ValueError("风格资料长度异常")
    return data


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with handle:
            handle.write(data)
        os.replace(handle.name, path)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def _parse(raw, slug):
    info = json.loads(raw)
    if (not isinstance(info, dict) or info.get("requestedSlug") != slug
            or not isinstance(info.get("effect"), dict)
            or not isinstance(info.get("prompt"), str)):
        raise ValueError("风格资料格式异常")
    return info


def _entry(slug):
    path = CACHE / (slug + ".json")
    # 同一项的缩略图与大窗常同时请求，缓存写完后再交给下一个请求。
    with _locks[hash(slug) % len(_locks)]:
        if path.is_file():
            try:
                return _parse(path.read_bytes(), slug)
            except (OSError, ValueError):
                pass
        if _retry_after.get(path, 0) > monotonic():
            raise OSError("风格资料暂不可用")
        try:
            raw = _download("/api/public/atlas/effects/" + slug, 512 * 1024)
            info = _parse(raw, slug)
            _save(path, raw)
            return info
        except (OSError, ValueError):
            _retry_after[path] = monotonic() + 5
            raise


def _image_path(effect):
    path = effect.get("image")
    # 个别原图由第三方托管，使用同站发布的对应投影片。
    if isinstance(path, str) and re.fullmatch(r"/images/fx/[a-zA-Z0-9_-]+\.webp", path):
        return path
    slide = effect.get("slide")
    if isinstance(slide, int) and 0 < slide <= 99999:
        return f"/images/fx/s{slide:03d}.webp"
    raise ValueError("无效的风格预览编号")


def _is_webp(header, size):
    return (size > 16 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
            and int.from_bytes(header[4:8], "little") + 8 == size)


def poster(a):
    """返回可供本地网站展示的图片文件，断网时提供可读的占位图。"""
    slug = _slug(a)
    path = CACHE / "images" / (slug + ".webp")
    with _locks[hash(slug) % len(_locks)]:
        if path.is_file():
            with path.open("rb") as stream:
                if _is_webp(stream.read(12), os.fstat(stream.fileno()).st_size):
                    return path
        if _retry_after.get(path, 0) <= monotonic():
            try:
                resource = _image_path(_entry(slug)["effect"])
                raw = _download(resource, 8 * 1024 * 1024)
                if not _is_webp(raw, len(raw)):
                    raise ValueError("风格预览文件格式异常")
                _save(path, raw)
                return path
            except (OSError, ValueError):
                _retry_after[path] = monotonic() + 5
        fallback = CACHE / "offline.svg"
        if not fallback.is_file():
            _save(fallback, _offline)
        return fallback


def enrich(a):
    """仅向界面和导出配置提供描述、提示词及使用方法。"""
    item = a.copy()
    try:
        info = _entry(_slug(a))
        body = {part["label"]: part["text"] for part in info["effect"].get("body", [])
                if isinstance(part, dict) and isinstance(part.get("text"), str) and "label" in part}
        item.update(description=body.get("Principle") or body.get("Identify") or a["title"],
                    prompt=info["prompt"],
                    instructions="拖动进度条对照画面，复制提示词后替换主体与场景。" if a.get("compareOriginal")
                    else "拖动进度条查看局部细节，复制提示词后替换主体与场景。")
        config = {"style": a["title"], "description": item["description"], "prompt": item["prompt"]}
        if body.get("Try it out"):
            config["exercise"] = body["Try it out"]
    except (OSError, ValueError, TypeError, KeyError):
        item.update(description="本机还没有这项风格的说明，请联网后重新打开。",
                    prompt="", instructions="联网加载一次后即可离线查看。")
        config = {"style": a["title"], "description": item["description"]}
    item["sourceText"] = json.dumps(config, indent=2, ensure_ascii=False)
    return item
