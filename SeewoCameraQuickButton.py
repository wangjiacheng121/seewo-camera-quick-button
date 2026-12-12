# -*- coding: utf-8 -*-
"""
希沃轻白板 · 视频展台快捷按键  (零第三方依赖版)
=================================================
仿照希沃白板5(EasiNote5)的展台按钮逻辑, 为希沃轻白板(EasiNote5C)书写界面
提供一个风格一致的"视频展台"悬浮快捷按键。

运行期只使用 Python 标准库 + ctypes/Win32, 不依赖 Pillow 或任何 pip 包。
按钮外观由 make_assets.py 预渲染成 btn_normal.bin / btn_press.bin 位图资源。

- 仅当"前台窗口属于 EasiNote5C.exe"时显示
- 单击: 展台已运行 -> 唤起(同白板5的 PostMessage 0x8002 方式);
        未运行 -> 以 "-from en5" 参数启动(同白板5)
- 长按 1.2 秒: 退出本程序
- 不注入、不修改任何希沃原程序文件, 回滚 = 删除本目录 + 删除自启动项

UI 样式取自轻白板实测: 药丸 #25313D, 按下 #3D4751, 图标白 #F6FEFF,
逻辑尺寸(1920x1080基准): 96x84, 圆角 20, 底边距 14,
位置 x=1280 (紧跟"插入文件"药丸之后, 间距 14)。
"""

import os
import time

DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(DIR, "log.txt")


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + msg + "\n")
    except Exception:
        pass


# 所有 import 与启动过程都包在 try 里, 避免 pythonw 静默崩溃不留痕迹
try:
    import ctypes
    import ctypes.wintypes as wt
    import struct
    import subprocess
    import threading
    import traceback
    import winreg
except Exception:
    log("FATAL import stdlib failed: " + __import__("traceback").format_exc())
    raise

# ---------------------------------------------------------------- 常量
APP_TITLE = "SeewoCameraQuickButton"
LOGICAL_W, LOGICAL_H = 1920.0, 1080.0          # 轻白板逻辑分辨率基准
BTN_X = 1280.0                                  # 逻辑 x(左上)
BOTTOM_GAP = 14.0                               # 逻辑底边距

ASSET_NORMAL = os.path.join(DIR, "btn_normal.bin")
ASSET_PRESS = os.path.join(DIR, "btn_press.bin")

EASI_NOTE_EXE = "EasiNote5C.exe"
EASI_CAMERA_EXE = "EasiCamera.exe"
CAMERA_REG_PATH = r"Software\Seewo\EasiCamera"  # 与白板5一致(32位视图)
CAMERA_WAKE_MSG = 0x8002                        # WM_APP+2, 白板5唤起展台消息
LONGPRESS_MS = 1200

# ---------------------------------------------------------------- Win32
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
WS_POPUP = 0x80000000
ULW_ALPHA = 2
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_DESTROY = 0x0002
WM_TIMER = 0x0113
WM_CLOSE = 0x0010
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
CS_HREDRAW, CS_VREDRAW = 2, 1

AC_SRC_OVER = 0
AC_SRC_ALPHA = 1

# 64 位安全的消息参数类型(wintypes 默认定义在 64 位下不可靠)
LRESULT = ctypes.c_longlong
WPARAM_T = ctypes.c_ulonglong
LPARAM_T = ctypes.c_longlong
user32.DefWindowProcW.argtypes = [wt.HWND, ctypes.c_uint, WPARAM_T, LPARAM_T]
user32.DefWindowProcW.restype = LRESULT


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte),
                ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte),
                ("AlphaFormat", ctypes.c_ubyte)]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", ctypes.c_uint),
                ("lpfnWndProc", ctypes.WINFUNCTYPE(LRESULT, wt.HWND,
                                                   ctypes.c_uint, WPARAM_T, LPARAM_T)),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE),
                ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE),
                ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR)]


def enable_dpi_awareness():
    try:
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return "PMv2"
    except Exception:
        pass
    try:
        if user32.SetProcessDpiAwareness(2) == 0:
            return "PMv1"
    except Exception:
        pass
    user32.SetProcessDPIAware()
    return "system"


# ---------------------------------------------------------------- 窗口查找
_ps_query_full_name = kernel32.QueryFullProcessImageNameW
_ps_query_full_name.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR,
                                ctypes.POINTER(ctypes.c_ulong)]


