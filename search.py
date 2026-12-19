"""给本机智能体使用的动效向量检索命令。标准输出只写一份 JSON。"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys

import bootstrap


def main():
    parser = argparse.ArgumentParser(description='用本机向量模型查找动效模板')
    parser.add_argument('q', help='动作、分镜或口播描述')
    parser.add_argument('--limit', type=int, default=5, help='返回数量，默认 5，最多 80')
    parser.add_argument('--offset', type=int, default=0, help='跳过前几项')
    args = parser.parse_args()
    if not args.q.strip() or not 1 <= args.limit <= 80 or args.offset < 0:
        raise ValueError('请提供非空描述，返回数量须为 1 至 80，偏移量须为非负数。')

    # 首次检索只准备模型与本地依赖，不启动浏览器或下载渲染工具。
    python = bootstrap.install_search()
    if Path(sys.prefix).resolve() != (bootstrap.ROOT/'.venv').resolve():
        return subprocess.call([str(python), '-X', 'utf8', str(Path(__file__).resolve()), *sys.argv[1:]])
    bootstrap.unpack(model_only=True)
    from server import search_response
    from store import connect, dump
    with closing(connect()) as db:
        result = search_response(db, dict(kind='template', mode='semantic', **vars(args)))
    print(dump(result))
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        sys.exit(main())
    except Exception as error:
        if error.__cause__:
            print(error.__cause__, file=sys.stderr)
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        sys.exit(1)
