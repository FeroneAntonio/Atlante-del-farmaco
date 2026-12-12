"""Curated public acts only: per-page extraction with immutable source hashes."""
import hashlib
import base64
import struct
import http.client
import json
import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from health.config import ROOT
from health.unix_http import request, UnixHTTPStatus
from .router import Account, require_role
from .security import limiter
from .store import audit, portal_db, transaction

router = APIRouter(prefix='/api/portal/sources', tags=['Fonti degli atti'])
MAX_INPUT = 8 * 1024 * 1024


def source_bytes(relative):
    base = (ROOT / 'data/materiali').resolve()
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise HTTPException(422, 'Riferimento alla fonte non valido')
    path = (base / relative).resolve()
    if not path.is_relative_to(base):
        raise HTTPException(422, 'Riferimento alla fonte non valido')
    try:
        manifest = json.loads((ROOT / 'docs/source-manifest.json').read_text())
        expected = manifest['files'][relative]
        with path.open('rb') as stream:
            raw = stream.read(MAX_INPUT + 1)
    except (OSError, KeyError, ValueError, TypeError):
        raise HTTPException(503, 'Fonte originale non disponibile o non censita') from None
    if len(raw) > MAX_INPUT or len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
        raise HTTPException(409, 'La fonte non coincide con il manifesto. Verifica necessaria prima della revisione.')
    return raw, expected['sha256']


def extract(raw, sha256, operation, page):
    path = os.getenv('HEALTH_SOURCE_SOCKET', '')
    if not path:
        raise HTTPException(503, 'Lettura isolata degli atti non configurata')
    route = '/metadata' if operation == 'metadata' else f'/{operation}/{page}'
    try:
        value = json.loads(request(path, route, method='POST', body=raw,
                                  headers={'Content-Type': 'application/pdf'}, timeout=35, max_response=3 * 1024 * 1024))
    except UnixHTTPStatus as error:
        if error.status == 429:
            raise HTTPException(429, 'Un atto è già in lettura. Riprova tra poco.', headers={'Retry-After': '5'}) from None
        raise HTTPException(503, 'Worker degli atti non disponibile') from None
    except (OSError, ValueError, http.client.HTTPException):
        raise HTTPException(503, 'Worker degli atti non disponibile') from None
    if not isinstance(value, dict) or value.get('ok') is not True:
        raise HTTPException(422, 'Pagina o documento non leggibile entro i limiti del servizio')
    if value.get('sha256') != sha256 or type(value.get('pages')) is not int or not 1 <= value['pages'] <= 100:
        raise HTTPException(503, 'Risposta del worker incoerente con la fonte')
    if operation != 'metadata' and (value.get('page') != page or value.get('operation') != operation):
        raise HTTPException(503, 'Pagina restituita non coerente con la richiesta')
    if value.get('encrypted') is not False or value.get('active_content_detected') is not False:
        raise HTTPException(503, 'Esito del controllo fonte non coerente')
    if operation in ('text', 'ocr'):
        if not isinstance(value.get('text'), str) or len(value['text']) > 50_000 or type(value.get('truncated')) is not bool:
            raise HTTPException(503, 'Testo della pagina non valido')
        expected_method = 'pypdf' if operation == 'text' else 'tesseract-ita'
        if value.get('method') != expected_method:
            raise HTTPException(503, 'Metodo di lettura non coerente')
    if operation == 'render':
        try:
            image = base64.b64decode(value['png_base64'], validate=True)
            if len(image) < 24 or len(image) > 2 * 1024 * 1024 or image[:8] != b'\x89PNG\r\n\x1a\n' or image[12:16] != b'IHDR':
                raise ValueError()
            width, height = struct.unpack('!II', image[16:24])
            if not 1 <= width <= 1400 or not 1 <= height <= 1400 or value.get('width') != width or value.get('height') != height:
                raise ValueError()
        except (ValueError, KeyError, TypeError, struct.error):
            raise HTTPException(503, 'Anteprima della pagina non valida') from None
    return value


@router.get('')
def list_sources(account: Account, q: str = Query(default='', max_length=120), offset: int = Query(default=0, ge=0, le=10000)):
    require_role(account, 'admin', 'reviewer', 'pharmacist')
    term = q.strip().lower().replace('!', '!!').replace('%', '!%').replace('_', '!_')
    rows = portal_db.query('''SELECT id,protocollo,data_atto,tipo,oggetto,file_origine FROM health.atto
        WHERE file_origine IS NOT NULL AND (:term IS NULL OR LOWER(oggetto) LIKE :term ESCAPE '!' OR LOWER(protocollo) LIKE :term ESCAPE '!' OR LOWER(file_origine) LIKE :term ESCAPE '!')
        ORDER BY id OFFSET :offset ROWS FETCH NEXT 51 ROWS ONLY''', {'term': '%' + term + '%' if term else None, 'offset': offset})
    return {'items': rows[:50], 'has_more': len(rows) > 50, 'offset': offset, 'limit': 50,
            'notice': 'Atti originali del dataset. OCR e testo estratto richiedono riscontro umano sulla pagina.'}


def read_source(act_id, operation, page, account):
    require_role(account, 'admin', 'reviewer', 'pharmacist')
    limiter.check('source-read:' + account['id'], 30, 60)
    rows = portal_db.query('SELECT id,protocollo,file_origine FROM health.atto WHERE id=:id', {'id': act_id})
    if not rows or not rows[0]['file_origine']:
        raise HTTPException(404, 'Atto originale non disponibile')
    act = rows[0]
    raw, sha256 = source_bytes(act['file_origine'])
    value = extract(raw, sha256, operation, page)
    with transaction() as cursor:
        audit(cursor, account['id'], 'source.' + operation, str(act_id), json.dumps({'sha256': sha256, 'page': None if operation == 'metadata' else page}))
    return {**value, 'act_id': act_id, 'protocol': act['protocollo'], 'source_path': act['file_origine'],
            'notice': 'Testo automatico: confrontare pagina e citazione prima di confermare i campi. Nessuna pubblicazione automatica.'}


@router.get('/{act_id}/metadata')
def metadata(act_id: int, account: Account):
    return read_source(act_id, 'metadata', 1, account)


@router.get('/{act_id}/pages/{page}/{operation}')
def page_content(act_id: int, page: int, operation: Literal['text', 'render', 'ocr'], account: Account):
    if not 1 <= page <= 100:
        raise HTTPException(422, 'Pagina tra 1 e 100 richiesta')
    return read_source(act_id, operation, page, account)
