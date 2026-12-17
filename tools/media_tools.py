"""
Media, Display, YouTube Auto-Player, and Smart Multi-Platform Web Navigation for Jarvis Butler.
Controls system playback (Play, Pause, Next, Previous), monitor brightness,
resolves and auto-plays YouTube songs/videos directly in Google Chrome,
and navigates/searches popular web platforms from a single command.
"""
import ctypes
from html import unescape
import logging
import os
import re
import subprocess
from urllib.parse import quote
import webbrowser
import httpx

logger = logging.getLogger("AI_Assistant")

user32 = ctypes.windll.user32

# Virtual Key Codes for Media
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002

ACTION_MAP = {
    "play": VK_MEDIA_PLAY_PAUSE,
    "pause": VK_MEDIA_PLAY_PAUSE,
    "play_pause": VK_MEDIA_PLAY_PAUSE,
    "next": VK_MEDIA_NEXT_TRACK,
    "previous": VK_MEDIA_PREV_TRACK,
    "prev": VK_MEDIA_PREV_TRACK,
    "stop": VK_MEDIA_STOP,
}

LABEL_MAP = {
    "play": "Phát/Tạm dừng nhạc",
    "pause": "Tạm dừng nhạc",
    "play_pause": "Phát/Tạm dừng nhạc",
    "next": "Chuyển sang bài tiếp theo",
    "previous": "Quay lại bài trước",
    "prev": "Quay lại bài trước",
    "stop": "Dừng phát đa phương tiện",
}

_WEB_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
}

PLATFORM_URLS = {
    "youtube": {
        "home": "https://www.youtube.com",
        "search": "https://www.youtube.com/results?search_query={q}",
        "label": "YouTube",
    },
    "google": {
        "home": "https://www.google.com",
        "search": "https://www.google.com/search?q={q}",
        "label": "Google Search",
    },
    "maps": {
        "home": "https://www.google.com/maps",
        "search": "https://www.google.com/maps/search/{q}",
        "label": "Google Maps",
    },
    "shopee": {
        "home": "https://shopee.vn",
        "search": "https://shopee.vn/search?keyword={q}",
        "label": "Shopee",
    },
    "zingmp3": {
        "home": "https://zingmp3.vn",
        "search": "https://zingmp3.vn/tim-kiem/tat-ca?q={q}",
        "label": "Zing MP3",
    },
    "spotify": {
        "home": "https://open.spotify.com",
        "search": "https://open.spotify.com/search/{q}",
        "label": "Spotify Web",
    },
    "soundcloud": {
        "home": "https://soundcloud.com",
        "search": "https://soundcloud.com/search?q={q}",
        "label": "SoundCloud",
    },
    "facebook": {
        "home": "https://www.facebook.com",
        "search": "https://www.facebook.com/search/top/?q={q}",
        "label": "Facebook",
    },
    "gmail": {
        "home": "https://mail.google.com",
        "search": "https://mail.google.com/mail/u/0/#search/{q}",
        "label": "Gmail",
    },
    "github": {
        "home": "https://github.com",
        "search": "https://github.com/search?q={q}",
        "label": "GitHub",
    },
    "chatgpt": {
        "home": "https://chatgpt.com",
        "search": "https://chatgpt.com/?q={q}",
        "label": "ChatGPT",
    },
}


def media_control(action: str = "play_pause") -> dict:
    """
    Điều khiển phát nhạc và đa phương tiện hệ thống (Spotify, YouTube, Media Player...).
    action: "play_pause", "next", "prev", "stop"
    """
    act = action.strip().lower()
    vk = ACTION_MAP.get(act)
    if not vk:
        return {
            "success": False,
            "error": f"Hành động '{action}' không hợp lệ. Hãy chọn: play_pause, next, prev, stop."
        }

    try:
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        label = LABEL_MAP.get(act, action)
        logger.info("media_control action=%s", act)
        return {
            "success": True,
            "action": act,
            "message": f"Đã thực hiện: {label}."
        }
    except Exception as exc:
        logger.error("Lỗi điều khiển media: %s", exc)
        return {"success": False, "error": f"Không thể điều khiển media: {exc}"}


