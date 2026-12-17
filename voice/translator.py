"""
Module dịch thuật và hiển thị cửa sổ popup nổi cho Jarvis Reader.
Hỗ trợ dịch tự động đa ngôn ngữ sang tiếng Việt bằng phím F10.
"""
import ctypes
from ctypes import wintypes
import json
import logging
from pathlib import Path
import threading
import time
import tkinter as tk
from tkinter import scrolledtext
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "translator.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("JarvisTranslator")
logger.setLevel(logging.INFO)
if not logger.handlers:
    fh = logging.FileHandler(str(LOG_FILE), encoding="utf-8")
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s"))
    logger.addHandler(fh)

LANG_MAP = {
    "en": "Tiếng Anh",
    "zh-CN": "Tiếng Trung",
    "zh": "Tiếng Trung",
    "ja": "Tiếng Nhật",
    "ko": "Tiếng Hàn",
    "fr": "Tiếng Pháp",
    "de": "Tiếng Đức",
    "ru": "Tiếng Nga",
    "es": "Tiếng Tây Ban Nha",
    "th": "Tiếng Thái",
    "vi": "Tiếng Việt",
}

BG = "#0f172a"          # Slate 900
PANEL = "#1e293b"       # Slate 800
BORDER = "#334155"      # Slate 700
TEXT_MAIN = "#f8fafc"   # Slate 50
TEXT_MUTED = "#94a3b8"  # Slate 400
ACCENT = "#38bdf8"      # Sky 400
ACCENT_GREEN = "#4ade80"


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def get_mouse_position():
    pt = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def translate_to_vietnamese(text: str) -> dict:
    """
    Dịch chuỗi văn bản bất kỳ sang tiếng Việt.
    Ưu tiên Google Translate API (nhanh < 150ms), fallback Ollama nếu mất mạng.
    """
    if not text or not text.strip():
        return {"success": False, "error": "Văn bản rỗng."}

    text = text.strip()
    logger.info(f"Bắt đầu dịch văn bản ({len(text)} ký tự): '{text[:40]}'...")

    # 1. Thử dịch qua Google Translate API endpoint (miễn phí, siêu nhanh)
    try:
        url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=vi&dt=t&q=" + urllib.parse.quote(text)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            translated = "".join([item[0] for item in data[0] if item and item[0]])
            src_lang = data[2] if len(data) > 2 else "auto"
            logger.info(f"Dịch online thành công [nguồn: {src_lang}]: '{translated[:40]}'")
            return {
                "success": True,
                "original": text,
                "translated": translated,
                "source_lang": src_lang,
                "source_lang_name": LANG_MAP.get(src_lang, src_lang.upper()),
                "engine": "google"
            }
    except Exception as exc:
        logger.warning(f"Google Translate không phản hồi: {exc}. Đang thử fallback Ollama...")

    # 2. Fallback sang Ollama offline cục bộ nếu mất mạng
    try:
        req_body = json.dumps({
            "model": "qwen3:4b-q4_K_M",
            "prompt": f"Hãy dịch chính xác đoạn văn bản sau sang tiếng Việt. Chỉ trả về kết quả dịch tiếng Việt, không giải thích gì thêm:\n{text}",
            "stream": False
        }).encode("utf-8")
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=req_body,
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            res_json = json.loads(resp.read().decode("utf-8"))
            translated = res_json.get("response", "").strip()
            if translated:
                logger.info(f"Dịch offline Ollama thành công: '{translated[:40]}'")
                return {
                    "success": True,
                    "original": text,
                    "translated": translated,
                    "source_lang": "auto",
                    "source_lang_name": "Tự động",
                    "engine": "ollama"
                }
    except Exception as exc:
        logger.error(f"Fallback Ollama thất bại: {exc}")

    return {
        "success": False,
        "original": text,
        "translated": "Không thể kết nối dịch thuật (vui lòng kiểm tra Internet hoặc khởi động Ollama).",
        "source_lang": "unknown",
        "source_lang_name": "Không xác định",
        "engine": "none"
    }


