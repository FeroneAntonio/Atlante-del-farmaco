# Atlante del farmaco · Relazione tecnica di progetto

## Oggetto della relazione

**Progetto di Basi di Dati · A.A. 2026/2027.** Traccia «Healthcare» del prof. Vincenzo Moscato.

**Realizzato da.** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

L’Atlante del farmaco integra atti amministrativi, centri autorizzati e dati clinico-amministrativi di esercitazione. Un caso concreto guida il progetto. Data un’indicazione e una data di riferimento, vogliamo sapere quali strutture sono autorizzate, quale atto lo documenta e come quel diritto si riflette su piani, prescrizioni ed erogazioni. Per rispondere servono una definizione del dominio, una base dati capace di far rispettare le regole e interrogazioni con un significato preciso.

**Percorso di lettura.** I capitoli 1–3 descrivono i requisiti e il flusso dal browser a Oracle. I capitoli 4–9 passano dal modello E-R al DDL, ai dati, alle transazioni e al confronto prima/dopo. I capitoli 10–17 spiegano esercizio, assistente, ricerca farmaci, collaudo e ricostruzione. Il capitolo 18 ricostruisce le modifiche della consegna e il collaudo del canale telefonico. Nel PDF l’indice dei segnalibri permette di passare direttamente ai capitoli. La panoramica E-R e il dizionario SQL sono in appendice.

**Perimetro delle prove.** Le verifiche web e voce includono i campioni del 12 dicembre e la prova telefonica del 15 dicembre 2026. La ricostruzione e il confronto SQL della consegna sono prove del 15 dicembre 2026 su Oracle di laboratorio. Nei capitoli distinguiamo ciò che si può derivare dai sorgenti e ciò che è stato misurato in ciascun ambiente.

## 1 · Dominio, requisiti e perimetro
La traccia unisce due problemi. Il primo è regolatorio: ricostruire gli atti che autorizzano un impiego, le strutture destinatarie, la validità temporale e il rapporto con i registri AIFA. Il secondo è clinico-amministrativo: rappresentare diagnosi, piani, prescrizioni, erogazioni, visite e farmacie, poi misurare spesa, attività e conformità. La chiave concettuale è l’indicazione. Uno stesso principio può ricorrere in indicazioni diverse, con atti, criteri e centri differenti.

Abbiamo separato il progetto di Basi di Dati dalle estensioni della piattaforma. La consegna comprende E-R, schema relazionale, caricatore, SQL, PL/SQL, dashboard e verifiche. Il sito aggiunge account, ritiro farmaci, studi in sviluppo, documenti, workflow redazionale, assistente e voce. Il nucleo gira con Oracle e Python anche senza LLM. I dati clinici di esercitazione sono sintetici. Il progetto non è collegato al Fascicolo Sanitario Elettronico e non sostituisce la verifica istituzionale dei servizi.

### Concetti del dominio
- **Principio attivo** identifica la sostanza a cui si riferisce l’indicazione. Il codice ATC è una classificazione, non l’identificativo della singola confezione.
- **Nome commerciale** aiuta a trovare il medicinale. Nel DDL corrente compare come attributo nelle relazioni che lo richiedono. “Cabometyx” e “cabozantinib” rispondono a domande diverse.
- **AIC** è usato nel catalogo come codice testuale della confezione. È importante mantenere gli zeri iniziali e distinguere dosaggi, forme e dimensioni di confezione.
- **Indicazione** collega un impiego clinico al suo principio e, se presente, al registro. Una ricerca senza indicazione può riunire percorsi regolatori differenti.
- **Autorizzazione regionale e abilitazione AIFA** sono evidenze con origine e ambito diversi. Il confronto espone intersezione e differenze quando i dati sono confrontabili.
- **Ritiro, prescrizione e giacenza** sono tre affermazioni differenti. La farmacia indicata da un protocollo è un punto di consegna documentato. Un centro prescrittore emette il piano. Una giacenza richiede una rilevazione di disponibilità distinta.

### Dal requisito alla prova

**Progettare una base dati.** La traccia richiede tre livelli. Il concettuale descrive il dominio con l’E-R. Il logico sceglie relazioni, chiavi e dipendenze. Il fisico applica queste scelte al motore Oracle con tipi, indici, vincoli e procedure. Un rettangolo nel diagramma non dimostra l’esistenza della tabella. Lo dimostrano il DDL, l’installazione e il dizionario Oracle interrogato dopo l’installazione.

**Popolare e preservare la provenienza.** I 17 CSV forniscono il dataset. Il codice di importazione interpreta e integra quei file. Il risultato verificabile è il profilo dei conteggi, delle anomalie e dell’impronta delle sorgenti. I dati sintetici descrivono il percorso clinico senza riferirsi a persone reali. I PDF regionali conservano la documentazione amministrativa.

**Controllare le scritture.** Le regole relative a piani, prescrizioni, erogazioni e sostituzioni sono espresse nel DDL e in PL/SQL. Per ogni regola servono almeno un esempio consentito e uno rifiutato. Il caso multi-riga verifica anche che un rifiuto non lasci registrazioni parziali.

**Analizzare e presentare.** Le viste e le query implementano le analisi richieste. La dashboard rende visibili dati, filtri e indicatori. Il criterio di riuscita è che la cifra mostrata corrisponda alla domanda, alla popolazione e al periodo, e sia ricostruibile dalla query. L’assistente aggiunge un altro modo per formulare la richiesta.

## 2 · Architettura e responsabilità

```mermaid
flowchart LR
A["Browser · HTML CSS JavaScript"]
B["Apache · pagina e HTTPS"]
C["FastAPI / Uvicorn"]
D["Oracle · SQL e PL/SQL"]
A --> B --> C --> D
```

Apache riceve le richieste HTTPS su health.rowtech.it. Quando il browser apre una pagina, Apache serve HTML, CSS, JavaScript e altri file statici. Quando il JavaScript richiede dati a un URL che comincia con /api/, Apache inoltra la richiesta a Uvicorn, il server applicativo gestito da systemd tramite health-api. Uvicorn passa la richiesta a FastAPI, l’applicazione che abbiamo scritto in Python.

### Esempio di ricerca di un percorso per indicazione e data

1. Il browser apre /percorsi. Quando si seleziona l’indicazione IND0019 per cabozantinib e la data del 30 settembre 2026, il JavaScript invia GET /api/percorsi/IND0019?al=2026-09-30.
2. Apache inoltra la richiesta API a Uvicorn. FastAPI riconosce la rotta, legge il codice dell’indicazione dall’URL e valida la data.
3. Il backend ottiene una connessione Oracle dal pool del driver python-oracledb ed esegue le query del percorso. Oracle restituisce le evidenze e le autorizzazioni pertinenti alla data. L’intervallo di efficacia comprende gli estremi. Una data di fine assente indica un intervallo ancora aperto.
4. FastAPI compone la risposta JSON. Uvicorn la restituisce ad Apache, che la invia al browser. Il JavaScript aggiorna il dettaglio del percorso con i centri e gli atti restituiti.