def _exe_name_of_pid(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        n = ctypes.c_ulong(512)
        if _ps_query_full_name(h, 0, buf, ctypes.byref(n)):
            return buf.value.replace("/", "\\").rsplit("\\", 1)[-1]
        return ""
    finally:
        kernel32.CloseHandle(h)


EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def get_window_rect_phys(hwnd):
    r = wt.RECT()
    if user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return r.left, r.top, r.right, r.bottom
    return None


def foreground_exe():
    fg = user32.GetForegroundWindow()
    if not fg:
        return "", None
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    return (_exe_name_of_pid(pid.value), fg) if pid.value else ("", fg)


def find_note_window(fg_hwnd):
    """在轻白板可见窗口里挑主书写窗口: 优先前台窗口, 否则取面积最大的。"""
    best = [None, -1]

    @EnumWindowsProc
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value or _exe_name_of_pid(pid.value).lower() != EASI_NOTE_EXE.lower():
            return True
        r = get_window_rect_phys(hwnd)
        if not r:
            return True
        w, h = r[2] - r[0], r[3] - r[1]
        if w < 400 or h < 300:
            return True
        area = w * h + (1 << 30 if hwnd == fg_hwnd else 0)
        if area > best[1]:
            best[1], best[0] = area, (hwnd, r)
        return True

    user32.EnumWindows(cb, 0)
    return best[0]


def find_windows_by_exe(exe_name):
    result = []

    @EnumWindowsProc
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value and _exe_name_of_pid(pid.value).lower() == exe_name.lower():
            result.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return result


# ---------------------------------------------------------------- 位图资源
def load_asset(path):
    """读预生成位图: (w, h, 预乘BGRA bytes)。"""
    with open(path, "rb") as f:
        head = f.read(8)
        w, h = struct.unpack("<II", head)
        data = f.read(w * h * 4)
    if len(data) != w * h * 4:
        raise ValueError("asset truncated: %s" % path)
    return w, h, data


def fallback_asset():
    """资源文件丢失时的兜底: 纯代码画一个圆角药丸(保证按键仍在、仍可点)。"""
    w, h, r = 192, 168, 40
    buf = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            cx, cy = min(x, w - 1 - x), min(y, h - 1 - y)
            inside = True
            if cx < r and cy < r:
                dx, dy = r - cx, r - cy
                inside = dx * dx + dy * dy <= r * r
            if inside:
                a = 242
                b, g, rr = 61, 49, 37
                o = (y * w + x) * 4
                buf[o] = (b * a) // 255
                buf[o + 1] = (g * a) // 255
                buf[o + 2] = (rr * a) // 255
                buf[o + 3] = a
    return w, h, bytes(buf)


def make_layered_bitmap(data, w, h):
    hdc_screen = user32.GetDC(None)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)

    class BMIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", ctypes.c_long),
                    ("biHeight", ctypes.c_long), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                    ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                    ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wt.DWORD),
                    ("biClrImportant", wt.DWORD)]

    bmi = BMIH(ctypes.sizeof(BMIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    ppv = ctypes.c_void_p()
    hbmp = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(bmi), 0,
                                  ctypes.byref(ppv), None, 0)
    ctypes.memmove(ppv, data, len(data))
    gdi32.SelectObject(hdc_mem, hbmp)
    user32.ReleaseDC(None, hdc_screen)
    return hdc_mem, hbmp


# ---------------------------------------------------------------- 展台启动
def get_camera_exe_path():
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, CAMERA_REG_PATH, 0,
                             winreg.KEY_READ | winreg.KEY_WOW64_32KEY)
        try:
            v, _ = winreg.QueryValueEx(key, "ExePath")
            return v
        finally:
            key.Close()
    except Exception as e:
        log("read ExePath failed: %r" % e)
        return None


def wake_or_start_camera():
    """白板5逻辑: 展台已运行则 PostMessage(0x8002,1,0) 唤起, 否则启动。"""
    try:
        wins = find_windows_by_exe(EASI_CAMERA_EXE)
        if wins:
            for hwnd in wins:
                pid = wt.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                user32.AllowSetForegroundWindow(pid.value)
                user32.PostMessageW(hwnd, CAMERA_WAKE_MSG, 1, 0)
            log("wake existing camera hwnd=%s" % wins[0])
            return True
        exe = get_camera_exe_path()
        if exe and os.path.exists(exe):
            subprocess.Popen([exe, "-from", "en5"], cwd=os.path.dirname(exe),
                             close_fds=True)
            log("start camera: %s" % exe)
            return True
        log("camera not found, ExePath=%r" % exe)
        return False
    except Exception:
        log("wake_or_start_camera error: " + traceback.format_exc())
        return False


# ---------------------------------------------------------------- 主程序
g_hwnd = None
g_asset_normal = None      # (w, h, data)
g_asset_press = None
g_pressed = False
g_visible = False
g_cur_w = g_cur_h = 0
g_longpress_fired = False
g_wndproc_ref = None


