"""Bounded parser worker; stdin is a path/limit request, never executable code."""
import io
import json
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET
from security.file_access import authorized_path

MAX_BYTES = 10 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024


def extract_document(path, max_chars=12000, roots=None):
    path = authorized_path(path, roots)
    if path.suffix.lower() not in {'.txt', '.md', '.pdf', '.docx'}:
        raise ValueError('Chỉ hỗ trợ TXT, MD, PDF và DOCX.')
    if type(max_chars) is not int or not 100 <= max_chars <= 20000:
        raise ValueError('Giới hạn nội dung phải từ 100 đến 20.000 ký tự.')
    with path.open('rb') as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('File lớn hơn giới hạn 10 MB.')
    suffix = path.suffix.lower()
    page_limit = False
    if suffix in {'.txt', '.md'}:
        encoding = 'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        text = data.decode(encoding)
    elif suffix == '.docx':
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo('word/document.xml')
            if info.file_size > MAX_XML_BYTES:
                raise ValueError('Nội dung Word vượt giới hạn giải nén 20 MB.')
            xml = archive.read(info)
        if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():
            raise ValueError('Tài liệu có khai báo XML không được hỗ trợ.')
        tree = ET.fromstring(xml)
        ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        parts = []
        total = 0
        for paragraph in tree.iter(ns + 'p'):
            value = ''.join(t.text or '' for t in paragraph.iter(ns + 't'))
            parts.append(value)
            total += len(value) + 1
            if total > max_chars:
                page_limit = True
                break
        text = '\n'.join(parts)
    else:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError('PDF có mật khẩu chưa được hỗ trợ.')
        parts = []
        for index, page in enumerate(reader.pages):
            if index >= 50:
                page_limit = True
                break
            parts.append(f'[Trang {index + 1}]\n' + (page.extract_text() or ''))
            if sum(len(t) for t in parts) > max_chars:
                break
        text = '\n'.join(parts)
        if not any(part.split('\n', 1)[-1].strip() for part in parts):
            raise ValueError('PDF chưa có lớp chữ đọc được; OCR chưa được hỗ trợ.')
    if not text.strip():
        raise ValueError('Tài liệu không có nội dung chữ đọc được.')
    return {'success': True, 'path': str(path), 'text': text[:max_chars],
            'truncated': len(text) > max_chars or page_limit, 'max_chars': max_chars}


if __name__ == '__main__':
    try:
        request = json.load(sys.stdin)
        roots = [Path(p).resolve() for p in request['roots']]
        result = extract_document(request['path'], request.get('max_chars', 12000), roots)
    except Exception as exc:
        result = {'success': False, 'error': f'Không đọc được tài liệu: {exc}'}
    print(json.dumps(result, ensure_ascii=False))
