# Health · Copione a cinque voci

**Durata prevista:** circa 20 minuti con le demo. Le fasce sono indicative. Ogni relatore mantiene un blocco consecutivo.

**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

| Tempo | Relatore | Argomento | Slide |
|---|---|---|---|
| 0:00–4:00 | Alfonso De Falco | Traccia, modello E-R e DDL | 1–3 |
| 4:00–8:00 | Nello Ferraiuolo | Caricamento, regole e prestazioni Oracle | 4–6 |
| 8:00–11:30 | Luigi Panariello | Percorso del farmaco e caso Cabozantinib | 7–8 |
| 11:30–15:30 | Andriy Hnylianskyy | Sito, API e dashboard | 9–10 |
| 15:30–20:00 | Antonio Ferone | Assistente, query diretta e chiamata | 11–12 |

## Alfonso De Falco · 0:00–4:00 · Traccia, modello E-R e DDL

### Slide 1–2

*Apri la traccia a pagina 3. Passa alla panoramica E-R e indica la relazione tra struttura, indicazione e atto.*

«Il progetto parte da una domanda di un farmacista: alla data che mi interessa, la mia struttura è autorizzata a prescrivere questo farmaco per questa indicazione? Per rispondere bisogna collegare documenti europei, nazionali e regionali. Poi bisogna capire che cosa quell’autorizzazione comporta per piani, prescrizioni ed erogazioni.

La traccia chiedeva di progettare una base dati Oracle a tre livelli, concettuale, logico e fisico, di caricarla a partire dai dati forniti e di implementare operazioni e controlli con procedure, trigger, viste e query. Chiedeva anche dashboard statistiche, indici, una scelta motivata per la concorrenza e strategie di backup, recupero e replica. L’interrogazione in linguaggio naturale era facoltativa.

Il dataset era composto da 17 CSV. Nove descrivono il percorso regolatorio e provengono da fonti pubbliche. Otto descrivono il percorso clinico e sono sintetici. I PDF regionali conservano la fonte amministrativa. Il nostro punto di partenza è stato capire che cosa rappresenta ogni riga e quali regole devono valere anche quando all’applicazione web si affianca un altro client.

Il punto di incontro è l’indicazione. Il principio attivo identifica la sostanza, l’indicazione rappresenta l’impiego e l’AIC identifica una confezione. Perciò chiedere se una sede può prescrivere un principio senza precisare l’indicazione può includere impieghi diversi. In AUTORIZZAZIONE registriamo atto, struttura, indicazione e validità. Il principio si ricava dall’indicazione.»

### Slide 3

*Apri lo schema relazionale. Mostra AUTORIZZAZIONE, PIANO e TESTO_ATTO dal DDL.*

«Passando al relazionale, un paziente può avere più piani. In PIANO memorizziamo la chiave esterna del paziente. Per le abilitazioni dei medici ai registri abbiamo una tabella di associazione, perché un medico può essere abilitato a più registri e un registro può riguardare più medici. Per il testo degli atti la chiave è la coppia atto e pagina. La pagina tre, da sola, può appartenere a documenti diversi.

Il DDL è la definizione fisica che consegniamo a Oracle. La chiave primaria identifica la riga, la chiave esterna impone l’esistenza dell’oggetto collegato e NOT NULL rende obbligatorio il valore. In TESTO_ATTO la chiave composta è ATTO_ID più PAGINA. In PIANO la chiave esterna rende verificabile il collegamento al paziente. Una chiave esterna garantisce che una struttura esista. Per decidere se quella struttura è autorizzata per un piano, bisogna anche controllare l’indicazione e le date di validità.

L’indice IX_AUT_RICERCA mette prima il codice struttura e quello dell’indicazione, che confrontiamo per uguaglianza. Dopo questi campi arriva la data di inizio, che usiamo come intervallo. La regola considera anche la fine dell’autorizzazione, che può essere assente. Ora Nello mostra come abbiamo importato i dati e come Oracle controlla queste regole in pratica.»


## Nello Ferraiuolo · 4:00–8:00 · Caricamento, regole e prestazioni Oracle

### Slide 4–5

*Mostra il percorso CSV → tabella integrata → registrazione anomalie, poi il controllo su una prescrizione.*

