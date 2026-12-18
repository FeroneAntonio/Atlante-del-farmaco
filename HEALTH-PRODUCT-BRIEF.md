# Atlante del farmaco — brief completo del prodotto web

Versione di lavoro: 12 novembre 2026. Documento condivisibile con il gruppo di Basi di Dati.

## 1. Mandato e direzione

L’Atlante del farmaco collega percorso regolatorio dei farmaci, strutture sanitarie, analisi e area personale. Il punto di partenza è il progetto d'esame con Oracle e FastAPI; la direzione autorizzata è un prodotto web utilizzabile e sviluppabile come startup. In questa fase le app mobili sono escluse dall'implementazione. L'API resta riutilizzabile in futuro da Flutter.

L'ambito geografico iniziale è la Campania, includendo progressivamente ospedali pubblici e cliniche private. La completezza del censimento va dimostrata contro elenchi ufficiali con data e denominatore, non dichiarata perché il sito contiene già alcune strutture.

Il vantaggio che vogliamo costruire è una risposta verificabile: a una data, per una determinata indicazione, quale struttura risulta autorizzata, quale atto lo dimostra, quali informazioni mancano e cosa è cambiato. L'AI facilita l'accesso ai dati; le fonti e Oracle determinano gli esiti.

Non è un progetto Apple Developer Academy: dai materiali e dalle indicazioni dell'utente risulta un progetto per il corso di Basi di Dati. Non vengono attribuite partnership, approvazioni sanitarie o validazioni cliniche non documentate.

## 2. Decisioni già prese

| Decisione | Scelta |
|---|---|
| Backend | FastAPI, confermato dall'utente |
| Database del nucleo | Oracle AI Database Free, già avviato e collaudato |
| Pubblicazione | Server Row Tech; https://health.rowtech.it/ |
| Frontend | HTML semantico, CSS e JavaScript separati, componenti proporzionati; nessun framework aggiunto senza bisogno |
| Prodotto attuale | Web, anche da smartphone; nessuna app nativa o Flutter da consegnare ora |
| AI | Modello locale primario, GPT solo come fallback controllato |
| Modello locale installato | Qwen3 4B tramite istanza Ollama dedicata |
| Voce in ingresso | faster-whisper locale; trascrizione correggibile prima dell'invio |
| Voce in uscita | Qwen3-TTS 1.7B Base, condizionamento audio e testo su un riferimento autorizzato |
| Persona per la voce | L'ultimo professore indicato, Francesco Bonavolontà; consenso esplicito dichiarato dall'utente |
| Grafica | Riferimento principale Photon Health su Awwwards; elaborazione originale, settore ospedaliero/farmaceutico |
| Dati personali | Profilo clinico sintetico del corso. Integrazione con cartelle/FSE reali solo tramite canali ufficiali |
| Autenticazione | Email o codice fiscale verificato insieme a password; il codice fiscale da solo non autentica |
| Estensioni | Tabelle e router separati per mantenere ricostruibile il progetto del docente |

Le precedenti ipotesi sulla voce dell'amico e del professor Moscato sono superate. Non mescolare le loro registrazioni con il profilo attuale.

## 3. Stato reale e prove disponibili

Questa tabella distingue i risultati verificati dalle attività in corso. Non è una dichiarazione di conformità normativa né di idoneità clinica.

| Area | Stato al momento della redazione | Evidenza / lavoro residuo |
|---|---|---|
| Import originale | Completato | 17 CSV, 63.906 righe sorgente conservate, 209 PDF originali, anomalie tracciate |
| Dataset | Identificato | SHA-256 `aaf177ceeb92a168f522dbba7d9b72dfd5f5a7757dbad51d58ac9805ab7eb977` |
| Modello relazionale | Funzionante | DDL, caricamento, PL/SQL, 12 trigger e 4 viste |
| Collaudo nucleo | Completato | 21 test, inclusi 7 Oracle reali; API e PDF fonte verificati |
| Nuovo portale | Online, protezioni collaudate | Test Oracle di isolamento, transazioni e flussi del portale; MFA TOTP, recupero e revoca sessioni; MFA obbligatoria per operatori |
| Totale test eseguiti | 218 passati | Suite completa del 12/11/2026 con Oracle reale; 34 test dedicati al percorso PDF e 29 all’analista SQL |
| Dashboard | Online | Indicatori, filtri, spesa, andamento, conformità, registri e autorizzazioni |
| Nuovo spazio web | Online e in miglioramento | Home originale, elenco strutture, assistente, account, ticket, preferiti, deleghe e scrivania |
| AI locale | Inferenza reale riuscita | Prima prova circa 5 s incluso caricamento; non è ancora benchmark di carico |
| GPT fallback | Attivo e collaudato | Chiave dedicata, consenso per domanda, modello fissato, prenotazione preventiva sotto lock e tetto 5 USD/mese |
| Campioni vocali | Base1.7B selezionata | L’utente la valuta più vicina; qualità e somiglianza finali restano da valutare all’ascolto |
| Dettatura e lettura web | API web collaudate | Percorso autenticato AI→TTS→STT riuscito (200/200), 68,519 s sintesi e2,797 s trascrizione nella prova1.7B; microfono reale ancora da verificare con permesso utente |
| Censimento ricovero Campania | Importato | 130 sedi, 108 codici struttura della versione ministeriale 01/10/2026; altri servizi/accreditamenti regionali da completare |
| Revisione atti | Registro e workflow attivi | Riscontri, secondo revisore, pubblicazione atomica, ritiro e avvisi. Tabelle originali del corso conservate |
| OCR assistito | Lettore e riscontri attivi | Testo/OCR/anteprima per pagina; citazioni, conferme e correzioni versionate. Proposta automatica dei campi e nuovi atti da completare |
| FSE/SPID/CIE | Non collegati | Richiedono accordi, accessi, ambienti e validazioni ufficiali |
| Backup e ripristino | Prova reale riuscita | Data Pump aggiornato: 54 tabelle e 132.941 righe con SHA di contenuto coincidenti; clone senza autenticazione/privilegi, ricompilazione riuscita e pulizia verificata. Dump e runtime cifrati, copia fuori host verificata. Backup periodici e recupero intero host ancora da provare |
| QA 100 agenti | Campagna completata | 3 auditor iniziali + 97 agenti distinti; manifesti e SHA verificati. Prevalentemente statico/mock, con limiti di snapshot. Non equivale a beta umana o prova di carico |

