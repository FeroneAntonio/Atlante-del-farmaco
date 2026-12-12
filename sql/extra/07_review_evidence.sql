CREATE TABLE hp_review_evidence (
 review_id VARCHAR2(32) NOT NULL REFERENCES hp_review ON DELETE CASCADE,
 field_name VARCHAR2(40) NOT NULL CHECK(field_name IN('structure','principle_id','indication','starts','ends','operation')),
 proposal_sha256 VARCHAR2(64) NOT NULL,
 value_json VARCHAR2(1000) NOT NULL CHECK(value_json IS JSON),
 source_act_id NUMBER NOT NULL REFERENCES atto,
 source_sha256 VARCHAR2(64) NOT NULL,
 page_number NUMBER NOT NULL CHECK(page_number BETWEEN 1 AND 100),
 method VARCHAR2(12) NOT NULL CHECK(method IN('text','ocr','visual')),
 quotation CLOB NOT NULL,
 explanation CLOB NOT NULL,
 verified_by VARCHAR2(32) NOT NULL REFERENCES hp_account,
 confirmed_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 extraction_truncated NUMBER(1) DEFAULT 0 NOT NULL CHECK(extraction_truncated IN(0,1)),
 PRIMARY KEY(review_id,field_name)
)
/
CREATE TABLE hp_review_attestation (
 review_id VARCHAR2(32) PRIMARY KEY REFERENCES hp_review ON DELETE CASCADE,
 proposal_sha256 VARCHAR2(64) NOT NULL,
 evidence_sha256 VARCHAR2(64) NOT NULL,
 source_sha256 VARCHAR2(64) NOT NULL,
 reviewer_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 decision VARCHAR2(12) NOT NULL CHECK(decision IN('approved','rejected')),
 rationale CLOB NOT NULL,
 reviewed_version NUMBER NOT NULL,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
)
/
CREATE TABLE hp_review_evidence_history (
 id VARCHAR2(32) PRIMARY KEY,
 review_id VARCHAR2(32) NOT NULL REFERENCES hp_review ON DELETE CASCADE,
 review_version NUMBER NOT NULL,
 field_name VARCHAR2(40) NOT NULL,
 snapshot CLOB NOT NULL CHECK(snapshot IS JSON),
 actor_id VARCHAR2(32) NOT NULL REFERENCES hp_account,
 created_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 UNIQUE(review_id,review_version)
)
/
INSERT INTO hp_migration(version) VALUES('007_review_evidence')
/
