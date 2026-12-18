# Concorrenza, backup, recovery e replica

## Concorrenza

Oracle mantiene le letture consistenti e usa READ COMMITTED per le transazioni dell'applicazione. Per impedire che una sostituzione e una prescrizione si basino su verifiche incompatibili, i trigger BEFORE STATEMENT acquisiscono la riga write_guard con FOR UPDATE WAIT 5. La guardia resta detenuta fino a commit/rollback. Copre autorizzazioni, piani, prescrizioni, erogazioni, atti e relazioni tra atti.

È una serializzazione esplicita delle scritture operative: semplice da verificare su questo dataset, con throughput limitato. Le letture della dashboard continuano via MVCC. In una versione ad alto carico la guardia andrebbe partizionata per ambito con ordine deterministico dei lock e test sulle contese, senza cambiare il contratto delle operazioni. Per il corso si giustifica la guardia globale e si verifica il timeout in una seconda sessione.

I compound trigger verificano le quantità dopo la fine dell'istruzione DML. La seconda sessione di test deve ricevere il timeout del lock, poi può riprovare l'intera transazione. Non si ritenta soltanto un sottoinsieme dopo un errore applicativo.

## Indici

La PK crea gli indici delle entità e delle relazioni. Gli indici espliciti coprono ricerca delle autorizzazioni, piani per paziente/struttura, prescrizioni per piano, erogazioni per prescrizione/data, diagnosi, visite e abilitazioni. Per l'aggregazione dell'intero piccolo dataset un full scan può essere la scelta corretta.

Dopo il caricamento raccogliere le statistiche con DBMS_STATS sullo schema. Confrontare EXPLAIN PLAN e tempi delle sei query prima/dopo gli indici, con dataset e filtri identici. Le misure sono da acquisire sul runtime Oracle effettivo. Gli indici non sono dichiarati efficaci sulla sola base della loro presenza.

## Backup e ripristino

Obiettivi di esercitazione proposti: RPO 24 ore e RTO 2 ore, da confermare misurando il restore. Conservare sette copie giornaliere e quattro settimanali, con una copia fuori dal disco/host Oracle. Il volume del container è persistenza, non una copia di backup.

Per i dati operativi usare un export Oracle Data Pump dello schema, dopo aver predisposto un DIRECTORY Oracle in una cartella del container scrivibile dall'utente oracle. Esempio da adattare al runtime:

    expdp health@localhost:1521/FREEPDB1 SCHEMAS=health DIRECTORY=HEALTH_BACKUP DUMPFILE=health_YYYYMMDD.dmp LOGFILE=health_YYYYMMDD.log

La password viene richiesta interattivamente. Copiare dump e log fuori dall'host, cifrare la copia e verificarne checksum e accesso. Non copiare semplicemente file del database aperto. Per strategie fisiche/PITR occorre configurare e verificare archivelog e gli strumenti supportati dalla distribuzione Oracle scelta.

Ripristinare il dump in un ambiente isolato, controllare oggetti INVALID, conteggi, SELECT dell'account lettore, trigger, procedure e query. Registrare durata, SHA del dump ed esiti. La ricostruzione dai CSV riproduce il dataset iniziale ma non recupera nuove prescrizioni: il backup deve comprendere lo stato operativo.

## Replica

Per il progetto si propone una copia logica periodica verso una seconda istanza isolata, restaurando export consistenti e verificandoli prima dell'uso. È una copia differita, con ritardo misurabile, e non è un failover automatico. L'eventuale replica continua va progettata scegliendo tecnologia ed edizione Oracle che la supportino e licenze appropriate.

In caso di guasto si sospendono le scritture, si sceglie l'ultima copia verificata, si registra l'eventuale perdita rispetto all'RPO e si cambia il DSN solo dopo il controllo della copia. Un solo nodo accetta scritture. La configurazione della seconda istanza e una prova di failover restano attività infrastrutturali da eseguire sull'ambiente scelto.

## Stato delle prove

Le strategie sopra soddisfano la definizione richiesta dalla traccia. L'esecuzione delle prove Oracle, dei piani e del restore viene registrata separatamente in VERIFICHE.md. Nessun obiettivo di RPO/RTO è presentato come già misurato.

## Prove effettivamente eseguite al 12 novembre 2026

Oracle e i servizi Atlante del farmaco sono in esecuzione sul server. La suite completa più recente ha passato 218 test, comprese transazioni e lock Oracle, privilegi separati, isolamento del portale, MFA e prenotazione concorrente del budget AI. Il backup Data Pump aggiornato a SCN 2322663 ha ripristinato 54 tabelle e 132.941 righe in uno schema distinto e bloccato, senza sovrascrivere il live: impronte complete coincidenti e nessun oggetto invalido dopo ricompilazione esplicita. Il clone non ha autenticazione, ruoli, privilegi di sistema o dipendenze verso HEALTH ed è stato rimosso dopo la prova. Dump/configurazioni cifrati e copia fuori host verificata; chiave separata.

La fotografia include le ultime migrazioni di atti e avvisi. Procedura ripetibile, filtri sui grant e misure in [RECOVERY.md](../deploy/RECOVERY.md). La decifratura della copia è verificata in streaming usando GPG sul server; il Mac conserva byte cifrati e chiave separata, ma manca un lettore GPG locale e il recupero completo su host pulito non è ancora provato. Non sono stati attivati backup periodici, replica continua o failover automatico. Gli obiettivi RPO/RTO sopra restano proposte, non SLA dimostrati. Il probe HTTP di 100 richieste sullo stesso host non misura traffico Internet o picco AI/voce. Piani di esecuzione e carico misto sono ancora da acquisire.
