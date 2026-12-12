#!/usr/bin/env python3
"""Confronta le risorse effettivamente servite con i sorgenti, senza credenziali."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from datetime import datetime, timezone
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--origin', required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    origin = urllib.parse.urlsplit(args.origin)
    if origin.scheme not in ('http', 'https') or not origin.netloc or origin.username or origin.password or origin.path not in ('', '/') or origin.query or origin.fragment:
        parser.error('Specificare soltanto origine HTTP/HTTPS, senza credenziali, percorso o query')
    source = ROOT / 'health/static'
    assets = sorted(path for path in source.iterdir() if path.is_file() and not path.name.startswith('._'))
    results = []
    reference_errors = []
    for page in (path for path in assets if path.suffix == '.html'):
        for name, version in re.findall(r'/static/([A-Za-z0-9_.-]+)(?:\?v=([A-Za-z0-9_-]+))?', page.read_text()):
            path = source / name
            if not path.is_file() or version != hashlib.sha256(path.read_bytes()).hexdigest()[:12]:
                reference_errors.append({'page': page.name, 'asset': name})
    for path in assets:
        raw = path.read_bytes()
        expected = hashlib.sha256(raw).hexdigest()
        endpoint = '/' if path.name == 'index.html' else '/' + path.stem if path.suffix == '.html' else '/static/' + path.name
        url = urllib.parse.urljoin(args.origin.rstrip('/') + '/', endpoint)
        if path.suffix != '.html':
            url += '?v=' + expected[:12]
        result = {'path': endpoint, 'expected_sha256': expected}
        try:
            request = urllib.request.Request(url, headers={'Cache-Control': 'no-cache', 'Accept-Encoding': 'identity'})
            with urllib.request.urlopen(request, timeout=10) as response:
                actual = response.read(len(raw) + 1)
                result.update(status=response.status, bytes=len(actual), sha256=hashlib.sha256(actual).hexdigest())
                result['matches'] = response.status == 200 and actual == raw
        except (OSError, urllib.error.URLError) as error:
            result.update(matches=False, error=type(error).__name__)
        results.append(result)
    report = {'tested_at': datetime.now(timezone.utc).isoformat(), 'origin': args.origin,
              'reference_errors': reference_errors, 'assets': results,
              'completed': not reference_errors and all(item['matches'] for item in results),
              'scope': 'HTTP bytes and local versioned references; not a visual or interactive browser test.'}
    payload = json.dumps(report, indent=2) + '\n'
    if args.output:
        args.output.write_text(payload)
    print(payload, end='')
    return 0 if report['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
