# Atlante del farmaco · Progetto di Basi di Dati

## Come raccontare l’Atlante del farmaco
**Una domanda concreta.** A una certa data, quale struttura campana può prescrivere un principio attivo per una specifica indicazione, in base a quale atto e con quali conseguenze per piani, prescrizioni ed erogazioni? Il progetto traduce questa domanda in un modello relazionale, query riproducibili, documenti navigabili e una dimostrazione web.

**Realizzato da.** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello

**Percorso rapido.** Per un orale da 12 minuti, leggere l’ultimo capitolo e poi seguire il caso Cabozantinib. Per domande tecniche, consultare il dizionario delle tabelle, i trigger e la distinzione tra modello, motore Oracle, API e interfaccia. Per ricostruire il progetto, partire dal README.

**Stato delle evidenze.** Il 12 dicembre 2026 la pagina E-R pubblica mostrava le tre viste, la verifica applicativa e la readiness Oracle rispondevano, il data mart esponeva uno snapshot completato alle 03:00 circa, ora italiana. Sono verifiche datate. Vincoli e oggetti descritti più avanti provengono dal DDL pubblicato e confrontato con i sorgenti. L’account lettore ha confermato nel dizionario Oracle le colonne di AUTORIZZAZIONE, senza un censimento completo degli oggetti a cui quell’account non accede.

## 1 · Dominio, requisiti e perimetro
La traccia unisce due problemi. Il primo è regolatorio: ricostruire gli atti che autorizzano un impiego, le strutture destinatarie, la validità temporale e il rapporto con i registri AIFA. Il secondo è clinico-amministrativo: rappresentare diagnosi, piani, prescrizioni, erogazioni, visite e farmacie, poi misurare spesa, attività e conformità. La chiave concettuale è l’indicazione. Uno stesso principio può ricorrere in indicazioni diverse, con atti, criteri e centri differenti.

Abbiamo separato il progetto di Basi di Dati dalle estensioni della piattaforma. La consegna comprende E-R, schema relazionale, caricatore, SQL, PL/SQL, dashboard e verifiche. Il sito aggiunge account, ritiro farmaci, studi in sviluppo, documenti, workflow redazionale, assistente e voce. Il nucleo gira con Oracle e Python anche senza LLM. I dati clinici di esercitazione sono sintetici. Il progetto non è collegato al Fascicolo Sanitario Elettronico e non sostituisce la verifica istituzionale dei servizi.

### Sei concetti che il professore può chiedere
- **Principio attivo** identifica la sostanza a cui si riferisce l’indicazione. Il codice ATC è una classificazione, non l’identificativo della singola confezione.
- **Nome commerciale** aiuta a trovare il medicinale. Nel DDL corrente compare come attributo nelle relazioni che lo richiedono. “Cabometyx” e “cabozantinib” rispondono a domande diverse.
- **AIC** è usato nel catalogo come codice testuale della confezione. È importante mantenere gli zeri iniziali e distinguere dosaggi, forme e dimensioni di confezione.
- **Indicazione** collega un impiego clinico al suo principio e, se presente, al registro. Una ricerca senza indicazione può riunire percorsi regolatori differenti.
- **Autorizzazione regionale e abilitazione AIFA** sono evidenze con origine e ambito diversi. Il confronto espone intersezione e differenze quando i dati sono confrontabili.
- **Ritiro, prescrizione e giacenza** sono tre affermazioni differenti. La farmacia indicata da un protocollo è un punto di consegna documentato. Un centro prescrittore emette il piano. Una giacenza richiede una rilevazione di disponibilità distinta.

## 2 · Architettura e responsabilità

```mermaid
flowchart LR
A["Browser · HTML CSS JavaScript"]
B["Apache · pagina e HTTPS"]
C["FastAPI / Uvicorn"]
D["Oracle · SQL e PL/SQL"]
A --> B --> C --> D
```

Il browser scarica HTML, CSS, JavaScript e diagrammi SVG. Apache serve i file del sito e instrada le API verso Uvicorn. Uvicorn esegue l’app ASGI FastAPI. FastAPI valida parametri, applica il perimetro dell’account e invoca query e transazioni con il driver python-oracledb. Il database applica vincoli, mantiene lo storico e restituisce record. Il browser riceve JSON e aggiorna grafici, tabelle e filtri.

### Tecnologie e ragioni della scelta
- **Python** organizza API, caricamento, integrazione e worker. Il progetto dichiara Python ≥ 3.11. L’ambiente API letto sul server riportava 3.12.3.
- **FastAPI, Starlette e Pydantic** coprono routing ASGI, richieste e risposte, dipendenze per gli accessi, contratti tipizzati e documentazione OpenAPI. Il progetto ha un profilo pubblico dello schema API. Il codice di backend resta il riferimento per i percorsi autenticati.
- **Uvicorn** riceve HTTP e avvia l’app ASGI. Python esegue la logica di servizio, Oracle esegue la logica SQL e i trigger. Il numero di processi e la concorrenza dei modelli sono decisioni distinte.
- **python-oracledb** offre connessioni, cursori, pool e bind. SQLGlot analizza in dialetto Oracle il sottoinsieme SQL dell’analista. Cryptography, PyOTP e qrcode supportano cifratura e MFA, pypdf ispeziona documenti, pytest e httpx supportano i test.
- **Oracle Database Free 26ai** è l’edizione riportata dalla documentazione di deployment per il server. La prova di ricostruzione della revisione è documentata anche su Oracle XE 21c. Il compose locale permette di fissare l’immagine e configura un volume persistente.
- **HTML, CSS e JavaScript nativi** compongono il frontend. Non serve una compilazione Node per avviare il sito. Il browser esegue fetch, controlli di input, gestione del DOM, filtri, grafici e audio. Le figure E-R sono asset SVG, con zoom e scorrimento controllati dal browser.