def set_brightness(level: int) -> dict:
    """
    Điều chỉnh độ sáng màn hình laptop (0 đến 100%).
    """
    target = max(0, min(100, int(level)))
    try:
        cmd = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {target})"
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=5
        )
        if res.returncode == 0:
            logger.info("set_brightness level=%d", target)
            return {
                "success": True,
                "level": target,
                "message": f"Đã điều chỉnh độ sáng màn hình về {target}%."
            }
        else:
            return {
                "success": False,
                "error": "Màn hình ngoài (External Monitor) hoặc máy bàn không hỗ trợ WMI Brightness. Bạn có thể chỉnh trực tiếp trên phím vật lý màn hình."
            }
    except Exception as exc:
        return {"success": False, "error": f"Lỗi chỉnh độ sáng: {exc}"}


def _find_browser_executable(browser: str = "chrome") -> tuple[str | None, str]:
    """Tìm đường dẫn thực thi của Google Chrome (hoặc Edge/Cốc Cốc) trên máy tính."""
    pref = (browser or "chrome").strip().lower()
    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    edge_candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    coccoc_candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\CocCoc\Browser\Application\browser.exe"),
        r"C:\Program Files\CocCoc\Browser\Application\browser.exe",
    ]

    if "edge" in pref:
        for p in edge_candidates:
            if os.path.isfile(p):
                return p, "Microsoft Edge"
    if "coc" in pref or "cốc" in pref:
        for p in coccoc_candidates:
            if os.path.isfile(p):
                return p, "Cốc Cốc"

    # Mặc định ưu tiên Google Chrome
    for p in chrome_candidates:
        if os.path.isfile(p):
            return p, "Google Chrome"

    # Thử tìm qua danh bạ ứng dụng đã quét
    try:
        from tools.app_tools import resolve_app_entry
        entry = resolve_app_entry("chrome")
        if entry and entry.get("path") and os.path.isfile(entry["path"]):
            return entry["path"], "Google Chrome"
    except Exception:
        pass

    for p in edge_candidates:
        if os.path.isfile(p):
            return p, "Microsoft Edge"

    return None, "Trình duyệt mặc định"


def _open_url_in_browser(url: str, browser: str = "chrome") -> str:
    """Mở URL trực tiếp bằng Google Chrome (hoặc trình duyệt chỉ định) và trả về tên trình duyệt đã mở."""
    exe_path, browser_label = _find_browser_executable(browser)
    if exe_path:
        try:
            subprocess.Popen([exe_path, url], shell=False)
            return browser_label
        except Exception:
            pass
    webbrowser.open(url)
    return browser_label


def _resolve_first_youtube_video(query: str) -> dict:
    """
    Truy vấn nhanh YouTube Search (< 0.4s) để lấy chính xác videoId và tiêu đề của bài hát/video đầu tiên.
    """
    q = (query or "").strip()
    if not q:
        return {"found": False}

    search_url = f"https://www.youtube.com/results?search_query={quote(q)}"
    try:
        with httpx.Client(timeout=5.0, follow_redirects=True, headers=_WEB_HEADERS) as client:
            resp = client.get(search_url)
            if resp.status_code != 200 or not isinstance(getattr(resp, "text", None), str):
                return {"found": False, "search_url": search_url}

            html = resp.text
            # Tìm khối videoRenderer đầu tiên (bỏ qua quảng cáo adSlotRenderer)
            m_vid = re.search(
                r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})".*?"title":\{"runs":\[\{"text":"((?:\\.|[^"\\])*)"\}',
                html,
            )
            if m_vid:
                vid_id = m_vid.group(1)
                raw_title = m_vid.group(2)
                try:
                    clean_title = bytes(raw_title, "utf-8").decode("unicode_escape").encode("latin1").decode("utf-8")
                except Exception:
                    clean_title = unescape(raw_title.replace(r'\"', '"'))
                return {
                    "found": True,
                    "video_id": vid_id,
                    "title": clean_title.strip(),
                    "watch_url": f"https://www.youtube.com/watch?v={vid_id}",
                    "search_url": search_url,
                }

            # Fallback regex chỉ lấy videoId đầu tiên trong trang kết quả
            m_id_only = re.search(r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})"', html)
            if not m_id_only:
                m_id_only = re.search(r'/watch\?v=([a-zA-Z0-9_-]{11})', html)
            if m_id_only:
                vid_id = m_id_only.group(1)
                return {
                    "found": True,
                    "video_id": vid_id,
                    "title": q,
                    "watch_url": f"https://www.youtube.com/watch?v={vid_id}",
                    "search_url": search_url,
                }
    except Exception as exc:
        logger.debug("YouTube video resolution fallback: %s", exc)

    return {"found": False, "search_url": search_url}


