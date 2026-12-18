# Progettazione dell’Atlante del farmaco

## Perimetro e matrice dei requisiti

| Requisito del PDF | Implementazione |
|---|---|
| Modello concettuale, logico e fisico Oracle | Questo documento e sql/01_ddl.sql |
| Popolamento dei 17 file | health/import_data.py e scripts/manage.py |
| Query, viste, stored procedure e trigger | sql/03_trigger.sql, sql/04_procedure.sql, sql/05_query.sql |
| Sei analisi statistiche | health/queries.py, API FastAPI, dashboard |
| Percorso regolatorio per indicazione | health/medicine_path.py, viste v_percorso_* e pagina Percorsi |
| Indici e concorrenza | Indici DDL, guardia transazionale e test Oracle a due sessioni |
| Backup, recovery, replica | docs/affidabilita.md |
| Relazione PDF e ricostruzione | scripts/report.py, README e scripts/package.py |

Il nome del gruppo è ancora da inserire. Questo documento descrive il nucleo del corso; LLM e portale sono implementati separatamente in health/ e sql/extra e documentati nel brief e nelle evidenze. Il PDF ammette qualsiasi distribuzione Oracle. Sul server è in uso Oracle Free 26ai, immagine fissata per digest; il compose locale resta configurabile.

## Modello concettuale

