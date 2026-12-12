"""Consultazione di fonti e disponibilità pubbliche salvate in Oracle."""
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

from health.config import Settings
from health.db import Database

database = Database(Settings.from_env())
read_slots = BoundedSemaphore(6)

QUERY_AIC = """
    SELECT a.aic, a.nome, a.principio, a.confezione, COALESCE(p.regime, 'RR') AS regime
    FROM health.hf_aic a LEFT JOIN health.hf_perimetro p ON p.aic = a.aic
"""
QUERY_STOCK = """
    SELECT f.id, f.nome AS nome_fonte, f.sede AS farmacia, f.metodo, f.indirizzo_fonte, f.url AS pagina_sede,
           g.aic, g.url AS fonte, g.esito,
           TO_CHAR(SYS_EXTRACT_UTC(g.verificata_il), 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS verificata_il,
           TO_CHAR(SYS_EXTRACT_UTC(g.valida_fino), 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS valida_fino,
           CASE WHEN g.valida_fino > SYSTIMESTAMP THEN 1 ELSE 0 END AS fresco
    FROM health.hf_giacenza g JOIN health.hf_fonte f ON f.id = g.fonte
    WHERE g.aic = :aic
    ORDER BY f.sede, f.id
"""


def directory():
    rows = database.query("""
        SELECT id, nome, indirizzo, comune, provincia, cap, tipo, lat, lng
        FROM health.hf_sede ORDER BY comune, nome, id
    """)
    for row in rows:
        lat, lng = row.pop('lat'), row.pop('lng')
        row['posizione'] = [lat, lng] if lat is not None else None
    return {'totale': len(rows), 'sedi': rows}


def products(term, exact, specialist_rr=()):
    if exact:
        return database.query(QUERY_AIC + """
            WHERE a.aic = :term AND (p.aic IS NOT NULL OR :specialist = 1)
        """, {'term': term, 'specialist': int(term in specialist_rr)})

    binds = {'term': term}
    permitted = 'p.aic IS NOT NULL'
    if specialist_rr:
        exceptions = {f'rr_{i}': aic for i, aic in enumerate(specialist_rr)}
        placeholders = ', '.join(f':{key}' for key in exceptions)
        permitted += f' OR a.aic IN ({placeholders})'
        binds.update(exceptions)
    return database.query(QUERY_AIC + f"""
        WHERE ({permitted}) AND INSTR(LOWER(a.nome || ' ' || a.principio || ' ' || a.aic), :term) > 0
        ORDER BY LOWER(a.nome), a.aic FETCH FIRST 30 ROWS ONLY
    """, binds)

def centers(name):
    return database.query("""
        SELECT DISTINCT struttura, registro, patologia, TO_CHAR(edizione, 'YYYY-MM-DD') AS edizione
        FROM health.hf_centro_aifa
        WHERE nome_aifa = :name
        ORDER BY struttura, registro, patologia
    """, {'name': name})


def enqueue(aic):
    with database.connection() as connection, connection.cursor() as cursor:
        cursor.callproc('health.hf_ricerche.accoda', [aic])
        connection.commit()


def check_page(row, read_page):
    if not read_slots.acquire(blocking=False):
        return
    try:
        args = [row['id'], row['aic']]
        with database.connection() as connection, connection.cursor() as cursor:
            lease = cursor.var(str, size=32)
            cursor.callproc('health.hf_monitor.riserva', [*args, lease])
            token = lease.getvalue()
            connection.commit()
        if token:
            state = read_page(row)
            with database.connection() as connection, connection.cursor() as cursor:
                cursor.callproc('health.hf_monitor.registra', [*args, token, state])
                connection.commit()
    finally:
        read_slots.release()


def availability(aic, read_page):
    rows = database.query(QUERY_STOCK, {'aic': aic})
    pending = [row for row in rows if row['metodo'] == 'apoteca' and not row['fresco']]
    if pending:
        with ThreadPoolExecutor(max_workers=min(len(pending), 6)) as pool:
            list(pool.map(lambda row: check_page(row, read_page), pending))
        rows = database.query(QUERY_STOCK, {'aic': aic})
    fresh = [row for row in rows if row['fresco']]
    count = len({row['farmacia'] for row in rows if row['farmacia'] and row['metodo'] != 'collegamento'})
    link_rows = [row for row in rows if row['metodo'] == 'collegamento' and not row['farmacia']]
    searching = database.query("""
        SELECT COUNT(*) AS totale FROM health.hf_ricerca WHERE aic = :aic AND conclusa = 0
    """, {'aic': aic})[0]['totale']

    def public_row(row):
        return {key: row[key] for key in ('aic', 'farmacia', 'fonte', 'verificata_il', 'valida_fino', 'indirizzo_fonte')}

    return {
        'conferme': [public_row(row) for row in fresh if row['esito'] == 'confermato'],
        'segnalazioni': [public_row(row) for row in fresh if row['esito'] == 'disponibile'],
        'riprovare_fra': 13 if searching or any(row['metodo'] == 'apoteca' and not row['fresco'] for row in rows) else 0,
        'copertura': count,
        'ricerca_in_corso': searching,
        'portali': [{'nome': row['nome_fonte'], 'url': row['fonte']} for row in link_rows],
    }


def sources():
    return database.query("""
        SELECT f.sede AS farmacia, f.nome, f.url, f.tipo, f.metodo,
               TO_CHAR(SYS_EXTRACT_UTC(MAX(g.verificata_il)), 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS verificato_il
        FROM health.hf_fonte f LEFT JOIN health.hf_giacenza g ON g.fonte = f.id
        GROUP BY f.sede, f.nome, f.url, f.tipo, f.metodo
        ORDER BY f.metodo, f.nome
    """)
