# Brief per il copione e lo studio dell’orale

**Atlante del farmaco · Progetto di Basi di Dati**
**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

Usare insieme [dossier](DOSSIER.md), [appendici](APPENDICI.md), [laboratorio](LABORATORIO-ORALE.md), [verifiche](VERIFICA-2026-12-12.md), [DDL](../../sql/01_ddl.sql), [trigger](../../sql/03_trigger.sql), [package](../../sql/04_procedure.sql) e [viste](../../sql/05_query.sql). Aprire il [caso IND0019](https://health.rowtech.it/percorsi?indicazione=IND0019).

## Copione, studio e adattamenti

Il [copione finale a cinque voci](COPIONE-CINQUE-VOCI.md) e il [PDF per le prove](Atlante-del-farmaco-copione-cinque-voci.pdf) fissano cinque blocchi consecutivi e una durata di prova di circa 20 minuti. I cinque nomi restano gli autori del progetto. Ogni relatore studia l’intero nucleo e sa spiegare autonomamente lo stesso caso. I materiali derivati per slide e video rispettano questo ordine.

- Aprire con la traccia, passare da modello e DDL a ETL, regole PL/SQL, dashboard e revisione Oracle, poi presentare assistente e telefono come estensioni.
- Collegare a ogni slide una prova esatta, una frase del copione e una schermata di riserva. Per il telefono usare il caso di ivosidenib al 1 gennaio 2024.
- Preparare schede di studio sui cinque blocchi e una simulazione con domande incrociate. Per le misure e la revisione del telefono consultare il capitolo 18 della relazione.
- Conservare la versione breve e la demo offline incluse nel copione.

## Affermazioni da mantenere precise

- Dire **15 centri restituiti dall’API per Cabozantinib al 30/09/2026** e **19 sedi elencate nell’atto**. L’elenco amministrativo e i record riconciliati hanno provenienza e semantica diverse.
- Il DDL crea 28 tabelle. E-R completo e panoramica hanno 19 entità e 28 relazioni. La riformulazione semplificata ha 20 entità e 29 relazioni. L’aggiunta concettuale rappresenta il testo prima multivalore.
- La FK di PIANO prova l’esistenza del riferimento. La conformità alla data richiede le regole PL/SQL.
- I dati clinici di esercitazione sono sintetici. Le fonti regolatorie sono documentali e versionate.
- Qwen3 4B è preaddestrato. Il gruppo ha sviluppato l’integrazione, l’interpretazione regolata, i permessi e la verifica. Il TTS usa condizionamento audio e testo da riferimento. Non attribuire training o fine-tuning al gruppo.
- Determinismo significa scelta dell’azione per un input riconosciuto. Oracle calcola i dati al momento. Sulla cache vocale misurare la sola lettura del WAV, separata dalla generazione.
- Le date e le soglie vanno dette ad alta voce. Il costo medio richiede un denominatore, il confronto Regione–AIFA un perimetro, un ritiro uno sportello documentato.

Il parlato deve suonare da gruppo universitario: descrivere la domanda, la scelta fatta, il motivo e un esempio che la dimostra. Evitare elenchi di tecnologie senza collegamento con il caso.
