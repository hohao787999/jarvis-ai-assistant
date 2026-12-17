"""
Universal Real-Time Internet Search, Deep Webpage Reader, Live Market (Gold/FX/Crypto/Stocks),
and Autonomous News Engine for Jarvis Butler.
"""
import base64
from html import unescape
import re
import unicodedata
from urllib.parse import quote, unquote
import xml.etree.ElementTree as ET
import httpx

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
}

RSS_FEEDS = {
    "moi_nhat": "https://vnexpress.net/rss/tin-moi-nhat.rss",
    "cong_nghe": "https://vnexpress.net/rss/so-hoa.rss",
    "kinh_doanh": "https://vnexpress.net/rss/kinh-doanh.rss",
    "the_thao": "https://vnexpress.net/rss/the-thao.rss",
    "the_gioi": "https://vnexpress.net/rss/the-gioi.rss",
}


def extract_clean_webpage_text(html: str, max_chars: int = 3000) -> str:
    """
    Trích xuất nội dung bài viết sạch từ HTML bất kỳ trên Internet (loại bỏ quảng cáo, script, menu).
    """
    if not html or not isinstance(html, str):
        return ""
    cleaned = re.sub(
        r"<(script|style|noscript|svg|nav|footer|header|aside|form|iframe)[^>]*>[\s\S]*?</\1>",
        " ",
        html,
        flags=re.IGNORECASE,
    )
    blocks = re.findall(r"<(h[1-3]|p|li)[^>]*>([\s\S]*?)</\1>", cleaned, flags=re.IGNORECASE)
    lines = []
    seen = set()
    skip_phrases = (
        "cookie", "bản quyền thuộc", "đăng nhập", "đăng ký nhận tin",
        "giỏ hàng", "chính sách bảo mật", "điều khoản sử dụng", "all rights reserved"
    )
    for tag, inner in blocks:
        txt = unescape(re.sub(r"<.*?>", " ", inner))
        txt = re.sub(r"\s+", " ", txt).strip()
        if len(txt) < 28:
            continue
        low = txt.lower()
        if any(sp in low for sp in skip_phrases):
            continue
        if low in seen:
            continue
        seen.add(low)
        if tag.lower().startswith("h"):
            lines.append(f"\n📌 **{txt}**")
        elif tag.lower() == "li":
            lines.append(f"• {txt}")
        else:
            lines.append(txt)

    if not lines:
        # Fallback: strip all HTML tags if page doesn't use standard <p>/<li>
        plain = unescape(re.sub(r"<.*?>", " ", cleaned))
        plain = re.sub(r"\s+", " ", plain).strip()
        return plain[:max_chars]

    out = "\n".join(lines).strip()
    return out[:max_chars]


def read_webpage_content(url: str, max_chars: int = 3500) -> dict:
    """
    Đọc và trích xuất trực tiếp nội dung văn bản chi tiết từ một địa chỉ URL bất kỳ trên Internet.
    """
    if not isinstance(url, str) or not url.strip().startswith(("http://", "https://")):
        return {"success": False, "error": "URL không hợp lệ (cần bắt đầu bằng http:// hoặc https://)."}

    target_url = url.strip()
    limit = max(300, min(12000, int(max_chars or 3500)))
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=HEADERS) as client:
            resp = client.get(target_url)
            if resp.status_code != 200:
                return {"success": False, "error": f"Không thể tải trang web (HTTP {resp.status_code})."}
            title_match = re.search(r"<title[^>]*>([\s\S]*?)</title>", resp.text, flags=re.IGNORECASE)
            page_title = unescape(re.sub(r"\s+", " ", title_match.group(1)).strip()) if title_match else target_url
            content = extract_clean_webpage_text(resp.text, max_chars=limit)
            if not content:
                return {"success": False, "error": "Trang web không chứa văn bản có thể trích xuất."}
            summary = f"📖 **Nội dung trang web: {page_title}**\nNguồn: {target_url}\n\n{content}"
            return {
                "success": True,
                "url": target_url,
                "title": page_title,
                "content": content,
                "text": summary,
                "message": summary,
            }
    except Exception as exc:
        return {"success": False, "error": f"Lỗi khi đọc trang web: {exc}"}


