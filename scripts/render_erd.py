"""Generate the Atlante del farmaco E-R exhibit from the original ERDPlus file and reviewed labels."""
import argparse
from collections import Counter
from html import escape
import json
import hashlib
import re
from pathlib import Path

# Each pair is participation of the named source and target, not FK direction.
# See docs/schema-er.md for physical mappings and conceptual assumptions.
RELATIONS = {
    ("ha confezione", "farmaco", "confezione"): ("0,N", "1,1", ""),
    ("procedura UE", "farmaco", "autorizzazione_ue"): ("0,N", "1,1", ""),
    ("ha indicazione", "farmaco", "indicazione"): ("0,N", "1,1", ""),
    ("definisce", "determina_aifa", "ambito_aifa"): ("0,N", "1,1", ""),
    ("riguarda", "farmaco", "ambito_aifa"): ("0,N", "1,1", ""),
    ("su indicazione", "indicazione", "ambito_aifa"): (
        "0,N", "0,1", "Scelta concettuale. Un ambito può essere generale; il DDL non collega direttamente ambito e indicazione.",
    ),
    ("monitora", "registro_aifa", "indicazione"): ("0,N", "0,1", ""),
    ("recepita da", "determina_aifa", "atto_regionale"): ("0,N", "0,1", ""),
    ("ha pagine", "atto_regionale", "testo_atto"): ("0,N", "1,1", ""),
    ("dispone", "atto_regionale", "autorizzazione_regionale"): ("0,N", "1,1", ""),
    ("per struttura", "struttura", "autorizzazione_regionale"): (
        "0,N", "0,1", "Il riferimento può mancare se la struttura di fonte non è riconciliata.",
    ),
    ("per indicazione", "indicazione", "autorizzazione_regionale"): ("0,N", "1,1", ""),
    ("abilitata a", "struttura", "registro_aifa"): ("0,N", "0,N", "Il collegamento è registrato nella tabella delle abilitazioni."),
    ("abilitato a", "medico", "registro_aifa"): ("0,N", "0,N", "Il collegamento è registrato nella tabella dei registri dei medici."),
    ("impiega", "struttura", "medico"): ("0,N", "1,1", ""),
    ("ha diagnosi", "paziente", "diagnosi"): ("0,N", "1,1", ""),
    ("segue piano", "paziente", "piano_terapeutico"): ("0,N", "1,1", ""),
    ("redige", "medico", "piano_terapeutico"): ("0,N", "1,1", ""),
    ("sede emissione", "struttura", "piano_terapeutico"): ("0,N", "1,1", ""),
    ("per indicazione", "indicazione", "piano_terapeutico"): ("0,N", "1,1", ""),
    ("genera", "piano_terapeutico", "prescrizione"): ("0,N", "1,1", ""),
    ("evasa con", "prescrizione", "erogazione"): (
        "0,N", "0,1", "Il riferimento opzionale conserva in Oracle le erogazioni storiche orfane.",
    ),
    ("di confezione", "confezione", "erogazione"): ("0,N", "1,1", ""),
    ("eroga", "farmacia", "erogazione"): (
        "0,N", "1,1", "Farmacia è un’entità concettuale. In Oracle è un campo obbligatorio di erogazione.",
    ),
    ("seguito da", "piano_terapeutico", "visita_followup"): ("0,N", "1,1", ""),
}

PATHS = {
    "clinico": [
        ("segue piano", "paziente", "piano_terapeutico", "Il piano riporta il codice del paziente."),
        ("genera", "piano_terapeutico", "prescrizione", "La prescrizione riporta il codice del piano."),
        ("evasa con", "prescrizione", "erogazione", "L’erogazione riporta il codice della prescrizione, se disponibile."),
    ],
    "regolatorio": [
        ("recepita da", "determina_aifa", "atto_regionale", "L’atto regionale può richiamare la determina AIFA."),
        ("dispone", "atto_regionale", "autorizzazione_regionale", "L’autorizzazione riporta l’identificativo dell’atto."),
        ("per struttura", "autorizzazione_regionale", "struttura", "L’autorizzazione riporta il codice della struttura."),
    ],
}

def entity_label(value):
    return {"visita_followup": "visita di controllo"}.get(value, value.replace("_", " "))


