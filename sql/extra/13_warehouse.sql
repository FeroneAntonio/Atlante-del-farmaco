CREATE TABLE health_dw.dim_data (
    giorno DATE PRIMARY KEY,
    mese DATE NOT NULL
)
/
CREATE TABLE health_dw.dim_struttura (
    codice VARCHAR2(100) PRIMARY KEY,
    denominazione VARCHAR2(500) NOT NULL
)
/
CREATE TABLE health_dw.dim_asl (nome VARCHAR2(200) PRIMARY KEY)
/
CREATE TABLE health_dw.dim_principio (nome VARCHAR2(500) PRIMARY KEY)
/
CREATE TABLE health_dw.dim_area (nome VARCHAR2(200) PRIMARY KEY)
/
CREATE TABLE health_dw.fatto_erogazione (
    codice VARCHAR2(100) PRIMARY KEY,
    data_erogazione DATE NOT NULL REFERENCES health_dw.dim_data,
    struttura_codice VARCHAR2(100) REFERENCES health_dw.dim_struttura,
    asl VARCHAR2(200) REFERENCES health_dw.dim_asl,
    principio VARCHAR2(500) NOT NULL REFERENCES health_dw.dim_principio,
    area VARCHAR2(200) NOT NULL REFERENCES health_dw.dim_area,
    confezioni NUMBER(8) NOT NULL,
    costo_euro NUMBER(14, 2) NOT NULL,
    orfana NUMBER(1) NOT NULL CHECK (orfana IN (0, 1)),
    fuori_piano NUMBER(1) NOT NULL CHECK (fuori_piano IN (0, 1)),
    aut_emissione NUMBER(1) CHECK (aut_emissione IN (0, 1)),
    aut_erogazione NUMBER(1) CHECK (aut_erogazione IN (0, 1))
)
/
CREATE TABLE health_dw.fatto_piano (
    codice VARCHAR2(100) PRIMARY KEY,
    data_emissione DATE NOT NULL REFERENCES health_dw.dim_data,
    data_scadenza DATE NOT NULL REFERENCES health_dw.dim_data,
    struttura_codice VARCHAR2(100) NOT NULL REFERENCES health_dw.dim_struttura,
    asl VARCHAR2(200) NOT NULL REFERENCES health_dw.dim_asl,
    principio VARCHAR2(500) NOT NULL REFERENCES health_dw.dim_principio,
    area VARCHAR2(200) NOT NULL REFERENCES health_dw.dim_area,
    aut_emissione NUMBER(1) NOT NULL CHECK (aut_emissione IN (0, 1))
)
/
CREATE GLOBAL TEMPORARY TABLE health_dw.staging (
    tipo CHAR(1) NOT NULL,
    codice VARCHAR2(100) NOT NULL,
    data_evento DATE NOT NULL,
    data_scadenza DATE,
    struttura_codice VARCHAR2(100),
    struttura VARCHAR2(500),
    asl VARCHAR2(200),
    principio VARCHAR2(500) NOT NULL,
    area VARCHAR2(200) NOT NULL,
    confezioni NUMBER(8),
    costo_euro NUMBER(14, 2),
    orfana NUMBER(1),
    fuori_piano NUMBER(1),
    aut_emissione NUMBER(1),
    aut_erogazione NUMBER(1),
    PRIMARY KEY (tipo, codice)
) ON COMMIT DELETE ROWS
/
CREATE TABLE health_dw.stato_caricamento (
    id NUMBER(1) PRIMARY KEY CHECK (id = 1),
    aggiornato_il TIMESTAMP WITH TIME ZONE,
    erogazioni NUMBER,
    piani NUMBER
)
/
CREATE OR REPLACE PROCEDURE health_dw.aggiorna AUTHID DEFINER AS
    v_lock NUMBER;
    v_erogazioni NUMBER;
    v_piani NUMBER;
BEGIN
    SELECT id INTO v_lock FROM health_dw.stato_caricamento WHERE id = 1 FOR UPDATE WAIT 5;

    -- Un solo statement legge entrambe le origini allo stesso SCN.
    INSERT INTO health_dw.staging
    SELECT tipo, codice, data_evento, data_scadenza, struttura_codice, struttura, asl,
           principio, area, confezioni, costo_euro, orfana, fuori_piano, aut_emissione, aut_erogazione
    FROM @OWNER@.hdw_sorgente;

    DELETE FROM health_dw.fatto_erogazione;
    DELETE FROM health_dw.fatto_piano;
    DELETE FROM health_dw.dim_data;
    DELETE FROM health_dw.dim_struttura;
    DELETE FROM health_dw.dim_asl;
    DELETE FROM health_dw.dim_principio;
    DELETE FROM health_dw.dim_area;

    INSERT INTO health_dw.dim_data
    SELECT giorno, TRUNC(giorno, 'MM')
    FROM (
        SELECT data_evento giorno FROM health_dw.staging
        UNION
        SELECT data_scadenza FROM health_dw.staging WHERE data_scadenza IS NOT NULL
    );
    INSERT INTO health_dw.dim_struttura
    SELECT DISTINCT struttura_codice, struttura FROM health_dw.staging WHERE struttura_codice IS NOT NULL;
    INSERT INTO health_dw.dim_asl SELECT DISTINCT asl FROM health_dw.staging WHERE asl IS NOT NULL;
    INSERT INTO health_dw.dim_principio SELECT DISTINCT principio FROM health_dw.staging;
    INSERT INTO health_dw.dim_area SELECT DISTINCT area FROM health_dw.staging;

    INSERT INTO health_dw.fatto_erogazione
    SELECT codice, data_evento, struttura_codice, asl, principio, area,
           confezioni, costo_euro, orfana, fuori_piano, aut_emissione, aut_erogazione
    FROM health_dw.staging WHERE tipo = 'E';
    v_erogazioni := SQL%ROWCOUNT;

    INSERT INTO health_dw.fatto_piano
    SELECT codice, data_evento, data_scadenza, struttura_codice, asl, principio, area, aut_emissione
    FROM health_dw.staging WHERE tipo = 'P';
    v_piani := SQL%ROWCOUNT;

    UPDATE health_dw.stato_caricamento
    SET aggiornato_il = SYSTIMESTAMP, erogazioni = v_erogazioni, piani = v_piani WHERE id = 1;
    COMMIT;
EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;
        RAISE;
END;
/
CREATE OR REPLACE VIEW health_dw.v_erogazioni AS
SELECT f.data_erogazione, d.mese, f.struttura_codice, s.denominazione struttura, f.asl,
       f.principio, f.area, f.confezioni, f.costo_euro, f.orfana,
       f.fuori_piano, f.aut_emissione, f.aut_erogazione
FROM health_dw.fatto_erogazione f JOIN health_dw.dim_data d ON d.giorno = f.data_erogazione
LEFT JOIN health_dw.dim_struttura s ON s.codice = f.struttura_codice
/
CREATE OR REPLACE VIEW health_dw.v_piani AS
SELECT f.data_emissione, f.data_scadenza, f.struttura_codice, s.denominazione struttura,
       f.asl, f.principio, f.area, f.aut_emissione
FROM health_dw.fatto_piano f JOIN health_dw.dim_struttura s ON s.codice = f.struttura_codice
/
