"""Module trích xuất văn bản bôi đen và đọc to bằng giọng nói Jarvis (Microsoft An)."""
import ctypes
from ctypes import wintypes
import logging
from pathlib import Path
import re
import sys
import threading
import time
from typing import Callable, Optional
import winsound

from voice.text_to_speech import _voices
from brain.llm import load_settings

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "reader.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("JarvisReader")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    fh = logging.FileHandler(str(LOG_FILE), encoding="utf-8")
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s"))
    logger.addHandler(fh)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Cấu hình kiểu dữ liệu Win32 API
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

kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = wintypes.LPVOID
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040


def get_clipboard_text(retries: int = 6, delay: float = 0.02) -> str:
    """Đọc văn bản Unicode hiện tại trong clipboard."""
    for _ in range(retries):
        if user32.OpenClipboard(None):
            try:
                handle = user32.GetClipboardData(CF_UNICODETEXT)
                if not handle:
                    return ""
                ptr = kernel32.GlobalLock(handle)
                if not ptr:
                    return ""
                try:
                    val = ctypes.c_wchar_p(ptr).value
                    return val or ""
                finally:
                    kernel32.GlobalUnlock(handle)
            finally:
                user32.CloseClipboard()
        time.sleep(delay)
    return ""


def set_clipboard_text(text: str, retries: int = 5, delay: float = 0.02) -> bool:
    """Ghi chuỗi Unicode vào clipboard."""
    if text is None:
        return False
    data = text.encode("utf-16le") + b"\x00\x00"
    for _ in range(retries):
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
        time.sleep(delay)
    return False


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


def _send_ctrl_c_win32():
    """Gửi tổ hợp Ctrl+C chuẩn 64-bit (sizeof(INPUT)=40) kết hợp fallback keybd_event."""
    inputs = (INPUT * 4)()
    for i, (vk, flags) in enumerate([
        (0x11, 0),       # VK_CONTROL down
        (0x43, 0),       # VK_C down
        (0x43, 0x0002),  # VK_C up
        (0x11, 0x0002),  # VK_CONTROL up
    ]):
        inputs[i].type = 1  # INPUT_KEYBOARD
        inputs[i].u.ki.wVk = vk
        inputs[i].u.ki.dwFlags = flags

    sent = user32.SendInput(4, ctypes.byref(inputs), ctypes.sizeof(INPUT))
    if sent != 4:
        user32.keybd_event(0x11, 0, 0, 0)
        time.sleep(0.015)
        user32.keybd_event(0x43, 0, 0, 0)
        time.sleep(0.025)
        user32.keybd_event(0x43, 0, 2, 0)
        time.sleep(0.015)
        user32.keybd_event(0x11, 0, 2, 0)


def get_selected_text(restore_clipboard: bool = True, timeout: float = 0.5) -> str:
    """
    Thu thập văn bản đang được bôi đen trên ứng dụng tích cực (active window).
    Chờ người dùng nhả các phím chức năng (F9, F10, Ctrl, Alt, Shift) rồi gửi Ctrl+C chuẩn 64-bit.
    """
    logger.info("Bắt đầu trích xuất văn bản bôi đen...")
    old_clipboard = get_clipboard_text()

    # 1. Chờ người dùng thả các phím bổ trợ và phím F9 (0x78) / F10 (0x79) tránh xung đột tổ hợp phím
    watched_vks = (0x12, 0x11, 0x10, 0x5B, 0x5C, 0x78, 0x79)
    deadline_keys = time.monotonic() + 0.40
    while time.monotonic() < deadline_keys:
        any_down = any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in watched_vks)
        if not any_down:
            break
        time.sleep(0.015)

    # Đảm bảo chắc chắn các phím modifier (Alt, Ctrl, Shift, Win) đã ở trạng thái nhả
    for vk in (0x12, 0x11, 0x10, 0x5B, 0x5C):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP
    time.sleep(0.025)

    # 2. Xóa nội dung clipboard hiện tại để phát hiện chính xác khi Ctrl+C ghi nội dung mới
    for _ in range(5):
        if user32.OpenClipboard(None):
            try:
                user32.EmptyClipboard()
                break
            finally:
                user32.CloseClipboard()
        time.sleep(0.01)

    # 3. Gửi lệnh Ctrl+C (Chuẩn 64-bit SendInput 40-byte + keybd_event fallback)
    logger.debug("Đang gửi phím Ctrl+C...")
    _send_ctrl_c_win32()

    # 4. Chờ ứng dụng đích xử lý và ghi văn bản bôi đen vào clipboard
    deadline = time.monotonic() + timeout
    selected_text = ""
    while time.monotonic() < deadline:
        text = get_clipboard_text()
        if text and text.strip():
            selected_text = text.strip()
            break
        time.sleep(0.025)

    if selected_text:
        logger.info(f"Đã bắt được văn bản: {len(selected_text)} ký tự -> '{selected_text[:50]}'")
    else:
        logger.warning("Không có văn bản mới sau Ctrl+C.")

    # 5. Phục hồi clipboard cũ nếu cần hoặc nếu không bắt được văn bản mới (tránh làm mất clipboard của người dùng)
    if (restore_clipboard or not selected_text) and old_clipboard and old_clipboard != selected_text:
        time.sleep(0.05)
        set_clipboard_text(old_clipboard)

    return selected_text