### Struttura dei sorgenti
- `health/main.py` collega router e middleware, readiness, pagine e query principali. `health/db.py` e `health/config.py` incapsulano accesso e configurazione.
- `health/import_data.py` trasforma i CSV. `scripts/manage.py` ordina l’installazione. `sql/` contiene vincoli, package, trigger, viste e moduli facoltativi.
- `health/portal/` raccoglie identità, ruoli, deleghe, documenti, revisione e pubblicazioni. `health/assistant.py`, `health/analyst.py` e `health/voice.py` separano interpretazione, analisi e audio.
- `health/static/` contiene le pagine e gli asset. `deploy/` descrive worker, socket e procedure di esercizio. `tests/` verifica contratti Python e Oracle.

## 3 · Interfaccia e demo web
### Pagine da conoscere
- **Home** introduce il caso d’uso e porta a fonti, autorizzazioni e componenti del progetto.
- **Schema E-R** offre panoramica, completo e semplificato, il percorso regolatorio e quello clinico, poi il relazionale con PK/FK e DDL consultabile.
- **Percorsi** cerca un’indicazione o un farmaco, mostra le evidenze europee e nazionali, gli atti regionali, i centri efficaci a una data e il documento fonte.
- **Farmacie** offre ricerca specialistica, dati della confezione, sportelli e centri con ruoli distinti, più eventuali osservazioni di disponibilità.
- **Ricerca** riguarda gli studi e i medicinali in sviluppo. Lo stato di uno studio e l’eventuale centro di sperimentazione costituiscono un percorso diverso dal ritiro di una terapia.
- **Workspace** copre funzioni personali e professionali. **Analisi** presenta dashboard aggregate con filtri e autorizzazioni. URL puliti come /schema-er e /percorsi sono supportati da riscrittura locale Apache. I collegamenti storici con .html reindirizzano preservando i parametri.

Gli asset collegati portano versioni basate su hash nei riferimenti principali. Quando cambia uno script, la nuova query string aiuta il browser a distinguere la nuova risorsa dalla precedente. L’HTML usa no-cache. L’indice attivo del menu riconosce percorso e frammento. Il form invia parametri alla API, la query usa bind e il risultato rappresenta la fotografia disponibile nel database.

### Cabozantinib da mostrare al professore
Aprire https://health.rowtech.it/percorsi?indicazione=IND0019 e scegliere una data. Spiegare prima il ruolo del fascicolo EMA e della decisione UE, poi quello della determina AIFA e della GU, infine l’atto regionale con l’elenco delle sedi. Usare il codice dell’indicazione per il collegamento. Il nome del farmaco da solo allargherebbe il risultato oltre la domanda.

Il caso è anche un esempio di qualità del dato. L’atto PG/2024/0097721, pagina 2, elenca 19 sedi. Le note di Andrea documentano 16 righe del CSV e 15 centri riconciliati, confermati dall’assistente pubblico al 30 settembre 2026. Una riga Vanvitelli è priva di codice, Giugliano manca, Piedimonte compare accorpato a Sessa Aurunca e Loreto Nuovo è accorpato all’Ospedale del Mare. La correzione proposta va accompagnata dalla verifica delle anagrafiche prima della ricarica. Il numero da dire durante l’esame deve specificare la data e se ci si riferisce al PDF o all’API.

## 4 · E-R, modello relazionale e normalizzazione
### Le tre viste del diagramma
La panoramica e il diagramma completo hanno 19 entità e 28 relazioni. La prima rappresenta entità, relazioni e cardinalità. Il completo mostra anche gli attributi. Il semplificato riformula l’attributo multivalore del testo di un atto in un’entità dipendente e conta 20 entità e 29 relazioni. Il passaggio conserva il significato: un atto contiene da zero a molte pagine, ogni pagina appartiene esattamente a un atto, l’identificatore della pagina è la coppia atto-pagina. In Oracle è già `TESTO_ATTO(ATTO_ID, PAGINA)`.

### Dalla cardinalità al vincolo
- **1:N obbligatorio per il figlio.** Un piano riguarda esattamente un paziente. La FK del piano verso il paziente, insieme a NOT NULL, impedisce un piano privo di tale riferimento. Lo stesso paziente può non avere piani o averne più di uno. La FK non impone un minimo di figli al genitore.
- **1:N facoltativo per il figlio.** Una determina può non avere un collegamento verificato alla GU. La FK nullable ammette l’assenza. Una pubblicazione può riguardare molte determine e mantiene un’unica identità nella propria relazione.
- **N:M.** Una farmacia può trattare più AIC e un AIC può comparire presso più farmacie. `DISPONIBILITA` rappresenta la coppia con la propria chiave. `MEDICO_REGISTRO` e le abilitazioni risolvono altri rapporti molti-a-molti.
- **Ricorsiva.** Entrambi i lati di `ATTO_RELAZIONE` puntano ad `ATTO`, con ruoli differenti. Nuovo atto, precedente, tipo di collegamento e completezza permettono di rappresentare sia richiami sia sostituzioni. Vietare l’auto-collegamento evita il caso banale, non implica un controllo generale di ogni ciclo.
- **Attributo derivabile.** Il paziente della visita si risale seguendo il piano. Il principio di piano e autorizzazione si ricava dall’indicazione. Ripeterli avrebbe introdotto coppie incoerenti e obbligato aggiornamenti multipli.
- **Identificatore dell’atto.** Un intero tecnico permette FK stabili anche con protocolli incompleti o fonti ambigue. La chiave tecnica non sostituisce la normativa né la citazione documentale.

