"""
Worker tiến trình nền cho VieNeu-TTS v3 Turbo.
Chạy trong môi trường .venv_vieneu (Python 3.12).
Nhận lệnh JSON qua stdin, sinh âm thanh và phát qua sounddevice.
"""
import io
import json
import logging
from pathlib import Path
import queue
import sys
import threading
import time

# Đảm bảo UTF-8 cho stream
for _stream in (sys.stdin, sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "vieneu_worker.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("VieNeuWorker")
logger.setLevel(logging.INFO)
if not logger.handlers:
    fh = logging.FileHandler(str(LOG_FILE), encoding="utf-8")
    fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s"))
    logger.addHandler(fh)

import numpy as np
import sounddevice as sd
from vieneu import Vieneu

# Giảm triệt để khoảng lặng ngắt quãng của mô hình khi gặp dấu câu
try:
    import vieneu_utils.core_utils as core_utils
    core_utils.V3_GAP_SILENCE["para"] = 0.15     # Mặc định 0.70s -> giảm còn 0.15s
    core_utils.V3_GAP_SILENCE["sentence"] = 0.08 # Mặc định 0.50s -> giảm còn 0.08s
    core_utils.V3_GAP_SILENCE["minor"] = 0.03    # Mặc định 0.30s -> giảm còn 0.03s
except Exception:
    pass


def _trim_silence(audio: np.ndarray, sr: int = 48000) -> np.ndarray:
    """Cắt bớt khoảng lặng thừa ở đầu và đuôi audio để câu tiếp theo nối liền mượt mà."""
    if len(audio) == 0:
        return audio
    threshold = 0.003
    nonzero = np.where(np.abs(audio) > threshold)[0]
    if len(nonzero) == 0:
        return audio
    start = max(0, nonzero[0] - int(sr * 0.01))
    end = min(len(audio), nonzero[-1] + int(sr * 0.03))
    return audio[start:end]


def emit(payload: dict):
    try:
        sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except Exception as exc:
        logger.error(f"Lỗi emit: {exc}")


class VieNeuService:
    def __init__(self):
        # Kích hoạt VieNeu với CPU INT8 VNNI siêu tốc
        try:
            self.tts = Vieneu(precision="int8", threads=4)
            logger.info("Đã khởi tạo VieNeu-TTS v3 Turbo với CPU INT8 VNNI siêu tốc.")
        except Exception as exc:
            logger.warning(f"Fallback khởi tạo Vieneu: {exc}")
            self.tts = Vieneu()
        self.current_stop = threading.Event()
        self.is_playing = False
        self.current_stream = None
        self.play_lock = threading.Lock()
        logger.info("Mô hình VieNeu-TTS đã sẵn sàng.")

    def list_voices(self):
        try:
            voices = self.tts.list_preset_voices()
            return [{"label": label, "id": vid} for label, vid in voices]
        except Exception as exc:
            logger.error(f"Lỗi list_voices: {exc}")
            return []

    def stop(self):
        logger.info("Lệnh dừng phát âm thanh.")
        self.current_stop.set()
        try:
            if self.current_stream is not None:
                self.current_stream.abort()
        except Exception:
            pass
        try:
            sd.stop()
        except Exception:
            pass
        self.is_playing = False

    def speak(self, text: str, voice: str = "Hải Đăng"):
        self.stop()
        self.current_stop.clear()
        self.is_playing = True

        def _run():
            try:
                emit({"status": "started", "text": text[:50]})

                sentences = self._split_sentences(text)
                total = len(sentences)
                logger.info(f"Pipeline streaming {total} câu với giọng '{voice}': '{text[:40]}'...")

                audio_q = queue.Queue(maxsize=3)

                def _producer():
                    for i, s in enumerate(sentences):
                        if self.current_stop.is_set():
                            break
                        try:
                            t0 = time.time()
                            audio = self.tts.infer(s, voice=voice)
                            elapsed = time.time() - t0
                            logger.info(f"[{i+1}/{total}] Infer xong '{s[:30]}' trong {elapsed:.2f}s")
                            if self.current_stop.is_set():
                                break
                            audio_q.put((i, audio))
                        except Exception as ex:
                            logger.error(f"Lỗi infer câu {i+1}: {ex}")
                            break
                    audio_q.put(None)

                prod_thread = threading.Thread(target=_producer, daemon=True, name="vieneu-infer-thread")
                prod_thread.start()

                # Dùng OutputStream liên tục để phát âm thanh liền mạch 100%, không bị ngắt giữa các câu
                with sd.OutputStream(samplerate=48000, channels=1, dtype='float32') as stream:
                    self.current_stream = stream
                    played = 0
                    while not self.current_stop.is_set():
                        item = audio_q.get()
                        if item is None:
                            break
                        if self.current_stop.is_set():
                            break

                        idx, raw_audio = item
                        audio = _trim_silence(raw_audio)
                        if len(audio) == 0:
                            continue

                        logger.info(f"Đang phát câu {idx+1}/{total} qua loa...")
                        chunk_size = 2400  # 50ms buffer để ngắt lập tức khi người dùng bấm dừng
                        for pos in range(0, len(audio), chunk_size):
                            if self.current_stop.is_set():
                                break
                            stream.write(audio[pos:pos + chunk_size])
                        played += 1

                self.current_stream = None
                if self.current_stop.is_set():
                    emit({"status": "stopped"})
                    return

                emit({"status": "finished"})
                logger.info("Phát âm thanh hoàn tất toàn bộ câu.")
            except Exception as exc:
                logger.error(f"Lỗi speak: {exc}", exc_info=True)
                emit({"status": "error", "error": str(exc)})
            finally:
                self.is_playing = False
                self.current_stream = None

        threading.Thread(target=_run, daemon=True, name="vieneu-play").start()

    @staticmethod
    def _split_sentences(text: str) -> list[str]:
        """
        Tách văn bản thành các câu tự nhiên để vừa phát âm thanh siêu tốc (~0.4s),
        vừa không bị ngắt quãng vô lý ở dấu hai chấm (:), dấu phẩy (,).
        """
        import re
        if not text or not text.strip():
            return []
        text = text.strip()

        # Tách theo dấu kết thúc câu (.!? hoặc xuống dòng) khi theo sau là khoảng trắng
        raw_chunks = re.split(r'(?<=[.!?\n])\s+', text)
        sentences = []
        for i, c in enumerate(raw_chunks):
            c = c.strip()
            if not c:
                continue

            # Đối với câu đầu tiên: nếu dài hơn 60 ký tự, tách nhẹ ở dấu phẩy/chấm phẩy/hai chấm
            # để người dùng nghe được câu đầu trong chớp mắt (< 0.4s)
            if i == 0 and len(c) > 60:
                subparts = re.split(r'(?<=[,;:])\s+', c)
                first_part = subparts[0].strip()
                if 15 <= len(first_part) <= 70:
                    sentences.append(first_part)
                    rem = " ".join(subparts[1:]).strip()
                    if rem:
                        sentences.append(rem)
                    continue

            # Đối với các câu còn lại: chỉ tách nếu câu quá dài (> 120 ký tự)
            if len(c) > 120:
                subparts = re.split(r'(?<=[,;])\s+', c)
                temp = ""
                for p in subparts:
                    p = p.strip()
                    if not p:
                        continue
                    if len(temp) + len(p) < 100:
                        temp = (temp + " " + p).strip()
                    else:
                        if temp:
                            sentences.append(temp)
                        temp = p
                if temp:
                    sentences.append(temp)
            else:
                sentences.append(c)

        return sentences or [text]


def main():
    service = VieNeuService()
    emit({"status": "ready"})

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            action = req.get("action")
            if action == "speak":
                text = req.get("text", "")
                voice = req.get("voice", "Hải Đăng")
                service.speak(text, voice=voice)
            elif action == "stop":
                service.stop()
                emit({"status": "stopped"})
            elif action == "list_voices":
                voices = service.list_voices()
                emit({"status": "voices", "voices": voices})
            elif action == "ping":
                emit({"status": "pong"})
            elif action == "exit":
                break
        except Exception as exc:
            logger.error(f"Lỗi xử lý request: {exc}")
            emit({"status": "error", "error": str(exc)})

    service.stop()
    logger.info("VieNeuWorker đã thoát.")


if __name__ == "__main__":
    main()
