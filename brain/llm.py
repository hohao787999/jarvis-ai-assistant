import json
import os
import re
from pathlib import Path
import ollama
from dotenv import load_dotenv

from paths import ROOT_DIR, SETTINGS_PATH, CONFIG_DIR, get_settings_path
from logger import logger

BASE_DIR = ROOT_DIR

_ollama_client = None
_gemini_client = None

# Tải biến môi trường từ config/.env hoặc .env
_env_loaded = False
def _ensure_env():
    global _env_loaded
    if not _env_loaded:
        for env_path in [CONFIG_DIR / ".env", ROOT_DIR / ".env", ROOT_DIR / "config" / ".env"]:
            if env_path.exists():
                load_dotenv(dotenv_path=env_path)
                break
        _env_loaded = True


def thinking_mode(messages, configured='auto'):
    """Spend reasoning time on analysis or unresolved references, not routine chat."""
    if type(configured) is bool:
        return configured
    if configured != 'auto':
        raise ValueError('llm.think phải là auto, true hoặc false.')
    question = next((message.get('content', '') for message in reversed(messages) if message.get('role') == 'user'), '')
    if not isinstance(question, str):
        return True
    return bool(re.search(r'phân tích|chứng minh|lập kế hoạch|đánh giá|so sánh|suy luận|chi tiết|(?:dự án|tệp|file|thư mục|ứng dụng)\s+(?:đó|này|kia)\b', question, re.IGNORECASE))


def load_settings():
    path = SETTINGS_PATH if Path(SETTINGS_PATH).exists() else get_settings_path()
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def get_model_name():
    settings = load_settings()
    provider = settings.get("llm", {}).get("provider", "ollama")
    if provider == "gemini":
        return settings.get("llm", {}).get("gemini_model", "gemini-3-flash-preview")
    return settings.get("llm", {}).get("model", "qwen3:4b-q4_K_M")


def get_client():
    """Tái sử dụng một Client Ollama duy nhất (connection pooling) để giảm độ trễ socket."""
    global _ollama_client
    if _ollama_client is None:
        settings = load_settings()
        timeout = settings.get("llm", {}).get("timeout_seconds", 120)
        _ollama_client = ollama.Client(host="http://127.0.0.1:11434", timeout=timeout)
    return _ollama_client


GEMINI_MODEL_CATALOG = [
    {
        "id": "gemini-3.1-flash-lite-preview",
        "name": "⚡ Gemini 3.1 Flash-Lite (Siêu tốc • Tiết kiệm Quota)",
        "tier": "Fast / Quota Saver"
    },
    {
        "id": "gemini-3.5-flash-lite",
        "name": "⚡ Gemini 3.5 Flash-Lite (Thế hệ mới • Nhanh & Ổn định)",
        "tier": "Fast / Next-Gen"
    },
    {
        "id": "gemini-3-flash-preview",
        "name": "🚀 Gemini 3.0 Flash (Thông minh • Đa phương thức)",
        "tier": "Balanced / Multimodal"
    },
    {
        "id": "gemma-4-31b-it",
        "name": "🧠 Gemma 4 31B IT (Suy luận sâu • Hạn mức cực lớn)",
        "tier": "Deep Reasoning / High Quota"
    },
    {
        "id": "gemma-4-26b-a4b-it",
        "name": "💎 Gemma 4 26B MoE (Mở rộng • Hạn mức cao)",
        "tier": "Open Weights / High Quota"
    },
    {
        "id": "gemini-2.5-pro",
        "name": "👑 Gemini 2.5 Pro (Chuyên sâu cho tài khoản Paid Tier)",
        "tier": "Pro / Paid Tier"
    },
]


def reset_llm_clients():
    """Đặt lại kết nối client khi người dùng đổi API Key hoặc cấu hình Model."""
    global _gemini_client, _ollama_client
    _gemini_client = None
    _ollama_client = None