_QUERY_STOPWORDS = {
    "là", "gì", "cái", "nào", "nhất", "hiện", "tại", "nay", "ở", "tại", "việt", "nam",
    "cho", "tôi", "hỏi", "về", "các", "những", "trong", "tháng", "năm", "ngày", "hôm",
    "của", "và", "có", "được", "như", "thế", "sao", "bao", "nhiêu", "2024", "2025", "2026"
}


def _strip_accents(text: str) -> str:
    if not text:
        return ""
    s = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _is_result_relevant(query_str: str, title: str, snippet: str = "") -> bool:
    """
    Kiểm tra độ khớp ngữ nghĩa/từ khóa thực tế giữa kết quả tìm kiếm và câu truy vấn,
    loại bỏ 100% kết quả mồi nhử (decoy) hoặc quảng cáo lạc đề từ công cụ tìm kiếm.
    """
    if not query_str or not title:
        return False
    combined = f"{title} {snippet}".lower()
    combined_ascii = _strip_accents(combined)

    q_words = [
        w for w in re.findall(r"[a-zA-Z0-9àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]+", query_str.lower())
        if len(w) >= 2 and w not in _QUERY_STOPWORDS
    ]
    if not q_words:
        return True

    matched = 0
    for w in q_words:
        w_ascii = _strip_accents(w)
        if re.search(r"\b" + re.escape(w) + r"\b", combined) or re.search(r"\b" + re.escape(w_ascii) + r"\b", combined_ascii):
            matched += 1

    # Nếu truy vấn có >= 2 từ khóa cốt lõi, bắt buộc khớp tối thiểu 2 từ khóa (hoặc >= 50% số từ khóa)
    if len(q_words) >= 2:
        required = max(2, int(len(q_words) * 0.5))
        if matched < required:
            return False
        # Kiểm tra thêm cặp từ khóa đầu tiên (ví dụ 'cổ phiếu', 'bò kho', 'giá vàng') nếu câu truy vấn bắt đầu bằng cụm danh từ
        first_bigram = f"{q_words[0]} {q_words[1]}"
        first_bigram_ascii = _strip_accents(first_bigram)
        if len(q_words) >= 3 and first_bigram not in combined and first_bigram_ascii not in combined_ascii:
            if matched < max(3, int(len(q_words) * 0.65)):
                return False
    else:
        if matched < 1:
            return False

    return True


def _fetch_bing_news_rss(client: httpx.Client, query_str: str, max_n: int = 5) -> list:
    """
    Tìm kiếm bài viết & phân tích chuyên sâu qua Bing News RSS.
    Ưu điểm vượt trội: Trả về URL bài báo gốc thực tế (&url=https://...) để Deep Webpage Reader đọc toàn văn bài viết!
    """
    results = []
    try:
        rss_url = f"https://www.bing.com/news/search?q={quote(query_str)}&format=rss"
        resp = client.get(rss_url)
        if resp.status_code == 200:
            raw_xml = resp.content if isinstance(getattr(resp, "content", None), (bytes, bytearray)) else (resp.text or "").encode("utf-8")
            root = ET.fromstring(raw_xml)
            for item in root.findall("./channel/item"):
                raw_title = (item.findtext("title") or "").strip()
                raw_link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                raw_desc = item.findtext("description") or ""
                clean_desc = unescape(re.sub(r"<.*?>", " ", raw_desc))
                clean_desc = re.sub(r"\s+", " ", clean_desc).strip()

                if not raw_title or not _is_result_relevant(query_str, raw_title, clean_desc):
                    continue

                real_url = raw_link
                m_url = re.search(r"[?&]url=([^&]+)", raw_link)
                if m_url:
                    decoded = unquote(m_url.group(1))
                    if decoded.startswith(("http://", "https://")):
                        real_url = decoded

                snippet = f"[{pub_date}] {clean_desc}" if pub_date else clean_desc
                results.append({
                    "title": raw_title,
                    "snippet": snippet,
                    "url": real_url,
                    "source": "bing_news"
                })
                if len(results) >= max_n:
                    break
    except Exception:
        pass
    return results


