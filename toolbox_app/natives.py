"""跨平台原生调用：macOS 窗口层级/前台应用、Windows 注册表与设置广播、子进程无控制台。

这里只跟操作系统打交道，不放业务逻辑；Qt 仅用于判断当前是否 cocoa 平台。
"""
import ctypes
import os
import platform
import subprocess

from PyQt5.QtCore import QPoint, QPointF, QRect
from PyQt5.QtWidgets import QApplication

# Windows 资源管理器“显示/隐藏”开关所在的注册表子键（HKCU 下）
WIN_ADVANCED_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"


def win_no_console():
    """Windows: keep console from flashing when spawning child processes."""
    if platform.system() == "Windows":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def _mac_objc_runtime():
    import ctypes
    import ctypes.util
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    return objc


def _mac_is_cocoa():
    return platform.system() == "Darwin" and QApplication.platformName() == "cocoa"


def _mac_cover_menu_bar(widget):
    """把原生 NSWindow 抬到菜单栏之上（屏幕保护程序用的 window level），
    并让它覆盖所有 Space。纯 Qt 无法盖住 macOS 系统菜单栏，必须走 AppKit。"""
    import ctypes
    import ctypes.util
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    objc.objc_msgSend.restype = ctypes.c_void_p
    objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

    def sel(name):
        return objc.sel_registerName(name.encode())

    view_ptr = int(widget.winId())
    window = objc.objc_msgSend(view_ptr, sel("window"))
    if not window:
        return False

    cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
    cg.CGShieldingWindowLevel.restype = ctypes.c_int
    level = cg.CGShieldingWindowLevel()

    objc.objc_msgSend.restype = ctypes.c_void_p
    objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_longlong]
    # NSWindowCollectionBehavior: CanJoinAllSpaces(1<<0) | Stationary(1<<2) | FullScreenAuxiliary(1<<7)
    behavior = (1 << 0) | (1 << 2) | (1 << 7)
    objc.objc_msgSend(window, sel("setCollectionBehavior:"), behavior)
    objc.objc_msgSend(window, sel("setLevel:"), level)

    objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    objc.objc_msgSend(window, sel("setHidesOnDeactivate:"), 0)
    return True


def mac_input_access():
    """返回 (能否合成键鼠, 能否录屏)。长截图靠合成滚轮驱动目标窗口，缺辅助功能权限就会「滚不动」。"""
    try:
        import ctypes
        import ctypes.util
        cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
        cg.CGPreflightPostEventAccess.restype = ctypes.c_bool
        cg.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
        return bool(cg.CGPreflightPostEventAccess()), bool(cg.CGPreflightScreenCaptureAccess())
    except (OSError, AttributeError):
        return False, False


def mac_request_post_event_access():
    """申请（并弹出系统授权面板）合成输入权限。"""
    try:
        import ctypes
        import ctypes.util
        cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
        cg.CGRequestPostEventAccess.restype = ctypes.c_bool
        return bool(cg.CGRequestPostEventAccess())
    except (OSError, AttributeError):
        return False


def _mac_activate_app():
    """把本应用切到前台（等价于点一下 Dock），覆盖层要用键盘时先激活自己。

    macOS 14 起后台应用激活会被系统压制，activateIgnoringOtherApps 仍然有效；
    探测 selector 再调用，避免旧系统上命中不存在的 selector 直接 abort。
    """
    if not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        nsapp = send(objc.objc_getClass(b"NSApplication"),
                     objc.sel_registerName(b"sharedApplication"))
        if not nsapp:
            return False
        send.restype = ctypes.c_bool
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        if not send(nsapp, objc.sel_registerName(b"respondsToSelector:"),
                    objc.sel_registerName(b"activateIgnoringOtherApps:")):
            return False
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        return bool(send(nsapp, objc.sel_registerName(b"activateIgnoringOtherApps:"), 1))
    except Exception:
        return False


