-- Il package 04 va compilato prima dei trigger. Vedere scripts/manage.py.
-- Gli intervalli del dataset hanno estremi INCLUSI; il subentro avviene il
-- giorno del nuovo atto, la vecchia autorizzazione finisce il giorno prima.
CREATE OR REPLACE TRIGGER trg_guard_aut
BEFORE INSERT OR UPDATE OR DELETE ON autorizzazione
DECLARE v_id NUMBER;
BEGIN
    SELECT id INTO v_id FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
END;
/
CREATE OR REPLACE TRIGGER trg_guard_piano
BEFORE INSERT OR UPDATE OR DELETE ON piano
DECLARE v_id NUMBER;
BEGIN
    SELECT id INTO v_id FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
END;
/
CREATE OR REPLACE TRIGGER trg_guard_prescr
BEFORE INSERT OR UPDATE OR DELETE ON prescrizione
DECLARE v_id NUMBER;
BEGIN
    SELECT id INTO v_id FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
END;
/
CREATE OR REPLACE TRIGGER trg_guard_erog
BEFORE INSERT OR UPDATE OR DELETE ON erogazione
DECLARE v_id NUMBER;
BEGIN
    SELECT id INTO v_id FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
END;
/
CREATE OR REPLACE TRIGGER trg_guard_rel
BEFORE INSERT OR UPDATE OR DELETE ON atto_relazione
DECLARE v_id NUMBER;
BEGIN
    SELECT id INTO v_id FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
END;
/
-- La coerenza farmaco/indicazione e la struttura obbligatoria sono ora vincoli dello schema.
-- Una struttura non può avere due autorizzazioni valide nello stesso periodo per la stessa indicazione.
-- Il controllo avviene a fine istruzione (compound trigger) per non leggere la tabella mutante.
-- Nei dati della traccia non esistono sovrapposizioni tra atti diversi: il vincolo li rispetta già.
CREATE OR REPLACE TRIGGER trg_aut_periodi
FOR INSERT OR UPDATE OF struttura_codice, indicazione_codice, data_inizio, data_fine ON autorizzazione
COMPOUND TRIGGER
    TYPE id_list IS TABLE OF autorizzazione.id%TYPE INDEX BY PLS_INTEGER;
    v_ids id_list;
    v_n PLS_INTEGER := 0;
    AFTER EACH ROW IS
    BEGIN
        v_n := v_n + 1;
        v_ids(v_n) := :NEW.id;
    END AFTER EACH ROW;
    AFTER STATEMENT IS
        v_count NUMBER;
    BEGIN
        FOR i IN 1..v_n LOOP
            SELECT COUNT(*) INTO v_count
            FROM autorizzazione a
            JOIN autorizzazione b
              ON b.struttura_codice = a.struttura_codice
             AND b.indicazione_codice = a.indicazione_codice
             AND b.id <> a.id
            WHERE a.id = v_ids(i)
              AND b.data_inizio <= NVL(a.data_fine, DATE '9999-12-31')
              AND (b.data_fine IS NULL OR b.data_fine >= a.data_inizio)
              AND ROWNUM = 1;
            IF v_count > 0 THEN
                RAISE_APPLICATION_ERROR(-20014,
                    'Periodo sovrapposto a un''altra autorizzazione della stessa struttura per la stessa indicazione');
            END IF;
        END LOOP;
    END AFTER STATEMENT;
END;
/

CREATE OR REPLACE TRIGGER trg_piano
BEFORE INSERT OR UPDATE ON piano
FOR EACH ROW
DECLARE
    v_struttura medico.struttura_codice%TYPE;
    v_count NUMBER;
BEGIN
    IF UPDATING THEN
        SELECT COUNT(*) INTO v_count FROM prescrizione
        WHERE piano_codice = :OLD.codice AND ROWNUM = 1;
        IF v_count > 0 THEN
            RAISE_APPLICATION_ERROR(-20006, 'Piano con prescrizioni: emettere un nuovo piano');
        END IF;
    END IF;
    SELECT struttura_codice INTO v_struttura FROM medico WHERE codice = :NEW.medico_codice;
    IF v_struttura <> :NEW.struttura_codice THEN
        RAISE_APPLICATION_ERROR(-20007, 'Il medico non lavora nella struttura del piano');
    END IF;
    IF health_rules.autorizzata(:NEW.struttura_codice, :NEW.indicazione_codice,
        :NEW.data_emissione) = 0 THEN
        RAISE_APPLICATION_ERROR(-20002, 'Struttura non autorizzata alla data del piano');
    END IF;
END;
/
CREATE OR REPLACE TRIGGER trg_prescrizione
BEFORE INSERT OR UPDATE ON prescrizione
FOR EACH ROW
DECLARE v_count NUMBER;
BEGIN
    IF UPDATING THEN
        SELECT COUNT(*) INTO v_count FROM erogazione
        WHERE prescrizione_codice = :OLD.codice AND ROWNUM = 1;
        IF v_count > 0 THEN
            RAISE_APPLICATION_ERROR(-20008, 'Prescrizione già erogata');
        END IF;
    END IF;
    health_rules.verifica_piano(:NEW.piano_codice, :NEW.data_prescrizione);
