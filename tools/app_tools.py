"""
Universal Application Discovery, Instant App Launcher, and System Capabilities Scanner for Jarvis.
Scans 7 sources across Windows (Built-in/UWP, Start Menu, Desktop, Registry App Paths,
Registry Uninstall, Program Files / LocalAppData, and Vietnamese Aliases) and caches to config/installed_apps.json.
"""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata
import winreg

from paths import CONFIG_DIR

INSTALLED_APPS_CACHE_FILE = CONFIG_DIR / "installed_apps.json"

APP_ALLOWLIST = {
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ],
    "notepad": [
        r"C:\Windows\System32\notepad.exe",
    ],
    "vscode": [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
        r"C:\Program Files\Microsoft VS Code\Code.exe",
    ],
}

# Các ứng dụng Windows tích hợp sẵn & giao thức UWP an toàn luôn mở được ngay
BUILTIN_WINDOWS_APPS = {
    "calculator": {"name": "Calculator (Máy tính)", "path": "calc.exe", "source": "windows_builtin"},
    "notepad": {"name": "Notepad (Ghi chú)", "path": r"C:\Windows\System32\notepad.exe", "source": "windows_builtin"},
    "paint": {"name": "Paint (Vẽ tranh)", "path": "mspaint.exe", "source": "windows_builtin"},
    "snipping tool": {"name": "Snipping Tool (Chụp màn hình)", "path": "snippingtool.exe", "source": "windows_builtin"},
    "task manager": {"name": "Task Manager (Quản lý tác vụ)", "path": "taskmgr.exe", "source": "windows_builtin"},
    "control panel": {"name": "Control Panel (Bảng điều khiển)", "path": "control.exe", "source": "windows_builtin"},
    "file explorer": {"name": "File Explorer (Quản lý tệp)", "path": "explorer.exe", "source": "windows_builtin"},
    "windows settings": {"name": "Windows Settings (Cài đặt máy)", "path": "ms-settings:", "source": "windows_uwp"},
    "microsoft store": {"name": "Microsoft Store", "path": "ms-windows-store:", "source": "windows_uwp"},
    "camera": {"name": "Camera (Máy ảnh)", "path": "microsoft.windows.camera:", "source": "windows_uwp"},
    "photos": {"name": "Photos (Thư viện ảnh)", "path": "ms-photos:", "source": "windows_uwp"},
    "clock": {"name": "Clock & Alarms (Đồng hồ)", "path": "ms-clock:", "source": "windows_uwp"},
    "windows security": {"name": "Windows Security (Bảo mật)", "path": "windowsdefender:", "source": "windows_uwp"},
    "character map": {"name": "Character Map", "path": "charmap.exe", "source": "windows_builtin"},
    "on-screen keyboard": {"name": "On-Screen Keyboard (Bàn phím ảo)", "path": "osk.exe", "source": "windows_builtin"},
    "magnifier": {"name": "Magnifier (Kính lúp)", "path": "magnify.exe", "source": "windows_builtin"},
    "sound recorder": {"name": "Sound Recorder (Ghi âm)", "path": "ms-callrecording:", "source": "windows_uwp"},
}

# Ánh xạ tên tiếng Việt / từ đồng âm sang khóa ứng dụng
VIETNAMESE_APP_ALIASES = {
    "máy tính": "calculator",
    "máy tính bỏ túi": "calculator",
    "calc": "calculator",
    "ghi chú": "notepad",
    "sổ tay": "notepad",
    "vẽ": "paint",
    "mspaint": "paint",
    "chụp màn hình": "snipping tool",
    "cắt màn hình": "snipping tool",
    "quản lý tác vụ": "task manager",
    "taskmgr": "task manager",
    "bảng điều khiển": "control panel",
    "cài đặt": "windows settings",
    "cài đặt windows": "windows settings",
    "settings": "windows settings",
    "quản lý tệp": "file explorer",
    "quản lý file": "file explorer",
    "explorer": "file explorer",
    "cửa hàng microsoft": "microsoft store",
    "store": "microsoft store",
    "máy ảnh": "camera",
    "webcam": "camera",
    "thư viện ảnh": "photos",
    "đồng hồ": "clock",
    "bàn phím ảo": "on-screen keyboard",
    "trình duyệt": "chrome",
    "google chrome": "chrome",
    "edge": "microsoft edge",
    "trình duyệt edge": "microsoft edge",
    "msedge": "microsoft edge",
    "cốc cốc": "coccoc",
    "coc coc": "coccoc",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "code": "vscode",
    "soạn thảo văn bản": "word",
    "microsoft word": "word",
    "winword": "word",
    "bảng tính": "excel",
    "microsoft excel": "excel",
    "trình chiếu": "powerpoint",
    "microsoft powerpoint": "powerpoint",
}

