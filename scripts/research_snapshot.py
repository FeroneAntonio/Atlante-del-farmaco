#!/usr/bin/env python3
"""Rigenera la selezione didattica da ClinicalTrials.gov con studi e fasi documentate."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = 'https://clinicaltrials.gov/api/v2/studies'
MOLECULES = {
    'tominersen': ('Huntington', ('tominersen', 'RG6042', 'IONIS-HTTRx', 'RO7234292')),
    'teplizumab': ('Diabete di tipo 1', ('teplizumab', 'TZIELD', 'PRV-031')),
    'masitinib': ('Sclerosi laterale amiotrofica (SLA)', ('masitinib', 'AB1010')),
    'pridopidine': ('Sclerosi laterale amiotrofica (SLA) · Huntington', ('pridopidine', 'ACR16')),
    'cabozantinib': ('Oncologia', ('cabozantinib', 'Cabometyx', 'XL184')),
    'erenumab': ('Emicrania', ('erenumab', 'Aimovig')),
}
ACTIVE = {'RECRUITING', 'NOT_YET_RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION'}


def study_record(data, aliases):
    info = data['protocolSection']
    identifiers = info['identificationModule']
    code = identifiers['nctId']
    if not re.fullmatch(r'NCT\d{8}', code):
        return None
    design = info.get('designModule', {})
    if design.get('studyType') != 'INTERVENTIONAL':
        return None
    drugs = info.get('armsInterventionsModule', {}).get('interventions', [])
    if not any(drug.get('type') in ('DRUG','BIOLOGICAL') and any(
            re.search(r'(?<!\w)'+re.escape(alias)+r'(?!\w)', drug.get('name',''), re.I) for alias in aliases) for drug in drugs):
        return None
    status = info.get('statusModule', {})
    return {'id': code, 'fasi': design.get('phases', []),
            'condizioni': info.get('conditionsModule', {}).get('conditions', []),
            'stato': status.get('overallStatus'), 'inizio': status.get('startDateStruct'),
            'completamento': status.get('primaryCompletionDateStruct'),
            'aggiornato': status.get('lastUpdatePostDateStruct', {}).get('date'),
            'sedi': sorted({(loc.get('country',''),loc.get('city',''),loc.get('status',''))
                           for loc in info.get('contactsLocationsModule', {}).get('locations', []) if loc.get('country')})}


def main():
    entries = []
    for key, (topic, aliases) in MOLECULES.items():
        query = urlencode({'query.intr': key, 'pageSize': 45, 'sort': 'LastUpdatePostDate:desc', 'countTotal': 'true'})
        with urlopen(f'{REGISTRY}?{query}', timeout=25) as response:
            data = json.load(response)
        rows = [record for row in data['studies'] if (record := study_record(row, aliases))]
        if not rows:
            raise RuntimeError(f'Nessuno studio corrispondente per {key}')
        entries.append({'nome': key, 'area': topic, 'alias': aliases, 'totale_ricerca': data.get('totalCount'), 'studi': rows})
        print(key, len(rows), sum(row['stato'] in ACTIVE for row in rows), flush=True)
    target = ROOT / 'health/static/sviluppo-studi.json'
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps({'consultato_il': datetime.now(timezone.utc).isoformat(),
                                'fonte': 'https://clinicaltrials.gov/', 'molecole': entries},
                               ensure_ascii=False, separators=(',', ':')) + '\n')
    temp.replace(target)


if __name__ == '__main__':
    main()
