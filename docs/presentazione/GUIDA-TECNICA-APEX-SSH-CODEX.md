# Health · Oracle, APEX, SSH e Codex

## La risposta da saper dare in 45 secondi

> La base dati di Health è Oracle Database. Abbiamo progettato lo schema E‑R, l’abbiamo tradotto in tabelle, vincoli e indici Oracle e abbiamo scritto SQL e PL/SQL per controllare le operazioni. Il sito è un’applicazione web con HTML, CSS e JavaScript, servita da Apache e collegata a un backend Python con FastAPI. Python interroga Oracle via python-oracledb. Non abbiamo usato Oracle APEX per costruire il sito. SSH ci ha dato accesso al server per pubblicare i file o lanciare strumenti di manutenzione. Oracle esegue le istruzioni che creano oggetti o modificano righe. Abbiamo usato Codex per assisterci con codice, comandi, rilascio e verifiche. Per l’assistente di Health abbiamo integrato un modello preaddestrato.

## 1. Quale tecnologia fa cosa?

| Termine | La sua funzione | Esempio in Health |
|---|---|---|
| Oracle Database | Motore relazionale. Conserva tabelle, applica vincoli, gestisce transazioni ed esegue SQL e PL/SQL | Gestisce autorizzazioni, piani, prescrizioni ed erogazioni |
| Oracle APEX | Piattaforma Oracle per costruire applicazioni web in modalità low-code | Health usa HTML/CSS/JavaScript e FastAPI per le pagine e la dashboard. La traccia richiede Oracle e la consegna di codice o export delle dashboard |
| E‑R | Modello concettuale, con entità, relazioni, attributi e cardinalità | Un paziente può avere più piani. Ogni piano appartiene a un paziente |
| DDL e DML | Istruzioni SQL per la struttura e per le righe | Il DDL crea PIANO. Il caricatore esegue DML per inserirvi i dati elaborati |
| PL/SQL | Linguaggio procedurale eseguito da Oracle | Il package HEALTH_RULES e i trigger applicano regole che coinvolgono più date o tabelle |
| python-oracledb | Driver che apre una connessione Oracle, invia SQL e legge il risultato | Il caricatore usa un cursore per eseguire il DDL. FastAPI usa il driver per leggere dati e viste |
| FastAPI e Uvicorn | Framework dell’API e server che esegue l’applicazione Python | GET /api/percorsi/IND0019 restituisce JSON |
| Apache e browser | Apache serve file web e inoltra le richieste API. Il browser esegue JavaScript e mostra il risultato | La pagina Percorsi rende leggibili atti, date e strutture |
| SSH | Accesso remoto alla shell del server per eseguire comandi autorizzati | Copiare un file del sito, controllare un servizio o lanciare uno script Python sul server |
| Git, GitHub e Codex | Git versiona i file, GitHub ospita la repo, Codex assiste nello sviluppo e può usare strumenti autorizzati | Una modifica SQL può essere versionata prima di essere applicata a un database |

