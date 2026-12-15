-- Laboratorio Oracle didattico, da SQLcl / SQL*Plus.
-- I piani osservati con ALLSTATS LAST richiedono l'accesso alle viste diagnostiche.
-- La consultazione dell'applicazione non richiede questi privilegi.
SET LINESIZE 180
SET PAGESIZE 100
SET TIMING ON

-- Accesso mirato: due uguaglianze, un intervallo sulla data iniziale,
-- e filtro sulla fine, che può essere aperta.
VARIABLE struttura VARCHAR2(100)
VARIABLE indicazione VARCHAR2(100)
EXEC :struttura := 'STR001';
EXEC :indicazione := 'IND0019';
SELECT /*+ GATHER_PLAN_STATISTICS */ a.id, a.atto_id, a.data_inizio, a.data_fine
FROM autorizzazione a
WHERE a.struttura_codice = :struttura
  AND a.indicazione_codice = :indicazione
  AND a.data_inizio <= DATE '2026-09-30'
  AND (a.data_fine IS NULL OR a.data_fine >= DATE '2026-09-30');
SELECT plan_table_output
FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(NULL, NULL, 'ALLSTATS LAST +PREDICATE'));

-- Caso ampio: selezione sul range prima dell'aggregazione. Con un range ampio
-- un full scan può costare meno dell'accesso via indice.
SELECT /*+ GATHER_PLAN_STATISTICS */ area, principio, SUM(costo_euro) AS spesa
FROM v_fatti_spesa
WHERE data_erogazione >= DATE '2024-01-01' AND data_erogazione < DATE '2026-10-01'
GROUP BY area, principio;
SELECT plan_table_output
FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(NULL, NULL, 'ALLSTATS LAST +PREDICATE'));

-- Verifica dei tre concetti di grana: righe totali, chiavi distinte e orfane.
SELECT COUNT(*) AS righe, COUNT(DISTINCT codice) AS chiavi, SUM(orfana) AS orfane
FROM v_fatti_spesa;
