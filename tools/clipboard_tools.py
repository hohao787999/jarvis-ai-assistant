"""
Smart Clipboard Assistant for Jarvis Butler.
Extracts emails, phone numbers, links, cleans formatting, and generates Markdown tables.
"""
import ctypes
from ctypes import wintypes
import logging
import re
import time

logger = logging.getLogger("AI_Assistant")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040

# Cấu hình kiểu dữ liệu ctypes 64-bit chuẩn xác
user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.OpenClipboard.restype = wintypes.BOOL
user32.CloseClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.restype = wintypes.BOOL
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE

kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = wintypes.LPVOID
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalUnlock.restype = wintypes.BOOL


def _get_clipboard() -> str:
    for _ in range(5):
        if user32.OpenClipboard(None):
            try:
                h = user32.GetClipboardData(CF_UNICODETEXT)
                if h:
                    p = kernel32.GlobalLock(h)
                    if p:
                        try:
                            return ctypes.c_wchar_p(p).value or ""
                        finally:
                            kernel32.GlobalUnlock(h)
                return ""
            finally:
                user32.CloseClipboard()
        time.sleep(0.02)
    return ""


def _set_clipboard(text: str) -> bool:
    data = text.encode("utf-16le") + b"\x00\x00"
    for _ in range(5):
        if user32.OpenClipboard(None):
            try:
                user32.EmptyClipboard()
                h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE | GMEM_ZEROINIT, len(data))
                if h_mem:
                    ptr = kernel32.GlobalLock(h_mem)
                    if ptr:
                        ctypes.memmove(ptr, data, len(data))
                        kernel32.GlobalUnlock(h_mem)
                        user32.SetClipboardData(CF_UNICODETEXT, h_mem)
                        return True
            finally:
                user32.CloseClipboard()
        time.sleep(0.02)
    return False


def smart_clipboard(mode: str = "read", text_to_set: str = "") -> dict:
    """
    Công cụ xử lý Clipboard thông minh:
    - mode='read': Đọc nội dung hiện tại trong clipboard.
    - mode='clean': Dọn dẹp khoảng trắng thừa, ngắt dòng rác.
    - mode='to_markdown_table': Biến văn bản phân cách bằng dấu phẩy, tab hoặc gạch đứng thành bảng Markdown.
    - mode='extract_contacts': Trích xuất danh sách email và số điện thoại.
    - mode='extract_links': Trích xuất danh sách tất cả các đường link URL.
    - mode='set': Ghi nội dung mới vào clipboard (cần text_to_set).
    """
    m = mode.strip().lower()

    if m == "set":
        if not text_to_set:
            return {"success": False, "error": "Thiếu nội dung text_to_set để ghi vào clipboard."}
        ok = _set_clipboard(text_to_set)
        return {
            "success": ok,
            "message": "Đã sao chép nội dung mới vào Clipboard." if ok else "Không thể ghi Clipboard."
        }

    clip_text = text_to_set if (text_to_set and text_to_set.strip()) else _get_clipboard()
    if not clip_text or not clip_text.strip():
        return {"success": False, "error": "Clipboard hiện đang trống."}

    clip_text = clip_text.strip()

    if m == "read":
        preview = (clip_text[:300] + "...") if len(clip_text) > 300 else clip_text
        return {
            "success": True,
            "mode": "read",
            "length": len(clip_text),
            "content": clip_text,
            "clipboard_text": clip_text,
            "message": f"Nội dung Clipboard ({len(clip_text)} ký tự):\n{preview}"
        }

    if m == "clean":
        # Chuẩn hóa khoảng trắng từng dòng và dòng trống liên tiếp
        lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in clip_text.splitlines()]
        cleaned = re.sub(r'\n{3,}', '\n\n', "\n".join(lines)).strip()
        _set_clipboard(cleaned)
        return {
            "success": True,
            "mode": "clean",
            "cleaned": cleaned,
            "result": cleaned,
            "message": "Đã chuẩn hóa và làm sạch văn bản trong Clipboard thành công!"
        }

    if m == "extract_contacts":
        emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', clip_text)
        phones = re.findall(r'(?:\+?84|0)(?:[3|5|7|8|9])[0-9]{8}\b', clip_text)
        emails = list(dict.fromkeys(emails))
        phones = list(dict.fromkeys(phones))
        return {
            "success": True,
            "emails": emails,
            "phones": phones,
            "result": {"emails": emails, "phones": phones},
            "message": f"Tìm thấy {len(emails)} email và {len(phones)} số điện thoại trong Clipboard."
        }

    if m == "extract_links":
        urls = re.findall(r'https?://[^\s<>"]+|www\.[^\s<>"]+', clip_text)
        urls = list(dict.fromkeys(urls))
        return {
            "success": True,
            "urls": urls,
            "result": urls,
            "count": len(urls),
            "message": f"Tìm thấy {len(urls)} đường dẫn URL trong Clipboard."
        }

    if m in ("to_markdown_table", "table"):
        lines = [line.strip() for line in clip_text.splitlines() if line.strip()]
        if not lines:
            return {"success": False, "error": "Không có dữ liệu dạng dòng để tạo bảng."}

        # Nhận diện phân cách: tab, phẩy, hoặc |
        delimiter = "\t" if "\t" in lines[0] else ("," if "," in lines[0] else "|")
        table_rows = []
        for line in lines:
            parts = [p.strip() for p in line.split(delimiter) if p.strip() or delimiter != "|"]
            if parts:
                table_rows.append(parts)

        if not table_rows:
            return {"success": False, "error": "Không nhận diện được cấu trúc bảng."}

        max_cols = max(len(r) for r in table_rows)
        # Bổ sung cột còn thiếu
        for r in table_rows:
            while len(r) < max_cols:
                r.append("")

        header = "| " + " | ".join(table_rows[0]) + " |"
        separator = "| " + " | ".join(["---"] * max_cols) + " |"
        body = ["| " + " | ".join(r) + " |" for r in table_rows[1:]]

        md_table = "\n".join([header, separator] + body)
        _set_clipboard(md_table)
        return {
            "success": True,
            "table": md_table,
            "result": md_table,
            "message": "Đã chuyển đổi văn bản thành bảng Markdown và ghi ngược vào Clipboard!"
        }

    return {"success": False, "error": f"Mode '{mode}' không hợp lệ. Hãy chọn: read, clean, extract_contacts, extract_links, to_markdown_table."}
