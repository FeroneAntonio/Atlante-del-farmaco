# Atlante del farmaco · Copione sincronizzato con la presentazione

**Appello del 17 dicembre 2026 · Gruppo Neltharion**
Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello

Il copione segue le 14 slide di **Health - Presentazione**. La 13 chiude l’esposizione, la 14 è di riserva. I tempi sono obiettivi da provare a voce e includono clic, passaggi di parola e una breve demo. I numeri dei clic seguono l’animazione del PowerPoint. In Keynote usate anche il nome del blocco che deve comparire.

| Tempo indicativo | Relatore | Slide | Argomento |
|---|---|---|---|
| 0:00–3:55 | Alfonso | 1–3 | Traccia, E-R, DDL, chiavi e indice |
| 3:55–8:10 | Nello | 4–6 | Caricamento, regole, concorrenza, backup e benchmark |
| 8:10–11:25 | Gigi | 7–8 | Percorso regolatorio, Cabozantinib e ritiro |
| 11:25–15:05 | Andrea | 9–10 | Architettura web, dashboard e monitor Farmacie |
| 15:05–19:45 | Antonio | 11–13 | Assistente, accessi SQL, telefono e chiusura |
| Domande | Alfonso o Nello | 14 | Le 28 tabelle Oracle |

## Slide 1 · Atlante del farmaco

**Alfonso · 0:00–0:35**

- **A schermo.** Si avviano il video di copertina e la domanda. Resta sulla slide finché compare la frase completa.
- **Cosa indicare.** Data, struttura, farmaco e indicazione. Sono i quattro termini che tornano nello schema.

«Il progetto parte dalla domanda qui a schermo. Alla data che mi interessa, la mia struttura è autorizzata a prescrivere questo farmaco per questa indicazione? Per rispondere, L’Atlante del farmaco collega i documenti regolatori alle autorizzazioni e al percorso dal piano del paziente all’erogazione. Vi mostriamo prima come abbiamo progettato Oracle, poi cosa vede chi usa il sito.»

## Slide 2 · Che cosa chiedeva la traccia

**Alfonso · 0:35–2:10**

- **All’apertura.** Parti dai tre livelli sulla sinistra. Richiama le dashboard e i vincoli richiesti.
- **Clic 1.** Mostra i 17 CSV e indica la differenza tra le due fonti.
- **Clic 2 e 3.** Segui a destra principio, AIC e indicazione. Quando compare AUTORIZZAZIONE, indica atto, struttura e validità.

«Il modello concettuale rappresenta il dominio con entità e cardinalità. Il logico le traduce in tabelle, chiavi e dipendenze. Il fisico le realizza in Oracle con tipi, vincoli e indici. Oltre allo schema, la traccia chiede di caricare i dati, applicare regole con PL/SQL e presentare statistiche nelle dashboard. L’assistente è la parte facoltativa.

Partiamo da 17 CSV. Nove descrivono gli eventi regolatori e otto descrivono il percorso clinico con dati sintetici. Gli atti regionali in PDF restano la fonte amministrativa. Il principio attivo identifica la sostanza, l’AIC identifica una confezione e l’indicazione precisa l’impiego. In AUTORIZZAZIONE colleghiamo l’indicazione, la struttura e l’atto con un intervallo di validità. Il principio si risale dall’indicazione.»

## Slide 3 · Chiavi, vincoli e un indice

**Alfonso · 2:10–3:55**

- **All’apertura.** Segui PAZIENTE → PIANO e indica dove va la FK.
- **Clic 1 e 2.** Mostra l’associazione MEDICO_REGISTRO e poi la chiave composta di TESTO_ATTO.
- **Clic 3 e 4.** Indica la FK verso la struttura nel DDL e poi l’ordine delle colonne nell’indice. Passa a Nello dopo l’ultima colonna.

