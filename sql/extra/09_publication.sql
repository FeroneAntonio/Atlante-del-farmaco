ALTER TABLE hp_review_attestation ADD proposal_snapshot CLOB CHECK(proposal_snapshot IS JSON WITH UNIQUE KEYS)
/
CREATE TABLE hp_publication_clock (
 id NUMBER PRIMARY KEY CHECK(id=1), revision NUMBER DEFAULT 0 NOT NULL CHECK(revision>=0)
)
/
INSERT INTO hp_publication_clock(id,revision) VALUES(1,0)
/
CREATE SEQUENCE hp_authorization_id START WITH 1000000000 NOCACHE
/
CREATE TABLE hp_publication (
 id VARCHAR2(32) PRIMARY KEY,
 review_id VARCHAR2(32) NOT NULL UNIQUE REFERENCES hp_review,
 revision NUMBER NOT NULL UNIQUE,
 review_version NUMBER NOT NULL,
 proposal_snapshot CLOB NOT NULL CHECK(proposal_snapshot IS JSON WITH UNIQUE KEYS),
 proposal_sha256 VARCHAR2(64) NOT NULL,
 evidence_sha256 VARCHAR2(64) NOT NULL,
 source_sha256 VARCHAR2(64) NOT NULL,
 actor_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 operation VARCHAR2(8) NOT NULL CHECK(operation IN('add','close')),
 authorization_id NUMBER UNIQUE,
 target_authorization_id NUMBER,
 structure_code VARCHAR2(100) NOT NULL REFERENCES struttura,
 principle_id NUMBER NOT NULL REFERENCES principio_attivo,
 indication_code VARCHAR2(100) NOT NULL REFERENCES indicazione,
 source_act_id NUMBER NOT NULL REFERENCES atto,
 starts DATE NOT NULL, ends DATE,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 CHECK(ends IS NULL OR ends>=starts),
 CHECK((operation='add' AND authorization_id>=1000000000 AND target_authorization_id IS NULL)
   OR (operation='close' AND authorization_id IS NULL AND target_authorization_id IS NOT NULL AND ends IS NULL))
)
/
CREATE TABLE hp_withdrawal (
 id VARCHAR2(32) PRIMARY KEY,
 publication_id VARCHAR2(32) NOT NULL REFERENCES hp_publication,
 author_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 rationale CLOB NOT NULL,
 state VARCHAR2(12) DEFAULT 'pending' NOT NULL CHECK(state IN('pending','approved','rejected')),
 version NUMBER DEFAULT 1 NOT NULL,
 decided_by VARCHAR2(32) REFERENCES hp_account,
 decision_rationale CLOB,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 decided_at TIMESTAMP
)
/
CREATE TABLE hp_publication_event (
 id VARCHAR2(32) PRIMARY KEY,
 publication_id VARCHAR2(32) NOT NULL REFERENCES hp_publication,
 revision NUMBER NOT NULL UNIQUE,
 kind VARCHAR2(12) NOT NULL CHECK(kind IN('published','withdrawn')),
 withdrawal_id VARCHAR2(32) UNIQUE REFERENCES hp_withdrawal,
 actor_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 UNIQUE(publication_id,kind),
 CHECK((kind='published' AND withdrawal_id IS NULL) OR (kind='withdrawn' AND withdrawal_id IS NOT NULL))
)
/
CREATE TABLE hp_notification (
 id VARCHAR2(32) PRIMARY KEY,
 account_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 event_id VARCHAR2(32) NOT NULL REFERENCES hp_publication_event,
 title VARCHAR2(200) NOT NULL,
 body VARCHAR2(1000) NOT NULL,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 read_at TIMESTAMP,
 UNIQUE(account_id,event_id)
)
/
CREATE INDEX hp_notification_account ON hp_notification(account_id,created_at)
/
CREATE INDEX hp_publication_scope ON hp_publication(structure_code,principle_id,indication_code)
/
CREATE OR REPLACE VIEW hp_active_publication AS
SELECT p.* FROM hp_publication p WHERE NOT EXISTS(
 SELECT 1 FROM hp_publication_event e WHERE e.publication_id=p.id AND e.kind='withdrawn')
/
CREATE OR REPLACE VIEW hp_effective_authorization AS
WITH originals AS (
 SELECT a.id,a.atto_id,a.struttura_codice,a.denominazione_fonte,i.principio_id,a.indicazione_codice,a.data_inizio,a.data_fine,
 CAST(NULL AS VARCHAR2(32)) publication_id,0 publication_revision
 FROM autorizzazione a JOIN indicazione i ON i.codice=a.indicazione_codice
 UNION ALL
 SELECT p.authorization_id,p.source_act_id,p.structure_code,s.denominazione,p.principle_id,p.indication_code,
 p.starts,p.ends,p.id,p.revision FROM hp_active_publication p JOIN struttura s ON s.codice=p.structure_code WHERE p.operation='add'
), cutoffs AS (
 SELECT o.*,(SELECT MIN(c.starts)-1 FROM hp_active_publication c WHERE c.operation='close' AND c.target_authorization_id=o.id) cutoff FROM originals o
)
SELECT id,atto_id,struttura_codice,denominazione_fonte,principio_id,indicazione_codice,data_inizio,
 CASE WHEN cutoff IS NULL OR data_fine<=cutoff THEN data_fine ELSE cutoff END data_fine,
 publication_id,publication_revision
FROM cutoffs
/
CREATE UNIQUE INDEX hp_withdrawal_pending ON hp_withdrawal(CASE WHEN state='pending' THEN publication_id ELSE NULL END)
/
CREATE OR REPLACE VIEW hp_publication_public AS
SELECT p.id,p.review_id,p.revision,p.operation,p.authorization_id,p.target_authorization_id,
 p.structure_code,s.denominazione structure_name,p.principle_id,z.nome principle_name,p.indication_code,i.area,
 p.source_act_id,t.protocollo,p.source_sha256,p.starts,p.ends,p.created_at,
 (SELECT MAX(e.revision) FROM hp_publication_event e WHERE e.publication_id=p.id AND e.kind='withdrawn') withdrawn_revision,
 (SELECT MAX(e.created_at) FROM hp_publication_event e WHERE e.publication_id=p.id AND e.kind='withdrawn') withdrawn_at
FROM hp_publication p JOIN struttura s ON s.codice=p.structure_code JOIN principio_attivo z ON z.id=p.principle_id
JOIN indicazione i ON i.codice=p.indication_code JOIN atto t ON t.id=p.source_act_id
/
INSERT INTO hp_migration(version) VALUES('009_publication')
/
