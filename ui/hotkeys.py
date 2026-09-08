"""Register named Windows hotkeys; no keyboard hook or key logging."""
import ctypes
from ctypes import wintypes
import threading


class Hotkeys:
    def __init__(self, emit):
        self.emit = emit
        self.thread = None
        self.thread_id = None
        self.ready = threading.Event()

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name='jarvis-hotkeys')
        self.thread.start()

    def _run(self):
        user32 = ctypes.windll.user32
        self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        registered = []
        for ident, key, action in [(1, ord('J'), 'summon'), (2, ord('K'), 'stop')]:
            if user32.RegisterHotKey(None, ident, 0x0001 | 0x0002 | 0x4000, key):
                registered.append(ident)
            else:
                self.emit({'kind': 'notice', 'text': f'Ctrl+Alt+{chr(key)} đang bị ứng dụng khác sử dụng. Bạn vẫn có thể dùng icon khay hệ thống.'})
        self.ready.set()
        try:
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == 0x0312:
                    self.emit({'kind': 'summon' if message.wParam == 1 else 'stop'})
        finally:
            for ident in registered:
                user32.UnregisterHotKey(None, ident)

    def close(self):
        if self.ready.wait(1) and self.thread_id:
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)
        if self.thread:
            self.thread.join(timeout=1)