def apply_layered(hwnd, asset):
    """仅更新像素(位置/尺寸由 MoveWindow 负责)。"""
    global g_cur_w, g_cur_h
    w, h, data = asset
    hdc_mem, hbmp = make_layered_bitmap(data, w, h)
    pt_src = POINT(0, 0)
    size = SIZE(w, h)
    blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
    hdc_screen = user32.GetDC(None)
    ok = user32.UpdateLayeredWindow(hwnd, hdc_screen, None, ctypes.byref(size),
                                    hdc_mem, ctypes.byref(pt_src), 0,
                                    ctypes.byref(blend), ULW_ALPHA)
    user32.ReleaseDC(None, hdc_screen)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    g_cur_w, g_cur_h = w, h
    if not ok:
        log("UpdateLayeredWindow failed err=%d" % kernel32.GetLastError())
    return ok


def update_button_bitmap(hwnd):
    apply_layered(hwnd, g_asset_press if g_pressed else g_asset_normal)


def place_button():
    """根据前台进程与轻白板窗口计算按钮位置并显示/隐藏。"""
    global g_visible
    exe, fg_hwnd = foreground_exe()
    if exe.lower() != EASI_NOTE_EXE.lower():
        if g_visible:
            user32.ShowWindow(g_hwnd, SW_HIDE)
            g_visible = False
        return
    hit = find_note_window(fg_hwnd)
    if hit is None:
        if g_visible:
            user32.ShowWindow(g_hwnd, SW_HIDE)
            g_visible = False
        return

    _hwnd_note, (l, t, rt, b) = hit
    sx = (rt - l) / LOGICAL_W
    sy = (b - t) / LOGICAL_H
    w, h, _ = g_asset_normal
    x = int(l + BTN_X * sx)
    y = int(b - BOTTOM_GAP * sy - h)
    user32.MoveWindow(g_hwnd, x, y, w, h, False)
    if not g_visible:
        user32.ShowWindow(g_hwnd, SW_SHOWNOACTIVATE)
        update_button_bitmap(g_hwnd)
        g_visible = True


def wndproc(hwnd, msg, wparam, lparam):
    global g_pressed, g_longpress_fired
    try:
        if msg == WM_LBUTTONDOWN:
            g_pressed = True
            g_longpress_fired = False
            update_button_bitmap(hwnd)
            user32.SetTimer(hwnd, 2, LONGPRESS_MS, None)
            user32.SetCapture(hwnd)
            return 0
        if msg == WM_LBUTTONUP:
            was_pressed = g_pressed
            g_pressed = False
            user32.ReleaseCapture()
            user32.KillTimer(hwnd, 2)
            update_button_bitmap(hwnd)
            if was_pressed and not g_longpress_fired:
                threading.Thread(target=wake_or_start_camera, daemon=True).start()
            return 0
        if msg == WM_TIMER:
            if wparam == 1:
                try:
                    place_button()
                except Exception:
                    log("place_button error: " + traceback.format_exc())
                    user32.KillTimer(hwnd, 1)
            elif wparam == 2 and g_pressed:
                g_longpress_fired = True
                g_pressed = False
                user32.KillTimer(hwnd, 2)
                log("long-press -> exit")
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
    except Exception:
        log("wndproc error: " + traceback.format_exc())
        return 0


def main():
    global g_hwnd, g_wndproc_ref, g_asset_normal, g_asset_press
    mode = enable_dpi_awareness()
    log("start (no-pillow build), dpi=%s" % mode)

    try:
        g_asset_normal = load_asset(ASSET_NORMAL)
        g_asset_press = load_asset(ASSET_PRESS)
    except Exception:
        log("asset load failed, using fallback: " + traceback.format_exc())
        g_asset_normal = fallback_asset()
        g_asset_press = fallback_asset()

    inst = kernel32.GetModuleHandleW(None)
    wndproc_cb = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, ctypes.c_uint,
                                    WPARAM_T, LPARAM_T)(wndproc)
    g_wndproc_ref = wndproc_cb

    wc = WNDCLASSW()
    wc.style = CS_HREDRAW | CS_VREDRAW
    wc.lpfnWndProc = ctypes.cast(wndproc_cb, ctypes.WINFUNCTYPE(
        LRESULT, wt.HWND, ctypes.c_uint, WPARAM_T, LPARAM_T))
    wc.hInstance = inst
    wc.lpszClassName = APP_TITLE
    if not user32.RegisterClassW(ctypes.byref(wc)):
        log("RegisterClass failed (already running?) err=%d" % kernel32.GetLastError())
        return

    ex_style = WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
    g_hwnd = user32.CreateWindowExW(ex_style, APP_TITLE, APP_TITLE, WS_POPUP,
                                    0, 0, 10, 10, None, None, inst, None)
    if not g_hwnd:
        log("CreateWindow failed err=%d" % kernel32.GetLastError())
        return
    log("window created hwnd=%s" % g_hwnd)

    user32.SetTimer(g_hwnd, 1, 200, None)
    try:
        place_button()
        log("first place_button done, visible=%s" % g_visible)
    except Exception:
        log("place_button error: " + traceback.format_exc())

    msg = wt.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    log("exit")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FATAL: " + traceback.format_exc())
