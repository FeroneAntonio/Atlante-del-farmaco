-- Viste aggregate del dataset sintetico. Nessun codice paziente o cartella.
CREATE OR REPLACE VIEW ha_spesa AS
SELECT TO_CHAR(data_erogazione,'YYYY-MM') mese,area,principio,asl,struttura,struttura_codice,
 COUNT(*) erogazioni,SUM(costo_euro) spesa_euro,SUM(confezioni) confezioni,
 SUM(orfana) erogazioni_orfane
FROM v_fatti_spesa
GROUP BY TO_CHAR(data_erogazione,'YYYY-MM'),area,principio,asl,struttura,struttura_codice
/
CREATE OR REPLACE VIEW ha_conformita AS
SELECT TO_CHAR(data_emissione,'YYYY-MM') mese,area,principio,asl,struttura,struttura_codice,
 COUNT(*) piani,SUM(1-aut_emissione) non_conformi
FROM hp_v_piani GROUP BY TO_CHAR(data_emissione,'YYYY-MM'),area,principio,asl,struttura,struttura_codice
/
CREATE OR REPLACE VIEW ha_centri AS
SELECT province provincia,municipality comune,legal_nature natura_giuridica,COUNT(*) sedi
FROM hc_site GROUP BY province,municipality,legal_nature
/
