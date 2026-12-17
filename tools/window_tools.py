"""
Window and Application Management for Jarvis Butler.
Enables switching windows, minimizing, and closing applications safely.
"""
import ctypes
from ctypes import wintypes
import logging
import psutil

logger = logging.getLogger("AI_Assistant")

user32 = ctypes.windll.user32

WM_CLOSE = 0x0010
SW_RESTORE = 9
SW_SHOW = 5

IGNORED_PROCESSES = {
    "nahimic3.exe", "nahimic.exe", "applicationframehost.exe", "textinputhost.exe",
    "systemsettings.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe",
    "lockapp.exe", "runtimebroker.exe", "ctfmon.exe"
}

IGNORED_TITLES = {
    "default ime", "msctfime ui", "program manager", "windows input experience",
    "nahimic", "cortana", "settings", "microsoft text input application"
}


def list_open_windows() -> dict:
    """Liệt kê danh sách các cửa sổ ứng dụng đang mở hiển thị trên màn hình."""
    windows = []

    def enum_proc(hwnd, lParam):
        if user32.IsWindowVisible(hwnd):
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if (rect.right - rect.left) <= 50 or (rect.bottom - rect.top) <= 50:
                return True

            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buff, length + 1)
                title = buff.value.strip()
                t_lower = title.lower()
                # Bỏ qua các cửa sổ hệ thống ngầm không có tiêu đề hữu ích
                if title and t_lower not in IGNORED_TITLES:
                    pid = wintypes.DWORD()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    pname = ""
                    try:
                        pname = psutil.Process(pid.value).name()
                    except Exception:
                        pass
                    if pname.lower() not in IGNORED_PROCESSES:
                        windows.append({"hwnd": hwnd, "title": title, "process": pname, "pid": pid.value})
        return True

    ENUM_WINDOWS_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(ENUM_WINDOWS_PROC(enum_proc), 0)

    return {
        "success": True,
        "count": len(windows),
        "windows": windows[:20]  # Giới hạn 20 cửa sổ gần nhất
    }


def focus_window(title_or_app: str) -> dict:
    """Tìm và đưa cửa sổ ứng dụng lên trước màn hình (Focus/Switch)."""
    if not title_or_app or not title_or_app.strip():
        return {"success": False, "error": "Thiếu tên cửa sổ hoặc ứng dụng cần chuyển tới."}

    query = title_or_app.strip().lower()
    target_hwnd = None
    target_title = None

    def enum_proc(hwnd, lParam):
        nonlocal target_hwnd, target_title
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buff, length + 1)
                title = buff.value
                t_lower = title.lower()

                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                pname = ""
                try:
                    pname = psutil.Process(pid.value).name().lower()
                except Exception:
                    pass

                if query in t_lower or query in pname:
                    target_hwnd = hwnd
                    target_title = title
                    return False  # Dừng tìm kiếm
        return True

    ENUM_WINDOWS_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(ENUM_WINDOWS_PROC(enum_proc), 0)

    if not target_hwnd:
        return {"success": False, "error": f"Không tìm thấy cửa sổ nào khớp với '{title_or_app}'."}

    try:
        user32.ShowWindow(target_hwnd, SW_RESTORE)
        if hasattr(user32, "SwitchToThisWindow"):
            user32.SwitchToThisWindow(target_hwnd, True)
        user32.SetForegroundWindow(target_hwnd)
        logger.info("focus_window title=%s", target_title)
        return {
            "success": True,
            "title": target_title,
            "message": f"Đã chuyển sang cửa sổ '{target_title}'."
        }
    except Exception as exc:
        return {"success": False, "error": f"Không thể kích hoạt cửa sổ: {exc}"}


def minimize_all_windows() -> dict:
    """Thu nhỏ tất cả các cửa sổ để hiển thị màn hình nền Desktop (Win+D)."""
    try:
        import comtypes.client
        shell = comtypes.client.CreateObject("Shell.Application")
        shell.MinimizeAll()
        logger.info("minimize_all_windows executed")
        return {"success": True, "message": "Đã thu nhỏ toàn bộ cửa sổ để hiện màn hình Desktop."}
    except Exception as exc:
        # Fallback qua hotkey Win+D
        try:
            VK_LWIN = 0x5B
            user32.keybd_event(VK_LWIN, 0, 0, 0)
            user32.keybd_event(ord('D'), 0, 0, 0)
            user32.keybd_event(ord('D'), 0, 2, 0)
            user32.keybd_event(VK_LWIN, 0, 2, 0)
            return {"success": True, "message": "Đã thu nhỏ toàn bộ cửa sổ ra màn hình Desktop."}
        except Exception as fallback_exc:
            return {"success": False, "error": f"Lỗi thu nhỏ cửa sổ: {fallback_exc}"}


def close_application(app_name: str) -> dict:
    """
    Đóng ứng dụng theo tên (ví dụ: 'notepad', 'chrome', 'calc', 'excel').
    Quyền: CONFIRM (cần người dùng phê duyệt trước khi đóng).
    """
    if not app_name or not app_name.strip():
        return {"success": False, "error": "Thiếu tên ứng dụng cần đóng."}

    query = app_name.strip().lower()
    closed_count = 0
    closed_names = set()

    # 1. Thử gửi WM_CLOSE nhẹ nhàng đến các cửa sổ có process name hoặc title khớp
    def enum_proc(hwnd, lParam):
        nonlocal closed_count
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            try:
                proc = psutil.Process(pid.value)
                pname = proc.name().lower()
                if query in pname or query in proc.name().replace(".exe", "").lower():
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    closed_count += 1
                    closed_names.add(proc.name())
            except Exception:
                pass
        return True

    ENUM_WINDOWS_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(ENUM_WINDOWS_PROC(enum_proc), 0)

    # 2. Nếu không tìm thấy cửa sổ visible, tìm qua process và terminate
    if closed_count == 0:
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                pname = proc.info['name'].lower()
                if query == pname or query == pname.replace(".exe", "") or (query in pname and len(query) >= 4):
                    # Không tắt các tiến trình hệ thống trọng yếu
                    if pname in ("system", "svchost.exe", "explorer.exe", "csrss.exe", "lsass.exe"):
                        continue
                    proc.terminate()
                    closed_count += 1
                    closed_names.add(proc.info['name'])
            except Exception:
                pass

    if closed_count > 0:
        names_str = ", ".join(closed_names)
        logger.info("close_application closed=%s count=%d", names_str, closed_count)
        return {
            "success": True,
            "closed": names_str,
            "count": closed_count,
            "message": f"Đã đóng ứng dụng: {names_str}."
        }
    return {
        "success": False,
        "error": f"Không tìm thấy ứng dụng nào đang chạy có tên khớp với '{app_name}'."
    }
