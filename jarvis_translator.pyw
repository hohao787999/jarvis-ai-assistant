"""
Jarvis Translator — Dịch văn bản bôi đen sang tiếng Việt (F10).
Hiện popup cửa sổ nổi gần chuột, hoàn toàn im lặng (không phát âm thanh).
Chạy ngầm trong khay hệ thống (system tray).
"""
import ctypes
from ctypes import wintypes
import json
import logging
from pathlib import Path
import sys
import threading
import time
import tkinter as tk
from tkinter import scrolledtext
import urllib.parse
import urllib.request

# ── Đường dẫn gốc ──────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ── Logging ─────────────────────────────────────────────────────
logging.basicConfig(
    filename=str(LOG_DIR / "translator.log"),
    encoding="utf-8",
    format="[%(asctime)s] %(levelname)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("Translator")

# ── Win32 API ───────────────────────────────────────────────────
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.OpenClipboard.restype = wintypes.BOOL
user32.CloseClipboard.argtypes = []
user32.CloseClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.argtypes = []
user32.EmptyClipboard.restype = wintypes.BOOL
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = wintypes.SHORT
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
user32.PeekMessageW.restype = wintypes.BOOL
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL

kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = wintypes.LPVOID
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040
VK_F10 = 0x79
MOD_NOREPEAT = 0x4000
HOTKEY_ID = 2
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
VK_CONTROL = 0x11
VK_C = 0x43

# ── Màu sắc giao diện ──────────────────────────────────────────
BG = "#0f172a"
PANEL = "#1e293b"
BORDER = "#334155"
TEXT_MAIN = "#f8fafc"
TEXT_MUTED = "#94a3b8"
ACCENT = "#38bdf8"
ACCENT_GREEN = "#4ade80"

LANG_MAP = {
    "en": "Tiếng Anh", "zh-CN": "Tiếng Trung", "zh": "Tiếng Trung",
    "ja": "Tiếng Nhật", "ko": "Tiếng Hàn", "fr": "Tiếng Pháp",
    "de": "Tiếng Đức", "ru": "Tiếng Nga", "es": "Tiếng Tây Ban Nha",
    "th": "Tiếng Thái", "vi": "Tiếng Việt",
}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT


def send_ctrl_c():
    """Gửi Ctrl+C chuẩn 64-bit (sizeof(INPUT)=40) kèm fallback keybd_event."""
    inputs = (INPUT * 4)()
    for i, (vk, flags) in enumerate([
        (VK_CONTROL, 0), (VK_C, 0),
        (VK_C, KEYEVENTF_KEYUP), (VK_CONTROL, KEYEVENTF_KEYUP),
    ]):
        inputs[i].type = INPUT_KEYBOARD
        inputs[i].u.ki.wVk = vk
        inputs[i].u.ki.dwFlags = flags
    sent = user32.SendInput(4, inputs, ctypes.sizeof(INPUT))
    if sent != 4:
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        time.sleep(0.015)
        user32.keybd_event(VK_C, 0, 0, 0)
        time.sleep(0.025)
        user32.keybd_event(VK_C, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.015)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)


def get_clipboard() -> str:
    """Đọc text Unicode từ clipboard."""
    for _ in range(6):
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


def set_clipboard(text: str) -> bool:
    """Ghi chuỗi Unicode vào clipboard."""
    if text is None:
        return False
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


def capture_selection_with_fallback(timeout: float = 0.5) -> tuple[str, str]:
    """Lấy (selected_text, previous_clipboard) an toàn với SendInput 40-byte và phục hồi clipboard."""
    old_clipboard = get_clipboard()

    watched_vks = (0x12, 0x11, 0x10, 0x5B, 0x5C, 0x78, 0x79)
    deadline_keys = time.monotonic() + 0.40
    while time.monotonic() < deadline_keys:
        if not any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in watched_vks):
            break
        time.sleep(0.015)

    for vk in (0x12, 0x11, 0x10, 0x5B, 0x5C):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.025)

    for _ in range(5):
        if user32.OpenClipboard(None):
            try:
                user32.EmptyClipboard()
                break
            finally:
                user32.CloseClipboard()
        time.sleep(0.01)

    send_ctrl_c()

    deadline = time.monotonic() + timeout
    selected_text = ""
    while time.monotonic() < deadline:
        text = get_clipboard()
        if text and text.strip():
            selected_text = text.strip()
            break
        time.sleep(0.025)

    if old_clipboard and old_clipboard != selected_text:
        time.sleep(0.05)
        set_clipboard(old_clipboard)

    return selected_text, old_clipboard.strip()


