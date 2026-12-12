#!/usr/bin/env python3
"""Indicizza soltanto i link alle schede che corrispondono a denominazioni AIFA."""
import argparse
import gzip
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from health.pharmacies import packages
from health.pharmacy_index import INDEX, brand, compact


def build(sitemaps):
    keys = {key for row in packages().values() if len(key := brand(row['nome'])) >= 2}
    sizes = sorted({len(key) for key in keys})
    index = defaultdict(dict)
    for sitemap in sitemaps:
        for _, element in ET.iterparse(sitemap, events=('end',)):
            if element.tag.endswith('}loc'):
                url = urlsplit((element.text or '').strip())
                if (url.scheme == 'https' and url.netloc == 'ordinaprodotti.apotecanatura.it'
                        and not url.query and not url.fragment and len(url.path) <= 650
                        and re.fullmatch(r'/[a-z0-9/-]+\.html', url.path)):
                    filename = PurePosixPath(url.path).name
                    slug = compact(filename.removesuffix('.html'))
                    for size in sizes:
                        if size > len(slug):
                            break
                        key = slug[:size]
                        if key in keys:
                            current = index[key].get(filename)
                            if current is None or (len(url.path), url.path) < (len(current), current):
                                index[key][filename] = url.path
            element.clear()
    return {key: sorted(paths.values()) for key, paths in sorted(index.items())}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sitemaps', nargs='+', type=Path)
    args = parser.parse_args()
    result = build(args.sitemaps)
    if not result:
        parser.error('Sitemap senza collegamenti utilizzabili.')
    with INDEX.open('wb') as stream, gzip.GzipFile(fileobj=stream, filename='', mode='wb', mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding='utf-8') as output:
            json.dump(result, output, separators=(',', ':'))
    print(f'{len(result)} prefissi, {sum(map(len, result.values()))} collegamenti da verificare')
