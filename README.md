# Health · Progetto di Basi di Dati

**Realizzato da Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.**

Health nasce da una domanda precisa. **A una certa data, quali strutture campane sono autorizzate a prescrivere un farmaco per una determinata indicazione, e da quale atto lo sappiamo?** Per rispondere abbiamo modellato la catena regolatoria insieme ai dati clinici sintetici della traccia, definito le regole per nuove registrazioni e reso consultabili dati, documenti e query in un’interfaccia web.

Progetto universitario di **Basi di Dati** · [Sito](https://health.rowtech.it/) · [Schema E-R](https://health.rowtech.it/schema-er) · [Caso Cabozantinib, IND0019](https://health.rowtech.it/percorsi?indicazione=IND0019) · [API pubblica](https://health.rowtech.it/openapi.json)

## Relazione e presentazione

| Documento | Contenuto |
|---|---|
| [Traccia originale del corso, PDF](docs/traccia-originale.pdf) | Consegna «Healthcare» del prof. Vincenzo Moscato, a.a. 2026/2027. Dataset, requisiti e formato di consegna |
| [Relazione tecnica estesa, PDF](relazione.pdf) | 27 pagine con modello E-R, SQL, ETL, dashboard, benchmark, sicurezza, ricostruzione e collaudo telefonico |
| [Relazione, testo Markdown](docs/relazione/RELAZIONE.md) · [Dizionario SQL e API](docs/relazione/APPENDICI-SQL.md) | Capitoli consultabili su GitHub e inventario di tabelle, vincoli, indici, oggetti Oracle e API |
| [Verifica SQL su Oracle](docs/verifica-sql/README.md) | Piani, equivalenza dei risultati, letture logiche e tempi prima/dopo |
| [Dossier per l’orale, PDF](docs/presentazione/Health-dossier-orale.pdf) | Architettura, Oracle, E-R, SQL, transazioni, monitoraggio, AI, voce e traccia da 12 minuti |
| [Dossier, sorgente Markdown](docs/presentazione/DOSSIER.md) | Testo completo, diagrammi leggibili su GitHub e riferimenti tecnici |
| [Appendici](docs/presentazione/APPENDICI.md) | Colonne e vincoli delle 28 tabelle, indici, inventario SQL e superfici HTTP |
| [Guida tecnica per il gruppo](docs/presentazione/GUIDA-TECNICA-APEX-SSH-CODEX.md) | Oracle e APEX, accesso SSH, ruolo di Codex e comandi di installazione, rilascio e verifica |
| [Laboratorio d’esame](docs/presentazione/LABORATORIO-ORALE.md) | Query da spiegare, casi di concorrenza, dimostrazione dei filtri e piano offline |
| [Copione finale a cinque voci, PDF](docs/presentazione/Health-copione-cinque-voci.pdf) · [Testo Markdown](docs/presentazione/COPIONE-CINQUE-VOCI.md) | Parlato completo, scaletta, demo e ripasso per tutti |
| [Brief copione e studio](docs/presentazione/BRIEF-COPIONE.md) | Istruzioni per prove, slide e materiali di supporto |
| [Brief PowerPoint](docs/presentazione/BRIEF-SLIDE.md) · [Brief video](docs/presentazione/BRIEF-VIDEO.md) | Scaletta delle slide, note tecniche e storyboard per le riprese |
| [Verifiche del 12 dicembre](docs/presentazione/VERIFICA-2026-12-12.md) | Test, collaudo HTTPS, snapshot, audio e misure con perimetro e data |

Il capitolo 9 della relazione spiega come leggere i piani Oracle, collega le modifiche alle misure prima/dopo e chiarisce il perimetro del benchmark. Le [evidenze SQL](docs/verifica-sql/README.md) contengono i piani e i risultati originali.

La relazione descrive autenticazione e privacy nel capitolo 11 e i confini vocali nel capitolo 14. Il capitolo 18 documenta il [canale telefonico facoltativo](deploy/PHONE.md), che consulta le fonti pubbliche del sito per centri, indicazioni, atti, confezioni, ritiro, strutture e studi.

## Il nucleo del progetto

Il modello distingue principio attivo, confezione AIC, indicazione terapeutica, atto regionale e struttura. Una singola autorizzazione lega indicazione e struttura a un atto e a un periodo. Sul lato clinico, un piano lega paziente, medico, struttura e indicazione. Le prescrizioni appartengono a un piano. Le erogazioni aggiungono la confezione, la farmacia, il costo e la quantità. Il significato di un dato si misura a partire dalla grana della sua riga.

Le cardinalità diventano chiavi e nullabilità. La nota testuale di un atto è composta da pagine con chiave **atto e pagina**. La GU può essere condivisa da più determine. Il paziente di una visita si ricava dal piano. L’indicazione determina il principio del piano e dell’autorizzazione. L’associazione tra atti ha due riferimenti verso la stessa tabella perché l’atto nuovo può richiamare o sostituire un precedente.

I vincoli dichiarativi controllano identità, riferimenti e domini. I trigger e il package **HEALTH_RULES** controllano validità temporale, coerenza del piano, prescrizioni, quantità erogate e sostituzioni. Il lock su **WRITE_GUARD** serializza le scritture che possono interferire. L’aggregazione della quantità in un compound trigger avviene a fine istruzione. I dati storici anomali restano documentati e vengono analizzati dalle viste.

## Architettura

Browser **HTML, CSS e JavaScript nativi** → **Apache** → **Uvicorn / FastAPI** → **python-oracledb / Oracle**. Gli upload, il modello testuale e la voce sono elaborati da servizi distinti. La configurazione del progetto richiede Python 3.11 o superiore. L’API sul server è stata verificata con Python 3.12.3.

| Area | Dove leggere il codice |
|---|---|
| Schema, logica e dashboard Oracle | [sql](sql/), [query Python](health/queries.py), [data warehouse](docs/DATA-WAREHOUSE.md) |
| ETL e preparazione ambiente | [importatore](health/import_data.py), [runner Oracle](scripts/manage.py), [setup](scripts/setup.py) |
| API, accessi e persistenza | [FastAPI](health/main.py), [accesso a Oracle](health/db.py), [portale](health/portal/) |
| Interfaccia e modelli E-R | [frontend](health/static/), [E-R](health/static/schema-er-panoramica.svg), [modello semplificato](health/static/schema-er-semplificato.svg) |
| Assistente e voce | [assistente](health/assistant.py), [analista](health/analyst.py), [API voce](health/voice.py), [worker](scripts/voice_worker.py) |
| Isolamento, ripristino e verifica | [deployment](deploy/), [concorrenza e recovery](docs/affidabilita.md), [test](tests/) |

### Dati e qualità

La traccia ha 17 CSV e documenti originari. Il caricatore normalizza, deduplica e gestisce i riferimenti senza assegnare codici a fonti ambigue. La copia delle righe di origine è tracciata da SOURCE_ROW e le anomalie da DATA_ISSUE. L’impronta delle sorgenti identifica il caricamento. Un errore DML annulla la transazione. Oracle gestisce il DDL separatamente. La sequenza effettiva è **DDL → caricamento → package → trigger → viste**.

Il data mart **HEALTH_DW** ha fatti separati per piano ed erogazione, dimensioni condivise e refresh giornaliero. Le statistiche per pazienti distinti e spesa media restano definite sul periodo pertinente. Le erogazioni orfane conservano spesa e quantità e sono trattate coerentemente nei denominatori. L’interfaccia dei percorsi distingue evidenze EMA/UE/AIFA/GU, autorizzazioni regionali e registri. La ricerca Farmacie distingue centro prescrittore, sportello documentato e osservazione di disponibilità.

### Assistente, determinismo e voce

Qwen3 4B è un interprete preaddestrato eseguito con Ollama. Prima di chiamarlo, l’applicazione riconosce le domande previste e date esplicite con regole locali. Domande come «Quali centri sono autorizzati per cabozantinib al 01/01/2024?» passano direttamente all’interrogazione Oracle. I dati vengono ricalcolati sul periodo richiesto. Per una domanda libera, Qwen restituisce un’azione JSON tipizzata. L’analista avanzato ha un flusso separato con SQLGlot, anteprima, conferma firmata, scope e account in sola lettura.

La dettatura usa Whisper Small tramite faster-whisper. La lettura usa Qwen3-TTS Base 1.7B, condizionato a inferenza da un riferimento autorizzato. Il gruppo ha sviluppato l’integrazione e i controlli, senza riaddestrare i modelli. La risposta pronta e il WAV pronto possono avere tempi molto diversi. La relazione distingue i tempi del worker web, delle callback telefoniche e del download audio. Il telefono è raggiungibile attraverso il collegamento Chiama Health nella homepage e usa Luca di ElevenLabs, con Bianca Neural di ripiego. Le risposte sono ricavate dalle fonti pubbliche prima di riusare una clip già pronta.

## Avvio in locale

Prerequisiti: Python 3.11+, Oracle Database Free o distribuzione Oracle compatibile per il percorso completo. Per il container usare Docker o Podman con Compose. Il frontend non richiede Node per funzionare.

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.lock
    pip install --no-deps -e .

Per aprire le pagine e il catalogo farmacie senza importare il dataset:

    uvicorn health.main:app --host 127.0.0.1 --port 8000

Aprire [home locale](http://127.0.0.1:8000), [E-R locale](http://127.0.0.1:8000/schema-er) e [liveness](http://127.0.0.1:8000/api/health). Gli endpoint Oracle richiedono un’istanza pronta. Per l’installazione completa procurarsi l’archivio della traccia fornito dal corso:

    python scripts/manage.py prepare --archive /percorso/Health.zip
    python scripts/manage.py profile
    python scripts/setup.py env
    docker compose --env-file .env up -d oracle
    docker compose --env-file .env ps
    python scripts/setup.py users
    python scripts/manage.py init
    python scripts/manage.py install
    python scripts/setup.py read-grants
    python scripts/manage.py verify

Il comando users agisce sulla PDB configurata. Attendere la readiness del container prima di installare. Su un Oracle esistente impostare DSN e account locali in .env. Usare uno schema vuoto per il DDL. Non trasferire al runtime web le credenziali di manutenzione. Dopo l’installazione, l’API può essere avviata con **HEALTH_COURSE_LOCAL_ANALYTICS=1** per mostrare la dashboard didattica.

Per testare il clone senza l’archivio della traccia:

    python -m pytest -q -m 'not oracle' --ignore=tests/test_import.py

Nel clone sono passati **219 test**. Con i materiali della traccia già estratti, nel workspace sono passati **234 test non Oracle**. I casi Oracle richiedono un’istanza di test dedicata. Per i dettagli su prove storiche, dati e worker consultare [verifiche](docs/presentazione/VERIFICA-2026-12-12.md) e [deployment](deploy/README.md).

## Dati e perimetro di consegna

Il repository contiene il codice, le figure, gli script, il catalogo pubblico elaborato e i documenti del progetto. La [traccia originale del corso](docs/traccia-originale.pdf) è disponibile in PDF. L’archivio con i CSV e gli atti si aggiunge localmente seguendo [data/README.md](data/README.md). Le chiavi, gli export della produzione, gli audio e i riferimenti vocali privati restano negli ambienti di origine. I dati clinici per la dimostrazione sono sintetici. Gli sportelli documentati non rappresentano giacenze effettive.

## Licenza

Il codice e la documentazione originali di Health sono distribuiti con [licenza MIT](LICENSE). I dati e i materiali di terze parti seguono le condizioni delle rispettive fonti. Il carattere Bricolage Grotesque è distribuito con [SIL Open Font License 1.1](health/static/BricolageGrotesque-OFL.txt).
