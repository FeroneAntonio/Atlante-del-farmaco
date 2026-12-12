"""SQL Oracle parametrizzato. Le sole parti variabili sono scelte interne."""

from datetime import date

COMMON = """
    (:struttura IS NULL OR struttura_codice = :struttura)
    AND (:asl IS NULL OR asl = :asl)
    AND (:area IS NULL OR area = :area)
"""


def filter_binds(start: date, end: date, area=None, struttura=None, asl=None):
    return dict(dal=start, al=end, area=area, struttura=struttura, asl=asl)


def overview(warehouse=False):
    spending_source = "health_dw.v_erogazioni" if warehouse else "hp_v_fatti_spesa"
    orphan_source = "health_dw.v_erogazioni" if warehouse else "hp_v_erogazioni"
    return f"""
    SELECT
      (SELECT COUNT(*) FROM hp_v_piani WHERE data_emissione <= :al
        AND data_scadenza >= :al AND {COMMON}) piani_attivi,
      (SELECT COUNT(DISTINCT paziente_codice) FROM hp_v_piani
        WHERE data_emissione <= :al AND data_scadenza >= :al AND {COMMON}) pazienti_attivi,
      (SELECT NVL(SUM(costo_euro), 0) FROM {spending_source}
        WHERE data_erogazione BETWEEN :dal AND :al AND {COMMON}) spesa_euro,
      (SELECT COUNT(*) FROM {spending_source}
        WHERE data_erogazione BETWEEN :dal AND :al AND {COMMON}) erogazioni,
      (SELECT COUNT(*) FROM {orphan_source}
        WHERE orfana = 1 AND data_erogazione BETWEEN :dal AND :al
          AND :struttura IS NULL AND :asl IS NULL AND :area IS NULL) orfane
    FROM dual
    """


def patients_spending(group: str):
    key = "asl" if group == "asl" else "struttura"
    return f"""
    WITH fatti AS (
      SELECT {key} gruppo, COUNT(DISTINCT paziente_codice) pazienti_attivi,
             0 pazienti_periodo, 0 spesa_euro
      FROM hp_v_piani
      WHERE data_emissione <= :al AND data_scadenza >= :al AND {COMMON}
      GROUP BY {key}
      UNION ALL
      SELECT {key}, 0, COUNT(DISTINCT paziente_codice), SUM(costo_euro)
      FROM hp_v_fatti_spesa
      WHERE orfana = 0 AND data_erogazione BETWEEN :dal AND :al AND {COMMON}
      GROUP BY {key}
    )
    SELECT gruppo, SUM(pazienti_attivi) pazienti_attivi,
           SUM(pazienti_periodo) pazienti_periodo, SUM(spesa_euro) spesa_euro,
           ROUND(SUM(spesa_euro) / NULLIF(SUM(pazienti_periodo), 0), 2) media_paziente
    FROM fatti GROUP BY gruppo ORDER BY spesa_euro DESC, gruppo
    """


def spending(warehouse=False):
    source = "health_dw.v_erogazioni" if warehouse else "hp_v_fatti_spesa"
    return f"""
    WITH aggregati AS (
      SELECT area, principio, SUM(costo_euro) spesa_euro
      FROM {source} WHERE data_erogazione BETWEEN :dal AND :al AND {COMMON}
      GROUP BY area, principio
    )
    SELECT area, principio, spesa_euro,
           ROUND(100 * spesa_euro / NULLIF(SUM(spesa_euro) OVER (), 0), 2) quota_percento
    FROM aggregati ORDER BY spesa_euro DESC, principio
    """


def timeline(warehouse=False):
    spending_source = "health_dw.v_erogazioni" if warehouse else "hp_v_fatti_spesa"
    plans_source = "health_dw.v_piani" if warehouse else "hp_v_piani"
    return f"""
    WITH fatti AS (
      SELECT TRUNC(data_erogazione, 'MM') mese, COUNT(*) erogazioni,
             SUM(costo_euro) spesa_euro, 0 piani_emessi, 0 piani_in_scadenza
      FROM {spending_source} WHERE data_erogazione BETWEEN :dal AND :al AND {COMMON}
      GROUP BY TRUNC(data_erogazione, 'MM')
      UNION ALL
      SELECT TRUNC(data_emissione, 'MM'), 0, 0, COUNT(*), 0
      FROM {plans_source} WHERE data_emissione BETWEEN :dal AND :al AND {COMMON}
      GROUP BY TRUNC(data_emissione, 'MM')
      UNION ALL
      SELECT TRUNC(data_scadenza, 'MM'), 0, 0, 0, COUNT(*)
      FROM {plans_source} WHERE data_scadenza BETWEEN :dal AND :al AND {COMMON}
      GROUP BY TRUNC(data_scadenza, 'MM')
    )
    SELECT mese, SUM(erogazioni) erogazioni, SUM(spesa_euro) spesa_euro,
           SUM(piani_emessi) piani_emessi, SUM(piani_in_scadenza) piani_in_scadenza
    FROM fatti GROUP BY mese ORDER BY mese
    """