«Un paziente può avere più piani, quindi la chiave del paziente entra in PIANO come riferimento. Tra MEDICO e REGISTRO il rapporto è molti a molti, e usiamo la tabella MEDICO_REGISTRO. Per il testo degli atti serve una chiave composta: la pagina tre esiste in molti documenti, quindi ci vogliono insieme l’identificativo dell’atto e il numero di pagina.

Nel DDL di AUTORIZZAZIONE la chiave esterna garantisce che una struttura referenziata esista. La validità per un’indicazione si verifica usando anche la data. Nell’indice mettiamo prima struttura e indicazione, perché le cerchiamo per uguaglianza. Poi entrano gli estremi dell’intervallo. Nello mostra come abbiamo caricato i dati e fatto valere queste regole in Oracle.»

## Slide 4 · Dal CSV a Oracle

**Nello · 3:55–5:20**

- **All’apertura.** Segui CSV → Python → Oracle.
- **Clic 1–4.** Fai comparire i quattro numeri in sequenza e fermati su «8 orfani».
- **Clic 5.** Usa la fila in basso per mostrare in che ordine si costruisce lo schema.

«Python normalizza date e codici e collega le righe. In Oracle registriamo sia la riga originale sia l’anomalia, quando c’è. Nel CSV delle erogazioni c’erano 15.943 righe. Sei erano copie esatte. Restano 15.937 eventi distinti, tra cui otto senza una prescrizione certa. Il loro costo entra nella spesa totale e resta senza attribuzione per struttura o ASL.

Nella fascia in basso vedete l’ordine di ricostruzione. Il DDL crea le tabelle vuote. Python carica lo storico e registra le anomalie. Poi Oracle installa il package con le regole, i trigger che le applicano sulle nuove scritture e infine le viste per la consultazione.»

## Slide 5 · Le regole scattano in Oracle

**Nello · 5:20–6:35**

- **All’apertura.** Indica il rifiuto della prescrizione.
- **Clic 1.** Segui la linea temporale tra il 30 giugno e il 1° luglio.
- **Clic 2.** Aspetta che compaiano le due righe e il riquadro AFTER STATEMENT, poi indica il confronto 2 > 1.

«Oracle rifiuta la prescrizione se il piano è scaduto o se manca l’autorizzazione necessaria. Se un atto sostituisce completamente il precedente dal primo luglio, la vecchia validità si chiude al 30 giugno.

A destra c’è il caso delle quantità. Per una prescrizione da una confezione qualcuno prova a inserire due erogazioni in una sola istruzione. Il trigger composto raccoglie le prescrizioni interessate. Alla fine dell’istruzione controlla il totale. Due supera uno, quindi Oracle annulla tutte le righe di quell’istruzione.»

## Slide 6 · Concorrenza, backup, prestazioni

**Nello · 6:35–8:10**

- **All’apertura.** Segui le righe Sessione A e Sessione B fino al commit.
- **Clic 1.** Indica dove è stato fatto il ripristino e poi la voce «Il piano».
- **Clic 2.** Lascia apparire le due barre. Spiega prima i cinque valori, poi il 68%. Passa a Gigi.

«La sessione A prende una guardia prima di chiudere l’autorizzazione. La B, che deve prescrivere, aspetta il commit o riceve un timeout. Lo abbiamo provato con due sessioni.

Per il backup abbiamo avviato Data Pump a mano e ripristinato il dump in uno schema temporaneo dello stesso Oracle, su Neltharion. Abbiamo confrontato 54 tabelle e 132.941 righe. Una copia cifrata è sul Mac. Nel piano l’export parte ogni 24 ore e si trasferisce a una macchina locale o a un host con IP diverso. L’automazione e l’host di replica sono ancora da configurare.

A destra c’è il riepilogo Oracle. Prima c’erano cinque sottoquery. Ora un aggregato produce i due indicatori sui piani e uno produce i tre indicatori sulle erogazioni. Con gli stessi dati e filtri, i risultati coincidono. In laboratorio passiamo da circa 1.796 a 569 letture logiche e da 16,81 a 8,68 millisecondi di mediana. Gigi mostra un dato regolatorio che possiamo ricondurre al documento.»