### Tecnologie e ragioni della scelta
- **Python** organizza API, caricamento, integrazione e worker. Il progetto dichiara Python ≥ 3.11. L’ambiente API letto sul server riportava 3.12.3.
- **FastAPI, Starlette e Pydantic** coprono routing ASGI, richieste e risposte, dipendenze per gli accessi, contratti tipizzati e documentazione OpenAPI. Il progetto ha un profilo pubblico dello schema API. Il codice di backend resta il riferimento per i percorsi autenticati.
- **Uvicorn** riceve HTTP e avvia l’app ASGI. Python esegue la logica di servizio, Oracle esegue la logica SQL e i trigger. Il numero di processi e la concorrenza dei modelli sono decisioni distinte.
- **python-oracledb** offre connessioni, cursori, pool e bind. SQLGlot analizza in dialetto Oracle il sottoinsieme SQL dell’analista. Cryptography, PyOTP e qrcode supportano cifratura e MFA, pypdf ispeziona documenti, pytest e httpx supportano i test.
- **Oracle Database Free 26ai** è l’edizione riportata dalla documentazione di deployment per il server. La prova di ricostruzione della revisione è documentata anche su Oracle XE 21c. Il compose locale permette di fissare l’immagine e configura un volume persistente.
- **HTML, CSS e JavaScript nativi** compongono il frontend. Il browser esegue fetch, controlli di input, gestione del DOM, filtri, grafici e audio. Le figure E-R sono asset SVG, con zoom e scorrimento controllati dal browser.

### Struttura dei sorgenti
- `health/main.py` collega router e middleware, readiness, pagine e query principali. `health/db.py` e `health/config.py` incapsulano accesso e configurazione.
- `health/import_data.py` trasforma i CSV. `scripts/manage.py` ordina l’installazione. `sql/` contiene vincoli, package, trigger, viste e moduli facoltativi.
- `health/portal/` raccoglie identità, ruoli, deleghe, documenti, revisione e pubblicazioni. `health/assistant.py`, `health/analyst.py` e `health/voice.py` separano interpretazione, analisi e audio.
- `health/static/` contiene le pagine e gli asset. `deploy/` descrive worker, socket e procedure di esercizio. `tests/` verifica contratti Python e Oracle.

## 3 · Interfaccia e demo web
### Pagine, filtri e origine delle risposte
- **Home** introduce il caso d’uso e porta a fonti, autorizzazioni e componenti del progetto.
- **Schema E-R** offre panoramica, completo e semplificato, il percorso regolatorio e quello clinico, poi il relazionale con PK/FK e DDL consultabile.
- **Percorsi** cerca un’indicazione o un farmaco, mostra le evidenze europee e nazionali, gli atti regionali, i centri efficaci a una data e il documento fonte.
- **Farmacie** offre ricerca specialistica, dati della confezione, sportelli e centri con ruoli distinti, più eventuali osservazioni di disponibilità.
- **Ricerca** riguarda gli studi e i medicinali in sviluppo. Lo stato di uno studio e l’eventuale centro di sperimentazione costituiscono un percorso diverso dal ritiro di una terapia.
- **Workspace** copre funzioni personali e professionali. **Analisi** presenta dashboard aggregate con filtri e autorizzazioni. URL puliti come /schema-er e /percorsi sono supportati da riscrittura locale Apache. I collegamenti storici con .html reindirizzano preservando i parametri.

Gli asset collegati portano versioni basate su hash nei riferimenti principali. Quando cambia uno script, la nuova query string aiuta il browser a distinguere la nuova risorsa dalla precedente. L’HTML usa no-cache. L’indice attivo del menu riconosce percorso e frammento. Il form invia parametri alla API, la query usa bind e il risultato rappresenta la fotografia disponibile nel database.

### Caso di studio Cabozantinib
Il caso si consulta dalla pagina https://health.rowtech.it/percorsi?indicazione=IND0019 selezionando una data. La schermata collega il fascicolo EMA e la decisione UE alla determina AIFA, alla pubblicazione in Gazzetta Ufficiale (GU) e all’atto regionale con le sedi. Il codice dell’indicazione collega i livelli. La ricerca per solo nome del farmaco può includere indicazioni diverse.

Il caso è anche un esempio di qualità del dato. L’atto PG/2024/0097721, pagina 2, elenca 19 sedi. Le note di Andrea documentano 16 righe del CSV e 15 centri riconciliati, confermati dall’assistente pubblico al 30 settembre 2026. Una riga Vanvitelli è priva di codice, Giugliano manca, Piedimonte compare accorpato a Sessa Aurunca e Loreto Nuovo è accorpato all’Ospedale del Mare. La correzione proposta va accompagnata dalla verifica delle anagrafiche prima della ricarica. Il confronto riporta la data di validità e indica se ogni numero proviene dall’atto o dall’API.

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

### Normalizzazione e vincoli con esempi
La prima forma normale è utile per spiegare perché una lista di registri associati al medico diventa una tabella con una riga per coppia. La dipendenza da tutta la chiave emerge in `TESTO_ATTO`: il testo è della pagina di un preciso atto. Le dipendenze transitive si vedono in `PIANO → INDICAZIONE → PRINCIPIO_ATTIVO` e `VISITA → PIANO → PAZIENTE`. La GU è separata perché serie, numero e data identificano una pubblicazione condivisa. La dipendenza del canale dal tipo di farmacia elimina campi binari ridondanti. La normalizzazione è giustificata dagli esempi, senza affermare una dimostrazione universale di BCNF per tutte le tabelle del portale.

Nel DDL di riferimento il concetto E-R di **farmaco** corrisponde al principio attivo. Il nome del medicinale è un attributo della confezione e dei punti in cui serve per l’identificazione della fonte. Alcuni testi storici del progetto descrivono una precedente tabella `MEDICINALE` e una `NOTA_CLINICA` autonoma. Per l’orale prevalgono `sql/01_ddl.sql` e lo schema relazionale pubblicato. La nota ora è un attributo di `VISITA`.

### Come si leggono le chiavi e le dipendenze

In una dipendenza funzionale X → Y, due righe con lo stesso valore di X devono avere lo stesso valore di Y. Una chiave candidata identifica l’intera riga ed è minima. La chiave primaria è la chiave candidata scelta per identificare la riga. Una chiave esterna indica a quale riga di un’altra tabella ci si riferisce. Queste proprietà dipendono dalle regole del dominio. Un valore che appare una sola volta nel CSV non è automaticamente una chiave.

**TESTO_ATTO.** La chiave composta è (atto_id, pagina). La pagina 3 di due atti diversi contiene testi diversi. Anche lo stesso atto ha più pagine. Nessuna parte della chiave basta a determinare il testo. In una tabella con una colonna «tutte le pagine» sarebbe difficile individuare e aggiornare una singola pagina senza modificare le altre.

**PIANO e INDICAZIONE.** Il codice del piano determina l’indicazione. Il codice dell’indicazione determina il suo principio attivo. Se il piano memorizzasse anche il principio, una modifica potrebbe lasciare incompatibili codice e principio. Per risalire al principio si fa una JOIN. La struttura del piano è invece l’ambito amministrativo del piano e viene confrontata con quella del medico al momento della scrittura.

**DETERMINA e GU.** Una pubblicazione può riguardare più determine. Serie, numero e data vengono memorizzati nella pubblicazione. Per correggere gli estremi si aggiorna quel record. Una determina priva di riscontro rimane con riferimento nullo. NULL esprime informazione non disponibile. Assegnare una pubblicazione fittizia a tutti i casi ignoti li farebbe apparire collegati.

**Relazioni molti-a-molti.** La coppia medico-registro identifica un’abilitazione del medico. La coppia farmacia-AIC identifica una voce di disponibilità. Il dato sulla quantità appartiene alla coppia. Se quantità o abilitazione venissero memorizzate su un solo lato, non si potrebbe capire a quale combinazione si riferiscano.

**Il limite dei vincoli dichiarativi.** Un FK da PIANO a STRUTTURA verifica che la struttura esista. La regola «la struttura deve essere autorizzata per quella indicazione alla data del piano» dipende da più righe e dagli intervalli. Va quindi esplicitata e messa alla prova come regola temporale. L’appendice riporta i vincoli effettivi riga per riga.

