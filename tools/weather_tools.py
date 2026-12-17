"""
Live Weather tool using Open-Meteo API (100% Free, No API key needed, Global & Fast).
"""
import json
import logging
import urllib.parse
import urllib.request

logger = logging.getLogger("AI_Assistant")

# WMO Weather interpretation codes
WMO_CODES = {
    0: "Trời quang, nắng đẹp",
    1: "Chủ yếu có nắng, ít mây",
    2: "Mây rải rác",
    3: "Nhiều mây, u ám",
    45: "Có sương mù",
    48: "Sương mù đóng băng",
    51: "Mưa phùn nhẹ",
    53: "Mưa phùn vừa",
    55: "Mưa phùn hạt to",
    61: "Mưa rào nhẹ",
    63: "Mưa rào vừa",
    65: "Mưa to, mưa lớn",
    71: "Tuyết rơi nhẹ",
    73: "Tuyết rơi vừa",
    75: "Tuyết rơi dày",
    80: "Mưa rào thoáng qua nhẹ",
    81: "Mưa rào thoáng qua vừa",
    82: "Mưa rào dữ dội",
    95: "Có giông sét, sấm chớp",
    96: "Giông sét kèm mưa đá nhỏ",
    99: "Giông bão dữ dội kèm mưa đá lớn",
}

DEFAULT_CITIES = {
    "đông hưng thuận": (10.8444, 106.6212, "Đông Hưng Thuận, Q12, TP.HCM"),
    "dong hung thuan": (10.8444, 106.6212, "Đông Hưng Thuận, Q12, TP.HCM"),
    "quận 12": (10.8672, 106.6413, "Quận 12, TP.HCM"),
    "q12": (10.8444, 106.6212, "Đông Hưng Thuận, Q12, TP.HCM"),
    "hcm": (10.8231, 106.6297, "Thành phố Hồ Chí Minh"),
    "hồ chí minh": (10.8231, 106.6297, "Thành phố Hồ Chí Minh"),
    "sài gòn": (10.8231, 106.6297, "Thành phố Hồ Chí Minh"),
    "hà nội": (21.0285, 105.8542, "Hà Nội"),
    "đà nẵng": (16.0544, 108.2022, "Đà Nẵng"),
    "bình phước": (11.7512, 106.9057, "Bình Phước"),
    "đồng nai": (10.9574, 106.8427, "Đồng Nai"),
    "cần thơ": (10.0452, 105.7469, "Cần Thơ"),
    "hải phòng": (20.8449, 106.6881, "Hải Phòng"),
}


def classify_uv(uv: float) -> str:
    """Phân loại mức độ cảnh báo chỉ số tia UV."""
    if uv < 3:
        return "Thấp (An toàn)"
    elif uv < 6:
        return "Trung bình"
    elif uv < 8:
        return "Cao (Cần che chắn)"
    elif uv < 11:
        return "Rất cao (Hạn chế ra ngoài)"
    return "Cực kỳ nguy hại"


def _geocode_city(city_name: str):
    """Tìm tọa độ địa lý của thành phố qua Open-Meteo Geocoding API."""
    key = city_name.strip().lower()
    if key in DEFAULT_CITIES:
        return DEFAULT_CITIES[key]

    try:
        url = "https://geocoding-api.open-meteo.com/v1/search?name=" + urllib.parse.quote(city_name) + "&count=1&language=vi&format=json"
        req = urllib.request.Request(url, headers={"User-Agent": "JarvisAssistant/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results")
            if results and len(results) > 0:
                first = results[0]
                return first["latitude"], first["longitude"], first.get("name", city_name)
    except Exception as exc:
        logger.warning("Lỗi geocode city '%s': %s", city_name, exc)

    # Mặc định về Đông Hưng Thuận, Q12, TP.HCM nếu không tìm được
    return 10.8444, 106.6212, "Đông Hưng Thuận, Q12, TP.HCM"


def get_live_weather(city: str = "auto") -> dict:
    """
    Xem thông tin thời tiết thời gian thực và dự báo trong ngày (nhiệt độ, độ ẩm, chỉ số UV, khả năng mưa).
    city: Tên thành phố/tỉnh (ví dụ: 'Đông Hưng Thuận', 'Q12', 'Hồ Chí Minh', 'Hà Nội'...)
    """
    target_city = city if city and city.lower() != "auto" else "Đông Hưng Thuận"
    lat, lon, resolved_name = _geocode_city(target_city)

    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,uv_index"
            f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max"
            f"&timezone=Asia%2FBangkok"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "JarvisAssistant/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        current = data.get("current", {})
        daily = data.get("daily", {})

        temp = current.get("temperature_2m", 0)
        feels_like = current.get("apparent_temperature", temp)
        humidity = current.get("relative_humidity_2m", 0)
        wind = current.get("wind_speed_10m", 0)
        code = current.get("weather_code", 0)
        desc = WMO_CODES.get(code, "Thời tiết bình thường")
        uv = current.get("uv_index", 0.0)
        uv_desc = classify_uv(uv)

        # Dự báo ngày
        t_max = daily.get("temperature_2m_max", [temp])[0]
        t_min = daily.get("temperature_2m_min", [temp])[0]
        rain_prob = daily.get("precipitation_probability_max", [0])[0]
        uv_max = daily.get("uv_index_max", [uv])[0]

        summary = (
            f"🌤️ Thời tiết tại {resolved_name} hiện tại:\n"
            f"• Trạng thái: {desc}\n"
            f"• Nhiệt độ: {temp}°C (Cảm giác như {feels_like}°C)\n"
            f"• Chỉ số tia UV: {uv} - {uv_desc} (Cao nhất ngày: {uv_max})\n"
            f"• Độ ẩm: {humidity}% | Gió: {wind} km/h\n"
            f"• Dự báo trong ngày: Thấp nhất {t_min}°C, cao nhất {t_max}°C\n"
            f"• Xác suất mưa: {rain_prob}%"
        )

        logger.info("get_live_weather city=%s temp=%.1f uv=%.1f", resolved_name, temp, uv)
        return {
            "success": True,
            "city": resolved_name,
            "temperature": temp,
            "feels_like": feels_like,
            "humidity": humidity,
            "wind_speed": wind,
            "description": desc,
            "uv_index": uv,
            "uv_level": uv_desc,
            "uv_max": uv_max,
            "temp_max": t_max,
            "temp_min": t_min,
            "rain_probability": rain_prob,
            "summary": summary
        }
    except Exception as exc:
        logger.error("Lỗi lấy thời tiết: %s", exc)
        return {"success": False, "error": f"Không thể lấy thông tin thời tiết: {exc}"}