def compliance(group: str, warehouse=False):
    key = "asl" if group == "asl" else "struttura"
    plans_source = "health_dw.v_piani" if warehouse else "hp_v_piani"
    dispensing_source = "health_dw.v_erogazioni" if warehouse else "hp_v_erogazioni"
    return f"""
    WITH fatti AS (
      SELECT {key} gruppo, COUNT(*) piani, SUM(1 - aut_emissione) piani_non_conformi,
             0 erogazioni, 0 erogazioni_non_conformi, 0 fuori_piano, 0 senza_autorizzazione
      FROM {plans_source} WHERE data_emissione BETWEEN :dal AND :al AND {COMMON}
      GROUP BY {key}
      UNION ALL
      SELECT {key}, 0, 0, COUNT(*),
        SUM(CASE WHEN fuori_piano = 1 OR aut_emissione = 0 OR aut_erogazione = 0
                 THEN 1 ELSE 0 END),
        SUM(fuori_piano),
        SUM(CASE WHEN aut_emissione = 0 OR aut_erogazione = 0 THEN 1 ELSE 0 END)
      FROM {dispensing_source}
      WHERE orfana = 0 AND data_erogazione BETWEEN :dal AND :al AND {COMMON}
      GROUP BY {key}
    )
    SELECT gruppo, SUM(piani) piani, SUM(piani_non_conformi) piani_non_conformi,
      ROUND(100 * SUM(piani_non_conformi) / NULLIF(SUM(piani), 0), 2) percentuale_piani,
      SUM(erogazioni) erogazioni, SUM(erogazioni_non_conformi) erogazioni_non_conformi,
      ROUND(100 * SUM(erogazioni_non_conformi) / NULLIF(SUM(erogazioni), 0), 2) percentuale_erogazioni,
      SUM(fuori_piano) fuori_piano, SUM(senza_autorizzazione) senza_autorizzazione
    FROM fatti GROUP BY gruppo ORDER BY piani_non_conformi DESC, gruppo
    """


RECEIPTS = """
SELECT area, COUNT(*) osservazioni, ROUND(AVG(giorni), 2) media_giorni,
       MIN(giorni) minimo, MAX(giorni) massimo
FROM (SELECT DISTINCT atto_id, determina_id, area, data_atto, giorni FROM v_recepimenti) recepimento
WHERE data_atto BETWEEN :dal AND :al AND giorni >= 0
  AND (:area IS NULL OR area = :area)
  AND (:struttura IS NULL OR EXISTS (SELECT 1 FROM hp_effective_authorization a
       WHERE a.atto_id = recepimento.atto_id AND a.struttura_codice = :struttura))
GROUP BY area ORDER BY media_giorni DESC
"""

REGISTRIES = """
WITH regionali AS (
 SELECT DISTINCT a.struttura_codice, i.registro_codice
 FROM hp_effective_authorization a JOIN indicazione i ON i.codice = a.indicazione_codice
 WHERE a.struttura_codice IS NOT NULL AND i.registro_codice IS NOT NULL
 AND a.data_inizio <= :al AND (a.data_fine IS NULL OR a.data_fine >= :al)
), aifa AS (
 SELECT struttura_codice, registro_codice,
        MAX(CASE WHEN data_inizio <= :al THEN 1 ELSE 0 END) abilitata,
        MAX(CASE WHEN data_inizio IS NULL THEN 1 ELSE 0 END) data_mancante
 FROM abilitazione_registro WHERE struttura_codice IS NOT NULL
 GROUP BY struttura_codice, registro_codice
), confronto AS (
 SELECT COALESCE(r.struttura_codice, a.struttura_codice) struttura_codice,
        COALESCE(r.registro_codice, a.registro_codice) registro_codice,
        CASE WHEN r.struttura_codice IS NOT NULL THEN 1 ELSE 0 END regionale,
        NVL(a.abilitata, 0) aifa,
        NVL(a.data_mancante, 0) data_mancante
 FROM regionali r FULL OUTER JOIN aifa a
 ON a.struttura_codice = r.struttura_codice AND a.registro_codice = r.registro_codice
)
SELECT c.*, s.denominazione struttura, r.nome registro,
       CASE WHEN c.regionale = 1 AND c.aifa = 1 THEN 'ENTRAMBE'
            WHEN c.aifa = 0 AND c.data_mancante = 1 THEN 'DATA_AIFA_IGNOTA'
            WHEN c.regionale = 1 THEN 'SOLO_REGIONALE'
            WHEN c.aifa = 1 THEN 'SOLO_AIFA'
            ELSE 'NON_ATTIVA_ALLA_DATA' END stato
FROM confronto c JOIN struttura s ON s.codice = c.struttura_codice
JOIN registro r ON r.codice = c.registro_codice
WHERE (:struttura IS NULL OR c.struttura_codice = :struttura)
ORDER BY stato, struttura, registro
"""

AUTHORIZATIONS = """
SELECT a.id, s.denominazione struttura, p.nome principio,
       a.indicazione_codice, i.area, i.descrizione indicazione,
       a.data_inizio, a.data_fine, t.id atto_id, t.protocollo, t.file_origine
FROM hp_effective_authorization a JOIN struttura s ON s.codice = a.struttura_codice
JOIN indicazione i ON i.codice = a.indicazione_codice
JOIN principio_attivo p ON p.id = i.principio_id
JOIN atto t ON t.id = a.atto_id
WHERE a.data_inizio <= :al AND (a.data_fine IS NULL OR a.data_fine >= :al)
  AND (:struttura IS NULL OR a.struttura_codice = :struttura)
  AND (:principio IS NULL OR p.nome LIKE :principio ESCAPE '!')
  AND (:indicazione IS NULL OR i.codice = :indicazione)
ORDER BY struttura, p.nome, i.codice, a.id
OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
"""


FACILITY_DISPENSING = f"""
SELECT principio, COUNT(*) erogazioni, SUM(confezioni) confezioni, MAX(data_erogazione) ultima_erogazione,
       ROUND(AVG(CASE WHEN data_erogazione >= data_prescrizione THEN data_erogazione - data_prescrizione END), 1) giorni_prescrizione_erogazione
FROM hp_v_erogazioni
WHERE data_erogazione BETWEEN :dal AND :al AND {COMMON} AND orfana = 0
GROUP BY principio
ORDER BY ultima_erogazione DESC, principio
FETCH FIRST 50 ROWS ONLY
"""
