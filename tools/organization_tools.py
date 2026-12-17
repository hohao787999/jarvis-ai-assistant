"""
Folder organization and batch file processing for Jarvis Butler.
Enables smart sorting of Downloads folder, batch renaming, and zip archive operations.
"""
from datetime import datetime
import logging
import os
from pathlib import Path
import shutil
import zipfile

logger = logging.getLogger("AI_Assistant")

EXT_CATEGORIES = {
    "Tài liệu": {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".csv", ".epub"},
    "Hình ảnh": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico", ".psd"},
    "Video & Âm thanh": {".mp4", ".mkv", ".avi", ".mov", ".flv", ".mp3", ".wav", ".aac", ".flac", ".m4a"},
    "Bộ cài đặt": {".exe", ".msi", ".iso", ".apk"},
    "Tệp nén": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Mã nguồn": {".py", ".json", ".js", ".html", ".css", ".cpp", ".java", ".sql", ".sh", ".bat", ".ps1"},
}


def _resolve_folder(path_or_keyword: str) -> Path:
    p = path_or_keyword.strip()
    p_lower = p.lower()
    user_home = Path.home()

    if p_lower in ("downloads", "tải về", "tai ve", "download"):
        return user_home / "Downloads"
    if p_lower in ("desktop", "màn hình", "man hinh"):
        return user_home / "Desktop"
    if p_lower in ("documents", "tài liệu", "tai lieu"):
        return user_home / "Documents"

    return Path(p)


def organize_folder(folder_path: str = "Downloads") -> dict:
    """
    Tự động phân loại và dọn dẹp các tệp trong thư mục (mặc định là Downloads) vào các thư mục con ngăn nắp:
    'Tài liệu', 'Hình ảnh', 'Video & Âm thanh', 'Bộ cài đặt', 'Tệp nén', 'Mã nguồn'.
    Tuyệt đối không ghi đè dữ liệu.
    Quyền: CONFIRM (yêu cầu người dùng xác nhận).
    """
    target_dir = _resolve_folder(folder_path)
    if not target_dir.exists() or not target_dir.is_dir():
        return {"success": False, "error": f"Thư mục '{folder_path}' không tồn tại."}

    moved_count = 0
    details = {}

    try:
        for item in target_dir.iterdir():
            # Chỉ phân loại các file lẻ ở tầng gốc, không di chuyển thư mục
            if not item.is_file():
                continue

            ext = item.suffix.lower()
            matched_category = None
            for cat, exts in EXT_CATEGORIES.items():
                if ext in exts:
                    matched_category = cat
                    break

            if not matched_category:
                matched_category = "Khác"

            cat_dir = target_dir / matched_category
            cat_dir.mkdir(parents=True, exist_ok=True)

            dest_path = cat_dir / item.name
            # Tránh ghi đè nếu trùng tên
            counter = 1
            while dest_path.exists():
                dest_path = cat_dir / f"{item.stem}_{counter}{item.suffix}"
                counter += 1

            shutil.move(str(item), str(dest_path))
            moved_count += 1
            details[matched_category] = details.get(matched_category, 0) + 1

        summary_lines = [f"• {cat}: {count} tệp" for cat, count in details.items()]
        msg = (
            f"🧹 Đã sắp xếp ngăn nắp {moved_count} tệp trong thư mục '{target_dir.name}':\n"
            + "\n".join(summary_lines)
        )
        logger.info("organize_folder path=%s moved=%d", str(target_dir), moved_count)
        return {
            "success": True,
            "folder": str(target_dir),
            "total_moved": moved_count,
            "details": details,
            "message": msg
        }
    except Exception as exc:
        logger.error("Lỗi dọn dẹp thư mục: %s", exc)
        return {"success": False, "error": f"Lỗi trong quá trình dọn dẹp: {exc}"}


def batch_rename_files(folder_path: str, prefix: str = "", add_date: bool = False) -> dict:
    """
    Đổi tên hàng loạt tệp trong thư mục theo thứ tự chuẩn hóa (prefix_1, prefix_2...) kèm ngày tháng nếu muốn.
    Quyền: CONFIRM (yêu cầu người dùng xác nhận).
    """
    target_dir = _resolve_folder(folder_path)
    if not target_dir.exists() or not target_dir.is_dir():
        return {"success": False, "error": f"Thư mục '{folder_path}' không tồn tại."}

    date_str = datetime.now().strftime("%Y%m%d_") if add_date else ""
    pref = prefix.strip() + "_" if prefix.strip() else ""

    files = [f for f in target_dir.iterdir() if f.is_file()]
    if not files:
        return {"success": False, "error": "Thư mục không có tệp nào để đổi tên."}

    renamed = []
    try:
        for idx, f in enumerate(files, 1):
            new_name = f"{date_str}{pref}{idx:03d}{f.suffix.lower()}"
            new_path = target_dir / new_name
            if not new_path.exists():
                f.rename(new_path)
                renamed.append(f"{f.name} ➔ {new_name}")

        msg = f"Đã đổi tên thành công {len(renamed)}/{len(files)} tệp trong '{target_dir.name}'."
        return {
            "success": True,
            "count": len(renamed),
            "renamed": renamed[:10],
            "message": msg
        }
    except Exception as exc:
        return {"success": False, "error": f"Lỗi đổi tên tệp: {exc}"}


def archive_files(action: str, path: str, output_path: str = "") -> dict:
    """
    Nén hoặc giải nén tệp/thư mục định dạng ZIP.
    action: 'compress' (nén) hoặc 'extract' (giải nén)
    Quyền: CONFIRM (yêu cầu người dùng xác nhận).
    """
    act = action.strip().lower()
    target = Path(path.strip())
    if not target.exists():
        return {"success": False, "error": f"Đường dẫn '{path}' không tồn tại."}

    try:
        if act in ("compress", "nén", "zip"):
            out = Path(output_path.strip()) if output_path else target.parent / f"{target.stem}.zip"
            with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zf:
                if target.is_file():
                    zf.write(target, target.name)
                else:
                    for root, _, files in os.walk(str(target)):
                        for f in files:
                            full = os.path.join(root, f)
                            rel = os.path.relpath(full, str(target))
                            zf.write(full, rel)
            return {
                "success": True,
                "action": "compress",
                "output_file": str(out),
                "message": f"Đã nén thành công thành tệp '{out.name}' ({round(out.stat().st_size / 1024, 1)} KB)."
            }

        elif act in ("extract", "giải nén", "unzip"):
            if not target.is_file() or target.suffix.lower() != ".zip":
                return {"success": False, "error": "Chỉ hỗ trợ giải nén tệp định dạng .zip."}
            out_dir = Path(output_path.strip()) if output_path else target.parent / target.stem
            out_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(target, 'r') as zf:
                zf.extractall(out_dir)
            return {
                "success": True,
                "action": "extract",
                "output_dir": str(out_dir),
                "message": f"Đã giải nén tệp '{target.name}' vào thư mục '{out_dir.name}'."
            }

        return {"success": False, "error": f"Hành động '{action}' không hợp lệ. Hãy chọn: compress hoặc extract."}
    except Exception as exc:
        return {"success": False, "error": f"Lỗi xử lý file nén: {exc}"}
