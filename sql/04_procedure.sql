CREATE OR REPLACE PACKAGE health_rules AS
    -- Il farmaco è quello dell'indicazione: basta struttura, indicazione e data.
    FUNCTION autorizzata(
        p_struttura VARCHAR2, p_indicazione VARCHAR2, p_data DATE
    ) RETURN NUMBER;
    PROCEDURE verifica_piano(p_codice VARCHAR2, p_data DATE);
    PROCEDURE crea_prescrizione(
        p_codice VARCHAR2, p_piano VARCHAR2, p_data DATE, p_confezioni NUMBER
    );
    PROCEDURE sostituisci_atto(p_nuovo NUMBER, p_precedente NUMBER);
END health_rules;
/
CREATE OR REPLACE PACKAGE BODY health_rules AS
    FUNCTION autorizzata(
        p_struttura VARCHAR2, p_indicazione VARCHAR2, p_data DATE
    ) RETURN NUMBER IS
        v_count NUMBER;
    BEGIN
        SELECT COUNT(*) INTO v_count FROM autorizzazione
        WHERE struttura_codice = p_struttura
          AND indicazione_codice = p_indicazione
          AND data_inizio <= p_data AND (data_fine IS NULL OR p_data <= data_fine);
        IF v_count > 0 THEN RETURN 1; END IF;
        RETURN 0;
    END;

    PROCEDURE verifica_piano(p_codice VARCHAR2, p_data DATE) IS
        v_piano piano%ROWTYPE;
    BEGIN
        SELECT * INTO v_piano FROM piano WHERE codice = p_codice;
        IF p_data IS NULL OR p_data < v_piano.data_emissione
           OR p_data > v_piano.data_scadenza THEN
            RAISE_APPLICATION_ERROR(-20001, 'Piano non valido alla data richiesta');
        END IF;
        IF autorizzata(v_piano.struttura_codice, v_piano.indicazione_codice,
                       v_piano.data_emissione) = 0
           OR autorizzata(v_piano.struttura_codice, v_piano.indicazione_codice, p_data) = 0 THEN
            RAISE_APPLICATION_ERROR(-20002, 'Struttura priva di autorizzazione verificata');
        END IF;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN RAISE_APPLICATION_ERROR(-20003, 'Piano inesistente');
    END;

    PROCEDURE crea_prescrizione(
        p_codice VARCHAR2, p_piano VARCHAR2, p_data DATE, p_confezioni NUMBER
    ) IS
    BEGIN
        -- Il trigger applica le medesime regole anche al DML diretto.
        INSERT INTO prescrizione VALUES (p_codice, p_piano, p_data, p_confezioni);
        -- Commit deciso dal chiamante: la procedura è componibile.
    END;

    PROCEDURE sostituisci_atto(p_nuovo NUMBER, p_precedente NUMBER) IS
        v_guard NUMBER;
        v_data DATE;
    BEGIN
        SELECT id INTO v_guard FROM write_guard WHERE id = 1 FOR UPDATE WAIT 5;
        SELECT data_atto INTO v_data FROM atto WHERE id = p_nuovo;
        IF p_nuovo = p_precedente OR v_data IS NULL THEN
            RAISE_APPLICATION_ERROR(-20004, 'Sostituzione senza data o su se stessa');
        END IF;
        MERGE INTO atto_relazione r
        USING (SELECT p_nuovo nuovo, p_precedente precedente FROM dual) s
        ON (r.atto_id = s.nuovo AND r.precedente_id = s.precedente
            AND r.tipo = 'SOSTITUISCE')
        WHEN MATCHED THEN UPDATE SET completa = 1
        WHEN NOT MATCHED THEN
            INSERT (atto_id, precedente_id, tipo, completa)
            VALUES (s.nuovo, s.precedente, 'SOSTITUISCE', 1);
    END;
END health_rules;
/