def _fetch_bing_web_search(client: httpx.Client, query_str: str, max_n: int = 5) -> list:
    """
    Tìm kiếm toàn bộ mạng Internet (Web tổng hợp: công thức, giá sản phẩm, hướng dẫn, lập trình, địa điểm...)
    qua Bing Web Search kèm bộ lọc kiểm chứng độ khớp từ khóa (_is_result_relevant).
    """
    results = []
    try:
        resp = client.get("https://www.bing.com/search", params={"q": query_str})
        if resp.status_code != 200 or not isinstance(getattr(resp, "text", None), str):
            return []
        blocks = re.findall(r'<li[^>]*class="[^"]*b_algo[^"]*"[^>]*>(.*?)</li>', resp.text, re.DOTALL)
        for b in blocks:
            m_a = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', b, re.DOTALL)
            if not m_a:
                continue
            raw_url, raw_title = m_a.group(1), m_a.group(2)
            title = unescape(re.sub(r"<.*?>", " ", raw_title))
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue

            url = unescape(raw_url)
            m_u = re.search(r"[?&]u=a1([^&]+)", url)
            if m_u:
                try:
                    b64 = m_u.group(1)
                    b64 += "=" * ((4 - len(b64) % 4) % 4)
                    decoded = base64.urlsafe_b64decode(b64).decode("utf-8", errors="ignore")
                    if decoded.startswith(("http://", "https://")):
                        url = decoded
                except Exception:
                    pass

            if "bing.com/aclick" in url.lower():
                continue

            m_p = re.search(r"<p[^>]*>(.*?)</p>", b, re.DOTALL)
            snip = ""
            if m_p:
                snip = unescape(re.sub(r"<.*?>", " ", m_p.group(1)))
                snip = re.sub(r"\s+", " ", snip).strip()

            # Lọc bỏ kết quả mồi nhử / không khớp từ khóa câu hỏi
            if not _is_result_relevant(query_str, title, snip):
                continue

            results.append({
                "title": title,
                "snippet": snip,
                "url": url,
                "source": "web"
            })
            if len(results) >= max_n:
                break
    except Exception:
        pass
    return results


def _fetch_yahoo_web_search(client: httpx.Client, query_str: str, max_n: int = 5) -> list:
    """
    Tìm kiếm toàn bộ mạng Internet (Web tổng hợp: công thức, giá sản phẩm, hướng dẫn, lập trình, địa điểm...)
    qua Yahoo Vietnam Web Search (Không bị lỗi HTTP 202 của DuckDuckGo).
    """
    results = []
    try:
        search_url = f"https://vn.search.yahoo.com/search?p={quote(query_str)}"
        resp = client.get(search_url)
        if resp.status_code != 200:
            return []

        html = resp.text
        titles = re.findall(
            r'<h3[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            html,
            re.DOTALL,
        )
        snippets = re.findall(
            r'<div[^>]*class="[^"]*compText[^"]*"[^>]*>\s*<p[^>]*>(.*?)</p>',
            html,
            re.DOTALL,
        )

        for idx, (raw_u, raw_t) in enumerate(titles):
            url = raw_u
            if "RU=" in url:
                m_ru = re.search(r"RU=([^/]+)", url)
                if m_ru:
                    url = unquote(m_ru.group(1))
            if any(skip in url.lower() for skip in ("search.yahoo.com", "r.search.yahoo.com", "bing.com/aclick")):
                continue

            # Làm sạch breadcrumb dính ở đầu tiêu đề Yahoo (vd: 'www.abc.com › blogTiêu đề')
            clean_t = unescape(re.sub(r"<.*?>", " ", raw_t))
            clean_t = re.sub(r"^[^\s]+\.[^\s]+(?:\s*›\s*[^\s]+)*\s*", "", clean_t).strip()
            clean_t = re.sub(r"\s+", " ", clean_t).strip()
            if not clean_t or clean_t.lower() in ("hình ảnh", "video", "tin tức"):
                continue

            snip = ""
            if idx < len(snippets):
                snip = unescape(re.sub(r"<.*?>", " ", snippets[idx]))
                snip = re.sub(r"\s+", " ", snip).strip()

            results.append({
                "title": clean_t,
                "snippet": snip,
                "url": url,
                "source": "web"
            })
            if len(results) >= max_n:
                break
    except Exception:
        pass
    return results


