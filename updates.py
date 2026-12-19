"""公开版更新。检查只读远端公开信息，写入只接受用户确认的主分支提交。"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.client import HTTPException
from urllib.request import Request, urlopen

from store import ROOT, CATALOG_VERSION

REPO = 'Jiangdaolai/jxd-vibemotion-library'
WEB = f'https://github.com/{REPO}'
ORIGINS = {WEB, WEB+'.git', f'git@github.com:{REPO}.git', f'ssh://git@github.com/{REPO}.git'}
SHA = re.compile('[0-9a-f]{40}')
CHECK_LOCK = threading.Lock()
APPLY_LOCK = threading.Lock()
_cached = None


class UpdateError(RuntimeError):
    pass


def git(*args, timeout=10):
    try:
        proc = subprocess.run(['git', *args], cwd=ROOT, check=True,
                              env={**os.environ, 'GIT_TERMINAL_PROMPT':'0'},
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        return proc.stdout.decode('utf8', errors='replace').strip()
    except (OSError,subprocess.SubprocessError) as exc:
        raise UpdateError('无法完成版本管理操作，请检查网络和本地仓库状态。') from exc


def revision():
    """压缩包尽量读归档时写入的提交号，不能误用上层目录的仓库。"""
    try:
        if (ROOT/'.git').exists():
            value = git('rev-parse','HEAD')
        else:
            value = (ROOT/'revision.txt').read_text('ascii').strip()
        return value if SHA.fullmatch(value) else ''
    except (OSError,UnicodeError,UpdateError):
        return ''


def read_remote(url):
    request = Request(url, headers={'User-Agent':f'JXD-VibeMotion/{CATALOG_VERSION}'})
    try:
        with urlopen(request, timeout=6) as response:
            return response.read(8192)
    except (OSError,HTTPException) as exc:
        raise UpdateError('暂时无法连接公开仓库，请稍后重试。本地素材库仍可使用。') from exc


def remote_head(force=False):
    global _cached
    with CHECK_LOCK:
        if not force and _cached and time.monotonic()-_cached[0] < 3600:
            return _cached[1]
        data = read_remote(f'https://api.github.com/repos/{REPO}/git/ref/heads/main')
        try:
            obj = json.loads(data)['object']
            if obj['type']!='commit' or not SHA.fullmatch(obj['sha']):
                raise ValueError
        except (KeyError,TypeError,ValueError) as exc:
            raise UpdateError('仓库返回的版本信息无效，请稍后重试。') from exc
        _cached = (time.monotonic(),obj['sha'])
        return obj['sha']


def remote_version(commit):
    data = read_remote(f'https://raw.githubusercontent.com/{REPO}/{commit}/VERSION')
    if not re.fullmatch(rb'[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}',data.strip()):
        raise UpdateError('无法识别公开版版本号。')
    return data.decode('ascii').strip()


def blocked_reason():
    if not (ROOT/'.git').is_dir():
        return '请将新版解压到新目录，保留原目录中的个人记录。'
    try:
        if git('remote','get-url','origin') not in ORIGINS or git('rev-parse','--show-prefix'):
            return '仅支持在官方公开仓库原目录内更新。'
        if git('branch','--show-current')!='main':
            return '当前不是主分支，已停用原地更新。'
        if git('status','--porcelain','--untracked-files=normal'):
            return '目录内有尚未提交的文件，请先保留自己的修改。'
    except UpdateError as exc:
        return str(exc)
    return ''


def check(force=False):
    local, latest = revision(), remote_head(force)
    result = dict(currentVersion=CATALOG_VERSION, revision=local, latest=latest,
                  status='current', canApply=False, detailsUrl=f'{WEB}/commit/{latest}',
                  downloadUrl=f'{WEB}/archive/{latest}.zip')
    if local == latest:
        return result
    if local and (ROOT/'.git').is_dir():
        # 本地可能比公开主分支更靠前，或远端刚回退。不能把旧提交当作更新。
        try:
            git('merge-base','--is-ancestor',latest,local)
        except UpdateError:
            pass  # 常见情况是新提交尚未下载。
        else:
            return result
    if not local:
        # 部分打包工具不展开归档标记，此时退回到三段数字的版本比较。
        version = result['latestVersion'] = remote_version(latest)
        if tuple(map(int,version.split('.'))) <= tuple(map(int,CATALOG_VERSION.split('.'))):
            return result
    reason = blocked_reason() if local else '请下载新版并解压到新目录，保留原目录中的个人记录。'
    return dict(result,status='available',canApply=not reason,reason=reason)


def apply(expected):
    if not isinstance(expected,str) or not SHA.fullmatch(expected):
        raise UpdateError('请先检查并确认要更新的版本。')
    if not APPLY_LOCK.acquire(blocking=False):
        raise UpdateError('正在更新，请等待本次操作完成。')
    try:
        info = check(force=True)
        if info['status']!='available' or info['latest']!=expected:
            raise UpdateError('远端版本已变化，请重新检查后再确认。')
        if not info['canApply']:
            raise UpdateError(info['reason'])
        git('fetch','--no-tags','--no-recurse-submodules','origin','refs/heads/main',timeout=180)
        if git('rev-parse','FETCH_HEAD')!=expected or revision()!=info['revision'] or blocked_reason():
            raise UpdateError('仓库在下载期间发生变化，未合并。请重新检查。')
        # 不回退本地提交，不暂存个人改动，不覆盖被忽略的个人文件。
        try:
            git('merge','--ff-only','--no-autostash','--no-overwrite-ignore',expected,timeout=120)
        except UpdateError as exc:
            raise UpdateError('无法安全快进更新。请检查分支与本地文件，或将新版解压到其他目录。') from exc
        if revision()!=expected:
            raise UpdateError('未能确认更新结果，请检查本地仓库。')
        return dict(status='restart', revision=expected)
    finally:
        APPLY_LOCK.release()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='检查公开仓库更新，默认只读')
    parser.add_argument('--apply', metavar='SHA', help='仅在用户同意后，快进到已确认的完整提交号')
    args=parser.parse_args()
    sys.stdout.reconfigure(encoding='utf8')
    try:
        print(json.dumps(check() if args.apply is None else apply(args.apply),ensure_ascii=False))
    except UpdateError as error:
        print(json.dumps({'status':'error','error':str(error)},ensure_ascii=False))
        sys.exit(1)