## 5 · DDL Oracle e limiti dei vincoli
Il DDL crea 28 tabelle nel nucleo. Le tabelle transazionali, le anagrafiche e le tabelle di provenienza hanno ruoli diversi. Nelle chiavi, `VARCHAR2` conserva identificativi testuali e `NUMBER` descrive importi, quantità, flag o ID numerici. Oracle `DATE` contiene data e ora. Per i casi regolatori il confronto applica le date secondo la granularità e gli estremi documentati. Il `CLOB` consente di conservare un testo di fonte di lunghezza superiore a un campo breve.

- **PRIMARY KEY** identifica una riga e implica unicità e non nullabilità. Una PK composta identifica una combinazione.
- **FOREIGN KEY** verifica l’esistenza del riferimento. La nullabilità della colonna esprime la facoltatività. Una FK non controlla che una struttura fosse autorizzata a una determinata data.
- **UNIQUE** impone unicità per una chiave candidata. In Oracle la semantica dei valori nulli richiede attenzione nelle chiavi composte. Il DDL usa anche un controllo di scelta esclusiva nell’ambito della determina.
- **CHECK** limita il dominio della riga, per esempio flag 0/1, intervalli coerenti e valori ammessi. Un’espressione con NULL può risultare UNKNOWN. L’obbligo di valorizzazione è espresso separatamente con NOT NULL.
- **DEFAULT** fornisce un valore iniziale quando la colonna è omessa. Un default non sostituisce una regola di validità.
- **CREATE INDEX** rende indici espliciti le ricerche più frequenti. Oracle può scegliere uno scan per aggregazioni estese. L’indice non promette accelerazione in ogni piano e ha costo in scrittura.

### Le due catene di relazioni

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

### Un record scartato dal modello resta spiegabile

Il CSV delle erogazioni conteneva 15.943 righe. Sei ripetevano esattamente un evento già presente. La tabella integrata contiene quindi 15.937 erogazioni distinte. Le righe duplicate restano consultabili in SOURCE_ROW e sono segnalate in DATA_ISSUE. Fra i 15.937 eventi, otto sono orfani perché manca una prescrizione certa a cui collegarli. Per questi otto eventi abbiamo quantità e costo, quindi li includiamo nei totali generali. La ripartizione per struttura o ASL richiede invece il collegamento alla prescrizione e al piano. In assenza di quel collegamento, il costo compare nel totale generale e resta senza attribuzione territoriale.

Nel profilo della ricostruzione verificata risultano 1.410 autorizzazioni integrate, 3.216 abilitazioni struttura-registro e 1.735 problemi registrati complessivamente. Questi sono tre conteggi di oggetti diversi. DATA_ISSUE è un registro di eventi di qualità e non va usato automaticamente come numero di record scartati. Una singola riga può contribuire alla base integrata e avere comunque un problema documentato.

Quando si vuole spiegare un numero, si parte dal suo denominatore. Per il controllo delle anomalie durante l’importazione si contano righe o problemi per codice. Per la copertura territoriale si contano strutture distinte. Contare le righe degli atti e chiamarle «numero di strutture» può contare due volte lo stesso soggetto.

## 7 · PL/SQL, transazioni e concorrenza
Il package `HEALTH_RULES` espone `autorizzata`, `verifica_piano`, `crea_prescrizione` e `sostituisci_atto`. La funzione individua l’autorizzazione efficace per struttura, indicazione e data. Le procedure rendono riutilizzabili regole che, applicate solo dall’interfaccia, potrebbero essere saltate da SQL, script o un secondo client. Il chiamante delimita la transazione.

### Che cosa impediscono i trigger
- **Guardia BEFORE STATEMENT.** I trigger di guardia coprono gli oggetti operativi coinvolti, acquisiscono la riga `WRITE_GUARD` con `FOR UPDATE WAIT 5` e la rilasciano al termine della transazione.
- **Periodi autorizzativi.** Il compound trigger controlla che per struttura e indicazione i periodi non si sovrappongano. Un’estremità aperta rappresenta assenza di fine registrata. Gli estremi del confronto sono inclusivi.
- **Piano.** Controlla coerenza di medico e struttura e autorizzazione alla data di emissione. Gli aggiornamenti che altererebbero piani già utilizzati sono bloccati nelle condizioni definite dal trigger.
- **Prescrizione.** Richiede piano esistente, periodo valido e autorizzazione alle date pertinenti. Una prescrizione già erogata è protetta da modifiche incompatibili.
- **Erogazione.** Controlla catena prescrizione-piano, date, principio dell’AIC e compatibilità tra tipo di farmacia e canale. Il trigger composto aggrega le quantità a fine istruzione quando può leggere la tabella completa.
- **Sostituzione.** La relazione completa chiude le precedenti autorizzazioni all’ultimo giorno prima del subentro. Il richiamo mantiene il riferimento. Verifiche, aggiornamenti e scrittura del legame fanno parte della stessa transazione.

### Scritture concorrenti sulla stessa autorizzazione
Immaginare che la sessione A chiuda l’autorizzazione e che B emetta una prescrizione basandosi sulla stessa autorizzazione. Due controlli corretti presi singolarmente possono dare una conclusione incompatibile. Con la guardia, B attende o riceve timeout e riprova l’intera operazione dopo che A ha fatto commit o rollback. Le letture di dashboard continuano con la consistenza di lettura Oracle. Il costo è serializzare anche scritture indipendenti. La guardia globale è deliberatamente semplice per il progetto universitario, con possibilità futura di partizionamento e ordine di blocco deterministico.

**Tabella mutante.** Leggere la stessa tabella in un trigger row-level può generare ORA-04091. Il compound trigger accumula i riferimenti nelle sezioni per riga e verifica l’aggregato nella sezione AFTER STATEMENT. Un inserimento multi-riga viene giudicato sul risultato dell’istruzione.

### Due invarianti con una sequenza completa

**Quantità.** Supponiamo una prescrizione valida da una confezione. Una singola istruzione INSERT SELECT propone due erogazioni da una confezione. Dopo l’istruzione il trigger composto trova due confezioni a fronte di una prescritta e genera un errore. Oracle annulla tutte le righe di quell’istruzione. Il collaudo ha verificato che il conteggio residuo sia zero. Nel trigger è sufficiente controllare la prescrizione una sola volta anche quando compare in più righe della stessa istruzione.

**Autorizzazioni.** Un periodo va dal 1° gennaio al 30 giugno, estremi inclusi. Un secondo periodo che inizia il 30 giugno si sovrappone al primo. Il 1° luglio è invece una data distinta. Quando un nuovo atto subentra il 1° luglio, una sostituzione completa documentata può chiudere il vecchio intervallo il 30 giugno. Se la stessa istruzione cerca di introdurre un intervallo conflittuale, Oracle lo rifiuta.

**Concorrenza.** La transazione raggruppa modifiche che riescono o vengono annullate insieme. Nell’Atlante del farmaco una scrittura critica tenta di prendere una riga di guardia prima di procedere. Una seconda sessione che vuole scrivere nella stessa sezione attende o riceve il timeout. Il lock rimane fino al commit o al rollback. Una lettura della dashboard usa la consistenza Oracle a livello di istruzione sotto READ COMMITTED. Un lock applicativo globale è verificabile e semplice, e può rallentare molte scritture indipendenti. La prova a due sessioni controlla il comportamento previsto, senza stimare la capacità massima del sistema.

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

### Dalla domanda alla cifra, con un esempio numerico

Supponiamo che due pazienti abbiano un piano attivo il 30 settembre. Nel periodo soltanto uno dei due ha avuto erogazioni e ne ha avute due, per 30 e 70 euro. I pazienti attivi sono due. I pazienti con erogazioni sono uno. La spesa media per paziente con erogazioni è 100 euro. Dividere per due darebbe una risposta a una domanda diversa. Sommare distinti mensili può contare due volte la stessa persona.

Un record di costo può essere attribuito a un’area soltanto se esiste il contesto necessario. Se una prescrizione manca e l’area è ignota, l’erogazione rimane conteggiata nella spesa complessiva. Quando i filtri restringono a una struttura, un evento orfano non viene assegnato alla struttura per inferenza. Il riepilogo segnala le orfane a livello globale.

Spesa per area e spesa per principio richiedono grane diverse. Per il totale dei cinque principi più costosi si sommano prima tutte le erogazioni di ciascun principio, poi si ordina. Una classifica dei singoli abbinamenti area-principio potrebbe far comparire più volte lo stesso principio. Nell’interrogazione dimostrativa l’ordinamento usa anche il nome del principio per rendere stabile una parità di spesa.
## 9 · Revisione Oracle e impatto misurato

### Prima e dopo nel riepilogo della dashboard

**Prima.** Al cambio dei filtri, la dashboard chiedeva cinque indicatori in una sola risposta. La query aveva cinque sottoquery. Una contava i piani attivi alla data scelta e una rileggeva lo stesso insieme per contare i pazienti distinti. Altre tre calcolavano la spesa, il numero di erogazioni nel periodo e il conteggio delle orfane. Ciascun ramo esprimeva il proprio calcolo e accedeva di nuovo alle fonti che gli servivano.

**Dopo.** Abbiamo raggruppato i calcoli che condividono la stessa base. Il ramo piani applica il filtro alla data di riferimento e calcola insieme COUNT(*) e COUNT(DISTINCT paziente_codice). Il ramo spesa filtra le erogazioni nel periodo e calcola la somma dei costi, il numero degli eventi e il conteggio condizionale delle orfane. Ciascun aggregato produce una riga. La CROSS JOIN affianca le due righe e restituisce tutti e cinque i valori nella stessa riga della dashboard.

Se non ci sono erogazioni nel periodo, COUNT restituisce zero e NVL converte la somma nulla in zero. Se si seleziona un’ASL o una struttura, il conteggio delle orfane resta zero perché quei costi non hanno un’attribuzione verificata. Abbiamo confrontato i valori prima e dopo anche con una struttura, un’ASL, un’area assente e una finestra vuota. I risultati coincidono nei cinque casi verificati per il riepilogo.

La ricerca di un’autorizzazione puntuale usa una scelta fisica distinta. L’indice IX_AUT_RICERCA mette in testa struttura e indicazione, così Oracle può individuare la porzione dell’indice che corrisponde a quella coppia. La condizione sulla data iniziale restringe poi la ricerca agli intervalli già iniziati. L’efficacia dipende anche dalla data finale, che può essere assente. Il benchmark qui sotto misura la riscrittura del riepilogo e, separatamente, quella dei recepimenti.

### Gli altri interventi

- **Recepimenti GU–Regione.** Il modello prevede due tipi di ambito: farmaco nel suo complesso o singola indicazione. Prima un JOIN con OR copriva entrambe le possibilità. Ora due rami con uguaglianze esplicite trattano i due tipi. UNION ALL li riunisce e DISTINCT conserva la grana finale. Per capire il perché, una determina di ambito generale può toccare più indicazioni della stessa area, ma non per questo rappresenta più ritardi per lo stesso atto e la stessa area.
- **Controlli di esistenza.** Dove la risposta serve soltanto a sapere se c’è una riga pertinente, il controllo può fermarsi alla prima. In PL/SQL i conteggi usati come test booleano sono limitati con ROWNUM. Restano completi gli aggregati in cui contare tutte le righe è parte della metrica.
- **Scritture multi-riga.** Il trigger delle quantità memorizza le chiavi delle prescrizioni interessate e aggrega una volta per chiave dopo lo statement. Due erogazioni della stessa prescrizione richiedono quindi un solo controllo aggregato in quell’istruzione. Il controllo si applica al totale risultante e mantiene il rollback.
- **Dominio delle erogazioni.** CHECK rifiuta canali diversi da distribuzione diretta e per conto. Il trigger verifica il tipo della farmacia, dato che tale informazione si trova in un’altra tabella. Il primo controllo vale sulla riga. Il secondo esprime una regola tra tabelle.

### Come leggere il piano e il benchmark

Oracle può scegliere scansioni, indici e algoritmi di join diversi per filtri diversi. Un indice che aiuta una ricerca selettiva può essere superfluo con un intervallo molto ampio. In laboratorio abbiamo confrontato la stessa coppia di query sulla stessa istanza Oracle Free 23, sullo stesso dataset e con gli stessi parametri. Il confronto verifica le righe restituite. Le letture logiche indicano accessi ai blocchi, anche quando il blocco è in cache. Il tempo è il tempo misurato dal client locale fino al fetch completo. Sono grandezze diverse.

- **Riepilogo generale.** 1.795,79 → 568,71 letture logiche per esecuzione, circa il 68% in meno. Mediana 16,810 → 8,679 ms.
- **Riepilogo per struttura.** 1.027,50 → 568,71 letture logiche. Mediana 11,672 → 6,699 ms.
- **Riepilogo per ASL.** 1.016,43 → 568,71 letture logiche. Mediana 12,282 → 7,481 ms.
- **Riepilogo senza righe pertinenti.** Sono state verificate sia un’area assente sia una finestra temporale vuota. Il riepilogo mantiene la riga di risposta e i valori attesi.
- **Recepimenti.** 106,36 → 75,43 letture logiche. Mediana 2,358 → 2,043 ms. Le due versioni restituiscono le stesse 105 righe.
- **Ripetizioni.** La mediana usa 12 passaggi per variante dopo due riscaldamenti. Le letture logiche provengono da BUFFER_GETS/EXECUTIONS e includono tutti i 14 passaggi.

### Lettura guidata di un piano

Nel piano del riepilogo aggiornato (hash 336471896), ciascun ramo produce un aggregato. Il ramo dei piani mostra un `HASH GROUP BY` per trattare le identità distinte e accessi completi a `PIANO`, `INDICAZIONE` e `PAZIENTE`. Il `NESTED LOOPS` in cima combina i risultati dei due aggregati, ciascuno stimato a una riga. I full scan sono compatibili con una richiesta ampia. Il risultato migliorato deriva dalla riduzione del lavoro complessivo che abbiamo misurato.

Nel piano salvato dei recepimenti, Oracle stima 125 righe per `V_RECEPIMENTI`. Il confronto eseguito ne restituiva 105. Una stima serve al motore per scegliere il piano. Il numero effettivo si ricava dall’esecuzione. Per osservare le due colonne nello stesso piano, lo script `sql/07_piani_esecuzione.sql` esegue un’interrogazione con `GATHER_PLAN_STATISTICS` e interroga `DBMS_XPLAN.DISPLAY_CURSOR` con `ALLSTATS LAST +PREDICATE`. `E-Rows` sono le righe stimate, `A-Rows` quelle osservate e `Starts` quante volte è stato avviato il passo. Le righe osservate possono essere cumulative su più avvii. Il piano si legge seguendo i rientri e i predicati, partendo dagli accessi ai dati.

### Che cosa possiamo concludere

Il primo risultato riguarda la correttezza: i dati restituiti non cambiano nei casi verificati e Oracle respinge le scritture non conformi testate. Il secondo riguarda il lavoro: il motore attraversa meno blocchi nei percorsi misurati. Il terzo riguarda l’uso della dashboard: meno lavoro per un’operazione ripetuta può ridurre il costo di molti filtri consecutivi. Per quantificare il vantaggio sotto carico simultaneo o in produzione occorrerebbe un altro esperimento.

I piani, i risultati JSON e il ragionamento sulle dipendenze sono in docs/verifica-sql. Lo script sql/07_piani_esecuzione.sql mostra come raccogliere un piano con righe effettive e predicati. Le prove Oracle hanno verificato 13 trigger attivi, zero oggetti non validi, 15.937 fatti di spesa a chiave distinta e 8 orfane. Sono stati eseguiti dieci test Oracle del nucleo e nove interrogazioni dimostrative. Il test che richiede le utenze del portale esteso era fuori dal laboratorio del nucleo.

## 10 · Monitoraggio, isolamento e continuità
- **Liveness.** `GET /api/health` indica che il processo applicativo risponde. Può riuscire prima che Oracle sia disponibile.
- **Readiness.** `GET /api/ready` verifica il percorso verso il DB e restituisce dataset, revisione regolatoria e stato del warehouse se accessibile. L’indisponibilità si manifesta come errore controllato, non come tabella vuota con zeri fittizi.
- **Oracle.** L’immagine del compose dispone di un health check e il volume separa persistenza e vita del container. Persistenza e backup risolvono problemi differenti.
- **AI.** Systemd supervisiona modello e gateway separati. Il gateway verifica digest, dimensioni, protocollo, capacità e timeout. L’API restituisce errore controllato quando il modello è occupato o indisponibile.
- **Worker.** Voce, parser PDF ed estrazione degli atti hanno socket e confini propri. Una unit socket deve ascoltare perché il servizio possa essere attivato su richiesta. Questa distinzione spiega il problema audio riscontrato a dicembre.
- **Fonti farmacie.** Il monitor delle fonti raccoglie il riscontro tecnico, mentre le osservazioni hanno data e affidabilità. Un errore di accesso non equivale a indisponibilità del farmaco.
- **Sicurezza operativa.** ClamAV separa scansione e aggiornamento definizioni. La validità delle firme viene controllata. Audit, backup, ritenzione e log dei servizi hanno responsabilità diverse.
### Backup, prova di ripristino e replica

**Prova eseguita.** Il 12 novembre 2026 Oracle Data Pump ha esportato lo schema HEALTH a uno SCN fissato, cioè a una fotografia coerente del database. Il dump è stato importato con REMAP_SCHEMA in uno schema temporaneo e bloccato, dentro FREEPDB1 nello stesso container Oracle sul server Neltharion. Sono state confrontate le impronte del contenuto di 54 tabelle e 132.941 righe. Le impronte coincidevano. La ricompilazione ha lasciato zero oggetti non validi e lo schema di prova è stato rimosso. Export e import hanno impiegato circa 69 e 48 secondi. Una copia cifrata del dump è stata trasferita sul Mac, con impronte di trasferimento coincidenti e chiave custodita separatamente.

**Piano di esercizio.** La frequenza proposta per Data Pump è un export ogni 24 ore, con sette copie giornaliere e quattro settimanali. Dopo ogni ciclo, il dump cifrato può essere trasferito su un server di backup con un indirizzo IP diverso oppure su una macchina locale dedicata, verificandone l’impronta. Un archivio di dump permette di recuperare le copie disponibili. Una seconda istanza Oracle isolata, su un host distinto ancora da scegliere, può importare tali copie per mantenere una replica logica differita.

**Stato della pianificazione.** L’export di collaudo è stato avviato manualmente. Il ciclo giornaliero e l’host di replica restano da configurare. Gli obiettivi proposti sono RPO di 24 ore, ossia la massima finestra di perdita dati prevista come obiettivo, e RTO di due ore, ossia il tempo obiettivo per rimettere in servizio il sistema. Le durate del test riguardano il dump e l’import nello schema di collaudo. Un’interruzione dell’intero host richiede una prova che includa anche applicazione, configurazione e verifica del servizio.

Un guasto audio può convivere con un assistente testuale funzionante, come un guasto del modello può convivere con una query deterministica. L’errore va localizzato sul percorso, evitando restart indiscriminati. Le misure riportano ambiente, data e percorso verificato.

## 11 · Privacy, sicurezza e autorizzazioni
Il portale separa identità, ruolo e autorizzazione sulle risorse. Sessioni revocabili, cookie con attributi protettivi in produzione, controlli di origine e token CSRF limitano l’uso involontario di credenziali dal browser. MFA TOTP e codici di recupero proteggono i ruoli che la richiedono. L’utente accede con account, non mediante il solo identificativo personale. Le deleghe sono esplicite, revocabili e documentate. L’accesso straordinario al fascicolo richiede motivazione e audit. Il direttore analizza la struttura associata al proprio account. L’amministratore e il revisore svolgono compiti diversi.

### Che cosa viene trattato e chi può accedervi

**Dati pubblici.** Atti regolatori, centri autorizzati, indicazioni e fonti amministrative si consultano per la finalità informativa del progetto. Ogni risultato pubblico ha un perimetro di fonte e di data. I dati clinici forniti nella traccia sono sintetici. Gli account, le credenziali e gli eventuali documenti caricati nel portale appartengono a un altro perimetro e richiedono le protezioni descritte qui.

**Identità e credenziali.** Le password sono verificate con hash scrypt e salt per account. La ricerca di un codice fiscale usa un indice HMAC con una chiave separata. Il valore recuperabile è cifrato, come i documenti privati, tramite Fernet. L’API custodisce le chiavi nella configurazione privata. La sessione identifica l’utente, il ruolo definisce le operazioni disponibili e il controllo della risorsa verifica che l’utente possa effettuare quella specifica operazione.

**Richieste e accessi.** In produzione HTTPS protegge il trasporto. Le API usano limiti di richiesta, controlli di origine, CSRF sulle operazioni previste e intestazioni come Cache-Control: no-store. Il browser espone interfacce differenti per ruolo, ma il server verifica permessi e struttura a ogni operazione pertinente. L’audit traccia operazioni significative quali accesso clinico, caricamento, download, revoca delle deleghe e apertura dell’accesso straordinario. Il progetto distingue la tracciabilità delle operazioni dalla conservazione di un contenuto clinico.

**Oracle e assistente.** Il proprietario che installa il DDL, l’utenza operativa del portale e gli accessi di lettura hanno finalità distinte. Le query predefinite passano i parametri come bind. Nell’analista Text-to-SQL, una SELECT deve superare la convalida ed è eseguita con accesso in sola lettura dopo conferma. Per una domanda al widget, il modello decide un intento tipizzato. L’API determina perimetro e permessi indipendentemente da ciò che propone il modello. Il fallback esterno richiede scelta esplicita, è soggetto a quota e riceve vocabolario pubblico minimizzato.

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

