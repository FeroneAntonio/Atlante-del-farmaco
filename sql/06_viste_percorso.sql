-- Viste del percorso pubblico del farmaco (health/medicine_path.py).
-- Nei sorgenti del server non esiste un file con la loro definizione: esistono solo nel
-- database. Questa bozza le riscrive per lo schema rivisto mantenendo le stesse colonne,
-- così medicine_path.py non cambia. Da confrontare con la definizione live prima di usarla.

-- Nomi commerciali di un principio attivo, da tutte le fonti che li citano.
CREATE OR REPLACE VIEW v_percorso_medicinali AS
SELECT principio_id, medicinale FROM confezione
UNION
SELECT principio_id, medicinale FROM autorizzazione_ue
UNION
SELECT COALESCE(df.principio_id, i.principio_id), df.medicinale
FROM determina_farmaco df LEFT JOIN indicazione i ON i.codice = df.indicazione_codice
/
CREATE OR REPLACE VIEW v_percorso_ue AS
SELECT principio_id, medicinale, procedura, parere_data, parere_esito, decisione_data
FROM autorizzazione_ue
/
-- La GU è un'entità: LEFT JOIN, perché alcune determine non hanno pubblicazione.
CREATE OR REPLACE VIEW v_percorso_aifa AS
SELECT COALESCE(df.principio_id, i.principio_id) principio_id, df.indicazione_codice,
       df.medicinale, d.id determina_id, d.numero, d.data_determina, d.tipo, d.esito,
       g.serie gu_serie, g.numero gu_numero, g.data_pubblicazione gu_data, df.classe, df.regime, df.con_registro
FROM determina d JOIN determina_farmaco df ON df.determina_id = d.id
LEFT JOIN pubblicazione_gu g ON g.id = d.gu_id
LEFT JOIN indicazione i ON i.codice = df.indicazione_codice
/
