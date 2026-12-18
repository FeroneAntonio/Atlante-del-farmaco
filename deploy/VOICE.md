# Voce dell’Atlante del farmaco: configurazione e recupero

Configurazione verificata il 12 novembre 2026. Le unità riportano i percorsi specifici del server Atlante del farmaco: adattarli dopo l’inventario di una nuova istanza. Non installare le dipendenze audio nell’ambiente API e non copiare l’ambiente API nel worker.

## Confine fra API e audio

L’API espone soltanto le operazioni autenticate e applica quote, CSRF e ruoli. Firma il testo della risposta con HEALTH_SPEECH_SIGNING_KEY, una chiave casuale distinta lunga almeno 32 caratteri in produzione. La chiave rimane nell’API. Il worker conosce soltanto HEALTH_VOICE_TOKEN, usata come autenticazione interna: non può generare ticket pubblici validi conoscendo quella chiave.

L’API chiama /run/health-voice-api.sock, socket 0600 del solo utente del sito. Il nuovo servizio health-voice-isolated usa DynamicUser, rete privata, soli nuovi socket Unix, nessuna capability e filesystem protetto. Non vede /var/www, le chiavi Oracle/OpenAI o il segreto di firma. Codice, riferimento e modelli sono montati in lettura; stato del profilo e cache di compilazione hanno directory separate. La definizione e la semantica dei vincoli sono nella [documentazione systemd 255](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html).

Il trasporto HTTP su Unix impone un limite di 8 MB e una scadenza complessiva anche durante invio e lettura degli header. Produzione senza socket configurato non ripiega sulla porta TCP. Occupato restituisce 429, audio non valido 422, indisponibilità del servizio 503. Il browser conserva la modalità testo.

## Modelli e riferimento

TTS: Qwen3-TTS-12Hz-1.7B-Base, revisione fd4b254389122332181a7c3db7f27e918eec64e3. Riferimento: reference-user-confirmed.wav, SHA-256 d8a92b8d13ec9977ad1be25ea0a39ac3c17df72b979e5d63d1a857dab330a177. Il campione è l’autopresentazione dal reel DcNi, secondi 5,65–11,05. La voce è confermata dall’utente; la trascrizione resta di lavoro. Non si dichiara fine-tuning, certificazione di identità o somiglianza perfetta.

Modello e prompt sono quelli del campione 1.7B scelto dall’utente. Seed 2026, ICL audio+testo, temperatura 0,95, top-p 0,98, repetition penalty 1,05 e limite 600 token. Nessuna accelerazione, normalizzazione, modifica di frequenza o delle pause viene applicata all’uscita. Audio vuoto, non finito o fuori scala viene rifiutato.

STT: faster-whisper small, revisione 536b0662742c02347bc0e980a01041f333bce120, CPU int8 e quattro thread. Cache locale obbligatoria: il worker non scarica modelli. I cinque file del repository STT originale avevano permessi 0600. Sono stati copiati con gli stessi vincoli privati nella cache del servizio: 486.212.412 byte, tutti gli hash coincidenti, nessun permesso originale ampliato.

La copia STT viene esposta in lettura come /opt/health-voice-stt; il suo percorso di origine nella cache è mascherato nel namespace. Un semplice ReadOnlyPaths sul percorso simbolico della CacheDirectory non aveva impedito la scrittura: il vincolo corrente è un bind esplicito in lettura più InaccessiblePaths sull’origine. La prova reale verifica entrambe le vie. Per HF è montato soltanto il repository TTS necessario, senza altri modelli o eventuali file di autenticazione della cache.

## Preparazione su una nuova istanza

