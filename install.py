# -*- coding: utf-8 -*-
"""
希沃轻白板 · 视频展台快捷按键 —— 一键安装 / 自启动部署（仅标准库）

功能（python install.py）：
  1. 探测可用的 pythonw.exe（优先用当前解释器对应的 pythonw，其次 PATH、py 启动器）
  2. 写入 HKCU Run 自启动项，开机自动运行本按键
  3. 立即启动一次按键程序

用法：
  python install.py          # 安装（部署自启动 + 立即启动）
  python install.py --status # 查看当前自启动项与运行状态
  python install.py --remove # 移除自启动项并结束进程（等价 uninstall）

说明：本程序不修改任何希沃原文件，只是独立悬浮窗；卸载后希沃软件保持原样。
运行期主程序零第三方依赖（用 -S 禁用 site-packages）。
"""
import os
import subprocess
import sys
import winreg

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "SeewoCameraQuickButton.py")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "SeewoCameraQuickButton"


def find_pythonw():
    """探测一个可用的 pythonw.exe 绝对路径。"""
    candidates = []

    # 1) 当前解释器同目录下的 pythonw.exe（最稳）
    cur = sys.executable
    if cur:
        candidates.append(os.path.join(os.path.dirname(cur), "pythonw.exe"))

    # 2) py 启动器查询 3.x 的解释器目录
    try:
        out = subprocess.check_output(
            ["py", "-3", "-c", "import sys;print(sys.executable)"],
            stderr=subprocess.DEVNULL, text=True, timeout=10,
        ).strip()
        if out:
            candidates.append(os.path.join(os.path.dirname(out), "pythonw.exe"))
    except Exception:
        pass

    # 3) PATH 里找 pythonw.exe
    for p in os.environ.get("PATH", "").split(os.pathsep):
        if p:
            candidates.append(os.path.join(p.strip('"'), "pythonw.exe"))

    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def run_command(pythonw):
    """HKCU Run 里保存的启动命令。路径带空格时用引号包裹。"""
    return '"{}" -S "{}"'.format(pythonw, MAIN)


def get_run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            v, _ = winreg.QueryValueEx(k, RUN_NAME)
            return v
    except FileNotFoundError:
        return None
    except OSError:
        return None


def set_run_value(cmd):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)


def delete_run_value():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, RUN_NAME)
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def _ps_query(stop=False):
    """用 PowerShell CIM 查询/结束本按键进程（不依赖已弃用的 wmic）。"""
    action = " | Stop-Process -Force" if stop else " | Select-Object -ExpandProperty ProcessId"
    ps = (
        "Get-CimInstance Win32_Process -Filter \"name='pythonw.exe'\" "
        "| Where-Object { $_.CommandLine -like '*SeewoCameraQuickButton*' }"
        + action
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            stderr=subprocess.DEVNULL, text=True, timeout=15,
        )
        return out.strip()
    except Exception:
        return ""


def is_running():
    try:
        return bool(_ps_query())
    except Exception:
        return None


def stop_process():
    _ps_query(stop=True)


def do_install():
    if not os.path.isfile(MAIN):
        print("[失败] 找不到主程序:", MAIN)
        return 1
    pythonw = find_pythonw()
    if not pythonw:
        print("[失败] 未找到 pythonw.exe。请先安装 Python 3，或手动把 pythonw.exe 加入 PATH。")
        return 1
    cmd = run_command(pythonw)
    set_run_value(cmd)
    print("[完成] 已写入自启动项 HKCU\\...\\Run\\{}".format(RUN_NAME))
    print("        命令:", cmd)
    # 立即启动一次
    try:
        subprocess.Popen([pythonw, "-S", MAIN],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         cwd=HERE, close_fds=True)
        print("[完成] 已启动按键程序（仅当轻白板处于前台时显示）")
    except Exception as e:
        print("[警告] 立即启动失败，但自启动项已写好，下次开机会运行:", e)
    print("\n提示：若打开轻白板后没看到按钮，请确认轻白板处于前台（最小化时会隐藏）。")
    return 0


def do_status():
    v = get_run_value()
    print("自启动项:", v if v else "（未设置）")
    r = is_running()
    print("按键进程:", "运行中" if r else ("未运行" if r is False else "未知（wmic 不可用）"))
    return 0


def do_remove():
    stop_process()
    ok = delete_run_value()
    print("[完成] 已结束按键进程并移除自启动项" if ok else "[完成] 自启动项本就不存在")
    print("如需彻底删除，直接删除本目录即可；希沃原软件从未被修改。")
    return 0


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--status":
        sys.exit(do_status())
    elif arg == "--remove":
        sys.exit(do_remove())
    elif arg == "":
        sys.exit(do_install())
    else:
        print(__doc__)
        sys.exit(1)