def get_gemini_api_key(settings=None):
    """Lấy API key Gemini từ biến môi trường hoặc cấu hình settings.json."""
    _ensure_env()
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key and settings:
        key = settings.get("llm", {}).get("gemini_api_key")
    return (key or "").strip() or None


def get_masked_api_key(settings=None) -> str:
    """Trả về chuỗi API Key đã che bảo mật để hiển thị trạng thái trên giao diện."""
    key = get_gemini_api_key(settings)
    if not key:
        return ""
    if len(key) <= 10:
        return "********"
    return f"{key[:6]}••••••••{key[-4:]}"


def save_gemini_api_key(api_key: str) -> bool:
    """Lưu GEMINI_API_KEY vào config/.env và áp dụng ngay trong phiên chạy."""
    clean_key = (api_key or "").strip()
    if not clean_key or "•" in clean_key:
        return False

    os.environ["GEMINI_API_KEY"] = clean_key
    reset_llm_clients()

    env_targets = [CONFIG_DIR / ".env", ROOT_DIR / "config" / ".env"]
    saved_any = False
    for env_path in env_targets:
        try:
            env_path.parent.mkdir(parents=True, exist_ok=True)
            lines = []
            if env_path.exists():
                lines = env_path.read_text(encoding="utf-8").splitlines()
            updated = False
            new_lines = []
            for ln in lines:
                if ln.strip().startswith("GEMINI_API_KEY="):
                    new_lines.append(f"GEMINI_API_KEY={clean_key}")
                    updated = True
                else:
                    new_lines.append(ln)
            if not updated:
                new_lines.append(f"GEMINI_API_KEY={clean_key}")
            env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
            saved_any = True
        except Exception as exc:
            logger.warning("Không thể lưu .env tại %s: %s", env_path, exc)
    return saved_any


def select_optimal_gemini_model(messages, settings, images=None) -> list:
    """
    Smart Model Routing:
    - Nếu routing_mode == 'auto':
      + Tác vụ phức tạp (nhìn màn hình, suy luận đa bước, tóm tắt, phân tích): ưu tiên model mạnh (Pro / Flash).
      + Tác vụ điều khiển nhanh 1 bước: ưu tiên gemini-3.1-flash-lite-preview để phản hồi tức thì & tiết kiệm 80% quota.
    - Nếu routing_mode == 'manual':
      + Luôn ưu tiên đúng gemini_model mà người dùng đã chọn.
    """
    llm_cfg = (settings or {}).get("llm", {})
    configured = llm_cfg.get("gemini_model", "gemini-3.1-flash-lite-preview")
    routing_mode = llm_cfg.get("routing_mode", "auto")

    last_user_text = next(
        (m.get("content", "") for m in reversed(messages or []) if m.get("role") == "user"),
        ""
    )
    is_complex = (
        bool(images)
        or thinking_mode(messages or [], "auto")
        or "[KẾT QUẢ TOOL" in str(last_user_text)
        or len(str(last_user_text)) > 160
        or bool(re.search(r"tóm tắt|báo cáo|word|excel|rồi\s+|sau đó|tiếp theo", str(last_user_text), re.IGNORECASE))
    )

    candidates = []
    if routing_mode == "manual":
        candidates.append(configured)
    else:
        if is_complex:
            smart_primary = configured if "lite" not in configured else "gemini-3-flash-preview"
            candidates.extend([smart_primary, configured, "gemini-3-flash-preview", "gemma-4-31b-it"])
        else:
            candidates.extend(["gemini-3.1-flash-lite-preview", configured, "gemini-3.5-flash-lite"])

    for backup_m in [
        "gemini-3.1-flash-lite-preview",
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemma-4-31b-it",
        "gemma-4-26b-a4b-it"
    ]:
        if backup_m not in candidates:
            candidates.append(backup_m)

    # Loại bỏ trùng lặp nhưng giữ nguyên thứ tự ưu tiên
    unique_candidates = []
    for m in candidates:
        if m and m not in unique_candidates:
            unique_candidates.append(m)
    return unique_candidates


