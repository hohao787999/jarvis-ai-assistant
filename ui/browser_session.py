"""A desktop-owned authenticated Windows pipe; no debugging port or saved cookies."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import uuid
import sys
import psutil
import queue
from ui.controller import ROOT, python_executable


def browser_command():
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--browser-session']
    return [python_executable(), '-X', 'utf8', '-B', '-m', 'ui.browser_session']


class BrowserService:
    def __init__(self):
        self.process = None

    def start(self):
        if self.process is not None and self.process.poll() is None:
            return
        address = r'\\.\pipe\JarvisBrowser-' + uuid.uuid4().hex
        key = secrets.token_hex(32)
        env = dict(os.environ, JARVIS_BROWSER_PIPE=address, JARVIS_BROWSER_KEY=key)
        self.process = subprocess.Popen(browser_command(),
                                        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, encoding='utf-8', creationflags=subprocess.CREATE_NO_WINDOW)
        # Pipe readiness is awaited only by browser callers, never by Tk.
        os.environ.update(JARVIS_BROWSER_PIPE=address, JARVIS_BROWSER_KEY=key)

    def stop(self):
        process = self.process
        if process is None:
            return
        if process.poll() is None:
            children = []
            try:
                parent = psutil.Process(process.pid)
                parent.suspend()
                children = parent.children(recursive=True)
                for child in children:
                    try: child.suspend()
                    except psutil.Error: pass
            except psutil.Error:
                pass
            try:
                process.kill()
            except OSError:
                if process.poll() is None:
                    raise
            for child in reversed(children):
                try: child.kill()
                except psutil.Error: pass
            process.wait(timeout=3)
        if process.stdout:
            process.stdout.close()
        self.process = None
        os.environ.pop('JARVIS_BROWSER_PIPE', None)
        os.environ.pop('JARVIS_BROWSER_KEY', None)


def main():
    from multiprocessing.connection import Listener
    from tools.browser_engine import BrowserEngine
    engine = BrowserEngine()
    with Listener(os.environ['JARVIS_BROWSER_PIPE'], family='AF_PIPE',
                  authkey=bytes.fromhex(os.environ['JARVIS_BROWSER_KEY'])) as listener:
        print('READY', flush=True)
        pending = queue.Queue(maxsize=8)
        def accept_requests():
            while True:
                try:
                    connection = listener.accept()
                    if not connection.poll(5):
                        connection.close()
                        continue
                    payload = json.loads(connection.recv_bytes(20000).decode('utf-8'))
                    pending.put((connection, payload))
                except (OSError, EOFError, ValueError):
                    continue
        threading.Thread(target=accept_requests, daemon=True).start()
        try:
            while True:
                try:
                    connection, payload = pending.get(timeout=0.05)
                except queue.Empty:
                    # Playwright's synchronous dispatcher must keep pumping routes.
                    if engine.page is not None and not engine.page.is_closed():
                        engine.page.wait_for_timeout(50)
                    continue
                with connection:
                    try:
                        result = engine.execute(payload)
                    except Exception as exc:
                        result = {'success': False, 'error': str(exc)}
                    try:
                        connection.send_bytes(json.dumps(result, ensure_ascii=False).encode('utf-8'))
                    except (OSError, EOFError):
                        pass
        finally:
            engine.close()


if __name__ == '__main__':
    main()