def _mac_picker_nonactivating(widget):
    """把取色罩抬到菜单栏之上并覆盖所有 Space，但只 orderFront、不 makeKey、不 activate：
    被取色的应用保持原样停在最前，不会退到后台。键盘退出靠 HID 键态轮询。"""
    import ctypes
    import ctypes.util
    objc = _mac_objc_runtime()
    send = objc.objc_msgSend
    send.restype = ctypes.c_void_p
    send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    view = int(widget.winId())
    window = send(view, objc.sel_registerName(b"window"))
    if not window:
        return False
    cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
    cg.CGShieldingWindowLevel.restype = ctypes.c_int
    send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_longlong]
    send(window, objc.sel_registerName(b"setLevel:"), cg.CGShieldingWindowLevel())
    send(window, objc.sel_registerName(b"setCollectionBehavior:"),
         (1 << 0) | (1 << 2) | (1 << 7))
    send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    send(window, objc.sel_registerName(b"setHidesOnDeactivate:"), 0)
    # 关掉原生投影：否则首帧 loupe 的阴影会缓存成糊在初始位置的"影子"
    send(window, objc.sel_registerName(b"setHasShadow:"), 0)
    send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    send(window, objc.sel_registerName(b"orderFront:"), None)
    return True


def _mac_frontmost_pid():
    """提醒弹出时用户正在用的 app 的 PID；本进程或取不到时返回 None。"""
    if not _mac_is_cocoa():
        return None
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        workspace = send(objc.objc_getClass(b"NSWorkspace"),
                         objc.sel_registerName(b"sharedWorkspace"))
        app = send(workspace, objc.sel_registerName(b"frontmostApplication"))
        if not app:
            return None
        send.restype = ctypes.c_int
        pid = send(app, objc.sel_registerName(b"processIdentifier"))
    except Exception:
        return None
    return pid if pid > 0 and pid != os.getpid() else None


def _mac_reactivate(pid):
    """把前台交还给指定 PID 的 app：点掉提醒卡片不该顺手把工具箱吊起来。"""
    if not pid or pid <= 0 or not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        app = send(objc.objc_getClass(b"NSRunningApplication"),
                   objc.sel_registerName(b"runningApplicationWithProcessIdentifier:"), int(pid))
        if not app:
            return False

        # macOS 14 起 activateWithOptions: 换成 activate；探测后再调，
        # 命中不存在的 selector 是 doesNotRecognizeSelector，Python 抓不到直接 abort。
        send.restype = ctypes.c_bool
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        probe = objc.sel_registerName(b"respondsToSelector:")
        if send(app, probe, objc.sel_registerName(b"activate")):
            send.restype = ctypes.c_bool
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            return bool(send(app, objc.sel_registerName(b"activate")))
        if send(app, probe, objc.sel_registerName(b"activateWithOptions:")):
            send.restype = ctypes.c_bool
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
            # NSApplicationActivateIgnoringOtherApps
            return bool(send(app, objc.sel_registerName(b"activateWithOptions:"), 1 << 1))
    except Exception:
        return False
    return False


def _win_dword_get(name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_ADVANCED_SUBKEY) as key:
            return int(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return None


def _win_dword_set(name, value):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WIN_ADVANCED_SUBKEY) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(value))


def _win_broadcast_setting(message):
    """WM_SETTINGCHANGE so open Explorer windows and shells can reload."""
    try:
        import ctypes
        HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG = 0xFFFF, 0x1A, 0x0002
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST, WM_SETTINGCHANGE, 0, message, SMTO_ABORTIFHUNG, 5000, None)
    except Exception:
        pass


def _macos_default_read(domain, key):
    result = subprocess.run(["defaults", "read", domain, key], capture_output=True,
                            encoding="utf-8", errors="replace", **win_no_console())
    if result.returncode != 0:
        return None
    return (result.stdout or "").strip()


def _macos_default_write(domain, key, on):
    subprocess.run(["defaults", "write", domain, key, "-bool", "true" if on else "false"],
                   capture_output=True, **win_no_console())


def _macos_restart_finder():
    subprocess.run(["killall", "Finder"], capture_output=True, **win_no_console())