«I file della traccia erano già una prima rappresentazione del dominio, con ripetizioni, campi a più valori e anomalie. Con Python abbiamo normalizzato date e codici, separato gli elenchi e integrato i riferimenti. Una pubblicazione in Gazzetta può riguardare più determine, quindi i suoi estremi vengono conservati una volta. La riga fonte e l’anomalia rimangono consultabili: possiamo spiegare da dove arriva un dato e che cosa è successo durante l’import.

Prendiamo il CSV delle erogazioni. Dentro c’erano 15.943 righe. Sei erano copie esatte, quindi in Oracle abbiamo caricato 15.937 eventi distinti. Fra questi ce ne sono otto che chiamiamo orfani. Sappiamo quanto sono costati, ma non abbiamo una prescrizione certa a cui agganciarli. Li contiamo nella spesa totale. Quando dividiamo la spesa per struttura o ASL, quegli otto costi restano senza attribuzione.

Partiamo da uno schema Oracle vuoto. Lo script Python fa eseguire a Oracle il DDL, che crea le tabelle, poi importa i dati storici dai CSV e registra le anomalie. A quel punto installa il package PL/SQL, che contiene le regole, e i trigger, che le fanno scattare quando si inseriscono o si modificano i dati. Così possiamo conservare le anomalie dello storico e controllare le nuove registrazioni. Infine lo script crea le viste da cui leggono le dashboard.

Per esempio, una prescrizione viene respinta se il piano è scaduto o se manca l’autorizzazione richiesta. Quando un nuovo atto sostituisce integralmente un precedente con effetto dal primo luglio, la validità precedente termina il 30 giugno. Un richiamo conserva il riferimento. Per le quantità, immaginiamo una prescrizione da una confezione e un unico inserimento che propone due erogazioni da una confezione. Il trigger composto raccoglie le prescrizioni interessate e controlla il totale dopo l’istruzione. Se il totale supera il prescritto, Oracle annulla tutte le righe dell’istruzione.»

### Slide 6

*Mostra il prima e il dopo del riepilogo Oracle, poi il risultato del collaudo.*

«Per la concorrenza, immaginiamo che una sessione stia chiudendo un’autorizzazione mentre un’altra emette una prescrizione. Le scritture coinvolte acquisiscono una riga di guardia. La seconda sessione aspetta o riceve un timeout. Il blocco si libera al commit o al rollback. Abbiamo verificato questa situazione con due sessioni. Il compromesso è che la stessa guardia serializza anche scritture indipendenti.

Nella prova abbiamo avviato manualmente Oracle Data Pump. Abbiamo importato il dump in uno schema temporaneo dello stesso Oracle, su Neltharion, e confrontato 54 tabelle e 132.941 righe. Una copia cifrata è stata trasferita sul Mac. Nel piano, l’export parte ogni 24 ore. Dopo ogni ciclo si può trasferire il dump cifrato su un server di backup con un indirizzo IP diverso oppure su una macchina locale dedicata, verificando l’impronta del file. Se il secondo server ospiterà anche un’istanza Oracle, potrà importare il dump e mantenere una copia differita. L’host di replica e la pianificazione automatica sono ancora da configurare.

Prima, per i cinque numeri del riepilogo, la query aveva cinque sottoquery. Due leggevano gli stessi piani, una per contarli e una per contare i pazienti distinti. Tre calcolavano spesa, numero di erogazioni e orfane. Dopo, abbiamo messo insieme i conti che condividono gli stessi filtri. Un aggregato dà i due numeri sui piani. L’altro dà i tre numeri sulle erogazioni. Oracle affianca le due righe e restituisce ancora tutti e cinque i valori. A parità di dati e filtri, abbiamo verificato che coincidessero. Nel riepilogo generale le letture logiche passano da circa 1.796 a 569, il 68 per cento in meno. La mediana nel nostro laboratorio passa da 16,81 a 8,68 millisecondi.

Le letture logiche contano gli accessi ai blocchi, anche quando sono in memoria. Gigi ora mostra da quali atti arrivano i dati di un caso reale.»


## Luigi Panariello · 8:00–11:30 · Percorso del farmaco e caso Cabozantinib

### Slide 7

*Apri Percorsi sul caso IND0019. Metti a schermo le tappe del percorso e il riferimento all’atto regionale.*

