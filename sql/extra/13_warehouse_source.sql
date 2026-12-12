CREATE OR REPLACE VIEW @OWNER@.hdw_sorgente AS
SELECT 'E' tipo, s.codice, s.data_erogazione data_evento, CAST(NULL AS DATE) data_scadenza,
       s.struttura_codice, s.struttura, s.asl, s.principio, s.area, s.confezioni, s.costo_euro,
       s.orfana, e.fuori_piano, e.aut_emissione, e.aut_erogazione
FROM @OWNER@.@SPENDING@ s JOIN @OWNER@.@DISPENSING@ e ON e.codice = s.codice
UNION ALL
SELECT 'P', p.codice, p.data_emissione, p.data_scadenza, p.struttura_codice, p.struttura,
       p.asl, p.principio, p.area, NULL, NULL, NULL, NULL, p.aut_emissione, NULL
FROM @OWNER@.@PLANS@ p
