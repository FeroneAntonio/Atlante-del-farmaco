# Lettura degli atti originali

Il lettore è disponibile nella Scrivania dei revisori e degli amministratori con MFA. Cerca per protocollo, oggetto o file, apre le pagine e offre anteprima, testo incorporato e OCR italiano. Il testo automatico è indicato come da verificare: la prova ADTRALZA contiene errori OCR visibili e non costituisce validazione del contenuto.

## Provenienza e accesso

Sono ammessi esclusivamente i209PDF originali del corso, elencati in docs/source-manifest.json con SHA-256 e dimensione. Il riferimento deriva da health.atto.file_origine, non da un percorso fornito dal browser. Il risolutore rifiuta percorsi assoluti, attraversamenti, link fuori dalla directory e file assenti dal manifesto. I byte vengono confrontati al manifesto prima dell’invio al worker; hash e pagina tornano nella risposta e nell’audit. Non sono accettati upload attraverso queste API.

Il censimento isolato ha letto tutti209documenti:580pagine complessive, massimo11pagine, zero rifiuti. Tutti gli hash coincidono con il manifesto locale e tutti209riferimenti Oracle coincidono con i percorsi del manifesto. Il file maggiore è KESIMPTA.pdf,7911678byte e11pagine. Gli eventuali AppleDouble del server vengono esclusi dall’inventario per nome, senza cancellazioni.

Questa lettura di atti pubblici è separata dagli upload clinici: limite8MiB per le fonti originali,5MiB per i PDF clinici. Il lettore non sostituisce scanner o parser del percorso clinico e non apre documenti caricati dai pazienti. Il manifesto è distribuito con i sorgenti; aggiornare un atto richiede revisione del nuovo originale, aggiornamento esplicito del manifesto e nuovo collaudo.

## Worker isolato

Unità health-source.socket e health-source.service, socket /run/health-source-api.sock0600UID5110. DynamicUser distinto dall’API, rete privata, soli socket Unix, codice/runtime readonly, /var/www/home/root nascosti, nessun ambiente DB o provider. Massimo1GiB RAM, niente swap aggiuntivo, una CPU,32task; /tmp e /var/tmp tmpfs64MiB ciascuno. Il codice è sotto private/source-worker/code, montato su /opt/health-source-code. Il runtime pypdf dell’API è montato su /opt/health-source-env.

Il protocollo interno riceve soltanto byte PDF: POST /metadata oppure /text/N, /render/N, /ocr/N. Nessun percorso del filesystem o URL viene accettato. Corpo massimo8MiB; quattro connessioni e una operazione alla volta; ingresso entro12s e risposta entro5s. Un figlio per richiesta, deadline28s con kill del gruppo processi e raccolta, output massimo3MiB controllato durante la lettura. La directory temporanea viene creata dal padre e rimossa anche quando il figlio fallisce o viene interrotto.

Il figlio limita spazio indirizzi512MiB, CPU15s per processo,64descrittori e singolo file9MiB. Prima della lettura applica la stessa politica statica del parser clinico:1..100pagine, niente password, azioni attive, allegati e URI non ammessi. La CPU complessiva e i task restano limitati dal servizio.

Poppler pdftoppm produce una sola pagina PNG, lato massimo1400pixel e2MiB. Tesseract usa ita, PSM3 e un thread. L’estrazione testuale usa pypdf. Il testo restituito è limitato a50000caratteri, con indicatore di troncamento; nessuna estrazione troncata deve essere trattata come riscontro completo. Le risposte vengono controllate dall’API per hash, pagina, metodo, tipo di testo e intestazione/dimensioni PNG. Nessun fallback al parser con identità API se il worker manca. OCR e anteprima possono fallire su un PDF pur formalmente valido: non indebolire i limiti per aggirare il rifiuto.

## Installazione e manutenzione

Queste unità sono riferite a web117 e vanno adattate ad altri ambienti. Richiedono pypdf nel runtime e gli strumenti di sistema pdftoppm e tesseract con lingua ita. Il codice readonly contiene scripts/source_worker.py, health/pdf_source.py e health/pdf_inspect.py copiati insieme con l’utenza SSH del sito. Impostare HEALTH_SOURCE_SOCKET=/run/health-source-api.sock nell’ambiente privato API. Installare e verificare solo le due unità Atlante del farmaco, abilitare il socket, provare metadata/testo/render/OCR e ricontrollare le protezioni nel namespace effettivo. Non modificare gli scanner di posta o altri servizi.

Backup prima del rilascio API/frontend: private/release-backups/sources-20261112T043110Z/before.tar.gz,600. Contiene .env e non va distribuito. In caso di ripristino fermare solo l’API Atlante del farmaco, ripristinare i file presenti nell’archivio con l’utente del sito e riavviare; il worker può essere fermato insieme al suo socket per rendere indisponibile la funzione. Conservare sempre gli originali e il manifesto. La copia del frontend serve workspace.js e workspace.css da web/static, workspace.html da web; i riferimenti includono SHA breve e sono verificati viaHTTPS.

## Collaudo e limiti

Tredici nuovi test coprono processo reale, hash/pagine, contenuti attivi prima del renderer, protocollo Unix, capacità, cleanup, manifesto alterato, percorsi/link esterni, risposte incoerenti e rifiuto degli account base. Suite completa191test passati con Oracle; due avvisi di deprecazione, nessun fallimento.

Prova reale ADTRALZA: testo incorporato vuoto, OCR2194caratteri in1,542s, anteprima991x1400. Attraverso HTTPS: revisore temporaneo con MFA, ricerca/metadata/OCR/render riusciti, hash coerenti; form e pulsanti esercitati nel Chrome abituale, immagine decodificata, textarea readonly e nessun overflow DOM. Account/MFA/sessioni/audit QA rimossi; sessione originale ripristinata e accesso fonti403 per account base. Questo non è ancora un controllo grafico raster completo.

Le prove nel namespace negano lettura app.env/voice.env, scrittura codice e accesso alla rete host. Altro utente Unix respinto dal socket. Non sono una certificazione del parser, del kernel o del riconoscimento OCR.

Questo rilascio abilita consultazione e provenienza per pagina. Non conferma automaticamente campi estratti, non pubblica autorizzazioni e non modifica lo storico. I riscontri per campo e la seconda attestazione sono ora descritti in [REVIEW-EVIDENCE.md](REVIEW-EVIDENCE.md). Registro, pubblicazione atomica e avvisi personali sono documentati in PUBLICATION.md.
