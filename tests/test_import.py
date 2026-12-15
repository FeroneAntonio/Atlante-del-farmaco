from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from health.config import SQL_ROOT
from health.import_data import Dataset, FILES, parse_date, source_path

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def dataset():
    return Dataset(ROOT / "data/materiali/Datasets").build()


@pytest.mark.parametrize("value", ["2026-09-30", "30/09/2026", "30.09.2026", "30-09-2026"])
def test_date_formats(value):
    assert parse_date(value) == date(2026, 9, 30)


def test_invalid_date_fails_without_inventing_a_value():
    with pytest.raises(ValueError):
        parse_date("31/02/2026")
    assert parse_date("") is None


def test_embedded_newlines_and_all_sources_are_preserved(dataset):
    assert len(dataset.rows) == len(FILES) == 17
    assert len(dataset.tables["source_row"]) == 63906
    assert len(dataset.rows["TESTO_ATTO"]) == 286
    assert sum("\n" in row["testo"] for row in dataset.rows["TESTO_ATTO"]) > 0


def test_exact_duplicates_are_removed_and_orphans_preserved(dataset):
    assert len(dataset.tables["erogazione"]) == 15937
    assert sum(row["prescrizione_codice"] is None for row in dataset.tables["erogazione"]) == 8
    counts = Counter(issue["code"] for issue in dataset.issues)
    assert counts["DUPLICATO_ESATTO"] == 6
    assert counts["PIANO_SENZA_AUTORIZZAZIONE"] == 20
    assert counts["EROGAZIONE_DOPO_SCADENZA"] == 9


def test_authorizations_are_deduplicated_and_require_a_structure(dataset):
    counts = Counter(issue["code"] for issue in dataset.issues)
    assert len(dataset.tables["autorizzazione"]) == 1410
    assert counts["AUTORIZZAZIONE_RIPETUTA"] == 160
    assert counts["ABILITAZIONE_RIPETUTA"] == 5
    assert counts["STRUTTURA_MANCANTE"] == 25 + 61
    assert counts["PRINCIPIO_INCOERENTE"] == 0
    assert counts["PAZIENTE_INCOERENTE"] == 0
    assert all(row["struttura_codice"] for row in dataset.tables["autorizzazione"])
    assert all(row["struttura_codice"] for row in dataset.tables["abilitazione_registro"])


def test_pharmacies_are_entities_linked_to_dispensing(dataset):
    pharmacies = {row["codice"]: row for row in dataset.tables["farmacia"]}
    assert len(pharmacies) == 59
    assert Counter(row["tipo"] for row in pharmacies.values()) == {"OSPEDALIERA": 42, "CONVENZIONATA": 17}
    for row in pharmacies.values():
        # ospedaliera: struttura sì, ASL no (è quella della struttura); convenzionata: il contrario
        assert bool(row["struttura_codice"]) == (row["tipo"] == "OSPEDALIERA") != bool(row["asl"])
    for row in dataset.tables["erogazione"]:
        # il canale si ricava dal tipo della farmacia
        expected = "CONVENZIONATA" if row["canale"] == "Distribuzione per conto" else "OSPEDALIERA"
        assert pharmacies[row["farmacia_codice"]]["tipo"] == expected


def test_notes_and_flags(dataset):
    with_note = [row for row in dataset.tables["visita"] if row["nota_testo"]]
    assert len(with_note) == 7498
    assert {row["con_registro"] for row in dataset.tables["determina_farmaco"]} <= {0, 1}
    assert sum(row["con_registro"] for row in dataset.tables["determina_farmaco"]) == 67


def test_atc_belongs_to_the_principle(dataset):
    principles = {row["id"]: row for row in dataset.tables["principio_attivo"]}
    assert "atc" not in dataset.tables["confezione"][0]
    assert sum(1 for row in principles.values() if row["atc"]) == 149
    assert not [row for row in dataset.tables["data_issue"] if row["code"] == "ATC_INCOERENTE"]


def test_gazzetta_is_an_entity_shared_by_determinas(dataset):
    issues = dataset.tables["pubblicazione_gu"]
    keys = [(row["serie"], row["numero"], row["data_pubblicazione"]) for row in issues]
    assert len(keys) == len(set(keys)) == 72
    ids = {row["id"] for row in issues}
    linked = [row["gu_id"] for row in dataset.tables["determina"] if row["gu_id"] is not None]
    assert set(linked) == ids
    # Un numero di GU pubblica più determine: è un'entità, non un attributo della determina.
    assert max(linked.count(i) for i in ids) > 1
    by_id = {row["id"]: row for row in issues}
    for row in dataset.tables["determina"]:
        if row["gu_id"] is not None:
            assert by_id[row["gu_id"]]["data_pubblicazione"] >= row["data_determina"]


def test_determina_number_is_disambiguated_by_medicine(dataset):
    acts = {row["protocollo"]: row for row in dataset.tables["atto"]}
    determinas = {row["id"]: row for row in dataset.tables["determina"]}
    abecma = determinas[acts["PG/2024/0108758"]["determina_id"]]
    opzelura = determinas[acts["PG/2024/0354563"]["determina_id"]]
    assert abecma["numero"] == opzelura["numero"] == "35/2024"
    assert abecma["data_determina"] == date(2024, 1, 29)
    assert opzelura["data_determina"] == date(2024, 5, 17)
    assert abecma["id"] != opzelura["id"]


def test_documents_exist_and_external_references_are_marked(dataset):
    for row in dataset.tables["atto"]:
        if row["file_origine"]:
            assert (ROOT / "data/materiali" / row["file_origine"]).is_file()
    # un atto esterno è solo citato: non ha file di origine
    assert sum(1 for row in dataset.tables["atto"] if not row["file_origine"]) == 3
    with pytest.raises(ValueError):
        source_path("note_regionali/../../secret")


def test_all_primary_foreign_keys_and_field_lengths(dataset):
    """Controlla la trasformazione sulle dichiarazioni DDL effettive."""
    import re
    ddl = (SQL_ROOT / "01_ddl.sql").read_text()
    primary = {}
    tables = re.findall(r"CREATE TABLE (\w+) \((.*?)\n\)\n/", ddl, re.S)
    for name, body in tables:
        lines = body.splitlines()
        compound = re.search(r"^    PRIMARY KEY \(([^)]+)\)", body, re.M)
        if compound:
            keys = [key.strip() for key in compound[1].split(",")]
        else:
            keys = [re.match(r"\s*(\w+)", line)[1] for line in lines if "PRIMARY KEY" in line]
        if keys and all(all(key in row for key in keys) for row in dataset.tables[name]):
            values = [tuple(row.get(key) for key in keys) for row in dataset.tables[name]]
            assert len(values) == len(set(values)), name
            primary[name] = (keys, set(values))
        for col, size in re.findall(r"^    (\w+) VARCHAR2\((\d+)\)", body, re.M):
            assert all(len(str(row.get(col) or "").encode()) <= int(size)
                       for row in dataset.tables[name]), (name, col)
    for name, body in tables:
        for col, target in re.findall(r"^    (\w+) [^\n,]+? REFERENCES (\w+)", body, re.M):
            assert len(primary[target][0]) == 1
            assert all(row.get(col) is None or (row[col],) in primary[target][1]
                       for row in dataset.tables[name]), (name, col, target)
