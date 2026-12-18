# Atlante del farmaco in Campania · navigazione e accessi

## Progetto universitario

La home presenta la sequenza fonti → tabelle e chiavi → domanda in italiano → SQL e risposta Oracle. «Esegui su Oracle» mostra query, parametri e risultato per l’indicazione `IND0019`; l’assistente espone il provider, l’SQL effettivo e le righe. Nella scrivania autorizzata l’analista genera una SELECT locale e propone l’anteprima prima di eseguirla. Il relazionale espone i nomi fisici delle tabelle, le colonne di origine e destinazione, le PK composte e le FK, comprese le coppie indicazione–principio di `AUTORIZZAZIONE` e `PIANO`.

## Farmaci e ricerca

L’iter mostra il medicinale nelle fonti, parere EMA, decisione UE, determina AIFA, Gazzetta Ufficiale, atto della Campania e centri. Gli atti puntano ai PDF e al registro delle versioni. Il dataset del corso non riporta il luogo di produzione. La ricerca clinica è una consultazione separata e riprende la scheda di Filo Verde. Include un estratto dichiarato di ClinicalTrials.gov con fase, stato dello studio, date e sedi. Si aggiorna con `python scripts/research_snapshot.py`. Il numero di studi visualizzati dipende dai filtri e dal limite della selezione pubblicata.

## Farmacie

La directory include le sedi attive del [registro ministeriale](https://www.dati.salute.gov.it/it/dataset/farmacie/) al 03/12/2026, con i campi pubblici necessari e le coordinate disponibili. La mappa usa Google Maps con la chiave browser Row Tech di Filo Verde, limitata al servizio Maps JavaScript e ai domini autorizzati. Per una distribuzione autonoma, fornire `/static/farmacie-google-config.json` con `{"key":"<chiave browser>"}` e autorizzare il relativo dominio. Se il caricamento fallisce, resta disponibile la cartografia Natural Earth. Le distanze in linea d’aria sono calcolate nel browser. Il pulsante della posizione richiede il permesso del browser e il comune può essere usato come origine approssimativa. Un clic su una sede centra la mappa sulle coordinate pubbliche. Le sedi senza coordinate restano consultabili nella lista.

La ricerca include 160.038 confezioni autorizzate nell’[Anagrafica Farmaci AIFA](https://www.aifa.gov.it/liste-dei-farmaci) del 03/12/2026 e due confezioni aggiuntive della traccia. Per aggiornare l’estratto eseguire `python scripts/import_farmacie_aifa.py confezioni_fornitura.csv data/catalog/farmacie-aifa.csv.gz`. Dopo la scelta della confezione, [CercaFarmaco](https://www.cercafarmaco.it/il-servizio) riceve l’AIC attraverso il link. L’indirizzo resta una scelta dell’utente sul portale esterno. Per gli AIC supportati si può aprire anche il ritiro Dr. Max.

In produzione Oracle conserva le sedi in `HF_SEDE`, le confezioni in `HF_AIC`, le fonti in `HF_FONTE`, l’ultimo esito con orario e scadenza in `HF_GIACENZA` e le ricerche in corso in `HF_RICERCA`. Le ricerche e le giacenze hanno chiave composta da AIC e fonte. I package `HF_MONITOR` e `HF_RICERCHE` permettono al servizio di riservare e registrare soltanto queste verifiche. La migrazione si esegue con `python scripts/install_pharmacies.py`. L’opzione `--solo-fonti` aggiorna fonti e schede su un catalogo Oracle già caricato. In sviluppo si può usare Oracle con `HEALTH_PHARMACY_DATABASE=1`.

Per conoscere nuovi AIC, Atlante del farmaco usa i collegamenti della [sitemap Apoteca Natura](https://ordinaprodotti.apotecanatura.it/sitemap.xml) che corrispondono alle denominazioni AIFA. Lo script `scripts/index_pharmacy_links.py sitemap-*.xml` ricostruisce l’indice dei candidati. Quando si cerca un AIC, il servizio riserva in Oracle le verifiche per le sedi senza una scheda associata. L’associazione richiede la corrispondenza del codice stampato e dell’indirizzo pubblicato. Solo la dicitura di disponibilità immediata produce un risultato sulla mappa. L’indice conserva collegamenti e può proporre più schede per una denominazione. Il codice si conferma sempre sulla singola scheda.

Il servizio rinnova periodicamente gli esiti delle confezioni consultate negli ultimi trenta minuti, anche dopo la chiusura della pagina. Un esito vale cinque minuti e le richieste verso la stessa sede sono distanziate di almeno dodici secondi. La mappa ordina i riscontri ancora validi per distanza in linea d’aria. L’esito corrente conserva anche i casi differiti o da verificare. Le fonti senza una giacenza pubblica per AIC restano consultabili come collegamenti. Per sincronizzare interi inventari delle farmacie occorre un feed utilizzabile del fornitore.

## Ruoli applicativi

| Ruolo | Accesso |
|---|---|
| Utente | Percorsi, farmacie, ricerca clinica, strutture, area personale e assistente regolatorio |
| Paziente verificato | Utility pubbliche e proprio profilo sintetico, con deleghe previste |
| Medico ospedaliero | Utility pubbliche e flussi clinici assegnati o autorizzati, con MFA |
| Farmacista | Consultazione delle fonti degli atti e segnalazioni tramite le proprie richieste |
| Revisore degli atti | Professionista incaricato, invitato con ruolo `reviewer`. Scrivania per fonti, bozze, simulazioni e revisione con MFA |
| Direttore di struttura | Analisi, erogazioni storiche e Text-to-SQL limitati al proprio codice struttura, con MFA |
| Amministratore | Analisi aggregate, inviti e attività di amministrazione, con MFA in produzione |

Il direttore viene invitato da un amministratore e associato a una struttura reale del dataset. L’API da sessione ricava la struttura salvata, rifiuta filtri verso una sede diversa e lega la chiave Oracle. La proposta di SQL viene firmata includendo il perimetro. La SELECT validata contiene il filtro di struttura e viene eseguita con l’utenza Oracle analista in sola lettura. I tempi fra prescrizione ed erogazione derivano dallo storico; gli ordini di approvvigionamento e le loro date di consegna non sono contenuti nei CSV.

Nell’area personale, Utente e Paziente trovano la scheda **Farmacie e ricerche**. Possono eseguire una ricerca per medicinale o negli studi clinici e salvarla volontariamente per riaprirla da **Salvati**. Il revisore entra direttamente nella scheda **Revisione atti**.

Gli accessi dimostrativi sono distinti dai profili ordinari. Il medico usa un caso simulato, il paziente vede il proprio profilo sintetico in sola lettura, il farmacista consulta le fonti e il direttore vede gli aggregati della struttura assegnata. Il sistemista esegue un’esercitazione in memoria su una riga di esempio.

Per installare il nuovo schema del portale seguire `README.md`. `scripts/director_setup.py` aggiorna anche una precedente installazione dell’Atlante del farmaco. `scripts/relational_update.py` applica le chiavi composte dopo aver verificato la coerenza dei dati storici. Nella modalità locale del corso, `HEALTH_COURSE_LOCAL_ANALYTICS=1` abilita la dashboard su loopback per collaudare un’installazione Oracle senza portale. In produzione l’opzione è ignorata.
