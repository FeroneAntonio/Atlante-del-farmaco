-- Ruoli coerenti e recupero account a token monouso consegnato privatamente.
ALTER TABLE hp_account ADD CONSTRAINT hp_account_role_links CHECK (
 (role='patient' AND patient_code IS NOT NULL AND clinician_code IS NULL)
 OR (role='clinician' AND clinician_code IS NOT NULL AND patient_code IS NULL)
 OR (role IN('member','reviewer','admin') AND patient_code IS NULL AND clinician_code IS NULL)
)
/
ALTER TABLE hp_invite ADD CONSTRAINT hp_invite_role_links CHECK (
 (role='patient' AND patient_code IS NOT NULL AND clinician_code IS NULL)
 OR (role='clinician' AND clinician_code IS NOT NULL AND patient_code IS NULL)
 OR (role IN('member','reviewer','admin') AND patient_code IS NULL AND clinician_code IS NULL)
)
/
CREATE TABLE hp_reset (
 token_hash VARCHAR2(64) PRIMARY KEY,
 account_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 created_by VARCHAR2(32) NOT NULL REFERENCES hp_account,
 expires_at TIMESTAMP NOT NULL, used_at TIMESTAMP,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
INSERT INTO hp_migration(version) VALUES('004_identity')
/
