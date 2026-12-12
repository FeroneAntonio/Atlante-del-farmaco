"""Fonti pubbliche sul ritiro presso strutture ASL e ospedali campani."""
from functools import lru_cache
import json

from health.config import ROOT

PICKUP_CATALOG = ROOT / 'data/catalog/farmacie-ritiro-campania.json'


@lru_cache(maxsize=1)
def pickup_catalog():
    return json.loads(PICKUP_CATALOG.read_text(encoding='utf-8'))


def specialist_rr():
    return tuple(pickup_catalog().get('confezioni_specialistiche_rr', ()))


def pickup_directory():
    data = pickup_catalog()
    return {'sedi': list(data['sedi'].values()), 'verificato_il': data['verificato_il']}


def pickup_paths(aic):
    data = pickup_catalog()
    return [
        {'tipo': path['tipo'], 'fonte': path['fonte'], 'edizione': path['edizione'],
         'note': path['note'], 'titolo': path.get('titolo'), 'documenti': path.get('documenti', []),
         'sedi': [data['sedi'][site] for site in path['sedi']]}
        for path in data['percorsi'] if aic in path['aic']
    ]
