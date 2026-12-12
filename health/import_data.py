"""Trasformazione deterministica dei 17 CSV, indipendente dal driver Oracle."""

import csv
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

FILES = (
    "AUTORIZZAZIONE_UE", "DETERMINA_AIFA", "ATTO_REGIONALE", "TESTO_ATTO",
    "FARMACO", "INDICAZIONE", "STRUTTURA", "REGISTRO_AIFA", "CENTRO_AUTORIZZATO",
    "MEDICO", "ANAGRAFICA", "DIAGNOSI", "PIANO_TERAPEUTICO", "PRESCRIZIONE",
    "EROGAZIONE", "VISITA_FOLLOWUP", "NOTA_CLINICA",
)
REFERENCE_DATE = date(2026, 9, 30)


def parse_date(value: str) -> date | None:
    if not value.strip():
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Data non riconosciuta: {value!r}")


def canonical(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).strip().casefold().split())


def number(value: str) -> Decimal:
    return Decimal(value.replace(",", ".").strip())


def source_path(value: str) -> str:
    parts = Path(value).parts
    if not parts or parts[0] != "note_regionali" or ".." in parts:
        raise ValueError(f"Percorso PDF inatteso: {value!r}")
    return str(Path("Delibere Regionali", *parts[1:]))


class Dataset:
    def __init__(self, csv_dir: Path):
        self.rows = {}
        digest = hashlib.sha256()
        for name in FILES:
            path = csv_dir / f"{name}.csv"
            digest.update(name.encode())
            digest.update(path.read_bytes())
            with path.open(encoding="utf-8-sig", newline="") as source:
                self.rows[name] = list(csv.DictReader(source, delimiter=";"))
            if any(None in row or None in row.values() for row in self.rows[name]):
                raise ValueError(f"CSV malformato: {name}")
        self.sha256 = digest.hexdigest()
        self.tables = defaultdict(list)
        self.issues = []
        self._maps = defaultdict(dict)

    def add(self, table: str, **row):
        self.tables[table].append(row)
        return row

    def issue(self, file: str, row_number: int, code: str, detail: str):
        self.issues.append(dict(
            file_name=f"{file}.csv", row_number=row_number,
            code=code, detail=detail[:2000],
        ))

    def unique(self, table: str, key, **fields):
        mapping = self._maps[table]
        if key not in mapping:
            identifier = len(mapping) + 1
            mapping[key] = identifier
            self.add(table, id=identifier, **fields)
        return mapping[key]

    def principle(self, name: str) -> int:
        return self.unique("principio_attivo", canonical(name), nome=canonical(name), atc=None)

    @staticmethod
    def medicine(name: str) -> str:
        # Il medicinale è un attributo (della confezione, dell'autorizzazione UE,
        # dell'ambito AIFA), non più un'entità: si normalizza solo il testo.
        return canonical(name) or "(nome non disponibile)"

    def indication_principle(self, file: str, index: int, code: str, principle: str):
        """Il farmaco si ricava dall'indicazione: il CSV deve concordare."""
        expected = self.indication_principles.get(code)
        if expected is None:
            raise ValueError(f"{file}: indicazione sconosciuta {code!r}")
        if expected != self.principle(principle):
            self.issue(file, index, "PRINCIPIO_INCOERENTE",
                       f"{code}: principio del CSV diverso da quello dell'indicazione")

    def build(self):
        if self.tables:
            raise RuntimeError("Dataset già trasformato")
        for file, rows in self.rows.items():
            for index, row in enumerate(rows, 1):
                self.add(
                    "source_row", file_name=f"{file}.csv", row_number=index,
                    payload=json.dumps(row, ensure_ascii=False),
                )
        self._catalog()
        self._regulatory()
        self._pharmacies()
        self._clinical()
        self._quality()
        self.tables["data_issue"] = self.issues
        self.add(
            "dataset_info", id=1, sha256=self.sha256, reference_date=REFERENCE_DATE,
        )
        return self

    def _catalog(self):
        for row in self.rows["STRUTTURA"]:
            self.add(
                "struttura", codice=row["codice_struttura"],
                denominazione=row["denominazione"], azienda=row["azienda_sanitaria"],
                tipo=row["tipo_struttura"], comune=row["comune"],
                provincia=row["provincia"],
            )
        registry_names = {}
        for row in self.rows["REGISTRO_AIFA"]:
            code, name = row["codice_registro"], row["nome_registro"]
            if code in registry_names and registry_names[code] != name:
                raise ValueError(f"Nomi registro discordanti: {code}")
            registry_names[code] = name
        for row in self.rows["INDICAZIONE"]:
            if row["codice_registro"]:
                registry_names.setdefault(row["codice_registro"], "Nome non disponibile")
        for row in self.rows["MEDICO"]:
            for code in filter(None, row["registri_abilitati"].split("|")):
                registry_names.setdefault(code.strip(), "Nome non disponibile")
        for code, name in sorted(registry_names.items()):
            self.add("registro", codice=code, nome=name)
        for row in self.rows["FARMACO"]:
            self.add(
                "confezione", aic=row["codice_aic"],
                principio_id=self.principle(row["principio_attivo"]),
                medicinale=self.medicine(row["medicinale"]),
                descrizione=row["confezione"],
                classe=row["classe"] or None, regime=row["regime_fornitura"] or None,
                modalita=row["modalita_erogazione"] or None,
                canale=row["canale_rendicontazione"] or None,
            )
        # Il codice ATC dipende dal principio attivo: un solo valore per principio.
        atc_codes = defaultdict(set)
        for index, row in enumerate(self.rows["FARMACO"], 1):
            if row["codice_atc"]:
                atc_codes[self.principle(row["principio_attivo"])].add((row["codice_atc"].strip(), index))
        principles = {row["id"]: row for row in self.tables["principio_attivo"]}
        for principle_id, found in atc_codes.items():
            codes = sorted({code for code, _ in found})
            if len(codes) > 1:
                self.issue("FARMACO", min(i for _, i in found), "ATC_INCOERENTE",
                           f"{principles[principle_id]['nome']}: {', '.join(codes)}")
            principles[principle_id]["atc"] = codes[0]
        self.indication_principles = {}
        for row in self.rows["INDICAZIONE"]:
            item = self.add(
                "indicazione", codice=row["codice_indicazione"],
                principio_id=self.principle(row["principio_attivo"]),
                descrizione=row["descrizione"], area=row["area_terapeutica"],
                registro_codice=row["codice_registro"] or None,
            )
            self.indication_principles[item["codice"]] = item["principio_id"]
        enabled = {}
        for index, row in enumerate(self.rows["REGISTRO_AIFA"], 1):
            # La struttura è obbligatoria: una riga senza codice non è un'abilitazione verificabile.
            if not row["codice_struttura"]:
                self.issue("REGISTRO_AIFA", index, "STRUTTURA_MANCANTE",
                           row["denominazione_struttura"] or "Struttura non indicata")
                continue
            key = (row["codice_registro"], row["codice_struttura"])
            date_from = parse_date(row["data_abilitazione"])
            if key in enabled:
                # Stessa coppia registro-struttura da più sedi della fonte: una sola abilitazione.
                first = enabled[key]
                if date_from and (first["data_inizio"] is None or date_from < first["data_inizio"]):
                    first["data_inizio"] = date_from
                self.issue("REGISTRO_AIFA", index, "ABILITAZIONE_RIPETUTA",
                           f"{key[0]} {key[1]}: {row['denominazione_struttura']}")
                continue
            enabled[key] = self.add(
                "abilitazione_registro", id=index,
                registro_codice=row["codice_registro"],
                struttura_codice=row["codice_struttura"],
                denominazione_fonte=row["denominazione_struttura"],
                data_inizio=date_from,
            )
            if not row["data_abilitazione"]:
                self.issue("REGISTRO_AIFA", index, "ABILITAZIONE_INCOMPLETA",
                           "Data mancante. Non si presume la validità storica.")

    def _regulatory(self):
        for row in self.rows["AUTORIZZAZIONE_UE"]:
            self.add(
                "autorizzazione_ue", procedura=row["numero_procedura_ema"],
                principio_id=self.principle(row["principio_attivo"]),
                medicinale=self.medicine(row["medicinale"]),
                parere_data=parse_date(row["data_parere_chmp"]),
                parere_esito=row["esito_parere"],
                decisione_data=parse_date(row["data_decisione_ce"]),
                indicazione=row["indicazione_approvata"] or None,
            )
        candidates = defaultdict(list)
        links = set()
        for index, row in enumerate(self.rows["DETERMINA_AIFA"], 1):
            # Gazzetta Ufficiale come entità: un numero di GU può pubblicare più determine.
            gu = (row["gu_serie"], row["gu_numero"], parse_date(row["gu_data"]))
            det_date = parse_date(row["data_determina"])
            gu_id = None
            if all(gu):
                if det_date and gu[2] < det_date:
                    self.issue("DETERMINA_AIFA", index, "GU_PRIMA_DELLA_DETERMINA",
                               "Data GU precedente alla data della determina.")
                gu_id = self.unique(
                    "pubblicazione_gu", gu,
                    serie=gu[0], numero=gu[1], data_pubblicazione=gu[2],
                )
            elif any(gu):
                self.issue("DETERMINA_AIFA", index, "GU_INCOMPLETA",
                           "Serie, numero o data GU mancanti: pubblicazione non registrata.")
            det_id = self.unique(
                "determina",
                (row["numero_determina"], det_date, row["tipo_provvedimento"], row["esito"], gu_id),
                numero=row["numero_determina"] or None, data_determina=det_date,
                tipo=row["tipo_provvedimento"], esito=row["esito"], gu_id=gu_id,
            )
            # Il CSV non indica l'indicazione: l'ambito è generale, sul farmaco.
            principle_id = self.principle(row["principio_attivo"])
            label = self.medicine(row["medicinale"])
            flag = row["registro_monitoraggio"].strip().upper()
            if flag not in ("SI", "NO"):
                raise ValueError(f"registro_monitoraggio inatteso: {flag!r}")
            if (det_id, label, principle_id) not in links:
                self.add(
                    "determina_farmaco", determina_id=det_id, medicinale=label,
                    principio_id=principle_id, indicazione_codice=None,
                    classe=row["classe"] or None, regime=row["regime_fornitura"] or None,
                    con_registro=1 if flag == "SI" else 0,
                )
                links.add((det_id, label, principle_id))
            if row["numero_determina"]:
                candidates[row["numero_determina"]].append((det_id, row))
        self.act_by_protocol = {}
        for index, row in enumerate(self.rows["ATTO_REGIONALE"], 1):
            match = candidates[row["numero_determina_recepita"]]
            det_ids = {item[0] for item in match}
            if len(det_ids) > 1:
                context = canonical(row["oggetto"] + " " + row["file_origine"])
                det_ids = {
                    identifier for identifier, item in match
                    if item["medicinale"] and canonical(item["medicinale"]) in context
                }
            det_id = next(iter(det_ids)) if len(det_ids) == 1 else None
            if row["numero_determina_recepita"] and det_id is None:
                self.issue("ATTO_REGIONALE", index, "DETERMINA_NON_RISOLTA",
                           row["numero_determina_recepita"])
            self.add(
                "atto", id=index, protocollo=row["protocollo"] or None,
                data_atto=parse_date(row["data_atto"]), tipo=row["tipo_atto"],
                oggetto=row["oggetto"], determina_id=det_id,
                file_origine=source_path(row["file_origine"]),
            )
            if row["protocollo"]:
                if row["protocollo"] in self.act_by_protocol:
                    raise ValueError("Protocollo duplicato: " + row["protocollo"])
                self.act_by_protocol[row["protocollo"]] = index
            else:
                self.issue("ATTO_REGIONALE", index, "ATTO_INCOMPLETO",
                           "Protocollo e/o data non disponibili nel CSV.")
        for index, row in enumerate(self.rows["ATTO_REGIONALE"], 1):
            for field, relation in (
                ("protocollo_atto_sostituito", "SOSTITUISCE"),
                ("protocollo_atto_richiamato", "RICHIAMA"),
            ):
                protocol = row[field]
                if not protocol:
                    continue
                if protocol not in self.act_by_protocol:
                    identifier = len(self.tables["atto"]) + 1
                    self.act_by_protocol[protocol] = identifier
                    self.add(
                        "atto", id=identifier, protocollo=protocol, data_atto=None,
                        tipo="Riferimento esterno", oggetto=None,
                        determina_id=None, file_origine=None,
                    )
                    self.issue("ATTO_REGIONALE", index, "RIFERIMENTO_ESTERNO", protocol)
                self.add(
                    "atto_relazione", atto_id=index,
                    precedente_id=self.act_by_protocol[protocol], tipo=relation,
                    completa=0,
                )
        for row in self.rows["TESTO_ATTO"]:
            self.add(
                "testo_atto", atto_id=self.act_by_protocol[row["protocollo"]],
                pagina=int(row["pagina"]), testo=row["testo"],
            )
        authorized = {}
        for index, row in enumerate(self.rows["CENTRO_AUTORIZZATO"], 1):
            # Senza struttura l'autorizzazione non è attribuibile: resta solo tra le anomalie.
            if not row["codice_struttura"]:
                self.issue("CENTRO_AUTORIZZATO", index, "STRUTTURA_MANCANTE",
                           row["denominazione_struttura"])
                continue
            self.indication_principle("CENTRO_AUTORIZZATO", index,
                                      row["codice_indicazione"], row["principio_attivo"])
            act_id = self.act_by_protocol[row["protocollo_atto"]]
            date_from = parse_date(row["data_inizio"])
            date_to = parse_date(row["data_fine"])
            key = (act_id, row["codice_struttura"], row["codice_indicazione"], date_from)
            if key in authorized:
                # Stessa autorizzazione ripetuta nell'atto, spesso con la struttura scritta in
                # modo diverso: si tiene la prima riga.
                if authorized[key]["data_fine"] != date_to:
                    raise ValueError(f"Autorizzazione ripetuta con fine diversa: {key}")
                self.issue("CENTRO_AUTORIZZATO", index, "AUTORIZZAZIONE_RIPETUTA",
                           row["denominazione_struttura"])
                continue
            authorized[key] = self.add(
                "autorizzazione", id=index, atto_id=act_id,
                struttura_codice=row["codice_struttura"],
                denominazione_fonte=row["denominazione_struttura"],
                indicazione_codice=row["codice_indicazione"],
                data_inizio=date_from, data_fine=date_to,
            )
        # Lo stesso controllo del trigger trg_aut_periodi, che durante il caricamento è assente.
        periods = defaultdict(list)
        for item in self.tables["autorizzazione"]:
            periods[(item["struttura_codice"], item["indicazione_codice"])].append(item)
        for key, items in periods.items():
            items = sorted(items, key=lambda item: item["data_inizio"])
            for previous, current in zip(items, items[1:]):
                if previous["data_fine"] is None or current["data_inizio"] <= previous["data_fine"]:
                    raise ValueError(f"Autorizzazioni sovrapposte per {key}")

    def _pharmacies(self):
        """Farmacia come entità: una per ciascun nome distinto delle erogazioni."""
        facilities = {row["denominazione"]: row for row in self.tables["struttura"]}
        channels = defaultdict(set)
        for row in self.rows["EROGAZIONE"]:
            channels[row["farmacia"]].add(row["canale"])
        self.pharmacy_by_name = {}
        for number_, name in enumerate(sorted(channels), 1):
            code = f"FAR{number_:03d}"
            # Ospedaliera: comune, provincia e ASL sono quelli della struttura.
            # Convenzionata: rete DPC dell'ASL indicata nel nome.
            if name.startswith("Farmacia ospedaliera "):
                facility = facilities.get(name.removeprefix("Farmacia ospedaliera "))
                if facility is None:
                    raise ValueError(f"Farmacia ospedaliera senza struttura: {name!r}")
                kind, facility_code, authority = "OSPEDALIERA", facility["codice"], None
                expected = "Distribuzione diretta"
            elif name.startswith("Farmacia convenzionata (DPC) "):
                kind, facility_code = "CONVENZIONATA", None
                authority = name.removeprefix("Farmacia convenzionata (DPC) ")
                expected = "Distribuzione per conto"
            else:
                raise ValueError(f"Tipo di farmacia non riconosciuto: {name!r}")
            # Il canale si ricava dal tipo: un canale diverso contraddice il modello.
            if channels[name] != {expected}:
                raise ValueError(f"Canali inattesi per {name!r}: {sorted(channels[name])}")
            self.add(
                "farmacia", codice=code, denominazione=name, tipo=kind,
                struttura_codice=facility_code, asl=authority,
            )
            self.pharmacy_by_name[name] = code

    def _clinical(self):
        for row in self.rows["MEDICO"]:
            self.add(
                "medico", codice=row["codice_medico"], cognome=row["cognome"],
                nome=row["nome"], specializzazione=row["specializzazione"],
                struttura_codice=row["codice_struttura"],
            )
            for code in sorted(set(filter(None, row["registri_abilitati"].split("|")))):
                self.add(
                    "medico_registro", medico_codice=row["codice_medico"],
                    registro_codice=code.strip(),
                )
        for row in self.rows["ANAGRAFICA"]:
            self.add(
                "paziente", codice=row["codice_paziente"], sesso=row["sesso"],
                data_nascita=parse_date(row["data_nascita"]),
                comune=row["comune_residenza"], asl=row["asl"],
            )
        for index, row in enumerate(self.rows["DIAGNOSI"], 1):
            self.add(
                "diagnosi", id=index, paziente_codice=row["codice_paziente"],
                data_diagnosi=parse_date(row["data_diagnosi"]),
                icd=row["codice_icd"], descrizione=row["descrizione"],
                area=row["area_terapeutica"] or None,
            )
        for index, row in enumerate(self.rows["PIANO_TERAPEUTICO"], 1):
            self.indication_principle("PIANO_TERAPEUTICO", index,
                                      row["codice_indicazione"], row["principio_attivo"])
            self.add(
                "piano", codice=row["codice_piano"],
                paziente_codice=row["codice_paziente"],
                medico_codice=row["codice_medico"], struttura_codice=row["codice_struttura"],
                indicazione_codice=row["codice_indicazione"], posologia=row["posologia"],
                data_emissione=parse_date(row["data_emissione"]),
                data_scadenza=parse_date(row["data_scadenza"]),
            )
        for row in self.rows["PRESCRIZIONE"]:
            self.add(
                "prescrizione", codice=row["codice_prescrizione"],
                piano_codice=row["codice_piano"],
                data_prescrizione=parse_date(row["data_prescrizione"]),
                confezioni=int(row["confezioni"]),
            )
        prescriptions = {row["codice"] for row in self.tables["prescrizione"]}
        seen = {}
        for index, row in enumerate(self.rows["EROGAZIONE"], 1):
            code = row["codice_erogazione"]
            if code in seen:
                if row != seen[code]:
                    raise ValueError("Codice erogazione duplicato con contenuto diverso: " + code)
                self.issue("EROGAZIONE", index, "DUPLICATO_ESATTO", code)
                continue
            seen[code] = row
            prescription = row["codice_prescrizione"]
            self.add(
                "erogazione", codice=code,
                prescrizione_codice=prescription if prescription in prescriptions else None,
                riferimento_fonte=prescription,
                data_erogazione=parse_date(row["data_erogazione"]), aic=row["codice_aic"],
                confezioni=int(row["confezioni"]), canale=row["canale"],
                costo_euro=number(row["costo_euro"]),
                farmacia_codice=self.pharmacy_by_name[row["farmacia"]],
            )
            if prescription not in prescriptions:
                self.issue("EROGAZIONE", index, "PRESCRIZIONE_ASSENTE", prescription)
        # Nota clinica come attributo della visita: al più una per visita.
        notes = {}
        for row in self.rows["NOTA_CLINICA"]:
            if row["codice_visita"] in notes:
                raise ValueError("Più note per la visita " + row["codice_visita"])
            notes[row["codice_visita"]] = row["testo"]
        plan_patients = {row["codice"]: row["paziente_codice"] for row in self.tables["piano"]}
        for index, row in enumerate(self.rows["VISITA_FOLLOWUP"], 1):
            # Il paziente si ricava dal piano: il CSV deve concordare.
            if plan_patients.get(row["codice_piano"]) != row["codice_paziente"]:
                self.issue("VISITA_FOLLOWUP", index, "PAZIENTE_INCOERENTE", row["codice_visita"])
            visit_date = parse_date(row["data_visita"])
            note = notes.pop(row["codice_visita"], None) or None
            self.add(
                "visita", codice=row["codice_visita"], piano_codice=row["codice_piano"],
                data_visita=visit_date, scala=row["scala"],
                valore_testo=row["valore"],
                # Il CSV non data la nota: vale la data della visita.
                nota_testo=note,
            )
        if notes:
            raise ValueError(f"Note senza visita: {len(notes)}")

    def _quality(self):
        births = {row["codice"]: row["data_nascita"] for row in self.tables["paziente"]}
        for index, row in enumerate(self.tables["diagnosi"], 1):
            if row["data_diagnosi"] < births[row["paziente_codice"]]:
                self.issue("DIAGNOSI", index, "DIAGNOSI_PRIMA_NASCITA", row["paziente_codice"])
            if row["data_diagnosi"] > REFERENCE_DATE:
                self.issue("DIAGNOSI", index, "DIAGNOSI_DOPO_RIFERIMENTO", str(row["data_diagnosi"]))
        for index, row in enumerate(self.tables["piano"], 1):
            if row["data_emissione"] > REFERENCE_DATE:
                self.issue("PIANO_TERAPEUTICO", index, "PIANO_DOPO_RIFERIMENTO", row["codice"])
        auth = defaultdict(list)
        for row in self.tables["autorizzazione"]:
            auth[(row["struttura_codice"], row["indicazione_codice"])].append(row)
        for index, row in enumerate(self.tables["piano"], 1):
            key = (row["struttura_codice"], row["indicazione_codice"])
            day = row["data_emissione"]
            valid = any(
                item["data_inizio"] <= day and (item["data_fine"] is None or day <= item["data_fine"])
                for item in auth[key]
            )
            if not valid:
                self.issue("PIANO_TERAPEUTICO", index, "PIANO_SENZA_AUTORIZZAZIONE", row["codice"])
        plans = {row["codice"]: row for row in self.tables["piano"]}
        prescriptions = {row["codice"]: row for row in self.tables["prescrizione"]}
        source_indices = {
            row["codice_erogazione"]: i for i, row in enumerate(self.rows["EROGAZIONE"], 1)
        }
        for row in self.tables["erogazione"]:
            prescription = prescriptions.get(row["prescrizione_codice"])
            if prescription and row["data_erogazione"] > plans[prescription["piano_codice"]]["data_scadenza"]:
                self.issue("EROGAZIONE", source_indices[row["codice"]], "EROGAZIONE_DOPO_SCADENZA", row["codice"])

    def report(self) -> dict:
        from collections import Counter
        return dict(
            sha256=self.sha256,
            reference_date=str(REFERENCE_DATE),
            source_counts={name: len(rows) for name, rows in self.rows.items()},
            table_counts={name: len(rows) for name, rows in self.tables.items()},
            issues=dict(sorted(Counter(item["code"] for item in self.issues).items())),
        )


# disponibilita non ha una fonte nel dataset: la alimenta l'applicazione.
LOAD_ORDER = (
    "source_row", "principio_attivo", "confezione", "autorizzazione_ue", "pubblicazione_gu",
    "determina",
    "struttura", "registro", "indicazione", "determina_farmaco",
    "atto", "atto_relazione", "testo_atto", "abilitazione_registro", "autorizzazione",
    "farmacia", "medico", "medico_registro", "paziente", "diagnosi", "piano",
    "prescrizione", "erogazione", "visita", "data_issue", "dataset_info",
)