def get_selected_text(timeout: float = 0.5) -> str:
    """Lấy văn bản đang bôi đen bằng cách chờ nhả phím, gửi Ctrl+C 40-byte và poll clipboard."""
    selected, _ = capture_selection_with_fallback(timeout=timeout)
    return selected


def get_mouse_pos():
    """Lấy tọa độ chuột hiện tại."""
    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


# ── Dịch thuật ──────────────────────────────────────────────────

def translate(text: str) -> dict:
    """Dịch text sang tiếng Việt qua Google Translate, fallback Ollama."""
    if not text or not text.strip():
        return {"ok": False, "error": "Văn bản rỗng."}

    text = text.strip()

    # 1. Google Translate (miễn phí, nhanh < 200ms)
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            "?client=gtx&sl=auto&tl=vi&dt=t&q=" + urllib.parse.quote(text)
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(seg[0] for seg in data[0] if seg and seg[0])
            src = data[2] if len(data) > 2 else "auto"
            return {
                "ok": True,
                "translated": translated,
                "src": src,
                "src_name": LANG_MAP.get(src, src.upper()),
                "engine": "google",
            }
    except Exception as exc:
        log.warning("Google Translate lỗi: %s", exc)

    # 2. Ollama offline
    try:
        body = json.dumps({
            "model": "qwen3:4b-q4_K_M",
            "prompt": f"Dịch chính xác sang tiếng Việt, chỉ trả kết quả dịch:\n{text}",
            "stream": False,
        }).encode()
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            t = res.get("response", "").strip()
            if t:
                return {"ok": True, "translated": t, "src": "auto", "src_name": "Tự động", "engine": "ollama"}
    except Exception as exc:
        log.error("Ollama lỗi: %s", exc)

    return {"ok": False, "translated": "Không thể dịch. Kiểm tra kết nối mạng.", "src": "?", "src_name": "?", "engine": "none"}


# ── Popup dịch thuật ────────────────────────────────────────────