def visibility_read(row):
    """True/False for the current state, or None when the value was never written."""
    if platform.system() == "Windows":
        name, on, _off = row["win"]
        value = _win_dword_get(name)
        return None if value is None else value == on
    if platform.system() == "Darwin" and row["mac"]:
        raw = _macos_default_read(*row["mac"])
        if raw is None:
            return None
        return raw in ("1", "true", "YES")
    return None


def visibility_write(row, on):
    if platform.system() == "Windows":
        name, win_on, win_off = row["win"]
        _win_dword_set(name, win_on if on else win_off)
        _win_broadcast_setting("Probe")
        return "已写入注册表，资源管理器若没立刻变化，重开一个窗口即可。"
    if platform.system() == "Darwin" and row["mac"]:
        _macos_default_write(row["mac"][0], row["mac"][1], on)
        _macos_restart_finder()
        return "已写入 defaults，访达已重启。"
    raise RuntimeError("当前系统没有对应的开关。")


# ---- 截图用的窗口探测 ------------------------------------------------------
# 鼠标悬停时高亮光标下的顶层窗口、单击直接选中，省得每次都手划一次框。
# 坐标系统一为 Qt 的全局逻辑坐标：Windows 拿到的物理像素按各显示器缩放折算，
# macOS 的 CGWindowBounds 本身就是点坐标。

MIN_WINDOW_SIDE = 40          # 小于这个尺寸的多是工具条 / 输入法条这类噪声
# Windows 桌面本体与任务栏不属于「可以截的窗口」
_WIN_SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def window_rects():
    """当前屏幕上可见的顶层窗口 [(QRect 全局逻辑坐标, 标题)]，本进程自己的窗口已剔除。

    取不到时返回空列表：调用方按「没有窗口高亮」退化处理，不影响原有框选。
    """
    try:
        system = platform.system()
        if system == "Windows":
            return _win_window_rects()
        if system == "Darwin":
            return _mac_window_rects()
    except Exception:
        # 探测窗口只是增强项，任何原生调用失败都不该把截图流程带崩
        return []
    return []


def window_rects_in(desktop_geometry):
    """转成覆盖层内部坐标并裁到覆盖层范围内。"""
    result = []
    for rect, title in window_rects():
        local = rect.translated(-desktop_geometry.topLeft())
        local = local.intersected(QRect(0, 0, desktop_geometry.width(), desktop_geometry.height()))
        if local.width() > 0 and local.height() > 0:
            result.append((local, title))
    return result


def window_at(points, point):
    """在若干窗口矩形里挑出光标所在的那一个：取面积最小的（最靠上的子窗口）。"""
    hit = None
    for rect, _title in points:
        if not rect.contains(point):
            continue
        if hit is None or rect.width() * rect.height() < hit.width() * hit.height():
            hit = rect
    return QRect(hit) if hit is not None else QRect()