«Nel modello concettuale si vedono due percorsi. Nel primo, l’EMA valuta il medicinale e la Commissione europea decide sull’autorizzazione. L’AIFA interviene sulla rimborsabilità in Italia con una determina pubblicata in Gazzetta Ufficiale. Un atto regionale recepisce la decisione e individua le sedi autorizzate. Nel secondo percorso, un medico emette un piano per un paziente. Dal piano derivano prescrizioni ed erogazioni. Le visite seguono l’andamento della terapia.

Nel caso Cabozantinib parto dall’indicazione IND0019 e scelgo il 30 settembre 2026. Seguo determina, atto regionale e centri. Nella verifica del progetto l’atto elencava 19 sedi. L’API restituiva 15 centri riconciliati per quella data. I numeri hanno due origini: uno conta le sedi nell’atto e l’altro quelle collegate ai dati applicativi. Se cambiamo la data cambia la domanda, perché ci interessano le autorizzazioni efficaci in quel giorno.

Apro il PDF dell’atto PG/2024/0097721. L’elenco nel documento è il riferimento amministrativo. Per entrare nella query dei centri alla data scelta ciascun record deve avere un collegamento verificabile alla struttura e all’indicazione. Ecco perché sullo stesso schermo posso spiegare sia i 19 nominativi del documento sia i 15 centri riconciliati del 30 settembre 2026.»

### Slide 8

*Cambia la data se il sito è pronto. Passa alla ricerca Farmacie con un esempio di confezione e sportello.*

«Se torno al primo gennaio 2024, per il caso IND0019 l’archivio restituisce zero centri documentati. È un confronto sulla validità nel tempo e sulla copertura del dataset. Un codice IND individua l’indicazione nella catena regolatoria. Per collegare il ritiro alla confezione serve invece il suo codice AIC.

Un centro prescrittore emette il piano. Uno sportello dell’ASL o una farmacia ospedaliera può effettuare il ritiro della confezione se la fonte indica quel servizio. La giacenza riguarda la disponibilità osservata in un momento preciso. Quando mostro una scheda faccio vedere quale di queste informazioni è presente e da quale fonte arriva.

Abbiamo seguito il dato dal documento alla scheda del medicinale. Andrea mostra cosa succede nel sito quando l’utente sceglie una data e come gli stessi dati alimentano la dashboard.»


## Andriy Hnylianskyy · 11:30–15:30 · Sito, API e dashboard

### Slide 9

*Mostra Percorsi e la sequenza browser → Apache → Uvicorn → FastAPI → Oracle.*

«Quando apro Percorsi, Apache mi consegna la pagina e il JavaScript. Se scelgo Cabozantinib e il 30 settembre, il browser manda all’API il codice IND0019 e la data. Apache inoltra la richiesta a Uvicorn, che la passa alla nostra applicazione Python, FastAPI. FastAPI valida i parametri e usa python-oracledb per interrogare Oracle. Oracle restituisce gli atti e le autorizzazioni validi per la ricerca. La risposta torna in JSON al browser, che aggiorna la schermata. Nelle dashboard i filtri seguono lo stesso flusso. Il data warehouse distingue fatti di piano e di erogazione. I pazienti distinti si contano sul periodo, perché la stessa persona può comparire in più mesi.

Il browser riceve due tipi di risorse. Apache consegna i file della pagina e inoltra le richieste che cominciano con /api/ all’applicazione. Per questo la modifica della data scatena una richiesta al backend. Con i parametri separati dalla query, Oracle riceve i filtri come valori. Il sito ripete lo stesso flusso quando si passa dalla vista generale di Analisi al perimetro di una singola struttura.»

### Slide 10

*Apri Analisi con una sessione già verificata. Mostra un filtro, poi apri Farmacie e indica la fonte e l’ora di una rilevazione, se disponibile.*

«La dashboard confronta ASL e strutture per pazienti, spesa e conformità. Se due pazienti hanno un piano attivo e uno solo ha ricevuto due erogazioni da 30 e 70 euro, la spesa media per paziente con erogazioni è 100 euro. Per leggere il risultato mostro il filtro e dico quale popolazione entra nel calcolo. Con il profilo Direttore verificato vedo il perimetro della mia struttura, il Cardarelli nella nostra demo.

