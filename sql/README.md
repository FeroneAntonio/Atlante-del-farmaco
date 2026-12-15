# SQL Oracle

I file numerati implementano il nucleo della traccia. Per la ricostruzione usare il runner descritto nella [guida alla consegna](../docs/ESAME.md).

| File | Ruolo |
|---|---|
| [01_ddl.sql](01_ddl.sql) | Crea le 28 tabelle del nucleo con PK, FK, vincoli e indici |
| [02_caricamento.sql](02_caricamento.sql) | Documenta il caricamento dei CSV tramite il runner Python |
| [03_trigger.sql](03_trigger.sql) | Applica le regole operative alle scritture |
| [04_procedure.sql](04_procedure.sql) | Definisce il package PL/SQL richiamato dai trigger |
| [05_query.sql](05_query.sql) | Definisce le viste e contiene le query dimostrative |
| [06_viste_percorso.sql](06_viste_percorso.sql) | Compone le viste del percorso del farmaco |
| [07_piani_esecuzione.sql](07_piani_esecuzione.sql) | Mostra piani e statistiche di esecuzione con DBMS_XPLAN |

L’ordine usato dal runner è **DDL → caricamento → package → trigger → viste**. In [extra](extra/) ci sono le estensioni, come portale, warehouse e monitor Farmacie. In [migrations](migrations/) ci sono gli aggiornamenti di schemi già installati. Le [evidenze Oracle](../docs/verifica-sql/README.md) conservano il confronto prima e dopo l’ottimizzazione.