### Spiegare la normalizzazione con esempi
La prima forma normale è utile per spiegare perché una lista di registri associati al medico diventa una tabella con una riga per coppia. La dipendenza da tutta la chiave emerge in `TESTO_ATTO`: il testo è della pagina di un preciso atto. Le dipendenze transitive si vedono in `PIANO → INDICAZIONE → PRINCIPIO_ATTIVO` e `VISITA → PIANO → PAZIENTE`. La GU è separata perché serie, numero e data identificano una pubblicazione condivisa. La dipendenza del canale dal tipo di farmacia elimina campi binari ridondanti. La normalizzazione è giustificata dagli esempi, senza affermare una dimostrazione universale di BCNF per tutte le tabelle del portale.

Nel DDL di riferimento il concetto E-R di **farmaco** corrisponde al principio attivo. Il nome del medicinale è un attributo della confezione e dei punti in cui serve per l’identificazione della fonte. Alcuni testi storici del progetto descrivono una precedente tabella `MEDICINALE` e una `NOTA_CLINICA` autonoma. Per l’orale prevalgono `sql/01_ddl.sql` e lo schema relazionale pubblicato. La nota ora è un attributo di `VISITA`.

## 5 · DDL Oracle e limiti dei vincoli
Il DDL crea 28 tabelle nel nucleo. Le tabelle transazionali, le anagrafiche e le tabelle di provenienza hanno ruoli diversi. Nelle chiavi, `VARCHAR2` conserva identificativi testuali e `NUMBER` descrive importi, quantità, flag o ID numerici. Oracle `DATE` contiene data e ora. Per i casi regolatori il confronto applica le date secondo la granularità e gli estremi documentati. Il `CLOB` consente di conservare un testo di fonte di lunghezza superiore a un campo breve.

- **PRIMARY KEY** identifica una riga e implica unicità e non nullabilità. Una PK composta identifica una combinazione.
- **FOREIGN KEY** verifica l’esistenza del riferimento. La nullabilità della colonna esprime la facoltatività. Una FK non controlla che una struttura fosse autorizzata a una determinata data.
- **UNIQUE** impone unicità per una chiave candidata. In Oracle la semantica dei valori nulli richiede attenzione nelle chiavi composte. Il DDL usa anche un controllo di scelta esclusiva nell’ambito della determina.
- **CHECK** limita il dominio della riga, per esempio flag 0/1, intervalli coerenti e valori ammessi. Un’espressione con NULL può risultare UNKNOWN. L’obbligo di valorizzazione è espresso separatamente con NOT NULL.
- **DEFAULT** fornisce un valore iniziale quando la colonna è omessa. Un default non sostituisce una regola di validità.
- **CREATE INDEX** rende indici espliciti le ricerche più frequenti. Oracle può scegliere uno scan per aggregazioni estese. L’indice non promette accelerazione in ogni piano e ha costo in scrittura.

### Le due catene da disegnare alla lavagna

```mermaid
flowchart LR
A["GU e determina AIFA"]
B["Atto e autorizzazione regionale"]
C["Indicazione · struttura · periodo"]
D["Piano · prescrizione · erogazione"]
A --> B --> C --> D
```

Sulla prima catena, `DETERMINA_FARMACO` specifica l’ambito generale del principio oppure quello di una singola indicazione, con scelta esclusiva e legame alla determina. `AUTORIZZAZIONE` registra atto, indicazione, struttura e periodo. Sulla seconda, `PIANO` lega paziente, medico, struttura e indicazione, `PRESCRIZIONE` deriva dal piano ed `EROGAZIONE` registra AIC, quantità, costo e farmacia. Per alcune erogazioni storiche orfane il riferimento alla prescrizione è nullo e tracciato come anomalia. Le nuove erogazioni passano regole più restrittive.

SQL definisce ed interroga dati con operazioni dichiarative. PL/SQL aggiunge controlli procedurali, gestione delle eccezioni e trigger. DML modifica righe e si annulla con rollback, mentre il DDL Oracle esegue commit impliciti. Per questo la prima installazione è su uno schema vuoto e il recupero da un DDL interrotto richiede verifica degli oggetti rimasti.

## 6 · ETL, dati di origine e anomalie

```mermaid
flowchart LR
A["17 CSV e atti originali"]
B["Parsing e riconciliazione Python"]
C["Caricamento Oracle e audit"]
D["Viste, dashboard e verifiche"]
A --> B --> C --> D
```

Il caricatore usa `csv.DictReader` con separatore punto e virgola, decodifica i campi, riconosce i formati data supportati, normalizza gli identificatori di integrazione e mantiene il valore fonte per gli audit. Gli importi sono trattati come decimali. L’impronta delle sorgenti identifica il dataset. Gli inserimenti con bind ed `executemany` separano dati e istruzioni e riducono i round trip. Lo schema richiede una nuova destinazione quando l’impronta differisce. La transazione DML include righe e anomalie e può essere annullata integralmente.

La relazione precedente documentava **63.906 record nei 17 CSV**. La fotografia della readiness indica come data analitica di riferimento il 30 settembre 2026. La data in applicazione è distinta da quella di ultimo aggiornamento delle fonti farmaceutiche pubbliche e da quella di aggiornamento del data mart. I 17 CSV appartengono alla traccia, mentre cataloghi e fonti pubbliche hanno cicli indipendenti.

