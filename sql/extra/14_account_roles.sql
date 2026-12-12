DECLARE
    v_owner VARCHAR2(128) := SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA');
    v_exists NUMBER;
    v_constraint VARCHAR2(30);
BEGIN
    SELECT COUNT(*) INTO v_exists FROM all_tab_columns
    WHERE owner = v_owner AND table_name = 'HP_ACCOUNT' AND column_name = 'DEMO_MODE';
    IF v_exists = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE hp_account ADD (demo_mode NUMBER(1) DEFAULT 0 NOT NULL CHECK(demo_mode IN (0,1)))';
    END IF;

    FOR target IN (SELECT 'HP_ACCOUNT' table_name FROM dual UNION ALL SELECT 'HP_INVITE' FROM dual) LOOP
        v_constraint := target.table_name || '_ROLE_V2';
        SELECT COUNT(*) INTO v_exists FROM all_constraints
        WHERE owner = v_owner AND table_name = target.table_name AND constraint_name = v_constraint;
        IF v_exists = 0 THEN
            EXECUTE IMMEDIATE 'ALTER TABLE ' || target.table_name || ' ADD CONSTRAINT ' || v_constraint || q'[ CHECK (
                (role = 'patient' AND patient_code IS NOT NULL AND clinician_code IS NULL AND director_structure IS NULL)
                OR (role = 'clinician' AND patient_code IS NULL AND clinician_code IS NOT NULL AND director_structure IS NULL)
                OR (role = 'director' AND patient_code IS NULL AND clinician_code IS NULL AND director_structure IS NOT NULL)
                OR (role IN ('member','pharmacist','reviewer','admin') AND patient_code IS NULL AND clinician_code IS NULL AND director_structure IS NULL)
            ]' || CASE WHEN target.table_name = 'HP_ACCOUNT' THEN q'[
                OR (role = 'system_demo' AND demo_mode = 1 AND patient_code IS NULL AND clinician_code IS NULL AND director_structure IS NULL)
            ]' END || ')';
        END IF;
        FOR old_role IN (
            SELECT constraint_name FROM all_constraints
            WHERE owner = v_owner AND table_name = target.table_name AND constraint_type = 'C'
              AND constraint_name <> v_constraint
              AND REGEXP_LIKE(search_condition_vc, '(^|[^[:alnum:]_])"?role"?[[:space:]]+IN[[:space:]]*[(]', 'i')
        ) LOOP
            EXECUTE IMMEDIATE 'ALTER TABLE ' || target.table_name || ' DROP CONSTRAINT ' ||
                DBMS_ASSERT.SIMPLE_SQL_NAME(old_role.constraint_name);
        END LOOP;
    END LOOP;

    MERGE INTO hp_migration target USING (SELECT '014_account_roles' version FROM dual) source
    ON (target.version = source.version)
    WHEN NOT MATCHED THEN INSERT (version) VALUES (source.version);
END;
/