class TranslationPopup:
    """Cửa sổ nổi hiển thị kết quả dịch thuật nhỏ gọn, hiện đại."""

    _active_lock = threading.Lock()
    _active_popup = None

    def __init__(self, original_text: str, *, is_empty: bool = False, clipboard_fallback: str = ""):
        self.original_text = original_text or ""
        self.is_empty = is_empty
        self.clipboard_fallback = (clipboard_fallback or "").strip()
        self.root = None
        self._drag_start_x = 0
        self._drag_start_y = 0

    @classmethod
    def _close_existing(cls):
        with cls._active_lock:
            prev = cls._active_popup
            cls._active_popup = None
        if prev is not None and prev.root is not None:
            try:
                prev.root.after(0, prev.root.destroy)
            except Exception:
                pass

    def show(self):
        TranslationPopup._close_existing()
        with TranslationPopup._active_lock:
            TranslationPopup._active_popup = self
        # Chạy trong luồng riêng để không chặn caller
        threading.Thread(target=self._run_ui, daemon=True, name="trans-popup").start()

    def _run_ui(self):
        root = tk.Tk()
        self.root = root
        root.title("Jarvis Translation")
        root.overrideredirect(True)          # Không viền cửa sổ chuẩn, dùng viền custom
        root.attributes("-topmost", True)      # Luôn nổi trên các cửa sổ khác
        root.configure(bg=BORDER)

        # Tính toán vị trí hiển thị gần chuột
        mx, my = get_mouse_position()
        w, h = 440, 270
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()

        # Đặt cửa sổ cách chuột 15px, tránh tràn màn hình
        x = mx + 15
        y = my + 15
        if x + w > sw - 20:
            x = max(10, mx - w - 10)
        if y + h > sh - 30:
            y = max(10, my - h - 10)

        root.geometry(f"{w}x{h}+{x}+{y}")

        # Khung chứa chính với viền bo đẹp
        main_frame = tk.Frame(root, bg=BG, highlightthickness=1, highlightbackground=BORDER)
        main_frame.pack(fill="both", expand=True, padx=1, pady=1)

        # 1. Thanh tiêu đề (Header bar) - cho phép kéo thả
        header = tk.Frame(main_frame, bg=PANEL, height=36)
        header.pack(fill="x", side="top")
        header.bind("<ButtonPress-1>", self._start_drag)
        header.bind("<B1-Motion>", self._on_drag)

        title_lbl = tk.Label(header, text="🌐 Dịch sang Tiếng Việt", font=("Segoe UI", 10, "bold"), bg=PANEL, fg=TEXT_MAIN)
        title_lbl.pack(side="left", padx=(12, 6), pady=6)
        title_lbl.bind("<ButtonPress-1>", self._start_drag)
        title_lbl.bind("<B1-Motion>", self._on_drag)

        badge_text = "Hướng dẫn" if self.is_empty else "Đang dịch..."
        self.lang_badge = tk.Label(header, text=badge_text, font=("Segoe UI", 8), bg=BG, fg=ACCENT, padx=6, pady=1)
        self.lang_badge.pack(side="left", pady=6)

        close_btn = tk.Button(header, text="✕", font=("Segoe UI", 10), bg=PANEL, fg=TEXT_MUTED,
                              activebackground="#ef4444", activeforeground="#ffffff",
                              bd=0, relief="flat", cursor="hand2", padx=10, pady=4, command=self._close)
        close_btn.pack(side="right")

        # 2. Khung nội dung dịch
        content_frame = tk.Frame(main_frame, bg=BG)
        content_frame.pack(fill="both", expand=True, padx=12, pady=(10, 8))

        # Văn bản tiếng Việt đã dịch
        self.trans_text = scrolledtext.ScrolledText(
            content_frame,
            wrap="word",
            font=("Segoe UI", 11),
            bg="#131e31",
            fg=TEXT_MAIN,
            insertbackground=TEXT_MAIN,
            bd=0,
            padx=10,
            pady=8,
            height=5,
            relief="flat"
        )
        self.trans_text.pack(fill="both", expand=True)
        if self.is_empty:
            self.trans_text.insert(
                "1.0",
                "Chưa có chữ nào được bôi đen.\nHãy bôi đen đoạn văn bản ngoại ngữ cần dịch (hoặc bấm Ctrl+C) rồi nhấn F10."
            )
            self.trans_text.configure(state="disabled")
        else:
            self.trans_text.insert("1.0", "⏳ Đang dịch văn bản, vui lòng đợi giây lát...")
            self.trans_text.configure(state="disabled")

        # Văn bản gốc (nhỏ hơn, hiển thị ngữ cảnh)
        orig_container = tk.Frame(main_frame, bg=BG)
        orig_container.pack(fill="x", padx=12, pady=(0, 8))

        orig_src = self.clipboard_fallback if self.is_empty else self.original_text
        orig_preview = orig_src.replace("\n", " ").strip()
        if len(orig_preview) > 65:
            orig_preview = orig_preview[:62] + "..."
        orig_caption = f"Clipboard hiện có: “{orig_preview}”" if (self.is_empty and orig_preview) else (f"Gốc: “{orig_preview}”" if orig_preview else "Chưa có văn bản được chọn")
        self.orig_lbl = tk.Label(orig_container, text=orig_caption, font=("Segoe UI", 9, "italic"), bg=BG, fg=TEXT_MUTED, anchor="w")
        self.orig_lbl.pack(fill="x")

        # 3. Thanh chân trang (Footer bar)
        footer = tk.Frame(main_frame, bg=BG)
        footer.pack(fill="x", side="bottom", padx=12, pady=(0, 10))

        self.copy_btn = tk.Button(
            footer,
            text="📋 Sao chép bản dịch",
            font=("Segoe UI", 9, "bold"),
            bg=PANEL,
            fg=ACCENT,
            activebackground=BORDER,
            activeforeground=TEXT_MAIN,
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=self._copy_translation
        )
        self.copy_btn.pack(side="left")

        if self.is_empty and self.clipboard_fallback:
            self.clip_btn = tk.Button(
                footer,
                text="📋 Dịch từ Clipboard",
                font=("Segoe UI", 9, "bold"),
                bg=ACCENT,
                fg="#0f172a",
                activebackground=ACCENT_GREEN,
                activeforeground="#0f172a",
                bd=0,
                relief="flat",
                cursor="hand2",
                padx=10,
                pady=4,
                command=self._translate_clipboard
            )
            self.clip_btn.pack(side="left", padx=(6, 0))

        esc_hint = tk.Label(footer, text="Nhấn Esc để đóng", font=("Segoe UI", 9), bg=BG, fg=TEXT_MUTED)
        esc_hint.pack(side="right", padx=(0, 4))

        # Phím tắt đóng cửa sổ
        root.bind("<Escape>", lambda e: self._close())

        # Bắt đầu dịch ngầm và cập nhật UI khi có kết quả
        if not self.is_empty:
            threading.Thread(target=self._fetch_translation, daemon=True).start()

        try:
            root.mainloop()
        finally:
            with TranslationPopup._active_lock:
                if TranslationPopup._active_popup is self:
                    TranslationPopup._active_popup = None
            self.root = None

    def _close(self):
        if self.root:
            try:
                self.root.destroy()
            except Exception:
                pass

    def _translate_clipboard(self):
        if not self.clipboard_fallback or not self.root:
            return
        self.original_text = self.clipboard_fallback
        self.is_empty = False
        self.lang_badge.configure(text="Đang dịch...", fg=ACCENT)
        self.trans_text.configure(state="normal")
        self.trans_text.delete("1.0", "end")
        self.trans_text.insert("1.0", "⏳ Đang dịch văn bản trong Clipboard...")
        self.trans_text.configure(state="disabled")
        if hasattr(self, "clip_btn") and self.clip_btn:
            self.clip_btn.pack_forget()
        threading.Thread(target=self._fetch_translation, daemon=True).start()

    def _start_drag(self, event):
        self._drag_start_x = event.x
        self._drag_start_y = event.y

    def _on_drag(self, event):
        if not self.root:
            return
        dx = event.x - self._drag_start_x
        dy = event.y - self._drag_start_y
        x = self.root.winfo_x() + dx
        y = self.root.winfo_y() + dy
        self.root.geometry(f"+{x}+{y}")

    def _fetch_translation(self):
        res = translate_to_vietnamese(self.original_text)
        root = self.root
        if not root:
            return

        def _update():
            if not self.root or not self.trans_text:
                return
            translated = res.get("translated", "")
            src_name = res.get("source_lang_name", "Tự động")

            self.lang_badge.configure(text=f"{src_name} ➔ Tiếng Việt", fg=ACCENT_GREEN)
            self.trans_text.configure(state="normal")
            self.trans_text.delete("1.0", "end")
            self.trans_text.insert("1.0", translated)
            self.trans_text.configure(state="normal")  # Để người dùng có thể bôi đen copy

        try:
            root.after(0, _update)
        except Exception:
            pass

    def _copy_translation(self):
        if not self.trans_text or not self.root:
            return
        content = self.trans_text.get("1.0", "end-1c").strip()
        if content:
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.copy_btn.configure(text="✓ Đã sao chép!", fg=ACCENT_GREEN)
            self.root.after(1500, lambda: self.copy_btn.configure(text="📋 Sao chép bản dịch", fg=ACCENT) if self.copy_btn else None)


def show_translation_popup(text: str, clipboard_fallback: str = ""):
    """Mở cửa sổ popup dịch thuật cho văn bản được chọn (không dịch chuỗi thông báo lỗi khi rỗng)."""
    cleaned = (text or "").strip()
    if not cleaned:
        popup = TranslationPopup("", is_empty=True, clipboard_fallback=clipboard_fallback)
    else:
        popup = TranslationPopup(cleaned, is_empty=False)
    popup.show()
    return popup
