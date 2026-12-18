# Data warehouse dell’Atlante del farmaco

Lo schema Oracle `HEALTH_DW` è il data mart della dashboard. La vista sorgente `HDW_SORGENTE` legge le viste operative e proietta solo le colonne usate dal caricamento. Con il portale esteso usa le viste aggiornate dal registro delle pubblicazioni. Con il solo nucleo del corso usa le viste base.

| Fatto | Grana | Misure |
|---|---|---|
| `FATTO_EROGAZIONE` | Una riga per erogazione | Costo, confezioni e indicatori di conformità |
| `FATTO_PIANO` | Una riga per piano | Conformità all’emissione |

Le dimensioni condivise sono data, struttura prescrivente, ASL di residenza, principio attivo e area. Nei piani la dimensione data è usata due volte, per emissione e scadenza. Le erogazioni orfane conservano spesa e quantità, con struttura e ASL mancanti e area «Non attribuibile».

Il job Oracle `HEALTH_DW.REFRESH_DAILY` ricarica lo snapshot alle 03:00, ora italiana. La procedura legge la sorgente a uno stesso istante e sostituisce fatti e dimensioni in un’unica transazione. Finché il caricamento è in corso rimane consultabile lo snapshot precedente. Con un errore il lavoro viene annullato e la data di aggiornamento resta quella dell’ultimo caricamento riuscito.

L’account della dashboard ha accesso in lettura alle viste e allo stato del caricamento. Il mart non raccoglie codici paziente o fascicoli. Spesa, andamento e conformità leggono il mart quando è attivo. Pazienti distinti e spesa media per assistito rimangono calcolati dalle viste operative per mantenere il conteggio esatto sull’intero periodo.

## Installazione e aggiornamento

1. Completare l’installazione Oracle del corso. Se si usa il portale esteso, applicare prima le migrazioni delle pubblicazioni e rilanciare `python scripts/portal_setup.py` per abilitare le ricerche salvate.
2. Dall’ambiente di manutenzione Oracle, con `ORACLE_SYSTEM_PASSWORD`, eseguire `python scripts/warehouse_setup.py`. Lo script crea gli oggetti, carica lo snapshot e registra il job. Se si aggiunge il registro delle pubblicazioni dopo il mart, rieseguire l’installazione per aggiornare la sorgente.
3. Impostare `HEALTH_USE_WAREHOUSE=1` nel runtime API e riavviare l’API. La dashboard mostra l’ora del caricamento. Con `HEALTH_USE_WAREHOUSE=0` le query tornano alle viste operative.

Per aggiornare subito lo snapshot, eseguire `python scripts/warehouse_setup.py --refresh` dall’ambiente di manutenzione.

Per la dimostrazione, la vista `HEALTH_DW.V_EROGAZIONI` permette di confrontare volumi e spesa al livello mese, ASL e principio:

```sql
SELECT mese, asl, principio, COUNT(*) erogazioni,
       SUM(confezioni) confezioni, SUM(costo_euro) spesa_euro, SUM(orfana) orfane
FROM health_dw.v_erogazioni
GROUP BY mese, asl, principio
ORDER BY mese, asl, principio;
```
