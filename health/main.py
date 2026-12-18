import asyncio
import logging
import threading
from starlette.concurrency import run_in_threadpool
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import oracledb
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from health import medicine_path, queries
from health.pharmacies import router as pharmacies_router, use_oracle as pharmacy_uses_oracle
from health.config import ROOT, Settings, warehouse_enabled
from health.db import Database
from health.assistant import router as assistant_router, database as assistant_database
from health.portal.router import router as portal_router, current_account
from health.portal.access import AnalyticsScope, scoped_structure
from health.portal.reviews import router as reviews_router
from health.portal.sources import router as sources_router
from health.portal.evidence import router as evidence_router
from health.portal.publications import router as publication_router, public_db as publication_database
from health.portal.mfa_router import router as mfa_router
from health.portal.recovery import router as recovery_router
from health.portal.store import portal_db
from health.voice import router as voice_router
from health.phone import router as phone_router
from health.catalog import router as catalog_router, database as catalog_database
from health.analyst import router as analyst_router, database as analyst_database
from health.pharmacy_store import database as pharmacy_database
from health.pharmacy_worker import run as run_pharmacy_worker

logger = logging.getLogger(__name__)
database = Database(Settings.from_env())


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop = asyncio.Event()
    monitor = asyncio.create_task(run_pharmacy_worker(stop)) if pharmacy_uses_oracle() else None
    try:
        yield
    finally:
        stop.set()
        if monitor is not None:
            await monitor
        database.close()
        portal_db.close()
        assistant_database.close()
        catalog_database.close()
        analyst_database.close()
        pharmacy_database.close()
        publication_database.close()


