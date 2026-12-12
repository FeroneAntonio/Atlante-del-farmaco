# Brief per il PowerPoint

**Health · Progetto di Basi di Dati**
**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

Preparare una presentazione 16:9 con circa 12 slide principali e 4 di riserva. Mettere l’approfondimento nelle note del relatore, con passaggi da dire, file di riferimento e una domanda possibile del professore. Se la figura fosse troppo grande, inserirla come orientamento e fare un ritaglio ad alta risoluzione della relazione da spiegare. Le frecce devono corrispondere al senso degli attributi e delle chiavi. Citare la fonte vicino al grafico o alla schermata.

| Slide | Titolo | Cosa deve far vedere | Nelle note |
|---:|---|---|---|
| 1 | Health | Titolo, corso, cinque autori e una riga sul problema | Aprire con una domanda riferita a indicazione, data e centro |
| 2 | Dal documento al paziente | Due percorsi che si incontrano sull’indicazione | Distinguere principio, medicinale, indicazione e AIC |
| 3 | Architettura | Browser → Apache → FastAPI/Uvicorn → Oracle. Ai lati i worker e il modello | Il frontend è HTML/CSS/JS nativo |
| 4 | Il modello E-R | Vista panoramica e due evidenziazioni sulle relazioni | Cardinalità esemplari, 19 entità e 28 relazioni |
| 5 | Dal concettuale al relazionale | Atto con testo multivalore → TESTO_ATTO con PK composta. PIANO con FK | Differenza tra 19/28, 20/29 e 28 tabelle |
| 6 | Fonti, ETL e anomalie | CSV → parsing → riconciliazione → transazione Oracle | Perché i valori fonte e DATA_ISSUE hanno valore probatorio |
| 7 | Vincoli e concorrenza | Due transazioni, linea temporale e guardia | READ COMMITTED, FOR UPDATE WAIT 5, compound trigger, estremi inclusivi |
| 8 | Cabozantinib, IND0019 | Schermata del percorso con data e fonte del centro | 15 centri riconciliati e 19 sedi nell’atto con perimetro spiegato |
| 9 | Dashboard e data mart | Un grafico reale o uno schema dei fatti e delle dimensioni | Dichiarare grana, range e denominatori |
| 10 | Assistente e analista SQL | Domanda → catalogo o LLM → azione → query → dati | Separare query predefinite e SELECT proposta e validata |
| 11 | La voce | Whisper Small → testo → risposta → Qwen3-TTS → WAV | Condizionamento, consenso e distinzione tra sintesi e cache |
| 12 | Verifiche e limiti | Tre evidenze e due limiti | 234 test senza Oracle, prove Oracle archiviate, 1.082 coppie verificate |
| R1 | Dizionario Oracle | Tre tabelle cruciali con colonne e vincoli | Atto, autorizzazione, piano |
| R2 | Viste e metriche | SQL commentato e formula spesa media | DISTINCT, orfane, date, NULL |
| R3 | Ruoli e accessi | Matrice risorsa/ruolo e PDF | Sessione, MFA, audit e isolamento |
| R4 | Modelli e fonti | Tabella con Qwen, GPT, Whisper, Qwen TTS | Preaddestramento dei fornitori e integrazione del gruppo |

Fonti: [E-R pubblico](https://health.rowtech.it/schema-er), [Percorsi](https://health.rowtech.it/percorsi?indicazione=IND0019), [dossier](DOSSIER.md), [appendici](APPENDICI.md), [laboratorio](LABORATORIO-ORALE.md), [verifiche](VERIFICA-2026-12-12.md). Le tre figure SVG della versione pubblicata sono in health/static. Per i grafici usare un account dimostrativo e inquadrare soltanto dati aggregati.
