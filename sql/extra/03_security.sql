-- Estensione additiva: MFA e livello di verifica della sessione.
CREATE TABLE hp_mfa (
 account_id VARCHAR2(32) PRIMARY KEY REFERENCES hp_account,
 secret_cipher VARCHAR2(500) NOT NULL,
 enabled NUMBER(1) DEFAULT 0 NOT NULL CHECK(enabled IN(0,1)),
 last_counter NUMBER,
 recovery_hashes CLOB NOT NULL CHECK(recovery_hashes IS JSON),
 updated_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
ALTER TABLE hp_session ADD (
 factor_level NUMBER(1) DEFAULT 1 NOT NULL CHECK(factor_level IN(1,2))
)
/
INSERT INTO hp_migration(version) VALUES('003_security')
/