Passo a Farmacie. Quando seleziono una confezione, Health usa il suo codice AIC per cercare riscontri nei siti delle farmacie collegate. Il monitor controlla che la pagina si riferisca alla confezione e all’indirizzo della sede. Poi registra l’esito in Oracle, nella tabella HF_GIACENZA. Ogni rilevazione è associata alla confezione e alla fonte, con l’ora della verifica e la scadenza del dato. Il worker riprende le ricerche in coda e ricontrolla le rilevazioni scadute mentre sono abilitati i ricontrolli.

Qui posso mostrare un riscontro con la sua fonte, oppure spiegare che nell’archivio di Health manca una disponibilità recente. Il link CercaFarmaco apre una ricerca esterna con lo stesso AIC, per consultare quel portale direttamente. Il monitor di Health prende gli esiti dai siti delle farmacie collegate. Antonio ora mostra come l’assistente consulta i dati per rispondere in italiano.»

**File da aprire su GitHub**

- [pharmacy_worker.py · coda e ricontrolli](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/pharmacy_worker.py#L43)
- [pharmacy_store.py · lettura e registrazione in Oracle](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/pharmacy_store.py#L71)
- [11_pharmacies.sql · HF_GIACENZA e package HF_MONITOR](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/sql/extra/11_pharmacies.sql#L40)
- [pharmacies.py · API e link CercaFarmaco](https://github.com/FeroneAntonio/Health-progetto-di-basi-di-dati/blob/main/health/pharmacies.py#L155)


## Antonio Ferone · 15:30–20:00 · Assistente, query diretta e chiamata

### Slide 11

*Mostra prima i sei atti. Poi usa due sessioni già aperte per mostrare il blocco del profilo base e l’anteprima del Direttore.*

«Con le query e la dashboard abbiamo completato il percorso obbligatorio. Come parte facoltativa abbiamo aggiunto l’interrogazione in italiano. Nell’assistente chiedo quanti atti regionali sono stati emanati il giorno 12 settembre 2024. Le regole riconoscono la domanda e passano la data alla query. La vista Oracle restituisce sei atti. Apro Dati, interrogazione e fonti per mostrare la query e il risultato. Il modello non viene chiamato. Per una domanda libera, Qwen3 4B, eseguito con Ollama, restituisce un’azione con campi strutturati. Il backend li valida e seleziona SQL già scritto. Il modello è preaddestrato. Abbiamo scritto l’integrazione, i prompt e i controlli. I CSV alimentano Oracle.

La dettatura web usa Whisper. Se una trascrizione come bossini dei nib non trova riscontro, l’assistente può chiedere “Forse intendevi ivosidenib?”. Mantiene la data nella domanda suggerita e aspetta la conferma prima di cambiare il farmaco. Il testo arriva appena la query risponde. Il browser può farlo leggere da una voce locale quando disponibile. La lettura autorizzata del server usa Qwen TTS in un worker separato.

Per provare una SELECT, uso la stessa query in due sessioni. Con il profilo base l’esecuzione è bloccata. Con Andrea come Direttore verificato compare l’anteprima, con le parole chiave evidenziate. Dopo la conferma il backend esegue in sola lettura e mostra la tabella. In questa modalità la SELECT arriva dall’utente. Quando invece si usa Text-to-SQL, il modello propone la SELECT e passiamo per la stessa validazione e conferma.»

### Slide 12

*Avvia la chiamata dopo il saluto. Se la linea tarda, usa la scheda con domanda, data ISO e risposta.*

«Quando chiamo Health posso consultare le informazioni pubbliche del sito. Uso lo stesso archivio Oracle delle autorizzazioni e le stesse fonti pubbliche per confezioni, farmacie, sportelli, strutture, atti e studi. Dopo il saluto parlo direttamente. Il server riceve da Twilio la trascrizione attraverso un webhook firmato e seleziona la ricerca. Per le domande che le regole non riconoscono esiste un fallback locale.

Quali centri erano autorizzati per ivosidenib il primo gennaio duemila ventiquattro?

Nella prova reale la trascrizione aveva capito la data. Il problema era nel nostro parser, che non riconosceva l’ordinale e la frase al passato. Dopo la correzione normalizziamo la data a 2024-01-01. Il risultato atteso è “Per ivosidenib non risultano centri autorizzati nei dati di Health al 1 gennaio 2024”. I 235 millisecondi della callback e i 356 dello scaricamento sono misure di un collaudo HTTPS successivo. Il tempo che percepiamo comprende anche trascrizione, fine frase, rete e riproduzione.

Per il parlato usiamo Luca di ElevenLabs. Il saluto, la domanda di seguito e alcune risposte sono già pronti. Il server calcola comunque il risultato prima di riusare l’audio corrispondente. Dopo la risposta possiamo fare un’altra domanda, fino a tre turni totali. Health offre in chiamata la consultazione pubblica e lascia i fascicoli al portale con login e permessi. Twilio tratta il parlato per trascriverlo e Health non conserva audio, trascrizioni o il numero del chiamante. Il sintetizzatore riceve il testo pubblico da pronunciare.

Il risultato del progetto è una base di dati ricostruibile. Possiamo partire da una domanda su una struttura e una data, risalire al documento, spiegare il controllo che vale quando si scrive e mostrare la stessa informazione in dashboard, chat o al telefono. Nella consegna ci sono gli script SQL, il codice delle dashboard e la relazione con i piani e le verifiche.»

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

## Versione breve · circa 9 minuti

- **0:00–1:45 · Alfonso.** Apri con la domanda della traccia. Mostra la cardinalità paziente–piano e la chiave composta di TESTO_ATTO. Chiudi su AUTORIZZAZIONE e sulle date.
- **1:45–3:35 · Nello.** Spiega le sei copie esatte e le otto orfane. Mostra il trigger che controlla il totale dopo l’istruzione e il riepilogo da cinque sottoquery a due aggregati.
- **3:35–5:10 · Luigi.** Mostra IND0019. Spiega 19 sedi nell’atto e 15 centri riconciliati al 30/09/2026. Chiudi con prescrizione, ritiro e giacenza.
- **5:10–6:55 · Andriy.** Segui una richiesta da Apache a Oracle. Applica un filtro alla dashboard e spiega il denominatore della spesa media.
- **6:55–9:00 · Antonio.** Mostra i sei atti dalla vista Oracle, spiega il fallback del modello in una frase e chiudi con il caso ivosidenib raccontato a voce.

## Giro completo da saper raccontare tutti · circa un minuto

«Health nasce dalla traccia sui farmaci innovativi. Oracle collega gli atti europei, AIFA e regionali alle autorizzazioni valide per struttura, indicazione e data, e da lì ai piani, alle prescrizioni e alle erogazioni. Abbiamo progettato l’E-R, lo schema relazionale e il DDL, poi abbiamo integrato i 17 CSV in Python conservando provenienza e anomalie. Il package e i trigger applicano le regole, per esempio rifiutano una prescrizione con piano scaduto. Una guardia serializza le scritture critiche. Le query alimentano le dashboard di spesa, attività, conformità e recepimento. Abbiamo confrontato i risultati prima e dopo la revisione SQL e verificato il ripristino di una copia Oracle. La replica periodica è una strategia documentata. Con l’assistente e la voce abbiamo aggiunto altre modalità di accesso ai dati. Il catalogo specialistico distingue prescrizione, ritiro e giacenza. Al telefono il server traduce la frase in una ricerca sulle stesse fonti pubbliche, come nel caso di una data pronunciata per ivosidenib.»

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
| Cosa può dire il telefono e chi tratta la voce? | Il canale offre le ricerche pubbliche del sito in forma breve. Twilio riceve il parlato e trascrive. Health elabora la domanda senza persistere audio, trascrizione o numero, ElevenLabs riceve il testo pubblico da leggere. |
| Che cosa misurano i 235 e i 356 millisecondi? | Webhook e download audio in una prova firmata dopo la correzione. Il tempo percepito comprende anche fine frase, trascrizione e riproduzione. |
| Come funziona il suggerimento per un nome mal trascritto? | La correzione è proposta se trova supporto nel catalogo. L’utente la conferma. Un principio valido con zero centri alla data richiesta resta un esito della ricerca. |

## Materiali da aprire prima di iniziare

- [Traccia originale](../traccia-originale.pdf)
- [Schema E-R](https://health.rowtech.it/schema-er)
- [Caso Cabozantinib](https://health.rowtech.it/percorsi?indicazione=IND0019)
- [Dashboard Analisi](https://health.rowtech.it/analisi)
- [Relazione tecnica](../../relazione.pdf)
- [Verifica Oracle](../verifica-sql/README.md)