def verify_gemini_connection(api_key: str = None) -> dict:
    """Kiểm tra kết nối API Key của tài khoản Google và quét các model khả dụng."""
    if api_key and api_key.strip() and "•" not in api_key:
        save_gemini_api_key(api_key.strip())

    settings = load_settings()
    active_key = get_gemini_api_key(settings)
    if not active_key:
        return {
            "success": False,
            "error": "Chưa có khóa kết nối Google AI. Vui lòng dán API Key từ tài khoản Google của bạn."
        }

    try:
        from google import genai
        client = genai.Client(api_key=active_key)
        remote_models = []
        try:
            for m in client.models.list():
                m_name = getattr(m, "name", "") or ""
                if m_name.startswith("models/"):
                    m_name = m_name.split("models/", 1)[1]
                if "gemini" in m_name or "gemma" in m_name:
                    remote_models.append(m_name)
        except Exception:
            remote_models = [item["id"] for item in GEMINI_MODEL_CATALOG]

        return {
            "success": True,
            "masked_key": get_masked_api_key(settings),
            "unlocked_count": len(remote_models),
            "sample_models": remote_models[:12],
            "message": f"✅ Kết nối tài khoản Google AI thành công! Đã mở khóa {len(remote_models)} models (Khóa: {get_masked_api_key(settings)})."
        }
    except Exception as exc:
        return {
            "success": False,
            "error": f"Không thể xác thực khóa Google AI: {exc}"
        }


def get_gemini_client(settings=None):
    """Khởi tạo hoặc tái sử dụng Gemini Client."""
    global _gemini_client
    if _gemini_client is None:
        api_key = get_gemini_api_key(settings)
        if not api_key:
            raise ValueError("Không tìm thấy GEMINI_API_KEY trong .env hoặc settings.json")
        from google import genai
        _gemini_client = genai.Client(api_key=api_key)
    return _gemini_client


def _ask_gemini(messages, settings, stream_callback=None, *, json_mode=True, images=None):
    """
    Gửi truy vấn đến Google Gemini API và nhận phản hồi (JSON hoặc văn bản tự nhiên).
    Hỗ trợ đa phương thức (images) và streaming token thời gian thực.
    """
    from google.genai import types
    import io

    client = get_gemini_client(settings)
    model = settings.get("llm", {}).get("gemini_model", "gemini-3-flash-preview")

    # Tách system prompt và chuyển đổi lịch sử hội thoại
    system_prompt = None
    contents = []
    for idx, msg in enumerate(messages):
        role = msg.get("role")
        text = msg.get("content", "")
        if role == "system":
            system_prompt = (system_prompt + "\n\n" + text) if system_prompt else text
        elif role in ("assistant", "model"):
            contents.append(types.Content(role="model", parts=[types.Part.from_text(text=text)]))
        else:
            parts = [types.Part.from_text(text=text)]
            if images and idx == len(messages) - 1:
                for img_item in images:
                    try:
                        if isinstance(img_item, (bytes, bytearray)):
                            parts.append(types.Part.from_bytes(data=bytes(img_item), mime_type="image/png"))
                        elif hasattr(img_item, "save"):
                            buf = io.BytesIO()
                            img_item.save(buf, format="PNG")
                            parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"))
                    except Exception as img_exc:
                        logger.warning("Không thể đính kèm ảnh vào Gemini request: %s", img_exc)
            contents.append(types.Content(role="user", parts=parts))

    cfg_kwargs = {
        "system_instruction": system_prompt,
        "temperature": 0.0
    }
    if json_mode:
        cfg_kwargs["response_mime_type"] = "application/json"

    config = types.GenerateContentConfig(**cfg_kwargs)

    candidate_models = select_optimal_gemini_model(messages, settings, images=images)

    last_exc = None
    for target_model in candidate_models:
        try:
            if stream_callback is None:
                response = client.models.generate_content(
                    model=target_model,
                    contents=contents,
                    config=config
                )
                return response.text
            else:
                response_stream = client.models.generate_content_stream(
                    model=target_model,
                    contents=contents,
                    config=config
                )
                collected = []
                for chunk in response_stream:
                    content_piece = chunk.text or ""
                    if content_piece:
                        collected.append(content_piece)
                        try:
                            stream_callback(content_piece)
                        except Exception:
                            pass
                return "".join(collected)
        except Exception as exc:
            last_exc = exc
            logger.warning("Gemini model %s thất bại (%s), thử model tiếp theo...", target_model, exc)
            continue

    if last_exc:
        raise last_exc


