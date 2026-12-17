from pathlib import Path
import json
import re
import threading
import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "config/settings.json"
MODEL_SIZE = "small"

_model = None
_model_lock = threading.Lock()

# Các câu ảo giác (hallucination) kinh điển của Whisper khi thu phải tạp âm nền hoặc khoảng lặng
_HALLUCINATION_PATTERNS = [
    r"^tạm biệt(?:[\s,!.]*tạm biệt)?[\s,!.]*$",
    r"^hãy\s+subscribe",
    r"^đăng\s+ký\s+kênh",
    r"^cảm\s+ơn\s+các\s+bạn\s+đã\s+(?:xem|theo\s+dõi)",
    r"subtitles?\s+by",
    r"amara\.org",
    r"^la\s+la\s+la[\s,!.]*$",
    r"^ghiền\s+mì\s+gõ",
]

# Bảng chuẩn hóa phát âm Việt-Anh và lỗi đồng âm phổ biến khi ra lệnh giọng nói
_PHONETIC_REPLACEMENTS = [
    (r"\b(?:cờ\s*zoom|cờ\s*rôm|cờ\s*rom|cơ\s*zôn|gờ\s*rôm|chôm)\b", "Chrome"),
    (r"\bmở\s+chín\s+vật\b", "mở trình duyệt"),
    (r"\b(?:vê\s*ét\s*cốt|vi\s*ét\s*cốt|vs\s*cốt)\b", "VS Code"),
    (r"\b(?:nốt\s*pát|nốt\s*pết)\b", "Notepad"),
    (r"\b(?:đao\s*loát|đao\s*lốt)\b", "Downloads"),
    (r"\b(?:đét\s*tóp|đéc\s*tóp)\b", "Desktop"),
    (r"\btin\s+thức\b", "tin tức"),
    (r"\b(?:theo|thư)\s+(?:mục|mộc)\b", "thư mục"),
    (r"(tải\s+xuống\s+gần\s+nhất\s+là\s+(?:thư\s+mục|file|tệp))\s+này\b", r"\1 nào"),
    (r"\b(?:bít\s*coi|bit\s*coi|bircoin)\b", "Bitcoin"),
    (r"\b(?:gia\s*vít|da\s*vít|cha\s*vít|ra\s*vít|javis|zafid)\b", "Jarvis"),
    (r"^(?:giao|kiao|khiều|chào)\s+(?:bàn|bản)[\s!.,?]*$", "Chào bạn!"),
]


def _get_voice_settings():
    try:
        if SETTINGS_PATH.exists():
            return json.loads(SETTINGS_PATH.read_text(encoding="utf-8")).get("voice", {})
    except Exception:
        pass
    return {}


def get_whisper_model():
    """
    Chỉ load Whisper một lần (Thread-safe) với cấu hình thiết bị tối ưu và tự động fallback sang CPU int8.
    """
    global _model

    if _model is not None:
        return _model

    with _model_lock:
        if _model is None:
            settings = _get_voice_settings()
            preferred_device = settings.get("device", "cpu")
            preferred_compute = settings.get("compute_type", "int8")

            try:
                print(f"Đang tải Whisper model: {MODEL_SIZE} (device={preferred_device}, compute_type={preferred_compute})")
                _model = WhisperModel(
                    MODEL_SIZE,
                    device=preferred_device,
                    compute_type=preferred_compute,
                    cpu_threads=6
                )
            except Exception as exc:
                if preferred_device != "cpu":
                    print(f"Không thể nạp Whisper trên {preferred_device} ({exc}), tự động chuyển sang CPU int8...")
                    _model = WhisperModel(
                        MODEL_SIZE,
                        device="cpu",
                        compute_type="int8",
                        cpu_threads=6
                    )
                else:
                    raise

    return _model


def warmup_whisper_async():
    """Nạp sẵn model Whisper trong luồng nền ngay khi mở ứng dụng để triệt tiêu 4.2s độ trễ lần đầu."""
    def _loader():
        try:
            get_whisper_model()
        except Exception:
            pass

    t = threading.Thread(target=_loader, daemon=True, name="whisper-prewarm")
    t.start()
    return t


def is_whisper_hallucination(text: str, rms: float = 1.0) -> bool:
    """Kiểm tra xem chuỗi văn bản có phải là ảo giác của Whisper khi thu tạp âm nền không."""
    if not text or not text.strip():
        return True
    s = text.strip().lower()
    for pat in _HALLUCINATION_PATTERNS:
        if re.search(pat, s, flags=re.IGNORECASE):
            return True
    if rms < 0.020 and s in ("tạm biệt.", "tạm biệt", "cảm ơn.", "cảm ơn", "xin chào.", "chào mừng sân tâm."):
        return True
    return False