_BLOCKED_APP_TOKENS = {
    "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe",
    "regedit", "regedit.exe", "wscript", "cscript", "mshta", "rundll32",
    "taskkill", "format", "diskpart", "uninstall", "unins000", "uninst",
    "remove", " Gỡ cài đặt", "setup", "installer", "crashreporter", "updater"
}

_APPS_MEMORY_CACHE = None


def _strip_accents(text: str) -> str:
    if not text:
        return ""
    s = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _normalize_key(name: str) -> str:
    if not name:
        return ""
    s = name.strip().lower()
    s = re.sub(r"\.(exe|lnk|url|bat|cmd)$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _is_blocked_name_or_path(name: str, path: str = "") -> bool:
    low_name = (name or "").strip().lower()
    low_path = (path or "").strip().lower()
    words = set(re.findall(r"[a-z0-9_]+", low_name))
    for b in _BLOCKED_APP_TOKENS:
        b_clean = b.strip().lower()
        if b_clean == low_name or b_clean in words:
            return True
        if b_clean in ("unins000", "uninstall", "uninst", "crashreporter") and (b_clean in low_name or b_clean in low_path):
            return True
    return False


def _clean_registry_exe_path(raw_val: str) -> str:
    """Trích xuất đường dẫn file .exe hợp lệ từ giá trị DisplayIcon hoặc App Paths trong Registry."""
    if not raw_val or not isinstance(raw_val, str):
        return ""
    s = os.path.expandvars(raw_val.strip())
    # Loại bỏ chỉ số icon ở cuối như ',0' hoặc ',-101'
    s = re.sub(r",\s*-?\d+\s*$", "", s).strip()
    if s.startswith('"') and '"' in s[1:]:
        s = s[1:s.index('"', 1)]
    else:
        m = re.match(r"^([a-zA-Z]:\\[^\"<>|?*]+?\.exe)\b", s, flags=re.IGNORECASE)
        if m:
            s = m.group(1)
    s = s.strip('"').strip()
    if s.lower().endswith(".exe") and os.path.isfile(s):
        return s
    return ""


def _scan_registry_apps(apps: dict):
    """Quét ứng dụng từ Windows Registry (App Paths & Uninstall)."""
    # 1. App Paths
    app_paths_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, app_paths_key) as root_k:
                sub_count = winreg.QueryInfoKey(root_k)[0]
                for i in range(sub_count):
                    try:
                        sub_name = winreg.EnumKey(root_k, i)
                        with winreg.OpenKey(root_k, sub_name) as sub_k:
                            val, _ = winreg.QueryValueEx(sub_k, "")
                            exe_path = _clean_registry_exe_path(str(val))
                            if not exe_path:
                                continue
                            stem = Path(sub_name).stem
                            key = _normalize_key(stem)
                            if not key or len(key) < 2 or _is_blocked_name_or_path(stem, exe_path):
                                continue
                            if key not in apps:
                                apps[key] = {
                                    "name": stem,
                                    "path": exe_path,
                                    "source": "registry_app_paths"
                                }
                    except OSError:
                        continue
        except OSError:
            continue

    # 2. Uninstall Keys (DisplayName + DisplayIcon / InstallLocation)
    uninstall_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, reg_path in uninstall_paths:
        try:
            with winreg.OpenKey(hive, reg_path) as root_k:
                sub_count = winreg.QueryInfoKey(root_k)[0]
                for i in range(sub_count):
                    try:
                        sub_name = winreg.EnumKey(root_k, i)
                        with winreg.OpenKey(root_k, sub_name) as sub_k:
                            try:
                                disp_name, _ = winreg.QueryValueEx(sub_k, "DisplayName")
                            except OSError:
                                continue
                            disp_name = str(disp_name or "").strip()
                            if not disp_name or _is_blocked_name_or_path(disp_name):
                                continue
                            # Bỏ qua các bản vá/redistributable hệ thống
                            if any(skip in disp_name.lower() for skip in (
                                "redistributable", "runtime", "sdk", "driver", "update for", "hotfix", "language pack"
                            )):
                                continue

                            exe_path = ""
                            try:
                                icon_val, _ = winreg.QueryValueEx(sub_k, "DisplayIcon")
                                exe_path = _clean_registry_exe_path(str(icon_val))
                            except OSError:
                                pass

                            if not exe_path:
                                try:
                                    loc_val, _ = winreg.QueryValueEx(sub_k, "InstallLocation")
                                    loc_dir = Path(os.path.expandvars(str(loc_val).strip('"')))
                                    if loc_dir.is_dir():
                                        for cand in loc_dir.glob("*.exe"):
                                            if not _is_blocked_name_or_path(cand.stem, str(cand)):
                                                exe_path = str(cand)
                                                break
                                except OSError:
                                    pass

                            if exe_path and not _is_blocked_name_or_path(disp_name, exe_path):
                                key = _normalize_key(disp_name)
                                if key and key not in apps:
                                    apps[key] = {
                                        "name": disp_name,
                                        "path": exe_path,
                                        "source": "registry_installed"
                                    }
                    except OSError:
                        continue
        except OSError:
            continue


