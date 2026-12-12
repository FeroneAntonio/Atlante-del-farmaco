"""Evidenze pubbliche del percorso regolatorio per principio e indicazione."""
from datetime import date, datetime

from health.db import Database


SEARCH = """
SELECT i.codice, p.nome principio, i.area, DBMS_LOB.SUBSTR(i.descrizione, 260) estratto
FROM indicazione i JOIN principio_attivo p ON p.id = i.principio_id
WHERE :term IS NULL
   OR LOWER(p.nome) LIKE :term ESCAPE '!'
   OR LOWER(i.codice) LIKE :term ESCAPE '!'
   OR LOWER(i.area) LIKE :term ESCAPE '!'
   OR LOWER(i.descrizione) LIKE :term ESCAPE '!'
   OR EXISTS (SELECT 1 FROM v_percorso_medicinali m WHERE m.principio_id = p.id
              AND LOWER(m.medicinale) LIKE :term ESCAPE '!')
ORDER BY p.nome, i.codice
OFFSET :offset ROWS FETCH NEXT :count ROWS ONLY
"""

CATALOG = """
WITH matches AS (
    SELECT i.codice, p.nome principio, i.area, DBMS_LOB.SUBSTR(i.descrizione, 260) estratto,
           CASE WHEN LOWER(i.descrizione) LIKE :term ESCAPE '!'
                     OR LOWER(i.area) LIKE :term ESCAPE '!' THEN 1 ELSE 0 END patologia,
           CASE WHEN LOWER(p.nome) LIKE :term ESCAPE '!'
                     OR LOWER(i.codice) LIKE :term ESCAPE '!'
                     OR EXISTS (SELECT 1 FROM v_percorso_medicinali m WHERE m.principio_id = p.id
                                AND LOWER(m.medicinale) LIKE :term ESCAPE '!') THEN 1 ELSE 0 END farmaco
    FROM indicazione i JOIN principio_attivo p ON p.id = i.principio_id
)
SELECT codice, principio, area, estratto, patologia, farmaco
FROM matches WHERE patologia = 1 OR farmaco = 1
ORDER BY farmaco DESC, principio, codice
"""

INDICATION = """
SELECT i.codice, p.id principio_id, p.nome principio, i.area, i.descrizione,
       i.registro_codice, d.reference_date
FROM indicazione i JOIN principio_attivo p ON p.id = i.principio_id
CROSS JOIN dataset_info d
WHERE i.codice = :code AND d.id = 1
"""

RELATED = """
SELECT codice, area, DBMS_LOB.SUBSTR(descrizione, 160) estratto
FROM indicazione WHERE principio_id = :principle ORDER BY codice
"""

EUROPE = """
SELECT medicinale, procedura, parere_data, parere_esito, decisione_data
FROM v_percorso_ue WHERE principio_id = :principle
ORDER BY COALESCE(decisione_data, parere_data) DESC NULLS LAST, procedura
"""

ITALY = """
SELECT medicinale, determina_id, numero, data_determina, tipo, esito,
       gu_serie, gu_numero, gu_data
FROM v_percorso_aifa WHERE principio_id = :principle
ORDER BY data_determina DESC, determina_id, medicinale
"""

REGION = """
SELECT a.id autorizzazione_id, t.id atto_id, t.protocollo, t.data_atto, t.tipo,
       t.determina_id, a.struttura_codice, a.denominazione_fonte,
       s.denominazione struttura, s.comune, s.provincia, a.data_inizio, a.data_fine,
       CASE WHEN t.file_origine IS NOT NULL THEN 1 ELSE 0 END pdf,
       CASE WHEN a.data_inizio > :on_date THEN 'successiva'
            WHEN a.data_fine < :on_date THEN 'conclusa'
            ELSE 'efficace' END stato
FROM hp_effective_authorization a JOIN atto t ON t.id = a.atto_id
LEFT JOIN struttura s ON s.codice = a.struttura_codice
JOIN indicazione i ON i.codice = a.indicazione_codice
WHERE i.principio_id = :principle AND a.indicazione_codice = :code
ORDER BY t.data_atto DESC NULLS LAST, t.id, a.denominazione_fonte, a.id
"""

