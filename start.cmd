@echo off
chcp 65001 >nul
rem 仅临时启动一次按键（不写自启动）。要开机自启请运行 install.cmd
where py >nul 2>&1
if %errorlevel%==0 (
    for /f "delims=" %%i in ('py -3 -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set "PYW=%%i"
) else (
    for /f "delims=" %%i in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%i"
)
if defined PYW (
    start "" "%PYW%" -S "%~dp0SeewoCameraQuickButton.py"
) else (
    echo [失败] 未找到 pythonw.exe，请先运行 install.cmd 或安装 Python 3。
    pause
)
