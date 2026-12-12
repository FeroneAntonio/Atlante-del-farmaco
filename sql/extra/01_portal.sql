-- Estensione separata: eseguire con il proprietario health, mai con il web runtime.
CREATE TABLE hp_account (
 id VARCHAR2(32) PRIMARY KEY, email VARCHAR2(254) NOT NULL UNIQUE,
 display_name VARCHAR2(120) NOT NULL, password_hash VARCHAR2(300) NOT NULL,
 role VARCHAR2(20) DEFAULT 'member' NOT NULL
 CHECK(role IN ('member','patient','clinician','reviewer','admin')),
 patient_code VARCHAR2(100) REFERENCES paziente(codice),
 clinician_code VARCHAR2(100) REFERENCES medico(codice),
 cf_lookup VARCHAR2(64) UNIQUE, cf_cipher VARCHAR2(500),
 disabled NUMBER(1) DEFAULT 0 NOT NULL CHECK(disabled IN(0,1)),
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_session (
 token_hash VARCHAR2(64) PRIMARY KEY, account_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 csrf_hash VARCHAR2(64) NOT NULL, expires_at TIMESTAMP NOT NULL,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE INDEX hp_session_account ON hp_session(account_id)
/
CREATE TABLE hp_invite (
 token_hash VARCHAR2(64) PRIMARY KEY, email VARCHAR2(254) NOT NULL,
 role VARCHAR2(20) NOT NULL CHECK(role IN('member','patient','clinician','reviewer','admin')),
 patient_code VARCHAR2(100) REFERENCES paziente(codice),
 clinician_code VARCHAR2(100) REFERENCES medico(codice), cf_lookup VARCHAR2(64), cf_cipher VARCHAR2(500),
 created_by VARCHAR2(32) REFERENCES hp_account, expires_at TIMESTAMP NOT NULL, used_at TIMESTAMP
)
/
CREATE TABLE hp_audit (
 id VARCHAR2(32) PRIMARY KEY, actor_id VARCHAR2(32) REFERENCES hp_account,
 action VARCHAR2(60) NOT NULL, resource_key VARCHAR2(160) NOT NULL,
 detail VARCHAR2(1000), created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE INDEX hp_audit_actor ON hp_audit(actor_id, created_at)
/
CREATE TABLE hp_ticket (
 id VARCHAR2(32) PRIMARY KEY, account_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 kind VARCHAR2(20) NOT NULL CHECK(kind IN('bug','data','support','care','claim')),
 title VARCHAR2(160) NOT NULL, body CLOB NOT NULL,
 state VARCHAR2(20) DEFAULT 'open' NOT NULL CHECK(state IN('open','triaged','in_progress','resolved','closed')),
 assigned_to VARCHAR2(32) REFERENCES hp_account,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 updated_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_comment (
 id VARCHAR2(32) PRIMARY KEY, ticket_id VARCHAR2(32) NOT NULL REFERENCES hp_ticket,
 account_id VARCHAR2(32) NOT NULL REFERENCES hp_account, body VARCHAR2(2000) NOT NULL,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_saved (
 id VARCHAR2(32) PRIMARY KEY, account_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 kind VARCHAR2(20) NOT NULL CONSTRAINT hp_saved_kind CHECK(kind IN('structure','question','alert','search')),
 label VARCHAR2(200) NOT NULL, payload CLOB NOT NULL CHECK(payload IS JSON),
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_delegation (
 id VARCHAR2(32) PRIMARY KEY, owner_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 delegate_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 expires_at TIMESTAMP NOT NULL, revoked_at TIMESTAMP,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 CHECK(owner_id <> delegate_id)
)
/
CREATE TABLE hp_emergency (
 id VARCHAR2(32) PRIMARY KEY, clinician_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 patient_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 reason_cipher VARCHAR2(3000) NOT NULL, expires_at TIMESTAMP NOT NULL,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_document (
 id VARCHAR2(32) PRIMARY KEY, owner_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 title VARCHAR2(160) NOT NULL, file_name VARCHAR2(80) NOT NULL UNIQUE,
 sha256 VARCHAR2(64) NOT NULL, size_bytes NUMBER NOT NULL,
 hidden NUMBER(1) DEFAULT 0 NOT NULL CHECK(hidden IN(0,1)),
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_review (
 id VARCHAR2(32) PRIMARY KEY, author_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 title VARCHAR2(200) NOT NULL, proposal CLOB NOT NULL CHECK(proposal IS JSON),
 state VARCHAR2(20) DEFAULT 'draft' NOT NULL CHECK(state IN('draft','submitted','approved','rejected')),
 version NUMBER DEFAULT 1 NOT NULL, approved_by VARCHAR2(32) REFERENCES hp_account,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_quota (
 quota_key VARCHAR2(160) PRIMARY KEY, used NUMBER DEFAULT 0 NOT NULL,
 expires_at TIMESTAMP NOT NULL
)
/
CREATE TABLE hp_migration (
 version VARCHAR2(60) PRIMARY KEY, applied_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
INSERT INTO hp_migration(version) VALUES('001_portal')
/