def _fetch_google_news_rss(client: httpx.Client, query_str: str, max_n: int = 4) -> list:
    """Tìm kiếm tin tức và sự kiện thời gian thực qua Google News Vietnam RSS (Luôn trả HTTP 200)."""
    results = []
    try:
        rss_url = f"https://news.google.com/rss/search?q={quote(query_str)}&hl=vi&gl=VN&ceid=VN:vi"
        resp = client.get(rss_url)
        if resp.status_code == 200:
            root = ET.fromstring(resp.content)
            for item in root.findall("./channel/item")[:max_n]:
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                source = (item.findtext("source") or "Google News").strip()
                raw_desc = item.findtext("description") or ""
                clean_desc = unescape(re.sub(r"<.*?>", " ", raw_desc))
                clean_desc = re.sub(r"\s+", " ", clean_desc).strip()
                snippet = f"[{source} • {pub_date}] {clean_desc}" if pub_date else f"[{source}] {clean_desc}"
                results.append({
                    "title": unescape(raw_title),
                    "snippet": snippet[:320],
                    "url": link,
                    "source": "news"
                })
    except Exception:
        pass
    return results


def _fetch_wikipedia_vi(client: httpx.Client, query_str: str, max_n: int = 2) -> list:
    """Tìm kiếm bách khoa toàn thư mở Wikipedia Tiếng Việt API."""
    results = []
    try:
        api_url = (
            "https://vi.wikipedia.org/w/api.php"
            f"?action=query&list=search&srsearch={quote(query_str)}&utf8=&format=json&srlimit={max_n}"
        )
        resp = client.get(api_url)
        if resp.status_code == 200:
            search_items = resp.json().get("query", {}).get("search", [])
            for item in search_items[:max_n]:
                title = item.get("title", "")
                snippet = unescape(re.sub(r"<.*?>", "", item.get("snippet", "")).strip())
                url = f"https://vi.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
                if title and snippet:
                    results.append({
                        "title": f"Wikipedia: {title}",
                        "snippet": snippet,
                        "url": url,
                        "source": "wikipedia"
                    })
    except Exception:
        pass
    return results


