-- Trasformazione dei dati esistenti. Il runner imposta il contenitore e lo schema.
-- Eseguire esclusivamente su una copia recuperabile di HEALTH, con tutti gli scrittori fermi.
DECLARE
  n NUMBER;
BEGIN
  IF SYS_CONTEXT('USERENV','CURRENT_SCHEMA') <> 'HEALTH' OR SYS_CONTEXT('USERENV','CON_NAME') IN ('CDB$ROOT','PDB$SEED') THEN
    RAISE_APPLICATION_ERROR(-20901, 'Contesto Oracle non valido');
  END IF;

  SELECT COUNT(*) INTO n FROM (
    SELECT 1 FROM autorizzazione WHERE struttura_codice IS NOT NULL
    GROUP BY atto_id,struttura_codice,indicazione_codice,data_inizio
    HAVING COUNT(DISTINCT NVL(TO_CHAR(data_fine,'YYYYMMDDHH24MISS'),'senza fine')) > 1
  );
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20902, 'Autorizzazioni duplicate con date finali diverse'); END IF;

  SELECT COUNT(*) INTO n FROM (
    SELECT a.id, a.struttura_codice,
      ROW_NUMBER() OVER (PARTITION BY a.atto_id,a.struttura_codice,a.indicazione_codice,a.data_inizio ORDER BY a.id) posizione
    FROM autorizzazione a
  ) a WHERE (a.struttura_codice IS NULL OR a.posizione > 1)
    AND EXISTS (SELECT 1 FROM hp_publication p WHERE p.target_authorization_id=a.id);
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20903, 'Una pubblicazione usa una delle autorizzazioni da consolidare'); END IF;

  SELECT COUNT(*) INTO n FROM (
    SELECT m.principio_id FROM confezione c JOIN medicinale m ON m.id=c.medicinale_id
    GROUP BY m.principio_id HAVING COUNT(DISTINCT c.atc)>1
  );
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20904, 'Codici ATC divergenti per principio'); END IF;

  SELECT COUNT(*) INTO n FROM visita v JOIN piano p ON p.codice=v.piano_codice WHERE v.paziente_codice<>p.paziente_codice;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20905, 'Visita e piano con paziente diverso'); END IF;

  SELECT COUNT(*) INTO n FROM atto WHERE esterno <> CASE WHEN file_origine IS NULL THEN 1 ELSE 0 END;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20906, 'Atti esterni e fonti discordanti'); END IF;

  SELECT COUNT(*) INTO n FROM determina_farmaco WHERE registro IS NULL OR registro NOT IN ('SI','NO');
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20907, 'Indicatore di registro non interpretabile'); END IF;

  SELECT COUNT(*) INTO n FROM autorizzazione a JOIN indicazione i ON i.codice=a.indicazione_codice
    WHERE a.principio_id <> i.principio_id;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20908, 'Principio e indicazione discordanti nelle autorizzazioni'); END IF;

  SELECT COUNT(*) INTO n FROM piano p JOIN indicazione i ON i.codice=p.indicazione_codice
    WHERE p.principio_id <> i.principio_id;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20909, 'Principio e indicazione discordanti nei piani'); END IF;
END;
/

ALTER TABLE principio_attivo ADD atc VARCHAR2(30);
UPDATE principio_attivo p SET atc = (
  SELECT MIN(c.atc) FROM confezione c JOIN medicinale m ON m.id=c.medicinale_id WHERE m.principio_id=p.id
);

ALTER TABLE confezione ADD (principio_id NUMBER REFERENCES principio_attivo, medicinale VARCHAR2(500));
UPDATE confezione c SET (principio_id,medicinale) = (SELECT m.principio_id,m.nome FROM medicinale m WHERE m.id=c.medicinale_id);
ALTER TABLE confezione MODIFY (principio_id NOT NULL, medicinale NOT NULL);
ALTER TABLE confezione DROP (medicinale_id,atc) CASCADE CONSTRAINTS;

ALTER TABLE autorizzazione_ue ADD (principio_id NUMBER REFERENCES principio_attivo, medicinale VARCHAR2(500));
UPDATE autorizzazione_ue u SET (principio_id,medicinale) = (SELECT m.principio_id,m.nome FROM medicinale m WHERE m.id=u.medicinale_id);
ALTER TABLE autorizzazione_ue MODIFY (principio_id NOT NULL, medicinale NOT NULL);
ALTER TABLE autorizzazione_ue DROP COLUMN medicinale_id CASCADE CONSTRAINTS;

ALTER TABLE determina_farmaco RENAME TO mig_ambito_precedente;
-- Qui il runner inserisce il CREATE TABLE determina_farmaco del nuovo DDL.
-- CREA_AMBITO
INSERT INTO determina_farmaco (determina_id,medicinale,principio_id,classe,regime,con_registro)
SELECT f.determina_id,m.nome,m.principio_id,f.classe,f.regime,CASE f.registro WHEN 'SI' THEN 1 ELSE 0 END
FROM mig_ambito_precedente f JOIN medicinale m ON m.id=f.medicinale_id;
DROP TABLE mig_ambito_precedente;
DROP TABLE medicinale;

