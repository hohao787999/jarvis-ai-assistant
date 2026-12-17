"""Run with the virtual environment's pythonw.exe or as a packaged desktop executable."""
import argparse
import ctypes
import multiprocessing
from pathlib import Path
import sys

# Ensure UTF-8 streams on Windows to prevent UnicodeEncodeError with non-ASCII text
for _stream_name in ('stdin', 'stdout', 'stderr'):
    _stream = getattr(sys, _stream_name, None)
    if _stream is not None and hasattr(_stream, 'reconfigure'):
        try:
            _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


def ensure_background_services():
    """Tự động kích hoạt các dịch vụ phím tắt ngầm F9 (Reader) và F10 (Translator) nếu chưa chạy."""
    try:
        import subprocess
        root = Path(__file__).resolve().parent
        pythonw = root / ".venv" / "Scripts" / "pythonw.exe"
        if not pythonw.exists():
            pythonw = Path(sys.executable).with_name("pythonw.exe")

        reader_script = root / "jarvis_reader.pyw"
        translator_script = root / "jarvis_translator.pyw"

        # Kiểm tra xem Reader hoặc Translator đã chạy chưa (chỉ xét tiến trình python/exe thực sự)
        import psutil
        running_scripts = set()
        for p in psutil.process_iter(['name', 'cmdline']):
            try:
                pname = (p.info.get('name') or '').lower()
                cmdline_list = p.info.get('cmdline') or []
                if not pname.startswith(('python', 'jarvis')) or '-c' in cmdline_list:
                    continue
                cmd = " ".join(cmdline_list).lower()
                if "jarvis_reader" in cmd:
                    running_scripts.add("reader")
                if "jarvis_translator" in cmd:
                    running_scripts.add("translator")
            except Exception:
                pass

        if "reader" not in running_scripts and reader_script.exists():
            subprocess.Popen([str(pythonw), str(reader_script)], cwd=str(root), shell=False)

        if "translator" not in running_scripts and translator_script.exists():
            subprocess.Popen([str(pythonw), str(translator_script)], cwd=str(root), shell=False)
    except Exception as exc:
        import logging
        logging.getLogger("AI_Assistant").warning("Lỗi khởi động dịch vụ phím tắt ngầm: %s", exc)


def main():
    multiprocessing.freeze_support()
    if getattr(sys, 'frozen', False) and any(flag in sys.argv for flag in ('--worker', '--browser-session', '--document-parser')):
        # Windowed PyInstaller clears Python streams even when inherited pipes exist.
        import os
        import io
        import msvcrt
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GetStdHandle.restype = ctypes.c_void_p
        for name, code, mode, flags in [('stdin', -10, 'r', os.O_RDONLY), ('stdout', -11, 'w', os.O_WRONLY), ('stderr', -12, 'w', os.O_WRONLY)]:
            if getattr(sys, name) is None:
                handle = kernel.GetStdHandle(code)
                if handle and handle != ctypes.c_void_p(-1).value:
                    descriptor = msvcrt.open_osfhandle(handle, flags)
                    setattr(sys, name, os.fdopen(descriptor, mode, encoding='utf-8', errors='replace', buffering=1))
                else:
                    setattr(sys, name, io.StringIO())

    # Route background sub-process worker modes before desktop mutex checks
    if '--worker' in sys.argv:
        from ui.worker import main as worker_main
        return worker_main()

    if '--browser-session' in sys.argv:
        from ui.browser_session import main as browser_main
        return browser_main()

    if '--document-parser' in sys.argv:
        from tools.document_parser import main as parser_main
        return parser_main()

    parser = argparse.ArgumentParser()
    parser.add_argument('--hidden', action='store_true', help='Khởi động trong khay hệ thống')
    parser.add_argument('--classic', action='store_true', help='Sử dụng giao diện Tkinter cổ điển')
    args = parser.parse_args()
    # One desktop instance; launching twice does not create two listeners.
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    mutex = kernel.CreateMutexW(None, False, 'Local\\JarvisPersonalAssistantDesktop')
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        kernel.CloseHandle(mutex)
        # Đưa ngay cửa sổ Jarvis đang chạy lên màn hình thay vì hiện hộp thoại
        target_hwnd = None
        def _find_jarvis(hwnd, lParam):
            nonlocal target_hwnd
            if ctypes.windll.user32.IsWindowVisible(hwnd):
                l = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if l > 0:
                    b = ctypes.create_unicode_buffer(l + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, b, l + 1)
                    if "Jarvis" in b.value:
                        target_hwnd = hwnd
                        return False
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
        ctypes.windll.user32.EnumWindows(WNDENUMPROC(_find_jarvis), 0)

        if target_hwnd:
            ctypes.windll.user32.ShowWindow(target_hwnd, 9)  # SW_RESTORE
            if hasattr(ctypes.windll.user32, "SwitchToThisWindow"):
                ctypes.windll.user32.SwitchToThisWindow(target_hwnd, True)
            ctypes.windll.user32.SetForegroundWindow(target_hwnd)
        else:
            ctypes.windll.user32.MessageBoxW(None, 'Jarvis đang chạy trong khay hệ thống. Nhấn Ctrl+Alt+J để mở.', 'Jarvis', 0x40)
        return 0

    # Tự động kích hoạt các dịch vụ phím tắt ngầm F9 & F10
    ensure_background_services()

    try:
        from brain.llm import load_settings
        ui_mode = "web"
        try:
            settings = load_settings()
            ui_mode = settings.get("ui", {}).get("mode", "web")
        except Exception:
            pass

        if not args.classic and ui_mode != "classic":
            try:
                from ui.web_app import JarvisWebApp
                app = JarvisWebApp(hidden=args.hidden)
                app.run()
                return 0
            except Exception as web_exc:
                import logging
                logging.getLogger("AI_Assistant").warning("Fallback sang giao diện Tkinter do: %s", web_exc)

        from ui.app import JarvisApp
        app = JarvisApp(hidden=args.hidden)
        app.run()
    finally:
        kernel.CloseHandle(mutex)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
