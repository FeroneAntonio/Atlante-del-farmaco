# Direzione dell’interfaccia dell’Atlante del farmaco

Il marchio Atlante del farmaco usa un atlante aperto attraversato da un percorso. Il [logo SVG](../health/static/mark.svg) riprende il verde scuro (#102e21) e il lime (#d5f575) del sito.

Riferimento principale approvato da Antonio l’11 novembre 2026, [Photon Health su Awwwards](https://www.awwwards.com/sites/photon-health) e [sito originale](https://www.photon.health/), consultati nel Chrome abituale.

Dal sito originale sono stati verificati il fondo grigio chiaro, il testo quasi nero, l’accento ciano e la tipografia grotesk. L’Atlante del farmaco adatta questi elementi a una dashboard con numeri tabulari, filtri etichettati, grafici e tabelle. Il font di Photon è proprietario: Atlante del farmaco usa font di sistema. Marchio, testi, illustrazioni e codice di Photon non sono stati riprodotti.

Altri riferimenti consultati:
- [shadcn/ui Dashboard](https://ui.shadcn.com/examples/dashboard), per la gerarchia tra navigazione, indicatori, grafici e tabelle.
- [Healthora su Dribbble](https://dribbble.com/shots/27137280-Healthora-Healthcare-SaaS-Dashboard-Design), per la densità informativa ospedaliera.
- [Mobbin, studio sulle dashboard](https://mobbin.com/blog/what-good-dashboard-design-looks-like), per progressione da indicatori a dettaglio.

Applicate le indicazioni Row Tech per componenti ordinari: HTML semantico, struttura/stile/comportamento separati, controlli nativi, focus visibile, tabelle paginabili, gestione degli errori e nessuna dipendenza frontend. I grafici hanno una tabella equivalente accessibile. L’assenza del database produce uno stato esplicito, senza numeri sostitutivi.

## Vista Percorsi

[Percorsi](https://health.rowtech.it/percorsi.html?indicazione=IND0019) usa la consultazione per tappe e la gerarchia grafica di [FiloVerde](https://filoverde.sitoclone.it/) come riferimento. Cerca il principio, il nome commerciale, l’area o una parola dell’indicazione. I risultati mostrano gli atti e gli intervalli tramite query Oracle. La stessa schermata si adatta a una colonna su mobile.

La seconda revisione riproduce la struttura della ricerca e della scheda di Filo Verde. [Componenti e attribuzioni](FILO-VERDE.md).

L’header delle sette pagine è condiviso, con un solo foglio di stile, menu nativi per macroarea, indicatore della pagina corrente e accesso alla scrivania mostrato dopo verifica dei permessi.