### Esempi di riconciliazione
- **Determine con numerazione ambigua.** Il numero non basta per dedurre l’identità. Data, tipo, esito, GU e contesto del farmaco consentono di riconciliare il record. Una corrispondenza incerta resta documentata, con il riferimento mancante dove lo schema lo permette.
- **Righe senza struttura.** Il DDL richiede il codice struttura per le autorizzazioni. Una denominazione non riconciliata non viene assegnata sulla base di somiglianze. I casi da risolvere entrano in `DATA_ISSUE`.
- **Duplicati e orfani.** Il materiale documenta sei erogazioni duplicate e otto orfane nello storico. Le duplicate non gonfiano il modello integrato, le orfane conservano spesa e quantità senza attribuzione clinica inventata. La riga fonte conserva la tracciabilità.
- **Righe con più significati.** Più registri per un medico diventano più associazioni. Se un ATC contraddice quello risolto a livello del principio il conflitto è registrato. Una GU incompleta non viene completata a intuito.
- **Storia contro nuove scritture.** Lo storico è importato prima dell’installazione dei trigger operativi e poi classificato tramite viste. La convalida preventiva e i vincoli fisici restano in vigore nelle rispettive fasi.

### Ricostruzione e prove di importazione
La sequenza effettiva è `01_ddl → caricamento → 04_procedure → 03_trigger → 05_query`. Le viste del percorso sono installate secondo il runner e le opzioni del progetto. `02_caricamento.sql` descrive/avvia il caricatore, conserva i conteggi attesi e consente verifiche. La procedura di avvio è in README. La consegna GitHub contiene codice e fonti di progetto riproducibili, più le istruzioni per aggiungere i materiali della traccia ricevuti dal corso.

## 7 · PL/SQL, transazioni e concorrenza
Il package `HEALTH_RULES` espone `autorizzata`, `verifica_piano`, `crea_prescrizione` e `sostituisci_atto`. La funzione individua l’autorizzazione efficace per struttura, indicazione e data. Le procedure rendono riutilizzabili regole che, applicate solo dall’interfaccia, potrebbero essere saltate da SQL, script o un secondo client. Il chiamante delimita la transazione.

### Che cosa impediscono i trigger
- **Guardia BEFORE STATEMENT.** I trigger di guardia coprono gli oggetti operativi coinvolti, acquisiscono la riga `WRITE_GUARD` con `FOR UPDATE WAIT 5` e la rilasciano al termine della transazione.
- **Periodi autorizzativi.** Il compound trigger controlla che per struttura e indicazione i periodi non si sovrappongano. Un’estremità aperta rappresenta assenza di fine registrata. Gli estremi del confronto sono inclusivi.
- **Piano.** Controlla coerenza di medico e struttura e autorizzazione alla data di emissione. Gli aggiornamenti che altererebbero piani già utilizzati sono bloccati nelle condizioni definite dal trigger.
- **Prescrizione.** Richiede piano esistente, periodo valido e autorizzazione alle date pertinenti. Una prescrizione già erogata è protetta da modifiche incompatibili.
- **Erogazione.** Controlla catena prescrizione-piano, date, principio dell’AIC e compatibilità tra tipo di farmacia e canale. Il trigger composto aggrega le quantità a fine istruzione quando può leggere la tabella completa.
- **Sostituzione.** La relazione completa chiude le precedenti autorizzazioni all’ultimo giorno prima del subentro. Il richiamo mantiene il riferimento. Verifiche, aggiornamenti e scrittura del legame fanno parte della stessa transazione.

### Race condition da spiegare
Immaginare che la sessione A chiuda l’autorizzazione e che B emetta una prescrizione basandosi sulla stessa autorizzazione. Due controlli corretti presi singolarmente possono dare una conclusione incompatibile. Con la guardia, B attende o riceve timeout e riprova l’intera operazione dopo che A ha fatto commit o rollback. Le letture di dashboard continuano con la consistenza di lettura Oracle. Il costo è serializzare anche scritture indipendenti. La guardia globale è deliberatamente semplice per il progetto universitario, con possibilità futura di partizionamento e ordine di blocco deterministico.

**Tabella mutante.** Leggere la stessa tabella in un trigger row-level può generare ORA-04091. Il compound trigger accumula i riferimenti nelle sezioni per riga e verifica l’aggregato nella sezione AFTER STATEMENT. Un inserimento multi-riga viene giudicato sul risultato dell’istruzione.

## 8 · SQL analitico, metriche e data warehouse
`V_PIANI` descrive il piano a una riga e la conformità. `V_EROGAZIONI` lega l’evento alla catena operativa quando disponibile. `V_FATTI_SPESA` offre la grana per aggregare importi, e `V_RECEPIMENTI` presenta il percorso temporale del recepimento. Le viste del percorso isolano informazioni di medicinale, UE e AIFA. Gli endpoint filtrano con bind. Le funzioni SQL in `health/queries.py` condividono criteri e colonne con la dashboard e l’assistente.

- **Pazienti attivi e piani.** Stabilire data finale, validità, grana e `COUNT(DISTINCT ...)` prima dell’aggregazione. I pazienti con erogazioni nel periodo sono il denominatore della spesa media, diverso dalle persone con piano attivo nell’ultimo giorno.
- **Spesa e concentrazione.** Sommare il costo delle erogazioni nei confini del periodo e raggruppare per area, principio, ASL o struttura. Concentrazione primi cinque = spesa dei cinque principi più costosi / spesa nel perimetro.
- **Trend e scadenze.** Raggruppare gli eventi su mese con il riferimento temporale corretto. Per un piano, emissione e scadenza sono date diverse. Una finestra a 30/60/90 giorni parte da una data esplicita.
- **Conformità.** Usare conteggi sul denominatore omogeneo. Le cause possono sovrapporsi e non vanno sommate come percentuali esclusive. Le orfane non sono attribuite per ASL/struttura senza evidenza.
- **Recepimenti.** Calcolare differenze GU→atto, deduplicando gli ambiti prima del join. Un ritardo non è misurabile senza i due estremi. Il dataset è una fonte amministrativa, non un indicatore di efficacia clinica.
- **AIFA e Regione.** La presenza in entrambi gli insiemi, in uno solo o la non confrontabilità sono categorie distinte. Allineare data, principio/indicazione e sede prima di confrontare.

