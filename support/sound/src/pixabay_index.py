"""限定站点查询公开网页索引。只登记单条音效的制作编号和来源，不读取媒体。"""
import argparse
import html
import json
import re
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from common import INDEX, load, locked, save

SERVICE = "https://mcp.exa.ai/mcp"
LICENSE = "https://pixabay.com/service/license-summary/"
OBJECTIVE = (
    "Return individual Pixabay sound effects matching the requested sound and action. "
    "Prefer distinct, specific track detail pages under pixabay.com/sound-effects/ with a numeric asset ID. "
    "Exclude search results, categories, playlists, profiles and music. Return original track title, page URL and duration if indexed."
)


def rpc(headers, method, params, call_id=None):
    body = {"jsonrpc": "2.0", "method": method, "params": params}
    if call_id is not None:
        body["id"] = call_id
    req = Request(SERVICE, data=json.dumps(body).encode(), headers=headers)
    with urlopen(req, timeout=10) as response:
        if session := response.headers.get("Mcp-Session-Id"):
            headers["Mcp-Session-Id"] = session
        if call_id is None:
            return {}
        raw = response.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError("网页索引响应超过上限")
        if response.headers.get_content_type() == "text/event-stream":
            messages = (json.loads(line[5:]) for line in raw.decode().splitlines() if line.startswith("data:"))
            reply = next((m for m in messages if m.get("id") == call_id), {})
        else:
            reply = json.loads(raw)
    if reply.get("id") != call_id or "result" not in reply:
        raise ValueError("网页检索服务未返回结果：" + str(reply.get("error", {}).get("message", "缺少响应编号"))[:160])
    return reply["result"]


def parse_results(content, limit):
    rows = {}
    for block in content:
        if block.get("type") != "text":
            continue
        for entry in re.split(r"(?m)^---\s*$", block.get("text", "")):
            pair = re.search(r"(?m)^Title: ([^\r\n]+)\r?\nURL: (https://[^\s<>]+)", entry)
            if not pair:
                continue
            addr = urlsplit(pair[2])
            match = re.fullmatch(r"/(?:[a-z]{2}/)?sound-effects/[^/]+-(\d+)/?", addr.path)
            if addr.netloc.lower() not in ("pixabay.com", "www.pixabay.com") or not match:
                continue
            key = "px:" + match[1]
            title = html.unescape(pair[1].split(" | ", 1)[0]).strip()
            name, by, author = title.rpartition(" by ")
            stamp = re.search(r"(?m)^0:00\s*\n\s*(\d{1,3}:[0-5]\d)\s*$", entry)
            licensed = bool(re.search(r"Free for use under the Pixabay Content License", entry, re.I))
            rows.setdefault(key, {
                "key": key, "title": name if by else title, "author": author if by else "",
                "page": "https://pixabay.com" + addr.path.rstrip("/") + "/",
                "dur": stamp[1] if stamp else None,
                "license": "Pixabay" if licensed else "待原站核验",
                "licenseUrl": LICENSE if licensed else "",
                "credit": "按原站内容许可使用" if licensed else "制作时在原站核验",
                "delivery": "source-page",
            })
    return list(rows.values())[:limit]


def search(query, limit=8):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "User-Agent": "MotionSoundCatalog/1.0"}
    options = {"protocolVersion": "2025-03-26", "capabilities": {},
               "clientInfo": {"name": "motion-sound-catalog", "version": "1.0"}}
    init = rpc(headers, "initialize", options, 1)
    headers["MCP-Protocol-Version"] = init["protocolVersion"]
    rpc(headers, "notifications/initialized", {})
    arguments = {"query": "site:pixabay.com/sound-effects/ " + query, "objective": OBJECTIVE,
                 "numResults": limit}
    result = rpc(headers, "tools/call", {"name": "web_search_exa", "arguments": arguments}, 2)
    content = result.get("content", [])
    if result.get("isError"):
        message = next((b.get("text", "") for b in content if b.get("type") == "text"), "")
        raise ValueError("网页检索服务返回错误：" + message[:180])
    if not isinstance(content, list) or not content:
        raise ValueError("网页检索服务响应格式异常")
    messages = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
    if not re.search(r"(?m)^Title: .+\r?\nURL: https?://", messages) and not re.search(
        r"no (?:search )?results|no matches|did not return any", messages, re.I
    ):
        raise ValueError("网页索引未返回可识别的音效条目；可稍后重试")
    return parse_results(content, limit)


def register(index, rows, query):
    if not rows:
        return
    with locked(index.with_suffix(".lock"), timeout=8):
        catalogue = load(index) if index.is_file() else {}
        changed = False
        for position, row in enumerate(rows, 1):
            key = row["key"]
            before = catalogue.get(key, {})
            # 已取得的媒体地址、测量、许可和人工确认优先保留。
            incoming = {k: v for k, v in row.items() if v is not None and v != ""}
            if incoming.get("license") == "待原站核验" and before.get("license"):
                incoming.pop("license")
            terms = list(dict.fromkeys([*before.get("queries", []), query]))[-32:]
            ranks = {k: v for k, v in before.get("queryRanks", {}).items() if k in terms}
            ranks[query] = position
            after = {**before, **incoming, "queries": terms, "queryRanks": ranks}
            if after != before:
                catalogue[key] = after
                changed = True
        if changed:
            save(index, catalogue)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    if not (0 < len(args.query) <= 360 and 0 < len(args.label) <= 160):
        parser.error("检索词长度超限")
    rows = search(args.query)
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    register(INDEX, rows, args.label)
    print(json.dumps({"keys": [row["key"] for row in rows]}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