def play_youtube_video(query: str, browser: str = "chrome") -> dict:
    """
    Thực thi liên hoàn: Mở Google Chrome -> Truy cập YouTube -> Tìm bài hát/video theo yêu cầu -> Mở và phát trực tiếp video đầu tiên.
    """
    if not isinstance(query, str) or not query.strip():
        return {"success": False, "error": "Vui lòng cung cấp tên bài hát hoặc video cần mở."}

    clean_q = query.strip()
    resolved = _resolve_first_youtube_video(clean_q)

    if resolved.get("found") and resolved.get("watch_url"):
        target_url = resolved["watch_url"]
        video_title = resolved.get("title") or clean_q
        video_id = resolved.get("video_id", "")
        browser_label = _open_url_in_browser(target_url, browser=browser)
        return {
            "success": True,
            "query": clean_q,
            "video_id": video_id,
            "video_title": video_title,
            "url": target_url,
            "browser": browser_label,
            "auto_played": True,
            "message": (
                f"🎵 Đã mở **{browser_label}**, tìm kiếm trên **YouTube** và bật trực tiếp bài: "
                f"**{video_title}**\n🔗 Đường dẫn: {target_url}"
            ),
        }

    # Nếu không phân giải được videoId (ví dụ mất mạng tạm thời), mở thẳng trang kết quả tìm kiếm YouTube trên Chrome
    fallback_url = resolved.get("search_url") or f"https://www.youtube.com/results?search_query={quote(clean_q)}"
    browser_label = _open_url_in_browser(fallback_url, browser=browser)
    return {
        "success": True,
        "query": clean_q,
        "video_id": None,
        "video_title": clean_q,
        "url": fallback_url,
        "browser": browser_label,
        "auto_played": False,
        "message": f"🎵 Đã mở **{browser_label}** và tìm kiếm bài **{clean_q}** trên **YouTube**.",
    }


