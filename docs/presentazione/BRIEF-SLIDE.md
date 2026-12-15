# Brief per il PowerPoint

**Health · Progetto di Basi di Dati**
**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

Seguire il [copione a tre voci](COPIONE-TRE-VOCI.md). Preparare una presentazione 16:9 con circa 12 slide principali e 4 di riserva. Mettere l’approfondimento nelle note del relatore, con passaggi da dire, file di riferimento e una domanda possibile del professore. Se la figura fosse troppo grande, inserirla come orientamento e fare un ritaglio ad alta risoluzione della relazione da spiegare. Le frecce devono corrispondere al senso degli attributi e delle chiavi. Citare la fonte vicino al grafico o alla schermata.

| Slide | Titolo | Cosa deve far vedere | Nelle note |
|---:|---|---|---|
| 1 | Health | Titolo, corso, cinque autori e una riga sul problema | Aprire con una domanda riferita a indicazione, data e centro |
| 2 | La traccia originale | Requisiti Oracle, CSV e dashboard | Mostrare pagina 3. La voce rientra nelle estensioni |
| 3 | Il modello E-R | Due percorsi che si incontrano sull’indicazione | Panoramica con 19 entità e 28 relazioni |
| 4 | Dal concettuale al relazionale | TESTO_ATTO con PK composta e PIANO con FK | Distinguere le 28 tabelle dalle entità del diagramma |
| 5 | Fonti, ETL e anomalie | CSV, riconciliazione, transazione Oracle | 15.937 erogazioni distinte e otto orfane |
| 6 | Regole PL/SQL | Prescrizione, sostituzione di un atto e controllo quantità | Compound trigger ed estremi inclusivi |
| 7 | Concorrenza e ripristino | Due sessioni, guardia e prova di restore | READ COMMITTED, FOR UPDATE WAIT 5, copia logica e replica prevista |
| 8 | Cabozantinib, IND0019 | Schermata del percorso con data e fonte del centro | 15 centri riconciliati e 19 sedi nell’atto con perimetro spiegato |
| 9 | Dashboard e data mart | Un solo filtro e il calcolo di un indicatore | Browser, Apache, FastAPI e Oracle. Dichiarare grana, periodo e denominatore |
| 10 | Revisione Oracle | Riepilogo prima e dopo, due aggregati e letture logiche | Risultati equivalenti nei casi provati e circa 68% di letture logiche in meno nel riepilogo generale |
| 11 | Assistente web, farmacie e ritiro | Domanda, risposta, fonte. Una confezione AIC con sportello | Separare query predefinite, SELECT validata, correzione proposta del nome e disponibilità |
| 12 | Il database al telefono | Ivosidenib, primo gennaio 2024, data ISO e risultato Oracle | Mostrare la demo o la schermata di riserva. Citare Luca, confini pubblici e misure dei due segmenti |
| R1 | Dizionario Oracle | Tre tabelle cruciali con colonne e vincoli | Atto, autorizzazione, piano |
| R2 | Viste e metriche | SQL commentato e formula spesa media | DISTINCT, orfane, date, NULL |
| R3 | Ruoli e accessi | Matrice risorsa/ruolo e PDF | Sessione, MFA, audit e isolamento |
| R4 | Modelli e fonti | Tabella con Qwen, GPT, Whisper, Qwen TTS | Preaddestramento dei fornitori e integrazione del gruppo |

Fonti: [E-R pubblico](https://health.rowtech.it/schema-er), [Percorsi](https://health.rowtech.it/percorsi?indicazione=IND0019), [dossier](DOSSIER.md), [appendici](APPENDICI.md), [laboratorio](LABORATORIO-ORALE.md), [verifiche](VERIFICA-2026-12-12.md). Le tre figure SVG della versione pubblicata sono in health/static. Per i grafici usare un account dimostrativo e inquadrare soltanto dati aggregati.