Aggiornare questa sezione dopo ogni rilascio. Non promuovere una funzione a «completata» per il solo fatto che esiste il codice.

## 4. Utenti e bisogni

### Cittadino e caregiver

Cercare strutture e informazioni verificabili senza conoscere la terminologia regolatoria. Confrontare risultati alla stessa data, salvare centri e domande, segnalare informazioni errate. Il caregiver consulta un profilo soltanto con delega valida. L'area personale deve spiegare con chiarezza quando un servizio reale non è collegato.

### Paziente verificato

Consultare il profilo clinico disponibile, piani e visite, organizzare documenti, decidere l'oscuramento, vedere chi ha consultato il proprio spazio, creare e revocare deleghe. Nel contesto attuale si usano esclusivamente i dati sintetici della traccia.

### Medico verificato

Consultare i dati solo nel perimetro autorizzato. Il percorso ordinario di presa in carico deve essere esplicito e verificato; l'emergenza non deve diventare una scorciatoia permanente. L'accesso straordinario richiede ruolo medico verificato, identificazione del paziente, motivazione, scadenza breve e audit. Prima il profilo sintetico, poi i documenti ulteriori necessari, rispettando l'oscuramento.

### Revisore e responsabile dati

Confrontare PDF e campi estratti, risolvere omonimie, distinguere richiamo e sostituzione, verificare efficacia temporale e riferimenti, simulare gli effetti e ottenere la seconda approvazione. La pubblicazione deve produrre una nuova versione documentata, mai una correzione silenziosa.

### Amministratore e beta tester

L'amministratore gestisce inviti e assegnazione dei ruoli. Non ottiene automaticamente accesso a tutte le cartelle per il solo ruolo tecnico. Il tester usa account e dati fittizi, apre segnalazioni riproducibili e verifica le correzioni.

## 5. Percorsi e requisiti del sito

### Home e navigazione

- Presentare chiaramente il servizio e i tre ingressi: trovare un centro, interrogare i dati, accedere al proprio spazio.
- Rendere visibili Campania, data del dataset, copertura parziale e natura sintetica dei dati clinici.
- Collegare dashboard, catalogo, assistente, fonti e area personale senza percorsi nascosti.
- Accessibilità: tastiera, focus visibile, etichette, contrasto, stato delle richieste, riduzione del movimento, aree tocco adeguate.
- Lingua iniziale italiana; eventuale inglese successivo con terminologia sanitaria controllata.

### Ricerca e scheda struttura

- Ricerca per denominazione, comune, provincia, natura pubblica/privata e tipologia quando documentati.
- Distinguere organizzazione, presidio, sede fisica e reparto. Non deduplicare soltanto sul nome.
- Scheda con identificativi fonte, contatti ufficiali verificati, autorizzazioni e accreditamento separati, servizi, ultimo controllo e canale di rettifica.
- Confronto fra centri con stessa indicazione e stessa data. Spiegare criteri e assenze.
- Mappa soltanto dopo geocodifica verificata: niente coordinate inventate o punti approssimati non dichiarati.
- Preferiti e avvisi su aggiornamenti verificati, non su estrazioni AI ancora in bozza.
- «Disponibilità di un trattamento» non implica «posto prenotabile»: le prenotazioni richiedono integrazione reale o un canale di richiesta esplicitamente asincrono.

### Farmaci e autorizzazioni

Separare principio attivo, medicinale, confezione AIC, indicazione, decisione europea, rimborsabilità, abilitazione al registro e autorizzazione regionale. Ogni verifica deve indicare data, centro, indicazione, atto e fonte. Gli esiti sono conforme, non conforme e non verificabile; i casi incompleti non diventano automaticamente positivi o negativi.

Una sostituzione può interessare solo una parte di strutture o indicazioni. Il richiamo di un atto non è una sostituzione. Conservare intervalli e interpretazione delle date inclusive delle fonti.

### Dashboard

1. Pazienti e piani attivi alla data, con definizione di «attivo».
2. Spesa per periodo, ASL, struttura, area e principio attivo; medie con denominatore esplicito.
3. Concentrazione della spesa e andamento mensile.
4. Conformità all'emissione e alla dispensazione, cause e dati non verificabili separati.
5. Ritardi di recepimento GU–atto regionale, evitando moltiplicazioni per confezione.
6. Confronto autorizzazioni regionali e registri AIFA alla stessa data.
7. Qualità: righe sorgente, duplicati, orfani, riferimenti mancanti e anomalie storiche.
8. Esportazione di dati pubblici filtrati con fonte, data e query; niente esportazione clinica indiscriminata.

### Area personale