1. Preparare un ambiente audio separato con requirements-voice.lock, verificare i pesi fissati e il riferimento autorizzato. I pesi e gli audio privati non sono nel pacchetto del gruppo.
2. Copiare con l’utente del sito il worker, il riferimento e initial-profile.json in una directory privata dedicata. Il codice montato nel worker deve essere leggibile dalla sua identità; la directory privata esterna continua a proteggerlo dagli altri utenti dell’host.
3. Preparare worker.env da voice-worker.env.example, con la sola chiave interna. L’ambiente API riceve invece HEALTH_VOICE_SOCKET, HEALTH_VOICE_TOKEN e una chiave HEALTH_SPEECH_SIGNING_KEY distinta; conserva le proprie credenziali DB.
4. La copia privata STT va preparata prima dell’unità definitiva. Per ottenere la CacheDirectory gestita, usare una fase di preparazione isolata con profilo disabilitato, senza il bind STT finale e senza collegamento dall’API. Copiare il solo repository small nell’area privata dell’identità del servizio, con file 0600, directory 0700 e hash verificati. Non cambiare ricorsivamente i permessi del repository originale o usare il gruppo cliente condiviso per aprirlo.
5. Installare la definizione definitiva con il bind STT in lettura e l’origine nascosta. Riavviare solo il nuovo servizio. Provare come identità del processo: modelli leggibili ma non scrivibili, origine STT non accessibile, directory profilo scrivibile, segreti API negati, rete host irraggiungibile e socket rifiutato a un altro utente del gruppo cliente.
6. Eseguire il contratto con modelli mock, poi una sintesi/trascrizione pubblica reale. Collegare l’API solo dopo queste prove, preservando lo stato del consenso al momento del passaggio. Arrestare l’API durante quella lettura finale evita che un aggiornamento del vecchio profilo vada perso nella migrazione.

Sono passaggi operativi, non un’autorizzazione a riprovisionare altri tenant. Non sostituire file gestiti da ISPConfig o modificare utenti, ACL e servizi non necessari. Per la prima installazione servono i riferimenti autorizzati e la configurazione privata dell’operatore.

## Consenso e stato persistente

HEALTH_VOICE_PROFILE punta alla StateDirectory del nuovo servizio. Un file mancante può essere inizializzato dai metadati, ma sempre con enabled=False. File corrotto o non leggibile non abilita la sintesi e non viene sostituito automaticamente con uno stato attivo.

La modifica del profilo serializza gli aggiornamenti, scrive un tempfile 0600, esegue flush/fsync, rename atomico e fsync della directory prima dell’ack. Errori impediscono l’ack e ripuliscono il tempfile quando possibile. La sintesi controlla lo stato prima del lavoro, dopo la generazione e dopo la codifica WAV. Revocare non cancella audio già consegnati. Il salvataggio del file e l’audit Oracle sono operazioni distinte: in caso di errore rileggere lo stato e riconciliare l’audit, senza presumere che il profilo sia invariato.

Non ricopiare il vecchio profile.json sopra la StateDirectory: potrebbe contenere un consenso superato. Uno stato da ripristinare va verificato; se non è verificabile, mantenerlo disabilitato e richiedere una nuova attivazione autorizzata.

## Release corrente e recupero

Backup API prima del passaggio: private/release-backups/voice-uds-20261112T032254Z/app-before.tar.gz. Contiene configurazione privata: non includerlo nel pacchetto del gruppo. La vecchia unità rimane in /var/lib/rowtech-health/health-voice.service, ma il servizio è disabilitato, il collegamento systemd precedente è stato rimosso e la porta 11437 non ascolta.

In caso di guasto mantenere attiva la modalità testo e correggere il servizio isolato. Per un ripristino applicativo, fermare solo l’API Atlante del farmaco, verificare il backup, ripristinare con l’utente del sito i soli file interessati e riavviare l’API; controllare readiness e ruoli. Non riattivare automaticamente il worker precedente: riaprirebbe il confine meno protetto e potrebbe usare uno stato del consenso vecchio. La chiave di firma può essere rigenerata in modo sicuro se persa, invalidando i ticket vocali già emessi; non cambiare per questo le chiavi di cifratura clinica.

Il servizio definitivo usa al massimo 16 GB RAM, quattro CPU e una inferenza alla volta. Nelle prove: circa 9,79 GiB di picco cgroup e nessun riavvio automatico. La breve frase a freddo ha richiesto 25,265 s TTS e 5,164 s STT; la risposta dell’assistente dal sito, a modello caricato, 68,519 s TTS e 2,797 s STT. Non sono un test di carico o una promessa di latenza per ogni richiesta.