def _mac_window_rects():
    import ctypes
    import ctypes.util
    cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
    cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    void_p, c_long, c_uint32, c_double = (ctypes.c_void_p, ctypes.c_long,
                                          ctypes.c_uint32, ctypes.c_double)

    cf.CFStringCreateWithCString.restype = void_p
    cf.CFStringCreateWithCString.argtypes = [void_p, ctypes.c_char_p, c_uint32]
    cf.CFStringGetCString.restype = ctypes.c_bool
    cf.CFStringGetCString.argtypes = [void_p, ctypes.c_char_p, c_long, c_uint32]
    cf.CFArrayGetCount.restype = c_long
    cf.CFArrayGetCount.argtypes = [void_p]
    cf.CFArrayGetValueAtIndex.restype = void_p
    cf.CFArrayGetValueAtIndex.argtypes = [void_p, c_long]
    cf.CFDictionaryGetValue.restype = void_p
    cf.CFDictionaryGetValue.argtypes = [void_p, void_p]
    cf.CFNumberGetValue.restype = ctypes.c_bool
    cf.CFNumberGetValue.argtypes = [void_p, ctypes.c_int, void_p]
    cf.CFRelease.argtypes = [void_p]
    cg.CGWindowListCopyWindowInfo.restype = void_p
    cg.CGWindowListCopyWindowInfo.argtypes = [c_uint32, c_uint32]

    _utf8 = 0x08000100
    _kCFNumberDouble = 13

    def key(name):
        return cf.CFStringCreateWithCString(None, name.encode(), _utf8)

    keys = {name: key(name) for name in ("kCGWindowLayer", "kCGWindowBounds", "kCGWindowOwnerPID",
                                        "kCGWindowAlpha", "kCGWindowOwnerName",
                                        "X", "Y", "Width", "Height")}

    def number(container, name, default=0.0):
        ref = cf.CFDictionaryGetValue(container, keys[name])
        if not ref:
            return default
        out = c_double()
        if not cf.CFNumberGetValue(ref, _kCFNumberDouble, ctypes.byref(out)):
            return default
        return out.value

    def text(container, name):
        ref = cf.CFDictionaryGetValue(container, keys[name])
        if not ref:
            return ""
        buffer = ctypes.create_string_buffer(256)
        if not cf.CFStringGetCString(ref, buffer, len(buffer), _utf8):
            return ""
        return buffer.value.decode("utf-8", "replace")

    # kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements
    array = cg.CGWindowListCopyWindowInfo((1 << 0) | (1 << 4), 0)
    if not array:
        return []
    pid = os.getpid()
    result = []
    try:
        for index in range(cf.CFArrayGetCount(array)):
            info = cf.CFArrayGetValueAtIndex(array, index)
            if not info:
                continue
            if number(info, "kCGWindowLayer") != 0:       # 菜单栏 / Dock / 输入法浮层
                continue
            if int(number(info, "kCGWindowOwnerPID")) == pid:
                continue
            if number(info, "kCGWindowAlpha") <= 0:
                continue
            bounds = cf.CFDictionaryGetValue(info, keys["kCGWindowBounds"])
            if not bounds:
                continue
            rect = QRect(int(round(number(bounds, "X"))), int(round(number(bounds, "Y"))),
                         int(round(number(bounds, "Width"))), int(round(number(bounds, "Height"))))
            if rect.width() < MIN_WINDOW_SIDE or rect.height() < MIN_WINDOW_SIDE:
                continue
            result.append((rect, text(info, "kCGWindowOwnerName")))
    finally:
        cf.CFRelease(array)
        for ref in keys.values():
            if ref:
                cf.CFRelease(ref)
    return result


