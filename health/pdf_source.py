"""One bounded public-source PDF operation; invoked only by the isolated worker."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import tempfile

MAX_INPUT = 8 * 1024 * 1024
MAX_TEXT = 50_000
MAX_IMAGE = 2 * 1024 * 1024


def inspect_source(raw, operation, page):
    from pdf_inspect import inspect
    from pypdf import PdfReader
    if not raw.startswith(b'%PDF-') or len(raw) > MAX_INPUT:
        raise ValueError('size')
    metadata = inspect(raw)
    result = {'ok': True, 'sha256': hashlib.sha256(raw).hexdigest(), **metadata}
    if operation == 'metadata':
        return result
    if not 1 <= page <= metadata['pages']:
        raise ValueError('page')
    result.update(page=page, operation=operation, verification='machine_extraction_requires_human_review')
    if operation == 'text':
        text = PdfReader(io.BytesIO(raw), strict=True).pages[page - 1].extract_text() or ''
        result.update(text=text[:MAX_TEXT], truncated=len(text) > MAX_TEXT, method='pypdf')
        return result
    with tempfile.TemporaryDirectory(prefix='health-source-') as directory:
        folder = Path(directory)
        source = folder / 'source.pdf'
        source.write_bytes(raw)
        subprocess.run(['/usr/bin/pdftoppm', '-f', str(page), '-l', str(page), '-singlefile',
                        '-scale-to', '1400', '-png', str(source), str(folder / 'page')],
                       check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=12)
        image = folder / 'page.png'
        if image.stat().st_size > MAX_IMAGE:
            raise ValueError('image_limit')
        data = image.read_bytes()
        if len(data) < 24 or data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
            raise ValueError('image')
        width, height = struct.unpack('!II', data[16:24])
        if not 1 <= width <= 1400 or not 1 <= height <= 1400:
            raise ValueError('image')
        if operation == 'render':
            result.update(png_base64=base64.b64encode(data).decode('ascii'), width=width, height=height, method='poppler')
        elif operation == 'ocr':
            output = folder / 'text.txt'
            with output.open('wb') as stream:
                subprocess.run(['/usr/bin/tesseract', str(image), 'stdout', '-l', 'ita', '--psm', '3'],
                               check=True, stdin=subprocess.DEVNULL, stdout=stream,
                               stderr=subprocess.DEVNULL, timeout=12)
            with output.open('rb') as stream:
                raw_text = stream.read(MAX_TEXT * 4 + 1)
            text = raw_text.decode('utf-8', errors='replace')
            result.update(text=text[:MAX_TEXT], truncated=len(text) > MAX_TEXT or len(raw_text) > MAX_TEXT * 4,
                          method='tesseract-ita', image_width=width, image_height=height)
        else:
            raise ValueError('operation')
    return result


def main():
    if sys.platform == 'linux':
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (9 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    # -I excludes script directory; it is a fixed, readonly service code mount.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        operation, page = sys.argv[1], int(sys.argv[2])
        if operation not in ('metadata', 'text', 'render', 'ocr'):
            raise ValueError('operation')
        result = inspect_source(sys.stdin.buffer.read(MAX_INPUT + 1), operation, page)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as error:
        kind = str(error) if isinstance(error, ValueError) and str(error) in {'size', 'page', 'encrypted', 'pages', 'complex', 'active', 'image_limit'} else 'invalid'
        print(json.dumps({'ok': False, 'kind': kind}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