### HEALTH_DW
`HEALTH_DW` è uno schema analitico a stella. `FATTO_EROGAZIONE` ha una riga per erogazione con costo, confezioni e conformità. `FATTO_PIANO` ha una riga per piano. Le dimensioni usate comprendono data, struttura, ASL, principio e area. “Data” assume due ruoli sul piano. Il refresh è schedulato in Oracle alle 03:00 in ora italiana. Legge una fotografia coerente e sostituisce fatti e dimensioni atomicamente. La precedente fotografia resta consultabile durante il refresh e un rollback conserva lo snapshot precedente. Gli aggregati richiedenti distinti sui pazienti restano sulle viste operative per evitare doppi conteggi attraverso i mesi. La readiness del 12 dicembre ha riportato `2026-12-12T02:00:06Z`.

## 9 · Monitoraggio, isolamento e continuità
- **Liveness.** `GET /api/health` indica che il processo applicativo risponde. Può riuscire prima che Oracle sia disponibile.
- **Readiness.** `GET /api/ready` verifica il percorso verso il DB e restituisce dataset, revisione regolatoria e stato del warehouse se accessibile. L’indisponibilità si manifesta come errore controllato, non come tabella vuota con zeri fittizi.
- **Oracle.** L’immagine del compose dispone di un health check e il volume separa persistenza e vita del container. Persistenza e backup risolvono problemi differenti.
- **AI.** Systemd supervisiona modello e gateway separati. Il gateway verifica digest, dimensioni, protocollo, capacità e timeout. L’API restituisce errore controllato quando il modello è occupato o indisponibile.
- **Worker.** Voce, parser PDF ed estrazione degli atti hanno socket e confini propri. Una unit socket deve ascoltare perché il servizio possa essere attivato su richiesta. Questa distinzione spiega il problema audio riscontrato a dicembre.
- **Fonti farmacie.** Il monitor delle fonti raccoglie il riscontro tecnico, mentre le osservazioni hanno data e affidabilità. Un errore di accesso non equivale a indisponibilità del farmaco.
- **Sicurezza operativa.** ClamAV separa scansione e aggiornamento definizioni. La validità delle firme viene controllata. Audit, backup, ritenzione e log dei servizi hanno responsabilità diverse.
- **Ripristino.** Data Pump esporta a uno SCN coerente. La verifica documentata a novembre ha confrontato 54 tabelle e 132.941 righe in uno schema distinto. `RPO` misura dati potenzialmente persi, `RTO` durata del recupero. Una replica logica differita è un progetto descritto e il collaudo di failover automatico resta distinto.

Un guasto audio può convivere con un assistente testuale funzionante, come un guasto del modello può convivere con una query deterministica. L’errore va localizzato sul percorso, evitando restart indiscriminati. Il dossier separa stato rilevato, evidenze storiche e prestazioni misurate su singoli campioni.

## 10 · Autenticazione, ruoli e documenti
Il portale separa identità, ruolo e autorizzazione sulle risorse. Sessioni revocabili, cookie con attributi protettivi in produzione, controlli di origine e token CSRF limitano l’uso involontario di credenziali dal browser. MFA TOTP e codici di recupero proteggono i ruoli che la richiedono. L’utente accede con account, non mediante il solo identificativo personale. Le deleghe sono esplicite, revocabili e documentate. L’accesso straordinario al fascicolo richiede motivazione e audit. Il direttore analizza la struttura associata al proprio account. L’amministratore e il revisore svolgono compiti diversi.

### Caricamento PDF

```mermaid
flowchart LR
A["Sessione e limiti"]
B["Scansione ClamAV"]
C["Parser isolato"]
D["Cifratura e metadata Oracle"]
A --> B --> C --> D
```

Il percorso verifica sessione, input, dimensioni e tipo. Il PDF è scansionato tramite ClamAV e analizzato con un worker separato. Azioni interattive e strutture fuori perimetro vengono rifiutate secondo il parser. Un errore di scansione o un isolamento indisponibile impediscono l’accettazione in produzione. L’API conserva i metadati autorizzativi e cifra il documento nello storage privato. Accesso, scaricamento e revoca delle deleghe hanno controlli lato server. I test coprono violazioni note e guasti del worker. Scanner e parsing non costituiscono una certificazione che ogni PDF sia privo di rischi.

### Revisione regolatoria
Le bozze acquisiscono materiale da origini pubbliche previste. Estrazione/OCR e confronto per campo producono riscontri verificabili da un revisore. Una modifica alla bozza può generare una nuova revisione e invalidare un assenso precedente. La pubblicazione e il ritiro seguono uno stato, un secondo controllo e un’operazione tracciata. Le viste efficaci e gli avvisi leggono gli esiti pubblicati. Il valore della revisione normativa nella readiness era 0 al controllo: la disponibilità tecnica del flusso non equivale a una pubblicazione reale effettuata.

## 11 · IA testuale: che cosa fa e come è stata addestrata

```mermaid
flowchart LR
A["Domanda e filtri"]
B["Regola esatta oppure Qwen"]
C["Contratto tipizzato e permessi"]
D["SQL Oracle e risposta"]
A --> B --> C --> D
```

