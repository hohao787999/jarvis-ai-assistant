"""Centralized path resolution for development and packaged (frozen) distribution."""
from pathlib import Path
import shutil
import sys

if getattr(sys, 'frozen', False):
    ROOT_DIR = Path(sys.executable).resolve().parent
    INTERNAL_DIR = Path(getattr(sys, '_MEIPASS', ROOT_DIR / '_internal'))
else:
    ROOT_DIR = Path(__file__).resolve().parent
    INTERNAL_DIR = ROOT_DIR

CONFIG_DIR = ROOT_DIR / 'config'
SETTINGS_PATH = CONFIG_DIR / 'settings.json'
MEMORY_DIR = ROOT_DIR / 'memory'
DATABASE_PATH = MEMORY_DIR / 'memory.db'
FILE_INDEX_PATH = MEMORY_DIR / 'file_index.db'
LOGS_DIR = ROOT_DIR / 'logs'
TEMP_DIR = ROOT_DIR / 'temp'


def get_settings_path():
    if SETTINGS_PATH.exists():
        return SETTINGS_PATH
    alt = INTERNAL_DIR / 'config' / 'settings.json'
    if alt.exists():
        return alt
    return SETTINGS_PATH


def ensure_app_directories():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    if not SETTINGS_PATH.exists():
        bundled = INTERNAL_DIR / 'config' / 'settings.json'
        if bundled.exists():
            try:
                shutil.copy2(bundled, SETTINGS_PATH)
            except OSError:
                pass


ensure_app_directories()