- Account base aperto; associazioni cliniche e ruoli professionali soltanto tramite verifica e invito vincolato a destinatario e scadenza.
- Login con email o codice fiscale verificato più password. Il CF viene indicizzato con HMAC e conservato cifrato.
- Password con scrypt, sessione opaca conservata come hash, cookie HttpOnly/Secure/SameSite, CSRF e verifica Origin.
- Preferiti, domande salvate e avvisi; limiti per account e possibilità di cancellazione.
- Profilo sintetico, piani, diagnosi, visite e documenti per gli utenti autorizzati.
- Documenti privati cifrati, nomi casuali, fuori dalla webroot, download autorizzato e tracciato.
- Oscuramento rispettato anche per deleghe ed emergenze nel modello attuale.
- Deleghe con destinatario esistente, durata e revoca immediata.
- Registro delle consultazioni del proprio profilo.
- Prima dell'uso con dati reali: MFA per ruoli privilegiati, recupero account sicuro, verifica identità, revoca globale sessioni, politica di conservazione e procedure di incidente.

### Richieste, segnalazioni e strutture

Ticket per bug, dati, supporto, percorso e verifica di una struttura. Ogni ticket ha proprietario, stato, data, conversazione e assegnazione. Il personale autorizzato prende in carico e chiude; gli altri utenti non possono consultare il ticket cambiando ID. Non chiedere dati sanitari nella segnalazione tecnica. Screenshot e allegati richiedono un percorso separato con controllo tipo, dimensioni e oscuramento.

Una richiesta sanitaria inviata tramite il sito non è una prenotazione confermata e non è un canale di emergenza. Il prodotto deve mostrare questo stato in modo chiaro.

### Collegamento del destinatario nelle deleghe

La sola email non concede accesso. Il destinatario genera nel proprio account un codice casuale monouso di 15 minuti, lo condivide privatamente e il paziente inserisce email, codice e durata. Nuova generazione o annullamento invalidano i codici non usati; la delega confermata resta valida fino a scadenza o revoca del paziente. Il backend conserva solo l’hash e vincoli Oracle legano codice e account destinatario; un doppio riscatto concorrente produce una sola delega. Il codice prova il controllo dell’account destinatario, non certifica identità legale o possesso della casella email. I due partecipanti devono verificare direttamente con chi stanno condividendo.

Le deleghe precedenti prive di collegamento rimangono nello storico e non autorizzano consultazioni: occorre crearne una nuova. Prima del rilascio non risultavano deleghe storiche attive. Il controllo MFA dei profili professionali vale anche quando leggono tramite delega. Prove backend e percorso completo da interfaccia in docs/pairing-verifica.json.

## 6. Assistente AI, Text-to-SQL e prossime domande

### Modalità pubblica

La domanda viene interpretata in un'azione tipizzata: riepilogo, spesa, conformità, autorizzazioni, strutture o aiuto. Il backend valida data e parametri ed esegue query parametrizzate del catalogo con un account Oracle in lettura. Il modello non decide i permessi, non modifica il database e non inventa l'esito delle autorizzazioni.

Risposta: frase introduttiva, tabella, filtri, data, query e fonti. Domande incomplete producono una richiesta di precisazione. Non fornire diagnosi, posologie personalizzate o istruzioni cliniche.

I suggerimenti successivi dipendono da intenzione, filtri ed esito. Sono proposte selezionabili, non azioni eseguite di nascosto. Valutarli con un insieme di domande di riferimento e test di pertinenza, non con la sola impressione di fluidità.

### Modalità avanzata per analisti

La prima modalità Text-to-SQL è implementata separatamente dal catalogo pubblico: Qwen genera una SELECT su una delle tre viste aggregate `ha_spesa`, `ha_conformita`, `ha_centri`. Richiede ruolo amministratore/revisore e MFA in produzione. Usa schema curato dal gruppo, parser SQLGlot AST Oracle, funzioni consentite e un account dedicato con soli SELECT sulle tre viste. Valori letterali trasformati in bind, massimo 100 righe visualizzate, timeout Oracle per chiamata di 5 s; anteprima firmata valida 10 minuti e conferma esplicita prima dell’esecuzione. Sono esclusi anche join, sottoquery e CTE in questa prima versione per contenere la complessità. Escludere PL/SQL, DDL/DML, database link, funzioni con effetti collaterali, dizionario e tabelle cliniche. Mostrare SQL e parametri prima dell'esecuzione dove necessario. Il parser non sostituisce i privilegi Oracle.

### Locale e GPT fallback

- Locale primario: Qwen3 4B, output JSON validato con Pydantic, temperatura deterministica e contesto limitato.
- Un'inferenza alla volta nella prima configurazione CPU, con risposta di occupato gestita e ricerca tradizionale sempre disponibile.
- GPT solo con chiave dedicata configurata, consenso dell'utente per la singola domanda, limite giornaliero persistente e limite token.
- Nessun documento o profilo clinico inviato nel fallback. Filtri automatici sugli identificativi sono un ulteriore controllo, non una garanzia di anonimizzazione.
- Registrare latenza, provider e categoria d'errore senza conservare automaticamente testo e dati personali.
- Le chiavi non stanno nel frontend, nel repository o nel pacchetto d'esame.

## 7. Voce

Whisper trascrive; Qwen TTS sintetizza. Non sono lo stesso modello e non serve «addestrare Whisper sulla voce» per ottenere il timbro in uscita.

Fonti attuali autorizzate dall'utente:

- https://www.youtube.com/watch?v=dZFftBfHhJ4
- https://www.instagram.com/reels/DcNi_0BKQOH/
- https://www.instagram.com/reel/DbSukPdqYan/ — solo la parte iniziale indicata.

