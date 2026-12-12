"""Generate the SQL*Plus migration for a tested copy of the Health PDB."""
import argparse
from pathlib import Path
import re

SQL = Path(__file__).resolve().parents[1] / "sql"


def statements(relative_path):
    return [part.strip() for part in re.split(r"^/\s*$", (SQL / relative_path).read_text(), flags=re.M) if part.strip()]


def emit(parts):
    for statement in parts:
        print(statement + "\n/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", choices=["HEALTH_SCHEMA_QA", "HEALTH_SCHEMA_RELEASE"])
    args = parser.parse_args()
    print("WHENEVER OSERROR EXIT FAILURE ROLLBACK")
    print("WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK")
    print("SET DEFINE OFF SQLBLANKLINES ON")
    print(f"ALTER SESSION SET CONTAINER={args.pdb};")
    print("ALTER SESSION SET CURRENT_SCHEMA=HEALTH;")
    print("ALTER SESSION SET DDL_LOCK_TIMEOUT=10;")
    ddl = statements("01_ddl.sql")
    migration = (SQL / "migrations/20261208_schema.sql").read_text()
    for placeholder, table in (("AMBITO", "determina_farmaco"), ("FARMACIA", "farmacia"), ("DISPONIBILITA", "disponibilita")):
        create = next(part for part in ddl if re.search(rf"(?m)^CREATE TABLE {table} \(", part))
        migration = migration.replace(f"-- CREA_{placeholder}", create + "\n/")
    print(migration)

    for statement in ddl:
        match = re.search(r"(?m)^CREATE INDEX (\w+) ON (\w+) ", statement)
        if not match:
            continue
        name, table = match.groups()
        query = next(line for line in statement.splitlines() if line.startswith("CREATE INDEX"))
        if not query.endswith(")"):
            query = statement[statement.index("CREATE INDEX"):].replace("\n", " ")
        print(f"""DECLARE
  n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM all_indexes WHERE owner='HEALTH' AND index_name='{name.upper()}' AND table_name='{table.upper()}';
  IF n=0 THEN EXECUTE IMMEDIATE '{query}'; END IF;
END;
/""")

    for name in ("04_procedure.sql", "03_trigger.sql"):
        print((SQL / name).read_text())
    print("ALTER TABLE autorizzazione ENABLE ALL TRIGGERS;")
    print("ALTER TABLE erogazione ENABLE ALL TRIGGERS;")
    views = [part for part in statements("05_query.sql") if part.startswith("CREATE OR REPLACE VIEW")]
    emit(views)
    print((SQL / "06_viste_percorso.sql").read_text())
    emit(part for part in statements("extra/09_publication.sql")
         if part.startswith("CREATE OR REPLACE VIEW hp_effective_authorization AS"))
    for statement in views:
        if re.match(r"CREATE OR REPLACE VIEW (v_piani|v_erogazioni|v_fatti_spesa) AS", statement):
            statement = re.sub(r"\bautorizzazione\b", "hp_effective_authorization", statement)
            statement = re.sub(r"\b(v_piani|v_erogazioni|v_fatti_spesa)\b", r"hp_\1", statement)
            emit([statement])
    print((SQL / "extra/10_publication_package.sql").read_text())
    print("""GRANT SELECT ON health.farmacia TO health_read;
BEGIN
  DBMS_UTILITY.COMPILE_SCHEMA('HEALTH', compile_all => FALSE);
  DBMS_UTILITY.COMPILE_SCHEMA('HEALTH_DW', compile_all => FALSE);
END;
/
DECLARE
  n NUMBER;
BEGIN
  FOR item IN (
    SELECT owner,object_name FROM dba_objects
    WHERE owner IN ('HEALTH_READ','HEALTH_PORTAL','HEALTH_ANALYST') AND object_type='SYNONYM' AND status='INVALID'
  ) LOOP
    EXECUTE IMMEDIATE 'ALTER SYNONYM '||DBMS_ASSERT.ENQUOTE_NAME(item.owner)||'.'||DBMS_ASSERT.ENQUOTE_NAME(item.object_name)||' COMPILE';
  END LOOP;
  SELECT COUNT(*) INTO n FROM dba_objects
  WHERE owner IN ('HEALTH','HEALTH_DW','HEALTH_READ','HEALTH_PORTAL','HEALTH_ANALYST') AND status='INVALID';
  IF n<>0 THEN RAISE_APPLICATION_ERROR(-20911, 'Oggetti Oracle non validi: '||n); END IF;
END;
/
BEGIN
  health_dw.aggiorna;
END;
/
EXIT""")

if __name__ == "__main__":
    main()
