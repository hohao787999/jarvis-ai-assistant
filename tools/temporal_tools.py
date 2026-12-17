"""Real-time clock and temporal query resolver for Jarvis (< 1ms instant responses)."""
from datetime import datetime
import re

DAYS_VI = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def resolve_temporal_query(text: str) -> str | None:
    """
    Phân tích và trả lời tức thì các câu hỏi về năm, ngày, thứ, giờ hiện tại.
    """
    if not isinstance(text, str) or not text.strip():
        return None

    raw = text.strip().lower()
    # Loại bỏ dấu câu
    q = re.sub(r"[?!.,]", "", raw).strip()
    # Loại bỏ xưng hô / lời chào đầu câu
    q = re.sub(
        r"^(?:jarvis\s+(?:ơi\s+)?|ơi\s+jarvis\s+|ê\s+jarvis\s+|cho\s+(?:tôi\s+)?hỏi\s+|hỏi\s+nhỏ\s+|này\s+jarvis\s+|xin\s+hỏi\s+)",
        "",
        q
    ).strip()
    # Loại bỏ từ đệm cuối câu
    q = re.sub(r"(?:\s+jarvis|\s+nhỉ|\s+ạ|\s+vậy|\s+thế|\s+với)+$", "", q).strip()

    now = datetime.now()
    day_name = DAYS_VI[now.weekday()]
    date_str = f"{day_name}, ngày {now.day:02d}/{now.month:02d}/{now.year:04d}"
    time_str = f"{now.hour:02d}:{now.minute:02d}"

    # 1. Hỏi về năm hiện tại
    if (
        re.search(r"^(?:năm nay|hiện tại|bây giờ)\s+(?:là\s+)?năm\s+(?:bao nhiêu|mấy|nào|gì)$", q)
        or re.search(r"^năm nay\s+(?:bao nhiêu|mấy)$", q)
        or q in {"năm nay", "năm nay là năm mấy", "năm nay là năm bao nhiêu", "năm nay năm mấy", "năm nay năm bao nhiêu"}
    ):
        return f"Năm nay là năm {now.year}."

    # 2. Hỏi cả ngày và giờ / thời gian tổng thể
    if re.search(r"^(?:thời gian hiện tại|ngày giờ hiện tại|bây giờ là mấy giờ ngày mấy)$", q):
        return f"Bây giờ là {time_str}, {date_str}."

    # 3. Hỏi ngày / thứ hôm nay
    if (
        re.search(r"^(?:hôm nay|ngày hôm nay)\s+(?:là\s+)?(?:ngày\s+)?(?:thứ\s+)?(?:mấy|bao nhiêu|nào)$", q)
        or re.search(r"^thứ mấy hôm nay$", q)
        or q in {"hôm nay", "ngày hôm nay", "hôm nay là ngày mấy", "hôm nay là thứ mấy"}
    ):
        return f"Hôm nay là {date_str}."

    # 4. Hỏi giờ hiện tại
    if (
        re.search(r"^(?:bây giờ|hiện tại)\s+(?:là\s+)?mấy giờ(?:\s+rồi)?$", q)
        or re.search(r"^mấy giờ\s*(?:rồi)?$", q)
        or q in {"xem giờ", "bây giờ là mấy giờ", "mấy giờ rồi", "mấy giờ"}
    ):
        return f"Bây giờ là {time_str}."

    return None


def resolve_teach_query(text: str) -> str | None:
    """
    Xử lý trực tiếp các yêu cầu dạy / ghi nhớ kiến thức mới hoặc xem lại ghi nhớ.
    """
    if not isinstance(text, str) or not text.strip():
        return None

    raw = text.strip()
    lower = raw.lower()

    # Xem ghi nhớ
    if lower in {
        "xem ghi nhớ", "xem các ghi nhớ", "xem danh sách ghi nhớ",
        "danh sách ghi nhớ", "bạn đã nhớ những gì", "bạn nhớ được những gì",
        "kiểm tra ghi nhớ"
    }:
        try:
            from memory.memory_service import list_memories
            res = list_memories()
            mems = res.get("memories", [])
            if not mems:
                return "Hiện tại tôi chưa lưu ghi nhớ nào của bạn."
            lines = [f"Danh sách {len(mems)} điều tôi đã ghi nhớ:"]
            for m in mems:
                lines.append(f"- **{m['key']}**: {m['value']}")
            return "\n".join(lines)
        except Exception as exc:
            return f"Lỗi đọc ghi nhớ: {exc}"

    # Tiền tố ghi nhớ
    teach_prefixes = [
        "ghi nhớ giúp tôi:", "ghi nhớ giúp tôi",
        "ghi nhớ:", "ghi nhớ",
        "hãy ghi nhớ rằng:", "hãy ghi nhớ rằng",
        "hãy ghi nhớ là:", "hãy ghi nhớ là",
        "hãy ghi nhớ:", "hãy ghi nhớ",
        "hãy nhớ rằng:", "hãy nhớ rằng",
        "hãy nhớ là:", "hãy nhớ là",
        "nhớ giúp tôi:", "nhớ giúp tôi",
    ]

    matched_prefix = None
    for p in teach_prefixes:
        if lower.startswith(p):
            matched_prefix = p
            break

    if not matched_prefix:
        return None

    content = raw[len(matched_prefix):].strip()
    if not content:
        return "Bạn muốn tôi ghi nhớ điều gì? Vui lòng nói cụ thể (Ví dụ: 'Ghi nhớ: Sinh nhật tôi ngày 15/08')."

    if ":" in content:
        k, v = content.split(":", 1)
    elif " là " in content:
        k, v = content.split(" là ", 1)
    else:
        k = content[:40] + ("..." if len(content) > 40 else "")
        v = content

    try:
        from memory.memory_service import save_memory
        key_clean = k.strip()
        val_clean = v.strip()
        res = save_memory(key=key_clean, value=val_clean, category="user_teach")
        if res.get("success"):
            return f'Dạ, tôi đã ghi nhớ: "{key_clean}: {val_clean}".'
        else:
            return f"Không thể lưu ghi nhớ: {res.get('error', 'Lỗi không xác định')}."
    except Exception as exc:
        return f"Lỗi ghi nhớ: {exc}"
