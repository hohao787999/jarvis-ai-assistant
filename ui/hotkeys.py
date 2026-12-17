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
        actions = {
            1: 'summon',
            2: 'stop',
            3: 'screen',
            4: 'read_selection',
            5: 'read_selection',
            6: 'translate_selection',
            7: 'translate_selection',
        }
        for ident, mod, key, desc in [
            (1, 0x0001 | 0x0002 | 0x4000, ord('J'), 'Ctrl+Alt+J'),
            (2, 0x0001 | 0x0002 | 0x4000, ord('K'), 'Ctrl+Alt+K'),
            (3, 0x0001 | 0x0002 | 0x4000, ord('S'), 'Ctrl+Alt+S'),
            (4, 0x0001 | 0x0002 | 0x4000, ord('R'), 'Ctrl+Alt+R'),
            (5, 0x4000, 0x78, 'F9'),
            (6, 0x4000, 0x79, 'F10'),
            (7, 0x0001 | 0x0002 | 0x4000, ord('T'), 'Ctrl+Alt+T'),
        ]:
            if user32.RegisterHotKey(None, ident, mod, key):
                registered.append(ident)
            else:
                self.emit({'kind': 'notice', 'text': f'{desc} đang bị ứng dụng khác sử dụng.'})
        self.ready.set()
        try:
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == 0x0312:
                    self.emit({'kind': actions.get(message.wParam, 'summon')})
        finally:
            for ident in registered:
                user32.UnregisterHotKey(None, ident)

    def close(self):
        if self.ready.wait(1) and self.thread_id:
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)
        if self.thread:
            self.thread.join(timeout=1)