## Slide 7 · Dagli atti ai centri prescrittori

**Gigi · 8:10–9:55**

- **All’apertura e clic 1.** Segui le due catene da sinistra a destra. Mostra dove la documentazione diventa autorizzazione.
- **Clic 2.** Indica il riquadro con la pagina 2 dell’atto e il numero 19.
- **Clic 3.** Mostra il 15 accanto al 19 e spiega origine e data di entrambi.

«L’EMA valuta il medicinale e la Commissione europea decide sull’autorizzazione. In Italia interviene AIFA con la determina e la pubblicazione in Gazzetta. L’atto regionale individua le sedi per l’indicazione. Sotto vedete il percorso del paziente, dal piano alle prescrizioni, alle erogazioni e alle visite.

Per Cabozantinib apriamo l’indicazione IND0019. Nell’atto PG/2024/0097721 la pagina 2 elenca 19 sedi. L’API restituisce 15 centri riconciliati al 30 settembre 2026. Per conteggiare un centro in quella query, il progetto deve poter collegare la sede alla struttura e all’indicazione e verificare la validità. Il PDF conserva l’elenco amministrativo da cui partire.»

## Slide 8 · Una data, due codici, tre luoghi

**Gigi · 9:55–11:25**

- **All’apertura e clic 1.** Mostra lo zero del 2024 e poi i 15 centri del 2026.
- **Clic 2.** Indica IND e AIC.
- **Clic 3–5.** Mostra in ordine il centro prescrittore, lo sportello di ritiro e la giacenza. Passa ad Andrea lasciando pronta la vista Percorsi.

«È la stessa indicazione con due date diverse. Al primo gennaio 2024 l’archivio documenta zero centri per IND0019. Al 30 settembre 2026 ne restituisce 15. Conta l’autorizzazione efficace nel giorno scelto, entro la copertura del dataset.

IND identifica l’indicazione, mentre AIC identifica la confezione. Il centro prescrittore può emettere il piano. Lo sportello documentato è il luogo in cui si può ritirare quella confezione secondo la fonte. La giacenza indica una disponibilità osservata in un preciso momento. Andrea mostra cosa succede sul sito quando cambiamo una data o cerchiamo una confezione.»

## Slide 9 · Dal browser a Oracle, e ritorno

**Andrea · 11:25–13:05**

- **All’apertura.** Percorri le sei caselle.
- **Clic 1 e 2.** Segui la freccia della richiesta GET verso Oracle, poi quella di ritorno con il JSON.
- **Clic 3–5.** Indica file e API, bind e fatti del data warehouse.

«Apro Percorsi e scelgo il 30 settembre 2026. Apache ha già consegnato la pagina e il JavaScript al browser. Quando cambio la data, il browser invia all’API il codice IND0019 e la data. Apache inoltra la richiesta a Uvicorn, che la consegna alla nostra applicazione Python, FastAPI. Il backend valida i parametri e python-oracledb li passa a Oracle come valori, separati dal testo SQL.

Oracle risponde e FastAPI restituisce il JSON. Il JavaScript aggiorna atti e centri sulla pagina. In Analisi seguiamo lo stesso flusso. Il data warehouse distingue il fatto piano dal fatto erogazione. Contiamo i pazienti distinti sul periodo, perché una persona può comparire in più mesi.»

## Slide 10 · Dashboard e monitor Farmacie

**Andrea · 13:05–15:05**

- **All’apertura e clic 1.** Indica i due pazienti e le erogazioni del primo. Mostra il denominatore che porta a 100 euro e il perimetro del Direttore.
- **Clic 2.** Segui AIC → sito farmacia → HF_GIACENZA → scheda del farmaco. Indica data e fonte di un riscontro.
- **Solo se pronto.** Su Farmacie mostra un suggerimento di confezione e uno di comune o CAP. Torna alla slide prima di passare ad Antonio. I sorgenti nella scheda demo sono di riserva.

