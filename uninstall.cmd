@echo off
chcp 65001 >nul
title 希沃展台快捷按键 - 卸载
echo ============================================
echo  希沃轻白板 · 视频展台快捷按键 - 卸载
echo ============================================
echo.
echo 本脚本会：结束按键进程 -^> 删除开机自启动项
echo 希沃原软件从未被修改，无需其他回滚步骤。
echo.

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 "%~dp0install.py" --remove
    goto :done
)
where python >nul 2>&1
if %errorlevel%==0 (
    python "%~dp0install.py" --remove
    goto :done
)
echo [失败] 未找到 Python，请手动删除 HKCU\Software\Microsoft\Windows\CurrentVersion\Run 下的 SeewoCameraQuickButton 项。

:done
echo.
echo 如需彻底删除，直接删除本目录即可。
pause
