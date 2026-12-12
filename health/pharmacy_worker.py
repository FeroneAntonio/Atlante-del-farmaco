"""Ricerca puntuale e aggiornamento periodico delle schede, con riserve Oracle."""
import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from health.pharmacies import apoteca_identity, apoteca_page, apoteca_status, read_apoteca_page
from health.pharmacy_index import candidates
from health.pharmacy_store import check_page, database

logger = logging.getLogger(__name__)


def discover(row):
    paths = candidates(row['nome'], row['confezione'] or '')
    position = int(row['posizione'])
    args = [row['id'], row['aic']]
    with database.connection() as connection, connection.cursor() as cursor:
        lease = cursor.var(str, size=32)
        cursor.callproc('health.hf_ricerche.riserva', [*args, position, lease])
        token = lease.getvalue()
        connection.commit()
    if not token:
        return

    url = state = None
    action = 'chiudi'
    if position < len(paths):
        url = 'https://' + urlsplit(row['pagina_sede']).netloc + paths[position]
        page = apoteca_page(row, url)
        if page is None:
            action = 'riprova'
        elif apoteca_identity(page, row['aic'], row['indirizzo_fonte']):
            action = 'trovata'
            state = apoteca_status(page, row['aic'], row['indirizzo_fonte'])
        else:
            action = 'avanza'
    with database.connection() as connection, connection.cursor() as cursor:
        cursor.callproc('health.hf_ricerche.registra', [*args, token, action, url, state])
        connection.commit()


def poll(refresh):
    if refresh:
        jobs = database.query("""
            SELECT id, aic, fonte, pagina_sede, indirizzo_fonte FROM (
                SELECT f.id, g.aic, g.url AS fonte, f.url AS pagina_sede, f.indirizzo_fonte,
                    ROW_NUMBER() OVER (PARTITION BY f.id ORDER BY g.verificata_il NULLS FIRST, g.aic) AS turno
                FROM health.hf_giacenza g JOIN health.hf_fonte f ON f.id = g.fonte
                JOIN health.hf_perimetro p ON p.aic = g.aic
                WHERE p.regime IN ('OTC', 'RRL', 'RNRL') AND f.metodo = 'apoteca'
                  AND (f.prossima_lettura <= SYSTIMESTAMP OR f.prossima_lettura IS NULL)
                  AND (g.valida_fino <= SYSTIMESTAMP OR g.valida_fino IS NULL)
                  AND g.ricontrolla_fino > SYSTIMESTAMP
            ) WHERE turno = 1
        """)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda row: check_page(row, read_apoteca_page), jobs))
    searches = database.query("""
        SELECT id, aic, nome, confezione, pagina_sede, indirizzo_fonte, posizione FROM (
            SELECT f.id, a.aic, a.nome, a.confezione, f.url AS pagina_sede, f.indirizzo_fonte, r.posizione,
                ROW_NUMBER() OVER (PARTITION BY f.id ORDER BY r.posizione, r.accodata_il, a.aic) AS turno
            FROM health.hf_ricerca r
            JOIN health.hf_fonte f ON f.id = r.fonte
            JOIN health.hf_aic a ON a.aic = r.aic
            JOIN health.hf_perimetro p ON p.aic = a.aic
            WHERE p.regime IN ('OTC', 'RRL', 'RNRL') AND r.conclusa = 0 AND r.prossima <= SYSTIMESTAMP AND f.metodo = 'apoteca'
              AND (f.prossima_lettura <= SYSTIMESTAMP OR f.prossima_lettura IS NULL)
        ) WHERE turno = 1
    """)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(discover, searches))


async def run(stop):
    tick = 0
    while not stop.is_set():
        try:
            await asyncio.to_thread(poll, tick % 5 == 0)
        except Exception:
            logger.exception('Aggiornamento delle farmacie interrotto per questo ciclo')
        tick += 1
        try:
            await asyncio.wait_for(stop.wait(), timeout=6)
        except TimeoutError:
            pass