Riferimenti: [traccia originale](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/docs/traccia-originale.pdf), [README](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati), [Oracle APEX](https://docs.oracle.com/en/database/oracle/apex/26.2/htmdb/understanding-oracle-apex.html), [esecuzione SQL con il driver](https://python-oracledb.readthedocs.io/en/latest/user_guide/sql_execution.html).

## 2. Cosa avviene quando apro una pagina?

```mermaid
flowchart LR
    A["Browser · Percorsi"] -->|richiesta HTTPS| B["Apache"]
    B -->|richiesta API| C["Uvicorn / FastAPI"]
    C -->|SQL tramite python-oracledb| D["Oracle"]
    D -->|righe| C
    C -->|JSON via Apache| A
```

1. Il browser riceve i file HTML, CSS e JavaScript.
2. Quando selezioni IND0019 e una data, JavaScript richiede il dettaglio all’API. FastAPI riceve il codice e valida il parametro data.
3. Il backend usa il codice dell’indicazione per individuare il principio e interrogare le evidenze europee, italiane e regionali. Oracle esegue le query. I valori della richiesta passano come parametri separati dall’istruzione SQL.
4. Python classifica i riscontri, deduplica i codici struttura pertinenti e prepara il JSON. JavaScript usa quei dati per aggiornare la pagina.

Codice: [route FastAPI](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/main.py), [logica del percorso](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/medicine_path.py), [driver nell’app](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/db.py), [frontend](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/static/percorsi.js).

## 3. Come abbiamo creato e popolato la base dati?

Questi sono i **comandi di ricostruzione documentati**. Si eseguono dalla radice della repo, in ambiente didattico, con l’archivio della traccia e un Oracle dedicato.

```bash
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
```

- **prepare** estrae traccia e dataset sul filesystem. **profile** analizza e trasforma i CSV in Python e produce un rapporto. Questi due passi non scrivono tabelle Oracle.
- **setup.py env** prepara la configurazione locale. **docker compose … up -d oracle** avvia il motore nel caso dell’installazione con container. **users** crea gli utenti Oracle con privilegi distinti. Si aspetta che Oracle sia disponibile prima di installare.
- **manage.py init** apre una sessione Oracle come proprietario dello schema ed esegue **01_ddl.sql**. Richiede uno schema vuoto. Il container avvia il motore. Il DDL crea le tabelle e gli altri oggetti del nucleo.
- **manage.py install** carica in Oracle i dati trasformati dai CSV, compila il package di **04_procedure.sql**, i trigger di **03_trigger.sql** e le viste di **05_query.sql** e **06_viste_percorso.sql**. Il package precede i trigger che lo richiamano. Lo storico viene caricato prima dei trigger operativi. **02_caricamento.sql** descrive il caricamento e contiene verifiche.
- Il caricatore chiama **executemany()** a blocchi per gli INSERT. Fa commit al termine e rollback se quella transazione di caricamento fallisce. Il DDL Oracle ha commit impliciti, quindi l’intera installazione non è una sola transazione annullabile. Un’impronta SHA‑256 identifica il dataset. Il runner rifiuta la sovrascrittura con un dataset differente.
- **read-grants** concede al lettore accesso SELECT sugli oggetti previsti e configura i sinonimi. Il lettore ordinario dell’API è distinto dal proprietario che installa. Le funzioni applicative che scrivono usano account dedicati.
- **verify** controlla compilazione, conteggi e trigger attivi. I test su Oracle verificano anche il comportamento delle regole. Uno schema che compila non dimostra da solo che ogni regola produca il risultato voluto.

**Esempio da dire al professore.** «Per creare la tabella PIANO abbiamo scritto il DDL. Il runner Python ha aperto una sessione via python-oracledb, ha passato lo statement al cursore e Oracle ha creato l’oggetto. Per popolarla, il caricatore ha letto i CSV e inserito le righe con bind ed executemany. Ciò che cambia il database è l’esecuzione di quelle istruzioni sulla connessione Oracle.»

Fonti: [runner](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/scripts/manage.py), [DDL](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/sql/01_ddl.sql), [caricatore](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/import_data.py), [setup utenti](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/scripts/setup.py).

## 4. Che cosa abbiamo fatto entrando in SSH?

Dire «abbiamo modificato il database in SSH» lascia fuori il passaggio decisivo. Dite quale attività avete svolto dopo l’accesso.

| Intervento | Effetto reale |
|---|---|
| Copiare HTML o JavaScript nella directory servita | Cambia il codice che arriva al browser |
| Modificare le regole di riscrittura del sito | Cambiano gli URL serviti e i reindirizzamenti. È un intervento web |
| Copiare una versione di assistant.py e riavviare health-api | Il nuovo processo Python carica il codice |
| Aggiornare farmacie-ritiro-campania.json | Cambia il dataset applicativo degli sportelli, letto da Python e tenuto in cache. Il rilascio dei collegamenti AIC–sportello ha usato questo percorso |
| Eseguire SQL o uno script Python collegato a Oracle | Oracle cambia struttura o righe secondo lo statement, l’account e la transazione |
| Importare il catalogo pubblico AIFA con lo script dedicato | È un flusso distinto dagli sportelli JSON. Lo script usa MERGE e INSERT per le tabelle del catalogo Oracle |

### Comandi realmente usati da Codex durante gli interventi

- **sha256sum** sul server e **shasum -a 256** in locale per confrontare file prima e dopo il rilascio. **mkdir** per acquisire il lock di modifica, **cp -p** per una copia privata, **install -m** e **mv -T** per sostituire i file con permessi controllati.
- **node --check** per controllare la sintassi JavaScript durante il rilascio degli URL senza .html. Node qui era uno strumento di verifica. Il sito usa JavaScript nativo nel browser.
- **systemctl restart health-api.service** e **systemctl is-active health-api.service** per attivare e controllare il backend con le nuove regole deterministiche. **systemctl start health-voice-isolated.socket** ha ripristinato l’accesso al worker vocale in un intervento distinto.
- **curl** e richieste HTTPS in Python per collaudare pagine, redirect, API e risultati. **python -m pytest** per le prove locali. «Il processo è attivo» e «la funzione restituisce il risultato atteso» sono verifiche differenti.
- **git add**, **git commit** e **git push origin main** per versionare e pubblicare i materiali della repo. L’installazione del codice sul server e la migrazione Oracle hanno i propri passaggi.

Fonti: [rilascio e servizi](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/tree/main/deploy), [riscontri del 12 dicembre](VERIFICA-2026-12-12.md), [lettura degli sportelli](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/pharmacy_pickup.py), [importazione del catalogo AIFA in Oracle](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/scripts/install_catalogo_farmaci.py).

## 5. Che cosa abbiamo fatto con Codex e con l’LLM?

**Codex** è lo strumento che ci ha assistito durante il lavoro. Può leggere il repository, proporre modifiche, eseguire comandi autorizzati sul terminale e aiutarci a collaudare. Per l’orale mostrare il file, il comando che lo usa, il risultato e il controllo. Se un comando è documentato come istruzione di installazione, presentarlo come procedura di ricostruzione. Attribuire al gruppo le scelte e i contributi effettivi.

**Qwen3 4B** è il modello testuale integrato in Health, eseguito tramite Ollama. Il gruppo ha realizzato l’integrazione applicativa: configurazione del runtime, gateway, prompt, schema JSON dell’azione, regole deterministiche, permessi, query, interfaccia e test. I CSV sono fonti importate in Oracle. Non sono stati usati per addestrare o fare fine-tuning del modello. Dire **«abbiamo configurato e integrato l’assistente»**.

- Sulle **domande riconosciute**, Python normalizza il testo, applica una regola, ricava eventuali filtri temporali e usa SQL predefinito. Il risultato viene riletto in Oracle. L’API indica **catalogo_locale**.
- Sulle **domande libere**, il modello locale propone un’azione JSON tipizzata, per esempio intenzione, principio, date e raggruppamento. L’applicazione valida l’azione, applica i permessi e sceglie la query. Il fallback esterno è un’opzione separata e soggetta a consenso e limiti.
- L’**analista SQL avanzato** è un percorso specifico. Può proporre una SELECT, che viene mostrata, controllata, limitata e autorizzata prima di eseguirla con un account in sola lettura.
- La **voce** è separata. Whisper trascrive, l’assistente produce testo, Qwen3-TTS lo sintetizza usando un riferimento autorizzato. Avviare il socket vocale riattiva il trasporto verso il worker. L’audio dalla cache ha tempi diversi da una nuova sintesi.

### Comandi e prove da citare per l’assistente

`python -m pytest -q tests/test_quick_catalog.py tests/test_assistant.py` verifica il percorso rapido, il rispetto dei filtri e la compatibilità con quello libero. In produzione, dopo il rilascio, abbiamo interrogato `POST /api/assistant/ask` via HTTPS con fallback disabilitato e verificato provider, data, SQL e numero di righe. Le quattro prove del 12 dicembre hanno restituito il percorso deterministico. Per spiegare la prestazione si cita il tempo della richiesta completa e il fatto che il modello è stato saltato, senza dedurre un benchmark Qwen da quei campioni.

Fonti: [assistente](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/assistant.py), [analista](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/analyst.py), [modello e gateway](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/deploy/LLM.md), [voce](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/deploy/VOICE.md).

## 6. Mini prova d’orale

1. **«Perché non avete usato APEX?»** La consegna richiede Oracle come DBMS e una dashboard. Abbiamo realizzato la dashboard con un frontend web e un’API Python che interroga Oracle. Aprire il JavaScript e il backend, poi mostrare le tabelle Oracle.
2. **«Quando fate push su GitHub avete cambiato il database?»** GitHub riceve i file. Il database cambia quando il DDL o il DML viene eseguito contro una sessione Oracle. Fare l’esempio della tabella PIANO.
3. **«Perché un trigger se esiste già una chiave esterna?»** Una FK garantisce il riferimento. La prescrizione richiede anche un piano valido e l’autorizzazione alla data. Per le quantità, il trigger composto verifica l’aggregato dopo l’istruzione. La guardia serializza scritture che possono interferire.
4. **«Come posso vedere che l’app interroga dati reali del progetto?»** Aprire [Percorsi](https://health.rowtech.it/percorsi?indicazione=IND0019) e [l’API di dettaglio](https://health.rowtech.it/api/percorsi/IND0019?al=2026-09-30). Cambiare data e distinguere ciò che si legge dalla fonte da ciò che è stato riconciliato. Le 19 sedi nell’atto e i 15 centri riconciliati del collaudo hanno perimetri diversi.
5. **«Il modello ha imparato dai farmaci?»** I dati arrivano da Oracle. Il modello si usa per interpretare alcune richieste. Possiamo mostrare una domanda standard che produce un risultato anche saltando il modello.
6. **«Che cosa ha fatto Codex?»** Portare un esempio reale e descrivere l’azione: preparazione della patch, esecuzione del comando, risultato del test. Poi spiegare perché l’intervento aveva senso e che cosa abbiamo controllato.

Per ripassare: [dossier](DOSSIER.md) · [appendici SQL](APPENDICI.md) · [laboratorio](LABORATORIO-ORALE.md).

## 7. Due richieste da mostrare senza accesso al server

```bash
curl -fsS 'https://health.rowtech.it/api/percorsi/IND0019?al=2024-01-01'
curl -fsS 'https://health.rowtech.it/api/percorsi/IND0019?al=2026-09-30'
```

Per estrarre solo i campi usati nel confronto si può aggiungere **| jq '{al, centri_efficaci, centri_documentati, esito_regionale}'** a entrambe le righe. Nella verifica del 14 dicembre il primo caso ha restituito 0 centri efficaci e 0 documentati. Il secondo ha restituito 15 e 15. Il comando usa l’API pubblica in lettura. Il codice del server sceglie la query e Oracle la esegue. È un modo semplice per mostrare tre passaggi senza dover accedere con SSH o conoscere le credenziali Oracle.