app = FastAPI(
    title="Atlante del farmaco · Campania",
    description="Dashboard del percorso regolatorio e clinico. Dati clinici sintetici.",
    version="0.2.0", lifespan=lifespan,
    docs_url=None, redoc_url=None,
)
app.include_router(portal_router)
app.include_router(mfa_router)
app.include_router(recovery_router)
app.include_router(reviews_router)
app.include_router(sources_router)
app.include_router(evidence_router)
app.include_router(publication_router)
app.include_router(assistant_router)
app.include_router(voice_router)
app.include_router(phone_router)
app.include_router(catalog_router)
app.include_router(pharmacies_router)
app.include_router(analyst_router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

PUBLIC_API_PATHS = frozenset({
    "/api/health", "/api/catalog/centers", "/api/centers",
    "/api/percorsi", "/api/percorsi/cerca", "/api/percorsi/{code}",
    "/api/farmacie/sedi", "/api/farmacie/prodotti", "/api/farmacie/fonti",
})


def public_openapi():
    if app.openapi_schema is None:
        routes = [
            route for route in (*app.routes, *catalog_router.routes, *pharmacies_router.routes)
            if isinstance(route, APIRoute) and route.path in PUBLIC_API_PATHS
        ]
        app.openapi_schema = get_openapi(title=app.title, version=app.version, routes=routes)
    return app.openapi_schema


app.openapi = public_openapi


@app.exception_handler(RequestValidationError)
def invalid_request(_request: Request, _error: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": "Dati della richiesta non validi. Controlla i campi e riprova."},
        headers={"Cache-Control": "no-store"},
    )


def get_database() -> Database:
    return database


DB = Annotated[Database, Depends(get_database)]


class Filters(BaseModel):
    dal: date = date(2024, 1, 1)
    al: date = date(2026, 9, 30)
    area: str | None = Field(default=None, max_length=200)
    struttura: str | None = Field(default=None, max_length=100)
    asl: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def valid_interval(self):
        if self.dal > self.al:
            raise ValueError("La data iniziale deve precedere la data finale")
        return self

    def binds(self, scope=None):
        return {**self.model_dump(), "struttura": scoped_structure(scope, self.struttura)}


FILTERS = Annotated[Filters, Query()]


@app.middleware("http")
async def security_headers(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        limit = 7_100_000 if request.url.path == "/api/portal/documents" else (4_100_000 if request.url.path == "/api/voice/transcribe" else 64_000)
        content_length = request.headers.get("content-length", "0")
        if not content_length.isdigit() or int(content_length) > limit:
            return JSONResponse(status_code=413, content={"detail": "Richiesta troppo grande"},headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
        chunks = []
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:
                return JSONResponse(status_code=413, content={"detail": "Richiesta troppo grande"},headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
            chunks.append(chunk)
        request._body = b"".join(chunks)
    response = await call_next(request)
    if request.url.path.startswith(("/api/portal", "/api/voice", "/api/phone", "/api/assistant", "/api/analyst", "/api/analisi", "/api/farmacie/disponibilita/")) or request.url.path in {
        "/api/filtri", "/api/indicatori", "/api/pazienti-spesa", "/api/spesa", "/api/andamento",
        "/api/conformita", "/api/recepimenti", "/api/registri", "/api/qualita", "/api/erogazioni-struttura",
    }:
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
    )
    return response


large_body_capacity = threading.BoundedSemaphore(3)


@app.middleware('http')
async def authenticated_large_uploads(request: Request, call_next):
    if request.method != 'POST' or request.url.path not in ('/api/portal/documents','/api/voice/transcribe'):
        return await call_next(request)
    if not large_body_capacity.acquire(blocking=False):
        return JSONResponse(status_code=429,content={'detail':'Caricamenti in corso. Riprova tra poco.'},headers={'Retry-After':'5','Cache-Control':'no-store'})
    try:
        # Verifica cookie, Origin e CSRF prima di bufferizzare audio o documenti.
        await run_in_threadpool(current_account, request)
        return await call_next(request)
    except HTTPException as error:
        return JSONResponse(status_code=error.status_code,content={'detail':error.detail},headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    except (oracledb.Error, RuntimeError):
        return JSONResponse(status_code=503,content={'detail':'Area riservata momentaneamente non disponibile.'},headers={'Cache-Control':'no-store'})
    finally:
        large_body_capacity.release()


@app.exception_handler(oracledb.Error)
@app.exception_handler(RuntimeError)
def database_error(request: Request, error: Exception):
    logger.error("Oracle non disponibile su %s (%s)", request.url.path, type(error).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Oracle non disponibile o schema non pronto. Controllare configurazione e /api/ready."},
    )


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "health-fastapi", "database_check": "/api/ready"}


@app.get("/api/ready")
def ready(db: DB):
    info = db.query("SELECT sha256, loaded_at, reference_date FROM dataset_info WHERE id = 1")
    invalid = db.query("SELECT object_name, object_type FROM user_objects WHERE status = 'INVALID'")
    for view in ("v_piani", "v_erogazioni", "v_recepimenti", "v_fatti_spesa", "hp_v_piani", "hp_v_erogazioni", "hp_v_fatti_spesa",
                 "hp_effective_authorization", "v_percorso_medicinali", "v_percorso_ue", "v_percorso_aifa"):
        db.query(f"SELECT COUNT(*) totale FROM {view} WHERE 1 = 0")
    if not info or invalid:
        raise HTTPException(503, "Caricamento o compilazione incompleti")
    publication = db.query("SELECT synonym_name FROM user_synonyms WHERE synonym_name = 'HP_PUBLICATION_CLOCK'")
    revision = None
    if publication:
        db.query("SELECT COUNT(*) totale FROM hp_publication_public WHERE 1 = 0")
        revision = db.query("SELECT revision FROM hp_publication_clock WHERE id = 1")[0]["revision"]
    result = {"status": "ready", "dataset": info[0], "regulatory_revision": revision}
    if warehouse_enabled():
        db.query("SELECT 1 FROM health_dw.v_erogazioni WHERE 1 = 0")
        db.query("SELECT 1 FROM health_dw.v_piani WHERE 1 = 0")
        result["warehouse"] = warehouse_status(db)
    return result


def warehouse_status(db: Database):
    rows = db.query("""SELECT TO_CHAR(SYS_EXTRACT_UTC(aggiornato_il),
        'YYYY-MM-DD"T"HH24:MI:SS"Z"') aggiornato_il
        FROM health_dw.stato_caricamento WHERE id = 1""")
    if not rows or rows[0]["aggiornato_il"] is None:
        raise HTTPException(503, "Data warehouse in attesa del primo caricamento")
    return rows[0]


@app.get("/api/filtri")
def dimensions(db: DB, scope: AnalyticsScope):
    result = {
        "aree": db.query("SELECT DISTINCT area FROM indicazione ORDER BY area"),
        "strutture": db.query("SELECT codice, denominazione FROM struttura WHERE (:code IS NULL OR codice=:code) ORDER BY denominazione", {"code": scope}),
        "struttura_autorizzata": scope,
        "asl": db.query("SELECT DISTINCT asl FROM paziente ORDER BY asl"),
    }
    if warehouse_enabled():
        result["warehouse"] = warehouse_status(db)
    return result


@app.get("/api/indicatori")
def indicators(filters: FILTERS, db: DB, scope: AnalyticsScope):
    rows = db.query(queries.overview(warehouse_enabled()), filters.binds(scope))
    return rows[0]


@app.get("/api/pazienti-spesa")
def patients_spending(filters: FILTERS, db: DB, scope: AnalyticsScope, gruppo: Literal["asl", "struttura"] = "asl"):
    return db.query(queries.patients_spending(gruppo), filters.binds(scope))


@app.get("/api/spesa")
def spending(filters: FILTERS, db: DB, scope: AnalyticsScope):
    return db.query(queries.spending(warehouse_enabled()), filters.binds(scope))


@app.get("/api/andamento")
def timeline(filters: FILTERS, db: DB, scope: AnalyticsScope):
    return db.query(queries.timeline(warehouse_enabled()), filters.binds(scope))


@app.get("/api/conformita")
def compliance(filters: FILTERS, db: DB, scope: AnalyticsScope, gruppo: Literal["asl", "struttura"] = "struttura"):
    return db.query(queries.compliance(gruppo, warehouse_enabled()), filters.binds(scope))


@app.get("/api/recepimenti")
def receipts(db: DB, scope: AnalyticsScope, dal: date = date(2024, 1, 1), al: date = date(2026, 9, 30),
             area: Annotated[str | None, Query(max_length=200)] = None):
    if dal > al:
        raise HTTPException(422, "Intervallo di date non valido")
    return db.query(queries.RECEIPTS, dict(dal=dal, al=al, area=area, struttura=scope))


@app.get("/api/registri")
def registries(db: DB, scope: AnalyticsScope, al: date = date(2026, 9, 30),
               struttura: Annotated[str | None, Query(max_length=100)] = None):
    return db.query(queries.REGISTRIES, dict(al=al, struttura=scoped_structure(scope, struttura)))


@app.get("/api/autorizzazioni")
def authorizations(
    db: DB, al: date = date(2026, 9, 30),
    struttura: Annotated[str | None, Query(max_length=100)] = None,
    principio: Annotated[str | None, Query(max_length=500)] = None,
    indicazione: Annotated[str | None, Query(max_length=100)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    pattern = None
    if principio:
        term = " ".join(principio.casefold().split())
        term = term.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        pattern = f"%{term}%"
    return db.query(queries.AUTHORIZATIONS, dict(
        al=al, struttura=struttura, principio=pattern, indicazione=indicazione,
        offset=offset, limit=limit,
    ))


@app.get("/farmacie", include_in_schema=False)
@app.get("/farmacie.html", include_in_schema=False)
def pharmacy_page():
    return FileResponse(Path(__file__).parent / "static" / "farmacie.html")


@app.get("/ricerca", include_in_schema=False)
@app.get("/ricerca.html", include_in_schema=False)
def research_page():
    return FileResponse(Path(__file__).parent / "static" / "ricerca.html")


@app.get("/percorsi", include_in_schema=False)
@app.get("/percorsi.html", include_in_schema=False)
def medicine_paths():
    return FileResponse(Path(__file__).parent / "static" / "percorsi.html")


@app.get("/api/percorsi")
def list_medicine_paths(
    db: DB, q: Annotated[str, Query(max_length=180)] = "",
    offset: Annotated[int, Query(ge=0, le=5000)] = 0,
):
    return medicine_path.search(db, q, offset)


class CatalogSearch(BaseModel):
    q: str = Field(max_length=180)
    gruppo: Literal["tutto", "patologie", "principi"] = "tutto"
    offset: int = Field(default=0, ge=0, le=5000)


@app.post("/api/percorsi/cerca")
def search_medicine_catalog(search: CatalogSearch, db: DB):
    return JSONResponse(medicine_path.catalog(db, search.q, search.gruppo, search.offset),
                        headers={"Cache-Control": "no-store"})


@app.get("/api/percorsi/{code}")
def medicine_path_detail(code: str, db: DB, al: date | None = None):
    result = medicine_path.detail(db, code, al)
    if result is None:
        raise HTTPException(404, "Indicazione assente dal dataset")
    return result


@app.get("/api/qualita")
def quality(db: DB, scope: AnalyticsScope):
    if scope:
        return {"fonti": [], "anomalie": [], "recepimenti_negativi": [], "autorizzazioni_senza_codice": None}
    return {
        "fonti": db.query("SELECT file_name, COUNT(*) righe FROM source_row GROUP BY file_name ORDER BY file_name"),
        "anomalie": db.query("SELECT code, COUNT(*) righe FROM data_issue GROUP BY code ORDER BY righe DESC"),
        "recepimenti_negativi": db.query("SELECT * FROM v_recepimenti WHERE giorni < 0"),
        # La struttura ora è obbligatoria: le righe senza codice restano tra le anomalie.
        "autorizzazioni_senza_codice": db.query(
            "SELECT COUNT(*) totale FROM data_issue "
            "WHERE file_name = 'CENTRO_AUTORIZZATO.csv' AND code = 'STRUTTURA_MANCANTE'"
        )[0]["totale"],
    }


@app.get("/api/progetto/dato")
def project_example(db: DB):
    sql = """SELECT COUNT(DISTINCT struttura_codice) centri
FROM hp_effective_authorization
WHERE indicazione_codice = :indicazione AND data_inizio <= :al
  AND (data_fine IS NULL OR data_fine >= :al)"""
    params = {"indicazione": "IND0019", "al": date(2026, 9, 30)}
    return {**db.query(sql, params)[0], "sql": sql, "parametri": params}


@app.get("/api/analisi/accesso")
def analytics_access(scope: AnalyticsScope):
    return JSONResponse({"struttura": scope}, headers={"Cache-Control": "no-store"})


@app.get("/analisi", include_in_schema=False)
@app.get("/analisi.html", include_in_schema=False)
def analytics_page():
    return FileResponse(Path(__file__).parent / "static" / "analisi.html")


@app.get("/api/erogazioni-struttura")
def facility_dispensing(filters: FILTERS, db: DB, scope: AnalyticsScope):
    return db.query(queries.FACILITY_DISPENSING, filters.binds(scope))


@app.get("/api/atti/{atto_id}/documento")
def document(atto_id: int, db: DB):
    rows = db.query("SELECT file_origine FROM atto WHERE id = :id", {"id": atto_id})
    if not rows or not rows[0]["file_origine"]:
        raise HTTPException(404, "Documento non disponibile")
    root = (ROOT / "data" / "materiali").resolve()
    path = (root / rows[0]["file_origine"]).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".pdf" or not path.is_file():
        raise HTTPException(404, "PDF originale non trovato. Importare l'archivio completo.")
    return FileResponse(path, media_type="application/pdf", filename=path.name)


@app.get("/schema-er", include_in_schema=False)
@app.get("/schema-er.html", include_in_schema=False)
def entity_relationship_schema():
    return FileResponse(Path(__file__).parent / "static" / "schema-er.html")


@app.get("/workspace", include_in_schema=False)
@app.get("/workspace.html", include_in_schema=False)
def workspace():
    return FileResponse(Path(__file__).parent / "static" / "workspace.html")


@app.get("/api/centers")
def centers(db: DB, q: Annotated[str, Query(max_length=100)] = ""):
    term = " ".join(q.casefold().split()).replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return db.query("""SELECT codice,denominazione,azienda,tipo,comune,provincia FROM struttura
        WHERE LOWER(denominazione) LIKE :term ESCAPE '!' OR LOWER(comune) LIKE :term ESCAPE '!'
        ORDER BY denominazione FETCH FIRST 100 ROWS ONLY""", {"term": "%" + term + "%"})
