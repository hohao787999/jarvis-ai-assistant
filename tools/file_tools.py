import os
from pathlib import Path
import re
import subprocess
import time
from datetime import datetime
from security.file_access import DEFAULT_DIRECTORIES, allowed_roots
from memory.file_index import search_index, walk_metadata

# Compatibility for manual overrides and existing tests.
ALLOWED_DIRECTORIES = list(DEFAULT_DIRECTORIES)


def search_file(query, max_results=20):
    try:
        if not isinstance(query, str) or not query.strip():
            return {"success": False, "error": "Tên tìm kiếm không được rỗng."}
        if type(max_results) is not int or not 1 <= max_results <= 100:
            return {"success": False, "error": "max_results phải từ 1 đến 100."}
        roots = allowed_roots(ALLOWED_DIRECTORIES)
        indexed = search_index(query.strip(), max_results, roots)
        if indexed is not None:
            return indexed
        matches = []
        for path, name, key, extension, size, modified_ns in walk_metadata(roots):
            if query.strip().casefold() in key:
                matches.append({"path": path, "name": name, "extension": extension,
                                "size": size, "modified_ns": modified_ns})
                if len(matches) >= max_results:
                    break
        return {"success": True, "results": matches, "source": "scan"}
    except Exception as exc:
        return {"success": False, "error": f"Không tìm được file: {exc}"}


def find_files_everywhere(query: str, root_drive: str = "all", max_results: int = 15) -> dict:
    """
    Tìm kiếm nhanh tệp tin trên toàn máy tính (Desktop, Documents, Downloads, ổ D, ổ C...).
    Bỏ qua các thư mục hệ thống và cache để tìm kiếm tức thì.
    """
    if not isinstance(query, str) or not query.strip():
        return {"success": False, "error": "Vui lòng nhập tên tệp hoặc phần mở rộng cần tìm."}

    q = query.strip().lower()
    max_count = max(1, min(50, int(max_results)))

    if root_drive not in ("all", "c", "C", "d", "D") and Path(root_drive).exists():
        priority_dirs = [Path(root_drive)]
    else:
        from paths import ROOT_DIR
        user_home = Path.home()
        priority_dirs = [
            user_home / "Desktop",
            user_home / "Downloads",
            user_home / "Documents",
            ROOT_DIR,
        ]
        if Path("D:\\").exists() and root_drive in ("all", "d", "D"):
            priority_dirs.append(Path("D:\\"))
        if root_drive in ("c", "C"):
            priority_dirs = [Path("C:\\Users"), Path("C:\\")]

    skip_dirs = {
        "node_modules", ".git", "__pycache__", ".venv", "appdata",
        "windows", "program files", "program files (x86)", "$recycle.bin", "system volume information"
    }

    results = []
    seen_paths = set()

    for base_dir in priority_dirs:
        if not base_dir.exists():
            continue
        try:
            for root, dirs, files in os.walk(str(base_dir)):
                # Lọc bỏ các thư mục rác/nặng
                dirs[:] = [d for d in dirs if d.lower() not in skip_dirs and not d.startswith(".")]

                for f in files:
                    if q in f.lower():
                        full_path = os.path.join(root, f)
                        if full_path in seen_paths:
                            continue
                        seen_paths.add(full_path)
                        try:
                            stat = os.stat(full_path)
                            size_kb = round(stat.st_size / 1024, 1)
                            results.append({
                                "name": f,
                                "path": full_path,
                                "size_kb": size_kb
                            })
                        except Exception:
                            results.append({"name": f, "path": full_path, "size_kb": 0})

                        if len(results) >= max_count:
                            break
                if len(results) >= max_count:
                    break
        except Exception:
            continue

        if len(results) >= max_count:
            break

    return {
        "success": True,
        "query": query,
        "count": len(results),
        "results": results
    }


def open_in_explorer(path: str) -> dict:
    """Mở File Explorer và chọn (highlight) tệp hoặc mở thư mục tương ứng."""
    if not path or not path.strip():
        return {"success": False, "error": "Thiếu đường dẫn tệp hoặc thư mục."}

    p = Path(path.strip())
    if not p.exists():
        return {"success": False, "error": f"Đường dẫn '{path}' không tồn tại."}

    try:
        if p.is_file():
            # Mở Explorer và highlight đúng file
            subprocess.Popen(["explorer.exe", f"/select,{str(p.resolve())}"])
        else:
            # Mở thư mục
            os.startfile(str(p.resolve()))
        return {
            "success": True,
            "path": str(p),
            "message": f"Đã mở '{p.name}' trong File Explorer."
        }
    except Exception as exc:
        return {"success": False, "error": f"Không thể mở File Explorer: {exc}"}