Il modello testuale principale è **Qwen3 4B**, distribuito localmente tramite Ollama. È un modello preaddestrato dalla famiglia Qwen, non un modello costruito dal gruppo sui CSV. Il report tecnico di Qwen descrive il preaddestramento su larga scala, la fase successiva di post-addestramento e la coesistenza di modalità thinking e non-thinking. Quei dati descrivono il lavoro del produttore sulla famiglia. Atlante del farmaco usa il modello in inferenza, con prompt, opzioni e contratto di uscita. I CSV vengono importati in Oracle e non diventano dati di addestramento. L'eventuale fallback del codice è **GPT-5.4 mini**, con snapshot di default `gpt-5.4-mini-2026-03-17`. Anche questo è un modello preesistente del provider.

### Come risponde l’assistente
1. FastAPI valida domanda e filtri. Normalizza una formulazione riconosciuta e controlla i limiti di richiesta.
2. Una domanda di catalogo produce direttamente un’intenzione. Le altre passano a Qwen attraverso il gateway. Il modello restituisce JSON con intenzione, principio, struttura, date e raggruppamento.
3. Pydantic rifiuta JSON fuori schema. Il backend determina l’autorizzazione, applica il perimetro e risolve i parametri. Le intenzioni di analisi richiedono l’accesso adeguato.
4. Python seleziona SQL presente nel codice ed esegue bind. Per le domande ordinarie il modello non redige SQL eseguibile. Dati e aggregati vengono calcolati da Oracle.
5. Il browser riceve risposta, origine del percorso, dati e, quando prevista, evidenza. La riga dati può essere ispezionata. Nessuna risposta personale è una prescrizione medica.

### Che cosa abbiamo reso deterministico
Il percorso breve riconosce le domande previste e restituisce sempre lo stesso tipo di azione per lo stesso input normalizzato. Comprende filtri comuni di spesa, conformità, piani, recepimenti, centri e registri. La revisione per l’orale aggiunge il caso Cabozantinib e il riconoscimento di periodi testuali espliciti in coda a domande note. Su quattro chiamate HTTPS di verifica, il server ha dichiarato catalogo_locale e le risposte sono arrivate in 289–658 ms. Sono campioni singoli con rete e database inclusi, senza confronto controllato con Qwen. La data testuale passa dallo stesso parser locale, che ammette ISO, giorno/mese/anno, anno e ultimi N giorni nelle forme previste. Un periodo non valido genera un errore chiaro. I campi form espliciti prevalgono sulla data estratta. Il testo non riconosciuto rimane nel flusso di interpretazione libera.

L’interprete deterministico riduce l’attesa evitando una chiamata al modello e può rispondere mentre lo slot dell’LLM è occupato. Non memorizza i risultati Oracle. I dati sono riletti quando la domanda viene eseguita, con la stessa autenticazione e gli stessi limiti. Questa è la proprietà da dimostrare. “Deterministico” descrive il riconoscimento e la scelta dell’azione, mentre i dati cambiano con sorgenti, snapshot e filtri.

### Modello locale e fallback
Il gateway Ollama è isolato e limitato nel modello, nelle operazioni e nel payload. La versione documentata usa contesto 4096 e temperatura 0 per il testo. Un limite basso di concorrenza impedisce l’accodamento illimitato. L’operazione verso GPT è facoltativa per richiesta, passa da un perimetro di testo pubblico ridotto ed è soggetta a quota conservativa. Le cartelle cliniche non vengono consegnate al fallback. Il fallback aiuta a interpretare la richiesta quando il locale fallisce, mentre Oracle resta responsabile dei risultati.

## 12 · Analista SQL: il caso in cui l’IA propone una query
L’analista avanzato ha un flusso distinto e accesso professionale. Il modello vede lo schema ristretto di tre viste aggregate e propone una SELECT. SQLGlot analizza l’albero sintattico nel dialetto Oracle. Il sistema ammette una vista consentita e controlla colonne, funzioni, struttura e limite. Joins, subquery e comandi di modifica sono fuori dal sottoinsieme scelto. I letterali vengono convertiti in bind. Vi sono controlli semantici mirati, per esempio l’uso di GROUP BY per una richiesta che dice “per ASL”.

La query viene mostrata e l’esecuzione richiede una conferma con ticket firmato. In esecuzione si rivalidano ticket, permesso, scope e SQL. Il direttore riceve il filtro per la struttura anche quando la proposta non lo contiene. Oracle usa un account in sola lettura, transazione READ ONLY, timeout e un massimo di 100 righe restituite. Si legge fino a 101 per segnalare la troncatura. L’audit conserva il tipo di vista e un’impronta ridotta dell’operazione. Al professore conviene spiegare che un parser e un account con privilegi minimi risolvono problemi diversi: il primo controlla l’istruzione ammessa, il secondo contiene i privilegi del processo.

Una SQL sintatticamente valida può formulare una metrica sbagliata. Si controllano grana, date, unità, denominatore e corrispondenza alla domanda. Per l’esame, prima mostrare una query fissata e riproducibile, poi il percorso dell’analista come estensione.

## 13 · Voce: STT, LLM e TTS

```mermaid
flowchart LR
A["Microfono e file breve"]
B["Whisper · trascrive"]
C["Assistente · produce testo"]
D["Qwen TTS · genera audio"]
A --> B --> C --> D
```

**STT.** faster-whisper esegue il modello Whisper Small tramite CTranslate2, con inferenza locale CPU e calcolo int8 nella configurazione documentata. Trasforma il parlato in testo. **LLM.** Qwen3 interpreta una domanda non riconosciuta dalle regole. **TTS.** Qwen3-TTS-12Hz-1.7B-Base trasforma testo in WAV, condizionato a inferenza da un riferimento audio e dalla sua trascrizione. Il report Qwen descrive il training originale del modello vocale. Il progetto ha configurato il prompt vocale da riferimento autorizzato, senza fine-tuning dei pesi e senza includere il riferimento nella consegna GitHub.