Evidenze: docs/voice-isolation-verifica.json, docs/qa/voice-isolated-contract-verifica.json, docs/qa/voice-isolated-security-verifica.json, docs/qa/voice-isolated-unit-verifica.json e docs/qa/voice-signing-verifica.json.


## Audio preparati e domande frequenti — 12 novembre 2026

Non è stato eseguito fine tuning dei pesi Qwen. Il modello vocale resta Qwen3-TTS 1.7B alla revisione fissata, con lo stesso riferimento, seed e preset approvato. Le domande esatte previste da `catalog_action` evitano l’inferenza dell’interprete, ma eseguono ogni volta le query Oracle con i filtri correnti; le domande libere continuano a usare il modello locale e l’eventuale fallback autorizzato. Il frontend distingue il catalogo dal modello nella provenienza della risposta.

Il worker prepara soltanto le frasi pubbliche elencate nel manifest in sola lettura `prepared-speech.json`, massimo 16 testi da 220 caratteri. Il modello genera il WAV una volta; il riuso è byte per byte, senza accelerazione artificiale o tagli. Testi liberi, dati personali e risposte fuori lista non vengono salvati. La chiave comprende testo, revisione modello, SHA del riferimento, trascrizione, lingua, seed e parametri. Ogni lettura richiede corrispondenza con lo SHA del WAV nel manifest controllato dal sito. File alterati, symlink, formato errato o riferimento cambiato impediscono il riuso.

Gli audio sono in `StateDirectory/prepared-audio` 0700, file 0600, massimo 64 MiB; nessuna directory audio pubblica. Anche le hit controllano il consenso prima e dopo la lettura e richiedono il normale ticket API firmato, account e quote. Il servizio può consegnare hit mentre una nuova sintesi usa il lock del modello. `Cache-Control: no-store` resta invariato sul trasporto pubblico.

Procedura per un nuovo elenco: con l’utente del sito salvare il manifest limitato a testi pubblici nel code bind in sola lettura; eseguire `private/app/.venv/bin/python scripts/prepare_voice.py` sul server. Lo script legge il token esclusivamente dalla configurazione privata, usa il socket Unix, interrompe se il consenso è disabilitato, genera e verifica gli audio, poi sigilla gli SHA nel manifest con rename atomico. Non abilita il consenso. Esegue infine letture hit e confronta gli SHA; il report privato non contiene chiavi. La preparazione usa lo stesso limite di CPU/RAM e una sintesi alla volta. Per cambiare ambiente adattare i percorsi nello script; non copiarvi segreti.

Se testo o dati cambiano e la nuova risposta non coincide con una frase preparata, il percorso resta una normale sintesi: la cache non restituisce un vecchio dato al posto di quello attuale. Le nuove frasi sulla CPU attuale continuano a richiedere decine di secondi. Per latenza interattiva su testo nuovo occorre misurare separatamente generazione in streaming e accelerazione GPU; nessun acquisto, servizio aggiuntivo o promessa di millisecondi è implicito in questa release.

Verifiche: suite 218 test passati con Oracle reale; contratto worker 40/40 con modelli mock e librerie audio reali; controlli locali 18/18 su funzioni e fixture. I report separano tali verifiche dalle misure di inferenza reale.


Misure live della cache: quattro audio, 1.820.336 byte complessivi, directory 0700 e file 0600. Preparazione reale 34,673–76,477 secondi; letture successive nel worker 12,466–16,876 ms, SHA identico. Dal Chrome abituale autenticato, tre percorsi domanda→ticket→audio HTTPS riusciti: domanda 67–117 ms; download audio 91–372 ms (include rete, autenticazione e trasferimento completo). Nessun autoplay o microfono attivato dal collaudo. Questi sono singoli campioni, non percentili o prove di carico. Voce invariata, nessun fine tuning. Riferimenti: `docs/qa/voice-prepared-live-verifica.json`, `voice-browser-live-verifica.json`, `voice-catalog-live-verifica.json`.
