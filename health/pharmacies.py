"""Fonti di disponibilità e verifica periodica di pagine pubbliche curate."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import csv
import gzip
import json
import os
import re
from functools import lru_cache
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fastapi import APIRouter, HTTPException, Query
from typing import Annotated

from health.config import ROOT
from health import pharmacy_store
from health.pharmacy_catalog import PHARMACY_REGIMES, REGISTRY_URL, local_centers, local_packages
from health.pharmacy_index import brand, link_index
from health.pharmacy_pickup import pickup_directory, pickup_paths, specialist_rr

router = APIRouter(prefix='/api/farmacie')
CATALOG = ROOT / 'health/static/farmacie-campania.json'
SOURCES = ROOT / 'data/catalog/farmacie-fonti.json'
OBSERVATIONS = ROOT / 'data/catalog/farmacie-disponibilita.json'
AIFA_PACKAGES = ROOT / 'data/catalog/farmacie-aifa.csv.gz'
monitor_lock = Lock()
monitor_cache = None
monitor_until = datetime.min.replace(tzinfo=timezone.utc)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@lru_cache(maxsize=1)
def packages():
    catalog = {}
    if AIFA_PACKAGES.is_file():
        with gzip.open(AIFA_PACKAGES, mode='rt', encoding='utf-8', newline='') as stream:
            catalog.update((row['aic'], row) for row in csv.DictReader(stream, delimiter=';'))
    path = ROOT / 'data/materiali/Datasets/FARMACO.csv'
    if not path.is_file():
        return catalog
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream, delimiter=';'):
            aic = row['codice_aic']
            catalog.setdefault(aic, dict(aic=aic, nome=row['medicinale'] or row['principio_attivo'],
                                         principio=row['principio_attivo'], confezione=row['confezione']))
    return catalog


@lru_cache(maxsize=1)
def searchable_packages():
    return local_packages() | {
        aic: {**packages()[aic], 'regime': 'RR'}
        for aic in specialist_rr()
    }


@lru_cache(maxsize=1)
def search_index():
    rows = sorted(searchable_packages().values(), key=lambda row: (row['nome'].casefold(), row['aic']))
    return [(row, ' '.join((row['nome'], row['principio'], row['aic'])).casefold()) for row in rows]


def current_observations(rows, now):
    fresh = []
    for row in rows:
        checked = datetime.fromisoformat(row['verificata_il'])
        expiry = datetime.fromisoformat(row['valida_fino'])
        # Una pagina di ricerca o un prezzo non sono una giacenza. Solo fonti per il ritiro in sede.
        if row.get('canale') == 'ritiro_in_sede' and row.get('esito') == 'disponibile' and checked <= now < min(expiry, checked + timedelta(hours=4)):
            fresh.append(row)
    return fresh


def apoteca_identity(html, aic, address):
    aic_label = re.search(r'<p(?:\s[^>]*)?>\s*codice:\s*([0-9]{9})\s*<br\s*/?>', html, re.IGNORECASE)
    return bool(aic_label and aic_label[1] == aic and address.casefold() in ' '.join(html.casefold().split()))


def apoteca_status(html, aic, address):
    if not apoteca_identity(html, aic, address):
        return 'non_verificabile'
    states = re.findall(r'<div class="in_disponibilita">\s*([^<>]+?)\s*</div>', html, re.IGNORECASE)
    delayed = '<div class="in_prenotazione">' in html
    if states and not delayed and all(state.strip().casefold() == 'prodotto disponibile' for state in states):
        return 'disponibile'
    return 'differito' if delayed and not states else 'non_verificabile'


def apoteca_reports_available(html, aic, address):
    return apoteca_status(html, aic, address) == 'disponibile'


def apoteca_page(row, url):
    product = urlparse(url)
    shop = urlparse(row['pagina_sede'])
    if (product.scheme != 'https' or product.netloc != shop.netloc or product.query or product.fragment
            or not re.fullmatch(r'[a-z0-9-]+\.apotecanatura\.it', product.netloc)
            or not re.fullmatch(r'/[a-z0-9/-]+\.html', product.path)):
        return ''
    try:
        request = Request(url, headers={'User-Agent': 'HealthCampania/1.0 (verifica disponibilità pubblica)'})
        with build_opener(NoRedirect).open(request, timeout=3) as response:
            page = response.read(384_001)
            if len(page) <= 384_000 and response.headers.get_content_type() == 'text/html':
                return page.decode(response.headers.get_content_charset() or 'utf-8', errors='replace')
    except HTTPError as error:
        if error.code in (404, 410):
            return ''
    except (OSError, URLError, LookupError):
        pass
    return None


def read_apoteca_page(row):
    html = apoteca_page(row, row['fonte'])
    return apoteca_status(html, row['aic'], row['indirizzo_fonte']) if html else 'non_verificabile'


def use_oracle():
    return os.getenv('APP_ENV') == 'production' or os.getenv('HEALTH_PHARMACY_DATABASE') == '1'


@router.get('/sedi')
def directory():
    return pharmacy_store.directory() if use_oracle() else json.loads(CATALOG.read_text())


@router.get('/punti-ritiro')
def pickup_points():
    return pickup_directory()


@router.get('/prodotti')
def products(q: Annotated[str, Query(max_length=100)] = ''):
    term = ' '.join(q.casefold().split())
    if len(term) < 2:
        return []
    exact = bool(re.fullmatch(r'[0-9]{9}', term))
    if use_oracle():
        return pharmacy_store.products(term, exact, specialist_rr())
    if exact:
        row = searchable_packages().get(term)
        return [row] if row else []
    return [row for row, text in search_index() if term in text][:30]


@router.get('/disponibilita/{aic}')
def availability(aic: str):
    if not re.fullmatch(r'[0-9]{9}', aic):
        raise HTTPException(404, 'Confezione assente dal catalogo pubblico dell’Atlante del farmaco')
    oracle = use_oracle()
    hits = pharmacy_store.products(aic, True, specialist_rr()) if oracle else [searchable_packages().get(aic)]
    if not hits or not hits[0]:
        raise HTTPException(404, 'Confezione assente dal catalogo pubblico dell’Atlante del farmaco')
    drug = hits[0]
    regime = drug['regime']
    result = {
        'aic': aic, 'regime': regime, 'verificato_il': datetime.now(timezone.utc), 'cercafarmaco': None,
        'conferme': [], 'segnalazioni': [], 'riprovare_fra': 0, 'copertura': 0,
        'ricerca_in_corso': 0, 'portali': [], 'centri': [], 'fonte_centri': REGISTRY_URL,
        'percorsi_ritiro': pickup_paths(aic) if regime in {'RR', 'RRL', 'RNRL'} else [],
    }
    if regime != 'OTC':
        name = ' '.join(drug['nome'].upper().split())
        result['centri'] = pharmacy_store.centers(name) if oracle else local_centers(name)
    if regime not in PHARMACY_REGIMES:
        return result

    result['cercafarmaco'] = 'https://www.cercafarmaco.it/cerca?' + urlencode({'q': aic})
    if oracle:
        if link_index().get(brand(drug['nome'])):
            pharmacy_store.enqueue(aic)
        result.update(pharmacy_store.availability(aic, read_apoteca_page))
    else:
        sites = json.loads(CATALOG.read_text())['sedi']
        ids = {site['id'] for site in sites}
        observations = json.loads(OBSERVATIONS.read_text())
        result['conferme'] = [
            row for row in current_observations(observations, result['verificato_il'])
            if row['aic'] == aic and row['farmacia'] in ids
        ]
        result['copertura'] = len(result['conferme'])
    return result


def check_source(source):
    url = source['url']
    assert urlparse(url).scheme == 'https'
    try:
        with build_opener(NoRedirect).open(Request(url, headers={'User-Agent':'HealthCampania/1.0 (verifica pagina pubblica)'}, method='GET'), timeout=4) as response:
            status = response.status
    except HTTPError as error:
        status = error.code
    except (OSError, URLError):
        status = None
    return {**source, 'http': status, 'verificato_il': datetime.now(timezone.utc).isoformat()}


@router.get('/fonti')
def monitor_sources():
    global monitor_cache, monitor_until
    if use_oracle():
        return pharmacy_store.sources()
    now = datetime.now(timezone.utc)
    with monitor_lock:
        if monitor_cache is None or now >= monitor_until:
            sources = json.loads(SOURCES.read_text())
            with ThreadPoolExecutor(max_workers=4) as pool:
                monitor_cache = list(pool.map(check_source, sources))
            monitor_until = now + timedelta(hours=6)
        return monitor_cache
