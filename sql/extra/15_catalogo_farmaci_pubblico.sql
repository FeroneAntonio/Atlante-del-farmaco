CREATE TABLE hf_perimetro (
    aic VARCHAR2(9) PRIMARY KEY REFERENCES hf_aic(aic),
    regime VARCHAR2(4) NOT NULL CHECK (regime IN ('OTC','RRL','RNRL','OSP','USPL'))
)
/
CREATE TABLE hf_centro_aifa (
    id VARCHAR2(64) PRIMARY KEY,
    nome_aifa VARCHAR2(300 CHAR),
    struttura VARCHAR2(250 CHAR) NOT NULL,
    registro VARCHAR2(250 CHAR) NOT NULL,
    patologia VARCHAR2(250 CHAR) NOT NULL,
    indicazione VARCHAR2(3000 CHAR) NOT NULL,
    edizione DATE NOT NULL
)
/
CREATE INDEX hf_centro_aifa_nome_ix ON hf_centro_aifa (nome_aifa)
/
GRANT SELECT ON hf_perimetro TO health_read
/
GRANT SELECT ON hf_centro_aifa TO health_read
/
