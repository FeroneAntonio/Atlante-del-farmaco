"""Perimetro pubblico e centri prescrittori del Registro AIFA Campania."""
import gzip
import json
from functools import lru_cache

from health.config import ROOT

SNAPSHOT = ROOT / 'data/catalog/farmaci-pubblici.json.gz'
REGISTRY_URL = 'https://www.aifa.gov.it/strutture-sanitarie-abilitate-dagli-approvatori-regionali2'
PHARMACY_REGIMES = frozenset({'OTC', 'RRL', 'RNRL'})


@lru_cache(maxsize=1)
def snapshot():
    with gzip.open(SNAPSHOT, mode='rt', encoding='utf-8') as stream:
        return json.load(stream)


@lru_cache(maxsize=1)
def local_packages():
    return {row['aic']: row for row in snapshot()['confezioni']}


@lru_cache(maxsize=1)
def local_centers(name):
    rows = {
        (row['struttura'], row['registro'], row['patologia'])
        for row in snapshot()['abilitazioni']
        if row['nome_aifa'] == name
    }
    version = snapshot()['edizione_centri']
    return [dict(struttura=site, registro=label, patologia=condition, edizione=version)
            for site, label, condition in sorted(rows)]