def _ask_ollama(messages, settings, stream_callback=None, *, json_mode=True, images=None):
    """
    Gửi truy vấn đến Ollama cục bộ. Dùng khi cấu hình hoặc khi Gemini bị lỗi (fallback).
    """
    model = settings.get("llm", {}).get("model", "qwen3:4b-q4_K_M")
    keep_alive = settings.get("llm", {}).get("keep_alive", "15m")

    client = get_client()
    thinking = thinking_mode(messages, settings.get('llm', {}).get('think', 'auto'))
    mode = {'think': thinking} if model.lower().startswith('qwen3') else {}
    fmt_kwargs = {"format": "json"} if json_mode else {}

    if stream_callback is None:
        response = client.chat(
            **mode,
            **fmt_kwargs,
            model=model,
            messages=messages,
            options={"temperature": 0},
            keep_alive=keep_alive
        )
        return response["message"]["content"]
    else:
        response_stream = client.chat(
            **mode,
            **fmt_kwargs,
            model=model,
            messages=messages,
            options={"temperature": 0},
            stream=True,
            keep_alive=keep_alive
        )
        collected = []
        for chunk in response_stream:
            content_piece = chunk.get("message", {}).get("content", "")
            if content_piece:
                collected.append(content_piece)
                try:
                    stream_callback(content_piece)
                except Exception:
                    pass
        return "".join(collected)


def ask_llm(messages, stream_callback=None, *, json_mode=True, images=None):
    """
    Hàm giao tiếp chính với LLM của Jarvis:
    - Nếu provider là 'gemini': Thử gọi Gemini online; nếu lỗi kết nối/quota thì tự động fallback sang Ollama.
    - Nếu provider là 'ollama': Gọi trực tiếp Ollama cục bộ.
    - json_mode: True để ép phản hồi JSON (cho Agent router), False cho văn bản tự nhiên (như inspect_screen).
    - images: Danh sách ảnh (bytes hoặc PIL.Image) gửi cho Multimodal Vision.
    """
    settings = load_settings()
    provider = settings.get("llm", {}).get("provider", "gemini")

    if provider == "gemini":
        try:
            return _ask_gemini(
                messages,
                settings,
                stream_callback=stream_callback,
                json_mode=json_mode,
                images=images
            )
        except Exception as exc:
            logger.warning("Gemini API gặp lỗi: %s. Đang tự động chuyển sang Ollama fallback...", exc)
            fallback = settings.get("llm", {}).get("fallback_provider", "ollama")
            if fallback == "ollama":
                try:
                    return _ask_ollama(
                        messages,
                        settings,
                        stream_callback=stream_callback,
                        json_mode=json_mode,
                        images=images
                    )
                except Exception as ollama_exc:
                    logger.error("Cả Gemini và Ollama fallback đều thất bại: %s", ollama_exc)
                    raise
            raise

    if provider == "ollama":
        return _ask_ollama(
            messages,
            settings,
            stream_callback=stream_callback,
            json_mode=json_mode,
            images=images
        )

    raise ValueError(f"Provider chưa được hỗ trợ: {provider}")


if __name__ == "__main__":
    print("MODEL:", get_model_name())
    result = ask_llm([
        {
            "role": "user",
            "content": "Trả lời đúng một từ: OK"
        }
    ])
    print("RESPONSE:", result)
