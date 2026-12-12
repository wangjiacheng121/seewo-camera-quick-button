@echo off
chcp 65001 >nul
title 希沃展台快捷按键 - 一键安装
echo ============================================
echo  希沃轻白板 · 视频展台快捷按键 - 一键安装
echo ============================================
echo.
echo 本脚本会：探测 Python -^> 写入开机自启动 -^> 立即运行按键
echo.

rem 优先用 py 启动器，其次 PATH 里的 python
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 "%~dp0install.py"
    goto :done
)
where python >nul 2>&1
if %errorlevel%==0 (
    python "%~dp0install.py"
    goto :done
)

echo [失败] 未找到 Python。请先安装 Python 3 并勾选 "Add Python to PATH"。
echo        下载地址: https://www.python.org/downloads/

:done
echo.
pause
