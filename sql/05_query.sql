CREATE OR REPLACE VIEW v_piani AS
SELECT p.*, z.asl, i.principio_id, a.nome principio, i.area,
       s.denominazione struttura,
       CASE WHEN EXISTS (
         SELECT 1 FROM autorizzazione x
         WHERE x.struttura_codice = p.struttura_codice
         AND x.indicazione_codice = p.indicazione_codice AND x.data_inizio <= p.data_emissione
         AND (x.data_fine IS NULL OR x.data_fine >= p.data_emissione)
       ) THEN 1 ELSE 0 END aut_emissione
FROM piano p JOIN paziente z ON z.codice = p.paziente_codice
JOIN indicazione i ON i.codice = p.indicazione_codice
JOIN principio_attivo a ON a.id = i.principio_id
JOIN struttura s ON s.codice = p.struttura_codice
/
CREATE OR REPLACE VIEW v_erogazioni AS
SELECT e.*, r.piano_codice, r.data_prescrizione,
       p.paziente_codice, p.struttura_codice, p.struttura, p.asl, p.principio_id,
       p.principio, p.area, p.indicazione_codice, p.data_emissione, p.data_scadenza,
       p.aut_emissione,
       CASE WHEN r.codice IS NULL THEN 1 ELSE 0 END orfana,
       CASE WHEN e.data_erogazione < p.data_emissione
                  OR e.data_erogazione > p.data_scadenza THEN 1 ELSE 0 END fuori_piano,
       CASE WHEN r.codice IS NOT NULL THEN
         CASE WHEN EXISTS (
           SELECT 1 FROM autorizzazione x
           WHERE x.struttura_codice = p.struttura_codice
           AND x.indicazione_codice = p.indicazione_codice AND x.data_inizio <= e.data_erogazione
           AND (x.data_fine IS NULL OR x.data_fine >= e.data_erogazione)
         ) THEN 1 ELSE 0 END
       END aut_erogazione
FROM erogazione e LEFT JOIN prescrizione r ON r.codice = e.prescrizione_codice
LEFT JOIN v_piani p ON p.codice = r.piano_codice
/
CREATE OR REPLACE VIEW v_recepimenti AS
-- Un ambito indica il farmaco (vale per tutte le sue indicazioni) oppure una sola indicazione.
SELECT DISTINCT t.id atto_id, d.id determina_id, a.nome principio,
       i.area, g.data_pubblicazione, t.data_atto,
       t.data_atto - g.data_pubblicazione giorni
FROM atto t JOIN determina d ON d.id = t.determina_id
JOIN pubblicazione_gu g ON g.id = d.gu_id
JOIN determina_farmaco df ON df.determina_id = d.id
LEFT JOIN indicazione si ON si.codice = df.indicazione_codice
JOIN principio_attivo a ON a.id = COALESCE(df.principio_id, si.principio_id)
JOIN indicazione i ON i.codice = si.codice OR (si.codice IS NULL AND i.principio_id = a.id)
WHERE t.data_atto IS NOT NULL
/
CREATE OR REPLACE VIEW v_fatti_spesa AS
SELECT e.codice, e.data_erogazione, e.costo_euro, e.confezioni,
       e.paziente_codice, e.struttura_codice, e.struttura, e.asl,
       COALESCE(e.principio, a.nome) principio,
       COALESCE(e.area, 'Non attribuibile') area,
       e.orfana
FROM v_erogazioni e JOIN confezione c ON c.aic = e.aic
JOIN principio_attivo a ON a.id = c.principio_id
/
-- Esempi eseguibili in SQLcl dopo aver definito le bind:
-- VAR dal VARCHAR2(10); EXEC :dal := '2024-01-01';
-- VAR al VARCHAR2(10); EXEC :al := '2026-09-30';
-- Pazienti attivi per ASL alla data di riferimento.
SELECT asl, COUNT(DISTINCT paziente_codice) pazienti
FROM v_piani
WHERE data_emissione <= DATE '2026-09-30' AND data_scadenza >= DATE '2026-09-30'
GROUP BY asl ORDER BY pazienti DESC
/
-- Spesa per area e principio. Le erogazioni orfane hanno area non attribuibile.
SELECT area, principio, SUM(costo_euro) spesa_euro
FROM v_fatti_spesa
WHERE data_erogazione BETWEEN DATE '2024-01-01' AND DATE '2026-09-30'
GROUP BY area, principio ORDER BY spesa_euro DESC
/
-- Distribuzione temporale della spesa.
SELECT TRUNC(data_erogazione, 'MM') mese, COUNT(*) erogazioni, SUM(costo_euro) spesa
FROM erogazione GROUP BY TRUNC(data_erogazione, 'MM') ORDER BY mese
/
-- Piani non conformi per ASL: DISTINCT implicito, una riga per piano.
SELECT asl, COUNT(*) totale, SUM(1 - aut_emissione) non_conformi,
       ROUND(100 * SUM(1 - aut_emissione) / NULLIF(COUNT(*), 0), 2) percentuale
FROM v_piani GROUP BY asl
/
-- Tempo medio GU -> atto regionale, senza raddoppiare per confezione.
SELECT area, COUNT(*) osservazioni, AVG(giorni) media_giorni
FROM (SELECT DISTINCT atto_id, determina_id, area, giorni FROM v_recepimenti)
WHERE giorni >= 0 GROUP BY area
/
-- Abilitazioni AIFA: la data mancante resta non verificabile.
SELECT registro_codice, struttura_codice, MIN(data_inizio) prima_data,
       COUNT(*) fonti, SUM(CASE WHEN data_inizio IS NULL THEN 1 ELSE 0 END) senza_data
FROM abilitazione_registro GROUP BY registro_codice, struttura_codice
/
-- Erogazioni e spesa per farmacia, separando ospedaliere e convenzionate.
SELECT f.tipo, f.denominazione, COUNT(*) erogazioni, SUM(e.costo_euro) spesa_euro
FROM erogazione e JOIN farmacia f ON f.codice = e.farmacia_codice
GROUP BY f.tipo, f.denominazione ORDER BY spesa_euro DESC
/
