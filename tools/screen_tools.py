"""Screen capture and vision inspection using offline WinRT OCR and local LLM."""
import json
from pathlib import Path
import tempfile
import time
from PIL import Image
import mss

from paths import TEMP_DIR
from tools.document_parser import run_ocr
from brain.llm import ask_llm


def capture_screen(output_path=None):
    """Chup anh toan man hinh hien tai (primary monitor)."""
    with mss.mss() as sct:
        monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
        sct_img = sct.grab(monitor)
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        if output_path:
            out_p = Path(output_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            img.save(str(out_p))
        return img


def inspect_screen(query=""):
    """
    Chup anh man hinh, trich xuat chu bang WinRT OCR offline va phan tich giai thich bang LLM.
    """
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    temp_file = TEMP_DIR / f"screenshot_{int(time.time()*1000)}.png"
    try:
        capture_screen(output_path=temp_file)
        ocr_text = run_ocr(temp_file)
        if not ocr_text or not ocr_text.strip():
            return {
                "success": True,
                "text": "Màn hình hiện tại không chứa văn bản hoặc thông báo lỗi nào rõ ràng để phân tích.",
                "ocr_text": ""
            }

        cleaned_ocr = ocr_text[:8000].strip()
        user_goal = query.strip() if isinstance(query, str) and query.strip() else "Hãy xem màn hình, phát hiện lỗi hoặc nội dung chính và giải thích cách xử lý."

        system_prompt = (
            "Bạn là Jarvis, đại quản gia AI thông minh trên Windows. "
            "Người dùng yêu cầu bạn quan sát màn hình hiện tại. "
            "Dưới đây là văn bản được trích xuất bằng OCR từ màn hình của người dùng. "
            "Nhiệm vụ của bạn:\n"
            "1. Xác định ứng dụng hoặc ngữ cảnh đang mở (Code IDE, Terminal, Trình duyệt, Hộp thoại lỗi Windows, v.v.).\n"
            "2. Phát hiện chính xác các lỗi (Exception, Traceback, Syntax Error, Warning, Mã lỗi, v.v.) nếu có.\n"
            "3. Đưa ra giải thích nguyên nhân súc tích, dễ hiểu bằng tiếng Việt và hướng dẫn cách khắc phục cụ thể từng bước.\n"
            "4. Nếu trên màn hình không có lỗi, hãy tóm tắt nội dung chính đang hiển thị một cách hữu ích.\n"
            "5. Trả lời trực tiếp, chuyên nghiệp, không bịa đặt nội dung không có trong văn bản màn hình."
        )

        user_message = f"Yêu cầu của tôi: {user_goal}\n\n[NỘI DUNG OCR TỪ MÀN HÌNH]:\n{cleaned_ocr}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]

        if temp_file.exists() and temp_file.stat().st_size > 0:
            response = ask_llm(messages, json_mode=False, images=[temp_file.read_bytes()])
        else:
            response = ask_llm(messages)

        text_out = (response or "").strip()
        if text_out.startswith("{") and text_out.endswith("}"):
            try:
                parsed = json.loads(text_out)
                if isinstance(parsed, dict) and isinstance(parsed.get("content"), str):
                    text_out = parsed["content"].strip()
            except Exception:
                pass

        return {
            "success": True,
            "text": text_out,
            "ocr_text": cleaned_ocr
        }
    except Exception as exc:
        return {
            "success": False,
            "error": f"Không thể phân tích màn hình: {exc}"
        }
    finally:
        if temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass
