# Modello testuale dell’Atlante del farmaco: gateway privato

Configurazione dedicata al sito web117, 12 novembre 2026. Questo servizio serve l’assistente a intenti e l’analista SQL. La voce usa un worker diverso, descritto in VOICE.md. Le definizioni sono riferimenti operativi da adattare, non un installer universale.

## Confine di accesso

L’API accede a HEALTH_OLLAMA_SOCKET=/var/www/clients/client1/web117/private/llm-gateway/run/api.sock. Directory 0700, socket 0600, proprietario UID5110. Il container modello ha rete `none`; il gateway condivide soltanto il suo namespace di rete. Nessuno pubblica porte host. L’altro Ollama del server, su 11434, appartiene a un altro progetto e non va modificato.

Il gateway accetta esclusivamente GET /api/tags e POST /api/chat. Modello qwen3:4b, digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7, verificato prima di ogni inferenza. Stream e think disabilitati; nessun tool, immagine o API di gestione. Opzioni fisse: temperatura0, contesto4096, quattro thread e massimo600token di risposta. Body32KiB, risposta128000byte, massimo8connessioni e una inferenza; deadline di ingresso8s, upstream72s più controllo tag5s. L’assistente web attende fino a 25 secondi per il modello locale sulle domande fuori catalogo. L’analista SQL ha una scadenza propria di 70 secondi. Il percorso a catalogo risponde senza inferenza. In caso di disconnessione del client il lavoro upstream può terminare entro il suo limite; la capacità resta occupata fino alla conclusione. Non viene promesso annullamento immediato dell’inferenza.

Le risposte contengono solo modello, done e testo assistant. I log del gateway non registrano prompt o risposte. Le eccezioni non espongono corpi upstream. Intestazioni Authorization esterne non vengono inoltrate al socket locale. La modalità production senza socket fallisce senza tornare al vecchio TCP.

## Container e risorse

Unità container-health-llm-private.service e container-health-llm-gateway.service sotto /var/lib/rowtech-health/llm-private-units. La prima è abilitata all’avvio e richiama la seconda; il gateway dipende dal modello e ne segue i riavvii. Riavviare il modello significa riavviare anche il gateway e ricostruire il namespace condiviso. La prova reale include inferenza prima e dopo questa operazione.

Ollama: docker.io/ollama/ollama@sha256:910d0d8107b538fb0894e63163eb195de0cc7aefcbc666dc62d3b18f71124592, versione0.40.16, massimo8GiB RAM e4CPU, nessuno swap aggiuntivo, root readonly, capability eliminate, no-new-privileges. Solo il volume /var/lib/rowtech-health/ollama/models viene montato su /models readonly. Le chiavi originali .ollama non sono montate; lo stato temporaneo è su tmpfs. Modelli già presenti, nessun download necessario.

Gateway: docker.io/library/python@sha256:a61cbd76a882645de7f91423329fe43a67eed60d7da24f9e5331414bb3618b20, UID5110:GID5005, massimo256MiB e1CPU,32processi, root readonly, capability eliminate. Mount soltanto del codice readonly e della directory socket in scrittura. Nessun .env API, credenziale DB o chiave provider. Il vincolo UID del gateway non sostituisce l’isolamento del modello: sono separati in due container con mount differenti.

## Rilascio e ripristino

Distribuire scripts/llm_gateway.py con l’utente SSH del sito; riavviare solo il gateway e verificare digest e inferenza. Per una nuova istanza predisporre modelli, directory e container dedicati; generare unità coerenti con la versione di Podman e fissare immagini/digest. Non riusare ciecamente gli identificativi container presenti nelle unità di questo server. Conservare i modelli originali e verificare spazio/mount prima di copiarli.

Prima del passaggio API creare un archivio privato di .env, health/assistant.py e health/unix_http.py. Aggiornare solo questi sorgenti e HEALTH_OLLAMA_SOCKET preservando segreti, consenso voce e budget. Dopo il riavvio API verificare assistente locale e generazione/esecuzione SQL con MFA. Solo dopo il collaudo fermare e disabilitare il vecchio container-health-llm.service e verificare la chiusura di 11436.

Per rollback preferire correggere il gateway e mantenere temporaneamente indisponibile il modello. La vecchia configurazione TCP consentiva accesso ad altri utenti Unix: riabilitarla riapre quel confine. Non riabilitarla automaticamente. Non modificare l’altro Ollama11434. Le copie private delle configurazioni contengono segreti e non vanno nel pacchetto del gruppo.

Il fallback GPT resta distinto: opt-in per richiesta, massimo10 al giorno e5USD/mese tramite prenotazione conservativa di0,02USD a richiesta e250prenotazioni mensili UTC. Questo rilascio non richiede nuove chiamate a pagamento e non cambia chiavi né limite. Non inviare cartelle cliniche al modello pubblico o al fallback.

## Evidenze e limiti

Prove locali: allowlist, limiti, digest, capacità, errori, deadline e assenza di fallback TCP; quelle del revisore usano trasporti simulati. Prove server: due inferenze reali, riavvio dipendente, namespace e mount, rifiuto socket per altro UID anche con stesso gruppo. Il controllo namespace non è una certificazione del kernel o del runtime container. OCR, pubblicazione regolatoria e avvisi sono attività separate.
