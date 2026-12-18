# Servizi documentali Atlante del farmaco

Questa cartella descrive la configurazione effettiva del server Atlante del farmaco del 12 novembre 2026. Le unità contengono percorsi e utenze del sito web117: sono riferimenti da adattare a una nuova istanza, non un installer da eseguire alla cieca. Il corso può essere ricostruito senza questi servizi; il loro uso è obbligatorio per gli upload con APP_ENV=production.

## Percorso della richiesta

1. L’API verifica sessione, CSRF, ruolo paziente, dimensione e prefisso PDF.
2. Lo scanner Atlante del farmaco riceve i byte sul socket privato INSTREAM. VERSION deve attestare firme caricate da non più di 72 ore; errori, scanner assente o firme obsolete producono 503 e nessun archivio.
3. Il worker PDF riceve soltanto byte su un secondo socket privato. È un processo con identità distinta e senza rete, credenziali DB o chiavi API. Avvia un figlio con limiti e rifiuta PDF con password, oltre 100 pagine, contenuti attivi, allegati e collegamenti non consentiti.
4. Solo dopo entrambi i controlli l’API cifra i byte originali e inserisce metadati e audit in Oracle. Il PDF non viene riscritto: la prova del download confronta i byte originali.

Non viene mantenuta una quarantena in chiaro. Se il commit ha esito incerto, il file cifrato viene conservato per riconciliazione: non cancellarlo automaticamente senza controllare i metadati Oracle. La procedura periodica di riconciliazione resta da completare.

## Scanner dedicato

Immagine ufficiale fissata: docker.io/clamav/clamav@sha256:64ca916618842ba469ef38a501e6c2f42a68281c064c03749b0126c0fb085ce5, motore 1.5.4. I file health-av/clamd.conf e freshclam.conf sono privi di segreti. Prima dell’avvio il downloader ha verificato le tre basi firme.

Il container scanner usa UID/GID del sito, rete disabilitata, root in sola lettura, capability eliminate, no-new-privileges, massimo 4 GB RAM e una CPU. Monta soltanto database firme in lettura, configurazione in lettura e directory del proprio socket in scrittura. Socket 0600 e directory 0700. Nessuna porta host pubblicata.

Il downloader è un container distinto con massimo 3 GB e mezza CPU, rete per gli aggiornamenti, database firme in scrittura e notifica al solo scanner Atlante del farmaco. Nessun mount di documenti, app.env o posta. Dodici controlli programmati al giorno; il collaudo della freschezza usa la versione effettivamente caricata dallo scanner, non il solo timestamp del file.

Nomi effettivi: container-health-av.service e container-health-av-updater.service. Le unità sono dedicate all’Atlante del farmaco, separate dallo scanner di posta. Prima di modificare runtime o immagine: verificare spazio su / e /var, copiare configurazione e unità in area privata, aggiornare unicamente questi servizi, provare documento innocuo e controllo antivirus standard, verificare aggiornamento firme e servizi del sito. Non distribuire i campioni di controllo nel pacchetto del gruppo.

## Worker PDF

Copiare con l’utente SSH del sito scripts/pdf_worker.py e health/pdf_inspect.py in una directory privata dedicata, insieme e con file leggibili dal worker. Il codice è montato in sola lettura sotto /opt/health-pdf-code. Il runtime Python dell’API con pypdf viene montato sotto /opt/health-pdf-env. Nessun modulo del portale né file .env viene montato nel worker.

Le unità health-pdf.socket e health-pdf.service vengono installate come risorse infrastrutturali dedicate. Il socket passa il descrittore al processo tramite attivazione systemd: il processo non deve aprire una porta o risolvere percorsi dei documenti. L’identità DynamicUser è distinta dall’utente API. /var/www è nascosto, /run è privato, la rete è privata e sono consentiti soltanto nuovi socket Unix. Il servizio ha massimo 512 MB RAM, una CPU, 32 task e filesystem protetto. Ogni figlio ha 256 MiB di spazio indirizzi su Linux, 4 s CPU, 7 s di attesa complessiva, 32 descrittori e output massimo 4096 byte controllato durante la lettura. Un documento alla volta; rifiuto 429 se occupato.

In caso di cambio runtime o codice, riavviare solo health-pdf.service dopo i test. Non togliere i vincoli per aggirare errori di permessi: controllare il montaggio del runtime, gli owner e i file previsti. Le prove di isolamento vanno ripetute dopo modifiche alle unità.

