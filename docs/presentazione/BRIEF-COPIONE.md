# Brief per il copione e lo studio dell’orale

**Health · Progetto di Basi di Dati**
**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

Usare insieme [dossier](DOSSIER.md), [appendici](APPENDICI.md), [laboratorio](LABORATORIO-ORALE.md), [verifiche](VERIFICA-2026-12-12.md), [DDL](../../sql/01_ddl.sql), [trigger](../../sql/03_trigger.sql), [package](../../sql/04_procedure.sql) e [viste](../../sql/05_query.sql). Aprire il [caso IND0019](https://health.rowtech.it/percorsi?indicazione=IND0019).

## Consegne richieste

- Copione da 12 minuti per cinque persone, con transizioni pronunciate e versione di riserva da circa 7 minuti. L’assegnazione definitiva degli speaker spetta al gruppo. Non inventare contributi individuali.
- Cinque schede di studio. Ognuna deve includere definizioni, dipendenze, due esempi, possibili obiezioni, risposte e riferimenti esatti a tabelle o componenti.
- Un’interrogazione simulata con domande progressive su vincoli, concorrenza, qualità del dato, metriche, modelli e sicurezza. Chiedere di motivare i compromessi.
- Una variante offline della demo che usi SVG, DDL, rapporti e screenshot già raccolti. La voce può essere illustrata anche senza riprodurla.

| Tempo | Blocco | Evidenza da mostrare |
|---|---|---|
| 0:00–2:10 | Problema, dominio e dataset | Caso IND0019 e distinzione indicazione-principio-AIC |
| 2:10–4:30 | E-R, modello relazionale e DDL | Panoramica, attributo multivalore, relazione ricorsiva, FK di PIANO |
| 4:30–7:10 | ETL, trigger e concorrenza | Una riga fonte, la guardia, l’intervallo e AFTER STATEMENT |
| 7:10–9:40 | Percorsi e dashboard | Due date, origine dei 15 centri, spesa media, warehouse |
| 9:40–12:00 | IA, voce, prestazioni e prova | Domanda deterministica, evidenza SQL, test e limiti |

## Affermazioni da mantenere precise

- Dire **15 centri restituiti dall’API per Cabozantinib al 30/09/2026** e **19 sedi elencate nell’atto**. L’elenco amministrativo e i record riconciliati hanno provenienza e semantica diverse.
- Il DDL crea 28 tabelle. E-R completo e panoramica hanno 19 entità e 28 relazioni. La riformulazione semplificata ha 20 entità e 29 relazioni. L’aggiunta concettuale rappresenta il testo prima multivalore.
- La FK di PIANO prova l’esistenza del riferimento. La conformità alla data richiede le regole PL/SQL.
- I dati clinici di esercitazione sono sintetici. Le fonti regolatorie sono documentali e versionate.
- Qwen3 4B è preaddestrato. Il gruppo ha sviluppato l’integrazione, l’interpretazione regolata, i permessi e la verifica. Il TTS usa condizionamento audio e testo da riferimento. Non attribuire training o fine-tuning al gruppo.
- Determinismo significa scelta dell’azione per un input riconosciuto. Oracle calcola i dati al momento. Sulla cache vocale misurare la sola lettura del WAV, separata dalla generazione.
- Le date e le soglie vanno dette ad alta voce. Il costo medio richiede un denominatore, il confronto Regione–AIFA un perimetro, un ritiro uno sportello documentato.

Il parlato deve suonare da gruppo universitario: descrivere la domanda, la scelta fatta, il motivo e un esempio che la dimostra. Evitare elenchi di tecnologie senza collegamento con il caso.