def _scan_program_directories(apps: dict):
    """Quét nhanh 1-2 cấp trong %LOCALAPPDATA%\\Programs, Program Files và Desktop."""
    desktop_dirs = [
        Path(os.path.expandvars(r"%USERPROFILE%\Desktop")),
        Path(os.path.expandvars(r"%PUBLIC%\Desktop")),
    ]
    for ddir in desktop_dirs:
        if not ddir.is_dir():
            continue
        try:
            for item in ddir.glob("*.lnk"):
                stem = item.stem.strip()
                key = _normalize_key(stem)
                if not key or _is_blocked_name_or_path(stem, str(item)):
                    continue
                if key not in apps:
                    apps[key] = {
                        "name": stem,
                        "path": str(item),
                        "source": "desktop"
                    }
        except Exception:
            continue

    prog_dirs = [
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs")),
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Discord")),
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Zalo")),
        Path(os.path.expandvars(r"%APPDATA%\Telegram Desktop")),
        Path(os.path.expandvars(r"%APPDATA%\Spotify")),
        Path(r"C:\Program Files"),
        Path(r"C:\Program Files (x86)"),
    ]
    for pdir in prog_dirs:
        if not pdir.is_dir():
            continue
        try:
            # Kiểm tra file .exe trực tiếp hoặc trong thư mục con cấp 1
            for child in pdir.iterdir():
                try:
                    if child.is_file() and child.suffix.lower() == ".exe":
                        if not _is_blocked_name_or_path(child.stem, str(child)):
                            key = _normalize_key(child.stem)
                            if key and key not in apps:
                                apps[key] = {"name": child.stem, "path": str(child), "source": "programs_dir"}
                    elif child.is_dir() and child.name.lower() not in ("common files", "windowsapps", "uninstall information", "msbuild", "reference assemblies"):
                        for exe in child.glob("*.exe"):
                            if not _is_blocked_name_or_path(exe.stem, str(exe)):
                                key = _normalize_key(exe.stem)
                                if key and key not in apps:
                                    apps[key] = {
                                        "name": f"{child.name} ({exe.stem})" if child.name.lower() != exe.stem.lower() else child.name,
                                        "path": str(exe),
                                        "source": "programs_dir"
                                    }
                except OSError:
                    continue
        except OSError:
            continue