La voce usa un worker separato con socket Unix, modelli in lettura, profilo di consenso persistente e accesso browser autenticato. La risposta riceve un ticket HMAC con testo ammesso e scadenza. Il browser invia il ticket e riceve un WAV, poi crea un blob URL riproducibile. Una riproduzione può essere bloccata dalla politica autoplay e partire al tocco dell’utente. Il backend rifiuta ticket scaduti o alterati prima di generare. Il tasto riascolta riutilizza il file nella sessione della pagina.

### Prestazioni audio e ripristino
Il TTS ex novo può richiedere decine di secondi su CPU. Gli audio preparati sono ammessi solo per un insieme ristretto di frasi pubbliche. L’impronta della cache comprende testo, revisione, riferimento, trascrizione e preset. Una hit è byte-identica e resta soggetta a consenso, sessione e quota. Le risposte dinamiche sono calcolate prima, e usano una cache solo se il testo effettivo coincide. La sintesi non viene accelerata alterando il WAV.

Il 12 dicembre il pulsante era presente ma il socket audio già abilitato era inattivo. Non risultava un cambiamento del widget che l’avesse tolto. Il ripristino ha avviato il solo socket voce. Il worker ha confermato il profilo attivo e quattro clip preparate. Una prova interna ha restituito un WAV valido di 11,04 secondi in 4,4 ms dalla cache. Questo dato misura il percorso interno del file pronto. Sintesi di una frase nuova, latenza HTTPS, riproduzione browser e ascolto umano sono prove separate.

## 14 · Farmacie, centri e ricerca sul farmaco
Il catalogo pubblico AIFA, le abilitazioni e i punti di consegna derivano da fonti differenti. Lo sportello documentato viene associato al singolo AIC attraverso due evidenze: identificazione univoca della confezione e protocollo/servizio che ne determina il canale di erogazione. I collegamenti sono campani e rappresentano condizioni, come prima consegna in farmacia ospedaliera o prosecuzione alla ASL di residenza. Le API espongono separatamente i centri e le modalità di ritiro. I medicinali di uso comune sono stati esclusi dal perimetro specialistico della ricerca, con eccezioni verificate nel catalogo dedicato.

La release del catalogo contiene 597 AIC con sportello documentato, 4.760 coppie AIC-sportello e 77 sedi. Il 12 dicembre l’API ha verificato tutti i 223 AIC aggiunti e le 1.082 nuove coppie. Le singole confezioni sono consultabili per AIC. I numeri si riferiscono alla fotografia del catalogo, non a confezioni in stock. Le prove campione includono la rete delle malattie emorragiche congenite al Ruggi, Moscati e Pausilipon, lo sportello ASL di Sant’Angelo dei Lombardi e la distribuzione documentata al Cotugno. I protocolli contengono specifiche per indicazione e terapia. Le associazioni non estendono automaticamente il ritiro a farmaci simili o a tutte le sedi dello stesso ente.

### La giacenza è un’altra informazione
La disponibilità può provenire da una fonte pubblica verificabile con identificativo e indirizzo coerenti. La ricerca distingue osservazione recente, anagrafica, fonte consultabile e assenza di riscontro. Il worker interroga soltanto fonti previste e registra lo stato tecnico, anche quando il dato manca. L’assenza di una rilevazione non autorizza a concludere che l’AIC sia esaurito. Un catalogo DPC regionale e uno sportello di primo ciclo non promettono consegna fuori dal pertinente perimetro.

## 15 · Collaudo, limiti e lavoro del gruppo
Le prove appartengono a categorie diverse. I test unitari controllano parsing, sicurezza applicativa, assistente e regole. I test su Oracle verificano le transazioni, il lock concorrente, la compilazione degli oggetti e gli aggregati. Le prove HTTP misurano il prodotto servito. Le prove del worker verificano WAV, trascrizione e fallback di errore. I log di Data Pump e le impronte del restore dimostrano una prova di ripristino, non la continuità del servizio in ogni guasto.

Il collaudo del 12 dicembre ha passato 234 test senza Oracle di esercitazione, con 54 casi Oracle deselezionati e due avvisi di deprecazione. L’integrazione Oracle è documentata nelle evidenze della consegna. Per l’orale presentare entrambi i perimetri. L’esecuzione del 12 dicembre ha utilizzato socket Unix locali per il collaudo dei worker. La verifica live ha usato API pubbliche e controlli mirati sulle unità, senza caricare nuovi dati clinici o modificare la revisione regolatoria.

### Cosa resta da dichiarare come limite
- Le fonti amministrative possono essere incomplete, talvolta ambigue, con calendari diversi. La riconciliazione richiede evidenza istituzionale e talora revisione umana.
- Lo schema ha una guardia globale sulle scritture e il motore vocale è CPU-bound sulle frasi nuove. Sono compromessi espliciti da misurare prima di scalare.
- La disponibilità degli sportelli documenta un percorso e una sede, non la giacenza. L’AI non sostituisce un’autorizzazione, una valutazione clinica o un operatore.
- Le versioni storiche dei documenti possono mostrare il modello precedente. Separare sorgenti e grafici correnti, stato della base effettiva, proposta di migrazione ed evidenze storiche.
- Il codice è per esercitazione. Un uso con dati reali richiederebbe decisioni formali, revisione del trattamento, test di sicurezza e procedure operative dedicate.