def _win_monitors():
    """[(物理坐标 QRect, 设备名)]，设备名与 QScreen.name() 一致（形如 \\\\.\\DISPLAY1）。"""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                    ("szDevice", wintypes.WCHAR * 32)]

    proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    monitors = []

    def callback(hmonitor, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcMonitor
            monitors.append((QRect(r.left, r.top, r.right - r.left, r.bottom - r.top),
                             str(info.szDevice)))
        return True

    user32.EnumDisplayMonitors(None, None, proc_type(callback), 0)
    return monitors


def _win_to_logical(rect, monitors):
    """物理像素窗口矩形 → Qt 逻辑坐标：按所在显示器各自的缩放折算。"""
    screens = list(QApplication.screens())
    by_name = {}
    for screen in screens:
        try:
            by_name[screen.name()] = screen
        except Exception:
            continue
    mapped = []
    for phys, name in monitors:
        screen = by_name.get(name)
        if screen is not None:
            mapped.append((phys, screen))
    if not mapped:
        mapped = [(monitors[0][0], screens[0])] if monitors and screens else []
    if not mapped:
        return rect

    center = QPoint(rect.center().x(), rect.center().y())
    chosen = None
    for phys, screen in mapped:
        if phys.contains(center):
            chosen = (phys, screen)
            break
    if chosen is None:
        # 找不到这台显示器对应的 QScreen（显示器名对不上）：宁可不标，也别给错坐标
        return None
    phys, screen = chosen
    dpr = screen.devicePixelRatio() or 1.0
    origin = screen.geometry().topLeft()
    top_left = QPointF(origin.x() + (rect.left() - phys.x()) / dpr,
                       origin.y() + (rect.top() - phys.y()) / dpr)
    return QRect(int(round(top_left.x())), int(round(top_left.y())),
                 int(round(rect.width() / dpr)), int(round(rect.height() / dpr)))


def _win_window_rects():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND,
                                                 ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.EnumWindows.argtypes = [ctypes.c_void_p, wintypes.LPARAM]
    dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                             ctypes.c_void_p, wintypes.DWORD]
    dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

    monitors = _win_monitors()
    pid = os.getpid()
    result = []
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def title_of(hwnd):
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value

    def class_of(hwnd):
        buffer = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buffer, 256)
        return buffer.value

    def callback(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            ex_style = user32.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF
            if ex_style & 0x00000080:                     # WS_EX_TOOLWINDOW
                return True
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid:
                return True
            if class_of(hwnd) in _WIN_SKIP_CLASSES:
                return True
            cloaked = ctypes.c_int(0)
            if dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked),
                                            ctypes.sizeof(cloaked)) == 0 and cloaked.value:
                return True                            # UWP 影子窗口
            rect = wintypes.RECT()
            ok = dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) == 0
            if not ok and not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return True
            if rect.right - rect.left < MIN_WINDOW_SIDE or rect.bottom - rect.top < MIN_WINDOW_SIDE:
                return True
            physical = QRect(int(rect.left), int(rect.top),
                             int(rect.right - rect.left), int(rect.bottom - rect.top))
            logical = _win_to_logical(physical, monitors)
            if logical is not None:
                result.append((logical, title_of(hwnd)))
        except Exception:
            pass
        return True

    user32.EnumWindows(ctypes.cast(enum_proc(callback), ctypes.c_void_p), 0)
    return result


def window_show_without_activating(widget, keep_back=False):
    """显示一个已隐藏的窗口，但不把本应用顶到前台。

    Qt 的 show() 在 Windows 上会顺手把窗口抬到 z 序最前；截图收尾时若用户正在别的
    应用里干活，主窗口就会「弹出来」。keep_back=True 时额外把它压到其它窗口之后。
    """
    system = platform.system()
    if system == "Windows":
        import ctypes
        from ctypes import wintypes
        try:
            user32 = ctypes.windll.user32
            user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                             ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                             wintypes.UINT]
            hwnd = wintypes.HWND(int(widget.winId()))
            user32.ShowWindow(hwnd, 4)                 # SW_SHOWNOACTIVATE
            if keep_back:
                # HWND_BOTTOM + 不移动/不改尺寸/不激活：留在最底下，不挡别人的窗口
                user32.SetWindowPos(hwnd, wintypes.HWND(1), 0, 0, 0, 0,
                                    0x0001 | 0x0002 | 0x0010)
        except Exception:
            pass
        return
    if system == "Darwin" and keep_back:
        try:
            objc = _mac_objc_runtime()
            import ctypes
            send = objc.objc_msgSend
            send.restype = ctypes.c_void_p
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            view = ctypes.c_void_p(int(widget.winId()))
            window = send(view, objc.sel_registerName(b"window"))
            if window:
                send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
                send(window, objc.sel_registerName(b"orderBack:"), None)
        except Exception:
            pass


def clipboard_sequence():
    """剪贴板「变更序号」：系统剪贴板被任何程序改写时都会变。

    macOS 拿到的是 NSPasteboard 的 changeCount，Windows 拿的是
    GetClipboardSequenceNumber。Qt 在 macOS 上不会为「别的程序复制」发
    dataChanged，所以剪贴板历史必须自己按这个序号轮询，成本只有一次系统调用。
    """
    import platform
    try:
        if platform.system() == "Darwin":
            import ctypes
            import ctypes.util
            objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
            ctypes.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")
            objc.sel_registerName.restype = ctypes.c_void_p
            objc.sel_registerName.argtypes = [ctypes.c_char_p]
            objc.objc_getClass.restype = ctypes.c_void_p
            objc.objc_getClass.argtypes = [ctypes.c_char_p]
            send = objc.objc_msgSend
            send.restype = ctypes.c_void_p
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            pasteboard = send(objc.objc_getClass(b"NSPasteboard"),
                              objc.sel_registerName(b"generalPasteboard"))
            counter = objc.objc_msgSend
            counter.restype = ctypes.c_long
            counter.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            return int(counter(pasteboard, objc.sel_registerName(b"changeCount")))
        if platform.system() == "Windows":
            import ctypes
            return int(ctypes.windll.user32.GetClipboardSequenceNumber())
    except Exception:
        return None
    return None