def _build_full_app_catalog() -> dict:
    """Quét toàn bộ 7 nguồn ứng dụng trên laptop và trả về dict {key: app_info}."""
    apps = {}

    # 1. APP_ALLOWLIST ưu tiên số 1
    for k, paths in APP_ALLOWLIST.items():
        for p in paths:
            if os.path.exists(p):
                apps[k] = {"name": k.capitalize(), "path": p, "source": "allowlist"}
                break

    # 2. Built-in Windows Apps & UWP
    for k, info in BUILTIN_WINDOWS_APPS.items():
        if k not in apps:
            apps[k] = dict(info)

    # 3. Start Menu Shortcuts (All Users & User)
    start_dirs = [
        Path(os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs")),
        Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs")),
    ]
    for sdir in start_dirs:
        if not sdir.exists():
            continue
        try:
            for lnk in sdir.rglob("*.lnk"):
                stem = lnk.stem.strip()
                key = _normalize_key(stem)
                if not key or _is_blocked_name_or_path(stem, str(lnk)):
                    continue
                if key not in apps:
                    try:
                        resolved_p = str(lnk.resolve())
                    except Exception:
                        resolved_p = str(lnk)
                    if _is_blocked_name_or_path(stem, resolved_p):
                        continue
                    apps[key] = {
                        "name": stem,
                        "path": str(lnk),
                        "target_path": resolved_p,
                        "source": "start_menu"
                    }
        except Exception:
            continue

    # 4. Desktop & Program Directories
    _scan_program_directories(apps)

    # 5. Windows Registry (App Paths & Uninstall)
    _scan_registry_apps(apps)

    return apps


def load_or_scan_app_catalog(force_refresh: bool = False) -> dict:
    """Đọc danh bạ ứng dụng từ bộ nhớ/file cache hoặc quét mới khi force_refresh=True."""
    global _APPS_MEMORY_CACHE
    if not force_refresh and _APPS_MEMORY_CACHE:
        return _APPS_MEMORY_CACHE

    if not force_refresh and INSTALLED_APPS_CACHE_FILE.exists():
        try:
            data = json.loads(INSTALLED_APPS_CACHE_FILE.read_text(encoding="utf-8"))
            cached_apps = data.get("apps_dict")
            if isinstance(cached_apps, dict) and len(cached_apps) >= 5:
                _APPS_MEMORY_CACHE = cached_apps
                return _APPS_MEMORY_CACHE
        except Exception:
            pass

    apps = _build_full_app_catalog()
    _APPS_MEMORY_CACHE = apps
    try:
        INSTALLED_APPS_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_count": len(apps),
            "apps_dict": apps,
        }
        INSTALLED_APPS_CACHE_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return apps


