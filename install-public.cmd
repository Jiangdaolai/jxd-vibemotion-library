@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title 江小道动效素材库（公开版）
set "repo=https://github.com/Jiangdaolai/jxd-vibemotion-library.git"
set "oldrepo=https://github.com/Jiangdaolai/jiangxiaodao-motion-library.git"
set "dest=%LOCALAPPDATA%\JiangXiaoDao\jiangxiaodao-motion-library"
if exist "%~dp0data\blobs.json" if exist "%~dp0desktop.py" if exist "%~dp0bootstrap.py" if exist "%~dp0启动素材库.cmd" (
  set "dest=%~dp0."
  goto shortcut
)
where git.exe >nul 2>&1
if errorlevel 1 (
  echo 请先安装 Git（版本管理工具），或下载整个仓库的压缩包，解压后双击启动素材库.cmd。
  goto failure
)
if exist "%dest%\.git" (
  git.exe -C "%dest%" config --local --fixed-value --get remote.origin.url "%repo%" >nul
  if errorlevel 1 (
    git.exe -C "%dest%" config --local --fixed-value --get remote.origin.url "%oldrepo%" >nul
    if errorlevel 1 (
      echo 目标位置已有其他项目，未覆盖任何文件。
      goto failure
    )
    git.exe -C "%dest%" remote set-url origin "%repo%"
    if errorlevel 1 goto failure
  )
  git.exe -C "%dest%" pull --ff-only origin main
  if errorlevel 1 goto failure
) else (
  echo 正在下载江小道动效素材库（公开版），请等待下载完成。
  git.exe -c core.longpaths=true clone --depth 1 --single-branch --branch main "%repo%" "%dest%"
  if errorlevel 1 goto failure
)
:shortcut
pushd "%dest%" || goto failure
if not exist "data\blobs.json" (
  popd
  goto failure
)
call ".\启动素材库.cmd" --shortcut-only
if errorlevel 1 (
  popd
  goto failure
)
popd
echo 完成。双击桌面上的“江小道动效素材库（公开版）”即可启动。
pause
exit /b 0
:failure
echo 安装失败。请检查网络、仓库访问权限和运行环境，再重新运行本文件。
pause
exit /b 1
