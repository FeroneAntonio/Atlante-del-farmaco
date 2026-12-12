-- The closure target is an internal ID: the quotation explains its mapping to the source.
DECLARE
 v_name VARCHAR2(128);
BEGIN
 SELECT constraint_name INTO v_name FROM user_constraints
 WHERE table_name='HP_REVIEW_EVIDENCE' AND constraint_type='C'
 AND REGEXP_REPLACE(UPPER(search_condition_vc),'[[:space:]"]','') LIKE 'FIELD_NAMEIN(%';
 EXECUTE IMMEDIATE 'ALTER TABLE hp_review_evidence DROP CONSTRAINT ' || DBMS_ASSERT.SIMPLE_SQL_NAME(v_name);
 EXECUTE IMMEDIATE 'ALTER TABLE hp_review_evidence ADD CONSTRAINT hp_rev_ev_field_ck CHECK(field_name IN(''structure'',''principle_id'',''indication'',''starts'',''ends'',''operation'',''target_authorization_id''))';
END;
/
INSERT INTO hp_migration(version) VALUES('008_review_target')
/