Riferimenti: [socket activation](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html), [isolamento dei servizi](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

## Collegamento dell’API

Impostazioni effettive sul server, senza credenziali:

    APP_ENV=production
    HEALTH_AV_SOCKET=/var/www/clients/client1/web117/private/health-av-socket/clamd.sock
    HEALTH_PDF_SOCKET=/run/health-pdf-api.sock
    HEALTH_PRIVATE_DIR=/var/www/clients/client1/web117/private/clinical

In produzione non esiste fallback al parser con identità API. La modalità development usa il parser locale ed esclude normalmente l’antivirus: è destinata ai dati sintetici del corso e non prova la configurazione del server. HEALTH_REQUIRE_AV=0 non disattiva i controlli in produzione.

L’unità health-api.service consente scrittura soltanto in private/clinical; configurazione e sorgenti sono in sola lettura nel suo namespace. L’utente SSH del sito continua a distribuire i sorgenti fuori da quel namespace. Le credenziali runtime sono conservate in app.env privato, mai in questa cartella.

## Prova e ripristino della release

Backup applicativo prima di questo rilascio: private/release-backups/pdf-20261112T013425Z/app-before.tar.gz. Backup unità API: /var/lib/rowtech-health/unit-backups/20261112T013522Z/health-api.service. Entrambi sono operativi e privati: non inserirli nel pacchetto del corso perché contengono configurazioni sensibili.

Per ripristinare, verificare gli archivi e il target, fermare soltanto l’API Atlante del farmaco, ripristinare i soli file dell’app e la sua configurazione con l’utente del sito, ripristinare l’unità API dedicata come operazione infrastrutturale, daemon-reload e riavvio Atlante del farmaco. Ricollaudare readiness, login, voce e documenti. Non rimettere un percorso upload meno protetto in esercizio con dati reali: se non è disponibile il percorso sicuro, disabilitare gli upload e mostrare indisponibilità.

Il worker si arresta con health-pdf.service e il suo socket con health-pdf.socket. Fermare lo scanner rende gli upload indisponibili. Nessuna di queste azioni deve modificare servizi di posta, Apache globale o altri siti.

Evidenze: docs/antivirus-verifica.json, docs/pdf-upload-verifica.json, docs/pdf-api-filesystem-verifica.json. Restano da realizzare OCR con provenienza per campo, pubblicazione regolatoria e altri limiti nel brief: questo rilascio completa il controllo degli upload, non quelle funzioni.

## Percorsi del frontend sul server

La pagina usa /static/workspace.js e /static/workspace.css. Le risorse JS/CSS/SVG vanno in web/static, mentre index.html e workspace.html vanno direttamente in web. Aggiornare una copia web/workspace.js non aggiorna la risorsa richiesta dalla pagina. Il rilascio corretto verifica via HTTPS ogni risorsa e confronta SHA-256 con il sorgente, non soltanto i file copiati. La prova del 12 novembre riconcilia sette file in docs/frontend-release-verifica.json.

I riferimenti HTML includono un parametro v con le prime dodici cifre SHA-256 della risorsa: aggiornarlo insieme al contenuto. Anche CSS e immagini locali devono corrispondere ai riferimenti HTML. Prima di sostituire file, creare un backup privato della sola area servita interessata. Il backup della correzione corrente è private/release-backups/static-20261112T021119Z/served-before.tar.gz. La copia del backend precedente alle deleghe è in private/release-backups/pairing-20261112T020334Z/app-before.tar.gz.

La migrazione sql/extra/06_pairing.sql si applica con scripts/pairing_setup.py dall’ambiente di manutenzione. Non retrocompilare conferme sulle deleghe storiche: una conferma richiede un nuovo codice generato dal destinatario. Ripristinare una vecchia API che autorizza per sola email riaprirebbe il problema; in caso di rollback mantenere sospeso quel percorso finché non viene ripristinata la protezione.

Verifica ripetibile dopo ogni rilascio:

    python scripts/verify_frontend.py --origin https://health.rowtech.it --output docs/frontend-cli-verifica.json

Il comando confronta i byte delle risorse HTTP con il sorgente locale e controlla i riferimenti HTML con hash. Fallisce se l’URL restituisce una copia precedente, un errore o un contenuto diverso. Non sostituisce il collaudo dei moduli nel browser o la revisione grafica. Per una nuova istanza usare la propria origine e i propri sorgenti.

## Servizio vocale

La produzione usa il nuovo worker isolato: configurazione, preparazione dei modelli, consenso e ripristino in [VOICE.md](VOICE.md). Il vecchio servizio TCP è disabilitato. Le chiavi di firma dei ticket e di autenticazione interna sono distinte; solo la seconda è nota al worker.

## Modello testuale

Assistente e analista SQL usano il gateway Unix isolato in [LLM.md](LLM.md). La vecchia porta Health11436 è chiusa. Il fallback GPT conserva opt-in e tetto5USD/mese.

## Atti pubblici

La scrivania revisori usa il [lettore isolato delle fonti](SOURCES.md):209PDF originali verificati,580pagine, testo/anteprima/OCR italiano per pagina. Limite8MiB separato dai5MiB clinici. Il riscontro per campo è attivo nel flusso seguente; la pubblicazione è disponibile nel registro descritto in PUBLICATION.md.

## Riscontro dei campi

La scrivania richiede ora [riscontri versionati e seconda verifica](REVIEW-EVIDENCE.md). Migrazioni07/08 additive e riconciliazione dei privilegi con scripts/review_evidence_setup.py. Nessuna approvazione storica viene retroconfermata. La pubblicazione operativa è separata e documentata in PUBLICATION.md.

## Registro e consegna degli avvisi

[PUBLICATION.md](PUBLICATION.md) descrive migrazione09, package10, viste prodotto, ritiri e avvisi atomici. publication_setup va eseguito prima di analyst_setup. Gli schemi QA sono temporanei e isolati: non pubblicare dati di prova nel registro live.
