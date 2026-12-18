# Assistente dell’Atlante del farmaco — estensione facoltativa della traccia

Schema e query sono sviluppati dal gruppo; il progetto non impiega funzioni Oracle native di interrogazione in linguaggio naturale.

Il modello locale Qwen3:4b riceve lo schema curato e produce JSON validato. In modalità pubblica sceglie un’intenzione e parametri: il backend usa query di catalogo. Nella scrivania analista genera invece SQL Oracle vero su viste aggregate dedicate, senza accesso a tabelle cliniche. Il direttore accede solo alla struttura associata, con un filtro SQL aggiunto dal server.

## File

- `health/assistant.py`: interprete, filtri locali e fallback minimizzato.
- `health/analyst.py`: prompt/schema, generazione SQL, parser AST, anteprima firmata e lettura Oracle.
- `sql/extra/05_analyst.sql`: viste `ha_spesa`, `ha_conformita`, `ha_centri`.
- `scripts/analyst_setup.py`: account limitato e sinonimi, creati dall’ambiente di manutenzione.
- `tests/test_analyst.py`: query ostili, limiti strutturali/semantici, anteprima e privilegi Oracle reali.
- `docs/analyst-verifica.json`: prova reale domanda → modello locale → SQL → Oracle.

## Percorso analista

Accedere come direttore o amministratore con MFA, aprire la scrivania e “Analista SQL”. Esempio: “Qual è la spesa totale per area terapeutica nel 2026?”. Controllare la query e i parametri proposti, poi confermare l’esecuzione. La prova reale ha generato il filtro `mese LIKE :v0`, valore `2026-%`, raggruppamento per `area` e cinque righe aggregate.

Il sottoinsieme SQL consente una SELECT su una sola vista; esclude join, CTE, sottoquery, lock, database link, dizionario e funzioni non ammesse. I valori diventano bind. Account dedicato con SELECT solo sulle tre viste, transazione read-only, massimo 100 righe visualizzate, timeout per chiamata Oracle 5 secondi. La sicurezza del parser non prova la correttezza della risposta; i controlli su raggruppamenti espliciti e formati dei mesi intercettano soltanto errori noti.

## Fallback e voce

Il fallback GPT del catalogo pubblico richiede scelta esplicita per domanda, chiave dedicata e budget configurato. Il progetto Atlante del farmaco ha limite autorizzato di 5 USD/mese con enforcement; il backend applica anche prenotazioni conservative e quota giornaliera. Il fallback è attivo e una prova reale è riuscita in 3,487 s; evidenza in docs/gpt-fallback-verifica.json. Il backend prenota 0,02 USD per tentativo: massimo 250 tentativi mensili, dieci al giorno, periodi UTC.

Audio: faster-whisper per trascrizione e Qwen3-TTS per voce sintetica da riferimento autorizzato. Sono servizi separati dall’ambiente API; non inviano documenti o cartelle a GPT. Nessun fine-tuning personalizzato dichiarato.

Riferimenti ufficiali: https://sqlglot.com/sqlglot.html e https://python-oracledb.readthedocs.io/en/stable/api_manual/connection.html.

## Worker vocale isolato

La produzione usa un socket Unix privato e un’identità diversa dall’API. Modelli e codice sono in sola lettura, senza rete; stato del consenso e cache di compilazione sono separati. La chiave HEALTH_SPEECH_SIGNING_KEY appartiene solo all’API e deve essere distinta da HEALTH_VOICE_TOKEN. In produzione l’assenza del socket o della chiave di firma non abilita un fallback TCP.

Configurazione in deploy/VOICE.md. Contratto con modelli finti, da eseguire nel runtime con requirements-voice.lock:

    HEALTH_VOICE_WORKER_PATH=/percorso/progetto/scripts/voice_worker.py python assistente/voice_worker_contract.py --report /percorso/qa/contract.json

I 31 casi non eseguono inferenze reali; la prova reale separata di sintesi e trascrizione è in docs/voice-isolation-verifica.json. I pesi e i riferimenti vocali privati non sono inclusi nel pacchetto del gruppo. Per ricostruirli servono il modello fissato e il riferimento autorizzato verificato per hash.
