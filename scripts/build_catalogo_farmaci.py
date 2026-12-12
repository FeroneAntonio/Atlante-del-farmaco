#!/usr/bin/env python3
"""Genera il perimetro pubblico dall'anagrafica AIFA e dal Registro Campania."""
import argparse
from collections import Counter
import csv
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re


REGIMES = {
    'Medicinali non soggetti a prescrizione medica, da banco.': 'OTC',
    'Medicinali soggetti a prescrizione medica limitativa, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti': 'RRL',
    'Medicinali soggetti a prescrizione medica limitativa, da rinnovare volta per volta, vendibili al pubblico su prescrizione di centri ospedalieri o di specialisti': 'RNRL',
    'Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente in ambiente ospedaliero o in una struttura ad esso assimilabile': 'OSP',
    'Medicinali soggetti a prescrizione medica limitativa, utilizzabili esclusivamente dallo specialista': 'USPL',
}
REGISTRY_URL = 'https://www.aifa.gov.it/strutture-sanitarie-abilitate-dagli-approvatori-regionali2'
PACKAGES_URL = 'https://drive.aifa.gov.it/farmaci/confezioni_fornitura.csv'
REGISTRY_ALIASES = {'VYXEOS': 'VYXEOS LIPOSOMAL'}


def normalized(value):
    return ' '.join(value.upper().split())


def registry_names(label, brands):
    # Lega il registro al nome commerciale, mai al principio attivo o a un AIC.
    # Per indicazioni e combinazioni si conserva comunque l'intera voce AIFA.
    names = set()
    label = REGISTRY_ALIASES.get(normalized(label), label)
    for part in re.split(r'\s+-\s+|_', label):
        candidate = normalized(part)
        match = re.match(r'^([^ (/+-]+)', candidate)
        if candidate in brands:
            names.add(candidate)
        elif match and match[1] in brands:
            names.add(match[1])
    return sorted(names) or [None]


def generate(packages, registry, edition):
    drugs = {}
    with packages.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream, delimiter=';'):
            aic = row['CODICE_AIC']
            regime = REGIMES.get(row['FORNITURA'].strip())
            if regime and row['STATO_AMMINISTRATIVO'] == 'Autorizzata' and re.fullmatch(r'[0-9]{9}', aic):
                item = dict(aic=aic, nome=row['DENOMINAZIONE'], principio=row['PA_ASSOCIATI'] or '',
                            confezione=row['DESCRIZIONE'], regime=regime)
                if drugs.setdefault(aic, item) != item:
                    raise ValueError(f'Classificazione AIFA discordante per {aic}')
    if set(REGIMES.values()) != {drug['regime'] for drug in drugs.values()}:
        raise ValueError('Anagrafica AIFA incompleta o regimi modificati')

    brands = {normalized(row['nome']) for row in drugs.values() if row['regime'] != 'OTC'}
    centers = set()
    with registry.open(encoding='cp1252', newline='') as stream:
        for row in csv.DictReader(stream, delimiter=';'):
            if row['Regione'].strip().upper() != 'CAMPANIA':
                continue
            label = row['Medicinale'].strip()
            for name in registry_names(label, brands):
                centers.add((row['Struttura sanitaria abilitata'].strip(), label,
                             row['Descrizione sintetica patologia'].strip(),
                             row['Indicazione terapeutica rimborsata'].strip(), name or ''))
    if not centers:
        raise ValueError('Registro privo di strutture per la Campania')
    return {
        'fonte_confezioni': PACKAGES_URL,
        'fonte_centri': REGISTRY_URL,
        'edizione_centri': edition.isoformat(),
        'sha256_confezioni': sha256(packages.read_bytes()).hexdigest(),
        'sha256_centri': sha256(registry.read_bytes()).hexdigest(),
        'confezioni': [drugs[aic] for aic in sorted(drugs)],
        'abilitazioni': [dict(zip(('struttura', 'registro', 'patologia', 'indicazione', 'nome_aifa'), row))
                         for row in sorted(centers)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('confezioni', type=Path)
    parser.add_argument('registro', type=Path)
    parser.add_argument('edizione', type=date.fromisoformat)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    snapshot = generate(args.confezioni, args.registro, args.edizione)
    raw = json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    args.destination.write_bytes(gzip.compress(raw, mtime=0))
    print(Counter(row['regime'] for row in snapshot['confezioni']))
    print(f"{len(snapshot['abilitazioni'])} abilitazioni e collegamenti AIFA")


if __name__ == '__main__':
    main()
