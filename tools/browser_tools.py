"""Client for the desktop-owned browser session; no executable page instructions."""
import json
import os
import threading
import queue
import time
from multiprocessing.connection import Client


def _exchange(action, _cancelled=None, **arguments):
    address = os.environ.get('JARVIS_BROWSER_PIPE')
    key = os.environ.get('JARVIS_BROWSER_KEY')
    if not address or not key:
        return {'success': False, 'error': 'Hãy mở Jarvis desktop để dùng phiên trình duyệt.'}
    try:
        deadline = time.monotonic() + 5
        while True:
            try:
                connection = Client(address, family='AF_PIPE', authkey=bytes.fromhex(key))
                break
            except FileNotFoundError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        with connection:
            if _cancelled is not None and _cancelled.is_set():
                return {'success': False, 'error': 'Yêu cầu đã hết hạn trước khi gửi.'}
            connection.send_bytes(json.dumps({'action': action, **arguments}).encode('utf-8'))
            if not connection.poll(25):
                return {'success': False, 'error': 'Trình duyệt hết thời gian chờ. Nhấn Dừng để đóng phiên trước khi thử lại.'}
            return json.loads(connection.recv_bytes(100000).decode('utf-8'))
    except (OSError, ValueError, EOFError) as exc:
        return {'success': False, 'error': f'Không kết nối được phiên trình duyệt: {exc}'}


def _request(action, **arguments):
    result = queue.Queue(maxsize=1)
    cancelled = threading.Event()
    def exchange():
        try:
            result.put(_exchange(action, _cancelled=cancelled, **arguments))
        except Exception as exc:
            result.put({'success': False, 'error': str(exc)})
    threading.Thread(target=exchange, daemon=True).start()
    try:
        return result.get(timeout=30)
    except queue.Empty:
        cancelled.set()
        return {'success': False, 'error': 'Kết nối trình duyệt quá hạn. Nhấn Dừng trước khi thử lại; thao tác có thể đã thực hiện.'}


def browser_open(url):
    return _request('open', url=url)


def browser_read(offset=0):
    return _request('read', offset=offset)


def browser_click(url, role, name):
    return _request('click', url=url, role=role, name=name)


def browser_fill(url, label, value):
    return _request('fill', url=url, label=label, value=value)


def browser_close():
    return _request('close')


def browser_inspect():
    return _request('inspect')


def browser_navigate(direction):
    return _request('navigate', direction=direction)