def format_file_size(size_bytes: int) -> str:
    """Định dạng kích thước tệp tin sang B, KB, MB, GB dễ đọc."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def _parse_download_date_filter(date_query: str, now_dt: datetime = None) -> dict | None:
    """
    Phân tích chuỗi ngày/tháng tiếng Việt cho bộ lọc file tải xuống:
    Hỗ trợ: '20/10', '20-10', '20/10/2026', 'ngày 20 tháng 10', 'hôm nay', 'hôm qua', 'hôm kia', 'tháng 10'.
    """
    if not isinstance(date_query, str) or not date_query.strip():
        return None

    now = now_dt or datetime.now()
    s = date_query.strip().lower()

    if "hôm nay" in s or "hom nay" in s:
        return {"mode": "day", "day": now.day, "month": now.month, "year": now.year, "label": f"hôm nay ({now.strftime('%d/%m/%Y')})"}
    if "hôm qua" in s or "hom qua" in s:
        from datetime import timedelta
        yd = now - timedelta(days=1)
        return {"mode": "day", "day": yd.day, "month": yd.month, "year": yd.year, "label": f"hôm qua ({yd.strftime('%d/%m/%Y')})"}
    if "hôm kia" in s or "hom kia" in s:
        from datetime import timedelta
        db = now - timedelta(days=2)
        return {"mode": "day", "day": db.day, "month": db.month, "year": db.year, "label": f"hôm kia ({db.strftime('%d/%m/%Y')})"}

    # Mẫu "ngày DD tháng MM (năm YYYY)"
    m_vn = re.search(r"(?:ngày\s+|mùng\s+)?(\d{1,2})\s+tháng\s+(\d{1,2})(?:\s+năm\s+(\d{4}))?", s)
    if m_vn:
        d, mo, y = int(m_vn.group(1)), int(m_vn.group(2)), (int(m_vn.group(3)) if m_vn.group(3) else None)
        if 1 <= d <= 31 and 1 <= mo <= 12:
            lbl = f"ngày {d:02d}/{mo:02d}/{y}" if y else f"ngày {d:02d}/{mo:02d}"
            return {"mode": "day", "day": d, "month": mo, "year": y, "label": lbl}

    # Mẫu "DD/MM/YYYY" hoặc "DD-MM-YYYY" hoặc "DD/MM" hoặc "DD-MM"
    m_slash = re.search(r"\b(\d{1,2})[\/\-](\d{1,2})(?:[\/\-](\d{2,4}))?\b", s)
    if m_slash:
        d, mo, y_raw = int(m_slash.group(1)), int(m_slash.group(2)), m_slash.group(3)
        y = None
        if y_raw:
            y = int(y_raw)
            if y < 100:
                y += 2000
        if 1 <= d <= 31 and 1 <= mo <= 12:
            lbl = f"ngày {d:02d}/{mo:02d}/{y}" if y else f"ngày {d:02d}/{mo:02d}"
            return {"mode": "day", "day": d, "month": mo, "year": y, "label": lbl}

    # Mẫu "tháng MM (năm YYYY)"
    m_month = re.search(r"\btháng\s+(\d{1,2})(?:\s*(?:\/|\-|năm)\s*(\d{4}))?\b", s)
    if m_month:
        mo = int(m_month.group(1))
        y = int(m_month.group(2)) if m_month.group(2) else None
        if 1 <= mo <= 12:
            lbl = f"tháng {mo:02d}/{y}" if y else f"tháng {mo:02d}"
            return {"mode": "month", "month": mo, "year": y, "label": lbl}

    return None


def _collect_all_download_files(downloads_path: Path = None) -> list[dict]:
    """Quét toàn bộ tệp trong thư mục Downloads (kể cả thư mục con cấp 1 nếu đã phân loại)."""
    target_dir = downloads_path or (Path.home() / "Downloads")
    if not target_dir.exists():
        return []

    files = []

    def _add_file(item: Path):
        if item.name.startswith(".") or item.name.lower().endswith((".tmp", ".crdownload", ".part", "desktop.ini")):
            return
        try:
            stat = item.stat()
            ctime = getattr(stat, "st_birthtime", stat.st_ctime) or stat.st_ctime
            mtime = stat.st_mtime
            # Trên Windows, thời điểm thực sự tải file về thư mục Downloads là max(ctime, mtime)
            dl_ts = max(ctime, mtime)
            files.append({
                "name": item.name,
                "path": str(item.resolve()),
                "size_bytes": stat.st_size,
                "size_str": format_file_size(stat.st_size),
                "mtime": dl_ts,
                "raw_mtime": mtime,
                "raw_ctime": ctime,
            })
        except Exception:
            pass

    for item in target_dir.iterdir():
        if item.is_file():
            _add_file(item)
        elif item.is_dir() and not item.name.startswith("."):
            try:
                for sub in item.iterdir():
                    if sub.is_file():
                        _add_file(sub)
            except Exception:
                pass

    files.sort(key=lambda x: x["mtime"], reverse=True)
    return files


def get_recent_downloads(count: int = 5, date_query: str = "", downloads_dir: str = None) -> dict:
    """
    Lấy danh sách các tệp tin mới nhất được tải về trong thư mục Downloads,
    hoặc lọc chính xác các tệp được tải xuống vào một ngày/tháng cụ thể (ví dụ: date_query='20/10', 'hôm qua', '15/11/2026').
    """
    downloads_path = Path(downloads_dir) if downloads_dir else (Path.home() / "Downloads")
    if not downloads_path.exists():
        return {
            "success": False,
            "error": "Thư mục Downloads không tồn tại trên hệ thống máy tính."
        }

    try:
        files = _collect_all_download_files(downloads_path)
    except Exception as exc:
        return {"success": False, "error": f"Không thể đọc thư mục Downloads: {exc}"}

    if not files:
        return {
            "success": True,
            "count": 0,
            "latest_file": None,
            "files": [],
            "message": "Thư mục Downloads hiện đang trống, chưa có tệp tải về nào."
        }

    now_ts = time.time()
    date_filter = _parse_download_date_filter(date_query) if date_query else None

    # Nếu người dùng hỏi theo ngày/tháng cụ thể (ví dụ: '20/10', 'hôm qua')
    if date_filter:
        matched_files = []
        for f in files:
            dt_dl = datetime.fromtimestamp(f["mtime"])
            dt_mod = datetime.fromtimestamp(f["raw_mtime"])
            dt_crt = datetime.fromtimestamp(f["raw_ctime"])
            candidates = (dt_dl, dt_mod, dt_crt)

            is_match = False
            for dt_c in candidates:
                if date_filter["mode"] == "day":
                    if dt_c.day == date_filter["day"] and dt_c.month == date_filter["month"]:
                        if date_filter["year"] is None or dt_c.year == date_filter["year"]:
                            is_match = True
                            break
                elif date_filter["mode"] == "month":
                    if dt_c.month == date_filter["month"]:
                        if date_filter["year"] is None or dt_c.year == date_filter["year"]:
                            is_match = True
                            break

            if is_match:
                dt_show = datetime.fromtimestamp(f["mtime"])
                f["modified_time"] = dt_show.strftime("%H:%M:%S ngày %d/%m/%Y")
                f["time_ago"] = f"ngày {dt_show.strftime('%d/%m/%Y')}"
                matched_files.append(f)

        label = date_filter["label"]
        if not matched_files:
            # Gợi ý thêm vài file gần nhất để người dùng dễ đối chiếu
            recent_hints = []
            for rf in files[:3]:
                dt_r = datetime.fromtimestamp(rf["mtime"])
                recent_hints.append(f"• **{rf['name']}** ({rf['size_str']} — tải lúc {dt_r.strftime('%H:%M ngày %d/%m/%Y')})")
            hint_block = ("\n\n💡 *Một số tệp tải về gần nhất trong Downloads của bạn:*\n" + "\n".join(recent_hints)) if recent_hints else ""
            return {
                "success": True,
                "count": 0,
                "date_filter": label,
                "latest_file": None,
                "files": [],
                "message": f"📂 Không tìm thấy tệp nào trong thư mục Downloads được tải vào **{label}**.{hint_block}"
            }

        max_show = max(1, min(50, int(count or 20)))
        shown = matched_files[:max_show]
        lines = [f"📂 Tìm thấy **{len(matched_files)} tệp** trong thư mục Downloads được tải vào **{label}**:"]
        for idx, item in enumerate(shown, 1):
            lines.append(
                f"{idx}. **{item['name']}** ({item['size_str']}) — Tải lúc: {item['modified_time']}\n"
                f"   └ Đường dẫn: `{item['path']}`"
            )
        if len(matched_files) > max_show:
            lines.append(f"\n*(Và {len(matched_files) - max_show} tệp khác trong cùng {label})*")

        return {
            "success": True,
            "count": len(matched_files),
            "date_filter": label,
            "latest_file": shown[0],
            "files": shown,
            "message": "\n".join(lines)
        }

    # Mặc định: Lấy các tệp tải về gần nhất
    selected = files[:max(1, int(count or 5))]
    formatted_list = []
    for f in selected:
        dt = datetime.fromtimestamp(f["mtime"])
        diff_sec = max(0.0, now_ts - f["mtime"])
        if diff_sec < 60:
            time_ago = "vừa tải xong"
        elif diff_sec < 3600:
            time_ago = f"cách đây {int(diff_sec // 60)} phút"
        elif diff_sec < 86400:
            time_ago = f"cách đây {int(diff_sec // 3600)} giờ"
        else:
            time_ago = f"ngày {dt.strftime('%d/%m/%Y')}"

        f["modified_time"] = dt.strftime("%H:%M:%S ngày %d/%m/%Y")
        f["time_ago"] = time_ago
        formatted_list.append(f)

    latest = formatted_list[0]
    msg_lines = [
        f"📂 Tệp gần nhất được tải xuống máy tính:",
        f"• Tên tệp: **{latest['name']}**",
        f"• Dung lượng: {latest['size_str']}",
        f"• Thời gian tải: {latest['modified_time']} ({latest['time_ago']})",
        f"• Đường dẫn: `{latest['path']}`"
    ]
    if len(formatted_list) > 1:
        msg_lines.append("\nCác tệp tải về gần đây khác:")
        for idx, item in enumerate(formatted_list[1:], 2):
            msg_lines.append(f"  {idx}. {item['name']} ({item['size_str']}, {item['time_ago']})")

    return {
        "success": True,
        "count": len(formatted_list),
        "latest_file": latest,
        "files": formatted_list,
        "message": "\n".join(msg_lines)
    }


def resolve_file_fast_query(user_message: str) -> str:
    """
    Xử lý phản hồi tức thì (< 1ms) cho câu hỏi về file/tệp tải xuống:
      1. File tải gần nhất ('file gần nhất được tải xuống', 'file vừa tải về là gì')
      2. Các file được tải vào một ngày/tháng cụ thể ('file tải ngày 20/10', 'các file được tải vào ngày 20 tháng 10', 'file tải hôm qua')
    """
    if not user_message:
        return None

    s = user_message.strip().lower()
    has_file_or_dl_word = any(
        w in s for w in ("file", "tệp", "tep", "thư mục", "tải xuống", "tải về", "được tải", "tai xuong", "tai ve", "download", "downloads")
    )
    has_dl_intent = any(w in s for w in ("tải", "tai", "download", "downloads"))

    if has_file_or_dl_word and has_dl_intent:
        # 1. Kiểm tra xem người dùng có hỏi file tải vào một ngày/tháng cụ thể không (vd: 20/10, ngày 20 tháng 10, hôm qua)
        date_filter = _parse_download_date_filter(s)
        if date_filter:
            res = get_recent_downloads(count=20, date_query=s)
            return res.get("message", "Không thể lấy thông tin tệp tải về theo ngày.")

        # 2. Kiểm tra câu hỏi về file tải gần nhất / mới nhất
        is_recent_download = any(
            w in s for w in ("gần nhất", "gan nhat", "mới nhất", "moi nhat", "vừa tải", "vua tai", "gần đây", "gan day", "mới tải")
        )
        if is_recent_download:
            res = get_recent_downloads(count=3)
            return res.get("message", "Không thể lấy thông tin tệp tải về.")

    if "file vừa tải" in s or "tệp vừa tải" in s or "file mới tải" in s or "file gần nhất" in s:
        res = get_recent_downloads(count=3)
        return res.get("message", "Không thể lấy thông tin tệp tải về.")

    return None
