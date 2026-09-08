"""Metadata-only index; explicit atomic rebuild, no document text stored."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import time
from security.file_access import allowed_roots, authorized_path, EXCLUDED_DIRECTORIES

INDEX_PATH = Path(__file__).resolve().parent / 'file_index.db'
MAX_FILES = 100_000
SCAN_TIMEOUT = 30


def fingerprint(roots):
    return json.dumps(sorted(str(p).casefold() for p in roots))


def walk_metadata(roots):
    started = time.monotonic()
    seen = set()
    for base in roots:
        if not base.is_dir():
            continue
        def scan_error(error):
            raise error
        for directory, dirs, names in os.walk(base, followlinks=False, onerror=scan_error):
            if time.monotonic() - started > SCAN_TIMEOUT:
                raise TimeoutError('Quét vượt 30 giây; chỉ mục cũ được giữ nguyên. Hãy thu hẹp thư mục.')
            safe_dirs = []
            for name in dirs:
                if name in EXCLUDED_DIRECTORIES:
                    continue
                try:
                    child = Path(directory, name)
                    if child.is_symlink() or child.is_junction():
                        continue
                    authorized_path(child, roots)
                    safe_dirs.append(name)
                except (OSError, ValueError):
                    continue
            dirs[:] = safe_dirs
            for name in names:
                if time.monotonic() - started > SCAN_TIMEOUT:
                    raise TimeoutError('Quét vượt 30 giây; chỉ mục cũ được giữ nguyên. Hãy thu hẹp thư mục.')
                try:
                    raw = Path(directory, name)
                    if raw.is_symlink():
                        continue
                    path = authorized_path(raw, roots)
                    if path in seen or not path.is_file():
                        continue
                    stat = path.stat()
                    seen.add(path)
                    if len(seen) > MAX_FILES:
                        raise OverflowError('Vượt 100.000 file; chỉ mục cũ được giữ nguyên.')
                    yield (str(path), path.name, path.name.casefold(), path.suffix.lower(), stat.st_size, stat.st_mtime_ns)
                except (FileNotFoundError, PermissionError):
                    continue


def refresh_file_index():
    connection = None
    try:
        roots = allowed_roots()
        # Rebuild inside one transaction: a failure leaves the previous snapshot intact.
        INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(INDEX_PATH, timeout=5)
        with connection:
            connection.execute('CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, name TEXT, name_key TEXT, extension TEXT, size INTEGER, modified_ns INTEGER)')
            connection.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)')
            connection.execute('DELETE FROM files')
            connection.executemany('INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)', walk_metadata(roots))
            connection.execute('INSERT OR REPLACE INTO metadata VALUES (?, ?)', ('roots', fingerprint(roots)))
            updated = datetime.now(timezone.utc).isoformat()
            connection.execute('INSERT OR REPLACE INTO metadata VALUES (?, ?)', ('updated_at', updated))
            count = connection.execute('SELECT COUNT(*) FROM files').fetchone()[0]
        return {'success': True, 'indexed_files': count, 'updated_at': updated,
                'missing_directories': [str(p) for p in roots if not p.is_dir()]}
    except Exception as exc:
        return {'success': False, 'error': f'Không cập nhật được chỉ mục: {exc}'}
    finally:
        if connection is not None:
            connection.close()


def search_index(query, max_results, roots):
    """None asks caller to fall back to scoped scanning (missing/stale policy)."""
    if not INDEX_PATH.exists():
        return None
    connection = None
    try:
        connection = sqlite3.connect(INDEX_PATH.as_uri() + '?mode=ro', uri=True, timeout=2)
        meta = dict(connection.execute('SELECT key, value FROM metadata'))
        if meta.get('roots') != fingerprint(roots):
            return None
        cursor = connection.execute('SELECT path, name FROM files WHERE instr(name_key, ?) > 0 ORDER BY name_key, path', (query.casefold(),))
        results = []
        for path, name in cursor:
            try:
                live = authorized_path(path, roots)
                if not live.is_file():
                    continue
                stat = live.stat()
                results.append({'path': str(live), 'name': name, 'extension': live.suffix.lower(),
                                'size': stat.st_size, 'modified_ns': stat.st_mtime_ns})
                if len(results) >= max_results:
                    break
            except (OSError, ValueError):
                continue
        return {'success': True, 'results': results, 'source': 'index', 'indexed_at': meta.get('updated_at'),
                'note': 'File mới hoặc đổi tên xuất hiện sau lần cập nhật cần làm mới chỉ mục.'}
    except sqlite3.Error:
        return None
    finally:
        if connection is not None:
            connection.close()
