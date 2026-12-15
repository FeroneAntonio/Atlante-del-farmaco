# Revisione Oracle secondo i criteri del corso

Riferimento didattico: «Come superare l'esame di Basi di dati», §§ 3.1–3.3, 3.9, 4.1, 6.4–6.6. I criteri applicati sono grana della risposta, chiavi e dipendenze, vincoli dichiarativi, semantica dei trigger e misure dei piani di esecuzione.

## Risultati sullo stesso dataset

Revisione di partenza 70d1b9a. Confronto su Oracle Database Free 23 in container locale, con i dati della traccia, stessa istanza e stessi filtri per ogni coppia. Prima e dopo hanno restituito righe e valori identici in tutti e sei i confronti. Tempo misurato dal client Python locale fino a fetch completo, mediana di 12 esecuzioni per query dopo due passaggi di riscaldamento. Le letture logiche includono tutti i 14 passaggi e provengono da BUFFER_GETS/EXECUTIONS di V$SQL.

| Caso | Buffer gets prima → dopo | Mediana prima → dopo |
|---|---:|---:|
| Riepilogo, totale | 1.795,79 → 568,71 | 16,810 → 8,679 ms |
| Riepilogo, struttura | 1.027,50 → 568,71 | 11,672 → 6,699 ms |
| Riepilogo, area assente | 848,43 → 484,71 | 11,724 → 6,835 ms |
| Riepilogo, ASL | 1.016,43 → 568,71 | 12,282 → 7,481 ms |
| Riepilogo, finestra vuota | 159,57 → 61,71 | 0,542 → 0,437 ms |
| Vista recepimenti | 106,36 → 75,43 | 2,358 → 2,043 ms |

Sono misure del laboratorio, dipendenti da dataset, cache, macchina e statistiche. I piani dei casi principali e il JSON sono in questa cartella. Per raccogliere un piano con righe effettive e confrontarle con le stime usare lo script 07_piani_esecuzione.sql in una sessione Oracle didattica autorizzata. [Oracle, DBMS_XPLAN](https://docs.oracle.com/en/database/oracle/oracle-database/26/arpls/DBMS_XPLAN.html).

## Scelte di query

- **Riepilogo.** Un aggregato per piani e uno per spesa, ciascuno con una riga di risultato anche in assenza di eventi. Si mantiene il conteggio distinto dei pazienti. Le orfane restano esposte come conteggio globale. Il test di equivalenza comprende struttura, ASL, area inesistente e finestra vuota.
- **Recepimenti.** Due espansioni con equi-join per gli ambiti della determina, una per indicazione e una per principio. UNION ALL permette di tenere separati i due rami. Il DISTINCT finale conserva la grana atto, determina, principio e area. Non si introduce un join sulle confezioni.
- **Vincoli e trigger.** L’insieme dei canali ammessi è un CHECK di dominio. La compatibilità fra canale e tipo di farmacia coinvolge due tabelle e resta nel trigger. Le verifiche di esistenza si fermano al primo risultato. Il compound trigger delle quantità verifica i totali una sola volta per prescrizione toccata dalla stessa istruzione, dopo la modifica di tutte le righe. Se una prescrizione supera la quantità, l’istruzione viene annullata.
- **Interrogazioni da orale.** In 05_query.sql, il top cinque raggruppa prima per principio e usa ROW_NUMBER, con ordinamento deterministico anche a parità di spesa. La quota divide per il totale del periodo e resta indefinita a denominatore zero. La query delle assenze usa NOT EXISTS a livello di struttura e data. Il limite di fine periodo esclusivo comprende l’intera ultima giornata.

## Modello, dipendenze e indici

| Relazione | Chiave e dipendenze da spiegare |
|---|---|
| TESTO_ATTO | (atto_id, pagina) identifica il testo. La pagina da sola non identifica una riga, l’atto da solo può avere molte pagine. |
| PIANO | Il codice identifica il piano. L’indicazione determina il principio, che si ricava con una join. La struttura del piano è l’ambito storico della prescrizione e la compatibilità con il medico è verificata all’emissione. |
| VISITA | Il codice identifica la visita. Il paziente si ricava tramite il piano senza ripetere una FK ridondante nella visita. |
| PUBBLICAZIONE_GU | La stessa pubblicazione può riguardare molte determine. Serie, numero e data sono censiti una volta nella relazione della GU. |
| AUTORIZZAZIONE | L’identificatore tecnico supporta i riferimenti. Atto, struttura, indicazione e inizio sono unicità di dominio. L’assenza di sovrapposizioni richiede un controllo tra righe oltre alla chiave. |
| EROGAZIONE | La chiave identifica un evento con data, quantità e costo al momento dell’erogazione. Il canale storico è conservato come informazione dell’evento, con validazione del tipo di farmacia sulle nuove scritture. |

La verifica di 3NF parte dalle dipendenze effettive e dalle chiavi candidate. Per le relazioni descritte, gli attributi derivabili citati sono stati separati o giustificati come contesto operativo e storico. La tabella non è una dimostrazione di BCNF per l’intero portale.

Per una verifica d’autorizzazione, IX_AUT_RICERCA mette struttura e indicazione a sinistra e data_inizio dopo le uguaglianze. Un filtro su un intervallo si applica alla colonna senza racchiuderla in TRUNC. La data_fine aperta si gestisce con IS NULL. Per aggregazioni ampie l’ottimizzatore può scegliere un full scan. Aggiungere indici ha un costo sulle scritture e non si giustifica senza un carico misurato.

La guardia WRITE_GUARD serializza le scritture critiche fino a commit o rollback. Si può collegare questo lock mantenuto fino al termine al concetto di 2PL stretto senza attribuire a Oracle un 2PL globale per tutte le letture. La dashboard legge con consistenza a livello di istruzione sotto READ COMMITTED. Un backup logico testato, la ripresa interna con undo/redo e la replica futura sono temi distinti.

## Collaudo della consegna

Ricostruzione da zero su Oracle Free con il dataset del corso, 13 trigger attivi e zero oggetti invalidi. Il runner ha confrontato i conteggi della trasformazione con le tabelle caricate. Le nove interrogazioni dimostrative di 05_query.sql sono state eseguite. La vista di spesa restituisce 15.937 righe, 15.937 chiavi distinte e 8 erogazioni orfane. I due esempi di DBMS_XPLAN nello script 07 hanno restituito catene con righe effettive (A-Rows).

I test Oracle del nucleo confermano vincoli, rollback dello statement multi-riga, rifiuto delle sovrapposizioni e serializzazione su due sessioni. Dieci test Oracle passati. La verifica congiunta delle tre utenze del portale esteso è stata esclusa dal laboratorio del nucleo. I 234 test locali applicativi sono passati.