## 12 · IA testuale: che cosa fa e come è stata addestrata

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
Il percorso breve riconosce le domande previste e restituisce sempre lo stesso tipo di azione per lo stesso input normalizzato. Comprende filtri comuni di spesa, conformità, piani, recepimenti, centri e registri. La revisione per l’orale aggiunge il caso Cabozantinib e il riconoscimento di periodi testuali espliciti in coda a domande note. Su quattro chiamate HTTPS di verifica, il server ha dichiarato catalogo_locale e le risposte sono arrivate in 289–658 ms. Sono campioni singoli con rete e database inclusi, senza confronto controllato con Qwen. La data testuale passa dallo stesso parser locale, che ammette ISO, giorno/mese/anno, anno e ultimi N giorni nelle forme previste. Un periodo non valido genera un errore chiaro. I campi form espliciti prevalgono sulla data estratta. Il testo non riconosciuto rimane nel flusso di interpretazione libera. Se una ricerca per principio non ha esito e il nome manca dal catalogo, il sistema può proporre una correzione supportata dai nomi presenti. La trascrizione «bossini dei nib» fa proporre ivosidenib quando il principio è in archivio. Il web offre una domanda corretta con la data originale, mentre al telefono la persona può ripetere il nome. Un nome già riconosciuto senza centri alla data richiesta produce invece un esito documentale vuoto.

L’interprete deterministico riduce l’attesa evitando una chiamata al modello e può rispondere mentre lo slot dell’LLM è occupato. Non memorizza i risultati Oracle. I dati sono riletti quando la domanda viene eseguita, con la stessa autenticazione e gli stessi limiti. “Deterministico” descrive il riconoscimento e la scelta dell’azione, mentre i dati cambiano con sorgenti, snapshot e filtri.

### Una domanda, una vista e una query scritta a mano

La domanda «Quanti atti regionali sono stati emanati il giorno 12 settembre 2024?» viene riconosciuta dalle regole dell’assistente. L’Atlante del farmaco normalizza la data in 2024-09-12 e la passa come parametro alla query predefinita. La vista V_ATTI_REGIONALI_GIORNO raggruppa le righe di ATTO per giorno, così un atto conta una volta anche quando riguarda più indicazioni. La query restituisce zero per un giorno assente dalla vista. Per la data di prova Oracle restituisce sei atti. Il widget mostra l’origine della risposta e la query in Dati, interrogazione e fonti.

Nello stesso widget, un utente autorizzato alle analisi può scrivere una SELECT. Il widget riconosce la parola SELECT e mostra l’anteprima su più righe, con parole chiave evidenziate e parametri separati. Dopo la conferma, l’Analista esegue la query in sola lettura sulle viste consentite e riporta il risultato in tabella. L’amministratore e il direttore autenticato con MFA accedono secondo il proprio perimetro. Il profilo base riceve un rifiuto prima dell’esecuzione. La domanda sulla data e la SELECT scritta a mano seguono entrambi un percorso senza chiamata al modello.

### Modello locale e fallback
Il gateway Ollama è isolato e limitato nel modello, nelle operazioni e nel payload. La versione documentata usa contesto 4096 e temperatura 0 per il testo. Un limite basso di concorrenza impedisce l’accodamento illimitato. L’operazione verso GPT è facoltativa per richiesta, passa da un perimetro di testo pubblico ridotto ed è soggetta a quota conservativa. Le cartelle cliniche non vengono consegnate al fallback. Il fallback aiuta a interpretare la richiesta quando il locale fallisce, mentre Oracle resta responsabile dei risultati.

## 13 · Analista SQL: il caso in cui l’IA propone una query
L’analista avanzato ha un flusso distinto e accesso professionale. Il modello riceve lo schema delle viste aggregate consentite per il profilo e propone una SELECT. Le viste coprono spesa, conformità, centri e numero giornaliero di atti. Il profilo determina quali viste può interrogare. SQLGlot analizza l’albero sintattico nel dialetto Oracle. Il sistema ammette una vista consentita e controlla colonne, funzioni, struttura e limite. Joins, subquery e comandi di modifica sono fuori dal sottoinsieme scelto. I letterali vengono convertiti in bind. Vi sono controlli semantici mirati, per esempio l’uso di GROUP BY per una richiesta che dice “per ASL”.

La query viene mostrata e l’esecuzione richiede una conferma con ticket firmato. In esecuzione si rivalidano ticket, permesso, scope e SQL. Nelle viste soggette al perimetro di struttura il direttore riceve il filtro della propria struttura. Il conteggio degli atti per giorno riguarda l’archivio pubblico regionale. Oracle usa un account in sola lettura, transazione READ ONLY, timeout e un massimo di 100 righe restituite. Si legge fino a 101 per segnalare la troncatura. L’audit conserva il tipo di vista e un’impronta ridotta dell’operazione. Il parser controlla l’istruzione ammessa. L’account con privilegi minimi limita ciò che il processo può leggere in Oracle.

Una SQL sintatticamente valida può formulare una metrica sbagliata. Si controllano grana, date, unità, denominatore e corrispondenza alla domanda. Le query di 05_query.sql consentono di verificare le metriche indipendentemente dal modello.

## 14 · Voce: STT, LLM e TTS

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

### Lettura rapida sul sito e chiamate in ingresso

La revisione aggiunge formulazioni dirette su centri, ospedali e principio attivo. Il testo arriva appena l’API ha verificato la richiesta e interrogato Oracle. Nei browser che dispongono di una voce italiana locale, il dispositivo può leggere subito una versione breve della risposta, senza chiedere al server di generare un WAV. La voce sintetica autorizzata rimane un’opzione esplicita. Il worker locale continua a trascrivere l’audio del microfono e le misure di generazione della voce sintetica appartengono a un percorso distinto.

Un input ammesso ma ambiguo può passare al modello locale, con un timeout di trasporto di 1,5 secondi. Sul web, se l’utente ha abilitato il fallback, la chiamata esterna usa un timeout di connessione o lettura di 2 secondi, oltre alla minimizzazione e al budget configurato. Questi limiti riducono le attese del modello. Il tempo completo comprende anche rete, accodamento, database, fine frase, trascrizione e riproduzione.

L’adattatore per chiamate in ingresso usa la configurazione Twilio Voice già adottata in Row Tech. Il provider invia le callback HTTPS all’Atlante del farmaco. L’API verifica firma, conto e numero destinatario. Il saluto identifica il servizio automatico e avvisa che la domanda sarà trascritta, poi apre direttamente l’ascolto. La callback di risposta deve presentare un’autorizzazione temporanea legata alla chiamata (CallSid) e al turno. Il percorso consulta le fonti pubbliche dell’Atlante del farmaco per autorizzazioni, confezioni, ritiro, strutture, atti e studi. Lo stesso archivio Oracle del sito risponde alle ricerche con data esplicita, anche se pronunciata come «il primo gennaio duemilaventiquattro». La risposta riporta il dato disponibile e propone una seconda domanda. La chiamata si chiude con il rifiuto, il silenzio o alla fine del terzo turno. Le istruzioni ricorrenti sono testi fissi. In produzione Twilio riproduce le clip predisposte con la voce Luca - Warm Italian Narrator di ElevenLabs su URL firmati. Il percorso usa eleven_flash_v2_5 e audio telefonico μ-law mono a 8 kHz. Bianca Neural è la voce di ripiego. Le risposte nuove possono essere sintetizzate inviando solo il testo pubblico da pronunciare. Atlante del farmaco rilegge la fonte pertinente, per esempio Oracle per le autorizzazioni, prima di riusare l’audio corrispondente. Il fallback del telefono interpreta richieste pertinenti esclusivamente con il modello locale. Dati di pazienti, cartelle, dashboard riservate, consigli terapeutici ed esecuzione di SQL proposto sono fuori dal perimetro telefonico.

L’Atlante del farmaco non scrive audio, trascrizioni o numero del chiamante nelle tabelle o nei log applicativi di questo flusso. Il provider tratta la chiamata e la trascrizione per offrire il servizio. Conservazione e trattamento lato provider richiedono una verifica con le impostazioni del conto utilizzato. L’adattatore viene provato con callback firmate e scenari di rifiuto. Il tempo reale udito dal chiamante richiede una misura dalla linea telefonica. Il numero in ingresso è collegato a health.rowtech.it, dove l’API risiede sul server. Il telefono del chiamante e il computer usato per il collaudo sono client indipendenti.

