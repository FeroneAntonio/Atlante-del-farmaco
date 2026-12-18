# Brief per il video dimostrativo

**Atlante del farmaco · Progetto di Basi di Dati**
**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

Usare il [copione finale a cinque voci](COPIONE-CINQUE-VOCI.md) per preparare una visita guidata di circa cinque minuti. L’idea è seguire una sola domanda dai documenti fino alla risposta. Lo spettatore deve capire quali dati sostengono una risposta e dove l’architettura interviene. La voce narrante può essere registrata da chi presenta. La voce sintetica dell’Atlante del farmaco è una funzione del prodotto dimostrata nella sua interfaccia e, se presente nel montaggio, va etichettata.

| Tempo | Inquadratura | Spiegazione suggerita | Testo a schermo |
|---|---|---|---|
| 0:00–0:25 | Home e schermata breve del caso d’uso | Da un’indicazione quali atti, centri e date riusciamo a ricostruire? | Atlante del farmaco · progetto di Basi di Dati |
| 0:25–1:05 | Panoramica E-R, zoom sul testo dell’atto e su PIANO | Come un requisito del dominio diventa una relazione | 19 entità · 28 relazioni |
| 1:05–1:55 | DDL e trigger con poche righe evidenziate | La FK collega le righe. Le validità temporali richiedono PL/SQL | Oracle · vincoli · transazioni |
| 1:55–2:45 | IND0019, data e PDF | Aprire la fonte e spiegare la differenza tra righe riconciliate ed elenco | Cabozantinib · IND0019 · data indicata |
| 2:45–3:25 | Dashboard e revisione Oracle | Mostrare un indicatore con filtro e il confronto tra le due query | Riepilogo generale: circa 68% di letture logiche in meno |
| 3:25–4:25 | Assistente e telefono | Mostrare la risposta datata su ivosidenib, la data ISO e la voce Luca se la linea è pronta | 01/01/2024 · zero centri documentati nei dati dell’Atlante del farmaco |
| 4:25–5:00 | Chiusura con evidenze e crediti | Che cosa è stato verificato e quali limiti dipendono dalle fonti | Cinque autori in ordine alfabetico |

- Registrare nel Chrome abituale con dati dimostrativi. Verificare che un cambio data sia visibile e che i font siano leggibili a 1080p. Escludere sessioni amministrative, codici d’accesso e notifiche personali.
- Aprire [Schema E-R](https://health.rowtech.it/schema-er), [Percorsi](https://health.rowtech.it/percorsi?indicazione=IND0019) e [Farmacie](https://health.rowtech.it/farmacie). Preparare PDF, SVG e una vista della query come riserva.
- Il video può mostrare “Ascolta” se l’audio parte nello scenario autenticato. Per un audio preparato registrare il suono del sito con l’etichetta “voce sintetica autorizzata”. Se il suono si blocca, usare la propria narrazione e mantenere il testo della risposta.
- Il dato “4,4 ms” riguarda una singola lettura interna dalla cache. Non usarlo come tempo della sintesi o della riproduzione dal browser.
- Riferimenti coerenti per la voce narrante e le grafiche: [dossier](DOSSIER.md), [laboratorio](LABORATORIO-ORALE.md), [verifiche](VERIFICA-2026-12-12.md).
