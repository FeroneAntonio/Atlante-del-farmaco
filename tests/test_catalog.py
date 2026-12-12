"""Riconciliazione del catalogo ufficiale e difesa dei filtri API."""
import hashlib
import json
from pathlib import Path

from health import catalog

ROOT=Path(__file__).resolve().parents[1]


def test_official_source_hash_and_region_keys_reconcile():
    root=ROOT/'data/catalog'
    data=json.loads((root/'campania-official.json').read_text())
    source=data['source'];sites=data['sites']
    assert hashlib.sha256((root/'strutture-ricovero-2026-10-01.xlsx').read_bytes()).hexdigest()==source['sha256']
    assert len(sites)==source['region_rows']==len({site['site_key'] for site in sites})
    assert len({site['structure_code'] for site in sites})==source['distinct_structures']
    assert all(site['province'] in {'AV','BN','CE','NA','SA'} for site in sites)
    assert all(str(json.loads(site['raw_payload'])['Codice Regione']).strip()=='150' for site in sites)


def test_catalog_search_binds_wildcards(monkeypatch):
    calls=[]
    def query(sql,binds=None):
        calls.append((sql,binds))
        if 'FROM hc_source' in sql:return [{'sha256':'x','region_rows':130,'distinct_structures':108}]
        if 'COUNT(*) total' in sql:return [{'total':0}]
        return []
    monkeypatch.setattr(catalog.database,'query',query)
    result=catalog.centers(q="a_%!' OR 1=1",province='na',offset=0,limit=30)
    assert result['items']==[]
    assert calls[1][1]['term']=="%a!_!%!!' or 1=1%"
    assert calls[1][1]['province']=='NA'
    assert "' OR 1=1" not in calls[1][0]