## 15 · Farmacie, centri e ricerca sul farmaco
Il catalogo pubblico AIFA, le abilitazioni e i punti di consegna derivano da fonti differenti. Lo sportello documentato viene associato al singolo AIC attraverso due evidenze: identificazione univoca della confezione e protocollo/servizio che ne determina il canale di erogazione. I collegamenti sono campani e rappresentano condizioni, come prima consegna in farmacia ospedaliera o prosecuzione alla ASL di residenza. Le API espongono separatamente i centri e le modalità di ritiro. I medicinali di uso comune sono stati esclusi dal perimetro specialistico della ricerca, con eccezioni verificate nel catalogo dedicato.

Nella verifica del 15 dicembre 2026, la sezione Farmacie contava 23.104 confezioni AIC cercabili. La fotografia dei percorsi di ritiro conteneva 601 AIC con almeno uno sportello documentato e 4.765 coppie AIC-sportello distribuite su 73 sedi con almeno un abbinamento. Il registro dei punti di distribuzione diretta comprendeva 77 sedi. Le quattro cifre misurano il catalogo, i collegamenti documentati e le anagrafiche. La disponibilità viene verificata separatamente al momento della consultazione.

### Autocompletamento del catalogo e delle sedi

Nel campo del farmaco, dopo due caratteri, il browser interroga l’API del catalogo e propone fino a sei confezioni con nome, formato e AIC. Selezionare un suggerimento cerca la confezione esatta. Il campo Comune, CAP o farmacia usa invece l’anagrafe già caricata nella pagina. Permette di scegliere un comune, un CAP o una sede. La scelta restringe l’elenco e la mappa evidenzia la farmacia selezionata quando ha coordinate. Entrambi i menu permettono la scelta da tastiera.

### Come funziona il monitor delle disponibilità

```mermaid
flowchart LR
A["Confezione selezionata · AIC"]
B["Sito della farmacia · verifica"]
C["Oracle · HF_GIACENZA"]
D["Scheda del farmaco · fonte e orario"]
A --> B --> C --> D
```

Per le confezioni previste dal monitor, l’endpoint delle disponibilità può accodare una ricerca per AIC. L’Atlante del farmaco consulta un insieme di siti delle farmacie registrate come fonti. Per associare la pagina al prodotto e alla sede confronta il codice AIC e l’indirizzo. Il worker prende in carico le ricerche in coda, interpreta il riscontro della pagina e ricontrolla le rilevazioni scadute mentre sono abilitati i ricontrolli.

Oracle conserva lo stato operativo in HF_RICERCA e le rilevazioni in HF_GIACENZA. Nella seconda tabella la chiave è la coppia AIC e fonte. La riga riporta l’URL, l’esito, l’ora del controllo e fino a quando il dato è considerato recente. I package HF_RICERCHE e HF_MONITOR riservano il lavoro alla singola elaborazione e registrano l’esito. L’API separa conferme, segnalazioni e assenza di un dato recente. Quando il controllo è ancora in corso, la pagina espone lo stato. Una farmacia può essere presente nell’anagrafe anche senza una fonte di disponibilità consultabile.

**CercaFarmaco.** Per le confezioni previste, l’Atlante del farmaco genera un collegamento che apre sul portale esterno la ricerca dello stesso AIC. L’osservazione restituita dall’Atlante del farmaco proviene dai siti delle farmacie collegate e si può consultare dalla fonte mostrata accanto al risultato.

