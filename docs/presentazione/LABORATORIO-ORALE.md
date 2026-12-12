# Laboratorio per l’orale

Usare un’istanza didattica per gli esempi SQL e lasciare il sito live in sola consultazione.

## Dalla cardinalità allo schema relazionale

Aprire [schema E-R](https://health.rowtech.it/schema-er) e cercare “segue” nel percorso clinico. Nel DDL identificare PIANO.PAZIENTE_CODICE e la FK, poi fare la stessa cosa per PIANO.INDICAZIONE_CODICE. Fare un esempio con due piani dello stesso paziente. Entrambi puntano a una sola anagrafica. Per una visita, seguire VISITA.PIANO_CODICE fino a PIANO e solo dopo ricavare il paziente.

    SELECT p.codice, p.paziente_codice, i.codice AS indicazione,
           p.data_emissione, p.data_scadenza
    FROM piano p
    JOIN indicazione i ON i.codice = p.indicazione_codice
    WHERE p.data_emissione <= DATE '2026-09-30'
      AND p.data_scadenza >= DATE '2026-09-30'
    FETCH FIRST 10 ROWS ONLY;

L’esempio isola la condizione temporale del piano. Le query ufficiali aggiungono criteri di conformità, autorizzazioni e filtri della metrica. Si esegue su Oracle didattico, fuori dalla modalità di analisi limitata a viste aggregate.

## Efficacia a data fissa

    SELECT COUNT(DISTINCT a.struttura_codice) AS centri
    FROM autorizzazione a
    WHERE a.indicazione_codice = 'IND0019'
      AND a.data_inizio <= DATE '2026-09-30'
      AND (a.data_fine IS NULL OR a.data_fine >= DATE '2026-09-30');

Sostituire entrambe le date con DATE '2024-01-01'. Spiegare perché DISTINCT è riferito al codice di struttura, perché non si sommano righe di atti diversi e perché NULL nella fine rappresenta un intervallo aperto. La query è un esempio sul nucleo del corso. La pagina pubblica applica le proprie viste di efficacia e include le evidenze.

## Intervalli, transazioni e compound trigger

Disegnare un’autorizzazione operante da 10 gennaio fino a data aperta. Un atto di sostituzione completa subentra il 1 giugno e la precedente termina il 31 maggio. Mostrare una prescrizione proposta durante la modifica. Nella prima sessione la scrittura acquisisce il lock, nella seconda la richiesta di scrittura attende fino al limite. Dopo commit si rivaluta il piano usando la nuova situazione. Dopo rollback si torna a quella precedente. In un test isolato usare le fixture della suite e fare rollback.

Separare due problemi. Il lock impedisce che due transazioni effettuino verifiche incompatibili. Il compound trigger permette di aggregare le quantità dopo una modifica che può avere interessato più righe. Esempio: quattro confezioni prescritte e due erogazioni da tre non possono dare un aggregato accettabile.

## Data mart e denominatori

    SELECT mese, asl, principio,
           COUNT(*) AS erogazioni,
           SUM(confezioni) AS confezioni,
           SUM(costo_euro) AS spesa
    FROM health_dw.v_erogazioni
    GROUP BY mese, asl, principio
    ORDER BY mese, asl, principio;

Prima di leggere il numero, dichiarare la grana. Sommare gli importi è possibile se ogni erogazione appare una sola volta nella vista. Per pazienti distinti sul trimestre usare il calcolo sul periodo e non la somma dei distinti mensili. Precisare quale colonna rappresenta l’ASL e come viene etichettata una riga orfana.

## Modelli, interpretazione e voce

Nel widget pubblico chiedere **Quali centri sono autorizzati per cabozantinib al 01/01/2024?**. Aprire “Dati, interrogazione e fonti”. Spiegare che la scelta dell’azione ha saltato il modello, ma Oracle ha calcolato il risultato. Ripetere con il 30 settembre 2026. Per una domanda libera, descrivere la diramazione Qwen e lo schema JSON. Per una domanda analitica privata usare un account autorizzato o mostrare il codice e la sequenza generate→execute.

Per il suono, distinguere tre cronometri. STT per trasformare voce in testo, tempo di risposta del backend, TTS o lettura da cache. Per riascoltare una risposta già riprodotta il browser può mantenere il WAV della stessa risposta. L’audio pronto non sostituisce un nuovo dato Oracle.

## Check prima di collegarsi al proiettore

1. Aprire Home, Schema E-R, IND0019 e il PDF in schede già pronte.
2. Per mostrare la dashboard, accedere prima senza mostrare autenticazione e dettagli dell’account.
3. Tenere il dossier scaricato e il DDL disponibile offline.
4. Concordare chi risponde a vincoli, concorrenza, ETL, IA e sicurezza. Ogni parte deve saper spiegare il confine con la successiva.
5. Per ogni cifra dire origine, unità e data. Se il valore live differisce, leggere la data e la fonte prima di confrontarlo con gli appunti.
