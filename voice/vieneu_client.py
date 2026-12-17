"""
Client kết nối và điều khiển VieNeuWorker từ môi trường chính (.venv).
Quản lý vòng đời tiến trình con, gửi lệnh qua stdin/stdout JSON lines.
"""
import atexit
import json
import logging
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "vieneu_client.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("VieNeuClient")
logger.setLevel(logging.INFO)
if not logger.handlers:
    fh = logging.FileHandler(str(LOG_FILE), encoding="utf-8")
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s"))
    logger.addHandler(fh)

VIENEU_PYTHON = ROOT / ".venv_vieneu" / "Scripts" / "python.exe"
WORKER_SCRIPT = ROOT / "voice" / "vieneu_worker.py"


class VieNeuClient:
    _instance: Optional["VieNeuClient"] = None
    _singleton_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "VieNeuClient":
        with cls._singleton_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def __init__(self):
        self.process: Optional[subprocess.Popen] = None
        self.lock = threading.Lock()
        self.is_speaking = False
        self.ready_event = threading.Event()
        self.on_finish_callback: Optional[Callable[[], None]] = None
        self.on_stop_callback: Optional[Callable[[], None]] = None
        self.last_voices = []
        atexit.register(self.close)

    def is_available(self) -> bool:
        return VIENEU_PYTHON.exists() and WORKER_SCRIPT.exists()

    def warmup(self):
        """Khởi động worker ngầm ngay khi app mở, để khi bấm F9 là có thể đọc ngay lập tức."""
        def _bg():
            logger.info("Bắt đầu pre-warm VieNeuWorker ngầm...")
            self._ensure_worker()
        threading.Thread(target=_bg, daemon=True, name="vieneu-warmup").start()

    def _ensure_worker(self, timeout: float = 25.0) -> bool:
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                return True

            if not self.is_available():
                logger.warning(f"Không tìm thấy Python VieNeu tại: {VIENEU_PYTHON}")
                return False

            logger.info("Đang khởi động tiến trình VieNeuWorker...")
            self.ready_event.clear()
            try:
                cmd = [
                    str(VIENEU_PYTHON),
                    "-X", "utf8",
                    "-u",
                    str(WORKER_SCRIPT),
                ]
                self.process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    cwd=str(ROOT),
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except Exception as exc:
                logger.error(f"Khởi động VieNeuWorker thất bại: {exc}")
                self.process = None
                return False

            # Bắt đầu luồng đọc phản hồi từ worker
            threading.Thread(target=self._reader_loop, daemon=True, name="vieneu-reader").start()
            threading.Thread(target=self._stderr_loop, daemon=True, name="vieneu-stderr").start()

        # Đợi tín hiệu ready
        if self.ready_event.wait(timeout=timeout):
            logger.info("VieNeuWorker đã sẵn sàng phục vụ.")
            return True
        else:
            logger.error("VieNeuWorker khởi động vượt quá thời gian cho phép (timeout).")
            return False

    def _reader_loop(self):
        proc = self.process
        if not proc or not proc.stdout:
            return

        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
                status = msg.get("status")
                if status == "ready":
                    self.ready_event.set()
                elif status == "started":
                    self.is_speaking = True
                elif status == "finished":
                    self.is_speaking = False
                    if self.on_finish_callback:
                        try:
                            self.on_finish_callback()
                        except Exception:
                            pass
                elif status == "stopped":
                    self.is_speaking = False
                    if self.on_stop_callback:
                        try:
                            self.on_stop_callback()
                        except Exception:
                            pass
                elif status == "voices":
                    self.last_voices = msg.get("voices", [])
                elif status == "error":
                    logger.error(f"VieNeuWorker báo lỗi: {msg.get('error')}")
                    self.is_speaking = False
            except Exception as exc:
                logger.debug(f"Bỏ qua dòng log không phải JSON: {line} ({exc})")

        self.is_speaking = False
        logger.info("Luồng đọc VieNeuWorker đã kết thúc.")

    def _stderr_loop(self):
        proc = self.process
        if not proc or not proc.stderr:
            return
        for line in proc.stderr:
            line = line.strip()
            if line:
                logger.warning(f"[Worker stderr]: {line}")

    def _send(self, payload: dict) -> bool:
        if not self._ensure_worker():
            return False
        with self.lock:
            if not self.process or self.process.poll() is not None or not self.process.stdin:
                return False
            try:
                self.process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
                self.process.stdin.flush()
                return True
            except Exception as exc:
                logger.error(f"Lỗi gửi dữ liệu tới VieNeuWorker: {exc}")
                return False

    def speak(
        self,
        text: str,
        voice: str = "Hải Đăng",
        on_finish: Optional[Callable[[], None]] = None,
        on_stop: Optional[Callable[[], None]] = None,
    ) -> bool:
        """Phát âm thanh văn bản sử dụng VieNeu-TTS v3 Turbo."""
        if not text or not text.strip():
            return False

        self.on_finish_callback = on_finish
        self.on_stop_callback = on_stop
        self.is_speaking = True

        ok = self._send({"action": "speak", "text": text.strip(), "voice": voice})
        if not ok:
            self.is_speaking = False
        return ok

    def stop(self):
        """Dừng phát âm thanh ngay lập tức."""
        self.is_speaking = False
        if self.process and self.process.poll() is None:
            self._send({"action": "stop"})

    def close(self):
        """Đóng tiến trình worker khi thoát ứng dụng."""
        self.stop()
        with self.lock:
            if self.process:
                try:
                    if self.process.stdin:
                        self.process.stdin.write(json.dumps({"action": "exit"}) + "\n")
                        self.process.stdin.flush()
                except Exception:
                    pass
                try:
                    self.process.terminate()
                except Exception:
                    pass
                self.process = None
