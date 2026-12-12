#!/usr/bin/env python3
"""Genera la relazione del progetto, con stato delle verifiche esplicito."""
import argparse
import html
import json
import re
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
INK = colors.HexColor("#18312b")
ACCENT = colors.HexColor("#4f7d5a")
MUTED = colors.HexColor("#455d54")
LINE = colors.HexColor("#dce6dc")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(
    "BodyHealth", fontName="Helvetica", fontSize=9.4, leading=14.3,
    textColor=INK, spaceAfter=7, allowWidows=0, allowOrphans=0,
))
styles.add(ParagraphStyle(
    "HeadingHealth", fontName="Helvetica-Bold", fontSize=18, leading=23,
    textColor=INK, spaceBefore=15, spaceAfter=12, keepWithNext=True,
))
styles.add(ParagraphStyle(
    "SubHealth", fontName="Helvetica-Bold", fontSize=11.2, leading=15,
    spaceBefore=10, spaceAfter=7, keepWithNext=True, textColor=INK,
))
styles.add(ParagraphStyle(
    "SmallHealth", fontName="Helvetica", fontSize=8, leading=11, textColor=MUTED,
    spaceAfter=6,
))


def text(value):
    value = html.escape(str(value))
    value = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"`(.*?)`", r"<font face='Courier'>\1</font>", value)
    return value


def paragraph(value, style="BodyHealth"):
    return Paragraph(text(value), styles[style])


def table(rows, widths):
    cells = [[paragraph(value, "SmallHealth") for value in row] for row in rows]
    grid = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
    grid.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0e2")),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, LINE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return grid


def decorate(canvas, doc):
    canvas.setFillColor(ACCENT)
    canvas.rect(18 * mm, 283 * mm, 13 * mm, 2 * mm, fill=1, stroke=0)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(35 * mm, 283 * mm, "HEALTH / BASI DI DATI 2026-2027")
    canvas.setStrokeColor(LINE)
    canvas.line(18 * mm, 16 * mm, 192 * mm, 16 * mm)
    canvas.drawString(18 * mm, 11 * mm, "Regione Campania · Dati clinici sintetici")
    canvas.drawRightString(192 * mm, 11 * mm, str(doc.page))