Il primo riferimento usato era l'inizio del terzo link, circa 10,8 secondi. La versione attiva usa 5,4 secondi di autopresentazione dal reel DcNi, intervallo 5,65–11,05 s. L’utente ha confermato che entrambi gli estratti appartengono al professore e ha valutato il nuovo campione 1.7B «più vicino». È la nuova base di lavoro, non un’approvazione della somiglianza perfetta. I pesi del modello sono fissati a una revisione verificata; nessuna modifica di velocità, tono o normalizzazione viene applicata all’uscita corrente. Il metodo è condizionamento vocale su riferimento: non dichiarare un fine tuning o un addestramento dedicato che non è avvenuto. Il download YouTube dal server è stato bloccato da una verifica anti-bot; il reel Instagram è stato recuperato.

Campioni generati: «Sono Francesco Bonavolontà» e un benvenuto Atlante del farmaco. Rilevare pronuncia, qualità, somiglianza percepita dal titolare e artefatti. Per una voce migliore ottenere una registrazione pulita, unico parlante, senza musica, con frasi foneticamente varie e autorizzazione documentata con scopo/durata/revoca.

Il servizio attivo ha un’identità dinamica separata dall’API, nessuna rete e modelli montati in sola lettura; il percorso scrivibile della copia Whisper è nascosto al processo. I file originali mantengono i loro permessi. La chiave interna di autenticazione è distinta dalla chiave che firma i ticket: quest’ultima resta soltanto nell’API. Stato del consenso separato, aggiornamento durevole e controlli anche dopo la codifica WAV. Uno stato mancante o corrotto non riattiva la sintesi. Il vecchio worker TCP è stato arrestato e disabilitato.

Percorso web: microfono attivato dall'utente, indicatore di registrazione, limite 45 secondi, arresto, trascrizione modificabile, invio volontario. Lettura su richiesta, pulsante stop, dicitura «voce sintetica autorizzata», testo sempre disponibile. Le risposte leggibili vengono firmate dal backend. Quote e worker separato proteggono il server. Revocare il profilo deve interrompere anche la pubblicazione di nuove sintesi.

## 8. Scrivania documentale e simulazione

Flusso finale richiesto:

1. Caricare un PDF pubblico o acquisirlo da fonte ufficiale consentita.
2. Calcolare hash e conservare originale/versione.
3. Estrarre testo; OCR solo dove necessario. Non scambiare un'estrazione vuota per documento senza contenuto.
4. Proporre campi con pagina, passaggio di testo, confidenza e fonte.
5. Revisore confronta pagina e campi, risolve riferimenti e duplicati, annota motivazione.
6. Simulazione: autorizzazioni prima/dopo, strutture/indicazioni/date coinvolte, piani da ricontrollare e conflitti.
7. Secondo revisore decide. Vietata l'auto-approvazione.
8. Pubblicazione atomica tramite procedura dedicata, con privilegi minimi e blocco di concorrenza.
9. Avvisi agli utenti che seguono l'elemento dopo la pubblicazione verificata.
10. Ritiro/correzione versionati; la fonte e la cronologia non vengono cancellate silenziosamente.

La prima versione implementa bozze, stati, controllo versione e simulazione. La simulazione è stata estesa al confronto degli intervalli prima/dopo: aggiunta e chiusura producono delta distinti sui piani alla data di emissione; la chiusura richiede un ID preciso ed è efficace dalla data indicata. Il collegamento strutturato atto/principio è distinto dalla verifica semantica del PDF. Il passaggio di approvazione editoriale non significa che lo storico Oracle sia già stato aggiornato. Lettura OCR e riscontri per campo sono ora attivi con cronologia e seconda attestazione; pubblicazione atomica, ritiri e avvisi personali sono descritti nel rilascio seguente.

## 9. Architettura effettiva

```text
Chrome / browser web
  -> HTTPS Apache (sito ISPConfig dedicato)
     -> file statici Atlante del farmaco
     -> /api -> FastAPI su 127.0.0.1:18346
        -> Oracle su 127.0.0.1:11521
           health_read: dati pubblici in lettura
           health_portal: DML sulle sole tabelle hp_ e lettura clinica necessaria
           health_analyst: SELECT su tre sole viste aggregate
           health proprietario: migrazioni/manutenzione, mai nel runtime web
        -> gateway Unix privato -> Ollama Atlante del farmaco in rete isolata, senza porte host
        -> worker voce su socket Unix privato 0600, identità distinta e rete disabilitata
        -> GPT esterno solo se configurato e consentito
```

L'istanza Ollama preesistente su 11434 appartiene ad altro uso e resta separata. Oracle e AI non sono esposti pubblicamente. Il deploy applicativo usa l'utente SSH del sito; le configurazioni generate dal pannello si gestiscono tramite ISPConfig. I segreti sono fuori dalla webroot e dal Git.

Directory: `sql/` nucleo del corso, `sql/extra/` estensioni, `health/` backend, `health/portal/` account e percorsi privati, `health/static/` interfacce, `scripts/` operatività, `tests/` collaudo, `docs/` evidenze. Mantenere il pacchetto del docente ricostruibile anche se il prodotto cresce.

## 10. Server, peso e prestazioni

Rilevamento eseguito sul server candidato: Ubuntu 24.04, i9-9900K con 16 CPU logiche, circa 126 GiB RAM, circa 100 GiB disponibili nel momento del controllo; volume `/var` circa 7,2 TB con 6,4 TB liberi. La partizione root è molto più piccola: circa 20 GB, 4,5 GB liberi al controllo. Questi sono valori puntuali, non una garanzia nelle ore di punta.

