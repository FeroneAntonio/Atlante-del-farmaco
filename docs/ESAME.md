# Atlante del farmaco all’esame di Basi di Dati

L’Atlante del farmaco collega gli atti regolatori della Campania ai dati clinici sintetici forniti nella traccia. La consegna include la base dati Oracle ricostruibile, la dashboard web, la relazione e le prove. Il portale live offre anche funzioni web sviluppate separatamente.

## Cosa mostrare dal PC

1. Aprire [Progetto](https://health.rowtech.it/#idea) e spiegare il collegamento tra atti, indicazioni, strutture e piani terapeutici.
2. In [Schema E‑R](https://health.rowtech.it/schema-er.html#clinico), mostrare il disegno originale del gruppo e spiegare una cardinalità. Ogni piano riguarda esattamente un paziente. Un paziente può avere da zero a molti piani. Aprire lo [schema relazionale](https://health.rowtech.it/schema-er.html#relazionale), cercare `PIANO` e mostrare la FK verso `PAZIENTE`. La relazione contiene anche la spiegazione delle differenze tra diagramma concettuale e DDL.
3. Aprire [Percorsi · Cabozantinib](https://health.rowtech.it/percorsi.html?indicazione=IND0019). Mostrare le due categorie di evidenza. Parere EMA, decisione UE, determina AIFA e GU documentano il medicinale. Il codice `IND0019` collega con precisione il centro all’indicazione nell’autorizzazione campana. Aprire un PDF regionale e confrontare il 1 gennaio 2024 con il 30 settembre 2026. La data cambia gli intervalli efficaci. Un centro presente più volte conta una sola volta.
4. Aprire [Scrivania analisi](https://health.rowtech.it/analisi.html) con il profilo verificato. Mostrare il filtro per periodo e un grafico, poi la conformità. Spiegare che abbiamo conservato le anomalie dello storico e che le nuove scritture passano i trigger. Per esempio, un piano scaduto fa rifiutare una nuova prescrizione. Le erogazioni orfane storiche sono conteggiate a parte.
5. Chiudere con le [strategie di affidabilità](affidabilita.md) e le [prove Oracle](qa/consegna-oracle.json). Due sessioni concorrenti verificano la guardia sulle scritture. Il restore Data Pump precedente è stato verificato in un altro schema. La replica periodica è una strategia documentata.

## Come rispondere alle domande del gruppo

- **Il relazionale esiste?** Sì. `sql/01_ddl.sql` definisce le 28 tabelle del corso; la pagina Schema E‑R consente di cercare tabelle, PK, FK e leggere lo stesso DDL. È importante spiegare la traduzione dall’E‑R del gruppo. Per esempio, *farmaco* diventa `PRINCIPIO_ATTIVO`, `MEDICINALE` e `CONFEZIONE`; `DETERMINA_FARMACO` risolve l’associazione tra determinazioni e medicinali.
- **La vista ispirata a FiloVerde è pertinente?** Sì, concretizza il percorso regolatorio descritto nella traccia. Si cerca una malattia attraverso le indicazioni terapeutiche e si mostrano date e riferimenti del dataset. Un vuoto indica una lacuna delle fonti importate. Gli esiti AIFA restano quelli della fonte. La patologia ha un’indicazione terapeutica e un’area, mentre a progredire fra gli atti è il percorso del medicinale.
- **Come si lega l’autorizzazione a un atto?** `AUTORIZZAZIONE.ATTO_ID` punta ad `ATTO.ID`. La coppia `PRINCIPIO_ID`–`INDICAZIONE_CODICE` e la struttura individuano l’ambito, con estremi inclusivi `DATA_INIZIO` e `DATA_FINE`. L’atto può citare una determina, a sua volta collegata alla GU quando l’informazione è disponibile.
- **Serve un’app?** La traccia richiede dashboard e codice o export per ricostruirle. L’applicazione web copre questa parte. L’assistente SQL è facoltativo e usa un account di sola lettura.
- **Come si integra il data warehouse?** Una vista Oracle alimenta lo schema a stella `HEALTH_DW`. Mostrare la query per mese, ASL e principio e l’ora del caricamento nella dashboard. I pazienti distinti vengono calcolati sull’intero periodo tramite le viste operative. [Installazione, modello e query del data warehouse](DATA-WAREHOUSE.md)

## Preparare la consegna

Il file dell’appello del 17 dicembre si chiama **gruppo_Neltharion_Health.zip**. Comprende lo schema e gli script in sql/, il codice delle dashboard in CODICE/, la relazione sintetica e quella dettagliata in RELAZIONE/ e i materiali dell’assistente facoltativo in assistente/.

Dal clone GitHub preparare prima i materiali del corso, poi generare lo ZIP.

    python scripts/manage.py prepare --archive /percorso/Health.zip
    python scripts/package.py --gruppo Neltharion

Il generatore usa la relazione finale già presente nel repository e include i 17 CSV e i PDF regionali preparati in locale. Se sono già estratti altrove, passare il percorso della cartella materiali con l’opzione --materiali. Aprire il README dentro lo ZIP per seguire i comandi di ricostruzione dalla cartella CODICE.
