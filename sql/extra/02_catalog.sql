-- Censimento ufficiale: distinto dalle strutture sintetiche/regolatorie della traccia.
CREATE TABLE hc_source (
 sha256 VARCHAR2(64) PRIMARY KEY, title VARCHAR2(500) NOT NULL,
 url VARCHAR2(1500) NOT NULL, reference_date DATE NOT NULL,
 acquired_at TIMESTAMP DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL,
 region_rows NUMBER NOT NULL, distinct_structures NUMBER NOT NULL,
 license_note VARCHAR2(500) NOT NULL
)
/
CREATE TABLE hc_site (
 source_sha VARCHAR2(64) NOT NULL REFERENCES hc_source,
 site_key VARCHAR2(100) NOT NULL, structure_code VARCHAR2(30) NOT NULL,
 subcode VARCHAR2(30), organization_name VARCHAR2(500) NOT NULL,
 site_name VARCHAR2(500) NOT NULL, type_code VARCHAR2(30) NOT NULL,
 type_label VARCHAR2(500) NOT NULL, legal_nature VARCHAR2(100),
 asl_name VARCHAR2(300), address VARCHAR2(500), postal_code VARCHAR2(20),
 municipality VARCHAR2(200), province VARCHAR2(10), phone VARCHAR2(100),
 source_row_number NUMBER NOT NULL, raw_payload CLOB NOT NULL CHECK(raw_payload IS JSON),
 PRIMARY KEY(source_sha,site_key)
)
/
CREATE INDEX hc_site_search ON hc_site(province, municipality)
/
