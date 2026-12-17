"""Explicit per-user startup option; no admin access and no automatic enable."""
from pathlib import Path
import subprocess
import winreg

import sys
import os

KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'JarvisPersonalAssistant'
ROOT = Path(__file__).resolve().parent.parent


def _legacy_shortcut():
    appdata = os.environ.get('APPDATA')
    if not appdata:
        return None
    path = Path(appdata) / 'Microsoft/Windows/Start Menu/Programs/Startup/Jarvis.lnk'
    if not path.is_file():
        return None
    try:
        import comtypes.client
        shortcut = comtypes.client.CreateObject('WScript.Shell').CreateShortcut(str(path))
        installed = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/Jarvis/Jarvis.exe'
        if Path(shortcut.TargetPath).resolve() == installed.resolve():
            return path
    except Exception:
        pass
    return None


def startup_command():
    if getattr(sys, 'frozen', False):
        return subprocess.list2cmdline([sys.executable, '--hidden'])
    return subprocess.list2cmdline([str(ROOT / '.venv/Scripts/pythonw.exe'), str(ROOT / 'desktop.py'), '--hidden'])


def is_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            value, _ = winreg.QueryValueEx(key, NAME)
        return value == startup_command() or _legacy_shortcut() is not None
    except OSError:
        return _legacy_shortcut() is not None


def set_enabled(enabled):
    # Called only by the dedicated user-operated checkbox.
    legacy = _legacy_shortcut()
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
    if legacy is not None:
        legacy.unlink()