class TranslationPopup:
    """Cửa sổ nổi hiện kết quả dịch gần vị trí chuột."""

    _active_lock = threading.Lock()
    _active_popup = None

    def __init__(self, original: str, *, is_empty: bool = False, clipboard_fallback: str = ""):
        self.original = original or ""
        self.is_empty = is_empty
        self.clipboard_fallback = (clipboard_fallback or "").strip()
        self.root = None
        self._dx = 0
        self._dy = 0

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
        threading.Thread(target=self._build, daemon=True).start()

    def _build(self):
        root = tk.Tk()
        self.root = root
        root.title("Jarvis Translation")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BORDER)

        mx, my = get_mouse_pos()
        w, h = 450, 280
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = min(mx + 15, sw - w - 20)
        y = min(my + 15, sh - h - 30)
        x = max(10, x)
        y = max(10, y)
        root.geometry(f"{w}x{h}+{x}+{y}")

        main = tk.Frame(root, bg=BG, highlightthickness=1, highlightbackground=BORDER)
        main.pack(fill="both", expand=True, padx=1, pady=1)

        # Header — kéo thả được
        header = tk.Frame(main, bg=PANEL, height=36)
        header.pack(fill="x")
        header.bind("<ButtonPress-1>", self._drag_start)
        header.bind("<B1-Motion>", self._drag_move)

        lbl = tk.Label(header, text="🌐 Dịch sang Tiếng Việt", font=("Segoe UI", 10, "bold"), bg=PANEL, fg=TEXT_MAIN)
        lbl.pack(side="left", padx=(12, 6), pady=6)
        lbl.bind("<ButtonPress-1>", self._drag_start)
        lbl.bind("<B1-Motion>", self._drag_move)

        badge_text = "Hướng dẫn" if self.is_empty else "Đang dịch..."
        self.badge = tk.Label(header, text=badge_text, font=("Segoe UI", 8), bg=BG, fg=ACCENT, padx=6, pady=1)
        self.badge.pack(side="left", pady=6)

        tk.Button(
            header, text="✕", font=("Segoe UI", 10), bg=PANEL, fg=TEXT_MUTED,
            activebackground="#ef4444", activeforeground="#ffffff",
            bd=0, relief="flat", cursor="hand2", padx=10, pady=4, command=self._close,
        ).pack(side="right")

        # Nội dung dịch
        content = tk.Frame(main, bg=BG)
        content.pack(fill="both", expand=True, padx=12, pady=(10, 8))

        self.text_box = scrolledtext.ScrolledText(
            content, wrap="word", font=("Segoe UI", 11),
            bg="#131e31", fg=TEXT_MAIN, insertbackground=TEXT_MAIN,
            bd=0, padx=10, pady=8, height=5, relief="flat",
        )
        self.text_box.pack(fill="both", expand=True)

        if self.is_empty:
            self.text_box.insert(
                "1.0",
                "Chưa bắt được đoạn chữ đang bôi đen.\nHãy bôi đen văn bản ngoại ngữ (hoặc bấm Ctrl+C) rồi nhấn F10."
            )
            self.text_box.configure(state="disabled")
        else:
            self.text_box.insert("1.0", "⏳ Đang dịch...")
            self.text_box.configure(state="disabled")

        # Văn bản gốc
        orig_source = self.clipboard_fallback if self.is_empty else self.original
        preview = orig_source.replace("\n", " ").strip()
        if len(preview) > 65:
            preview = preview[:62] + "..."
        orig_caption = f'Clipboard hiện có: "{preview}"' if (self.is_empty and preview) else (f'Gốc: "{preview}"' if preview else "Chưa có văn bản được chọn")
        self.orig_label = tk.Label(main, text=orig_caption, font=("Segoe UI", 9, "italic"), bg=BG, fg=TEXT_MUTED, anchor="w")
        self.orig_label.pack(fill="x", padx=12, pady=(0, 8))

        # Footer
        footer = tk.Frame(main, bg=BG)
        footer.pack(fill="x", side="bottom", padx=12, pady=(0, 10))

        self.copy_btn = tk.Button(
            footer, text="📋 Sao chép bản dịch", font=("Segoe UI", 9, "bold"),
            bg=PANEL, fg=ACCENT, activebackground=BORDER, activeforeground=TEXT_MAIN,
            bd=0, relief="flat", cursor="hand2", padx=10, pady=4, command=self._copy,
        )
        self.copy_btn.pack(side="left")

        if self.is_empty and self.clipboard_fallback:
            self.clip_btn = tk.Button(
                footer, text="📋 Dịch từ Clipboard", font=("Segoe UI", 9, "bold"),
                bg=ACCENT, fg="#0f172a", activebackground=ACCENT_GREEN, activeforeground="#0f172a",
                bd=0, relief="flat", cursor="hand2", padx=10, pady=4, command=self._translate_clipboard,
            )
            self.clip_btn.pack(side="left", padx=(6, 0))
        else:
            self.speak_btn = tk.Button(
                footer, text="🔊 Đọc bản dịch", font=("Segoe UI", 9, "bold"),
                bg=PANEL, fg=ACCENT_GREEN, activebackground=BORDER, activeforeground=TEXT_MAIN,
                bd=0, relief="flat", cursor="hand2", padx=10, pady=4, command=self._speak_translation,
            )
            self.speak_btn.pack(side="left", padx=(6, 0))

        tk.Label(footer, text="Nhấn Esc để đóng", font=("Segoe UI", 9), bg=BG, fg=TEXT_MUTED).pack(side="right")

        root.bind("<Escape>", lambda e: self._close())

        if not self.is_empty:
            threading.Thread(target=self._fetch, daemon=True).start()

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

    def _drag_start(self, e):
        self._dx, self._dy = e.x, e.y

    def _drag_move(self, e):
        if self.root:
            self.root.geometry(f"+{self.root.winfo_x() + e.x - self._dx}+{self.root.winfo_y() + e.y - self._dy}")

    def _translate_clipboard(self):
        if not self.clipboard_fallback or not self.root:
            return
        self.original = self.clipboard_fallback
        self.is_empty = False
        self.badge.configure(text="Đang dịch...", fg=ACCENT)
        self.text_box.configure(state="normal")
        self.text_box.delete("1.0", "end")
        self.text_box.insert("1.0", "⏳ Đang dịch văn bản trong Clipboard...")
        self.text_box.configure(state="disabled")
        if hasattr(self, "clip_btn") and self.clip_btn:
            self.clip_btn.pack_forget()
        threading.Thread(target=self._fetch, daemon=True).start()

    def _speak_translation(self):
        if not self.root:
            return
        content = self.text_box.get("1.0", "end-1c").strip()
        if not content or content.startswith("⏳"):
            return
        def _run_tts():
            try:
                from voice.text_to_speech import speak
                speak(content, timeout=60)
            except Exception as exc:
                log.warning("Lỗi đọc bản dịch: %s", exc)
        threading.Thread(target=_run_tts, daemon=True).start()

    def _fetch(self):
        res = translate(self.original)
        root = self.root
        if not root:
            return
        def update():
            if not self.root:
                return
            self.badge.configure(text=f"{res.get('src_name', '?')} ➔ Tiếng Việt", fg=ACCENT_GREEN)
            self.text_box.configure(state="normal")
            self.text_box.delete("1.0", "end")
            self.text_box.insert("1.0", res.get("translated", ""))
        try:
            root.after(0, update)
        except Exception:
            pass

    def _copy(self):
        if not self.root:
            return
        content = self.text_box.get("1.0", "end-1c").strip()
        if content:
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.copy_btn.configure(text="✓ Đã sao chép!", fg=ACCENT_GREEN)
            self.root.after(1500, lambda: self.copy_btn.configure(text="📋 Sao chép bản dịch", fg=ACCENT) if self.copy_btn else None)