def simulate_paste():
    """把剪贴板内容粘贴到当前前台应用（macOS 发 ⌘V，Windows 发 Ctrl+V）。

    需要「合成键鼠 / 辅助功能」权限；没权限时什么都不会发生，返回 False，
    调用方据此提示用户手动按一遍快捷键。
    """
    import platform
    try:
        if platform.system() == "Darwin":
            import ctypes
            import ctypes.util
            cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
            cg.CGPreflightPostEventAccess.restype = ctypes.c_bool
            if not cg.CGPreflightPostEventAccess():
                return False
            cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
            cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
            cg.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_ulonglong]
            cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
            for down in (True, False):
                event = cg.CGEventCreateKeyboardEvent(None, 9, down)   # kVK_ANSI_V = 9
                if not event:
                    return False
                cg.CGEventSetFlags(event, 0x100000)                   # kCGEventFlagMaskCommand
                cg.CGEventPost(0, event)                              # kCGHIDEventTap
            return True
        if platform.system() == "Windows":
            import ctypes
            user32 = ctypes.windll.user32
            user32.keybd_event(0x11, 0, 0, 0)        # Ctrl down
            user32.keybd_event(0x56, 0, 0, 0)        # V down
            user32.keybd_event(0x56, 0, 2, 0)        # V up
            user32.keybd_event(0x11, 0, 2, 0)        # Ctrl up
            return True
    except Exception:
        return False
    return False


def _win_user32():
    """配置好签名的 user32：HWND 是 64 位指针，不设 restype 会被截断成 32 位。"""
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    user32.GetForegroundWindow.argtypes = []
    user32.SetForegroundWindow.restype = ctypes.c_bool
    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.BringWindowToTop.restype = ctypes.c_bool
    user32.BringWindowToTop.argtypes = [ctypes.c_void_p]
    user32.ShowWindow.restype = ctypes.c_bool
    user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
    user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.AttachThreadInput.restype = ctypes.c_bool
    user32.AttachThreadInput.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_bool]
    user32.IsWindow.restype = ctypes.c_bool
    user32.IsWindow.argtypes = [ctypes.c_void_p]
    user32.IsIconic.restype = ctypes.c_bool
    user32.IsIconic.argtypes = [ctypes.c_void_p]
    return user32


def foreground_window():
    """Windows：当前前台窗口句柄；弹框后要把焦点还回去。"""
    if platform.system() != "Windows":
        return None
    try:
        return int(_win_user32().GetForegroundWindow() or 0) or None
    except Exception:
        return None


def activate_window(hwnd):
    """Windows：把指定窗口拉回前台，返回是否真的抢到了前台。

    单独调 SetForegroundWindow 在后台进程里经常被系统拦掉（返回 True 但窗口没
    到前台），必须 AttachThreadInput 挂到当前前台线程上再设置，最后校验一次。
    """
    if not hwnd:
        return False
    try:
        user32 = _win_user32()
        kernel32 = ctypes.windll.kernel32
        hwnd = int(hwnd)
        if not user32.IsWindow(hwnd):
            return False
        # 只有最小化的窗口才 SW_RESTORE：对已最大化的窗口调它会被「还原」成普通大小，
        # 用户看到的就是目标窗口突然缩小了
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)      # SW_RESTORE
        else:
            user32.ShowWindow(hwnd, 5)      # SW_SHOW：不改变最大化 / 正常状态
        user32.BringWindowToTop(hwnd)
        if int(user32.GetForegroundWindow() or 0) == hwnd:
            return True
        foreground = user32.GetForegroundWindow()
        target_thread = user32.GetWindowThreadProcessId(foreground, None)
        current_thread = kernel32.GetCurrentThreadId()
        attached = False
        if target_thread and target_thread != current_thread:
            attached = bool(user32.AttachThreadInput(current_thread, target_thread, True))
        user32.SetForegroundWindow(hwnd)
        if attached:
            user32.AttachThreadInput(current_thread, target_thread, False)
        if int(user32.GetForegroundWindow() or 0) == hwnd:
            return True
        # 仍然没到前台：先按一下 ALT 解除系统的前台锁定，再试一次
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.SetForegroundWindow(hwnd)
        return int(user32.GetForegroundWindow() or 0) == hwnd
    except Exception:
        return False