def path_cards(key):
    rows = []
    for label, left, right, fk in PATHS[key]:
        direct = (label, left, right)
        if direct in RELATIONS:
            low, high, note = RELATIONS[direct]
        else:
            high, low, note = RELATIONS[label, right, left]
        left_name, right_name = (escape(entity_label(name)) for name in (left, right))
        rows.append(f'''<li class="path-row">
          <div class="path-entity"><span>{left_name}</span><code>({low})</code></div>
          <div class="path-relationship">{escape(label)}</div>
          <div class="path-entity"><code>({high})</code><span>{right_name}</span></div>
          <p class="path-fk">{escape(fk)}</p>
          {f'<p class="path-note">{escape(note)}</p>' if note else ''}
        </li>''')
    return "\n".join(rows)

TABLE_LABELS = {
    "dataset_info": "Informazioni sui dati",
    "write_guard": "Controllo delle scritture",
    "source_row": "Righe delle fonti",
    "data_issue": "Anomalie dei dati",
    "principio_attivo": "Principi attivi",
    "medicinale": "Medicinali",
    "confezione": "Confezioni",
    "autorizzazione_ue": "Autorizzazioni europee",
    "pubblicazione_gu": "Pubblicazioni in Gazzetta Ufficiale",
    "determina": "Determine AIFA",
    "determina_farmaco": "Medicinali delle determine",
    "atto": "Atti regionali",
    "atto_relazione": "Relazioni tra atti",
    "testo_atto": "Testi degli atti",
    "struttura": "Strutture sanitarie",
    "registro": "Registri AIFA",
    "indicazione": "Indicazioni terapeutiche",
    "abilitazione_registro": "Abilitazioni ai registri",
    "autorizzazione": "Autorizzazioni regionali",
    "medico": "Medici",
    "medico_registro": "Registri dei medici",
    "paziente": "Pazienti",
    "diagnosi": "Diagnosi",
    "piano": "Piani terapeutici",
    "prescrizione": "Prescrizioni",
    "erogazione": "Erogazioni",
    "visita": "Visite",
    "nota_clinica": "Note cliniche",
}

COLUMN_LABELS = {
    "aic": "Codice AIC", "area": "Area terapeutica", "asl": "ASL di residenza", "atc": "Codice ATC",
    "atto_id": "Identificativo dell’atto", "azienda": "Azienda sanitaria", "canale": "Canale",
    "classe": "Classe", "code": "Codice dell’anomalia", "codice": "Codice", "cognome": "Cognome",
    "completa": "Sostituzione completa", "comune": "Comune", "confezioni": "Numero di confezioni",
    "costo_euro": "Costo in euro", "data_atto": "Data dell’atto", "data_determina": "Data della determina",
    "data_diagnosi": "Data della diagnosi", "data_emissione": "Data di emissione",
    "data_erogazione": "Data di erogazione", "data_fine": "Data di fine", "data_inizio": "Data di inizio",
    "data_nascita": "Data di nascita", "data_prescrizione": "Data di prescrizione",
    "data_pubblicazione": "Data di pubblicazione", "data_scadenza": "Data di scadenza",
    "data_visita": "Data della visita", "decisione_data": "Data della decisione", "denominazione": "Denominazione",
    "denominazione_fonte": "Denominazione nella fonte", "descrizione": "Descrizione", "detail": "Dettaglio",
    "determina_id": "Identificativo della determina", "esito": "Esito", "esterno": "Atto esterno",
    "farmacia": "Farmacia", "file_name": "Nome del file", "file_origine": "File di origine",
    "gu_id": "Identificativo della pubblicazione in Gazzetta Ufficiale", "icd": "Codice diagnostico ICD",
    "id": "Identificativo", "indicazione": "Indicazione", "indicazione_codice": "Codice dell’indicazione",
    "label": "Etichetta", "loaded_at": "Data e ora di caricamento", "medicinale_id": "Identificativo del medicinale",
    "medico_codice": "Codice del medico", "modalita": "Modalità", "nome": "Nome", "numero": "Numero",
    "oggetto": "Oggetto", "pagina": "Numero di pagina", "parere_data": "Data del parere",
    "parere_esito": "Esito del parere", "payload": "Contenuto della riga", "paziente_codice": "Codice del paziente",
    "piano_codice": "Codice del piano", "posologia": "Posologia", "precedente_id": "Identificativo dell’atto precedente",
    "prescrizione_codice": "Codice della prescrizione", "principio_id": "Identificativo del principio attivo",
    "procedura": "Procedura", "protocollo": "Protocollo", "provincia": "Provincia",
    "reference_date": "Data di riferimento", "regime": "Regime", "registro": "Registro",
    "registro_codice": "Codice del registro", "riferimento_fonte": "Riferimento alla fonte",
    "row_number": "Numero di riga", "scala": "Scala di valutazione", "serie": "Serie", "sesso": "Sesso",
    "sha256": "Impronta dei dati (SHA-256)", "specializzazione": "Specializzazione",
    "struttura_codice": "Codice della struttura", "testo": "Testo", "tipo": "Tipo",
    "valore_numero": "Valore numerico", "valore_testo": "Valore testuale", "visita_codice": "Codice della visita",
}