ALTER TABLE atto DROP COLUMN esterno CASCADE CONSTRAINTS;
ALTER TABLE visita ADD nota_testo CLOB;
UPDATE visita v SET nota_testo=(SELECT n.testo FROM nota_clinica n WHERE n.visita_codice=v.codice);
DROP TABLE nota_clinica;
ALTER TABLE visita DROP (paziente_codice,valore_numero) CASCADE CONSTRAINTS;

-- Le righe di origine rimangono in source_row. data_issue ne conserva il motivo di esclusione.
ALTER TABLE autorizzazione DISABLE ALL TRIGGERS;
INSERT INTO data_issue(file_name,row_number,code,detail)
SELECT 'CENTRO_AUTORIZZATO.csv',id,
       CASE WHEN struttura_codice IS NULL THEN 'STRUTTURA_MANCANTE' ELSE 'AUTORIZZAZIONE_RIPETUTA' END,
       denominazione_fonte
FROM (
  SELECT a.*,ROW_NUMBER() OVER (PARTITION BY atto_id,struttura_codice,indicazione_codice,data_inizio ORDER BY id) posizione
  FROM autorizzazione a
) WHERE struttura_codice IS NULL OR posizione > 1;
DELETE FROM autorizzazione WHERE id IN (
  SELECT id FROM (
    SELECT a.id,a.struttura_codice,ROW_NUMBER() OVER (PARTITION BY atto_id,struttura_codice,indicazione_codice,data_inizio ORDER BY id) posizione
    FROM autorizzazione a
  ) WHERE struttura_codice IS NULL OR posizione > 1
);
ALTER TABLE autorizzazione MODIFY struttura_codice NOT NULL;
ALTER TABLE autorizzazione DROP COLUMN principio_id CASCADE CONSTRAINTS;
ALTER TABLE autorizzazione ADD CONSTRAINT uq_autorizzazione UNIQUE (atto_id,struttura_codice,indicazione_codice,data_inizio);

INSERT INTO data_issue(file_name,row_number,code,detail)
SELECT 'REGISTRO_AIFA.csv',id,
       CASE WHEN struttura_codice IS NULL THEN 'STRUTTURA_MANCANTE' ELSE 'ABILITAZIONE_RIPETUTA' END,
       denominazione_fonte
FROM (
  SELECT a.*,ROW_NUMBER() OVER (PARTITION BY registro_codice,struttura_codice ORDER BY id) posizione
  FROM abilitazione_registro a
) WHERE struttura_codice IS NULL OR posizione > 1;
MERGE INTO abilitazione_registro a USING (
  SELECT MIN(id) id, MIN(data_inizio) data_inizio FROM abilitazione_registro
  WHERE struttura_codice IS NOT NULL GROUP BY registro_codice,struttura_codice HAVING COUNT(*) > 1
) s ON (a.id=s.id) WHEN MATCHED THEN UPDATE SET a.data_inizio=s.data_inizio;
DELETE FROM abilitazione_registro WHERE id IN (
  SELECT id FROM (
    SELECT a.id,a.struttura_codice,ROW_NUMBER() OVER (PARTITION BY registro_codice,struttura_codice ORDER BY id) posizione
    FROM abilitazione_registro a
  ) WHERE struttura_codice IS NULL OR posizione > 1
);
ALTER TABLE abilitazione_registro MODIFY struttura_codice NOT NULL;
ALTER TABLE abilitazione_registro ADD CONSTRAINT uq_abilitazione UNIQUE (registro_codice,struttura_codice);

ALTER TABLE piano DROP COLUMN principio_id CASCADE CONSTRAINTS;
-- CREA_FARMACIA
INSERT INTO farmacia (codice,denominazione,tipo,struttura_codice,asl)
SELECT 'FAR'||TO_CHAR(ROW_NUMBER() OVER (ORDER BY e.nome COLLATE BINARY),'FM000'),e.nome,
       CASE WHEN e.nome LIKE 'Farmacia ospedaliera %' THEN 'OSPEDALIERA' ELSE 'CONVENZIONATA' END,
       s.codice,
       CASE WHEN e.nome LIKE 'Farmacia convenzionata (DPC) %' THEN SUBSTR(e.nome,LENGTH('Farmacia convenzionata (DPC) ')+1) END
FROM (SELECT DISTINCT farmacia nome FROM erogazione) e
LEFT JOIN struttura s ON e.nome='Farmacia ospedaliera '||s.denominazione;
-- CREA_DISPONIBILITA
ALTER TABLE erogazione DISABLE ALL TRIGGERS;
ALTER TABLE erogazione ADD farmacia_codice VARCHAR2(30) REFERENCES farmacia;
UPDATE erogazione e SET farmacia_codice=(SELECT f.codice FROM farmacia f WHERE f.denominazione=e.farmacia);
DECLARE
  n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM erogazione e JOIN farmacia f ON f.codice=e.farmacia_codice
  WHERE e.canale <> CASE f.tipo WHEN 'OSPEDALIERA' THEN 'Distribuzione diretta' ELSE 'Distribuzione per conto' END;
  IF n > 0 THEN RAISE_APPLICATION_ERROR(-20910, 'Canale incompatibile con il tipo di farmacia'); END IF;
END;
/
ALTER TABLE erogazione MODIFY farmacia_codice NOT NULL;
ALTER TABLE erogazione DROP COLUMN farmacia;

DROP TRIGGER trg_autorizzazione;