Il diagramma E-R del gruppo, con tutte le cardinalità, è consultabile nella [pagina dello schema](https://health.rowtech.it/schema-er.html). Le [note di modellazione](schema-er.md) documentano la corrispondenza con il DDL e le scelte concettuali.

Il principio attivo ha medicinali e confezioni AIC. Le procedure UE appartengono ai medicinali. Una determina è associata a uno o più medicinali tramite determina_farmaco; nello schema fisico questo minimo descrive i dati, mentre la FK controlla l’esistenza dei genitori. Il riferimento a una pubblicazione in GU è facoltativo. L'atto regionale recepisce una determina e si collega ad altri atti tramite richiamo o sostituzione. L'autorizzazione associa atto, struttura, principio e indicazione in un intervallo. Le indicazioni hanno eventualmente un registro e le strutture hanno abilitazioni al registro.

Il medico appartiene alla struttura e può essere abilitato a più registri. Il paziente ha diagnosi e piani emessi da un medico. Dal piano derivano prescrizioni ed erogazioni. Le visite appartengono al piano e al paziente. Ogni visita fornita ha una nota clinica. Source_row conserva le fonti originali e data_issue le anomalie.

Il seguente diagramma riassume il modello relazionale implementato. Le FK e la loro nullabilità si verificano nel DDL.

```mermaid
erDiagram
    PRINCIPIO_ATTIVO ||--o{ MEDICINALE : identifica
    MEDICINALE ||--o{ CONFEZIONE : offre
    MEDICINALE ||--o{ AUTORIZZAZIONE_UE : ha
    DETERMINA ||--|{ DETERMINA_FARMACO : riguarda
    MEDICINALE ||--o{ DETERMINA_FARMACO : compare
    PUBBLICAZIONE_GU o|--o{ DETERMINA : pubblica
    DETERMINA o|--o{ ATTO : recepita
    ATTO ||--o{ ATTO_RELAZIONE : collega
    ATTO ||--o{ AUTORIZZAZIONE : istituisce
    STRUTTURA o|--o{ AUTORIZZAZIONE : riceve
    INDICAZIONE ||--o{ AUTORIZZAZIONE : delimita
    REGISTRO o|--o{ INDICAZIONE : monitora
    REGISTRO ||--o{ ABILITAZIONE_REGISTRO : abilita
    STRUTTURA o|--o{ ABILITAZIONE_REGISTRO : ha
    STRUTTURA ||--o{ MEDICO : impiega
    MEDICO ||--o{ MEDICO_REGISTRO : abilitato
    REGISTRO ||--o{ MEDICO_REGISTRO : collega
    PAZIENTE ||--o{ DIAGNOSI : riceve
    PAZIENTE ||--o{ PIANO : segue
    MEDICO ||--o{ PIANO : emette
    STRUTTURA ||--o{ PIANO : ospita
    INDICAZIONE ||--o{ PIANO : tratta
    PIANO ||--o{ PRESCRIZIONE : genera
    PRESCRIZIONE o|--o{ EROGAZIONE : evasa
    CONFEZIONE ||--o{ EROGAZIONE : distribuita
    PIANO ||--o{ VISITA : monitorato
    VISITA ||--o| NOTA_CLINICA : descritta
```

## Scelte logiche e integrazione

- Identificativi tecnici per determine e atti. Il numero 35/2024 ha due date, confermate dai PDF ABECMA e OPZELURA. Il collegamento ambiguo viene risolto solo con il medicinale nel contesto dell'atto. Se l'evidenza non basta, resta nullo e si registra l'anomalia.
- Si deduplicano le determine per numero, data, tipo, esito e GU e si usa una relazione determina_farmaco. Il nome medicinale viene normalizzato insieme al principio attivo, evitando unioni basate sul solo marchio.
- Le pubblicazioni GU sono separate. Il codice AIC resta una stringa per preservare zeri e suffissi.
- Gli atti senza protocollo ricevono un ID tecnico e mantengono il percorso originale. I riferimenti a protocolli esterni generano record esplicitamente marcati come esterni, con data sconosciuta.
- Le denominazioni di fonte restano nelle autorizzazioni e nelle abilitazioni. I codici struttura mancanti non vengono assegnati con confronti approssimativi.
- Il campo multiplo dei registri medico diventa una relazione. Le date accettano solo quattro formati espliciti.
- Le sei erogazioni duplicate vengono rimosse dal modello integrato e conservate come righe originali con anomalia. Otto erogazioni orfane hanno FK nulla e riferimento sorgente conservato.
- Le date di inizio e fine sono INCLUSIVE, coerentemente con il controllo del dataset svolto in analisi. La sostituzione chiude il vecchio periodo al giorno precedente il subentro.
- Le quindici relazioni tra atti del CSV sono importate con completa=0. La sostituzione totale va verificata prima di attivarla: i PDF possono limitare l'aggiornamento a un ambito specifico. La procedura operativa completa=1 dimostra il comportamento automatico richiesto dalla traccia su una sostituzione totale.
- Si conserva sia il valore testuale sia quello numerico delle visite. Nessuna media combina scale cliniche diverse.
- Non sono stati inventati fatti regolatori o date di abilitazione. I dati sintetici aggiuntivi della suite Oracle servono ai casi di test e vengono annullati con rollback.

## Regole operative

1. Il medico e il piano devono appartenere alla stessa struttura. Indicazione e piano devono riferirsi allo stesso principio.
2. Il piano richiede un'autorizzazione verificata alla data di emissione.
3. Una nuova prescrizione richiede piano valido, autorizzazione all'emissione e autorizzazione alla data della prescrizione.
4. Una nuova erogazione richiede prescrizione esistente, data coerente, piano valido e autorizzazione alla data. La confezione deve avere lo stesso principio. Un compound trigger controlla il totale delle confezioni evitando il problema della tabella mutante.
5. Una sostituzione totale verificata chiude atomicamente le autorizzazioni del vecchio atto. Un richiamo conserva soltanto il legame documentale.
6. Un piano già prescritto e una prescrizione già erogata richiedono nuove registrazioni invece di modifiche retroattive che invalidino i figli.
7. La transazione è committata dal chiamante. Le procedure non eseguono commit autonomi.

## Indicatori e limiti interpretativi

I pazienti in terapia sono persone distinte con almeno un piano emesso e non scaduto alla data finale, incluse le eventuali anomalie storiche. La conformità è mostrata separatamente. Il conteggio non prova che il paziente abbia assunto materialmente il farmaco.

La spesa media per paziente usa gli assistiti con erogazioni nel periodo. Il numero dei pazienti attivi alla data finale ha un denominatore diverso. Il totale della spesa mantiene le erogazioni non conformi. Le orfane restano attribuibili al farmaco tramite AIC ma non alla ASL, struttura o area clinica del piano.

La conformità delle erogazioni considera piano alla data, autorizzazione all'emissione e autorizzazione alla dispensazione. I singoli motivi possono sovrapporsi. Il tasso complessivo conta una volta l'evento. Il KPI è più restrittivo del solo controllo di validità all'emissione.

Il ritardo di recepimento conta coppie determina-atto distinte per area, escludendo le date negative dall'aggregato e mostrandole nel controllo qualità. Un principio associato a più aree può comparire in ciascuna area, quindi le osservazioni delle aree non sono additive.

Il confronto AIFA usa coppie struttura-registro. Le abilitazioni senza data sono ignote se nessun'altra evidenza dimostra l'abilitazione alla data. Le indicazioni senza registro non richiedono una corrispondenza artificiale. I riferimenti privi di codice struttura restano fuori dal confronto nominativo e sono esposti nel registro anomalie.

## Accesso e interfaccia

L'account web ha SELECT sugli oggetti necessari. Non ha EXECUTE sul package operativo né privilegi di scrittura. Le query dinamiche variano solo per scelte interne enumerate, i valori utente sono bind Oracle. Il collegamento ai PDF usa un ID atto e verifica che il percorso risolto resti sotto la directory dei materiali.

La UI è ispirata al riferimento Photon Health approvato, con filtri, tabelle paginabili e grafici SVG affiancati ai valori. Gestisce database indisponibile, nessun risultato e filtri non validi. Non introduce dipendenze frontend.
