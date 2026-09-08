"""Explicit per-user startup option; no admin access and no automatic enable."""
from pathlib import Path
import subprocess
import winreg

KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'JarvisPersonalAssistant'
ROOT = Path(__file__).resolve().parent.parent


def startup_command():
    return subprocess.list2cmdline([str(ROOT / '.venv/Scripts/pythonw.exe'), str(ROOT / 'desktop.py'), '--hidden'])


def is_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            value, _ = winreg.QueryValueEx(key, NAME)
        return value == startup_command()
    except OSError:
        return False


def set_enabled(enabled):
    # Called only by the dedicated user-operated checkbox.
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
