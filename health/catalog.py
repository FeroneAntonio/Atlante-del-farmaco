"""Catalogo ufficiale separato dal dataset regolatorio e clinico della traccia."""
from typing import Annotated
from fastapi import APIRouter,Depends,Query,HTTPException
from health.config import Settings
from health.db import Database

router=APIRouter(prefix='/api/catalog',tags=['Censimento ufficiale Campania'])
database=Database(Settings.from_env())


@router.get('/centers')
def centers(q: Annotated[str,Query(max_length=100)]='',province: Annotated[str|None,Query(max_length=10)]=None,
            offset: Annotated[int,Query(ge=0)]=0,limit: Annotated[int,Query(ge=1,le=100)]=30):
    sources=database.query('SELECT * FROM hc_source ORDER BY reference_date DESC,acquired_at DESC FETCH FIRST 1 ROW ONLY')
    if not sources:
        raise HTTPException(503,'Catalogo ufficiale non ancora caricato')
    source=sources[0]
    term=' '.join(q.casefold().split()).replace('!','!!').replace('%','!%').replace('_','!_')
    binds=dict(sha=source['sha256'],term='%'+term+'%',province=province.upper() if province else None)
    where="""source_sha=:sha AND (:province IS NULL OR province=:province)
        AND (LOWER(site_name) LIKE :term ESCAPE '!' OR LOWER(organization_name) LIKE :term ESCAPE '!'
             OR LOWER(municipality) LIKE :term ESCAPE '!')"""
    total=database.query('SELECT COUNT(*) total FROM hc_site WHERE '+where,binds)[0]['total']
    items=database.query('''SELECT site_key,structure_code,subcode,organization_name,site_name,type_label,legal_nature,
        asl_name,address,postal_code,municipality,province,phone,source_row_number FROM hc_site WHERE '''+where+
        ' ORDER BY site_name,site_key OFFSET :row_offset ROWS FETCH NEXT :row_limit ROWS ONLY',
        {**binds,'row_offset':offset,'row_limit':limit})
    return {'items':items,'total':total,'offset':offset,'limit':limit,'source':source,
            'coverage':'Strutture di ricovero Campania presenti nella versione ministeriale. Non comprende tutte le strutture ambulatoriali o i servizi sanitari; nessun collegamento automatico alle autorizzazioni farmaceutiche della traccia.'}
