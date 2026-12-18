# Atlante del farmaco: backup e prova di recupero

Il dump Oracle da solo non recupera chiavi di cifratura, PDF clinici cifrati, codice dei worker, consenso e riferimento della voce. La copia corrente comprende un export Data Pump dello schema HEALTH a SCN consistente e un archivio runtime distinto; entrambi sono cifrati GPG AES256 prima della copia fuori host. Il segreto GPG è custodito separatamente; non è nel pacchetto del gruppo.

## Prova ripetibile

Usare la workstation di manutenzione autorizzata, l'ambiente Python del progetto, la chiave SSH root di manutenzione e una configurazione privata locale con ORACLE_DSN e ORACLE_SYSTEM_PASSWORD. L'account SYSTEM non appartiene alla configurazione web. Controllare prima host/container/mount, spazio e inode di sorgente e destinazione. Il runtime verificato usa health-oracle, FREEPDB1, /var/lib/rowtech-health/oradata sul volume /var. Non è un installer universale per altri server.

Eseguire `python scripts/recovery_drill.py --state-dir /percorso/privato/nuovo-drill`. La cartella deve essere nuova per quel tentativo; log, inventario e impronte delle tabelle restano privati. Lo script richiede l'assenza di job schedulati/DBMS_JOB, trigger DDL e database link nello schema Atlante del farmaco prima di un restore nello stesso database. La presenza di tali oggetti richiede un'istanza di prova separata e un nuovo piano.

Dopo una prova riuscita eseguire `python scripts/seal_health_backup.py --state-dir /stessa/directory`: verifica il report riuscito e cifra dump e runtime sul server in una nuova directory privata senza sovrascrivere copie precedenti. Il segreto GPG deve già esistere e avere una copia separata. Se la cifratura si interrompe, verificare file e processo prima di ripetere; non cancellare copie per forzare il comando.

Il comando di drill prende una SCN, legge tutte le tabelle a quella SCN e produce il dump con FLASHBACK_SCN. Crea poi un nuovo schema HBR casuale, NO AUTHENTICATION, ACCOUNT LOCK, quota 1 GB, senza CREATE SESSION. Importa solo HEALTH con REMAP_SCHEMA ed EXCLUDE=USER,GRANT,SYSTEM_GRANT,ROLE_GRANT,DEFAULT_ROLE. Il filtro GRANT da solo non esclude privilegi di sistema e ruoli; non usarlo come prova di isolamento. Dopo l’importazione ricompila soltanto lo schema di prova con DBMS_UTILITY.COMPILE_SCHEMA prima di controllare gli oggetti invalidi. Non sostituisce tabelle o connessioni del sito. Confronta i contenuti tipizzati di tutte le righe con SHA256, includendo duplicati e nomi/ordine delle colonne. I CLOB sono letti integralmente tramite TO_CLOB e fetch_lobs=False; NUMBER è letto come Decimal. Non si confrontano soltanto conteggi e prefissi di testo.

La prova rifiuta oggetti invalidi, grant, autenticazione del clone e dipendenze del clone verso HEALTH. Quest'ultimo controllo è necessario: REMAP_SCHEMA può lasciare riferimenti espliciti dentro codice e definizioni. Non eseguire procedure del clone se i controlli non sono superati. In finally vengono rimossi solo lo schema temporaneo e il DIRECTORY creati dal tentativo; eventuali errori di pulizia sono fallimenti, non successi. Il dump privato resta per la cifratura e il recupero. Non rilanciare alla cieca dopo una disconnessione: controllare lo stesso processo, gli stati privati e le risorse Oracle prima di una nuova operazione.

## Contenuto e chiavi

L'archivio runtime raccoglie configurazione Oracle e API, sorgenti API/SQL/worker, dati originali e manifest, documenti già cifrati e unità Atlante del farmaco correnti; conserva il riferimento vocale verificato, manifest delle frasi e stato del consenso attuale. L'inventario delle dipendenze Python è incluso. Modelli e virtualenv sono dipendenze da reinstallare usando revisioni e versioni fissate, non duplicati da archiviare a ogni copia. La cache vocale è rigenerabile e non costituisce un dato clinico da recuperare.

