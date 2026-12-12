"""Ricerca di collegamenti candidati. L'AIC si verifica sulla scheda della sede."""
import gzip
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import PurePosixPath

from health.config import ROOT

INDEX = ROOT / 'data/catalog/farmacie-indice-link.json.gz'
FORMS = (
    ('sciroppo', ('scir', 'sciroppo')),
    ('compresse', ('cpr', 'compresse')),
    ('supposte', ('supp', 'sup')),
    ('bustine', ('bust', 'bs')),
    ('gocce', ('gtt', 'gocce')),
    ('capsule', ('cps', 'capsule')),
    ('sospensione', ('sosp', 'sospensione')),
    ('flaconcini', ('flac', 'flaconcini')),
    ('crema', ('crema', 'cr')),
    ('gel', ('gel',)),
)


def compact(value):
    ascii_text = unicodedata.normalize('NFKD', value.casefold()).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', ascii_text)


def brand(name):
    words = name.split(maxsplit=1)
    return compact(words[0]) if words else ''


@lru_cache(maxsize=1)
def link_index():
    if not INDEX.is_file():
        return {}
    with gzip.open(INDEX, mode='rt', encoding='utf-8') as stream:
        return json.load(stream)


def candidates(medicine, package):
    package = package.casefold()
    name = compact(medicine)
    numbers = {part for part in re.findall(r'\d+', package) if int(part) <= 3000}
    aliases = [variants for word, variants in FORMS if re.search(rf'\b{word}\b', package)]

    def rank(path):
        basename = PurePosixPath(path).stem
        slug = compact(basename)
        digits = set(re.findall(r'\d+', basename))
        form_score = sum(any(variant in slug for variant in variants) for variants in aliases)
        return (-int(slug.startswith(name)), -form_score, -len(numbers & digits), len(path), path)

    return sorted(link_index().get(brand(medicine), ()), key=rank)