def section(title, content):
    return [PageBreak(), paragraph(title, "HeadingHealth"), *content]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gruppo", default="Nome del gruppo da inserire")
    args = parser.parse_args()
    imported = json.loads((ROOT / "docs/importazione.json").read_text())
    verification = ROOT / "docs/qa/ruoli-oracle.json"
    if not verification.exists():
        verification = ROOT / "docs/qa/consegna-oracle.json"
    oracle = json.loads(verification.read_text()) if verification.exists() else None
    summary = (
        f"Ricostruzione verificata in Oracle. {oracle['vincoli']['P']} tabelle con chiave primaria, "
        f"{oracle['vincoli']['R']} chiavi esterne e {oracle.get('oggetti_invalidi', oracle.get('oggetti_non_validi'))} oggetti non validi."
        if oracle else "Consultare docs/VERIFICHE.md per i collaudi disponibili."
    )
    story = [
        Spacer(1, 21 * mm),
        Paragraph("Health<br/>Il percorso del farmaco<br/>in Campania", ParagraphStyle(
            "CoverTitle", fontName="Times-Roman", fontSize=36, leading=37,
            textColor=INK, spaceAfter=18,
        )),
        paragraph("Relazione del progetto di Basi di Dati · A.A. 2026/2027"),
        Spacer(1, 7 * mm),
        table([
            ["Gruppo", args.gruppo],
            ["Docente", "Prof. Vincenzo Moscato"],
            ["Implementazione", "Oracle, FastAPI e dashboard web"],
            ["Riferimento delle analisi", "30 settembre 2026, modificabile nei filtri"],
            ["Data della relazione", date.today().strftime("%d/%m/%Y")],
        ], [140, 340]),
        Spacer(1, 10 * mm),
        paragraph("Obiettivo", "SubHealth"),
        paragraph("Collegare la documentazione regolatoria ai centri abilitati per una precisa "
                  "indicazione e analizzare piani, prescrizioni, erogazioni e follow-up. "
                  "La base distingue atti reali disponibili nel dataset e dati clinici sintetici."),
        paragraph(summary),
        Paragraph('<link href="https://health.rowtech.it/workspace.html#home" color="#1d614d">'
                  'Apri il progetto web</link>', styles["BodyHealth"]),
    ]
    story += section("1. Modello concettuale e logico", [
        paragraph("Il diagramma E-R di partenza è quello del gruppo, conservato in "
                  "docs/schema-er-originale.erdplus. La pagina Schema E-R riporta tutte le 25 "
                  "relazioni e le 50 cardinalità minime e massime. Il diagramma completo è "
                  "anche disponibile come SVG nella consegna."),
        paragraph("Relazioni centrali del diagramma", "SubHealth"),
        table([
            ["Relazione", "Cardinalità e regola"],
            ["Paziente – Piano", "Un paziente ha 0..N piani. Un piano riguarda esattamente un paziente."],
            ["Piano – Prescrizione", "Un piano ha 0..N prescrizioni. Una prescrizione riguarda esattamente un piano."],
            ["Prescrizione – Erogazione", "Una prescrizione può avere 0..N erogazioni. La nuova erogazione richiede una prescrizione. Le erogazioni storiche orfane conservano il riferimento sorgente."],
            ["Atto – Autorizzazione", "Un atto può documentare 0..N autorizzazioni. Ogni autorizzazione fa capo a un atto e identifica indicazione, principio, struttura e intervallo."],
        ], [153, 327]),
        paragraph("Traduzione in Oracle", "SubHealth"),
        paragraph("Il concetto di farmaco è tradotto in PRINCIPIO_ATTIVO, MEDICINALE e CONFEZIONE. "
                  "La tabella DETERMINA_FARMACO risolve la relazione molti-a-molti con una PK composta. "
                  "ATTO_RELAZIONE rappresenta i richiami e le sostituzioni; MEDICO_REGISTRO e "
                  "ABILITAZIONE_REGISTRO modellano le abilitazioni. Il DDL rappresenta la farmacia "
                  "come attributo di EROGAZIONE e conserva le chiavi esterne storiche quando risolte."),
        table([
            ["Tabella", "PK", "Principali FK"],
            ["AUTORIZZAZIONE", "id", "atto_id, struttura_codice, principio_id, indicazione_codice"],
            ["PIANO", "codice", "paziente_codice, medico_codice, struttura_codice, principio_id, indicazione_codice"],
            ["PRESCRIZIONE", "codice", "piano_codice"],
            ["EROGAZIONE", "codice", "prescrizione_codice, aic"],
        ], [140, 85, 255]),
        paragraph("DDL completo in sql/01_ddl.sql. Note concettuali in docs/schema-er.md e docs/progettazione.md.", "SmallHealth"),
    ])
    story += section("2. Fonti, pulizia e integrazione", [
        paragraph("Il caricatore legge i 17 CSV in UTF-8, con separatore punto e virgola e supporto "
                  "dei campi multilinea. L’import registra 63.906 record sorgente e confronta l’hash SHA-256 "
                  "prima di ripetere il caricamento. File e numero di record consentono di riconoscere ogni origine."),
        table([["CSV", "Record"]] + list(imported["source_counts"].items()), [365, 115]),
        paragraph("Scelte che incidono sulle analisi", "SubHealth"),
        paragraph("Principio attivo e medicinale aiutano a risolvere determine col numero ripetuto, "
                  "come la 35/2024. L’AIC rimane testo per preservarne gli zeri. Si conservano 15.937 "
                  "erogazioni distinte. Le 6 copie esatte restano nelle righe sorgente. Le 8 erogazioni "
                  "orfane contano nella spesa complessiva; la ASL resta ignota. Una denominazione "
                  "di centro senza codice rimane esplicita, senza assegnazioni per somiglianza."),
        paragraph("Il registro completo delle anomalie è in docs/importazione.json.", "SmallHealth"),
    ])
    story += section("3. Oracle, vincoli e affidabilità", [
        paragraph("Progettazione fisica", "SubHealth"),
        paragraph("PK, FK e CHECK validano il modello. IX_AUT_RICERCA indicizza struttura, "
                  "principio, indicazione e inizio per i controlli di validità. Altri indici "
                  "coprono piano per paziente, prescrizione per piano, erogazione per prescrizione e la data di erogazione."),
        paragraph("Transazioni e regole operative", "SubHealth"),
        paragraph("Il package HEALTH_RULES e 12 trigger applicano i vincoli alle nuove scritture. "
                  "Una prescrizione richiede piano valido e struttura autorizzata per principio e indicazione. "
                  "Il compound trigger controlla le confezioni totali dopo lo statement. Una sostituzione "
                  "verificata chiude l’atto precedente il giorno prima del subentro. I richiami sono documentali."),
        paragraph("Oracle in READ COMMITTED restituisce una vista coerente per ogni statement. Una guardia transazionale "
                  "con SELECT FOR UPDATE serializza le scritture interessate, così la verifica e l’aggiornamento "
                  "restano coerenti. La transazione termina nel chiamante. Il lock comune semplifica la "
                  "correttezza, con un costo di parallelismo su volumi di scrittura elevati."),
        paragraph("Backup, recupero e replica", "SubHealth"),
        paragraph("La strategia usa export Data Pump a SCN consistente, cifratura e copia fuori host. "
                  "La prova precedente ha confrontato integralmente 54 tabelle e 132.941 righe ripristinate "
                  "in uno schema isolato. Si propone replica logica periodica su un’istanza distinta, "
                  "con ritardo misurabile e verifica prima della commutazione. RPO 24 ore e RTO 2 ore "
                  "sono obiettivi da misurare. La replica continua e il failover automatico sono fuori dal runtime attuale."),
        paragraph(summary),
        paragraph("Evidenze in docs/qa/consegna-oracle.json, docs/affidabilita.md e deploy/RECOVERY.md.", "SmallHealth"),
    ])
    story += section("4. Dashboard e percorso documentato", [
        paragraph("Il frontend web mostra grafici SVG e tabelle. Periodo, area, ASL e struttura sono "
                  "applicati secondo l’ambito di ogni indicatore. Tutte le query di consultazione usano bind Oracle "
                  "e l’utenza FastAPI ha permessi di lettura sugli oggetti necessari."),
        table([
            ["Analisi", "Definizione usata"],
            ["ASL e strutture", "Pazienti attivi e spesa media per paziente con erogazioni"],
            ["Spesa", "Totale per area e principio, quota dei cinque principi più costosi"],
            ["Andamento", "Erogazioni, spesa, piani emessi e in scadenza per mese"],
            ["Conformità", "Piani ed erogazioni con almeno un motivo di non conformità"],
            ["Recepimenti", "Differenza in giorni tra GU e atto regionale, media per area"],
            ["Registri", "Confronto struttura–registro tra Regione e abilitazioni AIFA"],
        ], [155, 325]),
        paragraph("Percorsi", "SubHealth"),
        paragraph("La ricerca per farmaco, patologia o codice apre un’indicazione. Parere EMA, "
                  "decisione UE, determina AIFA e GU documentano il medicinale. Il legame con la "
                  "specifica indicazione viene dagli intervalli di autorizzazione regionali. La vista "
                  "espone gli esiti delle fonti e i PDF originali. Riprende da Filo Verde ricerca con "
                  "suggerimenti, tappe interattive, cronologia a nodi e barre orizzontali per provincia."),
        paragraph("Esempio Cabozantinib, indicazione IND0019", "SubHealth"),
        paragraph("La traccia collega l’indicazione per il carcinoma differenziato della tiroide "
                  "all’atto PG/2024/0097721. Lo stesso dataset restituisce 0 centri efficaci al 1° gennaio "
                  "2024 e 15 al 30 settembre 2026. Si contano i codici struttura distinti per cui l’intervallo "
                  "comprende la data scelta. La copertura è quella dei materiali del corso."),
        Paragraph('<link href="https://health.rowtech.it/percorsi.html?indicazione=IND0019" color="#1d614d">'
                  'Apri il caso nella dashboard</link>', styles["BodyHealth"]),
    ])
    story += section("5. Ricostruzione e prove", [
        paragraph("Installazione", "SubHealth"),
        paragraph("Seguire README.md con Oracle, Python e i materiali inclusi. Creare le utenze "
                  "distinte, applicare 01_ddl e importare con il runner associato a 02_caricamento. "
                  "Compilare 04_procedure prima dei trigger di 03_trigger; applicare poi le viste "
                  "05_query e concedere la sola lettura. Avviare FastAPI per dashboard, schema e Percorsi."),
        paragraph("Verifiche", "SubHealth"),
        paragraph("La ricostruzione del nucleo ha verificato i conteggi di ciascuna tabella, le query "
                  "delle analisi, la ricerca per marchio/patologia e l’accesso a un PDF originale. "
                  "Una prova a due sessioni ha verificato la serializzazione delle scritture. "
                  "Il piano Oracle della ricerca per struttura, principio e indicazione ha mostrato "
                  "INDEX RANGE SCAN su IX_AUT_RICERCA. Le prove e i dettagli riproducibili sono nella cartella docs." if oracle else summary),
        paragraph("Accesso alle analisi", "SubHealth"),
        paragraph("Il direttore abilitato con MFA consulta soltanto la propria struttura. Il controllo opera nelle API e nel SQL, anche nella scrivania analista. Le mappe delle farmacie e gli studi di ClinicalTrials.gov sono estensioni documentate in docs/PORTALE-CAMPANIA.md."),
        paragraph("Assistente facoltativo", "SubHealth"),
        paragraph("L’assistente usa Qwen, con un catalogo di query visibili. La modalità analista "
                  "genera SQL su viste aggregate, con anteprima, conferma, validazione sintattica, "
                  "bind e account di sola lettura. La sua installazione è distinta da quella del nucleo."),
        paragraph("Materiali e fonti", "SubHealth"),
        table([
            ["Materiale", "Dove trovarlo"],
            ["Traccia e dataset", "data/traccia.pdf e data/materiali/"],
            ["E-R originale e regole", "docs/schema-er-originale.erdplus e docs/progettazione.md"],
            ["DDL, import e query", "sql/, health/import_data.py e scripts/manage.py"],
            ["Dashboard e documentazione", "health/static/, docs/ESAME.md e README.md"],
            ["Evidenze", "docs/qa/consegna-oracle.json e docs/VERIFICHE.md"],
        ], [180, 300]),
    ])
    output = ROOT / "relazione.pdf"
    document = SimpleDocTemplate(
        str(output), pagesize=(210 * mm, 297 * mm),
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm,
        bottomMargin=23 * mm,
        title="Health - Relazione del progetto di Basi di Dati",
        author=args.gruppo,
    )
    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    print(output)


if __name__ == "__main__":
    main()
