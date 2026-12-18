# Riscontri per campo e seconda verifica

La scrivania conserva un riscontro per ogni campo che determina la proposta: struttura, principio, indicazione, data di efficacia e operazione. Sono richiesti anche la data finale se presente e, per una chiusura, l’ID esatto dell’autorizzazione. Quest’ultimo è un identificativo interno: la motivazione deve spiegare la corrispondenza con il contenuto della fonte, senza fingere che il numero interno sia stampato nel PDF.

## Conferma dell’autore

Solo l’autore può confermare i campi di una bozza non inviata. Ogni riscontro contiene il valore proposto, hash della proposta, ID e SHA-256 dell’atto originale, pagina, citazione, metodo, motivazione, autore e data. Il valore viene ricavato dalla proposta sul server: il browser non può fornirne uno diverso. Le fonti restano quelle originali nel manifesto del lettore.

Il riscontro può derivare dal testo, dall’OCR o dalla trascrizione visiva motivata dell’anteprima. Per testo e OCR il server ripete l’estrazione e verifica che la citazione compaia nella pagina, normalizzando soltanto Unicode, spazi e maiuscole. Il metodo visivo verifica la disponibilità dell’anteprima della pagina; la correttezza della trascrizione resta una dichiarazione del revisore. Tutti i metodi richiedono una conferma esplicita, inizialmente non selezionata. Il sistema non dichiara una confidenza automatica né certifica il significato della citazione.

Le letture per riscontro consumano la stessa quota30/minuto del lettore. Il worker mantiene i propri limiti di capacità, rete e risorse. L’OCR avviene prima del lock Oracle, poi la transazione ricontrolla versione, autore, stato e hash; la rilettura del riferimento usa lo stesso cursore, evitando una seconda connessione mentre il lock è detenuto.

## Versioni e correzioni

Ogni conferma aumenta la versione della bozza. Due conferme con la stessa versione iniziale non vengono fuse: una riesce, l’altra riceve409 e deve ricaricare. La sostituzione del riscontro conserva prima/dopo nella cronologia. Una correzione della proposta conserva valori e riscontri precedenti, invalida tutti i riscontri correnti e richiede nuove conferme. I contenuti inviati o decisi non possono essere riscritti da queste API.

La cronologia è in CLOB JSON e ha solo SELECT/INSERT per il runtime web; l’API non può cancellarla o aggiornarla. La cancellazione delle bozze padre è revocata al runtime, così il vincolo con cancellazione a cascata non permette di eliminare indirettamente lo storico. Le attestazioni hanno solo SELECT/INSERT. Il proprietario DB ha privilegi diversi: questa misura non costituisce un archivio immutabile contro il proprietario o un amministratore del database. La UI mostra le ultime100revisioni; le precedenti restano nel database. Citazioni, motivazioni e snapshot Unicode vengono legati esplicitamente come CLOB, compresi snapshot oltre32767byte.

## Secondo revisore

L’autore può inviare la bozza soltanto quando tutti i campi applicabili hanno un riscontro coerente con la proposta e la fonte corrente. Solo un altro revisore può approvare o rifiutare. L’approvazione richiede una motivazione e la dichiarazione esplicita di avere confrontato tutti i valori, le citazioni e le pagine. Viene conservata un’attestazione con hash della proposta, dell’insieme dei riscontri, della fonte, revisore e versione esaminata.

Il rifiuto richiede una motivazione e resta nella cronologia. Non richiede che una fonte assente diventi disponibile: si deve poter rifiutare anche una bozza incompleta. Le approvazioni storiche non vengono retroconfermate e non ricevono attestazioni inventate.

L’approvazione è editoriale e non pubblica automaticamente. Il passaggio separato documentato in [PUBLICATION.md](PUBLICATION.md) verifica attestazione, riferimenti e conflitti, applica il registro prodotto in modo atomico e crea gli avvisi. Le tabelle originali del corso restano conservate.

## Migrazioni e ricostruzione

Dopo portal/security/identity/pairing usare l’ambiente di manutenzione con proprietario e SYSTEM per:

    python scripts/review_evidence_setup.py

Il comando applica07_review_evidence e08_review_target. Le migrazioni sono additive; il DDL Oracle ha commit implicito e una migrazione parziale viene segnalata invece di essere rieseguita alla cieca. La08 estende il vincolo della07 con l’ID da chiudere; è separata perché la07 era già stata applicata prima della revisione finale. Le tabelle sono hp_review_evidence, hp_review_attestation e hp_review_evidence_history. Le API usano solo l’utenza portale: non trasferire credenziali proprietario/SYSTEM al servizio.

Backup del rilascio corrente: private/release-backups/review-evidence-20261112T045831Z/before.tar.gz,0600, con ambiente privato escluso dal pacchetto.

Prima del rilascio creare un backup privato dei soli file API/frontend interessati e dell’ambiente. Distribuire con l’utenza SSH di sito, aggiornare l’hash JS nell’HTML e verificare i byte serviti. Riavviare solo Atlante del farmaco API e provare login MFA, creazione bozza, fonte reale, conferma campo, errore di versione e correzione che invalida i riscontri. Non ripristinare la vecchia API come strada per pubblicare bozze non verificate. Le tabelle aggiuntive possono essere mantenute durante il rollback applicativo; non eliminarle automaticamente.

## Prove e limiti

I test Oracle usano account temporanei e mock della sola estrazione testuale: provano permessi, transazioni, versioni, citazioni, seconda approvazione, CLOB, ID di chiusura e quota. La prova concorrente sincronizza due estrazioni prima del lock e verifica un solo successo. Un test diretto tenta DELETE sullo storico con WHERE1=0 e attesta il rifiuto, oltre ai soli privilegi SELECT/INSERT. Oracle26ai restituisce ORA-41900 per il privilegio DELETE mancante, come descritto dalla [documentazione Oracle](https://docs.oracle.com/en/error-help/db/ora-41900/); non è una cancellazione riuscita.

La revisione locale del codice usa mock e non equivale alle prove Oracle o HTTPS. Le prove tecniche con una conferma simulata non sono una validazione clinica umana e non autorizzano pubblicazioni automatiche.