END;
/
CREATE OR REPLACE TRIGGER trg_erogazione
BEFORE INSERT OR UPDATE ON erogazione
FOR EACH ROW
DECLARE
    v_piano VARCHAR2(100);
    v_data DATE;
    v_principio NUMBER;
    v_principio_confezione NUMBER;
BEGIN
    IF :NEW.prescrizione_codice IS NULL THEN
        RAISE_APPLICATION_ERROR(-20009, 'Prescrizione mancante');
    END IF;
    SELECT r.piano_codice, r.data_prescrizione, i.principio_id
    INTO v_piano, v_data, v_principio
    FROM prescrizione r JOIN piano p ON p.codice = r.piano_codice
    JOIN indicazione i ON i.codice = p.indicazione_codice
    WHERE r.codice = :NEW.prescrizione_codice;
    IF :NEW.data_erogazione < v_data THEN
        RAISE_APPLICATION_ERROR(-20010, 'Erogazione precedente alla prescrizione');
    END IF;
    health_rules.verifica_piano(v_piano, :NEW.data_erogazione);
    SELECT principio_id INTO v_principio_confezione FROM confezione WHERE aic = :NEW.aic;
    IF v_principio <> v_principio_confezione THEN
        RAISE_APPLICATION_ERROR(-20011, 'Confezione diversa dal farmaco del piano');
    END IF;
    -- Il controllo aggregato sulle quantità è nel compound trigger successivo,
    -- evitando SELECT sulla tabella mutante.
END;
/
CREATE OR REPLACE TRIGGER trg_quantita_erogata
FOR INSERT OR UPDATE ON erogazione
COMPOUND TRIGGER
    TYPE code_list IS TABLE OF BOOLEAN INDEX BY VARCHAR2(100);
    v_codici code_list;
    AFTER EACH ROW IS
    BEGIN
        v_codici(:NEW.prescrizione_codice) := TRUE;
    END AFTER EACH ROW;
    AFTER STATEMENT IS
        v_prescritte NUMBER;
        v_erogate NUMBER;
        v_codice prescrizione.codice%TYPE;
    BEGIN
        v_codice := v_codici.FIRST;
        WHILE v_codice IS NOT NULL LOOP
            SELECT r.confezioni, NVL(SUM(e.confezioni), 0)
            INTO v_prescritte, v_erogate
            FROM prescrizione r LEFT JOIN erogazione e ON e.prescrizione_codice = r.codice
            WHERE r.codice = v_codice GROUP BY r.confezioni;
            IF v_erogate > v_prescritte THEN
                RAISE_APPLICATION_ERROR(-20012, 'Quantità erogata superiore a quella prescritta');
            END IF;
            v_codice := v_codici.NEXT(v_codice);
        END LOOP;
    END AFTER STATEMENT;
END;
/
CREATE OR REPLACE TRIGGER trg_sostituzione
AFTER INSERT OR UPDATE OF completa ON atto_relazione
FOR EACH ROW
DECLARE v_data DATE; v_count NUMBER;
BEGIN
    IF :NEW.tipo = 'SOSTITUISCE' AND :NEW.completa = 1 THEN
        SELECT data_atto INTO v_data FROM atto WHERE id = :NEW.atto_id;
        IF v_data IS NULL THEN
            RAISE_APPLICATION_ERROR(-20004, 'Data di subentro mancante');
        END IF;
        SELECT COUNT(*) INTO v_count FROM autorizzazione
        WHERE atto_id = :NEW.precedente_id AND data_inizio >= v_data AND ROWNUM = 1;
        IF v_count > 0 THEN
            RAISE_APPLICATION_ERROR(-20013, 'Autorizzazioni precedenti iniziano dopo il subentro');
        END IF;
        UPDATE autorizzazione SET data_fine = v_data - 1
        WHERE atto_id = :NEW.precedente_id
          AND (data_fine IS NULL OR data_fine >= v_data);
    END IF;
END;
/

CREATE OR REPLACE TRIGGER trg_guard_atto
BEFORE INSERT OR UPDATE OR DELETE ON atto
DECLARE v_id NUMBER;
BEGIN
    SELECT id INTO v_id FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
END;
/

-- Il canale dipende dal tipo di farmacia: DPC solo nelle convenzionate, diretta solo nelle ospedaliere.
CREATE OR REPLACE TRIGGER trg_erogazione_farmacia
BEFORE INSERT OR UPDATE OF canale, farmacia_codice ON erogazione
FOR EACH ROW
DECLARE
    v_tipo farmacia.tipo%TYPE;
BEGIN
    SELECT tipo INTO v_tipo FROM farmacia WHERE codice = :NEW.farmacia_codice;
    IF :NEW.canale = 'Distribuzione per conto' AND v_tipo <> 'CONVENZIONATA' THEN
        RAISE_APPLICATION_ERROR(-20015, 'Erogazione per conto in una farmacia non convenzionata');
    END IF;
    IF :NEW.canale = 'Distribuzione diretta' AND v_tipo <> 'OSPEDALIERA' THEN
        RAISE_APPLICATION_ERROR(-20016, 'Erogazione diretta in una farmacia non ospedaliera');
    END IF;
END;
/