def get_live_gold_and_fx_price(query_hint: str = "") -> dict:
    """
    Lấy trực tiếp bảng giá vàng SJC, vàng nhẫn 9999 tại Việt Nam, giá vàng thế giới (XAU/USD),
    Bitcoin (BTC/USD) hoặc tỷ giá USD/VND thời gian thực theo đúng trọng tâm câu hỏi.
    """
    hint_lower = (query_hint or "").lower()
    want_btc = any(k in hint_lower for k in ("bitcoin", "btc", "bircoin", "crypto", "tiền ảo", "tien ao"))
    want_fx = any(k in hint_lower for k in ("usd", "đô la", "do la", "tỷ giá", "ty gia", "ngoại tệ"))
    want_gold = any(k in hint_lower for k in ("vàng", "vang", "sjc", "9999")) or (not want_btc and not want_fx)

    sjc_rows = []
    world_gold_usd = None
    usd_vnd = None
    btc_usd = None
    btc_high = None
    btc_low = None
    btc_prev = None
    headlines = []

    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=HEADERS) as client:
            # 1. Chỉ lấy bảng giá vàng SJC & Nhẫn 9999 trong nước khi người dùng hỏi về Vàng (hoặc tổng hợp)
            if want_gold:
                try:
                    r_gold = client.get("https://webgia.com/gia-vang/sjc/")
                    if r_gold.status_code == 200:
                        tr_list = re.findall(r"<tr[^>]*>(.*?)</tr>", r_gold.text, re.DOTALL)
                        for row_html in tr_list:
                            cells = [
                                unescape(re.sub(r"<.*?>", "", c).strip())
                                for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row_html, re.DOTALL)
                            ]
                            nums = [c for c in cells if re.match(r"^\d{1,3}(?:\.\d{3}){2}$", c)]
                            if len(nums) >= 2:
                                buy_chi = nums[0]
                                sell_chi = nums[1]
                                label_parts = [c for c in cells if c not in nums and "webgia" not in c.lower() and c]
                                label = " - ".join(label_parts) if label_parts else "Vàng SJC"
                                try:
                                    buy_luong = int(buy_chi.replace(".", "")) * 10 / 1_000_000
                                    sell_luong = int(sell_chi.replace(".", "")) * 10 / 1_000_000
                                    sjc_rows.append({
                                        "type": label,
                                        "buy_per_chi": f"{buy_chi} đ/chỉ",
                                        "sell_per_chi": f"{sell_chi} đ/chỉ",
                                        "buy_per_luong": f"{buy_luong:,.2f} triệu/lượng",
                                        "sell_per_luong": f"{sell_luong:,.2f} triệu/lượng",
                                    })
                                except Exception:
                                    sjc_rows.append({
                                        "type": label,
                                        "buy_per_chi": f"{buy_chi} đ/chỉ",
                                        "sell_per_chi": f"{sell_chi} đ/chỉ",
                                    })
                            if len(sjc_rows) >= 5:
                                break
                except Exception:
                    pass

            # 2. Lấy giá vàng thế giới (GC=F), tỷ giá USD/VND (VND=X) và Bitcoin (BTC-USD)
            for sym, attr in [("GC=F", "gold"), ("VND=X", "fx"), ("BTC-USD", "btc")]:
                try:
                    r_yf = client.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=2d")
                    if r_yf.status_code == 200:
                        meta = r_yf.json().get("chart", {}).get("result", [{}])[0].get("meta", {})
                        price = meta.get("regularMarketPrice")
                        if attr == "gold":
                            world_gold_usd = price
                        elif attr == "fx":
                            usd_vnd = price
                        elif attr == "btc":
                            btc_usd = price
                            btc_high = meta.get("regularMarketDayHigh")
                            btc_low = meta.get("regularMarketDayLow")
                            btc_prev = meta.get("chartPreviousClose")
                except Exception:
                    pass

            # 3. Lấy điểm tin đúng trọng tâm chủ đề người dùng hỏi
            if want_btc and not want_gold:
                news_q = "giá Bitcoin BTC thị trường crypto hôm nay"
            elif want_fx and not want_gold:
                news_q = "tỷ giá USD VND ngân hàng hôm nay"
            else:
                news_q = "giá vàng SJC 9999 hôm nay"
            headlines = _fetch_google_news_rss(client, news_q, max_n=3)
    except Exception as exc:
        return {"success": False, "error": f"Không thể lấy dữ liệu thị trường trực tuyến: {exc}"}

    if not sjc_rows and not world_gold_usd and not btc_usd and not usd_vnd and not headlines:
        return {"success": False, "error": "Không thể kết nối tới máy chủ dữ liệu thị trường."}

    # Trình bày đúng trọng tâm câu hỏi (Không nhồi bảng giá vàng khi người dùng chỉ hỏi Bitcoin hoặc USD)
    if want_btc and not want_gold:
        lines = ["₿ **Cập Nhật Giá Bitcoin (BTC) Thời Gian Thực Hôm Nay:**\n"]
        if btc_usd:
            lines.append(f"• Giá Bitcoin hiện tại (BTC/USD): **{btc_usd:,.2f} USD**")
            if usd_vnd:
                btc_vnd = btc_usd * usd_vnd
                lines.append(f"• Quy đổi tiền Việt (theo tỷ giá {usd_vnd:,.0f} đ/USD): **~{btc_vnd:,.0f} VNĐ / 1 BTC** (~{btc_vnd / 1_000_000_000:,.2f} tỷ VNĐ)")
            if btc_prev and btc_prev > 0:
                diff = btc_usd - btc_prev
                pct = (diff / btc_prev) * 100
                sign = "+" if diff >= 0 else ""
                lines.append(f"• Biến động 24h: **{sign}{diff:,.2f} USD ({sign}{pct:.2f}%)**")
            if btc_high and btc_low:
                lines.append(f"• Biên độ trong ngày: Thấp nhất **{btc_low:,.1f} USD** — Cao nhất **{btc_high:,.1f} USD**")
            lines.append("")
    elif want_fx and not want_gold:
        lines = ["💵 **Cập Nhật Tỷ Giá USD/VND Thời Gian Thực Hôm Nay:**\n"]
        if usd_vnd:
            lines.append(f"• Tỷ giá USD/VND quốc tế tham chiếu: **{usd_vnd:,.0f} VNĐ / 1 USD**")
            lines.append(f"• Quy đổi nhanh: **100 USD ≈ {usd_vnd * 100:,.0f} VNĐ** | **1,000 USD ≈ {usd_vnd * 1000:,.0f} VNĐ**\n")
    else:
        lines = ["💰 **Cập nhật Giá Vàng, Tiền Tệ & Thị Trường Thời Gian Thực Hôm Nay:**\n"]
        if sjc_rows:
            lines.append("🇻🇳 **Giá vàng trong nước (SJC & Nhẫn 9999):**")
            for r in sjc_rows:
                if "buy_per_luong" in r:
                    lines.append(
                        f"• **{r['type']}**: Mua vào **{r['buy_per_luong']}** ({r['buy_per_chi']}) | "
                        f"Bán ra **{r['sell_per_luong']}** ({r['sell_per_chi']})"
                    )
                else:
                    lines.append(f"• **{r['type']}**: Mua vào {r['buy_per_chi']} | Bán ra {r['sell_per_chi']}")
            lines.append("")

        if world_gold_usd or usd_vnd or btc_usd:
            lines.append("🌍 **Thị trường quốc tế & Tỷ giá:**")
            if world_gold_usd:
                lines.append(f"• Giá vàng thế giới (XAU/USD): **{world_gold_usd:,.1f} USD/oz**")
            if usd_vnd:
                lines.append(f"• Tỷ giá USD/VND tham chiếu: **{usd_vnd:,.0f} VNĐ/USD**")
            if btc_usd and want_btc:
                lines.append(f"• Giá Bitcoin (BTC/USD): **{btc_usd:,.1f} USD**")
            lines.append("")

    if headlines:
        lines.append("📰 **Tin tức thị trường liên quan mới nhất:**")
        for idx, h in enumerate(headlines, 1):
            lines.append(f"{idx}. {h['title']}")

    text_out = "\n".join(lines).strip()
    return {
        "success": True,
        "sjc": sjc_rows,
        "world_gold_usd": world_gold_usd,
        "usd_vnd": usd_vnd,
        "btc_usd": btc_usd,
        "results": headlines,
        "text": text_out,
        "message": text_out
    }