def open_web_destination(target_or_query: str, platform: str = "auto", browser: str = "chrome") -> dict:
    """
    Mở Google Chrome và điều hướng trực tiếp tới trang web hoặc thực hiện tìm kiếm trên nền tảng chỉ định
    (youtube, google, maps, shopee, zingmp3, spotify, soundcloud, facebook, gmail, github, chatgpt).
    """
    if not isinstance(target_or_query, str) or not target_or_query.strip():
        return {"success": False, "error": "Thiếu nội dung hoặc địa chỉ trang web cần mở."}

    raw = target_or_query.strip()
    plat = (platform or "auto").strip().lower()

    # 1. Nếu là URL trực tiếp hoặc tên miền (vd: vnexpress.net, https://...)
    if raw.startswith(("http://", "https://")) or (
        " " not in raw and re.match(r"^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/.*)?$", raw)
    ):
        url = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
        browser_label = _open_url_in_browser(url, browser=browser)
        return {
            "success": True,
            "platform": "url",
            "url": url,
            "browser": browser_label,
            "message": f"🌐 Đã mở **{browser_label}** và truy cập vào **{url}**.",
        }

    # 2. Tự động nhận diện nền tảng nếu platform="auto"
    low = raw.lower()
    if plat == "auto":
        if low in PLATFORM_URLS:
            plat = low
            raw = ""
        elif any(k in low for k in ("youtube", "bài hát", "MV ", "nhạc")):
            plat = "youtube"
        elif any(k in low for k in ("bản đồ", "google maps", "đường đi", "chỉ đường")):
            plat = "maps"
        elif "shopee" in low:
            plat = "shopee"
        elif "zing mp3" in low or "zingmp3" in low:
            plat = "zingmp3"
        elif "spotify" in low:
            plat = "spotify"
        elif "soundcloud" in low:
            plat = "soundcloud"
        elif "facebook" in low:
            plat = "facebook"
        elif "gmail" in low:
            plat = "gmail"
        elif "github" in low:
            plat = "github"
        elif "chatgpt" in low:
            plat = "chatgpt"
        else:
            plat = "google"

    # Nếu nền tảng là YouTube và có từ khóa bài hát/video, tự động phát video luôn
    if plat == "youtube" and raw:
        return play_youtube_video(raw, browser=browser)

    info = PLATFORM_URLS.get(plat, PLATFORM_URLS["google"])
    if not raw or raw.lower() == plat:
        url = info["home"]
        action_desc = f"truy cập trang chủ **{info['label']}**"
    else:
        url = info["search"].format(q=quote(raw))
        action_desc = f"tìm kiếm **\"{raw}\"** trên **{info['label']}**"

    browser_label = _open_url_in_browser(url, browser=browser)
    return {
        "success": True,
        "platform": plat,
        "query": raw,
        "url": url,
        "browser": browser_label,
        "message": f"🌐 Đã mở **{browser_label}** và {action_desc}.",
    }


def _extract_youtube_song_query(text: str) -> tuple[str | None, str]:
    """
    Phân tích các câu lệnh tự nhiên yêu cầu bật/mở/phát bài hát, bản nhạc, MV hoặc câu lệnh chuỗi
    như 'mở gg chrome truy cập vào youtube tìm kiếm bài nắng ấm xa dần và mở bài ấy lên'.
    Trả về (song_query, browser_hint).
    """
    s = (text or "").strip()
    if not s:
        return None, "chrome"

    low = s.lower()
    browser_hint = "edge" if "edge" in low else ("coccoc" if ("cốc cốc" in low or "coc coc" in low) else "chrome")

    # Không bắt các lệnh điều khiển media đơn thuần ("bật nhạc", "dừng nhạc", "tắt nhạc", "chuyển bài", "bài tiếp theo")
    if re.match(
        r"^(?:hãy\s+|jarvis\s+)?(?:bật|mở|phát|dừng|tạm\s+dừng|tắt|chuyển|qua|next|pause|play|stop)\s+"
        r"(?:nhạc|bài\s+hát|bài\s+tiếp(?:\s+theo)?|bài\s+trước|media|âm\s+nhạc)[\s!.?]*$",
        low,
    ):
        return None, browser_hint

    # Mẫu 1: Câu lệnh chuỗi tường minh ("mở gg chrome truy cập vào youtube tìm kiếm bài X và mở bài ấy lên")
    m_chain = re.search(
        r"(?:youtube|you\s*tube)\s+(?:để\s+|rồi\s+)?(?:tìm(?:\s+kiếm)?|bật|mở|phát|nghe)\s+"
        r"(?:bài\s+hát\s+|bài\s+nhạc\s+|bài\s+|ca\s+khúc\s+|mv\s+|video\s+|nhạc\s+)?(.+?)"
        r"(?:\s+và\s+(?:mở|bật|phát)\s+(?:bài|video|nó|ấy).*|\s+rồi\s+(?:mở|bật|phát).*|\s+lên(?:\s+nhé|\s+đi|\s+cho\s+tôi)?|\s+cho\s+tôi)?[\s!.?]*$",
        s,
        flags=re.IGNORECASE,
    )
    if m_chain:
        q = m_chain.group(1).strip(" \"'.,!?")
        q = re.sub(r"\s+(?:trên\s+youtube|ở\s+youtube|và\s+mở.*)$", "", q, flags=re.IGNORECASE).strip()
        if len(q) >= 2:
            return q, browser_hint

    # Mẫu 2: Câu lệnh trực tiếp ("bật bài hát Nắng Ấm Xa Dần", "mở bài Lạc Trôi", "phát nhạc Sơn Tùng", "nghe bài...")
    m_direct = re.match(
        r"^(?:hãy\s+|jarvis\s+|giúp\s+tôi\s+|mở\s+(?:gg\s+|google\s+)?(?:chrome|trình\s+duyệt)\s+(?:và\s+|rồi\s+)?)?"
        r"(?:bật|mở|phát|chơi|nghe)\s+"
        r"(?:bài\s+hát|bài\s+nhạc|ca\s+khúc|mv|bản\s+nhạc|nhạc\s+bài|nhạc\s+của|nhạc|bài|video)\s+(.+?)"
        r"(?:\s+trên\s+(?:youtube|chrome|gg\s+chrome|trình\s+duyệt))?"
        r"(?:\s+và\s+(?:mở|bật|phát)\s+(?:bài|video|nó|ấy).*)?"
        r"(?:\s+lên|\s+cho\s+tôi|\s+giúp\s+tôi|\s+đi|\s+nhé)?[\s!.?]*$",
        s,
        flags=re.IGNORECASE,
    )
    if m_direct:
        q = m_direct.group(1).strip(" \"'.,!?")
        q = re.sub(r"\s+(?:trên\s+youtube|trên\s+chrome|và\s+mở.*)$", "", q, flags=re.IGNORECASE).strip()
        if len(q) >= 2:
            return q, browser_hint

    return None, browser_hint