def resolve_app_entry(app_name: str, apps_catalog: dict = None) -> dict | None:
    """
    Tìm ứng dụng phù hợp nhất từ tên người dùng gọi (hỗ trợ tên tiếng Việt, không dấu, viết tắt, tên một phần).
    """
    if not isinstance(app_name, str) or not app_name.strip():
        return None

    raw_q = app_name.strip().lower()
    raw_q = re.sub(r"^(?:ứng\s+dụng|phần\s+mềm|chương\s+trình|app)\s+", "", raw_q).strip()
    if not raw_q:
        return None

    catalog = apps_catalog if apps_catalog is not None else load_or_scan_app_catalog(force_refresh=False)

    # 1. Kiểm tra trong SQLite aliases nếu người dùng đã dạy
    try:
        from memory.memory_service import get_alias
        alias = get_alias(raw_q)
        if alias.get("found") and alias["alias"]["target_type"] == "application":
            raw_q = alias["alias"]["target_value"].strip().lower()
    except Exception:
        pass

    # 2. Kiểm tra bảng ánh xạ tên Tiếng Việt / từ đồng nghĩa phổ biến
    mapped_q = VIETNAMESE_APP_ALIASES.get(raw_q, raw_q)
    q_norm = _normalize_key(mapped_q)
    q_ascii = _strip_accents(q_norm)

    # 3. Khớp chính xác theo key
    if q_norm in catalog:
        return catalog[q_norm]
    if raw_q in catalog:
        return catalog[raw_q]

    # 4. Tìm kiếm chấm điểm độ khớp (Exact word > Prefix > Substring > Unaccented)
    best_score = 0
    best_item = None
    q_tokens = [t for t in re.split(r"[\s\-_]+", q_ascii) if t]

    for key, info in catalog.items():
        disp_name = info.get("name", key).lower()
        key_ascii = _strip_accents(key)
        disp_ascii = _strip_accents(disp_name)
        exe_stem = Path(info.get("path", "")).stem.lower()

        score = 0
        if q_norm == disp_name or q_norm == exe_stem or q_ascii == key_ascii:
            score = 100
        elif key.startswith(q_norm) or disp_name.startswith(q_norm) or exe_stem == q_ascii:
            score = 88
        elif key_ascii.startswith(q_ascii) or disp_ascii.startswith(q_ascii):
            score = 82
        elif re.search(r"\b" + re.escape(q_ascii) + r"\b", f"{key_ascii} {disp_ascii} {exe_stem}"):
            score = 76
        elif q_tokens and all(t in f"{key_ascii} {disp_ascii} {exe_stem}" for t in q_tokens):
            score = 68
        elif len(q_ascii) >= 3 and (q_ascii in key_ascii or q_ascii in disp_ascii or q_ascii in exe_stem):
            score = 55

        # Ưu tiên nguồn allowlist / start_menu / desktop hơn thư mục phụ
        if score > 0:
            src = info.get("source", "")
            if src == "allowlist":
                score += 5
            elif src in ("start_menu", "desktop", "windows_builtin", "windows_uwp"):
                score += 3
            if score > best_score:
                best_score = score
                best_item = info

    return best_item


def _launch_app_entry(entry: dict) -> dict:
    """Thực thi mở ứng dụng từ entry trong danh bạ (hỗ trợ .exe, .lnk và UWP URI)."""
    target_path = entry.get("path", "")
    app_label = entry.get("name", target_path)
    if not target_path:
        return {"success": False, "error": "Không tìm thấy đường dẫn khởi chạy ứng dụng."}

    try:
        # 1. Nếu là giao thức UWP (vd: ms-settings:, microsoft.windows.camera:) hoặc file .lnk
        if target_path.endswith(":") or target_path.startswith("ms-") or target_path.lower().endswith(".lnk"):
            if hasattr(os, "startfile"):
                os.startfile(target_path)
            else:
                subprocess.Popen([target_path], shell=False)
            return {
                "success": True,
                "app": app_label,
                "path": target_path,
                "message": f"Đã mở ứng dụng {app_label}."
            }

        # 2. Nếu là file .exe trong hệ thống hoặc đường dẫn tuyệt đối
        if os.path.exists(target_path) or "/" not in target_path and "\\" not in target_path:
            try:
                subprocess.Popen([target_path], shell=False)
            except OSError:
                if hasattr(os, "startfile"):
                    os.startfile(target_path)
                else:
                    raise
            return {
                "success": True,
                "app": app_label,
                "path": target_path,
                "message": f"Đã mở ứng dụng {app_label}."
            }

        return {"success": False, "error": f"Không tìm thấy tệp thực thi của ứng dụng '{app_label}'."}
    except Exception as exc:
        return {"success": False, "error": f"Không thể mở ứng dụng '{app_label}': {exc}"}


