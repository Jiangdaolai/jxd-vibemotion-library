"""按请求检索外站音效页面。仅将检索词发送给公开检索服务，不上传素材文件。"""
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import Future

from sound_catalog import CUES, HAN, HUB, LOOKUP_KEY, SHARED, query_text

_lock = threading.Lock()
_pending = {}
_recent = {}


def keywords(query):
    if not HAN.search(query):
        return query
    terms = [en.split()[0] for _, tags, en in CUES if any(t in query for t in tags.split())]
    if any(t in query for t in ("穿越", "掠过", "飞过", "呼啸", "破风")):
        terms.append("whoosh pass by")
    return " ".join(dict.fromkeys([*terms, query]))[:360]


def discover(value):
    if not isinstance(value, str) or len(value) > 160:
        raise ValueError("检索词须为 1 至 160 个字符")
    query = query_text(value)
    if not query or LOOKUP_KEY.match(query):
        raise ValueError("请输入动作、材质或音效原名")
    with _lock:
        fresh = _recent.get(query)
        if fresh and time.monotonic() - fresh[0] < 300:
            return fresh[1]
        task = _pending.get(query)
        owner = task is None
        if owner:
            if len(_pending) >= 2:
                raise RuntimeError("正在处理其他联网查询，请稍后重试")
            task = _pending[query] = Future()
    if not owner:
        return task.result(timeout=36)
    try:
        script = HUB / "src/pixabay_index.py"
        if not script.is_file():
            raise RuntimeError("音效网页检索模块缺失")
        if not SHARED.resolve().is_relative_to(HUB.parents[1] / "runtime/local"):
            raise RuntimeError("音效索引路径无效")
        SHARED.parent.mkdir(parents=True,exist_ok=True)
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(script), "--query="+keywords(query),
             "--label="+query], capture_output=True, text=True,
            encoding="utf-8", timeout=32, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode:
            raise RuntimeError("网页检索没有返回有效结果，请稍后重试")
        data = json.loads(result.stdout)
        with _lock:
            if len(_recent) >= 64:
                del _recent[min(_recent, key=lambda k: _recent[k][0])]
            _recent[query] = (time.monotonic(), data)
        task.set_result(data)
        return data
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        error = RuntimeError("联网查询超时" if isinstance(exc, subprocess.TimeoutExpired) else (str(exc) if isinstance(exc, RuntimeError) else "联网查询未完成，请稍后重试"))
        task.set_exception(error)
        raise error from exc
    finally:
        with _lock:
            _pending.pop(query, None)
