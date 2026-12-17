"""
Proactive Butler Engine for Jarvis (Phase 3).
Provides Morning Briefing, Pre-Reminder notifications, and System Health Guard.
"""
from datetime import datetime
import logging
import threading
import time
import psutil

from memory.database import get_connection, initialize_database
from tools.reminder_tools import list_reminders, restore_pending_reminders
from tools.weather_tools import get_live_weather

logger = logging.getLogger("AI_Assistant")


def _has_proactive_event_today(event_key: str) -> bool:
    today_str = datetime.now().strftime("%Y-%m-%d")
    try:
        initialize_database()
        conn = get_connection()
        row = conn.execute(
            "SELECT 1 FROM proactive_logs WHERE event_key = ? AND triggered_date = ?",
            (event_key, today_str)
        ).fetchone()
        conn.close()
        return row is not None
    except Exception:
        return False


def _mark_proactive_event_today(event_key: str, details: str = ""):
    today_str = datetime.now().strftime("%Y-%m-%d")
    try:
        initialize_database()
        conn = get_connection()
        conn.execute(
            """
            INSERT INTO proactive_logs (event_key, triggered_date, details)
            VALUES (?, ?, ?)
            ON CONFLICT(event_key, triggered_date)
            DO UPDATE SET details = excluded.details
            """,
            (event_key, today_str, details)
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        logger.debug("Could not log proactive event: %s", exc)


def get_morning_briefing(city: str = "Đông Hưng Thuận") -> dict:
    """
    Tổng hợp bản tin Quản gia chủ động đầu ngày:
      - Lời chào theo buổi + Ngày giờ hiện tại
      - Thời tiết & Chỉ số UV tại Đông Hưng Thuận, Q12, TP.HCM
      - Danh sách lịch nhắc việc đang chờ trong SQLite
      - Trạng thái sức khỏe hệ thống (CPU, RAM, Ổ đĩa)
    """
    now = datetime.now()
    hour = now.hour
    if 5 <= hour < 11:
        greet = "🌅 Chào buổi sáng tốt lành, chủ nhân!"
    elif 11 <= hour < 14:
        greet = "☀️ Chào buổi trưa, chủ nhân!"
    elif 14 <= hour < 18:
        greet = "🌤️ Chào buổi chiều, chủ nhân!"
    else:
        greet = "🌙 Chào buổi tối, chủ nhân!"

    restore_pending_reminders()
    rems = list_reminders().get("reminders", [])

    weather_line = "• Thời tiết: Đang cập nhật..."
    try:
        w = get_live_weather(city or "Đông Hưng Thuận")
        if w.get("success"):
            weather_line = (
                f"• 🌤️ Thời tiết ({w.get('city', 'Q12, TP.HCM')}): "
                f"{w.get('temperature')}°C - {w.get('description')}, "
                f"UV: {w.get('uv_index', 0)} ({w.get('uv_level', 'Thấp')}), Độ ẩm: {w.get('humidity')}%"
            )
    except Exception:
        pass

    try:
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\")
        free_gb = round(disk.free / (1024 ** 3), 1)
        sys_line = f"• 💻 Hệ thống: CPU {cpu}% | RAM {mem.percent}% | Ổ C trống {free_gb} GB"
    except Exception:
        sys_line = "• 💻 Hệ thống: Hoạt động ổn định"

    if rems:
        rem_lines = [f"• ⏰ Lịch nhắc đang chờ ({len(rems)} việc):"]
        for r in rems[:5]:
            rem_lines.append(f"   - [#{r['id']}] {r['message']} ({r['time']})")
        rem_section = "\n".join(rem_lines)
    else:
        rem_section = "• ⏰ Lịch nhắc: Hôm nay bạn chưa có lịch hẹn nào đang chờ."

    summary = (
        f"{greet}\n"
        f"📋 **Bản tin Quản gia Jarvis ({now.strftime('%H:%M - %d/%m/%Y')}):**\n"
        f"{weather_line}\n"
        f"{rem_section}\n"
        f"{sys_line}"
    )

    return {
        "success": True,
        "greeting": greet,
        "reminders_count": len(rems),
        "message": summary,
        "summary": summary
    }


def check_system_health_alerts() -> dict:
    """Kiểm tra cảnh báo tài nguyên máy tính vượt ngưỡng (RAM > 90% hoặc ổ C < 5GB)."""
    alerts = []
    try:
        mem = psutil.virtual_memory()
        if mem.percent >= 90.0:
            alerts.append(f"⚠️ Cảnh báo RAM cao: Hệ thống đang dùng {mem.percent}% RAM.")
        disk = psutil.disk_usage("C:\\")
        free_gb = round(disk.free / (1024 ** 3), 1)
        if free_gb < 5.0:
            alerts.append(f"⚠️ Cảnh báo ổ đĩa C sắp đầy: Chỉ còn trống {free_gb} GB.")
    except Exception:
        pass
    return {
        "success": True,
        "has_alert": len(alerts) > 0,
        "alerts": alerts,
        "message": "\n".join(alerts) if alerts else "Hệ thống hoạt động bình thường."
    }


class ProactiveButlerDaemon:
    """Luồng chạy nền chủ động kiểm tra lịch nhắc, sức khỏe hệ thống và bản tin đầu ngày."""

    def __init__(self, notify_callback=None, interval_seconds: int = 60):
        self.notify_callback = notify_callback
        self.interval_seconds = max(15, interval_seconds)
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="jarvis-proactive-daemon")
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=1.5)

    def _loop(self):
        # Khôi phục nhắc việc từ SQLite ngay khi khởi chạy daemon
        try:
            res = restore_pending_reminders()
            if res.get("missed_count", 0) > 0 and self.notify_callback:
                missed_titles = ", ".join(m["message"] for m in res.get("missed", [])[:3])
                self.notify_callback(
                    f"🔔 Bạn có {res['missed_count']} lịch nhắc bị lỡ khi tắt máy: {missed_titles}."
                )
        except Exception:
            pass

        while not self._stop_event.is_set():
            try:
                now = datetime.now()
                # Morning Briefing tự động 1 lần/ngày trong khung 06:00 - 10:59
                if 6 <= now.hour < 11 and not _has_proactive_event_today("morning_briefing"):
                    brief = get_morning_briefing()
                    _mark_proactive_event_today("morning_briefing", brief.get("message", ""))
                    if self.notify_callback and brief.get("message"):
                        self.notify_callback(brief["message"])

                # Kiểm tra cảnh báo RAM / Disk tối đa 1 lần/ngày
                if not _has_proactive_event_today("health_alert"):
                    health = check_system_health_alerts()
                    if health.get("has_alert"):
                        _mark_proactive_event_today("health_alert", health["message"])
                        if self.notify_callback:
                            self.notify_callback(health["message"])
            except Exception as exc:
                logger.debug("Proactive daemon tick error: %s", exc)

            self._stop_event.wait(self.interval_seconds)
