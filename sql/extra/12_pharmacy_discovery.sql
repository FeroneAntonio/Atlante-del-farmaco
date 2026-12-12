ALTER TABLE hf_giacenza ADD ricontrolla_fino TIMESTAMP WITH TIME ZONE
/
CREATE TABLE hf_ricerca (
    fonte REFERENCES hf_fonte(id),
    aic REFERENCES hf_aic(aic),
    posizione NUMBER(5) DEFAULT 0 NOT NULL,
    tentativi NUMBER(2) DEFAULT 0 NOT NULL,
    accodata_il TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    prossima TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    conclusa NUMBER(1) DEFAULT 0 NOT NULL CHECK (conclusa IN (0,1)),
    richiesta VARCHAR2(32),
    CONSTRAINT hf_ricerca_pk PRIMARY KEY (aic, fonte)
)
/
CREATE OR REPLACE PACKAGE hf_ricerche AUTHID DEFINER AS
    PROCEDURE accoda(p_aic IN VARCHAR2);
    PROCEDURE riserva(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_posizione IN NUMBER, p_richiesta OUT VARCHAR2);
    PROCEDURE registra(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_richiesta IN VARCHAR2,
                      p_azione IN VARCHAR2, p_url IN VARCHAR2, p_esito IN VARCHAR2);
END hf_ricerche;
/
CREATE OR REPLACE PACKAGE BODY hf_ricerche AS
    PROCEDURE accoda(p_aic IN VARCHAR2) IS
    BEGIN
        FOR s IN (
            SELECT f.id FROM hf_fonte f JOIN hf_aic m ON m.aic = p_aic AND m.origine = 'AIFA'
            WHERE f.metodo = 'apoteca'
              AND NOT EXISTS (SELECT 1 FROM hf_giacenza g WHERE g.fonte = f.id AND g.aic = p_aic)
            ORDER BY f.id
            FOR UPDATE OF f.prossima_lettura SKIP LOCKED
        ) LOOP
            BEGIN
                INSERT INTO hf_ricerca(fonte,aic)
                SELECT s.id,p_aic FROM dual
                WHERE (SELECT COUNT(*) FROM hf_ricerca r WHERE r.fonte = s.id AND r.conclusa = 0) < 10;
            EXCEPTION
                WHEN DUP_VAL_ON_INDEX THEN
                    UPDATE hf_ricerca SET posizione = 0, tentativi = 0, conclusa = 0, richiesta = NULL,
                        prossima = SYSTIMESTAMP, accodata_il = SYSTIMESTAMP
                    WHERE fonte = s.id AND aic = p_aic AND conclusa = 1 AND prossima <= SYSTIMESTAMP;
            END;
        END LOOP;
        UPDATE hf_giacenza SET ricontrolla_fino = SYSTIMESTAMP + INTERVAL '30' MINUTE
        WHERE aic = p_aic AND (ricontrolla_fino IS NULL OR ricontrolla_fino < SYSTIMESTAMP + INTERVAL '25' MINUTE)
          AND fonte IN (SELECT id FROM hf_fonte WHERE metodo = 'apoteca');
    END accoda;

    PROCEDURE riserva(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_posizione IN NUMBER, p_richiesta OUT VARCHAR2) IS
    BEGIN
        p_richiesta := NULL;
        UPDATE hf_fonte f SET prossima_lettura = SYSTIMESTAMP + INTERVAL '12' SECOND
        WHERE f.id = p_fonte AND f.metodo = 'apoteca'
          AND (f.prossima_lettura IS NULL OR f.prossima_lettura <= SYSTIMESTAMP)
          AND EXISTS (
              SELECT 1 FROM hf_ricerca r WHERE r.fonte = f.id AND r.aic = p_aic
                  AND r.conclusa = 0 AND r.posizione = p_posizione AND r.prossima <= SYSTIMESTAMP
          );
        IF SQL%ROWCOUNT = 1 THEN
            p_richiesta := RAWTOHEX(SYS_GUID());
            UPDATE hf_ricerca SET richiesta = p_richiesta, prossima = SYSTIMESTAMP + INTERVAL '2' MINUTE
                WHERE fonte = p_fonte AND aic = p_aic;
        END IF;
    END riserva;

    PROCEDURE registra(p_fonte IN VARCHAR2, p_aic IN VARCHAR2, p_richiesta IN VARCHAR2,
                      p_azione IN VARCHAR2, p_url IN VARCHAR2, p_esito IN VARCHAR2) IS
        v_sito hf_fonte.url%TYPE;
    BEGIN
        IF p_azione = 'trovata' AND p_esito IN ('disponibile','differito','non_verificabile') THEN
            SELECT url INTO v_sito FROM hf_fonte WHERE id = p_fonte AND metodo = 'apoteca';
            IF p_url IS NULL OR NOT REGEXP_LIKE(p_url, '^https://[a-z0-9-]+\.apotecanatura\.it/[a-z0-9/-]+\.html$')
                OR REGEXP_SUBSTR(p_url, '^https://[^/]+') <> REGEXP_SUBSTR(v_sito, '^https://[^/]+') THEN
                RETURN;
            END IF;
            UPDATE hf_ricerca SET richiesta = NULL, conclusa = 1,
                prossima = SYSTIMESTAMP + INTERVAL '1' DAY
            WHERE fonte = p_fonte AND aic = p_aic AND richiesta = p_richiesta;
            IF SQL%ROWCOUNT = 1 THEN
                INSERT INTO hf_giacenza(fonte,aic,url,esito,verificata_il,valida_fino,ricontrolla_fino)
                SELECT p_fonte,p_aic,p_url,p_esito,SYSTIMESTAMP,SYSTIMESTAMP + INTERVAL '5' MINUTE,
                    SYSTIMESTAMP + INTERVAL '30' MINUTE FROM dual
                WHERE NOT EXISTS (SELECT 1 FROM hf_giacenza WHERE fonte = p_fonte AND aic = p_aic);
            END IF;
        ELSIF p_azione IN ('avanza','chiudi','riprova') THEN
            UPDATE hf_ricerca SET richiesta = NULL,
                posizione = posizione + CASE WHEN p_azione = 'avanza' THEN 1 ELSE 0 END,
                conclusa = CASE WHEN p_azione = 'chiudi' OR (p_azione = 'riprova' AND tentativi >= 2) THEN 1 ELSE 0 END,
                prossima = CASE
                    WHEN p_azione = 'chiudi' OR (p_azione = 'riprova' AND tentativi >= 2) THEN SYSTIMESTAMP + INTERVAL '1' DAY
                    WHEN p_azione = 'riprova' THEN SYSTIMESTAMP + INTERVAL '30' SECOND
                    ELSE SYSTIMESTAMP
                END,
                tentativi = CASE WHEN p_azione = 'riprova' THEN tentativi + 1 ELSE 0 END
            WHERE fonte = p_fonte AND aic = p_aic AND richiesta = p_richiesta;
        END IF;
    END registra;
END hf_ricerche;
/
GRANT SELECT ON hf_ricerca TO health_read
/
GRANT EXECUTE ON hf_ricerche TO health_read
/
