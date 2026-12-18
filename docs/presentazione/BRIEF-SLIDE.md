# Brief per il PowerPoint

**Atlante del farmaco · Progetto di Basi di Dati**
**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

Seguire il [copione a cinque voci](COPIONE-CINQUE-VOCI.md). Preparare una presentazione 16:9 con circa 12 slide principali e 4 di riserva. Mettere l’approfondimento nelle note del relatore, con passaggi da dire, file di riferimento e una domanda possibile del professore. Se la figura fosse troppo grande, inserirla come orientamento e fare un ritaglio ad alta risoluzione della relazione da spiegare. Le frecce devono corrispondere al senso degli attributi e delle chiavi. Citare la fonte vicino al grafico o alla schermata.

| Slide | Titolo | Cosa deve far vedere | Nelle note |
|---:|---|---|---|
| 1 | Atlante del farmaco e la traccia | Domanda iniziale, corso e cinque autori | Alfonso apre con struttura, indicazione e data |
| 2 | Modello E-R | Panoramica e relazione tra atti e percorso clinico | Alfonso mostra cardinalità ed entità |
| 3 | Relazionale e DDL Oracle | TESTO_ATTO con PK composta, PIANO con FK e AUTORIZZAZIONE | Alfonso spiega vincoli e indice |
| 4 | Caricamento e qualità | Dai 17 CSV a tabelle e anomalie | Nello distingue sei duplicati e otto orfane |
| 5 | PL/SQL e affidabilità | Controllo a fine istruzione, due sessioni e prova di restore | Nello spiega trigger, concorrenza e ripristino |
| 6 | Revisione Oracle | Cinque sottoquery prima, due aggregati dopo | Nello mostra risultati equivalenti e circa 68% di letture logiche in meno nel riepilogo generale |
| 7 | Cabozantinib, IND0019 | Catena regolatoria, due date e PDF regionale | Luigi spiega 19 sedi nell’atto e 15 centri riconciliati |
| 8 | Confezioni e ritiro | Una scheda con AIC e sportello | Luigi distingue prescrizione, ritiro e giacenza |
| 9 | Dal browser a Oracle | Apache, Uvicorn, FastAPI, driver Oracle e ritorno JSON | Andriy mostra una richiesta di Percorsi |
| 10 | Dashboard e profili | Un solo filtro e il calcolo di un indicatore | Andriy dichiara popolazione e denominatore |
| 11 | Assistente e SELECT | Sei atti via vista, poi anteprima ed esecuzione per ruolo | Antonio distingue regola, fallback e SQL diretto |
| 12 | Telefono e chiusura | Ivosidenib, data ISO e risultato Oracle | Antonio mostra la chiamata o la scheda di riserva |
| R1 | Dizionario Oracle | Tre tabelle cruciali con colonne e vincoli | Atto, autorizzazione, piano |
| R2 | Viste e metriche | SQL commentato e formula spesa media | DISTINCT, orfane, date, NULL |
| R3 | Ruoli e accessi | Matrice risorsa/ruolo e PDF | Sessione, MFA, audit e isolamento |
| R4 | Modelli e fonti | Tabella con Qwen, GPT, Whisper, Qwen TTS | Preaddestramento dei fornitori e integrazione del gruppo |

Fonti: [E-R pubblico](https://health.rowtech.it/schema-er), [Percorsi](https://health.rowtech.it/percorsi?indicazione=IND0019), [dossier](DOSSIER.md), [appendici](APPENDICI.md), [laboratorio](LABORATORIO-ORALE.md), [verifiche](VERIFICA-2026-12-12.md). Le tre figure SVG della versione pubblicata sono in health/static. Per i grafici usare un account dimostrativo e inquadrare soltanto dati aggregati.