«Qui due pazienti hanno un piano attivo. Solo il primo ha ricevuto erogazioni, da 30 e 70 euro. Per la spesa media per paziente con erogazioni il denominatore è uno, quindi la media è 100 euro. Il Direttore vede le analisi della struttura a cui è associato.

In Farmacie seleziono un AIC. Il monitor cerca riscontri sui siti delle farmacie collegate e verifica sia la confezione sia l’indirizzo. Oracle conserva l’esito in HF_GIACENZA per coppia AIC e fonte, con ora e scadenza. Il worker riprende le ricerche in coda e ricontrolla le rilevazioni scadute mentre il ricontrollo è abilitato. Il link CercaFarmaco apre una ricerca esterna sullo stesso AIC. Ora Antonio mostra un altro modo di interrogare i dati.»

## Slide 11 · Una domanda in italiano, una SELECT

**Antonio · 15:05–17:30**

- **All’apertura.** Mostra la domanda, la data passata alla vista e il risultato di sei atti. Se il sito è pronto, incolla la domanda e apri «Dati, interrogazione e fonti».
- **Clic 1 e 2.** Indica il fallback Qwen e il suggerimento di correzione della dettatura.
- **Clic 3 e 4.** Mostra prima il profilo base, poi il Direttore. Se fai la prova live, usa due sessioni già autenticate e la stessa SELECT riportata nella scheda demo.

«Chiedo quanti atti regionali sono stati emanati il giorno 12 settembre 2024. Le regole riconoscono la domanda e passano la data alla vista V_ATTI_REGIONALI_GIORNO. Oracle restituisce sei atti. Nella risposta posso aprire la query e il risultato. Il modello non interviene in questo caso.

Per una domanda non riconosciuta, Qwen3 4B con Ollama può proporre un’azione con campi strutturati. Il backend la valida e sceglie una query già scritta. Whisper trascrive la dettatura. Se un nome è ambiguo, Atlante del farmaco può suggerire ivosidenib e aspettare la conferma.

In basso c’è una SELECT scritta dall’utente. Il profilo base viene bloccato. Andrea può vedere l’anteprima con il suo profilo Direttore verificato. Dopo la conferma la query viene eseguita in sola lettura e l’esito appare in tabella.»

## Slide 12 · Atlante del farmaco al telefono

**Antonio · 17:30–19:20**

- **All’apertura.** Segui la catena dal numero dell’Atlante del farmaco fino alla voce Luca.
- **Clic 1.** Leggi la domanda. Se chiamate dal vivo, aspetta il saluto e dilla una volta.
- **Clic 2 e 3.** Mostra data ISO e zero centri, quindi indica che cosa misurano i due tempi. Se la chiamata non parte, usa questi stessi riquadri.

«Twilio trascrive la domanda e la invia all’Atlante del farmaco con un webhook firmato. Le regole ricavano i parametri e interroghiamo le fonti pubbliche del sito. La voce Luca di ElevenLabs legge il risultato.

Quali centri erano autorizzati per ivosidenib il primo gennaio duemila ventiquattro?

Nel collaudo la trascrizione aveva capito la data. Abbiamo corretto il parser per riconoscere ordinale e formulazione al passato. Oracle ha restituito zero centri documentati per il primo gennaio 2024. I 235 millisecondi riguardano il webhook e i 356 lo scaricamento dell’audio nella prova HTTPS. Il tempo udito comprende anche fine frase, trascrizione e riproduzione. Atlante del farmaco non conserva audio, trascrizione o numero del chiamante. Il portale protegge l’accesso ai fascicoli con login e permessi.»

## Slide 13 · Una base di dati ricostruibile

**Antonio · 19:20–19:45**

- **All’apertura.** Indica domanda, documento, controllo e tre canali.
- **Clic 1.** Fai comparire SQL, codice e relazione. Chiudi qui e tieni pronta la slide 14.