## 16 · La presentazione in 12 minuti
**00:00–01:00 · Problema.** «Partiamo da una domanda amministrativa: in quale struttura e a quale data un’indicazione risulta autorizzata, e da quale atto lo sappiamo? Per rispondere abbiamo integrato dati regolatori e dati clinici sintetici in Oracle.»

**01:00–03:30 · E-R.** Aprire il panorama. Mostrare atto-indicazione-struttura, un rapporto 1:N e l'associazione ricorsiva. Passare al semplificato, far vedere l’identificatore esterno della pagina e concludere con PK/FK delle tabelle effettive.

**03:30–05:30 · Oracle.** Aprire `PIANO`, `AUTORIZZAZIONE` e la regola di validità. Spiegare perché la FK non basta. Mostrare il compound trigger e la guardia concorrente. Chiarire validità inclusiva e perché un richiamo non chiude automaticamente un periodo.

**05:30–07:30 · Cabozantinib.** Aprire il dettaglio IND0019 e il documento fonte. Varie date possono dare centri diversi. Mostrare che le sedi riportate dal PDF e quelle riconciliate dall’API sono due conteggi con metodi diversi.

**07:30–09:00 · Analisi.** Aprire un grafico. Dichiarare grana, denominatore e fonte temporale. Dire come trattate le orfane. Se serve, citare i due fatti del data mart e il refresh.

**09:00–10:45 · IA e voce.** Porre «Quali centri sono autorizzati per cabozantinib?». Aprire dati e query della risposta. Spiegare che le domande note fanno una query senza modello, mentre Qwen classifica quelle libere. Chiudere con la differenza tra Whisper, LLM e TTS e il significato di cache audio.

**10:45–12:00 · Qualità e prove.** Citare un test di concorrenza, un restore isolato e una lacuna fonte. Mostrare la schermata di restituzione se la connessione è disponibile. In caso di problemi di rete proseguire con diagrammi, DDL, query ed evidenze nel repository.

### Domande probabili del professore
- **Perché Oracle?** Era adatto alla traccia, espone SQL relazionale, vincoli e PL/SQL. Il progetto sfrutta anche lock, viste, data mart e backup logico.
- **Qual è la chiave del progetto?** L’indicazione collega principio e ambito. L’autorizzazione aggiunge struttura, atto e validità. La confezione ha un proprio AIC.
- **Perché salvare l’anomalia?** Fornisce una prova auditabile di cosa è stato escluso o conservato. Il dato assente resta assente.
- **Come impedite una doppia erogazione?** Il controllo somma le quantità per prescrizione dopo l’istruzione e protegge le scritture concorrenti con la guardia. Descrivere anche i limiti del singolo lock globale.
- **Una FK garantisce la conformità?** Garantisce un riferimento esistente. Conformità implica date, stato, quantità, autorizzazione e contesto, verificati da altre regole.
- **L’IA conosce i centri?** Il modello interpreta la domanda. I centri arrivano dalle tabelle e dalle viste Oracle, con i dati e i filtri scelti.
- **Avete fatto fine-tuning?** No. Abbiamo usato modelli preaddestrati. Il nostro lavoro riguarda integrazione, prompt, contratti, vincoli, fonti, misure e voce condizionata.
- **Se il modello è spento?** Le domande corrispondenti alle regole e il portale dati restano utilizzabili. Gli altri percorsi ricevono un errore controllato oppure il fallback previsto, se consentito.
- **La sintesi dura 4,4 ms?** La misura riguarda la lettura interna di un audio già pronto. Generare un testo vocale nuovo ha un costo diverso.
- **L’ospedale trovato ha il farmaco?** La scheda distingue prescrizione, ritiro e giacenza. Nel dataset serve una fonte specifica per esprimere ognuna.
- **Perché la spesa media non si divide per tutti gli attivi?** Perché il denominatore della metrica descrive chi ha avuto un’erogazione nel periodo. È una popolazione diversa.
- **Cosa accadrebbe dopo un guasto?** Si valuta l’ultima copia verificata, si ripristina in isolamento e si controllano oggetti, integrità e autorizzazioni prima di tornare in servizio.

## Fonti e letture tecniche
- Progetto pubblico: https://health.rowtech.it/ · https://health.rowtech.it/schema-er · https://health.rowtech.it/percorsi?indicazione=IND0019
- Contratto pubblico: https://health.rowtech.it/openapi.json · https://health.rowtech.it/api/health · https://health.rowtech.it/api/ready
- Oracle Database Concepts: https://docs.oracle.com/en/database/oracle/oracle-database/26/cncpt/
- FastAPI: https://fastapi.tiangolo.com/ · python-oracledb: https://python-oracledb.readthedocs.io/
- Qwen3 4B: https://huggingface.co/Qwen/Qwen3-4B · Qwen3 Technical Report: https://arxiv.org/abs/2505.09388
- Qwen3-TTS: https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base · Report: https://arxiv.org/abs/2601.15621
- faster-whisper: https://github.com/SYSTRAN/faster-whisper · GPT-5.4 mini: https://developers.openai.com/api/docs/models/gpt-5.4-mini
- AIFA: https://www.aifa.gov.it/liste-farmaci-a-h · Sportello: https://www.aslavellino.it/index.php/it/azienda/strutture/distretti-sanitari/Sant-Angelo-dei-Lombardi-DS-03
- Riferimenti interni: `sql/01_ddl.sql`, `sql/03_trigger.sql`, `sql/04_procedure.sql`, `sql/05_query.sql`, `docs/VERIFICHE.md`, `docs/DATA-WAREHOUSE.md`, `deploy/LLM.md`, `deploy/VOICE.md`, `deploy/RECOVERY.md`.