# ── Tray Icon ───────────────────────────────────────────────────

def make_icon():
    """Tạo icon 64x64 cho system tray."""
    from PIL import Image, ImageDraw
    sz = 64
    s = 4
    img = Image.new("RGBA", (sz * s, sz * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    def b(vals):
        return tuple(int(v * sz * s / 256) for v in vals)
    d.ellipse(b((5, 5, 251, 251)), fill="#0c1726", outline="#3b82f6", width=max(1, sz * s // 64))
    d.arc(b((32, 32, 224, 224)), 35, 310, fill="#3b82f6", width=max(2, sz * s // 22))
    d.arc(b((54, 54, 202, 202)), 215, 475, fill="#8b5cf6", width=max(2, sz * s // 55))
    # Biểu tượng chữ "dịch" — 2 hình chữ nhật xếp chéo
    d.rounded_rectangle(b((70, 80, 150, 180)), radius=max(1, sz * s // 32), fill="#bfdbfe", outline="#3b82f6")
    d.rounded_rectangle(b((110, 100, 190, 200)), radius=max(1, sz * s // 32), fill="#ddd6fe", outline="#8b5cf6")
    return img.resize((sz, sz), Image.Resampling.LANCZOS)


# ── App chính ───────────────────────────────────────────────────

class TranslatorApp:
    def __init__(self):
        self.hotkey_tid = None

    def on_f10(self):
        """F10: Lấy văn bản bôi đen và mở popup dịch (không gọi API dịch nếu không có chữ)."""
        def work():
            try:
                text, prev_clip = capture_selection_with_fallback()
                if not text:
                    log.info("Không bắt được văn bản bôi đen (clipboard fallback=%d ký tự).", len(prev_clip))
                    TranslationPopup("", is_empty=True, clipboard_fallback=prev_clip).show()
                    return
                log.info("Dịch %d ký tự: '%s'", len(text), text[:50])
                TranslationPopup(text, is_empty=False).show()
            except Exception as exc:
                log.error("Lỗi xử lý F10: %s", exc, exc_info=True)

        threading.Thread(target=work, daemon=True).start()

    def hotkey_loop(self):
        """Vòng lặp message pump Win32 cho phím tắt F10."""
        self.hotkey_tid = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)

        if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_NOREPEAT, VK_F10):
            log.error("Không thể đăng ký phím F10!")
            return
        log.info("Đã đăng ký phím tắt F10.")

        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    try:
                        self.on_f10()
                    except Exception as exc:
                        log.error("Lỗi trong on_f10: %s", exc, exc_info=True)
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)
            log.info("Đã hủy đăng ký phím F10.")

    def run(self):
        import pystray
        threading.Thread(target=self.hotkey_loop, daemon=True, name="hotkeys").start()
        icon = pystray.Icon(
            "JarvisTranslator",
            make_icon(),
            "Jarvis Translator · F10: Dịch sang Tiếng Việt",
            pystray.Menu(
                pystray.MenuItem("🌐 Dịch văn bản bôi đen (F10)", lambda: self.on_f10(), default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("❌ Thoát", lambda: self.quit(icon)),
            ),
        )
        log.info("Jarvis Translator đã khởi động.")
        icon.run()

    def quit(self, icon):
        if self.hotkey_tid:
            user32.PostThreadMessageW(self.hotkey_tid, WM_QUIT, 0, 0)
        icon.stop()


# ── Entry point ─────────────────────────────────────────────────

def main():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    mutex = k.CreateMutexW(None, False, "Local\\JarvisTranslatorMutex")
    if ctypes.get_last_error() == 183:
        user32.MessageBoxW(None, "Jarvis Translator đang chạy ngầm.\nNhấn F10 để dịch văn bản bôi đen.", "Jarvis Translator", 0x40)
        return

    try:
        TranslatorApp().run()
    except Exception as exc:
        log.critical("Crash: %s", exc, exc_info=True)
    finally:
        if mutex:
            k.CloseHandle(mutex)


if __name__ == "__main__":
    main()