PAGE_SIZE = 25


def pattern(query: str) -> str | None:
    term = " ".join(query.lower().split())
    term = term.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{term}%" if term else None


def search(db: Database, query: str, offset: int) -> dict:
    rows = db.query(SEARCH, {"term": pattern(query),
                             "offset": offset, "count": PAGE_SIZE + 1})
    return {"indicazioni": rows[:PAGE_SIZE], "altre": len(rows) > PAGE_SIZE}


def catalog(db: Database, query: str, group: str, offset: int) -> dict:
    term = pattern(query)
    rows = db.query(CATALOG, {"term": term}) if term else []
    counts = {
        "tutto": len(rows),
        "patologie": sum(row["patologia"] for row in rows),
        "principi": sum(row["farmaco"] for row in rows),
    }
    if group != "tutto":
        column = "patologia" if group == "patologie" else "farmaco"
        rows = [row for row in rows if row[column]]
    return {"indicazioni": rows[offset:offset + 10], "totale": len(rows), "conteggi": counts}


def regional_evidence(rows: list[dict], snapshot: date, reference_date: date) -> dict:
    if snapshot > reference_date:
        return {"stato": "non_verificabile", "motivo": "data_fuori_copertura", "centri": None}
    if not rows:
        return {"stato": "non_verificabile", "motivo": "atti_assenti", "centri": None}
    if any(not row.get("data_atto") for row in rows):
        return {"stato": "non_verificabile", "motivo": "data_atto_assente", "centri": None}

    active = [row for row in rows if row["stato"] == "efficace"]
    documented = set()
    incomplete = False
    for row in active:
        act_date = row["data_atto"]
        if isinstance(act_date, datetime):
            act_date = act_date.date()
        if row.get("pdf") and row.get("protocollo") and row.get("struttura_codice") and act_date <= snapshot:
            documented.add(row["struttura_codice"])
        else:
            incomplete = True
    if incomplete:
        return {"stato": "parziale", "motivo": "riscontri_incompleti", "centri": len(documented)}
    if not documented:
        only_future = all(row["stato"] == "successiva" for row in rows)
        reason = "atti_successivi" if only_future else "nessuna_autorizzazione_efficace"
        return {"stato": "nessun_centro_documentato", "motivo": reason, "centri": 0}
    return {"stato": "documentato", "motivo": None, "centri": len(documented)}


def detail(db: Database, code: str, on_date: date | None) -> dict | None:
    indications = db.query(INDICATION, {"code": code.upper()})
    if not indications:
        return None
    indication = dict(indications[0])
    principle = indication.pop("principio_id")
    reference_date = indication.pop("reference_date").date()
    snapshot = on_date or reference_date
    evaluated_on = min(snapshot, reference_date)
    medicines = db.query("SELECT medicinale FROM v_percorso_medicinali WHERE principio_id=:p ORDER BY medicinale", {"p": principle})
    related = db.query(RELATED, {"principle": principle})
    europe = db.query(EUROPE, {"principle": principle})
    italy = db.query(ITALY, {"principle": principle})
    region = db.query(REGION, {"principle": principle, "code": indication["codice"],
                               "on_date": evaluated_on})
    centers = {row["struttura_codice"] for row in region
               if row["stato"] == "efficace" and row["struttura_codice"] is not None}
    unresolved = sum(row["stato"] == "efficace" and row["struttura_codice"] is None
                     for row in region)
    evidence = regional_evidence(region, snapshot, reference_date)
    return {"indicazione": indication, "al": snapshot, "riferimento": reference_date,
            "valutata_al": evaluated_on, "esito_regionale": evidence["stato"],
            "motivo_esito_regionale": evidence["motivo"], "centri_documentati": evidence["centri"],
            "medicinali": medicines, "correlate": related, "europa": europe, "italia": italy, "regione": region,
            "centri_efficaci": len(centers), "righe_efficaci_senza_codice": unresolved}
