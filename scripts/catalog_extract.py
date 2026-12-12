"""Lettura del file ufficiale immutato. Output normalizzato e conteggi di riconciliazione."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from openpyxl import load_workbook

parser=argparse.ArgumentParser()
parser.add_argument('xlsx',type=Path)
parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'data/catalog')
args=parser.parse_args()
root=args.output;root.mkdir(parents=True,exist_ok=True)
source=args.xlsx
w=load_workbook(source,read_only=True,data_only=True)
rows=list(w['Strutture di ricovero'].values)
headers=rows[1]
sha=hashlib.sha256(source.read_bytes()).hexdigest()
# La tabella fonte contiene due righe 3.3 discordanti: non inventare un mapping univoco.
nature={}
for code,label,value in list(w['Natura giuridica'].values)[1:]:
    key=str(code).strip()
    if key in nature and nature[key]!=value:
        nature[key]=None
    else:
        nature[key]=value


def text(value):
    return str(value).strip() if value is not None and str(value).strip() else None

result=[]
for row_number,row in enumerate(rows[2:],3):
    if text(row[1])!='150':
        continue
    code,sub=text(row[6]),text(row[20])
    # Con subcodice scegliere i campi della sede; fallback al principale solo se assenti.
    site=lambda child,parent: text(row[child]) if sub and text(row[child]) else text(row[parent])
    result.append(dict(site_key=code+':'+(sub or 'main'),structure_code=code,subcode=sub,
        organization_name=text(row[7]),site_name=site(21,7),type_code=text(row[15]),type_label=text(row[16]),
        legal_nature=nature.get(text(row[15])),asl_name=text(row[4]),address=site(23,9),postal_code=site(24,10),
        municipality=site(25,11),province=site(26,12),phone=site(28,14),source_row_number=row_number,
        raw_payload=json.dumps(dict(zip(headers,row)),ensure_ascii=False,default=str)))
assert len(result)==len({r['site_key'] for r in result}), 'Chiavi duplicate da revisionare'
metadata=dict(sha256=sha,title=str(rows[0][0]),
    url='https://www.salute.gov.it/new/sites/default/files/2026-10/Strutture_di_ricovero_attive%20al%2001-10-2026.xlsx',
    reference_date='2026-10-01',region_rows=len(result),distinct_structures=len({r['structure_code'] for r in result}),
    license_note='Dataset pubblicato come Open data dal Ministero della Salute; indicare fonte e versione. Verificare condizioni specifiche prima del riuso commerciale.')
(root/'campania-official.json').write_text(json.dumps({'source':metadata,'sites':result},ensure_ascii=False,indent=2))
summary={**metadata,'national_rows':len(rows)-2,'type_counts':dict(Counter(r['type_label'] for r in result)),
         'unresolved_nature':sum(r['legal_nature'] is None for r in result)}
(root/'coverage.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False,indent=2))
