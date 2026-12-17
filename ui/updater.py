"""Verified local-build updates; receipts verify integrity, not publisher signatures."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from paths import ROOT_DIR

VERSION = '1.0.2'
SOURCE = ROOT_DIR
RELEASE = SOURCE / 'release'
RECEIPT = SOURCE / 'config' / 'local_release.json'

def _version(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d+\.\d+', value):
        raise ValueError('Invalid installer version')
    return tuple(map(int, value.split('.')))

def _digest(path):
    with path.open('rb') as handle:
        if handle.read(2) != b'MZ':
            raise ValueError('Not a Windows executable')
        handle.seek(0)
        return hashlib.file_digest(handle, 'sha256').hexdigest()

def _candidate():
    receipt = json.loads(RECEIPT.read_text(encoding='utf-8'))
    version = receipt['version']
    _version(version)
    installer = RELEASE / f'Jarvis-Setup-{version}.exe'
    if installer.resolve().parent != RELEASE.resolve() or installer.is_symlink():
        raise ValueError('Invalid installer path')
    if _digest(installer) != receipt['sha256']:
        raise ValueError('Installer changed after build')
    return installer, version

def get_candidate_installer_dirs():
    return [RELEASE]

def find_latest_installer():
    try:
        return _candidate()[0]
    except (OSError, ValueError, KeyError):
        return None

def check_update():
    result = {'has_update': False, 'installer': None,
              'can_rebuild': (SOURCE / 'build_app.ps1').is_file(),
              'message': 'Không tìm thấy tệp cài đặt đã xác minh từ mã nguồn cục bộ.'}
    try:
        installer, version = _candidate()
        result.update(installer=installer, version=version, has_update=_version(version) > _version(VERSION))
        result['message'] = f'Bản hiện tại: {VERSION}. Bộ cài cục bộ: {version}.\nNguồn: {installer}\nSHA-256 khớp biên nhận build.'
    except (OSError, ValueError, KeyError):
        pass
    return result

def apply_silent_update(installer_path, restart_exe=None, *, allow_same_version=False):
    """Open verified installer visibly; Inno handles closure and errors, no taskkill."""
    installer, version = _candidate()
    if Path(installer_path).resolve() != installer.resolve():
        raise ValueError('Chỉ chấp nhận bộ cài do workspace được cấp quyền phát hành.')
    if _version(version) < _version(VERSION) or (_version(version) == _version(VERSION) and not allow_same_version):
        raise ValueError('Không cài phiên bản bằng hoặc thấp hơn; hãy dùng build lại.')
    subprocess.Popen([str(installer)], shell=False, close_fds=True)
    return True

def rebuild_from_source(status_cb=None):
    if status_cb:
        status_cb('Đang biên dịch bộ cài từ mã nguồn được cấp quyền...')
    result = subprocess.run(['powershell.exe', '-NoProfile', '-File', str(SOURCE / 'build_app.ps1')],
                            cwd=SOURCE, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(f'Build thất bại: {(result.stderr or result.stdout)[-4000:]}')
    installer, _ = _candidate()
    if status_cb:
        status_cb('Build thành công. Đang mở trình cài đặt để bạn hoàn tất.')
    return apply_silent_update(installer, allow_same_version=True)

def publish_local_release():
    installer = RELEASE / f'Jarvis-Setup-{VERSION}.exe'
    receipt = {'version': VERSION, 'sha256': _digest(installer)}
    staging = RECEIPT.with_suffix('.tmp')
    staging.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    staging.replace(RECEIPT)

if __name__ == '__main__':
    if sys.argv[1:] != ['--publish']:
        raise SystemExit('Expected --publish')
    publish_local_release()
