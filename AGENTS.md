# 江小道动效素材库 · 智能体接入

## 只需检索

在已下载的项目根目录运行。需要 Python（程序运行环境）3.11 或更高版本。调用程序时将描述作为单独参数传入。

```sh
python -X utf8 search.py "光标逐个扫过卡片，选中一张后镜头推近" --limit 5
```

首次联网安装依赖并构建索引可能需要几分钟。之后在本机计算，复用 `runtime/local/motion-search.sqlite3`。标准输出是一份 JSON（结构化数据），安装进度写入标准错误。成功退出码为 0。可用 `--offset 5 --limit 5` 翻页，每次最多 80 条。

| 返回字段 | 用途 |
| --- | --- |
| `total` | 参与排序的模板总数 |
| `items[].id`、`items[].title` | 模板编号和名称 |
| `items[].searchEvidence.semantic` | 描述与模板文本之间的余弦相似度。数值越高越接近，不能当作正确概率 |
| `items[].searchEvidence.stages` | 已登记的试播动作，部分模板为空 |
| `items[].config` | 可复制的调用配置，包含匹配到的变体（如有） |
| `items[].cardPreviews` | 本机网页服务提供的预览路径 |

建议先选前 3 至 5 项，再用标题、描述、试播动作和预览确认。即使没有合适的模板，向量检索也会返回最接近的候选。

## 多次检索或读取源码

需要完整的网页运行环境，见[启动说明](README.md#启动)。运行 `python -X utf8 bootstrap.py --no-browser`，使用启动器打印的本机地址。下面的示例使用默认端口。

```python
import json
from urllib.parse import urlencode
from urllib.request import urlopen

base = "http://127.0.0.1:4398"
q = "手电筒的光四处寻找，最后停在目标卡片上"
args = urlencode({"kind": "template", "mode": "semantic", "q": q, "limit": 5})
with urlopen(base + "/api/search?" + args, timeout=180) as response:
    for row in json.load(response)["items"]:
        print(row["id"], row["searchEvidence"]["semantic"], row["config"])
```

| 本机只读请求 | 说明 |
| --- | --- |
| `GET /api/edition` | 确认 `edition` 为 `public`，读取目录版本和当前提交 |
| `GET /api/search?kind=template&mode=semantic&q=转场&limit=5` | 强制按向量相似度排序，短词也生效。支持 `offset`、`origin`、`category`、`tag`、`status` |
| `GET /api/search?kind=template&q=一束光寻找并锁定目标` | 默认混合检索。完整描述会结合向量、动作顺序和关键词，短词通常只匹配关键词 |
| `GET /api/select?shot=一束光寻找并锁定目标` | 根据分镜获取 `candidates`、`reason`、`preview`、`config`。口播改用 `voice`，两者选一 |
| `GET /api/assets/{id}`、`GET /api/config/{id}`、`GET /api/code/{id}` | 分别读取详情、默认调用配置和可用的源码或说明 |

中文参数请按示例编码。纯向量模式要求本机模型可用，模型异常时返回 503（服务暂不可用）。模型处理模板描述、标签和动作记录，无需外部向量服务或密钥。使用素材前请核对[使用许可](LICENSE)和[第三方说明](THIRD_PARTY.md)。

## 更新与确认

网页会主动显示可用更新。只使用命令行时，可运行 `python -X utf8 updates.py` 检查，或读取本机的 `GET /api/updates`。不要在每次检索时重复检查。离线时可跳过。

- `status=current` 表示当前无需更新。`status=error` 表示检查未完成，仍可使用本地库。
- `status=available` 时，向用户展示 `detailsUrl` 并询问是否升级。用户没有明确同意时，继续使用当前版本。
- 用户同意且 `canApply=true` 时，可在网页点「确认更新」，或运行 `python -X utf8 updates.py --apply <latest>`，将占位符替换为刚确认的完整提交号。完成后按 `status=restart` 提示重新启动。
- `canApply=false` 时查看 `reason`，使用 `downloadUrl` 下载并解压到新目录。保留现有的个人资料和未提交文件。
