# Atlante del farmaco · Relazione sintetica

**Gruppo Neltharion · Corso di Basi di Dati · A.A. 2026/2027**
Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello

## 1 · Progettazione concettuale

L’Atlante del farmaco risponde a una domanda della traccia. Data un’indicazione terapeutica e una data di riferimento, quali strutture della Campania sono autorizzate a prescrivere il trattamento e quale atto lo documenta?

Il modello E-R collega due percorsi. In quello regolatorio, il principio attivo ha indicazioni e confezioni. La decisione europea, la determina AIFA, la Gazzetta Ufficiale e gli atti regionali documentano gli impieghi. AUTORIZZAZIONE lega l’atto, la struttura e l’indicazione a un intervallo di validità. In quello clinico, un paziente può avere più piani. Da un piano derivano prescrizioni e visite. Una prescrizione può generare più erogazioni, ciascuna con confezione, farmacia, quantità e costo.

Prima di interrogare i dati occorre individuare la loro grana. Il codice AIC identifica la confezione, il codice IND identifica l’indicazione e la data di riferimento determina quali autorizzazioni sono efficaci. Le abilitazioni ai registri AIFA sono rappresentate separatamente dagli atti regionali.

## 2 · Progettazione logica

Il nucleo contiene 28 tabelle Oracle. In PIANO, la FK verso PAZIENTE rappresenta il rapporto uno a molti. MEDICO_REGISTRO risolve l’associazione molti a molti mediante una riga per coppia. TESTO_ATTO ha chiave composta da atto e pagina, perché il numero della pagina si ripete tra documenti. Le determine che citano la stessa pubblicazione usano un riferimento alla stessa riga della Gazzetta Ufficiale.

In AUTORIZZAZIONE abbiamo mantenuto atto, struttura, indicazione e date. Il principio attivo dipende dall’indicazione e si ricava con una join. L’atto può richiamare o sostituire un altro atto, relazione che conserva i due riferimenti verso ATTO. Nello storico il riferimento alla prescrizione può risultare assente per un’erogazione orfana. Quel caso è tracciato come anomalia.

## 3 · Progettazione fisica e regole Oracle

In Oracle, VARCHAR2 conserva i codici testuali, DATE rappresenta le date, NUMBER importi e quantità e CLOB il testo delle pagine. PK, FK, NOT NULL e CHECK presidiano identità, riferimenti e condizioni sulla riga. L’indice IX_AUT_RICERCA mette in testa struttura e indicazione, due valori cercati per uguaglianza, e prosegue con le date.

Il package HEALTH_RULES e i trigger applicano le regole sulle nuove scritture. Una prescrizione viene respinta se il piano è scaduto o manca l’autorizzazione. Un trigger composto verifica dopo l’istruzione il totale delle quantità erogate. La guardia WRITE_GUARD coordina le scritture critiche fino a commit o rollback.

Il riepilogo della dashboard è passato da cinque sottoquery a due aggregati, uno sui piani e uno sulle erogazioni. A parità di dati e filtri, i cinque risultati coincidono nei casi verificati. Il benchmark locale ha misurato circa 1.796 → 569 letture logiche e 16,81 → 8,68 ms di mediana. Un ripristino Data Pump è stato verificato in uno schema temporaneo. Il ciclo giornaliero e la seconda istanza sono previsti dal piano di esercizio.

## 4 · Pulizia e integrazione dei dati

Il dataset comprende 17 CSV, di cui nove regolatori da fonti pubbliche e otto clinici sintetici. Il caricatore Python normalizza date e identificativi, separa i campi con più valori e risolve i riferimenti usando chiavi e anagrafiche. SOURCE_ROW conserva la riga originale e DATA_ISSUE registra le anomalie, per rendere verificabile la trasformazione.

Nel CSV delle erogazioni c’erano 15.943 righe. Eliminate sei copie esatte, restano 15.937 eventi distinti. Otto non hanno una prescrizione verificabile. Il costo documentato concorre al totale generale e resta senza attribuzione per struttura o ASL.

Lo script esegue il DDL, carica lo storico, installa il package e i trigger, poi le viste. Il caricamento usa una transazione e controlli sui conteggi e sull’impronta delle sorgenti. La relazione dettagliata documenta i casi e le prove di ricostruzione.

## 5 · Dashboard realizzate

Le dashboard sono pagine HTML, CSS e JavaScript. Il browser invia i filtri alla API FastAPI. Python valida i valori e li passa a Oracle mediante bind. Oracle calcola i risultati e restituisce i record. Il browser aggiorna grafici e tabelle dai dati JSON.

Le viste alimentano confronti per ASL e struttura, piani attivi e in scadenza, spesa per area e principio attivo, andamento delle erogazioni, anomalie di conformità, tempi tra Gazzetta e recepimento regionale e confronto con i registri AIFA. L’utente vede periodo, perimetro e unità della metrica. La spesa media per paziente con erogazioni usa come denominatore i pazienti distinti con almeno un’erogazione nel periodo.

La pagina Percorsi affianca alle analisi il documento di origine. Nel caso Cabozantinib, l’atto elenca 19 sedi. L’API restituisce 15 centri riconciliati per IND0019 al 30 settembre 2026. La relazione dettagliata riporta fonti e criteri del confronto. Il codice delle dashboard e gli script SQL accompagnano il PDF nel pacchetto di consegna.