| Voce | Peso osservato / limite |
|---|---|
| Materiali del docente | Circa 122 MB, 17 CSV + 209 PDF |
| Immagine Oracle | Circa 10,1 GB, archiviata sotto `/var` |
| Container Oracle | Limite 2 CPU, 4 GB RAM al container; valgono separatamente i limiti dell'edizione Free |
| Immagine Ollama | Circa 5,1 GB |
| Qwen3 4B | Circa 2,5 GB su disco |
| Container LLM Atlante del farmaco | Limite 4 CPU, 8 GB RAM; una richiesta in parallelo |
| Ambiente voce Python CPU | Circa 2,2 GB al primo rilevamento |
| Cache voce e riferimenti | Circa 7,5 GB storici + 486.212.412 byte di copia Whisper privata; pesi TTS 1.7B e codec circa 4,54 GB |
| API | Limite servizio 1 GB RAM, 150% CPU |
| Antivirus Atlante del farmaco | Scanner massimo 4 GB/1 CPU; updater separato massimo 3 GB/0,5 CPU; socket privato, nessuna porta pubblicata |
| Parser PDF | Identità dinamica distinta, senza rete o segreti; servizio massimo 512 MB/1 CPU, processo parser CPU 4 s e memoria 256 MiB |
| Worker voce attivo | Limite 16 GB RAM, 4 CPU, una sintesi alla volta; picco RSS del benchmark 11,29 GiB; picco cgroup nuovo worker circa 9,79 GiB |
| Documenti utenti | Fino a 5 MB per PDF, 100 documenti per profilo nella prima configurazione |

I limiti dei servizi non sono consumi costanti. La RAM totale disponibile rende plausibile la beta, ma il collo di bottiglia probabile della voce e del modello testuale è la CPU in concorrenza con gli altri siti. Non dedurre il numero di utenti supportati dalla sola RAM.

Misure del nuovo modello 1.7B: campione di 7,60 s generato in 51,833 s, caricamento 4,704 s; picco RSS del processo 11,29 GiB. Nella nuova prova web con modello già caricato: AI locale 11,791 s, TTS 68,519 s, STT 2,797 s, tutte risposte 200. Il breve preflight a freddo aveva impiegato 25,265 s TTS e 5,164 s STT per due secondi di audio. Le misure dipendono da testo, stato del modello e carico; il picco cgroup delle nuove prove è circa 9,79 GiB e usa una metrica diversa dal picco RSS del benchmark. La qualità migliore comporta attese maggiori sulla CPU: non è conversazione in tempo reale.

Servono prove separate su query/dashboard, testo AI, voce, import/OCR e picco misto. Registrare p50/p95, throughput, errori, coda, CPU/RAM/I/O e salute degli altri servizi. Obiettivi iniziali da validare: API dati p95 < 2 s a 20 utenti virtuali; errori < 1%; nessuna regressione degli altri tenant. Per AI riportare separatamente attesa in coda, caricamento e generazione.

## 11. Proiezioni e costi

Le seguenti sono ipotesi di dimensionamento da sostituire con misure. Non sono listini di fornitori né preventivi approvati.

| Scenario | Domande/mese | Quota voce | Domande vocali | Minuti ingresso (30 s) | Minuti uscita (20 s) | Rischio principale |
|---|---:|---:|---:|---:|---:|---|
| Favorevole | 500 | 10% | 50 | 25 | 16,7 | Avvio a freddo e pochi feedback |
| Intermedio | 5.000 | 25% | 1.250 | 625 | 416,7 | Coda CPU nelle ore di punta |
| Pessimistico | 50.000 | 50% | 25.000 | 12.500 | 8.333,3 | Capacità voce insufficiente senza GPU o capacità aggiuntiva |

Il benchmark 1.7B osservato ha rapporto tempo di generazione/durata audio di circa 6,82. Applicandolo a uscite di 20 s, i tre scenari richiederebbero circa 1,9, 47,4 e 947,2 ore di elaborazione sequenziale al mese. Sono ore di occupazione del worker, non ore CPU sommate sui core. Nel caso pessimistico si supera la durata di un mese di 30 giorni (720 ore) anche prima di picchi ed errori: una sola istanza non basta. Il traffico concentrato determina l’attesa anche negli altri scenari; quote attuali possono rifiutare richieste prima di tali volumi.

