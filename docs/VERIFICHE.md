# Verifiche dell’Atlante del farmaco

Aggiornamento: 12 novembre 2026. Le prove descrivono il dataset sintetico e questa configurazione, senza certificare idoneità clinica o assenza di vulnerabilità.

## Risultati eseguiti

- **207 test passati**, suite completa con `HEALTH_TEST_ORACLE=1 pytest -q --tb=line`, 225,80 s. Due segnalazioni di deprecazione Starlette/httpx e pypdf, nessun fallimento.
- Import di 17 CSV e 63.906 righe sorgente, 209 PDF conservati; riconciliazione delle anomalie e hash in importazione.json.
- Oracle reale: compilazione, conteggi, prescrizioni, sostituzione atomica, lock tra due sessioni e privilegi del lettore. Evidenze in oracle-verifica.json e api-verifica.json. Le tre utenze runtime hanno solo CREATE SESSION come privilegio di sistema: runtime-privileges-verifica.json.
- Portale Oracle: utenti separati, ruoli, CSRF/Origin, deleghe revocate, accessi straordinari, documenti cifrati/oscurati, audit append-only, limite sessioni concorrenti, inviti e MFA.
- MFA sul sito HTTPS con il Chrome abituale: QR SVG, conferma TOTP, dieci codici di recupero e utilizzo di un codice per disattivare il fattore del solo account QA. Evidenza mfa-browser-verifica.json; nessun segreto nel rapporto.
- Analista SQL: 29 test, inclusi 22 casi ostili e privilegi Oracle reali. Account distinto, tre sole viste aggregate, SELECT validata AST, valori trasformati in bind, limite 100 righe visualizzate e timeout per chiamata Oracle. Anteprima firmata legata ad account/scadenza, conferma prima di eseguire. Il parser non garantisce la correttezza semantica della risposta AI.
- Censimento ministeriale: 130 sedi e 108 codici struttura Campania, fonte 01/10/2026, hash XLSX riconciliato. Non comprende automaticamente tutto l’ambulatoriale o tutti gli accreditamenti regionali.
- Voce 1.7B isolata: AI→TTS→STT dal sito con risposte 200, 529.964 byte, 11,791 s AI locale, 68,519 s TTS e 2,797 s STT, senza microfono/autoplay. Identità distinta, socket privato 0600, modelli in lettura, chiave di firma solo API; vecchia porta TCP chiusa. Prova voice-isolation-verifica.json; 31 contratti con modelli mock separati. L’ASR concorda col testo pubblico, ma non certifica somiglianza. Modello/riferimento del campione scelto invariati, nessun fine-tuning.
- Backup Data Pump consistente a SCN, ripristino su schema isolato bloccato: 43 tabelle coincidenti, nessun oggetto invalido, nessuna concessione web allo schema restaurato. Cifratura e hash dopo decifratura verificati; copia cifrata fuori host e chiave separata. Evidenza restore-verifica.json. La fotografia precede le ultime tabelle MFA/recupero: aggiornare il backup della release finale.
- Prova leggera server-origin: 100 richieste HTTP dati; a 20 worker, 80 richieste, p50 0,087 s/p95 0,179 s, zero errori. Non misura latenza Internet, carico AI/voce o 100 persone simultanee.
- Rilascio frontend verificato sui sette file effettivamente serviti via HTTPS, SHA coincidenti con i sorgenti: frontend-release-verifica.json. Corretto il percorso di copia in web/static e aggiunti riferimenti con hash per evitare risorse precedenti.
- JavaScript verificato con `node --check`; controlli DOM desktop e layout CSS a circa 500 px senza overflow. Nuova UI non ancora verificata tramite immagini raster; non equiparare il controllo DOM a revisione visiva completa.

- GPT attivo: chiave dedicata acquisita dopo la creazione manuale confermata dall’utente, limite 5 USD/mese, singolo modello, consenso per domanda; prenotazione conservativa backend sotto lock collaudata anche con due sessioni Oracle concorrenti. Una prova reale è riuscita in 3,487 s: gpt-fallback-verifica.json. Nessun dato clinico o testo originale della domanda inviato.

