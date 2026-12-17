"""
Jarvis Reader — Đọc văn bản bôi đen bằng giọng Microsoft An (F9).
Nhấn F9 lần đầu để đọc, nhấn F9 lần nữa để dừng.
Chạy ngầm trong khay hệ thống (system tray).
"""
import ctypes
from ctypes import wintypes
import logging
import os
from pathlib import Path
import sys
import threading
import time
import winreg

# ── Đường dẫn gốc ──────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ── Logging ─────────────────────────────────────────────────────
logging.basicConfig(
    filename=str(LOG_DIR / "reader.log"),
    encoding="utf-8",
    format="[%(asctime)s] %(levelname)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("Reader")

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
VK_F9 = 0x78
MOD_NOREPEAT = 0x4000
HOTKEY_ID = 1
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
VK_CONTROL = 0x11
VK_C = 0x43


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


def get_selected_text(timeout: float = 0.5) -> str:
    """Lấy văn bản đang bôi đen an toàn (chờ nhả phím, SendInput 40-byte, poll và phục hồi clipboard)."""
    old_clipboard = get_clipboard()

    # Chờ người dùng thả phím F9/F10 và modifier (Alt, Ctrl, Shift, Win)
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

    # Xóa clipboard trước khi copy để phân biệt dữ liệu mới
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

    # Fallback sang voice.screen_reader nếu vẫn rỗng
    if not selected_text:
        try:
            from voice.screen_reader import get_selected_text as sr_get_selected
            selected_text = sr_get_selected(restore_clipboard=True, timeout=0.35)
        except Exception:
            pass

    if old_clipboard and old_clipboard != selected_text:
        time.sleep(0.05)
        set_clipboard(old_clipboard)

    return selected_text


# ── SAPI Speaker ────────────────────────────────────────────────

class Speaker:
    """Quản lý đọc văn bản qua SAPI COM, giọng Microsoft An."""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.is_speaking = False

    def speak(self, text: str):
        """Đọc text trong thread riêng. Nếu đang đọc thì bỏ qua."""
        if self.is_speaking:
            return
        self._stop.clear()
        self.is_speaking = True
        self._thread = threading.Thread(target=self._run, args=(text,), daemon=True)
        self._thread.start()

    def stop(self):
        """Dừng đọc ngay lập tức."""
        self._stop.set()
        self.is_speaking = False
        try:
            from voice.edge_tts_client import EdgeTTSClient
            EdgeTTSClient.get_instance().stop()
        except Exception:
            pass

    def _run(self, text: str):
        # 1. Đọc cấu hình giọng nói người dùng đã chọn trong Cài đặt
        cfg_path = ROOT / "config" / "settings.json"
        voice_name = "Microsoft An - Vietnamese (Vietnam)"
        tts_engine = "sapi"
        try:
            if cfg_path.exists():
                import json
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                voice_cfg = cfg.get("voice", {})
                voice_name = voice_cfg.get("voice_name", voice_name)
                tts_engine = str(voice_cfg.get("tts_engine", "sapi")).lower()
        except Exception:
            pass

        # Nếu dùng Edge TTS và giọng đọc Neural (Hoài My / Nam Minh)
        if tts_engine in ("edge", "edge_tts") and "neural" in voice_name.lower():
            try:
                log.info("Reader sử dụng giọng Edge Neural: %s", voice_name)
                from voice.text_to_speech import speak
                speak(text, voice_name=voice_name, timeout=120)
                log.info("Đã đọc xong bằng Edge Neural.")
            except Exception as exc:
                log.error("Lỗi Edge Neural: %s", exc)
            finally:
                self.is_speaking = False
            return

        # Fallback sang SAPI COM truyền thống
        import comtypes
        comtypes.CoInitialize()
        try:
            import comtypes.client

            speaker = comtypes.client.CreateObject("SAPI.SpVoice")

            # Tìm giọng Microsoft An qua OneCore
            voice = self._find_an(speaker)
            if voice:
                speaker.Voice = voice
                log.info("Đã chọn giọng: %s", voice.GetDescription())
            else:
                log.warning("Không tìm thấy Microsoft An, dùng giọng mặc định.")

            speaker.Rate = 0
            speaker.Volume = 100

            # Phát bất đồng bộ (SVSFlagsAsync=1 | SVSFIsNotXML=16)
            speaker.Speak(text, 1 | 16)

            # Chờ đọc xong hoặc bị dừng
            while not speaker.WaitUntilDone(50):
                if self._stop.is_set():
                    speaker.Speak("", 2)  # SVSFPurgeBeforeSpeak — dừng ngay
                    log.info("Đã dừng đọc theo yêu cầu.")
                    break

            if not self._stop.is_set():
                log.info("Đã đọc xong.")
        except Exception as exc:
            log.error("Lỗi SAPI: %s", exc, exc_info=True)
        finally:
            self.is_speaking = False
            comtypes.CoUninitialize()

    @staticmethod
    def _find_an(speaker):
        """Tìm giọng Microsoft An trong cả SAPI lẫn OneCore."""
        # 1. Tìm trong danh sách SAPI mặc định
        tokens = speaker.GetVoices()
        for i in range(tokens.Count):
            v = tokens.Item(i)
            if "An" in v.GetDescription() and "Vietnamese" in v.GetDescription():
                return v

        # 2. Tìm trong OneCore registry
        import comtypes.client
        try:
            token = comtypes.client.CreateObject("SAPI.SpObjectToken")
            token.SetId(
                r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens\MSTTS_V110_viVN_An",
                "", False,
            )
            return token
        except Exception:
            return None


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
    d.ellipse(b((5, 5, 251, 251)), fill="#0c1726", outline="#20394c", width=max(1, sz * s // 64))
    d.arc(b((32, 32, 224, 224)), 35, 310, fill="#55e4c3", width=max(2, sz * s // 22))
    d.arc(b((54, 54, 202, 202)), 215, 475, fill="#5ca9ee", width=max(2, sz * s // 55))
    for x, top, bottom in [(83, 112, 145), (108, 83, 174), (133, 65, 191), (158, 99, 157)]:
        d.rounded_rectangle(b((x, top, x + 14, bottom)), radius=max(1, sz * s // 32), fill="#dbfff6")
    d.ellipse(b((211, 87, 237, 113)), fill="#55e4c3")
    return img.resize((sz, sz), Image.Resampling.LANCZOS)


# ── App chính ───────────────────────────────────────────────────

class ReaderApp:
    def __init__(self):
        self.speaker = Speaker()
        self.hotkey_tid = None

    def _beep(self, freq: int, dur_ms: int):
        try:
            import winsound
            winsound.Beep(freq, dur_ms)
        except Exception:
            pass

    def on_f9(self):
        """F9: Nếu đang đọc → dừng. Nếu im lặng → đọc văn bản bôi đen."""
        if self.speaker.is_speaking:
            self.speaker.stop()
            threading.Thread(target=self._beep, args=(660, 45), daemon=True).start()
            return

        threading.Thread(target=self._beep, args=(1046, 45), daemon=True).start()

        def work():
            try:
                text = get_selected_text()
                if not text:
                    log.info("Không có văn bản bôi đen.")
                    self.speaker.speak("Chưa có văn bản nào được bôi đen.")
                    return
                log.info("Đọc %d ký tự: '%s'", len(text), text[:50])
                self.speaker.speak(text)
            except Exception as exc:
                log.error("Lỗi xử lý F9: %s", exc, exc_info=True)

        threading.Thread(target=work, daemon=True).start()

    def hotkey_loop(self):
        """Vòng lặp message pump Win32 cho phím tắt F9."""
        self.hotkey_tid = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)

        if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_NOREPEAT, VK_F9):
            log.error("Không thể đăng ký phím F9 — có thể bị phần mềm khác chiếm!")
            return
        log.info("Đã đăng ký phím tắt F9.")

        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    try:
                        self.on_f9()
                    except Exception as exc:
                        log.error("Lỗi trong on_f9: %s", exc, exc_info=True)
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)
            log.info("Đã hủy đăng ký phím F9.")

    def run(self):
        import pystray
        threading.Thread(target=self.hotkey_loop, daemon=True, name="hotkeys").start()
        icon = pystray.Icon(
            "JarvisReader",
            make_icon(),
            "Jarvis Reader · F9: Đọc/Dừng",
            pystray.Menu(
                pystray.MenuItem("🔊 Đọc văn bản bôi đen (F9)", lambda: self.on_f9(), default=True),
                pystray.MenuItem("⏹️ Dừng đọc", lambda: self.speaker.stop()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("❌ Thoát", lambda: self.quit(icon)),
            ),
        )
        log.info("Jarvis Reader đã khởi động.")
        icon.run()

    def quit(self, icon):
        self.speaker.stop()
        if self.hotkey_tid:
            user32.PostThreadMessageW(self.hotkey_tid, WM_QUIT, 0, 0)
        icon.stop()


# ── Entry point ─────────────────────────────────────────────────

def main():
    # Mutex đơn — chỉ cho phép 1 instance chạy
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    mutex = k.CreateMutexW(None, False, "Local\\JarvisReaderMutex")
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        user32.MessageBoxW(None, "Jarvis Reader đang chạy ngầm.\nNhấn F9 để đọc văn bản bôi đen.", "Jarvis Reader", 0x40)
        return

    try:
        ReaderApp().run()
    except Exception as exc:
        log.critical("Crash: %s", exc, exc_info=True)
    finally:
        if mutex:
            k.CloseHandle(mutex)


if __name__ == "__main__":
    main()