Riferimenti nel repository. [Worker e ricontrolli](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/health/pharmacy_worker.py), [registrazione lato Python](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/health/pharmacy_store.py), [tabelle e package Oracle](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/sql/extra/11_pharmacies.sql), [API disponibilità e CercaFarmaco](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/health/pharmacies.py#L155).


## 16 · Collaudo, limiti e lavoro del gruppo
Le prove appartengono a categorie diverse. I test unitari controllano parsing, sicurezza applicativa, assistente e regole. I test su Oracle verificano le transazioni, il lock concorrente, la compilazione degli oggetti e gli aggregati. Le prove HTTP misurano il prodotto servito. Le prove del worker verificano WAV, trascrizione e fallback di errore. I log di Data Pump e le impronte del restore dimostrano una prova di ripristino, non la continuità del servizio in ogni guasto.

Il collaudo del 12 dicembre ha passato 234 test senza Oracle di esercitazione, con 54 casi Oracle deselezionati e due avvisi di deprecazione. L’integrazione Oracle è documentata nelle evidenze della consegna. La revisione Oracle del 15 dicembre ha un proprio perimetro descritto nel capitolo sulla prestazione. L’esecuzione del 12 dicembre ha utilizzato socket Unix locali per il collaudo dei worker. La verifica live ha usato API pubbliche e controlli mirati sulle unità, senza caricare nuovi dati clinici o modificare la revisione regolatoria.

### Limiti delle fonti e del collaudo
- Le fonti amministrative possono essere incomplete, talvolta ambigue, con calendari diversi. La riconciliazione richiede evidenza istituzionale e talora revisione umana.
- Lo schema ha una guardia globale sulle scritture e il motore vocale è CPU-bound sulle frasi nuove. Sono compromessi espliciti da misurare prima di scalare.
- La disponibilità degli sportelli documenta un percorso e una sede, non la giacenza. L’AI non sostituisce un’autorizzazione, una valutazione clinica o un operatore.
- Le versioni storiche dei documenti possono mostrare il modello precedente. Separare sorgenti e grafici correnti, stato della base effettiva, proposta di migrazione ed evidenze storiche.
- Il codice è per esercitazione. Un uso con dati reali richiederebbe decisioni formali, revisione del trattamento, test di sicurezza e procedure operative dedicate.

## 17 · Ricostruzione, consultazione e consegna

### Prima esecuzione

Per ricostruire il nucleo servono Python, un’istanza Oracle dedicata e il dataset della traccia. Il README descrive come creare l’ambiente virtuale e applicare le dipendenze dichiarate. Con `python scripts/manage.py prepare --archive /percorso/Health.zip` si preparano le fonti originali. `python scripts/manage.py profile` misura le righe prima di scrivere su Oracle. Con `docker compose --env-file .env up -d oracle` si avvia la configurazione locale. `python scripts/manage.py init` inizializza l’ambiente. `python scripts/manage.py install` installa e carica il nucleo. `python scripts/manage.py verify` controlla il risultato. Il README riporta i prerequisiti e i profili disponibili. Eseguire la ricostruzione in uno schema didattico dedicato.

### Ordine degli oggetti

1. **01_ddl.sql** crea tabelle, vincoli e indici. Le tabelle padre esistono prima delle tabelle che le referenziano.
2. **02_caricamento.sql** documenta il punto di ingresso del caricamento. Il runner usa l’importatore Python per interpretare i CSV e inserire i record con bind Oracle. Il dataset del corso è un input.
3. **03_trigger.sql** contiene i trigger. **04_procedure.sql** contiene il package di dominio e le procedure. Il runner gestisce l’ordine effettivo delle dipendenze e il momento in cui attivare i controlli.
4. **05_query.sql** contiene le interrogazioni dimostrative. Le viste di percorso e la raccolta dei piani hanno script dedicati. I moduli di portale e warehouse richiedono le configurazioni e le utenze descritte nei rispettivi README.

### Manutenzione remota e verifica

Per la manutenzione, una sessione SSH permette di eseguire il runner Python sul server. Il runner apre una connessione autenticata a Oracle per installare gli oggetti o caricare i dati. Oracle esegue le istruzioni e gestisce i vincoli e le transazioni. Per ispezionare il database da DBeaver, un tunnel SSH inoltra il traffico del client verso il listener Oracle. Nel normale uso del sito, il collegamento al database parte dall’applicazione FastAPI.

Codex ha assistito nello sviluppo e nella verifica. I comandi documentati si possono ripetere da terminale. Le prove sono gli script versionati, i confronti dei risultati e i piani salvati. L’assistente del sito interpreta domande durante l’uso dell’Atlante del farmaco tramite il percorso deterministico o i modelli configurati. I due strumenti intervengono in momenti diversi.

### Termini usati nelle verifiche

- **Grana.** Che cosa identifica una riga. Nel fatto di spesa è un’erogazione. Nel riepilogo è l’intero perimetro del filtro.
- **Bind.** Il codice SQL contiene un segnaposto. Il valore viene passato separatamente al driver. Oracle può riutilizzare il testo della query e tratta il parametro come un valore.
- **Vista e snapshot.** Una vista relazionale definisce come leggere le tabelle sottostanti. Uno snapshot del warehouse conserva i dati prodotti da un refresh a un’ora precisa.
- **Commit e rollback.** Il commit rende permanenti le modifiche della transazione e rilascia i lock. Il rollback annulla le modifiche non confermate.
- **Lettura logica.** Accesso a un blocco durante l’esecuzione. Un accesso soddisfatto in memoria conta anche se non richiede una lettura fisica.

### Come navigare la consegna

**SQL** raccoglie gli script Oracle e la sequenza di ricostruzione. **RELAZIONE** contiene questo documento. **CODICE** conserva dashboard, applicazione, importatore, test e documentazione. L’appendice del PDF presenta il DDL del nucleo tabella per tabella e una mappa delle API. Per il confronto delle prestazioni, docs/verifica-sql conserva risposte, metriche, piani e risultati dei test. La traccia originale del corso è in docs/traccia-originale.pdf nel repository.

## 18 · Revisione finale e verifica telefonica

### Come si è evoluto il progetto

Il nucleo consegnato ricostruisce il percorso regolatorio e clinico in Oracle a partire dai dati della traccia. Durante la revisione abbiamo allineato i diagrammi E-R al relazionale consultabile sul sito, esplicitato le regole del caricamento e misurato due riscritture SQL mantenendo equivalenti i risultati nei casi verificati. Le evidenze riproducibili sono nel capitolo 9 e in docs/verifica-sql. Nella stessa fase abbiamo completato la ricerca specialistica con le fonti pubbliche del catalogo, le associazioni AIC-sportello e il filtro per data dei centri prescrittori. I tre significati da conservare sono autorizzazione, ritiro e riscontro di disponibilità.

Le modifiche all’assistente web hanno aggiunto azioni deterministiche, interpretazione di periodi, suggerimenti di correzione del nome e lettura rapida da voce locale del browser quando disponibile. Abbiamo ripristinato il socket del worker vocale per l’opzione di sintesi autorizzata. Il canale Twilio è partito da un menu a tasti, poi è passato a saluto breve, ascolto diretto e fino a tre domande. Il sito pubblica il collegamento per chiamare. Per la riproduzione telefonica sono state provate diverse voci e il profilo attivo è Luca, con Bianca Neural di ripiego. L’ultima revisione estende il canale all’insieme delle ricerche pubbliche elencate qui e interpreta le date vocali italiane.

### Fonti interrogabili durante una chiamata

- **Centri prescrittori e atti.** La data entra nelle query Oracle come filtro di efficacia. Le ricerche di percorso distinguono indicazioni, determine AIFA, Gazzetta Ufficiale, atti regionali e registri. Quando un principio ha più indicazioni, il codice IND consente di specificare il percorso.
- **Confezioni e ritiro.** Il catalogo pubblico serve nome, principio e codice AIC. Il dataset campano documenta gli sportelli di farmacie, ASL e aziende ospedaliere. Per chiedere della disponibilità si leggono le segnalazioni recenti già presenti, senza avviare verifiche esterne durante la chiamata.
- **Sedi e ricerca clinica.** L’anagrafica pubblica permette di cercare una farmacia per comune o una struttura di ricovero. Gli studi provengono dall’estratto versionato pubblicato dall’Atlante del farmaco, con ricerca anche per codice NCT. Lo stato letto appartiene a quella fotografia.
- **Forma della risposta.** La voce dà un riepilogo breve e può chiedere un nome, una data o un AIC per precisarlo. I risultati a video offrono elenchi e dettaglio delle fonti. Le funzioni personali e l’analista SQL usano separatamente l’autenticazione web.

### Dal parlato alla data SQL

Il 15 dicembre, la seconda domanda di una chiamata reale è arrivata come «Quali centri erano autorizzati per Ivosidenib il 1º gennaio 2024?». La trascrizione riportava correttamente principio e data. Il parser dell’epoca ha mancato l’ordinale e la formulazione al passato, ha invocato l’interpretazione locale e ha restituito un messaggio generico. Il gestore rispondeva in 2.295 ms e la clip veniva scaricata in 635 ms secondo l’ispettore delle richieste Twilio.

La correzione riconosce le forme testuali e vocali italiane, come «1º gennaio 2024» e «primo gennaio duemila ventiquattro», e converte la data in 2024-01-01. Una data esplicita illeggibile richiede chiarimento. Per la domanda esatta, Oracle restituisce zero centri documentati alla data e il canale lo comunica come esito dell’archivio. Una callback HTTPS firmata di collaudo, ripetuta dopo il rilascio, ha restituito la risposta in 235 ms e ha scaricato la clip in 356 ms. Le due serie provengono da una chiamata reale e da una ripetizione sintetica. Queste misure individuano due segmenti del percorso e non includono il tempo necessario al provider per rilevare fine frase, trascrivere e riprodurre al chiamante.

### Percorso rapido, trattamento dei dati e prove

La catena è Twilio, callback firmata, regole o interprete locale, interrogazione delle fonti pubbliche e audio. Il backend determina il testo dai risultati correnti prima di cercare la clip corrispondente. Se la clip manca, la generazione remota ha timeout di trasporto di 2,2 secondi, usa solo il testo pubblico della risposta e può ripiegare su Bianca Neural. Il telefono usa il fallback locale, quando pertinenza e limiti lo ammettono. Per l’architettura web, Gateway e worker vocali rimangono distinti.

Le callback sono controllate rispetto a firma, conto e numero previsto. I token a scadenza legano autorizzazione e turno alla chiamata. Le clip sono servite tramite URL firmati, con limiti sulle richieste. Atlante del farmaco non persiste il parlato, la trascrizione o il numero del chiamante in questo flusso. Il provider telefonico tratta la trascrizione e i metadati della chiamata secondo il servizio e la configurazione del conto. ElevenLabs riceve il solo testo da leggere. Il canale offre consultazione pubblica e le strutture riservate restano accessibili da sessione web con ruolo abilitato.

Il collaudo applicativo della revisione ha contato 259 test superati e 55 deselezionati nella suite senza Oracle. La risposta Oracle dell’esempio è stata verificata anche dall’API sul sito pubblicato. Sono state provate query di catalogo, ritiro, strutture, atti e studi, oltre al rifiuto delle richieste sui fascicoli. Il capitolo 9 documenta separatamente le prove Oracle di ricostruzione. I dettagli di installazione del telefono sono in deploy/PHONE.md. I sorgenti chiave sono health/assistant.py, health/phone.py, health/phone_catalog.py e health/phone_audio.py.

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