def normalize_voice_transcript(text: str) -> str:
    """
    Chuẩn hóa câu lệnh giọng nói tiếng Việt:
    1. Sửa các từ tiếng Anh / câu lệnh bị Whisper phiên âm lệch (vd: 'cờ Zoom' -> 'Chrome', 'tin thức' -> 'tin tức').
    2. Cắt bỏ từ gọi đánh thức ở đầu câu lệnh (vd: 'Hey Jarvis, mở Chrome' -> 'mở Chrome') để Router thực thi chuẩn xác.
    """
    if not isinstance(text, str) or not text.strip():
        return ""

    out = text.strip()
    for pat, repl in _PHONETIC_REPLACEMENTS:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)

    # Nếu câu bắt đầu bằng từ gọi "Hey Jarvis, <lệnh>" hoặc "Jarvis ơi, <lệnh>"
    wake_prefix = re.match(
        r"^(?:hey\s+|hi\s+|ok\s+|okay\s+|ê\s+)?jarvis(?:\s+ơi|\s+à)?[\s,.:;-]+(.+)$",
        out,
        flags=re.IGNORECASE
    )
    if wake_prefix:
        remainder = wake_prefix.group(1).strip()
        if len(remainder) >= 4 and not re.match(r"^(?:bạn|tên|là\s+ai)", remainder, flags=re.IGNORECASE):
            out = remainder

    return out.strip()


def transcribe_audio(audio_path):
    """
    Chuyển file audio thành văn bản tiếng Việt độ chính xác cao (beam_size=2 + lọc no_speech_prob + chuẩn hóa lệnh).
    """
    try:
        audio_file = Path(audio_path)
        if not audio_file.exists():
            return {"success": False, "error": f"Không tìm thấy file audio: {audio_path}"}

        peak = 1.0
        rms = 1.0
        try:
            data, sr = sf.read(str(audio_file))
            peak = float(np.max(np.abs(data))) if len(data) > 0 else 0.0
            rms = float(np.sqrt(np.mean(data ** 2))) if len(data) > 0 else 0.0
            if peak < 0.0025 or (rms < 0.0008 and peak < 0.006):
                return {
                    "success": True,
                    "text": "",
                    "language": "vi",
                    "silence": True
                }
            # Tự động chuẩn hóa biên độ (Auto-Normalize) nếu file audio gốc có âm lượng nhỏ (< 0.45)
            if 0.0025 <= peak < 0.45:
                gain = min(0.85 / peak, 35.0)
                data = np.clip(data * gain, -0.99, 0.99)
                peak = float(np.max(np.abs(data)))
                rms = float(np.sqrt(np.mean(data ** 2)))
                try:
                    sf.write(str(audio_file), data, sr)
                except Exception:
                    pass
        except Exception:
            pass

        model = get_whisper_model()

        initial_prompt = "Jarvis, thư mục, file tải xuống gần nhất là file nào, mở ứng dụng, trình duyệt Chrome, tra cứu trên mạng, giá vàng hôm nay, thời tiết, đặt lịch nhắc hẹn, hủy lịch."
        segments, info = model.transcribe(
            str(audio_file),
            language="vi",
            initial_prompt=initial_prompt,
            beam_size=2,
            repetition_penalty=1.15,
            no_repeat_ngram_size=3,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=400, speech_pad_ms=300)
        )

        texts = []
        for segment in segments:
            no_speech = getattr(segment, "no_speech_prob", 0.0) or 0.0
            avg_logprob = getattr(segment, "avg_logprob", 0.0) or 0.0
            # Loại bỏ đoạn âm thanh có xác suất là tạp âm nền cao và độ tự tin quá thấp
            if no_speech > 0.60 or (no_speech > 0.45 and avg_logprob < -0.70):
                continue
            seg_text = segment.text.strip()
            if seg_text:
                texts.append(seg_text)

        raw_transcript = " ".join(texts).strip()

        if is_whisper_hallucination(raw_transcript, rms=rms):
            return {
                "success": True,
                "text": "",
                "raw_text": raw_transcript,
                "language": getattr(info, "language", "vi"),
                "silence": True
            }

        transcript = normalize_voice_transcript(raw_transcript)

        return {
            "success": True,
            "text": transcript,
            "raw_text": raw_transcript,
            "language": getattr(info, "language", "vi")
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    test_audio = (
        Path(__file__).resolve().parent.parent
        / "temp"
        / "recording.wav"
    )
    result = transcribe_audio(str(test_audio))
    print()
    print("===== TRANSCRIPT =====")
    print(result)