«Siamo partiti da una domanda su una struttura e una data. Possiamo risalire al documento, verificare la regola che Oracle applica quando si scrive e mostrare il dato in dashboard, chat o al telefono. Con gli script SQL, il codice delle dashboard e la relazione si può ricostruire il progetto. Grazie.»

## Slide 14 · Appendice sulle 28 tabelle Oracle

**Alfonso o Nello · solo su domanda**

- **A schermo.** Usa la tabella a sette gruppi. Parti da Regione o Clinica in base alla domanda.
- **Fonti.** Il DDL del nucleo è in [01_ddl.sql](../../sql/01_ddl.sql). Per una colonna o una FK precisa, apri lo [schema relazionale](https://health.rowtech.it/schema-er).

«Le 28 tabelle realizzano il nucleo Oracle. Seguiamo la domanda partendo da AUTORIZZAZIONE o PIANO, poi risaliamo alle chiavi necessarie. Le quattro tabelle tecniche consentono anche di tracciare il caricamento, registrare le anomalie e coordinare le scritture.»

## Scheda demo


- **Atti regionali.** «Quanti atti regionali sono stati emanati il giorno 12 settembre 2024?» In produzione sono stati verificati sei atti. Aprire Dati, interrogazione e fonti e indicare V_ATTI_REGIONALI_GIORNO.
- **SELECT.** Provare con il profilo base e con quello Direttore già verificato. Mai proiettare password, schermate di accesso o codici MFA. La query è la stessa per entrambi.

```sql
SELECT giorno, totale_atti
FROM v_atti_regionali_giorno
WHERE giorno = '2024-09-12'
```

- **Chiamata.** «Quali centri erano autorizzati per ivosidenib il primo gennaio duemila ventiquattro?» Tenere pronti il filtro 2024-01-01 e il risultato di zero centri documentati.
- **Se la rete tarda.** Mostrare l’E-R, il PDF dell’atto, la schermata del filtro, una copia dell’anteprima SQL e la scheda della chiamata.

- **Sorgenti del monitor Farmacie.** [Worker](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/health/pharmacy_worker.py#L43) · [Accesso Oracle](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/health/pharmacy_store.py#L71) · [HF_GIACENZA e package](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/sql/extra/11_pharmacies.sql#L40) · [API e link CercaFarmaco](https://github.com/FeroneAntonio/Atlante-del-farmaco/blob/main/health/pharmacies.py#L155).

## Versione breve · circa 9 minuti

- **0:00–1:45 · Alfonso.** Apri con la domanda della traccia. Mostra la cardinalità paziente–piano e la chiave composta di TESTO_ATTO. Chiudi su AUTORIZZAZIONE e sulle date.
- **1:45–3:35 · Nello.** Spiega le sei copie esatte e le otto orfane. Mostra il trigger che controlla il totale dopo l’istruzione e il riepilogo da cinque sottoquery a due aggregati.
- **3:35–5:10 · Luigi.** Mostra IND0019. Spiega 19 sedi nell’atto e 15 centri riconciliati al 30/09/2026. Chiudi con prescrizione, ritiro e giacenza.
- **5:10–6:55 · Andriy.** Segui una richiesta da Apache a Oracle. Applica un filtro alla dashboard e spiega il denominatore della spesa media.
- **6:55–9:00 · Antonio.** Mostra i sei atti dalla vista Oracle, spiega il fallback del modello in una frase e chiudi con il caso ivosidenib raccontato a voce.

## Giro completo da saper raccontare tutti · circa un minuto

«L’Atlante del farmaco nasce dalla traccia sui farmaci innovativi. Oracle collega gli atti europei, AIFA e regionali alle autorizzazioni valide per struttura, indicazione e data, e da lì ai piani, alle prescrizioni e alle erogazioni. Abbiamo progettato l’E-R, lo schema relazionale e il DDL, poi abbiamo integrato i 17 CSV in Python conservando provenienza e anomalie. Il package e i trigger applicano le regole, per esempio rifiutano una prescrizione con piano scaduto. Una guardia serializza le scritture critiche. Le query alimentano le dashboard di spesa, attività, conformità e recepimento. Abbiamo confrontato i risultati prima e dopo la revisione SQL e verificato il ripristino di una copia Oracle. La replica periodica è una strategia documentata. Con l’assistente e la voce abbiamo aggiunto altre modalità di accesso ai dati. Il catalogo specialistico distingue prescrizione, ritiro e giacenza. Al telefono il server traduce la frase in una ricerca sulle stesse fonti pubbliche, come nel caso di una data pronunciata per ivosidenib.»

## Domande da fare a turno prima dell’orale

| Domanda | Risposta che tutti devono saper sviluppare |
|---|---|
| Come arriva a Oracle una richiesta del browser? | Apache serve la pagina e inoltra la chiamata API a Uvicorn. FastAPI valida i filtri, python-oracledb invia la query a Oracle e il browser usa il JSON di risposta. SSH serve alla manutenzione remota e al tunnel per collegare DBeaver a Oracle. |
| Che differenza c’è tra modello concettuale, logico e fisico? | Il primo esprime le regole del dominio con entità e cardinalità. Il secondo sceglie tabelle, dipendenze e chiavi. Il terzo le realizza in Oracle con tipi, DDL, indici, vincoli e codice procedurale. Mostrare AUTORIZZAZIONE a tutti e tre i livelli. |
| Perché PIANO non ripete il principio? | L’indicazione determina il principio. Una join lo ricava. Ripeterlo introdurrebbe un’altra copia da mantenere coerente. |
| Che differenza c’è tra CHECK, FK e trigger? | CHECK verifica una condizione sulla riga. Una FK verifica il riferimento. Il trigger può controllare date, altre tabelle e insiemi di righe, per esempio la quantità erogata rispetto al prescritto. |
| Perché controllate le quantità dopo l’istruzione? | La singola istruzione può aggiungere più righe. Alla fine si vede il totale e Oracle può rifiutare l’intera istruzione. Si evita anche di leggere la tabella mutante nel trigger per riga. |
| Che rischio risolve la guardia? | Una chiusura di autorizzazione e una prescrizione potrebbero procedere su condizioni incompatibili. Il lock resta fino al commit o al rollback. La semplicità del lock globale ha un costo sulle scritture indipendenti. Le letture Oracle usano la consistenza a livello di istruzione sotto READ COMMITTED. |
| Come trattate lo storico anomalo? | La riga fonte rimane tracciabile. I fatti con costo documentato restano misurabili. Un’erogazione senza contesto non riceve un’ASL inventata. Le nuove scritture sono soggette ai trigger operativi. |
| Perché il top cinque si raggruppa prima per principio? | Un principio può apparire in più aree. Prima sommo per principio, poi ordino, seleziono cinque e divido la loro spesa per il totale del perimetro. |
| Perché un indice non compare sempre nel piano? | Oracle sceglie in base alla selettività, alle statistiche e al costo stimato. Per leggere gran parte delle righe, una scansione completa può costare meno degli accessi via indice. |
| Come leggete un piano di esecuzione? | Seguite rientri, accessi e predicati. E-Rows sono le righe stimate, A-Rows quelle osservate. Le letture logiche misurano accessi ai blocchi, anche in memoria. Il tempo client è una misura distinta. |
| Ogni quanto parte Data Pump e dove va la copia? | La prova Oracle Data Pump è partita a mano su Neltharion, con ripristino in uno schema temporaneo dello stesso Oracle. Il piano prevede un export ogni 24 ore. A ogni ciclo il dump cifrato può essere copiato su un server con IP diverso o su una macchina locale dedicata. Per mantenere una replica serve anche importare il dump in un secondo Oracle. |
| Come controllate se il servizio funziona? | Liveness indica che il processo risponde. Readiness verifica la dipendenza da Oracle e il perimetro applicativo previsto. Per una funzione serve anche una prova con una richiesta e un risultato atteso. |
| Come avete usato Codex? | Per assistere sviluppo, comandi, rilascio e verifiche. Esempio: `manage.py init` crea lo schema con il DDL, `manage.py install` carica e installa gli oggetti, `manage.py verify` controlla compilazione e conteggi. Codex è uno strumento di sviluppo. Durante l’uso del sito intervengono le regole e i modelli configurati nell’assistente. |
| Che cosa avete “addestrato”? | Qwen3 e Whisper sono preaddestrati. I CSV sono importati in Oracle. Abbiamo scritto prompt, schemi di uscita, regole e controlli. La sintesi usa un riferimento autorizzato nel profilo vocale e inferenza. |
| Che cosa significa deterministico? | La stessa domanda riconosciuta porta alla stessa azione e agli stessi parametri a parità di contesto. Oracle interroga i dati alle condizioni richieste. Se cambiano dati o data, può cambiare il risultato. |
| Il modello può mandare SQL arbitrario a Oracle? | Nell’assistente ordinario sceglie intenti e parametri. L’analista propone una SELECT su un perimetro ristretto, che viene validata, mostrata, confermata ed eseguita in sola lettura. |
| Perché 19 sedi e 15 centri? | 19 sedi nell’atto, 15 centri riconciliati nell’API nella verifica al 30/09/2026. Si mostra la provenienza di ciascun numero e si spiega che alcuni riferimenti sono mancanti o aggregati nel dataset. |
| L’indicazione di uno sportello garantisce che il farmaco ci sia oggi? | Indica un percorso di ritiro documentato per la confezione, eventualmente con condizioni. La giacenza del giorno richiede un riscontro distinto. |
| Dove avete salvato il catalogo e i collegamenti agli sportelli? | Il catalogo pubblico AIFA ha un proprio caricamento Oracle. Gli abbinamenti AIC–sportello campani sono in un dataset JSON versionato, letto da Python. Le autorizzazioni regionali del percorso del corso si interrogano invece nello schema relazionale. |
| Come distinguete conformità e accesso al registro? | Si verifica se il percorso rispetta date e ruoli previsti. L’abilitazione a un registro AIFA e l’autorizzazione regionale provengono da fonti diverse. L’intersezione ha senso solo con data, sede e indicazione confrontabili. |
| Perché la seconda domanda telefonica falliva? | Twilio aveva trascritto correttamente la data. Il backend non riconosceva ordinale e domanda al passato. Dopo la normalizzazione a 2024-01-01, la callback usa la query Oracle per quella data. |
| Perché preparare l’audio se il database è interrogato al momento? | SQL e letture del catalogo producono il testo corrente. La cache lavora sul testo da pronunciare. Se il risultato cambia, cambia anche la chiave della clip. |
| Cosa può dire il telefono e chi tratta la voce? | Il canale offre le ricerche pubbliche del sito in forma breve. Twilio riceve il parlato e trascrive. L’Atlante del farmaco elabora la domanda senza persistere audio, trascrizione o numero, ElevenLabs riceve il testo pubblico da leggere. |
| Che cosa misurano i 235 e i 356 millisecondi? | Webhook e download audio in una prova firmata dopo la correzione. Il tempo percepito comprende anche fine frase, trascrizione e riproduzione. |
| Come funziona il suggerimento per un nome mal trascritto? | La correzione è proposta se trova supporto nel catalogo. L’utente la conferma. Un principio valido con zero centri alla data richiesta resta un esito della ricerca. |

## Materiali da aprire prima di iniziare

- [Traccia originale](../traccia-originale.pdf)
- [Schema E-R](https://health.rowtech.it/schema-er)
- [Caso Cabozantinib](https://health.rowtech.it/percorsi?indicazione=IND0019)
- [Dashboard Analisi](https://health.rowtech.it/analisi)
- [Relazione tecnica](../../relazione.pdf)
- [Verifica Oracle](../verifica-sql/README.md)
