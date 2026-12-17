"""Bounded parser worker; stdin is a path/limit request, never executable code."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from security.file_access import authorized_path

MAX_BYTES = 10 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024
SUPPORTED_EXTENSIONS = {'.txt', '.md', '.pdf', '.docx', '.json', '.csv', '.log', '.png', '.jpg', '.jpeg'}
OCR_HELPER_PS1 = Path(__file__).resolve().parent / "ocr_helper.ps1"


def run_ocr(image_path_or_bytes):
    """Thực hiện OCR offline trên ảnh thông qua Windows.Media.Ocr native."""
    temp_img = None
    try:
        if isinstance(image_path_or_bytes, (str, Path)):
            path_to_use = str(image_path_or_bytes)
        else:
            temp_file = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            temp_file.write(image_path_or_bytes)
            temp_file.close()
            temp_img = Path(temp_file.name)
            path_to_use = str(temp_img)

        cmd = [
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(OCR_HELPER_PS1), "-ImagePath", path_to_use
        ]
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        if res.returncode == 0:
            return res.stdout.strip()
        raise RuntimeError(f"OCR thất bại (mã {res.returncode}): {res.stderr.strip()[:500]}")
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("OCR vượt quá thời gian 10 giây.") from exc
    finally:
        if temp_img and temp_img.exists():
            try:
                temp_img.unlink()
            except Exception:
                pass


def extract_document(path, max_chars=12000, roots=None):
    path = authorized_path(path, roots)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError('Chỉ hỗ trợ TXT, MD, PDF, DOCX, JSON, CSV, LOG và ảnh (PNG, JPG).')
    if type(max_chars) is not int or not 100 <= max_chars <= 20000:
        raise ValueError('Giới hạn nội dung phải từ 100 đến 20.000 ký tự.')
    with path.open('rb') as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('File lớn hơn giới hạn 10 MB.')

    page_limit = False
    ocr_used = False

    if suffix in {'.txt', '.md', '.csv', '.log'}:
        encoding = 'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        text = data.decode(encoding, errors='replace')
    elif suffix == '.json':
        encoding = 'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        raw_text = data.decode(encoding, errors='replace')
        try:
            parsed = json.loads(raw_text)
            text = json.dumps(parsed, ensure_ascii=False, indent=2)
        except Exception:
            text = raw_text
    elif suffix in {'.png', '.jpg', '.jpeg'}:
        ocr_text = run_ocr(path)
        if not ocr_text:
            raise ValueError('Ảnh không chứa chữ đọc được hoặc OCR không nhận diện được nội dung.')
        text = f"[OCR Hình ảnh]\n{ocr_text}"
        ocr_used = True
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
    else:  # .pdf
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError('PDF có mật khẩu chưa được hỗ trợ.')
        parts = []
        for index, page in enumerate(reader.pages):
            if index >= 50:
                page_limit = True
                break
            page_text = page.extract_text() or ''
            # Nếu trang PDF không có text layer nhưng có ảnh (PDF scan), thử OCR tối đa 5 trang đầu
            if not page_text.strip() and hasattr(page, 'images') and len(page.images) > 0 and index < 5:
                for img_obj in page.images:
                    detected_text = run_ocr(img_obj.data)
                    if detected_text:
                        page_text += f"\n[OCR] {detected_text}"
                        ocr_used = True
            if page_text.strip():
                parts.append(f'[Trang {index + 1}]\n{page_text}')
            if sum(len(t) for t in parts) > max_chars:
                break
        text = '\n'.join(parts)
        if not any(part.split('\n', 1)[-1].strip() for part in parts):
            raise ValueError('PDF chưa có lớp chữ đọc được; OCR không nhận diện được nội dung.')

    if not text.strip():
        raise ValueError('Tài liệu không có nội dung chữ đọc được.')

    return {
        'success': True,
        'path': str(path),
        'text': text[:max_chars],
        'truncated': len(text) > max_chars or page_limit,
        'max_chars': max_chars,
        'ocr_used': ocr_used
    }


def main():
    for _stream in (sys.stdin, sys.stdout):
        if _stream is not None and hasattr(_stream, 'reconfigure'):
            try:
                _stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass
    try:
        request = json.load(sys.stdin)
        roots = [Path(p).resolve() for p in request['roots']]
        result = extract_document(request['path'], request.get('max_chars', 12000), roots)
    except Exception as exc:
        result = {'success': False, 'error': f'Không đọc được tài liệu: {exc}'}
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
