"""
Reminder and Alarm scheduling for Jarvis Butler.
Manages persistent SQLite timers, recurring alarms, and Windows Toast / popup alerts.
"""
from datetime import datetime, timedelta
import logging
import re
import subprocess
import threading
import time
import winsound

from memory.database import get_connection, initialize_database

logger = logging.getLogger("AI_Assistant")

_REMINDERS = {}
_REMINDER_LOCK = threading.Lock()
_COUNTER = 1
_RESTORED_ON_IMPORT = False


def _ensure_reminders_table():
    try:
        initialize_database()
    except Exception as exc:
        logger.debug("Could not initialize reminders table: %s", exc)


def _db_insert_reminder(message: str, trigger_iso: str, repeat_rule: str = "none") -> int:
    global _COUNTER
    try:
        _ensure_reminders_table()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO reminders (message, trigger_at, repeat_rule, status)
            VALUES (?, ?, ?, 'pending')
            """,
            (message, trigger_iso, repeat_rule)
        )
        rid = int(cursor.lastrowid)
        conn.commit()
        conn.close()
        if rid >= _COUNTER:
            _COUNTER = rid + 1
        return rid
    except Exception as exc:
        logger.warning("SQLite reminder insert fallback to RAM: %s", exc)
        rid = _COUNTER
        _COUNTER += 1
        return rid


def _db_update_reminder(reminder_id: int, status: str, trigger_iso: str = None):
    try:
        _ensure_reminders_table()
        conn = get_connection()
        cursor = conn.cursor()
        if trigger_iso:
            cursor.execute(
                "UPDATE reminders SET status = ?, trigger_at = ? WHERE id = ?",
                (status, trigger_iso, reminder_id)
            )
        else:
            cursor.execute(
                "UPDATE reminders SET status = ? WHERE id = ?",
                (status, reminder_id)
            )
        conn.commit()
        conn.close()
    except Exception as exc:
        logger.debug("SQLite reminder update failed: %s", exc)


def _show_windows_toast(title: str, body: str) -> bool:
    """Hiển thị thông báo Windows Toast Notification gốc (không chặn luồng)."""
    try:
        safe_title = title.replace("'", "''").replace('"', '').replace('\n', ' ')
        safe_body = body.replace("'", "''").replace('"', '').replace('\n', ' ')
        ps_script = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null; "
            "$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            "$textNodes = $template.GetElementsByTagName('text'); "
            f"$textNodes.Item(0).AppendChild($template.CreateTextNode('{safe_title}')) | Out-Null; "
            f"$textNodes.Item(1).AppendChild($template.CreateTextNode('{safe_body}')) | Out-Null; "
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($template); "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Jarvis AI Butler').Show($toast)"
        )
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            shell=False
        )
        return res.returncode == 0
    except Exception:
        return False


def _trigger_alert(reminder_id: int, message: str):
    """Phát âm thanh chuông, hiển thị Windows Toast (hoặc popup) và tự lặp lịch nếu có repeat_rule."""
    logger.info("REMINDER TRIGGERED id=%d message='%s'", reminder_id, message)
    try:
        for _ in range(3):
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            time.sleep(0.35)
    except Exception:
        pass

    def _notify():
        shown = _show_windows_toast("🔔 Nhắc việc từ Jarvis", message)
        if not shown:
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(
                    None,
                    f"🔔 [NHẮC VIỆC TỪ JARVIS]\n\n{message}",
                    "Jarvis Reminder",
                    0x40 | 0x10000
                )
            except Exception:
                pass

    threading.Thread(target=_notify, daemon=True).start()

    with _REMINDER_LOCK:
        r = _REMINDERS.get(reminder_id)
        if not r:
            _db_update_reminder(reminder_id, "completed")
            return

        repeat_rule = r.get("repeat_rule", "none")
        if repeat_rule in ("daily", "weekly", "weekdays") and r.get("status") == "pending":
            now = datetime.now()
            prev_dt = r.get("target_dt") or now
            if repeat_rule == "daily":
                next_dt = prev_dt + timedelta(days=1)
                while next_dt <= now:
                    next_dt += timedelta(days=1)
            elif repeat_rule == "weekly":
                next_dt = prev_dt + timedelta(days=7)
                while next_dt <= now:
                    next_dt += timedelta(days=7)
            else:  # weekdays
                next_dt = prev_dt + timedelta(days=1)
                while next_dt <= now or next_dt.weekday() >= 5:
                    next_dt += timedelta(days=1)

            delay_sec = max(1.0, (next_dt - now).total_seconds())
            timer = threading.Timer(delay_sec, _trigger_alert, args=(reminder_id, message))
            timer.daemon = True
            timer.start()

            time_display = next_dt.strftime("%H:%M:%S ngày %d/%m/%Y")
            r["target_dt"] = next_dt
            r["target_time"] = time_display
            r["timer"] = timer
            _db_update_reminder(reminder_id, "pending", trigger_iso=next_dt.isoformat())
        else:
            r["status"] = "completed"
            _db_update_reminder(reminder_id, "completed")


def detect_repeat_rule(time_str: str) -> str:
    """Phát hiện quy tắc lặp lại từ câu lệnh tiếng Việt."""
    s = (time_str or "").lower()
    if any(w in s for w in ["mỗi ngày", "moi ngay", "hàng ngày", "hang ngay", "mỗi sáng", "mỗi tối", "mỗi chiều"]):
        return "daily"
    if any(w in s for w in ["ngày trong tuần", "thứ 2 đến thứ 6", "ngay di lam"]):
        return "weekdays"
    if any(w in s for w in ["mỗi tuần", "moi tuan", "hàng tuần", "hang tuan"]):
        return "weekly"
    return "none"


def parse_vietnamese_datetime(time_str: str, now: datetime = None) -> datetime:
    """
    Phân tích chuỗi thời gian tiếng Việt tự nhiên sang datetime.
    Hỗ trợ:
      - Giờ cố định kèm ngày: '8h ngày mai', '8h sáng mai', '8:00 ngày mai', 'mai 8 giờ', '20h tối nay', '14h chiều mai'
      - Giờ cố định trong ngày: '8h', '8:00', '15:30', '8h30', '8 giờ 30' (nếu giờ đã qua, tự chuyển sang ngày mai)
      - Thời gian tương đối: 'sau 15 phút', '15 phút nữa', 'nửa tiếng nữa', '1 tiếng 30 phút nữa'
      - Con số trần: '15' (mặc định 15 phút)
    """
    if now is None:
        now = datetime.now()

    s = time_str.strip().lower()

    # 1. Xác định độ lệch ngày (Day offset)
    days_offset = 0
    has_explicit_day = False
    if "ngày mốt" in s or "ngày kia" in s or "ngay mot" in s or "ngay kia" in s:
        days_offset = 2
        has_explicit_day = True
    elif any(w in s for w in ["ngày mai", "ngay mai", "sáng mai", "sang mai", "chiều mai", "chieu mai", "tối mai", "toi mai", "mai"]):
        days_offset = 1
        has_explicit_day = True
    elif any(w in s for w in ["hôm nay", "hom nay", "tối nay", "toi nay", "chiều nay", "chieu nay", "trưa nay", "trua nay", "sáng nay", "sang nay"]):
        days_offset = 0
        has_explicit_day = True

    # 2. Kiểm tra thời gian tương đối rõ ràng (chỉ khi không phải giờ cố định kèm ngày)
    is_explicit_relative = any(w in s for w in ["sau", "nữa", "nua", "trong"]) or "phút" in s or "phut" in s or "tiếng nữa" in s or "giờ nữa" in s
    fixed_time_pattern = re.search(r'(\d{1,2})(?:[:h](\d{1,2})?|\s*giờ(?:\s*(\d{1,2}))?)', s)

    if is_explicit_relative and not (fixed_time_pattern and has_explicit_day):
        total_seconds = 0
        if "nửa tiếng" in s or "nửa giờ" in s or "nua tieng" in s or "nua gio" in s:
            total_seconds += 1800
        min_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:phút|phut|min|p\b)', s)
        hour_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:tiếng|tieng|giờ|gio|h\b)', s)
        if min_match:
            total_seconds += float(min_match.group(1)) * 60
        if hour_match and "phút" not in s and "phut" not in s:
            total_seconds += float(hour_match.group(1)) * 3600
        if total_seconds > 0:
            return now + timedelta(seconds=total_seconds)

    # 3. Phân tích giờ cố định trong ngày (fixed time)
    if fixed_time_pattern:
        h = int(fixed_time_pattern.group(1))
        m_str = fixed_time_pattern.group(2) or fixed_time_pattern.group(3)
        m = int(m_str) if m_str else 0

        if not (0 <= h <= 23 and 0 <= m <= 59):
            return None

        # Điều chỉnh buổi sáng/chiều/tối
        if any(w in s for w in ["chiều", "chieu"]) and 1 <= h <= 11:
            h += 12
        elif any(w in s for w in ["tối", "toi", "đêm", "dem"]) and 1 <= h <= 11:
            h += 12
        elif any(w in s for w in ["sáng", "sang"]) and h == 12:
            h = 0

        target_date = now + timedelta(days=days_offset)
        cand = target_date.replace(hour=h, minute=m, second=0, microsecond=0)

        # Nếu không nói rõ ngày và giờ đã qua trong ngày hôm nay: tự chuyển sang ngày mai
        if not has_explicit_day and cand <= now:
            cand += timedelta(days=1)

        return cand

    # 4. Con số trần dự phòng (vd: "15" -> 15 phút)
    bare_num = re.search(r'^(\d+(?:\.\d+)?)$', s)
    if bare_num:
        val = float(bare_num.group(1))
        return now + timedelta(minutes=val)

    return None


def restore_pending_reminders() -> dict:
    """
    Khôi phục các lịch nhắc việc đang chờ từ SQLite khi khởi động ứng dụng.
    Trả về số lượng lịch đã khôi phục và danh sách lịch bị lỡ khi máy tắt.
    """
    global _COUNTER, _RESTORED_ON_IMPORT
    _RESTORED_ON_IMPORT = True
    restored = []
    missed = []
    now = datetime.now()

    try:
        _ensure_reminders_table()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, message, trigger_at, repeat_rule, status FROM reminders WHERE status = 'pending' ORDER BY id ASC"
        )
        rows = cursor.fetchall()
        conn.close()
    except Exception as exc:
        logger.debug("Could not restore reminders from SQLite: %s", exc)
        return {"success": False, "restored_count": 0, "missed_count": 0, "missed": []}

    with _REMINDER_LOCK:
        for row in rows:
            rid = int(row["id"])
            if rid >= _COUNTER:
                _COUNTER = rid + 1
            if rid in _REMINDERS and _REMINDERS[rid].get("status") == "pending":
                continue

            msg = row["message"]
            repeat_rule = row["repeat_rule"] or "none"
            try:
                target_dt = datetime.fromisoformat(row["trigger_at"])
            except Exception:
                continue

            if target_dt <= now:
                if repeat_rule in ("daily", "weekly", "weekdays"):
                    while target_dt <= now:
                        target_dt += timedelta(days=7 if repeat_rule == "weekly" else 1)
                    _db_update_reminder(rid, "pending", trigger_iso=target_dt.isoformat())
                else:
                    _db_update_reminder(rid, "missed")
                    missed.append({"id": rid, "message": msg, "time": target_dt.strftime("%H:%M:%S ngày %d/%m/%Y")})
                    continue

            delay_sec = max(1.0, (target_dt - now).total_seconds())
            timer = threading.Timer(delay_sec, _trigger_alert, args=(rid, msg))
            timer.daemon = True
            timer.start()

            time_display = target_dt.strftime("%H:%M:%S ngày %d/%m/%Y")
            _REMINDERS[rid] = {
                "id": rid,
                "message": msg,
                "target_dt": target_dt,
                "target_time": time_display,
                "repeat_rule": repeat_rule,
                "timer": timer,
                "status": "pending"
            }
            restored.append(rid)

    return {
        "success": True,
        "restored_count": len(restored),
        "missed_count": len(missed),
        "missed": missed
    }


def set_reminder(message: str, minutes_or_time: str) -> dict:
    """
    Đặt lịch nhắc việc hoặc hẹn giờ (lưu bền vững vào SQLite).
    minutes_or_time:
      - Số phút tương đối (ví dụ: '15', '30 phút', 'sau 5 phút', '1 tiếng', '1h30m')
      - Giờ cố định trong ngày (ví dụ: '8h ngày mai', '8h sáng mai', '15:30', '7:00 mỗi ngày')
    """
    if not message or not message.strip():
        return {"success": False, "error": "Thiếu nội dung nhắc việc."}

    now = datetime.now()
    target_dt = parse_vietnamese_datetime(minutes_or_time, now=now)

    if target_dt is None:
        return {
            "success": False,
            "error": f"Không hiểu thời gian '{minutes_or_time}'. Hãy ghi ví dụ: '8h ngày mai', '15 phút', hoặc '16:45'."
        }

    delay_seconds = (target_dt - now).total_seconds()
    if delay_seconds <= 0:
        return {"success": False, "error": "Thời gian hẹn phải ở tương lai."}

    repeat_rule = detect_repeat_rule(minutes_or_time)
    clean_msg = message.strip()

    with _REMINDER_LOCK:
        rid = _db_insert_reminder(clean_msg, target_dt.isoformat(), repeat_rule=repeat_rule)

        timer = threading.Timer(delay_seconds, _trigger_alert, args=(rid, clean_msg))
        timer.daemon = True
        timer.start()

        time_display = target_dt.strftime("%H:%M:%S ngày %d/%m/%Y")
        _REMINDERS[rid] = {
            "id": rid,
            "message": clean_msg,
            "target_dt": target_dt,
            "target_time": time_display,
            "repeat_rule": repeat_rule,
            "timer": timer,
            "status": "pending"
        }

    logger.info("Reminder created id=%d at %s (repeat=%s): '%s'", rid, time_display, repeat_rule, clean_msg)
    mins_left = int(delay_seconds // 60)
    delay_str = f"sau {mins_left} phút" if mins_left > 0 else f"sau {int(delay_seconds)} giây"
    repeat_note = " [Lặp hàng ngày]" if repeat_rule == "daily" else (" [Lặp hàng tuần]" if repeat_rule == "weekly" else "")
    return {
        "success": True,
        "reminder_id": rid,
        "message": clean_msg,
        "time": time_display,
        "repeat_rule": repeat_rule,
        "seconds_left": int(delay_seconds),
        "notification": f"Đã đặt lịch nhắc: “{clean_msg}” vào lúc {time_display} ({delay_str}){repeat_note}."
    }


def list_reminders() -> dict:
    """Xem danh sách các lịch nhắc việc đang chờ (tự đồng bộ từ SQLite nếu chưa nạp)."""
    if not _RESTORED_ON_IMPORT:
        restore_pending_reminders()

    with _REMINDER_LOCK:
        pending = [
            {
                "id": r["id"],
                "message": r["message"],
                "time": r["target_time"],
                "repeat_rule": r.get("repeat_rule", "none")
            }
            for r in _REMINDERS.values() if r["status"] == "pending"
        ]
    return {
        "success": True,
        "count": len(pending),
        "reminders": pending,
        "message": f"⏰ Danh sách nhắc việc đang chờ ({len(pending)} lịch):\n" + "\n".join(
            [f"• [#{r['id']}] {r['message']} (đến giờ vào lúc {r['time']})" for r in pending]
        ) if pending else "Hiện tại không có lịch hẹn giờ hoặc nhắc việc nào đang chờ."
    }


def cancel_reminder(reminder_id: int = None, message_query: str = None) -> dict:
    """
    Hủy một lịch nhắc việc theo ID hoặc hủy lịch gần nhất nếu không truyền ID.
    """
    if not _RESTORED_ON_IMPORT:
        restore_pending_reminders()

    with _REMINDER_LOCK:
        pending = [r for r in _REMINDERS.values() if r["status"] == "pending"]

        if not pending:
            return {"success": False, "error": "Hiện tại không có lịch nhắc việc nào đang chờ để hủy."}

        target_r = None

        # 1. Nếu có reminder_id cụ thể
        if reminder_id and int(reminder_id) > 0:
            rid = int(reminder_id)
            target_r = _REMINDERS.get(rid)
            if not target_r or target_r["status"] != "pending":
                return {"success": False, "error": f"Không tìm thấy lịch nhắc việc đang chờ có mã #{rid}."}

        # 2. Nếu có từ khóa tìm kiếm nội dung (ví dụ: "cafe")
        elif message_query and message_query.strip():
            q = message_query.strip().lower()
            for r in reversed(pending):
                if q in r["message"].lower():
                    target_r = r
                    break

        # 3. Mặc định: Hủy lịch gần nhất (lịch cuối cùng được tạo)
        if target_r is None:
            target_r = pending[-1]

        target_r["timer"].cancel()
        target_r["status"] = "cancelled"
        _db_update_reminder(target_r["id"], "cancelled")
        logger.info("Cancelled reminder id=%d message='%s'", target_r["id"], target_r["message"])
        return {
            "success": True,
            "cancelled_id": target_r["id"],
            "message": f"✅ Đã hủy thành công lịch nhắc #{target_r['id']}: “{target_r['message']}” ({target_r['target_time']})."
        }


def cancel_all_reminders() -> dict:
    """Hủy toàn bộ tất cả lịch nhắc việc đang chờ (cả trên RAM và trong SQLite)."""
    with _REMINDER_LOCK:
        cancelled = []
        for r in _REMINDERS.values():
            if r["status"] == "pending":
                r["timer"].cancel()
                r["status"] = "cancelled"
                _db_update_reminder(r["id"], "cancelled")
                cancelled.append(f"#{r['id']} ({r['message']})")

        try:
            _ensure_reminders_table()
            conn = get_connection()
            conn.execute("UPDATE reminders SET status = 'cancelled' WHERE status = 'pending'")
            conn.commit()
            conn.close()
        except Exception:
            pass

        if not cancelled:
            return {"success": True, "message": "Hiện tại không có lịch nhắc việc nào đang chờ để hủy."}

        return {
            "success": True,
            "cancelled_count": len(cancelled),
            "message": f"✅ Đã hủy toàn bộ {len(cancelled)} lịch nhắc đang chờ: {', '.join(cancelled)}."
        }


def resolve_reminder_fast_query(user_message: str) -> str:
    """
    Xử lý phản hồi tức thì (< 1ms) cho các câu lệnh hủy hoặc xem lịch nhắc tiếng Việt:
      - 'xóa lịch đó đi', 'hủy lịch đó đi', 'hủy nhắc việc', 'xóa hẹn giờ'
      - 'hủy tất cả lịch', 'xóa hết lịch nhắc'
      - 'danh sách nhắc việc', 'xem các lịch nhắc'
    """
    if not user_message:
        return None

    raw = user_message.strip()
    s = re.sub(r'[\s\\/]+$', '', raw).lower()

    # 1. Hủy toàn bộ lịch
    if re.search(r'(xóa|hủy|bỏ|xoá)\s+(tất cả|hết|toàn bộ)\s+(lịch|nhắc|hẹn)', s):
        res = cancel_all_reminders()
        return res.get("message", "Đã hủy tất cả lịch nhắc việc.")

    # 2. Hủy lịch cụ thể hoặc lịch vừa nhắc / lịch gần nhất
    cancel_match = re.search(r'(xóa|hủy|bỏ|xoá)\s+(?:cái\s+)?(?:lịch|nhắc|hẹn|thông báo)(?:\s+(?:đó|này|vừa tạo|vừa rồi|đi))?(?:\s+#?(\d+))?', s)
    if cancel_match:
        rid_str = cancel_match.group(2)
        rid = int(rid_str) if rid_str else None
        res = cancel_reminder(reminder_id=rid)
        if res.get("success"):
            return res.get("message")
        return res.get("error", "Không thể hủy lịch nhắc.")

    # 3. Xem danh sách lịch nhắc
    if re.search(r'^(xem\s+)?(danh sách|các)\s+(lịch|nhắc việc|hẹn giờ)', s) or s in ("có lịch nào không", "lịch nhắc việc", "các nhắc việc"):
        res = list_reminders()
        return res.get("message")

    return None