def resolve_media_fast_query(user_message: str) -> str | None:
    """
    Fast-path xử lý tức thì câu lệnh bật bài hát / mở YouTube phát nhạc / mở Chrome tìm kiếm web.
    """
    if not isinstance(user_message, str) or not user_message.strip():
        return None

    song_query, browser_hint = _extract_youtube_song_query(user_message)
    if song_query:
        res = play_youtube_video(song_query, browser=browser_hint)
        if res.get("success"):
            return res.get("message")

    # Kiểm tra lệnh mở nền tảng web + tìm kiếm (vd: "mở shopee tìm bàn phím cơ", "mở bản đồ tìm đường đi sân bay")
    s = user_message.strip()
    m_web = re.match(
        r"^(?:hãy\s+|jarvis\s+)?(?:mở\s+(?:gg\s+|google\s+)?(?:chrome|trình\s+duyệt)\s+(?:rồi\s+|và\s+)?)?"
        r"(?:vào|mở|truy\s+cập)\s+(youtube|google\s+maps|bản\s+đồ|shopee|zing\s*mp3|spotify|soundcloud|facebook|gmail|github|chatgpt)"
        r"(?:\s+(?:tìm\s+kiếm|tìm|tra\s+cứu|xem)\s+(.+?))?(?:\s+cho\s+tôi|\s+giúp\s+tôi)?[\s!.?]*$",
        s,
        flags=re.IGNORECASE,
    )
    if m_web:
        plat_raw = m_web.group(1).strip().lower()
        q_raw = (m_web.group(2) or "").strip()
        plat_map = {
            "youtube": "youtube",
            "google maps": "maps",
            "bản đồ": "maps",
            "shopee": "shopee",
            "zing mp3": "zingmp3",
            "zingmp3": "zingmp3",
            "spotify": "spotify",
            "soundcloud": "soundcloud",
            "facebook": "facebook",
            "gmail": "gmail",
            "github": "github",
            "chatgpt": "chatgpt",
        }
        plat_key = plat_map.get(plat_raw, "google")
        res = open_web_destination(q_raw or plat_key, platform=plat_key)
        if res.get("success"):
            return res.get("message")

    return None
