-- Il caricamento avviene con python scripts/manage.py load.
-- La trasformazione legge TUTTI i 17 CSV con csv.DictReader (delimiter=';').
-- L'intera importazione DML, sorgenti e anomalie incluse, è una transazione.
-- Un SHA-256 del contenuto dei CSV identifica l'importazione.
-- DDL -> caricamento -> package -> trigger -> viste.
-- SQLcl non legge i CSV direttamente: il runner usa bind ed executemany.
--
-- Scelte della trasformazione (bozza di revisione dello schema):
--  * Il medicinale non è più un'entità: diventa testo in confezione, autorizzazione_ue e
--    determina_farmaco. Il farmaco è il principio attivo.
--  * Un numero di GU è registrato una sola volta (serie, numero, data) e collegato alle sue
--    determine; se manca uno dei tre valori la determina resta senza GU (data_issue GU_INCOMPLETA).
--  * determina_farmaco: il CSV non indica l'indicazione, quindi l'ambito è generale
--    (sul farmaco). registro_monitoraggio SI/NO diventa con_registro 1/0.
--  * autorizzazione: le righe senza struttura restano solo in data_issue (STRUTTURA_MANCANTE).
--    Le righe ripetute nello stesso atto, con la struttura scritta in modo diverso, sono
--    caricate una volta (AUTORIZZAZIONE_RIPETUTA). Il principio attivo del CSV deve
--    coincidere con quello dell'indicazione (PRINCIPIO_INCOERENTE). I periodi della stessa
--    struttura e indicazione non si sovrappongono: lo verifica la trasformazione, perché
--    trg_aut_periodi è installato dopo il caricamento.
--  * abilitazione_registro: senza struttura -> STRUTTURA_MANCANTE; stessa coppia
--    registro-struttura da più sedi -> una sola riga (ABILITAZIONE_RIPETUTA).
--  * farmacia: una per ciascun nome distinto in EROGAZIONE. "Farmacia ospedaliera X" è
--    collegata alla struttura con denominazione X; "Farmacia convenzionata (DPC) Y" ha
--    l'azienda Y come ASL. Il canale si ricava dal tipo (verificato su EROGAZIONE: ospedaliere solo
--    diretta, convenzionate solo DPC); un canale diverso è un errore di caricamento.
--  * disponibilita non ha una fonte nel dataset: la alimenta l'applicazione.
--  * visita: il paziente si ricava dal piano (PAZIENTE_INCOERENTE se il CSV discorda).
--    La nota clinica diventa nota_testo (il CSV non la data: vale la data della visita).
--  * Il codice ATC è registrato sul principio attivo (ATC_INCOERENTE se le confezioni discordano).
--
WHENEVER SQLERROR EXIT SQL.SQLCODE
HOST python scripts/manage.py load

DECLARE
    caricamenti NUMBER;
BEGIN
    SELECT COUNT(*) INTO caricamenti FROM dataset_info WHERE id = 1;
    IF caricamenti <> 1 THEN
        RAISE_APPLICATION_ERROR(-20901, 'Caricamento non completato: controllare il runner Python');
    END IF;
END;
/

-- Conteggi verificabili a fine caricamento:
SELECT file_name, COUNT(*) AS righe FROM source_row GROUP BY file_name ORDER BY file_name
/
SELECT code, COUNT(*) AS anomalie FROM data_issue GROUP BY code ORDER BY code
/
SELECT f.tipo, e.canale, COUNT(DISTINCT f.codice) AS farmacie, COUNT(*) AS erogazioni
FROM farmacia f JOIN erogazione e ON e.farmacia_codice = f.codice GROUP BY f.tipo, e.canale ORDER BY 1, 2
/
SELECT con_registro, COUNT(*) AS ambiti FROM determina_farmaco GROUP BY con_registro
/
-- COUNT non accetta CLOB: si conta la condizione IS NOT NULL.
SELECT COUNT(*) AS visite, SUM(CASE WHEN nota_testo IS NOT NULL THEN 1 ELSE 0 END) AS con_nota FROM visita
/
WHENEVER SQLERROR CONTINUE