def open_application(app_name):
    """
    Mở ngay lập tức bất kỳ ứng dụng nào có trên laptop (Allowlist, Alias, Start Menu, Desktop, Registry, Windows Builtin).
    Chặn tuyệt đối các công cụ hệ thống nhạy cảm trong _BLOCKED_APP_TOKENS.
    """
    try:
        if not isinstance(app_name, str) or not app_name.strip():
            return {"success": False, "error": "Thiếu tên ứng dụng cần mở."}

        clean_name = app_name.strip().lower()
        if _is_blocked_name_or_path(clean_name):
            return {
                "success": False,
                "error": "Ứng dụng thuộc danh sách hạn chế bảo mật (không nằm trong allowlist)."
            }

        # 1. Kiểm tra trực tiếp trong APP_ALLOWLIST hoặc Alias trỏ tới APP_ALLOWLIST (tương thích 100% unit tests)
        target_key = clean_name
        if target_key not in APP_ALLOWLIST:
            try:
                from memory.memory_service import get_alias
                alias = get_alias(target_key)
                if alias.get("found") and alias["alias"]["target_type"] == "application":
                    target_key = alias["alias"]["target_value"].lower()
            except Exception:
                pass

        if target_key in APP_ALLOWLIST:
            for path in APP_ALLOWLIST[target_key]:
                if os.path.exists(path):
                    subprocess.Popen([path], shell=False)
                    return {
                        "success": True,
                        "app": target_key,
                        "path": path,
                        "message": f"Đã mở {target_key}."
                    }

        # 2. Tìm trong danh bạ toàn bộ ứng dụng đã cài đặt trên laptop
        matched = resolve_app_entry(clean_name)
        if not matched:
            # Thử quét làm mới 1 lần nếu người dùng vừa cài ứng dụng mới mà chưa bấm quét
            matched = resolve_app_entry(clean_name, apps_catalog=load_or_scan_app_catalog(force_refresh=True))

        if matched:
            return _launch_app_entry(matched)

        return {
            "success": False,
            "error": f"Ứng dụng '{app_name}' không nằm trong allowlist hoặc chưa được cài đặt trên máy."
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def discover_installed_apps(query: str = "", force_refresh: bool = False, limit: int = 200) -> dict:
    """
    Quét tự động danh sách toàn bộ các phần mềm đã cài đặt trên laptop (7 nguồn).
    Loại bỏ các công cụ dòng lệnh/hệ thống nhạy cảm.
    """
    q = (query or "").strip().lower()
    q_ascii = _strip_accents(q)
    apps = load_or_scan_app_catalog(force_refresh=bool(force_refresh))

    results = []
    for key, info in sorted(apps.items(), key=lambda item: item[1].get("name", item[0]).lower()):
        name_low = info.get("name", "").lower()
        src_low = info.get("source", "").lower()
        if not q or q in key or q in name_low or q_ascii in _strip_accents(name_low) or q in src_low:
            results.append(info)

    max_items = max(1, min(500, int(limit or 200)))
    sliced = results[:max_items]

    updated_at = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
    if INSTALLED_APPS_CACHE_FILE.exists():
        try:
            meta = json.loads(INSTALLED_APPS_CACHE_FILE.read_text(encoding="utf-8"))
            updated_at = meta.get("updated_at", updated_at)
        except Exception:
            pass

    return {
        "success": True,
        "count": len(sliced),
        "total_discovered": len(apps),
        "updated_at": updated_at,
        "apps": sliced,
        "message": f"Đã nhận diện {len(apps)} ứng dụng trên máy tính (hiển thị {len(sliced)} kết quả)."
    }


def launch_discovered_app(app_name: str) -> dict:
    """
    Mở ngay lập tức một ứng dụng đã cài đặt trên máy tính (SAFE).
    Không cho phép mở shell hoặc công cụ hệ thống bị cấm.
    """
    if not isinstance(app_name, str) or not app_name.strip():
        return {"success": False, "error": "Thiếu tên ứng dụng cần mở."}

    target = app_name.strip().lower()
    if _is_blocked_name_or_path(target):
        return {"success": False, "error": "Ứng dụng thuộc danh sách hạn chế bảo mật."}

    return open_application(app_name)


def _discover_local_projects() -> list[dict]:
    """Quét nhanh các thư mục Dự án / Code Workspace (.git, package.json, pyproject.toml, .sln) trên máy."""
    candidate_roots = [
        Path("D:/"),
        Path.home() / "Projects",
        Path.home() / "Documents",
        Path.home() / "Desktop",
        Path.home() / "source" / "repos",
    ]
    markers = {
        "pyproject.toml": "python",
        "requirements.txt": "python",
        "package.json": "nodejs",
        "Cargo.toml": "rust",
        "go.mod": "golang",
        "pom.xml": "java",
    }
    discovered = []
    seen_paths = set()

    for root in candidate_roots:
        if not root.is_dir():
            continue
        try:
            for child in root.iterdir():
                try:
                    if not child.is_dir() or child.name.startswith((".", "$", "_")):
                        continue
                    if child.name.lower() in ("windows", "program files", "program files (x86)", "programdata", "appdata", "node_modules", "$recycle.bin", "system volume information"):
                        continue
                    resolved_str = str(child.resolve())
                    if resolved_str in seen_paths:
                        continue

                    proj_type = None
                    for marker_file, ptype in markers.items():
                        if (child / marker_file).exists():
                            proj_type = ptype
                            break
                    if not proj_type and (child / ".git").exists():
                        proj_type = "git"
                    if not proj_type and any(child.glob("*.sln")):
                        proj_type = "dotnet"

                    if proj_type:
                        seen_paths.add(resolved_str)
                        discovered.append({
                            "name": child.name,
                            "path": resolved_str,
                            "project_type": proj_type,
                        })
                except OSError:
                    continue
        except OSError:
            continue

    # Lưu tự động các project mới phát hiện vào SQLite memory
    try:
        from memory.memory_service import save_project
        for proj in discovered[:25]:
            save_project(proj["name"], proj["path"], proj["project_type"])
    except Exception:
        pass

    return discovered


def scan_and_update_system() -> dict:
    """
    Quét toàn diện laptop khi người dùng bấm nút 'Cập nhật & Quét máy' hoặc ra lệnh cập nhật hệ thống:
      1. Quét mới 7 nguồn ứng dụng cài đặt, phát hiện các ứng dụng mới cài thêm.
      2. Quét các thư mục Dự án / Workspace trên máy và đồng bộ vào bộ nhớ Jarvis.
      3. Cập nhật chỉ mục tệp tin nhanh (Desktop, Documents, Downloads).
      4. Kiểm tra và tự động kích hoạt lại các dịch vụ hỗ trợ của Jarvis (F9 Reader, F10 Translator, TTS).
    """
    previous_keys = set()
    if INSTALLED_APPS_CACHE_FILE.exists():
        try:
            old_data = json.loads(INSTALLED_APPS_CACHE_FILE.read_text(encoding="utf-8"))
            previous_keys = set((old_data.get("apps_dict") or {}).keys())
        except Exception:
            pass

    # 1. Quét mới toàn bộ ứng dụng
    fresh_apps = load_or_scan_app_catalog(force_refresh=True)
    new_keys = [k for k in fresh_apps.keys() if previous_keys and k not in previous_keys]
    new_app_names = [fresh_apps[k]["name"] for k in new_keys[:15]]

    # 2. Quét các thư mục Project / Workspace
    projects = _discover_local_projects()

    # 3. Làm mới chỉ mục tệp tin
    indexed_files = 0
    try:
        from memory.file_index import refresh_file_index
        idx_res = refresh_file_index()
        if idx_res.get("success"):
            indexed_files = idx_res.get("indexed_files", 0)
    except Exception:
        pass

    # 4. Đảm bảo dịch vụ phím tắt F9 (Đọc) & F10 (Dịch) đang chạy
    hotkeys_active = False
    try:
        from desktop import ensure_background_services
        ensure_background_services()
        hotkeys_active = True
    except Exception:
        pass

    now_str = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
    lines = [
        f"✅ **Đã hoàn tất Quét & Cập nhật toàn bộ Hệ thống Jarvis ({now_str}):**",
        f"• **Ứng dụng đã nhận diện:** **{len(fresh_apps)} ứng dụng** (Start Menu, Desktop, Registry, Program Files, AppData, Windows Apps) — sẵn sàng mở ngay lập tức.",
    ]
    if new_app_names:
        lines.append(f"• **Ứng dụng mới phát hiện ({len(new_keys)}):** {', '.join(new_app_names)}")
    if projects:
        proj_names = ", ".join(p["name"] for p in projects[:8])
        lines.append(f"• **Dự án / Workspace đồng bộ ({len(projects)}):** {proj_names}")
    if indexed_files:
        lines.append(f"• **Chỉ mục tệp tin nhanh:** Đã đồng bộ **{indexed_files:,} tệp** (Desktop, Documents, Downloads).")
    lines.append(
        f"• **Dịch vụ Quản gia & Phím tắt:** Phím tắt toàn cục **F9 (Đọc văn bản)** & **F10 (Dịch thuật)** {'đang hoạt động ổn định' if hotkeys_active else 'đã kiểm tra'}."
    )

    summary_msg = "\n".join(lines)
    apps_list = sorted(fresh_apps.values(), key=lambda x: x.get("name", "").lower())

    return {
        "success": True,
        "total_apps": len(fresh_apps),
        "new_apps_count": len(new_keys),
        "new_apps": new_app_names,
        "projects_count": len(projects),
        "indexed_files": indexed_files,
        "hotkeys_active": hotkeys_active,
        "updated_at": now_str,
        "apps": apps_list[:200],
        "message": summary_msg,
    }


def resolve_app_fast_query(user_message: str) -> str | None:
    """
    Fast-path (< 50ms) xử lý câu lệnh đơn yêu cầu mở ứng dụng trực tiếp hoặc quét cập nhật ứng dụng mới.
    """
    if not isinstance(user_message, str) or not user_message.strip():
        return None
    s = user_message.strip()
    low = s.lower()

    # 1. Nếu người dùng ra lệnh quét/cập nhật danh sách ứng dụng mới trên máy
    if re.search(r"\b(?:quét|cập\s+nhật)\s+(?:toàn\s+bộ\s+)?(?:ứng\s+dụng|phần\s+mềm|hệ\s+thống|máy\s+tính)\b", low):
        res = scan_and_update_system()
        if res.get("success"):
            return res.get("message")

    # 2. Nếu người dùng ra lệnh mở ứng dụng đơn: "mở <tên app>", "khởi động <tên app>", "bật ứng dụng <tên app>"
    m = re.match(
        r"^(?:hãy\s+|jarvis\s+|giúp\s+tôi\s+)?(?:mở|khởi\s+động|chạy|bật)\s+(?:ứng\s+dụng\s+|phần\s+mềm\s+|chương\s+trình\s+|app\s+)?([a-zA-Z0-9àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ\s\.\-_+]{2,35}?)(?:\s+lên|\s+cho\s+tôi|\s+giúp\s+tôi)?[\s!.?]*$",
        s,
        flags=re.IGNORECASE,
    )
    if not m:
        return None

    candidate = m.group(1).strip()
    cand_low = candidate.lower()

    # Loại trừ các lệnh không phải mở ứng dụng (mở nhạc, mở file, mở thư mục, mở web, mở cửa sổ, mở project)
    non_app_prefixes = (
        "nhạc", "bài hát", "video", "file", "tệp", "thư mục", "folder", "project", "dự án",
        "trang ", "web", "http", "www.", "link", "cửa sổ", "tab", "lịch", "nhắc", "mic", "giọng"
    )
    if any(cand_low.startswith(p) or f" {p}" in cand_low for p in non_app_prefixes):
        return None

    # Chỉ fast-launch khi tìm thấy ứng dụng khớp chắc chắn trong danh bạ
    entry = resolve_app_entry(candidate)
    if entry and not _is_blocked_name_or_path(candidate):
        res = _launch_app_entry(entry)
        if res.get("success"):
            return res.get("message")

    return None


if __name__ == "__main__":
    print(scan_and_update_system()["message"])