def relational_cards(ddl):
    """Renderizza colonne e destinazioni FK dal DDL effettivamente distribuito."""
    tables = re.findall(r"^CREATE TABLE (\w+) \(\n(.*?)^\)\n/", ddl, re.M | re.S)
    assert tables, "Schema Oracle senza tabelle riconosciute"
    model = {}
    for table, body in tables:
        fields = {}
        primary = []
        refs = []
        for raw in body.splitlines():
            line = re.sub(r"^CONSTRAINT \w+ ", "", raw.strip().rstrip(","))
            if line.startswith("PRIMARY KEY"):
                primary.extend(re.findall(r"\w+", line.removeprefix("PRIMARY KEY")))
            elif line.startswith("FOREIGN KEY"):
                names, target, target_fields = re.fullmatch(
                    r"FOREIGN KEY \(([^)]+)\) REFERENCES (\w+)(?:\s*\(([^)]+)\))?", line
                ).groups()
                refs.append((names, target, target_fields))
            elif re.match(r"^[a-z_]\w* ", line):
                field, definition = line.split(" ", 1)
                fields[field] = definition
                if "PRIMARY KEY" in definition:
                    primary.append(field)
                target = re.search(r" REFERENCES (\w+)(?:\s*\(([^)]+)\))?", definition)
                if target:
                    refs.append((field, target[1], target[2]))
        assert primary and all(field in fields for field in primary), table
        model[table] = fields, primary, refs
    cards = []
    for table, (fields, primary, refs) in sorted(model.items(), key=lambda item: not item[1][2]):
        references = []
        for names, target, target_fields in refs:
            foreign = [name.strip() for name in names.split(",")]
            parent = [name.strip() for name in target_fields.split(",")] if target_fields else model[target][1]
            assert len(foreign) == len(parent), (table, target)
            assert all(f in fields for f in foreign) and all(f in model[target][0] for f in parent), (table, target)
            optional = any(field not in primary and "NOT NULL" not in fields[field] for field in foreign)
            left = ", ".join(COLUMN_LABELS[field] for field in foreign)
            right = ", ".join(COLUMN_LABELS[field] for field in parent)
            references.append(f'<li>{escape(left)} → {escape(TABLE_LABELS[target])} ({escape(right)}){" · facoltativa" if optional else ""}</li>')
        references_html = '<ul class="foreign-keys">' + ''.join(references) + '</ul>' if references else 'Nessuna'
        cards.append(f'''<li class="er-relation relational-table" data-foreign-keys="{len(refs)}">
          <h3>{escape(TABLE_LABELS[table])}</h3>
          <dl class="relational-keys">
            <dt>Chiave primaria</dt><dd>{escape(", ".join(COLUMN_LABELS[field] for field in primary))}</dd>
            <dt>Chiavi esterne</dt><dd>{references_html}</dd>
          </dl>
          <details><summary>Campi della tabella</summary>
            <p class="column-list">{escape(", ".join(COLUMN_LABELS[field] for field in fields))}</p>
          </details>
        </li>''')
    return "\n".join(cards)


def bounds(node):
    label = node["data"]["label"]
    if node["type"] == "Relationship":
        return 82, 40
    return max(79, len(entity_label(label)) * 4.2 + 17), 28

def center(node):
    point = node["position"]
    return round(132 + 1.08 * point["x"]), round(76 + 1.08 * point["y"])

def anchor(node, towards, diamond=False):
    x, y = center(node)
    dx, dy = towards[0] - x, towards[1] - y
    w, h = bounds(node)
    factor = 1 / (abs(dx) / w + abs(dy) / h if diamond else max(abs(dx) / w, abs(dy) / h))
    return round(x + factor * dx), round(y + factor * dy)

