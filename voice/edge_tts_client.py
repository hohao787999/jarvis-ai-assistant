"""
Client phát âm thanh sử dụng Microsoft Edge Neural TTS (Hoài My / Nam Minh).
Miễn phí 100%, tự nhiên như người thật, không tốn tài nguyên máy tính.
"""
import asyncio
import hashlib
import io
import logging
from pathlib import Path
import threading
import time
from typing import Callable, Optional

import av
import edge_tts
import numpy as np
import sounddevice as sd

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "edge_tts.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
TTS_CACHE_DIR = ROOT / "cache" / "tts_cache"
TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("EdgeTTSClient")
logger.setLevel(logging.INFO)
if not logger.handlers:
    fh = logging.FileHandler(str(LOG_FILE), encoding="utf-8")
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s"))
    logger.addHandler(fh)

DEFAULT_VOICE = "vi-VN-HoaiMyNeural"


class EdgeTTSClient:
    _instance: Optional["EdgeTTSClient"] = None
    _singleton_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "EdgeTTSClient":
        with cls._singleton_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def __init__(self):
        self.is_speaking = False
        self._stop_event = threading.Event()
        self._current_thread: Optional[threading.Thread] = None
        self.on_finish_callback: Optional[Callable[[], None]] = None
        self.on_stop_callback: Optional[Callable[[], None]] = None

    def stop(self):
        """Dừng phát âm thanh ngay lập tức."""
        self._stop_event.set()
        try:
            sd.stop()
        except Exception:
            pass
        self.is_speaking = False
        if self.on_stop_callback:
            try:
                self.on_stop_callback()
            except Exception:
                pass

    def speak(
        self,
        text: str,
        voice: str = DEFAULT_VOICE,
        on_finish: Optional[Callable[[], None]] = None,
        on_stop: Optional[Callable[[], None]] = None,
    ) -> bool:
        """Phát âm thanh văn bản sử dụng giọng Microsoft Edge Neural."""
        if not text or not text.strip():
            return False

        self.stop()
        self._stop_event.clear()
        self.is_speaking = True
        self.on_finish_callback = on_finish
        self.on_stop_callback = on_stop

        def _worker():
            try:
                clean_txt = text.strip()
                cache_key = hashlib.sha256(f"{voice}:{clean_txt}".encode("utf-8")).hexdigest()
                cache_file = TTS_CACHE_DIR / f"{cache_key}.mp3"

                raw_bytes = None
                if cache_file.exists() and cache_file.stat().st_size > 100:
                    try:
                        raw_bytes = cache_file.read_bytes()
                        logger.info(f"Phát Edge TTS từ bộ nhớ đệm cục bộ (<1ms) [{voice}]: '{clean_txt[:40]}'")
                    except Exception:
                        raw_bytes = None

                if not raw_bytes:
                    logger.info(f"Bắt đầu tổng hợp Edge TTS [{voice}]: '{clean_txt[:50]}'...")
                    async def _fetch():
                        communicate = edge_tts.Communicate(clean_txt, voice)
                        chunks = []
                        async for chunk in communicate.stream():
                            if self._stop_event.is_set():
                                break
                            if chunk["type"] == "audio":
                                chunks.append(chunk["data"])
                        return b"".join(chunks)

                    raw_bytes = asyncio.run(_fetch())
                    if raw_bytes and not self._stop_event.is_set():
                        try:
                            cache_file.write_bytes(raw_bytes)
                        except Exception:
                            pass

                if self._stop_event.is_set() or not raw_bytes:
                    self.is_speaking = False
                    return

                # Giải mã MP3 trực tiếp trong RAM bằng PyAV
                container = av.open(io.BytesIO(raw_bytes), format="mp3")
                frames = [f.to_ndarray() for f in container.decode(audio=0)]
                if not frames or self._stop_event.is_set():
                    self.is_speaking = False
                    return

                audio = np.concatenate(frames, axis=1).T
                sr = container.streams.audio[0].rate

                # Đảm bảo định dạng float32
                if audio.dtype != np.float32:
                    audio = audio.astype(np.float32)
                    max_val = np.max(np.abs(audio))
                    if max_val > 1.0:
                        audio = audio / max_val

                logger.info("Đã tải xong âm thanh, đang phát ra loa...")
                sd.play(audio, sr)

                while sd.get_stream() and sd.get_stream().active:
                    if self._stop_event.is_set():
                        sd.stop()
                        self.is_speaking = False
                        return
                    time.sleep(0.02)

                self.is_speaking = False
                logger.info("Phát âm thanh Hoài My hoàn tất.")
                if self.on_finish_callback and not self._stop_event.is_set():
                    self.on_finish_callback()
            except Exception as exc:
                logger.error(f"Lỗi phát âm thanh Edge TTS: {exc}", exc_info=True)
                self.is_speaking = False
            finally:
                self.is_playing = False

        self._current_thread = threading.Thread(target=_worker, daemon=True, name="edge-tts-player")
        self._current_thread.start()
        return True