Formula fallback: domande × quota fallback × ((token input × prezzo input/M) + (token output × prezzo output/M)). Con 2.500 token ingresso e 300 uscita per chiamata, 5.000 domande e 10% fallback si stimano 1,25 milioni di token input e 0,15 milioni output. Il listino ufficiale verificato per GPT-5.4-mini riporta 0,75 USD/M input e 4,50 USD/M output: l’esempio vale circa 1,6125 USD, esclusi retry, test e imposte. Ricontrollare il prezzo al momento dell’attivazione: [listino ufficiale](https://developers.openai.com/api/docs/models/gpt-5.4-mini). Antonio ha autorizzato 5 USD/mese con blocco rigido il 12/11/2026. Progetto e chiave dedicati sono attivi: una prova reale del fallback è riuscita in 3,487 s. Il backend prenota 0,02 USD per tentativo, massimo 250 tentativi/mese e 10/giorno, periodi UTC, senza rimborso automatico sugli errori. La prenotazione è conservativa e non equivale alla fattura. L’esempio teorico da 500 chiamate non verrebbe integralmente ammesso da questi limiti. Il blocco del provider ha possibili ritardi di applicazione: la prenotazione applicativa precede ciascuna richiesta. Il budget non va aumentato automaticamente.

Costi da contabilizzare distintamente: quota del server esistente, eventuale GPU/worker dedicato, backup esterno cifrato, traffico e storage, dominio, monitoraggio, AI esterna, OCR/fornitori eventuali, manutenzione, sicurezza, supporto, verifiche legali/privacy e lavoro del gruppo. Gli store mobile sono fuori dalla consegna attuale.

Controlli attivi: fallback esterno con chiave dedicata e consenso per domanda; massimo chiamate giornaliero persistente; limiti token; limiti per account/IP su AI, voce e upload; nessuna spesa pubblicitaria o acquisto automaticamente autorizzati da questo brief. Il budget GPT è quello esplicitamente autorizzato di 5 USD/mese; altri servizi a consumo richiedono una decisione specifica.

## 12. Sicurezza e affidabilità

| Rischio | Misura e prova necessaria |
|---|---|
| SQL injection | Bind per valori, parti strutturali da scelte interne, privilegi minimi; test su filtri, login e query AI |
| Accesso a dati altrui | Autorizzazione su ogni risorsa; provare due account scambiando ID di ticket, documenti e profili |
| CSRF/sessioni | Origin verificato, token CSRF, cookie protetti, scadenza, revoca e no-store |
| XSS | Dati con textContent, niente HTML generato dal testo utente/modello; CSP, file statici locali |
| Prompt injection | Output AI non fidato, schema tipizzato, nessuna delega dei permessi al modello |
| Upload | Limite richiesta e file, tipo controllato, nomi casuali, cifratura, storage privato e download in allegato; antivirus dedicato prima del parser PDF isolato, rifiuto su indisponibilità/firme obsolete, blocco contenuti attivi e allegati, prove reali dal sito; nessuna garanzia assoluta sul contenuto |
| Abuso risorse | Una inferenza LLM e un lavoro voce alla volta, quote e limiti CPU/RAM, rifiuto esplicito se occupato |
| Audit | Runtime può inserire/leggere, non aggiornare o cancellare; protezione esterna contro manomissione da amministratore da completare |
| Perdita dati | Backup Oracle, configurazioni e documenti cifrati, copie fuori server, chiavi custodite separatamente, restore provato |
| Servizi condivisi | Porte loopback, unità dedicate, misure prima/dopo e nessuna modifica estranea agli altri tenant |
| Fornitori esterni | Minimizzazione, chiavi dedicate e contratti/accordi necessari prima di dati reali |

Limiti attuali: rate limit locale al processo, da centralizzare con più worker; cifratura dei file non protegge da un processo applicativo già compromesso; audit nello stesso database non è immutabile rispetto al proprietario DB; MFA TOTP è attiva e obbligatoria per ruoli professionali, ma non equivale da sola a idoneità al trattamento sanitario reale. Il modello testuale ora usa un gateway Unix0600, rete privata e nessuna porta host; prove e limiti in docs/llm-isolation-verifica.json. Questi punti diventano attività con criteri di accettazione.

Definire RPO/RTO iniziali per la beta, per esempio 24 h/4 h, poi dimostrarli con restore su istanza separata. Non riavviare o sovrascrivere il database live per provare il recupero. Documentare inventario backup, chiavi, retention, verifica hash e tempi.

## 13. Beta Lab: 100 sessioni e persone reali

Le 100 sessioni AI sono una campagna di collaudo controllata, non 100 utenti umani e non 100 account con accesso a cartelle reali.

- 25 ricerca/dati: farmaci, date, fonti, filtri, confronto e assenza risultati.
- 20 area personale: login, scadenza, logout, proprietà risorse, deleghe/revoca e oscuramento.
- 15 ruoli professionali: inviti, accesso negato, emergenza motivata, scadenza e audit.
- 15 assistente: ambiguità, tentativi di iniezione, schema output, fedeltà SQL–risultato e suggerimenti.
- 10 voce: permessi microfono, stop, audio rumoroso, trascrizione correggibile, sintesi e revoca profilo.
- 10 accessibilità/responsività: tastiera, zoom, telefono, errori annunciati e contrasto.
- 5 recupero: API indisponibile, modello occupato, upload interrotto, quota e ripartenza.

Ogni sessione produce percorso, aspettativa, osservato, evidenza, gravità e riproducibilità. Deduplicare i difetti; un problema confermato genera una regressione. I test di carico con utenti virtuali sono un'attività separata. Eseguire controlli attivi solo sul perimetro Atlante del farmaco, con dati sintetici e intensità limitata sul server condiviso.

Per una beta umana: invitare colleghi e persone con bisogni diversi, raccogliere feedback volontari, evitare dati sanitari reali, osservare comprensione delle fonti e difficoltà. Gli agenti non sostituiscono valutazione clinica, audit indipendente o persone con disabilità.

## 14. Opportunità startup da validare

La proposta iniziale più vicina ai materiali è una piattaforma di intelligence regolatoria regionale per centri e professionisti, con trasparenza pubblica. La cartella clinica connessa è una linea più impegnativa e dipendente dagli enti.

Ipotesi commerciali da testare, senza dichiarare domanda già provata:

1. Abbonamento professionale per monitoraggio atti, confronto versioni e avvisi documentati.
2. Workspace per uffici farmacia/appropriatezza: revisione, simulazione e qualità dati.
3. Schede struttura rivendicate e verificate; distinguere chiaramente i contenuti sponsorizzati dai criteri sanitari.
4. API di autorizzazioni con provenienza e versioni, previo diritto d'uso delle fonti.
5. Progetti con strutture per richieste e continuità del percorso, con integrazioni autorizzate.

Metriche: tempo per trovare una risposta corretta e la sua fonte, percentuale di esiti non verificabili risolti, freschezza del censimento, accordo tra revisori, errori per aggiornamento, ticket risolti, uso ripetuto delle domande salvate, costo per domanda e durata della coda. Evitare metriche che premiano quantità di conversazioni a scapito della correttezza.

Difendibilità: qualità e storia delle integrazioni, mappatura delle fonti, processi di revisione, fiducia degli operatori, misure riproducibili. Aggiungere molte funzioni senza affidabilità non crea da solo una startup.

## 15. Piano concreto e criteri di uscita

| Fase | Consegna | Criterio per procedere |
|---|---|---|
| A. Consolidamento | Nucleo Oracle e dashboard pubblica | Import riconciliato, trigger/concorrenza e 21 test; API e PDF fonte funzionanti |
| B. Spazio personale | Auth, ruoli, ticket, preferiti, profilo sintetico, deleghe, emergenza e audit | Test incrociati passati, privilegi DB verificati, UI completa e deploy con rollback |
| C. Assistente e voce | Modello locale, query visibili, suggerimenti, dettatura e sintesi autorizzata | Domande di riferimento, errore/occupato/quote, consenso fallback e prova audio dal browser |
| D. Copertura territoriale | Censimento ufficiale Campania | Elenchi datati, denominatore, deduplica verificata, provenienza per campo e contatti aggiornabili |
| E. Revisione completa | PDF/OCR, pagina affiancata, simulazione e pubblicazione atomica | Secondo revisore, conflitti, rollback logico e avvisi su versione verificata |
| F. Rifinitura | UI, accessibilità, prestazioni e sicurezza | QA 100 sessioni, difetti bloccanti chiusi, prove di carico e restore documentate |
| G. Consegna corso | SQL, sorgenti, relazione PDF e pacchetto | Ricostruzione da ambiente pulito da un collega, nessun segreto nel pacchetto |
| H. Beta startup | Piccolo gruppo invitato e metriche | Verifica del valore, costi reali, supporto e responsabilità operativa definite |
| I. Sanitario reale | Integrazioni autorizzate | Accordi, identità/ruoli, MFA, privacy, sicurezza e collaudo con gli enti competenti |

Le fasi dipendenti da enti non si chiudono con dati inventati o schermate dimostrative. Il resto del prodotto può essere implementato e verificato nel frattempo.

## 16. Lavoro del gruppo

Se il gruppo è di quattro persone, ripartizione proposta: modello/regole Oracle; acquisizione/qualità/provenienza; backend/sicurezza/operatività; UX/frontend/QA. La relazione viene aggiornata durante il lavoro. Almeno due persone devono saper ricostruire il database e ripristinare il servizio.

Ogni attività deve avere responsabile, dipendenze, risultato verificabile, prova e stato. Registro decisioni con data e motivazione. Per il docente mantenere separati requisito della traccia, interpretazione del gruppo ed estensione startup.

## 17. Repository e riferimenti da usare con criterio

| Fonte primaria | Uso |
|---|---|
| https://github.com/fastapi/fastapi | API e dipendenze di sicurezza |
| https://github.com/oracle/python-oracledb | Driver Thin, pool, bind e transazioni |
| https://github.com/ollama/ollama | Servizio locale e output strutturati |
| https://github.com/QwenLM/Qwen3-TTS | Sintesi locale e riferimento vocale |
| https://github.com/SYSTRAN/faster-whisper | Trascrizione CPU e VAD |
| https://github.com/PaddlePaddle/PaddleOCR | Candidato OCR, da valutare su atti italiani |
| https://github.com/tobymao/sqlglot | Parser candidato per la modalità SQL avanzata, da provare sul dialetto Oracle |
| https://github.com/grafana/k6 | Carico con utenti virtuali |
| https://github.com/zaproxy/zaproxy | Controlli web mirati in staging |
| https://github.com/promptfoo/promptfoo | Suite di valutazione dell'assistente |
| https://www.awwwards.com/sites/photon-health | Riferimento richiesto per direzione visiva |
| https://www.photon.health/ | Gerarchia, linguaggio sanitario e ritmo delle sezioni come ispirazione |
| https://docs.ollama.com/capabilities/structured-outputs | Schema JSON e validazione |
| https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base | Model card, licenza dei pesi e capacità della voce |

Non copiare repository interi per ottenere una singola funzione. Verificare licenza del codice e dei pesi, manutenzione, dipendenze e compatibilità prima dell'integrazione. Una licenza permissiva del codice non rende automaticamente commerciali tutti i modelli distribuiti.

### Fonti ufficiali per il censimento

- [Ministero della Salute — Elenco ASL e strutture di ricovero](https://www.salute.gov.it/new/it/banche-dati/elenco-aziende-sanitarie-locali-e-strutture-di-ricovero/): archivio nazionale annuale, fonte NSIS. Importare una versione identificata, filtrare Campania e conservare codice e data.
- [Regione Campania — strutture private accreditate](https://amministrazionetrasparente.regione.campania.it/node?uuid=42ce777c-9ed4-47c8-b906-81f62dad907b): elenchi per ASL e accordi. Accreditamento e autorizzazione vanno distinti.
- [Regione Campania — autorizzazioni e accreditamenti](https://www.regione.campania.it/aree-tematiche/sanita/autorizzazioni-accreditamenti-strutture-pubbliche-private): integrare categorie e provvedimenti verificandone ambito e aggiornamento.

Consultazione iniziale: 11 novembre 2026. La presenza di queste pagine non prova ancora che i relativi dataset siano stati importati e riconciliati nell’Atlante del farmaco.

## 18. Ambiguità ancora da risolvere con evidenze

- Scadenza, nome gruppo, composizione e griglia di valutazione effettiva del docente da ricondurre al PDF e alle indicazioni del corso.
- Criterio preciso di copertura «tutti gli ospedali e le cliniche private»: presidi, aziende, sedi, ambulatori, accreditati e autorizzati sono insiemi diversi.
- Licenze, aggiornamento e riuso delle fonti regionali e ministeriali.
- Modalità di verifica dell'identità e del ruolo sanitario per un servizio reale.
- Percorso ordinario di presa in carico, distinto dall'emergenza.
- Destinatari e recapiti per le richieste reali alle strutture: non vengono contattati automaticamente.
- Conferma del titolare sulla qualità della voce e documentazione di revoca/conservazione.
- Budget economico approvato per servizi esterni e soglie di traffico misurate.
- Accordi e accessi per FSE/SPID/CIE/CUP: non disponibili per il solo fatto di avere il codice del portale.

Il documento va migliorato insieme ai colleghi, mantenendo i risultati verificati separati dagli obiettivi.

### Lettore degli atti — rilascio12novembre

Revisori con MFA possono cercare e leggere i209PDF originali per pagina, con hash, anteprima e OCR italiano. Inventario completo:580pagine, massimo11; corrispondenza con i209atti Oracle verificata. Worker separato senza rete/credenziali, limite8MiB per fonti censite; upload clinici sempre5MiB. L’OCR richiede verifica umana: i riscontri per campo sono attivi nel rilascio seguente; la pubblicazione atomica è descritta nel rilascio seguente. Prove in docs/source-reader-verifica.json.

### Riscontri versionati — rilascio12novembre

Ogni campo applicabile richiede pagina, citazione, hash e motivazione dell’autore. La chiusura include la mappatura dell’ID interno preciso. Testo/OCR verificano la presenza della citazione; la modalità visiva resta dichiarazione motivata. Le correzioni invalidano i riscontri correnti conservandoli nella cronologia. Invio bloccato se incompleto; secondo revisore distinto, conferma e motivazione obbligatorie. Attestazione legata agli hash di proposta, riscontri e fonte. Storico e attestazioni solo SELECT/INSERT; cancellazione delle bozze padre vietata al runtime. Il registro separato descritto sotto abilita pubblicazioni e avvisi verificati.

### Registro regolatorio e avvisi — rilascio12novembre

Pubblicazione tramite package Oracle dedicato, approvatore distinto con MFA, snapshot e riscontri coerenti, riferimenti e conflitti controllati. Evento/versione/avvisi/audit nella stessa transazione; idempotenza dei retry e rollback su errore. Tabelle originali conservate, viste prodotto applicano le versioni attive. Ritiro motivato con secondo revisore, dipendenze e cronologia. Filtri struttura/principio validati, avvisi personali deduplicati e leggibili solo dal titolare.207test passati; otto test Oracle isolati senza atti fittizi live. Il servizio resta a versione0 in attesa di un atto realmente approvato. Restano acquisizione di nuovi originali, proposta automatica dei campi e sostituzioni multiple atomiche.


### Audio pronti e risposte rapide — 12 novembre 2026

Sono live quattro risposte vocali preparate: «Mostra il riepilogo dei piani», «Quanto si spende?», «Ciao» e «Mostra l’andamento mensile», con date predefinite. Il catalogo interpreta solo corrispondenze complete; i risultati sono letti da Oracle a ogni richiesta. Nessuna risposta clinica personale viene memorizzata nella cache vocale. Audio identici alla sintesi Qwen3-TTS 1.7B approvata, privati e subordinati a consenso corrente, account, ticket e quote. Totale 1,82 MB. Misure interne 12–17 ms per hit; tre prove HTTPS nel browser 91–372 ms per audio e 67–117 ms per risposta testuale. Le nuove frasi richiedono ancora decine di secondi sulla CPU. Non è stato eseguito addestramento dei pesi; streaming/GPU rimangono ottimizzazioni da misurare. Suite completa 218 test passati; contratto worker 40/40 con modelli mock, 18 verifiche locali e quattro sintesi reali. Dettagli e ripristino in deploy/VOICE.md.


### Recupero verificato dello stato corrente — 12 novembre 2026

Nuovo dump a SCN 2322663 delle 54 tabelle attuali, comprese identità, MFA, riscontri, pubblicazioni e avvisi. Confronto completo delle 132.941 righe del clone con lo snapshot; numero di righe, duplicati, colonne, CLOB interi e numeri precisi considerati. Import con esclusione esplicita di privilegi/ruoli, ricompilazione e controllo delle dipendenze. Clone NO AUTHENTICATION/LOCK e DIRECTORY della prova rimossi, nessuna modifica live. Import più verifica dal dump: 103,361 s. Runtime cifrato include configurazione, codice, dati fonte, riferimento e consenso vocale; 306 file e 209 PDF fonte verificati, hash delle copie fuori host coincidenti e chiavi separate. La chiave clinica recuperata decifra una fixture sintetica: al momento della copia non ci sono documenti clinici con metadati committati. Sei nuovi test mirati al verificatore passati, oltre alla precedente suite completa di 218 test. Procedura e limiti in deploy/RECOVERY.md. Non equivale a RTO dell'intero host, backup periodico o SLA RPO; la decifratura indipendente su Mac senza il server richiede ancora un lettore GPG locale.
