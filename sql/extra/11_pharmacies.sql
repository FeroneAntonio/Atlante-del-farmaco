CREATE TABLE hf_sede (
    id VARCHAR2(12) PRIMARY KEY,
    nome VARCHAR2(250 CHAR) NOT NULL,
    indirizzo VARCHAR2(250 CHAR) NOT NULL,
    comune VARCHAR2(120 CHAR) NOT NULL,
    provincia CHAR(2) NOT NULL,
    cap VARCHAR2(5),
    tipo VARCHAR2(50 CHAR),
    lat NUMBER(9,6),
    lng NUMBER(9,6),
    CONSTRAINT hf_provincia_ck CHECK (provincia IN ('AV','BN','CE','NA','SA')),
    CONSTRAINT hf_coordinate_ck CHECK (
        (lat IS NULL AND lng IS NULL) OR
        (lat IS NOT NULL AND lng IS NOT NULL AND lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180)
    )
)
/
CREATE TABLE hf_aic (
    aic VARCHAR2(9) PRIMARY KEY,
    nome VARCHAR2(300 CHAR) NOT NULL,
    principio VARCHAR2(1800 CHAR),
    confezione VARCHAR2(2000 CHAR),
    origine VARCHAR2(8) NOT NULL CHECK (origine IN ('AIFA','CORSO'))
)
/
CREATE TABLE hf_fonte (
    id VARCHAR2(40) PRIMARY KEY,
    sede REFERENCES hf_sede(id),
    nome VARCHAR2(200 CHAR) NOT NULL,
    url VARCHAR2(750 CHAR) NOT NULL,
    tipo VARCHAR2(120 CHAR) NOT NULL,
    metodo VARCHAR2(12) NOT NULL CHECK (metodo IN ('apoteca','collegamento','lettura')),
    indirizzo_fonte VARCHAR2(250 CHAR),
    prossima_lettura TIMESTAMP WITH TIME ZONE,
    CONSTRAINT hf_fonte_sede_ck CHECK (
        metodo <> 'apoteca' OR (sede IS NOT NULL AND indirizzo_fonte IS NOT NULL)
    )
)
/
CREATE TABLE hf_giacenza (
    fonte REFERENCES hf_fonte(id),
    aic REFERENCES hf_aic(aic),
    url VARCHAR2(750 CHAR) NOT NULL,
    esito VARCHAR2(18) CHECK (esito IN ('disponibile','differito','non_verificabile','confermato')),
    verificata_il TIMESTAMP WITH TIME ZONE,
    valida_fino TIMESTAMP WITH TIME ZONE,
    richiesta VARCHAR2(32),
    CONSTRAINT hf_giacenza_pk PRIMARY KEY (aic, fonte),
    CONSTRAINT hf_giacenza_fresca_ck CHECK (
        (esito IS NULL AND verificata_il IS NULL AND valida_fino IS NULL) OR
        (esito IS NOT NULL AND verificata_il IS NOT NULL AND valida_fino IS NOT NULL AND valida_fino > verificata_il)
    )
)
/
CREATE OR REPLACE PACKAGE hf_monitor AUTHID DEFINER AS
    PROCEDURE riserva(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_richiesta OUT VARCHAR2);
    PROCEDURE registra(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_richiesta IN VARCHAR2, p_esito IN VARCHAR2);
END hf_monitor;
/
CREATE OR REPLACE PACKAGE BODY hf_monitor AS
    PROCEDURE riserva(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_richiesta OUT VARCHAR2) IS
    BEGIN
        p_richiesta := NULL;
        UPDATE hf_fonte f SET prossima_lettura = SYSTIMESTAMP + INTERVAL '12' SECOND
        WHERE f.id = p_fonte AND f.metodo = 'apoteca'
          AND (f.prossima_lettura IS NULL OR f.prossima_lettura <= SYSTIMESTAMP)
          AND EXISTS (
              SELECT 1 FROM hf_giacenza g WHERE g.fonte = f.id AND g.aic = p_aic
                AND (g.valida_fino IS NULL OR g.valida_fino <= SYSTIMESTAMP)
          );
        IF SQL%ROWCOUNT = 1 THEN
            p_richiesta := RAWTOHEX(SYS_GUID());
            UPDATE hf_giacenza SET richiesta = p_richiesta
                WHERE fonte = p_fonte AND aic = p_aic;
        END IF;
    END riserva;

    PROCEDURE registra(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_richiesta IN VARCHAR2, p_esito IN VARCHAR2) IS
    BEGIN
        IF p_esito IN ('disponibile','differito','non_verificabile') THEN
            UPDATE hf_giacenza SET esito = p_esito, verificata_il = SYSTIMESTAMP,
                valida_fino = SYSTIMESTAMP + INTERVAL '5' MINUTE, richiesta = NULL
            WHERE fonte = p_fonte AND aic = p_aic AND richiesta = p_richiesta;
        END IF;
    END registra;
END hf_monitor;
/
GRANT SELECT ON hf_sede TO health_read
/
GRANT SELECT ON hf_aic TO health_read
/
GRANT SELECT ON hf_fonte TO health_read
/
GRANT SELECT ON hf_giacenza TO health_read
/
GRANT EXECUTE ON hf_monitor TO health_read
/