- Deleghe con collegamento monouso del destinatario: email sola rifiutata, scadenza/rotazione/annullamento e storico sospeso, due transazioni Oracle concorrenti con un solo successo. Interfaccia reale: codice generato, delega creata, cartella sintetica consultata, revoca e successivo 404. Prova pairing-verifica.json; profilo temporaneo e relativi record rimossi. Retest indipendenti: 26 casi sicurezza + 5 migrazione e 34 frontend, con mock e SHA riconciliati.

## Modello testuale isolato

Assistente e analista SQL usano un gateway Unix0600 su directory0700. Modello e gateway condividono una rete privata senza porte host, modelli readonly e nessuna credenziale DB/provider. Digest verificato per richiesta, API di gestione escluse, limiti di capacità e deadline. Due inferenze reali prima/dopo riavvio; assistente200 dal sito e query SQL generata/eseguita200 su cinque aree. Vecchio11436 chiuso; altro Ollama11434 estraneo all’intervento. Evidenza llm-isolation-verifica.json; revisione locale70/70 con mock separata.

## Caricamento PDF e isolamento

Antivirus dedicato all’Atlante del farmaco con firme caricate 11/11/2026, protocollo Unix INSTREAM e verifica di freschezza entro 72 ore. Il campione di prova antivirus standard e il suo allegato PDF sono stati bloccati con 422 in una prova del client server; non si tratta di malware reale. Lo scanner di posta condiviso non è stato modificato.

Il parser viene eseguito con un’identità dinamica diversa da quella API, senza rete e senza ambiente DB/chiavi. Prove nel namespace del servizio: lettura app.env/worker.env negata, modifica del codice negata, API host irraggiungibile; socket 0600 del sito, altro utente Unix respinto. Il processo figlio impone CPU, memoria, descrittori e output; prova reale con output eccessivo interrotta e processo raccolto. In produzione l’assenza del parser o dello scanner blocca l’importazione.

Dal Chrome abituale: profilo paziente sintetico temporaneo, upload valido 201, download 200 con byte identici, attachment e no-store; documento corrotto e documento con JavaScript rifiutati con 422. Account e file del collaudo rimossi. Il servizio API può scrivere nell’area clinica, ma non in configurazione o sorgenti. Prove in pdf-upload-verifica.json e pdf-api-filesystem-verifica.json. Le 34 verifiche PDF sono incluse nei 207 test; non sono un audit indipendente né una garanzia su ogni possibile PDF.

## Campagna di 100 agenti

Tre auditor iniziali e 97 ulteriori agenti distinti hanno completato la campagna; identità e SHA verificati, nessun rapporto mancante. Dei 97 rapporti nuovi: 70 pass, 23 defect, 4 limited; 94 revisioni statiche e tre prove mock. Le etichette includono duplicati e condizioni di configurazione: non equivalgono a 23 vulnerabilità nuove.

Manifesto, validazione, triage e rapporti completi sono nella cartella di sviluppo qa/campaign100. Gli snapshot precedono alcune correzioni successive. Retest separati: sicurezza 48, frontend 43, AI 25; ultimo controllo asincrono frontend 12/12. Non sono beta tester umani, collaudi medici o prove di carico. Non hanno esercitato in massa il sito pubblico.

## Lettore degli atti

Tutti i209PDF originali sono stati controllati nel worker isolato:580pagine, massimo11, hash e riferimenti Oracle riconciliati. Consultazione dal sito con MFA, ricerca, testo, OCR italiano e anteprima; prova dei form e dell’immagine decodificata. Account base respinto403. Manifesto originale e fonti fuori dal percorso degli upload clinici. Evidenze source-reader-verifica.json e source-pages-verifica.json; configurazione deploy/SOURCES.md. Il lettore non pubblica automaticamente; i riscontri dei campi sono descritti nel rilascio seguente.

## Riscontri versionati

Riscontro per campo con pagina/citazione/hash, correzione che conserva prima/dopo e invalida i riscontri correnti, invio completo e seconda attestazione motivata. Otto test Oracle nuovi includono concorrenza reale, CLOB Unicode oltre32767byte, fonte/citazione/versioni, quota e riscontro dell’ID preciso di chiusura. La suite completa199pass precede l’ultima restrizione dei privilegi; gli otto nuovi flussi sono stati ripetuti dopo quella restrizione,8/8pass in62,37s. Storico e attestazioni solo SELECT/INSERT; DELETE sulle bozze padre revocato. Prova dal sito con MFA: citazione reale tralokinumab/ADTRALZA, versione2, correzione3, storico conservato e invio incompleto409; conferma QA tecnica, nessuna validazione clinica o pubblicazione. Account/bozza/storico QA rimossi, sessione originale ripristinata. Evidenza review-evidence-verifica.json.

