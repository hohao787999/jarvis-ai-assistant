"""Run with the virtual environment's pythonw.exe for the desktop interface."""
import argparse
import ctypes
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--hidden', action='store_true', help='Khởi động trong khay hệ thống')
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
        ctypes.windll.user32.MessageBoxW(None, 'Jarvis đang chạy. Nhấn Ctrl+Alt+J hoặc dùng icon trong khay hệ thống.', 'Jarvis', 0x40)
        return 0
    try:
        from ui.app import JarvisApp
        app = JarvisApp(hidden=args.hidden)
        app.run()
    finally:
        kernel.CloseHandle(mutex)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