def resolve_gold_or_fx_fast_query(user_message: str) -> str:
    """
    Xử lý tức thì câu hỏi trực tiếp về giá vàng, tỷ giá USD hoặc giá Bitcoin đúng trọng tâm chủ đề.
    Các câu hỏi tra cứu tổng quát sẽ được chuyển qua AI đọc hiểu để tổng hợp câu trả lời chính xác.
    """
    if not isinstance(user_message, str) or not user_message.strip():
        return None
    s = user_message.strip().lower()
    gold_keywords = ("giá vàng", "gia vang", "vàng sjc", "vàng 9999")
    btc_fx_keywords = ("tỷ giá usd", "giá đô la", "gia usd", "giá bitcoin", "gia bitcoin", "giá bircoin", "giá btc")
    if any(k in s for k in gold_keywords):
        res = get_live_gold_and_fx_price()
        if res.get("success"):
            return res.get("text")
    if any(k in s for k in btc_fx_keywords):
        try:
            res = get_live_gold_and_fx_price(user_message)
        except TypeError:
            res = get_live_gold_and_fx_price()
        if res.get("success"):
            return res.get("text")
    return None


def web_search(query, max_results=4, deep_read=True):
    """
    Công cụ tra cứu Internet vạn năng (Universal Internet Search & Deep Page Reader):
      1. Chuyên biệt theo đúng chủ đề cho Giá Vàng / Tỷ giá USD / Giá Bitcoin.
      2. Tìm kiếm bài viết chuyên sâu có URL gốc (Bing News RSS) & tìm kiếm toàn mạng có lọc độ khớp từ khóa (_is_result_relevant).
      3. Kết hợp Tin tức thời sự (Google News Vietnam RSS) & Bách khoa toàn thư (Wikipedia Tiếng Việt).
      4. Tự động vào đọc trích xuất nội dung chi tiết tối đa 2 bài viết hàng đầu (Deep Webpage Extraction).
    """
    if not isinstance(query, str) or not query.strip():
        return {"success": False, "error": "Truy vấn tìm kiếm không được để trống."}

    query_str = query.strip()
    q_lower = query_str.lower()

    # Nếu là URL trực tiếp, đọc thẳng nội dung trang web đó
    if query_str.startswith(("http://", "https://")) and " " not in query_str:
        page_res = read_webpage_content(query_str)
        if page_res.get("success"):
            return {
                "success": True,
                "query": query_str,
                "results": [{"title": page_res["title"], "snippet": page_res["content"][:300], "url": query_str}],
                "text": page_res["text"]
            }

    # Nếu truy vấn hỏi trực tiếp về giá vàng, tỷ giá USD hoặc Bitcoin
    if any(k in q_lower for k in ("giá vàng", "gia vang", "vàng sjc", "vàng 9999", "tỷ giá usd", "giá đô la", "giá bitcoin", "giá bircoin", "giá btc")):
        try:
            gold_res = get_live_gold_and_fx_price(query_str)
        except TypeError:
            gold_res = get_live_gold_and_fx_price()
        if gold_res.get("success"):
            return {
                "success": True,
                "query": query_str,
                "results": gold_res.get("results", []),
                "text": gold_res["text"]
            }

    try:
        max_n = int(max_results)
        max_n = max(1, min(10, max_n))
    except (ValueError, TypeError):
        max_n = 4

    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, headers=HEADERS) as client:
            results = []
            seen_urls = set()

            def _add_items(items):
                for it in items:
                    u = it.get("url", "")
                    if u and u in seen_urls:
                        continue
                    if u:
                        seen_urls.add(u)
                    results.append(it)

            # Nguồn 1: DuckDuckGo HTML (Có kiểm chứng độ khớp từ khóa)
            try:
                resp = client.post("https://html.duckduckgo.com/html/", data={"q": query_str})
                if resp.status_code == 200 and isinstance(getattr(resp, "text", None), str):
                    html = resp.text
                    titles = re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.DOTALL)
                    snippets = re.findall(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', html, re.DOTALL)
                    count = min(len(titles), len(snippets), max_n)
                    ddg_items = []
                    for i in range(count):
                        url, raw_title = titles[i]
                        title = unescape(re.sub(r"<.*?>", "", raw_title).strip())
                        snippet = unescape(re.sub(r"<.*?>", "", snippets[i]).strip())
                        if "uddg=" in url:
                            m_uddg = re.search(r"uddg=([^&]+)", url)
                            if m_uddg:
                                url = unquote(m_uddg.group(1))
                        if _is_result_relevant(query_str, title, snippet):
                            ddg_items.append({"title": title, "snippet": snippet, "url": url, "source": "web"})
                    _add_items(ddg_items)
            except Exception:
                pass

            # Nguồn 2: Bing General Web Search (Có lọc loại bỏ 100% kết quả mồi nhử lạc đề)
            if len(results) < max_n:
                _add_items(_fetch_bing_web_search(client, query_str, max_n=max_n))

            # Nguồn 3: Bing News RSS (Trả về bài báo đúng chủ đề kèm URL gốc thực tế để đọc sâu toàn văn)
            if len(results) < max_n:
                _add_items(_fetch_bing_news_rss(client, query_str, max_n=max_n))

            # Nguồn 4: Yahoo Vietnam General Web Search
            if len(results) < max_n:
                _add_items(_fetch_yahoo_web_search(client, query_str, max_n=max_n))

            # Nguồn 5: Google News Vietnam RSS (Tin tức & sự kiện mới nhất tại Việt Nam)
            if len(results) < max_n:
                _add_items(_fetch_google_news_rss(client, query_str, max_n=max(2, max_n - len(results))))

            # Nguồn 6: Wikipedia Tiếng Việt API (Kiến thức bách khoa)
            if len(results) < max_n:
                _add_items(_fetch_wikipedia_vi(client, query_str, max_n=2))

            if not results:
                return {
                    "success": True,
                    "query": query_str,
                    "results": [],
                    "text": f"Không tìm thấy kết quả trực tuyến nào cho từ khóa: \"{query_str}\"."
                }

            selected = results[:max_n]

            # Deep Webpage Extraction: Tự động đọc sâu nội dung lên tới 2 trang web hàng đầu có URL thật
            deep_excerpts = []
            if deep_read:
                for cand in selected[:3]:
                    cand_url = cand.get("url", "")
                    if cand_url.startswith(("http://", "https://")) and "news.google.com" not in cand_url and "bing.com/news/apiclick" not in cand_url:
                        try:
                            r_page = client.get(cand_url, timeout=5.0)
                            if r_page.status_code == 200 and isinstance(getattr(r_page, "text", None), str) and len(r_page.text) > 500:
                                extracted = extract_clean_webpage_text(r_page.text, max_chars=1800)
                                if len(extracted) >= 120:
                                    deep_excerpts.append(f"📖 **Trích xuất chi tiết từ [{cand['title']}] ({cand_url}):**\n{extracted}")
                                    if len(deep_excerpts) >= 2:
                                        break
                        except Exception:
                            continue

            deep_excerpt = "\n\n".join(deep_excerpts)
            summary_lines = [f"🌐 **Kết quả tra cứu Internet cho \"{query_str}\":**\n"]
            if deep_excerpt:
                summary_lines.append(deep_excerpt + "\n")
                summary_lines.append("🔗 **Các nguồn tham khảo hàng đầu:**")

            for idx, item in enumerate(selected, 1):
                summary_lines.append(f"{idx}. **{item['title']}**")
                if item.get("snippet"):
                    summary_lines.append(f"   {item['snippet']}")
                if item.get("url"):
                    summary_lines.append(f"   Nguồn: {item['url']}\n")

            return {
                "success": True,
                "query": query_str,
                "results": selected,
                "deep_excerpt": deep_excerpt,
                "text": "\n".join(summary_lines).strip()
            }
    except Exception as exc:
        return {
            "success": False,
            "error": f"Không thể thực hiện tìm kiếm Internet: {exc}"
        }


def get_daily_news(category="moi_nhat", limit=5):
    """
    Thu thập tin tức thời gian thực trong ngày từ nguồn tin uy tín (VnExpress RSS).
    """
    cat = category.strip().lower() if isinstance(category, str) else "moi_nhat"
    rss_url = RSS_FEEDS.get(cat, RSS_FEEDS["moi_nhat"])

    try:
        lim = int(limit)
        lim = max(1, min(10, lim))
    except (ValueError, TypeError):
        lim = 5

    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=HEADERS) as client:
            resp = client.get(rss_url)
            if resp.status_code != 200:
                return {"success": False, "error": f"Lỗi nạp tin tức HTTP {resp.status_code}"}

            root = ET.fromstring(resp.content)
            items = root.findall("./channel/item")

            news_list = []
            for item in items[:lim]:
                title_el = item.find("title")
                desc_el = item.find("description")
                link_el = item.find("link")
                pub_el = item.find("pubDate")

                title = title_el.text.strip() if title_el is not None and title_el.text else "Không tiêu đề"
                raw_desc = desc_el.text if desc_el is not None and desc_el.text else ""
                desc = unescape(re.sub(r"<.*?>", "", raw_desc).strip())
                link = link_el.text.strip() if link_el is not None and link_el.text else ""
                pub_date = pub_el.text.strip() if pub_el is not None and pub_el.text else ""

                news_list.append({
                    "title": title,
                    "summary": desc,
                    "link": link,
                    "published": pub_date
                })

            if not news_list:
                return {"success": True, "news": [], "text": "Hiện tại chưa có bản tin mới nào."}

            output_lines = [f"📰 Điểm tin tức cập nhật mới nhất ({cat}):\n"]
            for idx, n in enumerate(news_list, 1):
                output_lines.append(f"{idx}. **{n['title']}**")
                if n["summary"]:
                    output_lines.append(f"   {n['summary']}")
                if n["link"]:
                    output_lines.append(f"   Link: {n['link']}")
                output_lines.append("")

            return {
                "success": True,
                "news": news_list,
                "text": "\n".join(output_lines)
            }
    except Exception as exc:
        return {"success": False, "error": f"Không thể tải bản tin RSS: {exc}"}