## Registro, ritiri e avvisi

207test passati con Oracle in225,80s. Otto test del nuovo registro in due schemi QA isolati provano commit, rollback anche su notifica fallita, concorrenza, ritiro, deduplica e privilegi. Schemi rimossi; nessuna pubblicazione fittizia nel database live. Dal sito: readiness200/versione0, registro e avvisi200, filtro reale creato e rimosso, filtro vuoto422, account base impossibilitato a pubblicare403. I conteggi originali rimangono1985pazienti/1985piani/15937erogazioni e1056611572,43euro. Evidenza publication-verifica.json; prove di mock/statiche separate sotto qa. Registro live pronto ma ancora senza atti realmente approvati.

## Lavori ancora aperti

- Acquisizione di nuovi atti, proposta automatica dei campi e sostituzione multipla atomica; pubblicazione singola, ritiri e avvisi sono attivi. La simulazione add/close ora confronta intervalli e piani prima/dopo; restano erogazioni e verifica semantica del PDF.
- Riconciliazione periodica dei file cifrati conservati in caso di esito incerto del commit; limiti globali dello storage e politica di retention documentale.
- Automazione backup/retention e copia periodica fuori host; recupero dell’intero host e decifratura locale indipendente; piani d’esecuzione e carico misto. Il restore delle 54 tabelle correnti è riuscito, come descritto sotto.
- Microfono reale con permesso della persona, ascolto/approvazione della voce e revisione visiva completa del sito.
- FSE, SPID/CIE e altri servizi reali richiedono canali ufficiali; non risultano collegati.
- Nome del gruppo e revisione finale della relazione prima di Teams. Nessun invio effettuato.


## Audio preparati e recupero corrente

Ultima suite completa: 218 test passati con Oracle in 258,39 s. Separatamente, contratto del worker vocale 40/40 con modelli mock e librerie audio reali, controlli locali 18/18 e quattro sintesi Qwen reali. Audio pronti privati, stessa voce e consenso corrente: hit nel worker 12–17 ms; tre prove browser autenticate 91–372 ms per audio completo e 67–117 ms per domanda tramite catalogo e query Oracle corrente. Frasi nuove ancora lente sulla CPU. Evidenze docs/qa/voice-*.json e deploy/VOICE.md.

Recupero aggiornato: SCN 2322663, 54 tabelle e 132.941 righe con impronte di contenuto coincidenti; import più verifica dal dump 103,361 s. Dopo ricompilazione esplicita, nessun oggetto invalido e nessuna dipendenza del clone verso HEALTH. Schema NO AUTHENTICATION/LOCK, nessun privilegio di sistema/ruolo o grant a utenti web; clone e DIRECTORY rimossi. Due archivi cifrati copiati fuori host con SHA coincidenti e chiave separata. 306 file runtime verificati, inclusi 209 PDF fonte e riferimento/consenso vocale. Chiave clinica recuperata provata su fixture sintetica: zero documenti clinici committati nello snapshot. Ulteriori sei test mirati al verificatore passati in 0,03 s; non sono un’altra suite completa e non sostituiscono il restore reale. Nessun riavvio o sovrascrittura del live. Evidenze restore-current-verifica.json e recovery-*.json; procedura e limiti in deploy/RECOVERY.md. La decifratura streaming usa ancora il GPG del server e il Mac non ha un lettore locale; il recupero di un host pulito e la schedulazione non sono dimostrati.

## Schema E‑R e interfaccia del 25 novembre 2026

