# Registro regolatorio, ritiri e avvisi

La piattaforma conserva le tabelle originali del corso. Le pubblicazioni verificate vengono aggiunte a un registro distinto; le query web leggono viste prodotto che combinano lo storico con le versioni attive. Una pubblicazione della piattaforma non modifica l’atto ufficiale da cui è tratta e non è una nuova autorizzazione emessa dalla Regione.

## Pubblicazione verificata

La scrivania richiede bozza, riscontri applicabili, invio dell’autore e seconda approvazione motivata. La seconda approvazione conserva anche lo snapshot JSON della proposta. Solo il revisore che ha approvato può pubblicare quella versione, con conferma esplicita. Le approvazioni precedenti allo snapshot non vengono retroconvertite: occorre una nuova bozza e un nuovo riscontro.

L’API confronta la fonte censita sul filesystem e ricalcola la coerenza dei riscontri. Il package Oracle HP_PUBLICATION_API verifica ruolo e MFA configurata dei due attori, versione, approvatore distinto, snapshot, riscontri, riferimenti e intervalli. Il confronto [JSON_EQUAL](https://docs.oracle.com/en/database/oracle/oracle-database/26/sqlrf/json_equal-condition.html) ignora spazi e ordine dei membri, ma le due proposte devono essere JSON con chiavi uniche. Non è un confronto semantico clinico automatico. L’autenticazione MFA della sessione e la verifica dei byte PDF restano lato API: il package non autentica autonomamente una persona se vengono sottratte le credenziali runtime.

Le aggiunte non possono sovrapporsi a un’autorizzazione effettiva per la stessa struttura, principio e indicazione. Le chiusure indicano un ID esatto e diventano efficaci dalla data proposta: l’intervallo termina il giorno prima. I nuovi ID della piattaforma partono da1000000000; il setup e il package controllano che non collidano con quelli originali.

Una riga singleton HP_PUBLICATION_CLOCK viene bloccata con FOR UPDATE. Tutte le pubblicazioni e decisioni di ritiro sono serializzate rispetto al registro; il package blocca anche la bozza o la richiesta interessata. Pubblicazione, evento, avvisi, audit e revisione appartengono alla stessa transazione. Un savepoint interno annulla l’intera operazione se uno dei passaggi fallisce; l’API esegue commit solo al termine. Il package non esegue commit autonomi o DDL.

Una ripetizione sulla stessa bozza approvata restituisce la pubblicazione esistente e non reinserisce eventi o avvisi. Una versione già ritirata resta ritirata: non viene riattivata dal retry. Gli ID di sequenza possono avere buchi dopo rollback; il contatore pubblico viene aggiornato solo con la transazione riuscita.

## Registro e dati effettivi

HP_PUBLICATION conserva proposta e hash; HP_PUBLICATION_EVENT conserva pubblicazione/ritiro. HP_ACTIVE_PUBLICATION esclude le versioni ritirate. HP_EFFECTIVE_AUTHORIZATION applica le chiusure e combina le aggiunte con le righe originali, senza modificarle. Le copie HP_V_PIANI, HP_V_EROGAZIONI e HP_V_FATTI_SPESA alimentano le query web; HA_CONFORMITA usa la vista prodotto, mentre il nucleo SQL del corso mantiene i nomi e risultati originari.

Il registro pubblico mostra nomi, fonte, hash, efficacia e stato; non espone motivazioni editoriali, identità dei revisori o snapshot interni. È raggiungibile dalla voce Versioni del sito. La navigazione per cursore di versione evita duplicati quando arrivano nuovi eventi. I ritiri di vecchie pubblicazioni riemergono ordinati per ultima revisione, mantenendo visibili entrambe le versioni.

## Ritiro e rettifica

Un revisore richiede il ritiro con motivazione; un revisore diverso approva o rifiuta motivando. Le richieste non cambiano i dati pubblici finché non vengono approvate. Per approvare devono essere ancora validi entrambi gli attori; una richiesta di un attore che ha perso MFA può essere rifiutata per liberare la coda. Solo una richiesta pendente per pubblicazione.

Il ritiro è un evento e non cancella la pubblicazione. Non è consentito ritirare un’aggiunta con chiusure attive dipendenti: prima vanno esaminati quei ritiri. Il ritiro di una chiusura non deve creare sovrapposizioni con aggiunte successive; le anomalie già presenti nello storico del corso restano distinte dai nuovi conflitti. Le rettifiche si preparano come nuove bozze e richiedono nuovi riscontri; le versioni precedenti non sono riscritte. Non è ancora implementata una sostituzione multipla atomica di più pubblicazioni in un unico gruppo.

## Avvisi personali

Nei Salvati si attiva un filtro per struttura del dataset regolatorio, principio o entrambi; se entrambi sono scelti vale AND. Il server verifica gli ID e salva un filtro canonicalizzato filter_version1. I filtri legacy non vengono attivati automaticamente: l’interfaccia li indica come da aggiornare. I codici ministeriali senza corrispondenza verificata non vengono convertiti in codici del dataset.

Il package seleziona i follower al momento dell’evento e inserisce un solo avviso per account/evento, anche se più filtri coincidono. Un evento in corso può usare la fotografia delle preferenze già letta dalla transazione. Gli avvisi sono nella scheda personale Avvisi, con conteggio non letti, fonte e stato corrente della pubblicazione, paginazione e segna come letto. Un altro account non può leggere o segnare gli avvisi altrui. Nessuna email, push esterna o servizio a pagamento è stato attivato.

## Privilegi e installazione

Usare l’ambiente di manutenzione e seguire README: portal/security/identity/catalog, pairing, review_evidence_setup, publication_setup e infine analyst_setup. Il setup crea la migrazione09 e compila il package dal file10. Il DDL Oracle ha commit implicito; uno schema parziale viene segnalato e non viene ricreato automaticamente. Il package e le viste possono essere ricompilati dopo aver conservato una copia recuperabile.

Il runtime portale ha SELECT sulle tabelle del registro ed EXECUTE sul solo package. Gli avvisi concedono solo UPDATE(read_at), senza INSERT/DELETE né UPDATE delle altre colonne. Il contatore non è modificabile direttamente dal runtime. Le scritture protette appartengono al package AUTHID DEFINER; il proprietario DB resta un operatore privilegiato, non un soggetto contro cui questo registro sia immutabile.

Prima del rilascio sono state salvate spec/body del package in una directory privata locale e i file API/statici in private/release-backups/publication-20261112T055134Z/before.tar.gz,0600. La copia privata dell’ambiente non va nel pacchetto del gruppo. Per rollback applicativo fermare solo Atlante del farmaco API, ripristinare i file interessati con l’utenza del sito e riavviare. Un rollback che torna alle sole query storiche nasconde le versioni prodotto: se il registro contiene pubblicazioni, non effettuarlo silenziosamente. Conservare dati, eventi e revisione; correggere il servizio o rendere esplicitamente indisponibile quella funzione finché non torna coerente.

## Prove e confini

Suite completa:207test passati in225,80s, due avvisi di deprecazione. Gli otto nuovi test usano Oracle reale in due schemi temporanei isolati, senza copiare account, segreti, pazienti o righe live: solo strutture vuote e dati sintetici. Provano commit reali, notifiche deduplicate, IDOR, idempotenza, doppio revisore, conflitti concorrenti, ritiro, privilegi e rollback totale se fallisce una notifica. Gli schemi sono stati rimossi e il registro live è rimasto vuoto a revisione0.

L’esecuzione è stata inizialmente respinta dalla revisione automatica perché l’isolamento non era provato indipendentemente. Verifiche in sola lettura e una revisione separata hanno confermato il perimetro e individuato due difetti di cleanup, corretti con14prove mock; la richiesta rivalutata è stata approvata. Questo non equivale a isolamento da un amministratore Oracle ostile.

Sul sito live, senza pubblicare atti fittizi: readiness200/versione0, registro pubblico e avvisi200, filtro valido creato dal form e rimosso, filtro vuoto422, pubblicazione da account base403, UI senza overflow nel viewport provato. Sette risorse HTTPS coincidono con i sorgenti. Le prove UI aggiuntive31/31 sono mock e non sostituiscono una revisione raster completa. Non è stata simulata un’approvazione umana reale per pubblicare norme sul servizio live.
