"""Shared read scope for file search, indexing and document tools."""
import json
import os
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent.parent / 'config' / 'settings.json'
DEFAULT_DIRECTORIES = [str(Path.home() / name) for name in ('Desktop', 'Documents', 'Downloads')]
EXCLUDED_DIRECTORIES = {'.git', '.venv', '__pycache__', 'node_modules'}


def allowed_roots(defaults=None):
    settings = json.loads(SETTINGS_PATH.read_text(encoding='utf-8'))
    directories = settings.get('files', {}).get('allowed_directories', defaults if defaults is not None else DEFAULT_DIRECTORIES)
    if not isinstance(directories, list) or any(not isinstance(p, str) or not p.strip() for p in directories):
        raise ValueError('Danh sách thư mục được phép không hợp lệ.')
    roots = []
    for directory in directories:
        path = Path(os.path.expandvars(directory)).expanduser()
        if not path.is_absolute():
            raise ValueError('Thư mục được phép phải là đường dẫn tuyệt đối.')
        resolved = path.resolve()
        if resolved not in roots:
            roots.append(resolved)
    return roots


def authorized_path(path, roots=None):
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise ValueError('Thiếu đường dẫn file.')
    candidate = Path(path)
    if not candidate.is_absolute():
        raise ValueError('Cần đường dẫn tuyệt đối; không tự đoán thư mục.')
    roots = allowed_roots() if roots is None else roots
    # Reject foreign drives/UNC hosts before resolving or probing their paths.
    if not any(candidate.anchor.casefold() == root.anchor.casefold() for root in roots):
        raise PermissionError('Ổ đĩa hoặc máy chủ không thuộc phạm vi được phép.')
    resolved = candidate.resolve()
    if not any(resolved.is_relative_to(root) for root in roots):
        raise PermissionError('Đường dẫn nằm ngoài thư mục được phép.')
    if any(part in EXCLUDED_DIRECTORIES for part in resolved.parts):
        raise PermissionError('Đường dẫn thuộc thư mục bị loại trừ.')
    return resolved