Diagramma originale importato da ERDPlus, con 19 entità, 25 relazioni e 50 etichette min/max. Render SVG e indice testuale riproducibili. Le [note](https://health.rowtech.it/schema-er.html) sul sito distinguono i legami concettuali dai riferimenti fisici della base di dati. I dettagli della corrispondenza sono in schema-er.md.

Sette viste controllate su Chrome a 320, 390, 768 e 1440 px, con grafici e tabelle popolati da risposte pubbliche Oracle acquisite e senza overflow della pagina. A 390 px controllate anche 23 combinazioni di scheda riservata e ruolo con fixture locali di sola lettura. Live HTTPS: dieci asset verificati per SHA-256, Oracle pronto, KPI 1.985 pazienti, nove tabelle e grafico mensile caricati. Zoom e filtro funzionanti sullo schema pubblicato. Suite locale 177 passati e 50 prove Oracle non attivate. Dieci test JavaScript del lettore vocale passati. Dati e test in qa/er-redesign-verifica.json.


## Presentazione PC del 3 dicembre 2026

Il sito mostra due percorsi dell’E‑R originale, con cardinalità e corrispondenze con le FK. Lo schema relazionale ricercabile è ricavato da sql/01_ddl.sql, scaricabile con gli stessi byte. Il dizionario Oracle ha confermato 28 tabelle della traccia, 28 PK e 34 FK attive, zero oggetti invalidi e 63.906 righe originali. Il volume è tornato disponibile con il medesimo hash del dataset dopo l’avvio delle unità esistenti dell’Atlante del farmaco. Il riavvio dell’host non è stato riprovato.

Controllate 21 combinazioni di pagina e viewport in Chrome. A 1366 × 640 il grafico mensile e il percorso clinico E‑R entrano nella prima schermata. Sul sito pubblico sono stati riconciliati gli hash dei 12 file distribuiti. Il filtro Ematologia ha portato i pazienti attivi da 1.985 a 567 alla data di osservazione, tornando a 1.985 dopo il ripristino del filtro. Il riepilogo precompilato risponde con l’SQL e 1.985 piani attivi. Una domanda libera con il modello locale già caricato ha risposto in circa 3,8 s dopo un primo timeout del client a 25 s a modello freddo. Il collaudo non ricopre i flussi autenticati o la resa in proiezione. Evidenze in qa/pc-demo-verifica.json.

## Collaudo della consegna del 3 dicembre 2026

Ricostruzione del nucleo in uno schema Oracle pulito partendo dai CSV inclusi. Verificati 63.906 record sorgente, 28 PK, 34 FK, 12 trigger abilitati e nessun oggetto non valido. L’utenza lettore risponde alle sei analisi anche con le sole viste del corso. Il piano della ricerca selettiva per struttura, principio e indicazione usa `INDEX RANGE SCAN` su `IX_AUT_RICERCA`.

La suite locale ha dato 181 test Python superati e 50 esclusi perché richiedono ambienti opzionali o di integrazione. Nella verifica Oracle isolata sono passati 7 test Oracle e 8 test API. I 10 test JavaScript della riproduzione audio sono passati. Il collaudo Oracle di questa consegna riguarda il nucleo del corso. Le verifiche storiche del portale esteso restano datate nelle rispettive sezioni.

Per l’indicazione `IND0019` l’import collega l’atto `PG/2024/0097721`. La pagina Percorsi rende consultabile il PDF e mostra 0 centri efficaci al 1° gennaio 2024 e 15 al 30 settembre 2026. Evidenza riproducibile in [consegna-oracle.json](qa/consegna-oracle.json).

## Portale Campania del 3 dicembre 2026

Ricostruzione Oracle isolata con 28 PK e 36 FK, 63.906 record sorgente e nessun oggetto invalido. Verificati 401 per utenti anonimi, 403 per account cui mancano ruolo, struttura o secondo fattore e 200 per direttore autorizzato e amministratore. Il direttore ottiene indicatori della sede assegnata e 403 su una sede diversa. Verificato anche il filtro applicato alla SELECT con l’utenza Oracle analista e la reale domanda all’assistente locale, con 15 righe da Oracle.

La suite ha completato 186 test Python, con 50 integrazioni opzionali non attivate nella stessa esecuzione. Sono passati anche i 10 test JavaScript della riproduzione audio. Compilazione Oracle, HTTP e percorsi in Chrome documentati in `docs/qa/ruoli-oracle.json`, `docs/qa/ruoli-https.json` e `docs/qa/ruoli-browser.json`.
