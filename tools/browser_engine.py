"""Small fixed browser vocabulary. Page text never becomes code or permission."""
import json
from pathlib import Path
from urllib.parse import urlsplit, urljoin

from paths import get_settings_path
SETTINGS_PATH = get_settings_path()


def checked_url(url, allowed_hosts):
    if not isinstance(url, str) or len(url) > 3000 or any(c.isspace() for c in url):
        raise ValueError('URL không hợp lệ.')
    parsed = urlsplit(url)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Chỉ hỗ trợ URL HTTP/HTTPS không chứa thông tin đăng nhập.')
    if parsed.hostname.lower() not in allowed_hosts:
        raise PermissionError('Website chưa được cấp quyền trong browser.allowed_hosts.')
    return url


class BrowserEngine:
    def __init__(self, settings=None):
        self.settings = settings
        self.playwright = self.browser = self.page = None

    def _settings(self):
        config = self.settings if self.settings is not None else json.loads(SETTINGS_PATH.read_text(encoding='utf-8')).get('browser', {})
        if config.get('enabled') is not True:
            raise PermissionError('Điều khiển trình duyệt chưa được bật trong cấu hình.')
        hosts = config.get('allowed_hosts', [])
        if not isinstance(hosts, list) or any(not isinstance(h, str) or not h for h in hosts):
            raise ValueError('Danh sách website không hợp lệ.')
        return config, {h.lower() for h in hosts}

    def _launch(self):
        if self.page is not None and not self.page.is_closed():
            return
        self.close()
        from playwright.sync_api import sync_playwright
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel='msedge', headless=False)
        context = self.browser.new_context(accept_downloads=False, service_workers='block')
        context.set_default_timeout(8000)
        context.set_default_navigation_timeout(15000)
        def route_request(route):
            try:
                _, hosts = self._settings()
                checked_url(route.request.url, hosts)
                route.continue_()
            except Exception:
                route.abort()
        context.route('**/*', route_request)
        context.route_web_socket('**/*', lambda socket: socket.close())
        self.page = context.new_page()
        # Popups and downloads cannot silently create a new task or local file.
        context.on('page', lambda page: page.close() if page != self.page else None)
        self.page.on('dialog', lambda dialog: dialog.dismiss())
        self.page.on('download', lambda download: download.cancel())

    def close(self):
        try:
            if self.browser:
                self.browser.close()
        finally:
            self.browser = self.page = None
            if self.playwright:
                self.playwright.stop()
                self.playwright = None

    def snapshot(self, offset=0):
        if type(offset) is not int or not 0 <= offset <= 500000:
            raise ValueError('Vị trí đọc không hợp lệ.')
        _, hosts = self._settings()
        checked_url(self.page.url, hosts)
        text = self.page.locator('body').inner_text(timeout=8000)
        return {'success': True, 'url': self.page.url, 'title': self.page.title(),
                'text': text[offset:offset+12000], 'offset':offset,
                'next_offset':offset+12000 if len(text)>offset+12000 else None,
                'truncated': len(text)>offset+12000}

    def inspect_elements(self):
        _, hosts = self._settings()
        checked_url(self.page.url, hosts)
        buttons = []
        for loc in self.page.get_by_role('button').all()[:25]:
            try:
                name = (loc.inner_text() or '').strip() or loc.get_attribute('aria-label') or loc.get_attribute('value') or ''
                name = name.strip()
                if name and name not in buttons and len(name) <= 100:
                    buttons.append(name)
            except Exception:
                pass

        links = []
        for loc in self.page.get_by_role('link').all()[:35]:
            try:
                name = (loc.inner_text() or '').strip() or loc.get_attribute('aria-label') or ''
                name = name.strip()
                if name and name not in links and len(name) <= 100:
                    links.append(name)
            except Exception:
                pass

        inputs = []
        for loc in self.page.locator('input:not([type="hidden"]):not([type="password"]), textarea').all()[:15]:
            try:
                label = loc.get_attribute('aria-label') or loc.get_attribute('placeholder') or loc.get_attribute('name') or ''
                label = label.strip()
                if label and label not in inputs and len(label) <= 100:
                    inputs.append(label)
            except Exception:
                pass

        summary_parts = [
            f"Trang: {self.page.title()} ({self.page.url})",
            f"Các nút bấm (buttons): {', '.join(buttons) if buttons else 'Không có'}",
            f"Các liên kết tiêu biểu (links): {', '.join(links) if links else 'Không có'}",
            f"Các ô nhập (inputs): {', '.join(inputs) if inputs else 'Không có'}"
        ]
        return {
            'success': True,
            'url': self.page.url,
            'title': self.page.title(),
            'buttons': buttons,
            'links': links,
            'inputs': inputs,
            'text': '\n'.join(summary_parts)
        }

    def execute(self, request):
        try:
            action = request.get('action')
            config, hosts = self._settings()
            if action == 'close':
                self.close()
                return {'success':True, 'text':'Đã đóng phiên trình duyệt Jarvis.'}
            if action == 'open':
                url = checked_url(request['url'], hosts)
                self._launch()
                self.page.goto(url, wait_until='domcontentloaded')
                return self.snapshot()
            if self.page is None or self.page.is_closed():
                raise ValueError('Chưa có trang đang mở. Hãy yêu cầu mở URL trước.')
            if action == 'read':
                return self.snapshot(request.get('offset',0))
            if action == 'inspect':
                return self.inspect_elements()
            if action == 'navigate':
                direction = request.get('direction')
                if direction not in {'back', 'forward', 'reload'}:
                    raise ValueError('Chỉ hỗ trợ navigate: back, forward, reload.')
                if direction == 'back':
                    self.page.go_back(wait_until='domcontentloaded')
                elif direction == 'forward':
                    self.page.go_forward(wait_until='domcontentloaded')
                elif direction == 'reload':
                    self.page.reload(wait_until='domcontentloaded')
                return self.snapshot()
            if action not in {'click','fill'}:
                raise ValueError('Thao tác trình duyệt không được hỗ trợ.')
            if config.get('allow_interactions') is not True:
                raise PermissionError('Chưa cấp quyền bấm hoặc nhập liệu.')
            checked_url(request['url'], hosts)
            if self.page.url != request['url']:
                raise ValueError('Trang đã đổi sau yêu cầu. Đọc lại trang rồi xác nhận thao tác mới.')
            if action == 'click':
                if request['role'] not in {'button','link'}:
                    raise ValueError('Chỉ bấm nút hoặc liên kết có tên rõ ràng.')
                target = self.page.get_by_role(request['role'], name=request['name'], exact=True)
                if target.count() != 1:
                    raise ValueError('Không tìm thấy duy nhất một nút/liên kết. Hãy làm rõ tên.')
                if request['role'] == 'link':
                    checked_url(urljoin(self.page.url,target.get_attribute('href') or ''),hosts)
                target.click(timeout=8000)
            else:
                value = request['value']
                if not isinstance(value, str) or len(value)>2000:
                    raise ValueError('Nội dung nhập tối đa 2.000 ký tự.')
                target = self.page.get_by_label(request['label'], exact=True)
                target = target.or_(self.page.get_by_placeholder(request['label'], exact=True))
                for item in self.page.locator('input, textarea').all():
                    if item.get_attribute('name') == request['label']:
                        target = target.or_(item)
                if target.count() != 1:
                    raise ValueError('Không tìm thấy duy nhất một ô nhập có nhãn này.')
                if target.get_attribute('type') in {'password','file','hidden'}:
                    raise PermissionError('Chưa hỗ trợ mật khẩu, tệp hoặc trường ẩn.')
                target.fill(value, timeout=8000)
            try:
                return self.snapshot()
            except Exception as exc:
                return {'success':True, 'text':f'Đã thực hiện thao tác {action}, nhưng chưa đọc được trang kết quả: {exc}. Không tự lặp lại thao tác.'}
        except Exception as exc:
            return {'success': False, 'error': str(exc)}
