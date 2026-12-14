"""按素材库复制的配置导出视频。"""
import argparse
import json
import math
from pathlib import Path

from source_preview import render_asset
from store import connect, get


def render(spec, destination):
    if not isinstance(spec, dict) or not spec.get("asset"):
        raise ValueError("请使用包含素材编号的调用配置")
    with connect() as c:
        asset = get(c, spec["asset"], spec.get("version"))
        if asset.get("engine") == "binding":
            spec = {**spec, "style": asset["id"]}
            asset = get(c, asset["target"])
    if asset["kind"] != "template" and asset.get("engine") != "atlas-study":
        raise ValueError("请先将风格或字体应用到可导出的模板上")
    if asset["id"] == "account-wall":
        params = spec.get("params", {})
        tempo = float(params.get("tempo", 1))
        if not math.isfinite(tempo) or not .4 <= tempo <= 2:
            raise ValueError("速度应在 0.4 至 2 之间")
        if "durationSeconds" in params and not .05 <= float(params["durationSeconds"]) <= 600:
            raise ValueError("时长应在 0.05 至 600 秒之间")
    return render_asset(asset, spec, destination)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="导出动效视频")
    cli.add_argument("config", type=Path, help="调用配置文件")
    cli.add_argument("output", type=Path, help="输出视频文件")
    args = cli.parse_args()
    print(json.dumps(render(json.loads(args.config.read_text("utf-8-sig")), args.output), ensure_ascii=False))
