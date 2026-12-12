from datetime import date, datetime

from fastapi.testclient import TestClient
import pytest

from health import medicine_path
from health.main import app, get_database


def test_catalog_search_binds_text_and_respects_page_size():
    class Reader:
        def query(self, sql, binds):
            assert sql == medicine_path.SEARCH
            assert binds == {"term": "%a!%!_!!%", "offset": 25, "count": 26}
            return [{"codice": str(index)} for index in range(26)]

    page = medicine_path.search(Reader(), " A%_! ", 25)
    assert len(page["indicazioni"]) == 25
    assert page["altre"] is True


def test_detail_preserves_unmatched_centers_and_deduplicates_known_ones():
    class Reader:
        def query(self, sql, binds):
            if sql == medicine_path.INDICATION:
                return [{"codice": "IND0019", "principio_id": 9,
                         "reference_date": datetime(2026, 9, 30)}]
            if sql == medicine_path.REGION:
                assert binds == {"principle": 9, "code": "IND0019", "on_date": date(2026, 9, 30)}
                return [{"struttura_codice": code, "stato": state} for code, state in
                        [("A", "efficace"), ("A", "efficace"), ("B", "conclusa"), (None, "efficace")]]
            return []

    result = medicine_path.detail(Reader(), "ind0019", None)
    assert result["centri_efficaci"] == 1
    assert result["righe_efficaci_senza_codice"] == 1
    assert len(result["regione"]) == 4
    assert result["europa"] == []
    assert result["italia"] == []


def test_route_and_missing_indication(monkeypatch):
    class Reader:
        def query(self, sql, binds):
            assert sql == medicine_path.INDICATION
            assert binds == {"code": "IND-ASSENTE"}
            return []

    monkeypatch.setitem(app.dependency_overrides, get_database, Reader)
    with TestClient(app) as client:
        assert client.get("/percorsi.html").status_code == 200
        assert client.get("/api/percorsi/IND-ASSENTE").status_code == 404
        assert client.get("/api/percorsi/IND0019?al=%F0%9F%9A%A9").status_code == 422
        assert client.get("/api/percorsi?offset=5001").status_code == 422


def test_catalog_filters_preserve_counts_and_page_order(monkeypatch):
    class Reader:
        def query(self, sql, binds):
            assert sql == medicine_path.CATALOG
            assert binds == {"term": "%oncologia%"}
            return [{"codice": str(index), "patologia": 1, "farmaco": index % 2}
                    for index in range(25)]

    monkeypatch.setitem(app.dependency_overrides, get_database, Reader)
    with TestClient(app) as client:
        result = client.post("/api/percorsi/cerca", json={"q": "Oncologia", "gruppo": "principi", "offset": 10})
        assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
        assert result.json() == {"indicazioni": [
            {"codice": "21", "patologia": 1, "farmaco": 1},
            {"codice": "23", "patologia": 1, "farmaco": 1},
        ], "totale": 12, "conteggi": {"tutto": 25, "patologie": 25, "principi": 12}}
        assert client.post("/api/percorsi/cerca", json={"q": "abc", "gruppo": "altro"}).status_code == 422


reference = date(2026, 9, 30)
earlier = date(2024, 2, 22)
effective = date(2024, 2, 23)
after_reference = date(2026, 12, 10)

def row(code="S1"):
    return {"stato": "efficace", "struttura_codice": code, "pdf": 1,
            "protocollo": "ATTO", "data_atto": datetime(2024, 2, 23)}

def with_changes(**changes):
    return {**row(), **changes}

doc, none, partial, unknown = "documentato", "nessun_centro_documentato", "parziale", "non_verificabile"
future = with_changes(stato="successiva")
closed = with_changes(stato="conclusa")
cases = [
    ("decorrenza", effective, [row()], doc, None, 1),
    ("stesso giorno di riferimento", reference, [row()], doc, None, 1),
    ("data Oracle senza orario", effective, [with_changes(data_atto=effective)], doc, None, 1),
    ("più atti per lo stesso centro", effective, [row(), with_changes(protocollo="ATTO2")], doc, None, 1),
    ("due centri", effective, [row(), row("S2")], doc, None, 2),
    ("tre centri", effective, [row(), row("S2"), row("S3")], doc, None, 3),
    ("prima della decorrenza", earlier, [future], none, "atti_successivi", 0),
    ("due atti entrambi successivi", earlier, [future, {**future, "struttura_codice": "S2"}], none, "atti_successivi", 0),
    ("atto irrilevante concluso in aggiunta", effective, [row(), closed], doc, None, 1),
    ("atto successivo in aggiunta", effective, [row(), future], doc, None, 1),
    ("più fonti stesso atto", effective, [row(), row(), row("S2")], doc, None, 2),
    ("episodio storico concluso", reference, [closed], none, "nessuna_autorizzazione_efficace", 0),
    ("possibile cambio parziale: un centro concluso", effective, [row(), {**closed, "struttura_codice": "S2"}], doc, None, 1),
    ("possibile ritiro totale: tutti conclusi", reference, [closed, {**closed, "struttura_codice": "S2"}], none, "nessuna_autorizzazione_efficace", 0),
    ("chiusura e nuovo atto da data futura", reference, [closed, future], none, "nessuna_autorizzazione_efficace", 0),
    ("sostituzione ancora con fonte mancante", effective, [row(), {**row("S2"), "pdf": 0}], partial, "riscontri_incompleti", 1),
    ("decorrenza incoerente con data atto", earlier, [row()], partial, "riscontri_incompleti", 0),
    ("atto efficace senza protocollo", effective, [with_changes(protocollo=None)], partial, "riscontri_incompleti", 0),
    ("copertura superata con centro", after_reference, [row()], unknown, "data_fuori_copertura", None),
    ("copertura superata senza atto", after_reference, [], unknown, "data_fuori_copertura", None),
    ("nessun atto entro copertura", effective, [], unknown, "atti_assenti", None),
    ("atto senza data", effective, [with_changes(data_atto=None)], unknown, "data_atto_assente", None),
    ("centro senza codice", effective, [row(None)], partial, "riscontri_incompleti", 0),
    ("atto senza PDF", effective, [with_changes(pdf=0)], partial, "riscontri_incompleti", 0),
]

@pytest.mark.parametrize("label,snapshot,rows,status,reason,centers", cases, ids=[case[0] for case in cases])
def test_regional_evidence(label, snapshot, rows, status, reason, centers):
    result = medicine_path.regional_evidence(rows, snapshot, reference)
    assert result == {"stato": status, "motivo": reason, "centri": centers}, label


def test_detail_marks_snapshot_after_reference_as_historical():
    class DB:
        def query(self, query, binds):
            if query == medicine_path.INDICATION:
                return [{"codice": "IND0019", "principio_id": 1, "reference_date": datetime(2026, 9, 30)}]
            if query == medicine_path.REGION:
                assert binds["on_date"] == reference
                return [row()]
            return []

    outside = medicine_path.detail(DB(), "IND0019", after_reference)
    assert outside["al"] == after_reference and outside["valutata_al"] == reference
    assert outside["centri_efficaci"] == 1 and outside["centri_documentati"] is None