def render(source, template, output, ddl):
    model = json.loads(source.read_text())["data"]
    entities = {n["id"]: n for n in model["nodes"] if n["type"] == "Entity"}
    relationships = [n for n in model["nodes"] if n["type"] == "Relationship"]
    links = Counter((e["source"], e["target"]) for e in model["edges"])
    paths, shapes, pills, cards, used = [], [], [], [], set()
    occupied = [(x-w-6, y-h-6, x+w+6, y+h+6) for n in model["nodes"]
                for x, y in [center(n)] for w, h in [bounds(n)]]
    for node in entities.values():
        x, y = center(node)
        w, h = bounds(node)
        label = escape(entity_label(node["data"]["label"]))
        tone, fill, stroke = ("blue", "#dfeaf0", "#476d84") if node["position"]["y"] < 400 else ("green", "#deece4", "#487b68")
        shapes.append(f'<g class="entity {tone}"><rect x="{x-w}" y="{y-h}" width="{2*w}" height="{2*h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/><text x="{x}" y="{y}">{label}</text></g>')
    for node in relationships:
        data = node["data"]
        ids = [data[key]["id"] for key in ("sourceEntityDetails", "targetEntityDetails")]
        pair = [entities[key] for key in ids]
        key = data["label"], *(entity["data"]["label"] for entity in pair)
        first, second, note = RELATIONS[key]
        used.add(key)
        x, y = center(node)
        w, h = bounds(node)
        shapes.append(f'<g class="relation"><path d="M{x-w} {y}L{x} {y-h} {x+w} {y} {x} {y+h}Z" fill="#f9efd9" stroke="#8b7353" stroke-width="1.4"/><text font-size="15" x="{x}" y="{y}">{escape(key[0])}</text></g>')
        for i, entity, count in zip(ids, pair, [first, second]):
            assert links[(node["id"], i)] == 1
            start = anchor(entity, (x, y))
            end = anchor(node, center(entity), diamond=True)
            paths.append(f'<path d="M{start[0]} {start[1]}L{end[0]} {end[1]}"/>')
            dx, dy = end[0]-start[0], end[1]-start[1]
            length = (dx*dx+dy*dy)**.5
            options = [(round(start[0]+t*dx-offset*dy/length),
                        round(start[1]+t*dy+offset*dx/length))
                       for t in (.30, .48, .66) for offset in (-16, 16, -32, 32)]
            for px, py in options:
                box = px-21, py-13, px+21, py+13
                if not any(box[0]<b[2] and box[2]>b[0] and box[1]<b[3] and box[3]>b[1] for b in occupied):
                    break
            occupied.append(box)
            pills.append(f'<g class="cardinality"><rect x="{px-20}" y="{py-11}" width="40" height="22" rx="5" fill="#fbfcfb" stroke="#76918a"/><text font-family="ui-monospace,monospace" font-size="13" font-weight="700" x="{px}" y="{py}">({count})</text></g>')
        cards.append(f'<li class="er-relation"><h3>{escape(key[0])}</h3><dl><div><dt>{escape(entity_label(key[1]))}</dt><dd>({first})</dd></div><div><dt>{escape(entity_label(key[2]))}</dt><dd>({second})</dd></div></dl>{f"<p>{escape(note)}</p>" if note else ""}</li>')
    assert used == RELATIONS.keys() and sum(links.values()) == len(paths) == len(pills)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" viewBox="0 0 2080 1532" width="2080" height="1532">
<title id="title">Schema concettuale E-R dell’Atlante del farmaco</title><desc id="desc">19 entità, 25 relazioni e 50 cardinalità minime e massime. Le stesse relazioni sono disponibili in forma testuale sul sito.</desc>
<rect width="100%" height="100%" fill="#fbfcfb"/>
<g class="link" fill="none" stroke="#718b8a" stroke-width="1.6">{''.join(paths)}</g>
<g font-family="system-ui,sans-serif" font-size="16" font-weight="600" text-anchor="middle" dominant-baseline="central" fill="#142e2d">
{''.join(shapes)}
{''.join(pills)}
</g>
</svg>
'''
    (output / "schema-er.svg").write_text(svg)
    html = template.read_text().replace("<!-- RELATIONS -->", "\n".join(cards))
    for key in PATHS:
        html = html.replace("<!-- PATH " + key + " -->", path_cards(key))
    sql = ddl.read_text()
    html = html.replace("<!-- RELATIONAL TABLES -->", relational_cards(sql))
    (output / "schema-oracle.sql").write_text(sql)
    revision = hashlib.sha256(svg.encode()).hexdigest()[:12]
    html = re.sub(r"/static/schema-er\.svg(?:\?v=[0-9a-f]+)?", "/static/schema-er.svg?v=" + revision, html)
    sql_revision = hashlib.sha256(sql.encode()).hexdigest()[:12]
    html = html.replace("/static/schema-oracle.sql", "/static/schema-oracle.sql?v=" + sql_revision)
    (output / "schema-er.html").write_text(html)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("template", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ddl", type=Path, default=Path(__file__).resolve().parents[1] / "sql/01_ddl.sql")
    args = parser.parse_args()
    render(args.source, args.template, args.output, args.ddl)