def split_sentences(text: str) -> list[str]:
    """Phân tách văn bản thành các câu hoặc phân đoạn hợp lý để phát âm thanh mượt mà."""
    if not text:
        return []
    chunks = re.split(r'(?<=[.!?:;\n])\s+', text)
    sentences = []
    for chunk in chunks:
        c = chunk.strip()
        if not c:
            continue
        if len(c) > 350:
            subparts = re.split(r'(?<=[,])\s+', c)
            for part in subparts:
                p = part.strip()
                if p:
                    sentences.append(p)
        else:
            sentences.append(c)
    return sentences or [text.strip()]


class JarvisTextReader:
    """Bộ đọc văn bản đa luồng thông minh sử dụng VieNeu-TTS AI (v3 Turbo) hoặc SAPI Microsoft An."""

    def __init__(self, voice_name: Optional[str] = None, rate: int = 0, volume: int = 100, engine: Optional[str] = None):
        settings = load_settings()
        voice_cfg = settings.get("voice", {})
        self.engine = engine or voice_cfg.get("tts_engine", "sapi")
        self.edge_voice = voice_cfg.get("edge_voice", "vi-VN-HoaiMyNeural")
        self.vieneu_voice = voice_cfg.get("vieneu_voice", "Hải Đăng")
        self.voice_name = voice_name or voice_cfg.get("voice_name", "Microsoft An - Vietnamese (Vietnam)")
        self.rate = max(-10, min(10, rate if rate is not None else voice_cfg.get("tts_rate", 0)))
        self.volume = max(0, min(100, volume if volume is not None else voice_cfg.get("tts_volume", 100)))

        self._speaker = None
        self._thread = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._lock = threading.Lock()
        self.is_speaking = False

        # Callbacks
        self.on_start: Optional[Callable[[str], None]] = None
        self.on_finish: Optional[Callable[[], None]] = None
        self.on_stop: Optional[Callable[[], None]] = None

    def _init_speaker(self):
        import comtypes.client
        speaker = comtypes.client.CreateObject("SAPI.SpVoice")
        selected = None
        for voice in _voices(speaker):
            languages = [code.strip().lower() for code in voice.GetAttribute("Language").split(";")]
            desc = voice.GetDescription()
            if (self.voice_name and self.voice_name.casefold() in desc.casefold()) or (not self.voice_name and "42a" in languages):
                selected = voice
                break
        if selected:
            speaker.Voice = selected
            logger.info(f"Đã chọn giọng TTS SAPI: {selected.GetDescription()}")
        else:
            logger.warning("Không tìm thấy giọng Microsoft An, dùng giọng mặc định hệ thống.")
        speaker.Rate = self.rate
        speaker.Volume = self.volume
        return speaker

    def read_text(self, text: str):
        """Bắt đầu đọc văn bản bất đồng bộ."""
        if not text or not text.strip():
            logger.info("Văn bản rỗng, phát thông báo nhắc nhở.")
            prompt_text = "Chưa có văn bản nào được bôi đen. Hãy quét chọn chữ rồi nhấn lại phím tắt."
            return self._speak_dispatch(prompt_text)
        return self._speak_dispatch(text)

    def _speak_dispatch(self, text: str):
        self.stop()

        if self.on_start:
            try:
                self.on_start(text)
            except Exception:
                pass

        if self.engine in ("edge", "edge_tts") and "neural" in (self.voice_name or "").lower():
            try:
                from voice.edge_tts_client import EdgeTTSClient
                edge_client = EdgeTTSClient.get_instance()
                self.is_speaking = True
                def _on_edge_finish():
                    self.is_speaking = False
                    if self.on_finish:
                        try:
                            self.on_finish()
                        except Exception:
                            pass
                def _on_edge_stop():
                    self.is_speaking = False
                    if self.on_stop:
                        try:
                            self.on_stop()
                        except Exception:
                            pass

                resolved_edge_voice = "vi-VN-NamMinhNeural" if "namminh" in (self.voice_name or "").lower() else self.edge_voice
                ok = edge_client.speak(text, voice=resolved_edge_voice, on_finish=_on_edge_finish, on_stop=_on_edge_stop)
                if ok:
                    return True
                logger.warning("EdgeTTSClient phát thất bại, chuyển sang SAPI.")
            except Exception as exc:
                logger.error(f"Lỗi gọi EdgeTTSClient: {exc}, chuyển sang SAPI.")

        if self.engine == "vieneu":
            try:
                from voice.vieneu_client import VieNeuClient
                client = VieNeuClient.get_instance()
                if client.is_available():
                    self.is_speaking = True
                    def _on_finish():
                        self.is_speaking = False
                        if self.on_finish:
                            try:
                                self.on_finish()
                            except Exception:
                                pass
                    def _on_stop():
                        self.is_speaking = False
                        if self.on_stop:
                            try:
                                self.on_stop()
                            except Exception:
                                pass

                    ok = client.speak(text, voice=self.vieneu_voice, on_finish=_on_finish, on_stop=_on_stop)
                    if ok:
                        return True
                    logger.warning("VieNeuClient phát thất bại, chuyển sang SAPI.")
            except Exception as exc:
                logger.error(f"Lỗi gọi VieNeuClient: {exc}, chuyển sang SAPI.")

        # SAPI fallback / chế độ SAPI
        with self._lock:
            self._stop_event.clear()
            self._pause_event.set()
            self.is_speaking = True

            self._thread = threading.Thread(
                target=self._worker,
                args=(text,),
                daemon=True,
                name="jarvis-reader-worker"
            )
            self._thread.start()
        return True

    def _worker(self, text: str):
        import comtypes
        comtypes.CoInitialize()
        speaker = None
        try:
            speaker = self._init_speaker()
            self._speaker = speaker

            # Đọc theo đoạn văn để giữ ngữ điệu tự nhiên, không bị khựng/ngắt quãng nhân tạo ở dấu chấm, phẩy
            paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
            if not paragraphs:
                paragraphs = [text.strip()]

            logger.info(f"Bắt đầu phát {len(paragraphs)} đoạn văn qua SAPI Microsoft An...")
            for para in paragraphs:
                if self._stop_event.is_set():
                    break
                self._pause_event.wait()
                if self._stop_event.is_set():
                    break

                # SVSFlagsAsync (1) | SVSFIsNotXML (16)
                speaker.Speak(para, 1 | 16)
                while not speaker.WaitUntilDone(40):
                    if self._stop_event.is_set():
                        speaker.Speak("", 2)  # SVSFPurgeBeforeSpeak
                        break
                    time.sleep(0.015)

            if not self._stop_event.is_set() and self.on_finish:
                try:
                    self.on_finish()
                except Exception:
                    pass
        except Exception as exc:
            logger.error(f"Lỗi trong quá trình đọc SAPI: {exc}", exc_info=True)
        finally:
            if speaker is not None:
                try:
                    speaker.Speak("", 2)
                except Exception:
                    pass
            with self._lock:
                self.is_speaking = False
                self._speaker = None
            comtypes.CoUninitialize()

    def stop(self):
        try:
            from voice.edge_tts_client import EdgeTTSClient
            EdgeTTSClient.get_instance().stop()
        except Exception:
            pass

        try:
            from voice.vieneu_client import VieNeuClient
            VieNeuClient.get_instance().stop()
        except Exception:
            pass

        with self._lock:
            if not self.is_speaking and not (self._speaker is not None):
                return
            logger.info("Nhận lệnh dừng đọc văn bản.")
            self._stop_event.set()
            self._pause_event.set()
            if self._speaker is not None:
                try:
                    self._speaker.Speak("", 2)
                except Exception:
                    pass

        if self._thread and self._thread.is_alive() and threading.current_thread() != self._thread:
            self._thread.join(timeout=0.6)

        self.is_speaking = False
        if self.on_stop:
            try:
                self.on_stop()
            except Exception:
                pass

    def set_rate(self, rate: int):
        self.rate = max(-10, min(10, rate))
        if self._speaker:
            try:
                self._speaker.Rate = self.rate
            except Exception:
                pass

    def set_volume(self, volume: int):
        self.volume = max(0, min(100, volume))
        if self._speaker:
            try:
                self._speaker.Volume = self.volume
            except Exception:
                pass