def mac_make_key_window(widget):
    """macOS：把 widget 对应的 NSWindow 强行设成 key window。

    后台应用弹窗（Qt.Tool / Qt.Popup）经常只画出来却拿不到键盘：Qt 的
    activateWindow() 在 macOS 14 上会被系统压制，这里直接走 NSWindow API。
    """
    if not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        view = ctypes.c_void_p(int(widget.winId()))
        if not view:
            return False
        window = send(view, objc.sel_registerName(b"window"))
        if not window:
            return False
        nsapp = send(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
        if nsapp:
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
            send(nsapp, objc.sel_registerName(b"activateIgnoringOtherApps:"), 1)
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        send(window, objc.sel_registerName(b"makeKeyAndOrderFront:"))
        return True
    except Exception:
        return False


def mac_float_window(widget, level=101):
    """macOS：把窗口抬到浮层（默认 101 = kCGPopUpMenuWindowLevel）且不随后台隐藏。

    面板不能激活应用否则会整片切前台，只抬层级 + 允许出现在任何 Space。
    """
    if not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        view = ctypes.c_void_p(int(widget.winId()))
        if not view:
            return False
        window = send(view, objc.sel_registerName(b"window"))
        if not window:
            return False
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_longlong]
        # CanJoinAllSpaces(1) | Stationary(2) | FullScreenAuxiliary(128)
        send(window, objc.sel_registerName(b"setCollectionBehavior:"), 1 | 4 | 128)
        send(window, objc.sel_registerName(b"setLevel:"), int(level))
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        send(window, objc.sel_registerName(b"setHidesOnDeactivate:"), 0)
        return True
    except Exception:
        return False


def mac_mouse_button_down():
    """macOS：鼠标左键当前是否按下（NSEvent.pressedMouseButtons，不依赖焦点）。"""
    if not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_ulong
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        pressed = send(objc.objc_getClass(b"NSEvent"), objc.sel_registerName(b"pressedMouseButtons"))
        return bool(int(pressed) & 1)
    except Exception:
        return False


def mac_app_policy(accessory):
    """macOS：切应用的激活策略。

    accessory=True 时应用变成「附件型」：没有 Dock 图标、也不改菜单栏，但可以
    激活并拿到键盘焦点——正好用来让弹出面板能收方向键，又不把主窗口拉到前台。
    accessory=False 恢复常规定律。返回是否成功。
    """
    if not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        nsapp = send(objc.objc_getClass(b"NSApplication"),
                     objc.sel_registerName(b"sharedApplication"))
        if not nsapp:
            return False
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long]
        send.restype = ctypes.c_bool
        send(nsapp, objc.sel_registerName(b"setActivationPolicy:"), 1 if accessory else 0)
        return True
    except Exception:
        return False


def mac_activate_app(ignore_other=True):
    """macOS：把本应用激活到最前（配合 accessory 策略时不显示任何窗口）。"""
    if not _mac_is_cocoa():
        return False
    import ctypes
    try:
        objc = _mac_objc_runtime()
        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        nsapp = send(objc.objc_getClass(b"NSApplication"),
                     objc.sel_registerName(b"sharedApplication"))
        if not nsapp:
            return False
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool]
        send(nsapp, objc.sel_registerName(b"activateIgnoringOtherApps:"), bool(ignore_other))
        return True
    except Exception:
        return False
