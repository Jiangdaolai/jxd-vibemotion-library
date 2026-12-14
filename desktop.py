"""给当前用户建立一个指向本版启动器的桌面入口。"""
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TITLE = "江小道动效素材库（公开版）"
ICON = ROOT / 'branding' / '江小道动效素材库.ico'


def windows_link():
    # 用系统桌面路径，支持桌面重定向。路径用环境变量传递，不拼到命令里。
    script = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
if (!$desktop -or !(Test-Path -LiteralPath $desktop -PathType Container)) {throw 'Desktop unavailable'}
$name = $env:JXD_NAME
$link = Join-Path $desktop ($name + '.lnk')
$shell = New-Object -ComObject WScript.Shell
$entry = $shell.CreateShortcut($link)
if (Test-Path -LiteralPath $link) {
    if ($entry.Description -ne $name -and $entry.TargetPath -ne $env:JXD_TARGET) {
        throw 'An unrelated desktop shortcut already uses this name.'
    }
    if ($entry.TargetPath -eq $env:JXD_TARGET -and $entry.WorkingDirectory -eq $env:JXD_ROOT -and
        $entry.Arguments -eq '' -and $entry.IconLocation -eq ($env:JXD_ICON + ',0')) {
        Write-Output $link
        exit 0
    }
}
$entry.TargetPath = $env:JXD_TARGET
$entry.WorkingDirectory = $env:JXD_ROOT
$entry.Arguments = ''
$entry.Description = $name
$entry.IconLocation = $env:JXD_ICON + ',0'
$entry.Save()
$check = $shell.CreateShortcut($link)
if ($check.TargetPath -ne $env:JXD_TARGET -or !(Test-Path -LiteralPath $link)) {throw 'Shortcut verification failed'}
Write-Output $link
"""
    result = subprocess.run(
        ['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', script],
        env=dict(os.environ, JXD_ROOT=str(ROOT), JXD_NAME=TITLE, JXD_ICON=str(ICON),
                 JXD_TARGET=str(ROOT / '启动素材库.cmd')),
        stdout=subprocess.PIPE, encoding="utf-8", check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return Path(result.stdout.strip())


def unix_link():
    desktop = Path.home() / 'Desktop'
    if sys.platform != 'darwin' and shutil.which('xdg-user-dir'):
        value = subprocess.check_output(['xdg-user-dir', 'DESKTOP'], text=True).strip()
        if value:
            desktop = Path(value)
    if not desktop.is_dir() or desktop == Path.home():
        return None
    if sys.platform == 'darwin':
        path = desktop / (TITLE + '.command')
        content = '#!/bin/sh\n# JXD launcher\ncd ' + shlex.quote(str(ROOT)) + ' || exit 1\nexec python3 -X utf8 bootstrap.py\n'
    else:
        path = desktop / (TITLE + '.desktop')
        launch = str(ROOT / 'bootstrap.py').replace('%', '%%')
        for ch in ('\\', '"', '$', chr(96)):
            launch = launch.replace(ch, '\\' + ch)
        content = ('[Desktop Entry]\n# JXD launcher\nType=Application\nName=' + TITLE
                   + '\nExec=python3 -X utf8 "' + launch.replace('\\', '\\\\') + '"'
                   + '\nIcon=' + str(ROOT / 'web' / 'jiang-xiaodao-avatar.jpg') + '\nTerminal=true\n')
    if path.is_symlink() or (path.exists() and '# JXD launcher\n' not in path.read_text('utf8')):
        raise FileExistsError(path)
    if not path.exists() or path.read_text('utf8') != content:
        path.write_text(content, encoding='utf8')
        path.chmod(0o755)
    return path


def create():
    path = windows_link() if os.name == 'nt' else unix_link()
    if path:
        print('桌面入口已就绪', path)
    return path


if __name__ == '__main__':
    if not create():
        sys.exit('未检测到可用的桌面，请直接运行启动器。')
