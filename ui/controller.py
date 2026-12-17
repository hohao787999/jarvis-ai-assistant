"""One supervised request at a time; UI owns approval and cancellation."""
import json
from pathlib import Path
import subprocess
import sys
import threading
import uuid
import tempfile
import psutil

if getattr(sys, 'frozen', False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent


def python_executable():
    # pythonw works without a console, but a worker uses explicit pipes.
    return str(Path(sys.executable).with_name('python.exe'))


def worker_command():
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--worker']
    return [python_executable(), '-X', 'utf8', '-B', '-m', 'ui.worker']


class Controller:
    def __init__(self, emit, source='task'):
        self.emit = emit
        self.source = source
        self.process = None
        self.request_id = None
        self.lock = threading.Lock()
        self.temporary = {}

    @property
    def busy(self):
        return self.process is not None and self.process.poll() is None

    def start(self, kind, text='', settings=None):
        if self.busy:
            return False
        self.request_id = uuid.uuid4().hex
        request_id = self.request_id
        request = {'kind': kind, 'text': text, 'settings': settings or {}, 'request_id': request_id}
        if kind == 'voice':
            (ROOT / 'temp').mkdir(exist_ok=True)
            folder = tempfile.TemporaryDirectory(prefix='desktop_voice_', dir=ROOT / 'temp')
            self.temporary[request_id] = folder
            request['audio_directory'] = folder.name
        try:
            process = subprocess.Popen(worker_command(),
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       text=True, encoding='utf-8', cwd=ROOT, shell=False,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.process = process
            process.stdin.write(json.dumps(request, ensure_ascii=False) + '\n')
            process.stdin.flush()
        except (OSError, ValueError):
            self.stop()
            self._cleanup(request_id)
            raise
        threading.Thread(target=self._read, args=(process, request_id), daemon=True).start()
        return True

    def _read(self, process, request_id):
        try:
            for line in process.stdout:
                try:
                    event = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if isinstance(event, dict):
                    self.emit({**event, 'request_id': request_id, 'source': self.source})
            process.wait()
        finally:
            self._cleanup(request_id)
            self.emit({'kind': 'finished', 'request_id': request_id, 'source': self.source, 'exit_code': process.poll()})
            process.stdout.close()
            if process.stdin:
                try:
                    process.stdin.close()
                except (OSError, ValueError):
                    pass

    def _cleanup(self, request_id):
        with self.lock:
            folder = self.temporary.pop(request_id, None)
        if folder:
            try:
                folder.cleanup()
            except OSError:
                self.emit({'kind': 'notice', 'text': 'Chưa xóa được tệp ghi âm tạm; hãy kiểm tra thư mục temp.'})

    def confirm(self, request_id, accepted):
        if request_id != self.request_id or not self.busy:
            return False
        try:
            with self.lock:
                self.process.stdin.write(json.dumps({'kind': 'confirm', 'accepted': accepted is True, 'request_id': request_id}) + '\n')
                self.process.stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def stop(self):
        process = self.process
        request_id = self.request_id
        self.request_id = None  # late approval/results cannot become the next request
        if process is None:
            return
        helpers = []
        if process.poll() is None:
            try:
                parent = psutil.Process(process.pid)
                parent.suspend()  # prevent a helper being spawned during cancellation
                for child in parent.children(recursive=True):
                    try:
                        cmd = ' '.join(child.cmdline())
                        if 'tools.document_parser' in cmd or '--document-parser' in cmd or 'wake_listener.ps1' in cmd:
                            helpers.append(child)
                    except (psutil.Error, OSError):
                        pass
            except psutil.Error:
                pass
            try:
                process.kill()
            except OSError:
                if process.poll() is None:
                    raise
        # Leave launched user applications alone; stop only our parser helpers.
        for child in helpers:
            try:
                child.kill()
            except psutil.Error:
                pass
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        if process.stdin:
            try:
                process.stdin.close()
            except (OSError, ValueError):
                pass
        if process.poll() is not None:
            self._cleanup(request_id)
        self.process = None
