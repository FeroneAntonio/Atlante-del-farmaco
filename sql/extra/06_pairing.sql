-- Codice monouso del destinatario. La registrazione non verifica l'email.
CREATE TABLE hp_pairing (
 token_hash VARCHAR2(64) PRIMARY KEY,
 account_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 expires_at TIMESTAMP NOT NULL, used_at TIMESTAMP,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 CONSTRAINT hp_pairing_account_token UNIQUE(account_id,token_hash)
)
/
ALTER TABLE hp_delegation ADD (
 pairing_hash VARCHAR2(64),
 CONSTRAINT hp_delegation_pair_unique UNIQUE(pairing_hash),
 CONSTRAINT hp_delegation_pair_fk FOREIGN KEY(delegate_id,pairing_hash)
  REFERENCES hp_pairing(account_id,token_hash)
)
/
INSERT INTO hp_migration(version) VALUES('006_pairing')
/
