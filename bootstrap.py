"""解压校验本地模型，首次启动时建立当前用户自己的素材目录。"""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil

import subprocess
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
SEED = ROOT/'data'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def project_path(base, rel):
    path = (base/rel).resolve()
    if not path.is_relative_to(base):
        raise ValueError('无效的素材路径')
    return path


def unpack(*, model_only=False):
    items = json.loads((SEED/'blobs.json').read_text('utf8'))
    for rel, info in items.items():
        if model_only and not rel.startswith('runtime/retrieval/'):
            continue
        target = project_path(ROOT, rel)
        if target.is_file() and target.stat().st_size == info['size'] and digest(target) == info['sha256']:
            continue
        print('正在校验和还原', target.name, file=sys.stderr, flush=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, suffix='.part', delete=False) as f:
            tmp = Path(f.name)
            try:
                for part in info['parts']:
                    with gzip.open(project_path(SEED, part), 'rb') as src:
                        shutil.copyfileobj(src, f)
                f.close()
                if tmp.stat().st_size != info['size'] or digest(tmp) != info['sha256']:
                    raise ValueError(f'{target.name} 校验失败，请重新获取完整目录。')
                os.replace(tmp, target)
            finally:
                f.close()
                tmp.unlink(missing_ok=True)


def install():
    if sys.version_info < (3,11):
        sys.exit('请安装 64 位 Python（程序运行环境）3.11 或更高版本，推荐 3.12。')
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not npm or not shutil.which('node'):
        sys.exit('请安装 Node.js（脚本运行环境）22 或更高版本并重新启动。')
    rt = ROOT/'runtime'
    lock = digest(rt/'package-lock.json')
    marker = rt/'node_modules/.catalog-lock'
    if not marker.is_file() or marker.read_text() != lock or not (rt/'node_modules/esbuild/package.json').is_file():
        print('正在安装动效预览依赖。', flush=True)
        subprocess.run([npm, 'ci', '--no-fund', '--no-audit', '--prefer-offline'], cwd=rt, check=True)
        marker.write_text(lock)
    return install_search()


def install_search():
    """命令行检索和桌面入口共用同一套模型依赖。"""
    if sys.version_info < (3,11):
        sys.exit('请安装 Python（程序运行环境）3.11 或更高版本。')
    env = ROOT/'.venv'
    python = env/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not python.is_file():
        subprocess.run([sys.executable,'-m','venv',str(env)],check=True)
    lock = digest(ROOT/'requirements.txt')
    marker = env/'.catalog-lock'
    if not marker.is_file() or marker.read_text() != lock:
        print('正在安装本机语义检索依赖。', file=sys.stderr, flush=True)
        subprocess.run([str(python), '-m','pip','install','--disable-pip-version-check','-r',str(ROOT/'requirements.txt')],check=True,stdout=sys.stderr)
        marker.write_text(lock)
    return python


if __name__=='__main__':
    if not any(flag in sys.argv for flag in ('--no-browser','--initialize-only','--prepare-only')):
        try:
            from desktop import create
            create()
        except (OSError, subprocess.SubprocessError) as exc:
            print('未能创建桌面入口，继续启动素材库。', exc, file=sys.stderr)
    unpack()
    if '--prepare-only' in sys.argv:
        install()
    else:
        exe = install()
        subprocess.run([str(exe),'-X','utf8',str(ROOT/'start_library.py'),*sys.argv[1:]],cwd=ROOT,check=True)