Una fixture sintetica cifrata con la chiave clinica corrente consente di verificare che la chiave estratta dall'archivio sia utilizzabile. Non è una cartella clinica reale e non viene aggiunta al database. La verifica dell'archivio decifra in streaming senza estrarre configurazioni o PDF su disco. La copia off host deve coincidere negli SHA256; la copia separata del segreto deve essere disponibile e verificata senza mostrarla.

## Ripristino operativo

In un incidente preservare lo stato guasto, identificare la copia e verificare hash, chiavi e perimetro. Ricostruire prima un'istanza isolata compatibile con versione ed edizione Oracle, importare su schema distinto e ripetere i confronti. Ripristinare configurazione privata e documenti conservando proprietari/permessi. Non avviare vecchi worker TCP o ripristinare uno stato vocale attivo senza confrontarlo con il consenso corrente. Configurare ruoli minimi e separare manutenzione da API; non concedere privilegi generali al portale per facilitare il ripristino.

Prima del cambio DSN: login/MFA, isolamento degli account, decifratura documenti, query e vincoli, atti/avvisi, readiness, limiti GPT e voce autorizzata. Consentire scritture a un solo database. Il cambio DSN e il recupero dell'intero host non sono dimostrati dal solo import di uno schema nello stesso container.

Non presentare il risultato come SLA: il tempo di import è distinto dal tempo per ricostruire server, rete e servizi. Backup periodici, retention automatica, trasferimento periodico fuori host e restore completo su host pulito devono avere evidenze proprie; una copia manuale non dimostra RPO 24 ore o RTO 2 ore. Sul Mac corrente manca GPG: il controllo streaming usa il GPG già presente sul server, con byte cifrati confrontati rispetto alla copia locale. Installare/verificare un lettore GPG sul sistema di disaster recovery prima di considerare indipendente il recupero.

Riferimenti ufficiali: [Oracle Data Pump Import 26](https://docs.oracle.com/en/database/oracle/oracle-database/26/sutil/starting-oracle-data-pump-import.html), [restrizioni REMAP_SCHEMA](https://docs.oracle.com/en/database/oracle/oracle-database/19/sutil/datapump-import-utility.html), [fetch LOB nel driver](https://python-oracledb.readthedocs.io/en/latest/user_guide/lob_data.html).


## Esito del 12 novembre 2026

Snapshot SCN 2322663: 54 tabelle, 132.941 righe, tutte le impronte di contenuto coincidenti dopo importazione e ricompilazione. Export 68,940 s; import 48,378 s; import più verifiche dal dump 103,361 s. Non sono tempi di ricostruzione dell'intero host. Nessun oggetto invalido, grant del clone a utenti web, privilegio di sistema/ruolo del clone o dipendenza verso HEALTH. Clone senza autenticazione e bloccato durante la prova; schema e DIRECTORY temporanei rimossi e assenza verificata dal dizionario. Registro live a versione 0 e readiness HTTPS regolare dopo tutte le prove.

Dump 41.177.088 byte, cifrato 4.011.125 byte; runtime cifrato 103.982.028 byte, 306 file regolari verificati in streaming. Archivio e dump sono copiati sul Mac con SHA coincidenti, segreto GPG separato e corrispondente. Include 209 PDF fonte e il consenso/riferimento vocale corrente. Nel punto acquisito non esistono documenti clinici con metadati committati: il controllo di decifratura usa soltanto una fixture sintetica. Non dichiarare una prova su documenti di pazienti reali.

Il primo import aveva dati coincidenti ma il nuovo package HP_PUBLICATION_API richiedeva ricompilazione; il controllo successivo ha evidenziato che EXCLUDE=GRANT non esclude i privilegi di sistema/ruoli. Il tentativo finale adotta compilazione esplicita e tutti i filtri indicati sopra. Questi controlli sono parte della procedura ripetibile, non deroghe agli esiti richiesti.

Evidenze: docs/restore-current-verifica.json, docs/recovery-encryption-verifica.json, docs/recovery-offhost-verifica.json, docs/recovery-final-isolation-verifica.json. Sei test mirati al verificatore sono passati separatamente dalla precedente suite completa di 218 test; i contenuti Oracle sono stati verificati con il restore reale, non con quei mock.
