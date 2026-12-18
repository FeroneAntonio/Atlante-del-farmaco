# Atlante del farmaco · Copione per l’orale a tre voci

**Durata di prova** · circa 14 minuti, con un solo scambio dimostrativo al telefono. Le voci A, B e C indicano i turni. Tutti studiano il copione intero e la mappa in fondo.

**Realizzato da** Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello.

## 1. Che cosa ci chiedeva la traccia · Voce A · 0:00–1:25

*[Slide 1–2. Mostrare la traccia originale, pagina 3.]*

«Il progetto parte da una domanda di un farmacista: alla data che mi interessa, la mia struttura è autorizzata a prescrivere questo farmaco per questa indicazione? Per rispondere bisogna collegare documenti europei, nazionali e regionali. Poi bisogna capire che cosa quell’autorizzazione comporta per piani, prescrizioni ed erogazioni.

La traccia chiedeva di progettare una base dati Oracle a tre livelli, concettuale, logico e fisico, di caricarla a partire dai dati forniti e di implementare operazioni e controlli con procedure, trigger, viste e query. Chiedeva anche dashboard statistiche, indici, una scelta motivata per la concorrenza e strategie di backup, recupero e replica. L’interrogazione in linguaggio naturale era facoltativa.

Il dataset era composto da 17 CSV. Nove descrivono il percorso regolatorio e provengono da fonti pubbliche. Otto descrivono il percorso clinico e sono sintetici. I PDF regionali conservano la fonte amministrativa. Il nostro punto di partenza è stato capire che cosa rappresenta ogni riga e quali regole devono valere anche quando all’applicazione web si affianca un altro client.»

## 2. Dal requisito al modello · Voce A · 1:25–3:20

*[Slide 3–4. Mostrare la panoramica E-R e seguire prima il percorso regolatorio, poi quello clinico.]*

«Nel modello concettuale si vedono due percorsi. Nel primo, l’EMA valuta il medicinale e la Commissione europea decide sull’autorizzazione. L’AIFA interviene sulla rimborsabilità in Italia con una determina pubblicata in Gazzetta Ufficiale. Un atto regionale recepisce la decisione e individua le sedi autorizzate. Nel secondo percorso, un medico emette un piano per un paziente. Dal piano derivano prescrizioni ed erogazioni. Le visite seguono l’andamento della terapia.

Il punto di incontro è l’indicazione. Il principio attivo identifica la sostanza, l’indicazione rappresenta l’impiego e l’AIC identifica una confezione. Perciò chiedere se una sede può prescrivere un principio senza precisare l’indicazione può includere impieghi diversi. In AUTORIZZAZIONE registriamo atto, struttura, indicazione e validità. Il principio si ricava dall’indicazione.

Passando al relazionale, un paziente può avere più piani. In PIANO memorizziamo la chiave esterna del paziente. Per le abilitazioni dei medici ai registri abbiamo una tabella di associazione, perché un medico può essere abilitato a più registri e un registro può riguardare più medici. Per il testo degli atti la chiave è la coppia atto e pagina. La pagina tre, da sola, può appartenere a documenti diversi.

Il DDL traduce queste scelte in tabelle, tipi, vincoli e indici Oracle. La chiave esterna garantisce che una struttura referenziata esista. Per decidere se quella struttura è autorizzata occorre anche confrontare l’indicazione e la data. Passo a come abbiamo caricato i dati e fatto rispettare quella regola.»

## 3. Caricamento, DDL, procedure e concorrenza · Voce B · 3:20–6:20

*[Slide 5–7. Mostrare un estratto del DDL e la sequenza caricamento, package, trigger.]*

«I file della traccia erano già una prima rappresentazione del dominio, con ripetizioni, campi a più valori e anomalie. Con Python abbiamo normalizzato date e codici, separato gli elenchi e integrato i riferimenti. Una pubblicazione in Gazzetta può riguardare più determine, quindi i suoi estremi vengono conservati una volta. La riga fonte e l’anomalia rimangono consultabili: possiamo spiegare da dove arriva un dato e che cosa è successo durante l’import.

Prendiamo il CSV delle erogazioni. Dentro c’erano 15.943 righe. Sei erano copie esatte, quindi in Oracle abbiamo caricato 15.937 eventi distinti. Fra questi ce ne sono otto che chiamiamo orfani. Sappiamo quanto sono costati, ma non abbiamo una prescrizione certa a cui agganciarli. Li contiamo nella spesa totale. Quando dividiamo la spesa per struttura o ASL, quegli otto costi restano senza attribuzione.

Per ricostruire il progetto il runner Python apre una connessione Oracle, esegue il DDL, carica lo storico, installa il package PL/SQL e i trigger che lo richiamano, poi installa le viste. Le anomalie storiche vengono classificate. Sulle nuove scritture Oracle applica le regole operative.

Per esempio, una prescrizione viene respinta se il piano è scaduto o se manca l’autorizzazione richiesta. Quando un nuovo atto sostituisce integralmente un precedente con effetto dal primo luglio, la validità precedente termina il 30 giugno. Un richiamo conserva il riferimento. Per le quantità, immaginiamo una prescrizione da una confezione e un unico inserimento che propone due erogazioni da una confezione. Il trigger composto raccoglie le prescrizioni interessate e controlla il totale dopo l’istruzione. Se il totale supera il prescritto, Oracle annulla tutte le righe dell’istruzione.

Per la concorrenza, immaginiamo che una sessione stia chiudendo un’autorizzazione mentre un’altra emette una prescrizione. Le scritture coinvolte acquisiscono una riga di guardia. La seconda sessione aspetta o riceve un timeout. Il blocco si libera al commit o al rollback. Abbiamo verificato questa situazione con due sessioni. Il compromesso è che la stessa guardia serializza anche scritture indipendenti.

Abbiamo verificato il ripristino di un export Oracle Data Pump in uno schema isolato, confrontando i contenuti. La strategia di replica prevede copie logiche periodiche verso una seconda istanza. È una strategia progettata. Il ripristino che abbiamo eseguito dimostra la recuperabilità di quella copia in quel perimetro.»

## 4. Percorsi, dashboard e ottimizzazione · Voce C · 6:20–9:55

*[Aprire Percorsi sul caso IND0019. Poi mostrare un filtro della dashboard e il confronto SQL.]*

«Nel caso Cabozantinib parto dall’indicazione IND0019 e scelgo il 30 settembre 2026. Seguo determina, atto regionale e centri. Nella verifica del progetto l’atto elencava 19 sedi. L’API restituiva 15 centri riconciliati per quella data. I numeri hanno due origini: uno conta le sedi nell’atto e l’altro quelle collegate ai dati applicativi. Se cambiamo la data cambia la domanda, perché ci interessano le autorizzazioni efficaci in quel giorno.

La dashboard risponde alle richieste statistiche della traccia. Confronta ASL e strutture per pazienti e spesa media, mostra aree e principi con la spesa più alta e la quota concentrata nei primi cinque. Espone andamento di spesa ed erogazioni, piani in scadenza, non conformità, tempi tra Gazzetta e recepimento e confronto tra centri regionali e registri AIFA.

Mostro un filtro e spiego come nasce un indicatore. Se ci sono due pazienti con piano attivo e uno solo ha ricevuto due erogazioni da 30 e 70 euro, la spesa media per paziente con erogazioni è 100 euro. La domanda sui piani attivi restituisce due persone. Quindi per leggere un grafico devo sapere che cosa conto, a quale data e con quale denominatore. Nel confronto Regione–AIFA allineo data, sede e indicazione e tengo distinti i casi in cui i dati non sono confrontabili.

Quando apro Percorsi, Apache mi consegna la pagina e il JavaScript. Se scelgo Cabozantinib e il 30 settembre, il browser manda all’API il codice IND0019 e la data. Apache inoltra la richiesta a Uvicorn, che la passa alla nostra applicazione Python, FastAPI. FastAPI valida i parametri e usa python-oracledb per interrogare Oracle. Oracle restituisce gli atti e le autorizzazioni validi per la ricerca. La risposta torna in JSON al browser, che aggiorna la schermata. Nelle dashboard i filtri seguono lo stesso flusso. Il data warehouse distingue fatti di piano e di erogazione. I pazienti distinti si contano sul periodo, perché la stessa persona può comparire in più mesi.

Prima, per i cinque numeri del riepilogo, la query aveva cinque sottoquery. Due leggevano gli stessi piani, una per contarli e una per contare i pazienti distinti. Tre calcolavano spesa, numero di erogazioni e orfane. Dopo, abbiamo messo insieme i conti che condividono gli stessi filtri. Un aggregato dà i due numeri sui piani. L’altro dà i tre numeri sulle erogazioni. Oracle affianca le due righe e restituisce ancora tutti e cinque i valori. A parità di dati e filtri, abbiamo verificato che coincidessero. Nel riepilogo generale le letture logiche passano da circa 1.796 a 569, il 68 per cento in meno. La mediana nel nostro laboratorio passa da 16,81 a 8,68 millisecondi. L’indice su struttura, indicazione e data iniziale serve alla verifica puntuale dell’autorizzazione di una sede.»

## 5. Assistente web e ricerca dei farmaci · Voce B · 9:55–11:45

*[Slide 11. Aprire il widget e mostrare la sezione Dati, interrogazione e fonti. Tenere pronta la slide con lo screenshot.]*

«Con le query e la dashboard abbiamo completato il percorso obbligatorio. Come parte facoltativa abbiamo aggiunto l’interrogazione in italiano. Nell’assistente chiedo quanti atti regionali sono stati emanati il giorno 12 settembre 2024. Le regole riconoscono la domanda e passano la data alla query. La vista Oracle restituisce sei atti. Apro Dati, interrogazione e fonti per mostrare la query e il risultato. Il modello non viene chiamato. Per una domanda libera, Qwen3 4B, eseguito con Ollama, restituisce un’azione con campi strutturati. Il backend li valida e seleziona SQL già scritto. Il modello è preaddestrato. Abbiamo scritto l’integrazione, i prompt e i controlli. I CSV alimentano Oracle.

La dettatura web usa Whisper. Se una trascrizione come bossini dei nib non trova riscontro, l’assistente può chiedere “Forse intendevi ivosidenib?”. Mantiene la data nella domanda suggerita e aspetta la conferma prima di cambiare il farmaco. Il testo arriva appena la query risponde. Il browser può farlo leggere da una voce locale quando disponibile. La lettura autorizzata del server usa Qwen TTS in un worker separato.

Possiamo anche scrivere una SELECT nel widget, controllare l’anteprima ed eseguirla con il profilo abilitato. Il Text-to-SQL ha un flusso proprio. Il modello propone una SELECT limitata a viste aggregate ammesse. SQLGlot controlla il suo albero sintattico, l’utente conferma l’anteprima e l’app esegue con un account Oracle in sola lettura e un perimetro di accesso preciso. Per esempio, un profilo non acquisisce accesso a nuovi dati soltanto perché li chiede in chat.

Abbiamo esteso la consultazione anche alle confezioni specialistiche. La fotografia verificata contiene 597 AIC associati a uno sportello documentato. Un centro prescrittore emette il piano, uno sportello di ASL o farmacia ospedaliera può effettuare il ritiro secondo la fonte, e un riscontro di giacenza riguarda un’osservazione precisa. Per vedere come leggiamo questi dati da un altro canale, passo alla chiamata.»

## 6. Demo telefonica, privacy e chiusura · Voce A · 11:45–14:00

*[Slide 12. Aprire Chiama l’Atlante del farmaco dalla Home se la linea è pronta. Alla fine del saluto dire per intero la domanda della demo. Tenere pronta la slide di riserva con trascrizione, data e risposta.]*

«Quando chiamo l’Atlante del farmaco posso consultare le informazioni pubbliche del sito. Uso lo stesso archivio Oracle delle autorizzazioni e le stesse fonti pubbliche per confezioni, farmacie, sportelli, strutture, atti e studi. Dopo il saluto parlo direttamente. Il server riceve da Twilio la trascrizione attraverso un webhook firmato e seleziona la ricerca. Per le domande che le regole non riconoscono esiste un fallback locale.

Quali centri erano autorizzati per ivosidenib il primo gennaio duemila ventiquattro?

Nella prova reale la trascrizione aveva capito la data. Il problema era nel nostro parser, che non riconosceva l’ordinale e la frase al passato. Dopo la correzione normalizziamo la data a 2024-01-01. Il risultato atteso è “Per ivosidenib non risultano centri autorizzati nei dati dell’Atlante del farmaco al 1 gennaio 2024”. I 235 millisecondi della callback e i 356 dello scaricamento sono misure di un collaudo HTTPS successivo. Il tempo che percepiamo comprende anche trascrizione, fine frase, rete e riproduzione.

Per il parlato usiamo Luca di ElevenLabs. Il saluto, la domanda di seguito e alcune risposte sono già pronti. Il server calcola comunque il risultato prima di riusare l’audio corrispondente. Dopo la risposta possiamo fare un’altra domanda, fino a tre turni totali. Atlante del farmaco offre in chiamata la consultazione pubblica e lascia i fascicoli al portale con login e permessi. Twilio tratta il parlato per trascriverlo e Atlante del farmaco non conserva audio, trascrizioni o il numero del chiamante. Il sintetizzatore riceve il testo pubblico da pronunciare.

Il risultato del progetto è una base di dati ricostruibile. Possiamo partire da una domanda su una struttura e una data, risalire al documento, spiegare il controllo che vale quando si scrive e mostrare la stessa informazione in dashboard, chat o al telefono. Nella consegna ci sono gli script SQL, il codice delle dashboard e la relazione con i piani e le verifiche.»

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
| Avete fatto backup e replica? | È stato verificato un ripristino logico Data Pump in uno schema isolato, con confronto dei contenuti. La replica periodica verso una seconda istanza è descritta come strategia. La ripartenza automatica su un altro host richiederebbe un collaudo dedicato. |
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

## Versione breve · circa 7 minuti con tre schermate

Mostrare la panoramica E-R, un estratto del trigger e la dashboard con un solo filtro. Tenere circa un minuto complessivo per passaggi e indicazioni a schermo.

**Voce A · 0:00–2:10**

«La traccia chiedeva di progettare una base dati Oracle che spiegasse quando una struttura può prescrivere un farmaco. Abbiamo progettato il percorso dall’atto all’autorizzazione e quello dal piano all’erogazione. Nel modello l’indicazione determina il principio, il codice AIC individua la confezione e l’autorizzazione lega struttura, indicazione, atto e intervallo di validità. La chiave esterna di PIANO garantisce che il paziente esista. La conformità alla data richiede le regole del dominio. Abbiamo realizzato le tabelle e i vincoli nel DDL Oracle. Qui sulla panoramica si vede la cardinalità. Ogni piano riguarda un paziente e un paziente può avere più piani. Nel relazionale la chiave del paziente entra nel piano come riferimento obbligatorio. Un altro esempio è il testo di un atto. Ogni pagina appartiene a un atto e il numero di pagina acquista significato insieme all’atto. La chiave composta rappresenta esattamente questa dipendenza.»

**Voce B · 2:10–4:35**

«Python integra 17 CSV e conserva riga fonte e anomalie. Nelle erogazioni abbiamo rimosso sei copie esatte. Le otto orfane restano nella spesa complessiva, senza ASL attribuita in assenza di collegamento. I trigger e il package respingono una prescrizione con piano scaduto, chiudono le vecchie autorizzazioni quando subentra una sostituzione completa e controllano le quantità a fine istruzione. Due scritture critiche acquisiscono la stessa riga di guardia, che Oracle libera al commit o al rollback. Abbiamo verificato il ripristino di un export Data Pump in uno schema isolato. La replica periodica è la strategia prevista. Per ricostruire il progetto eseguiamo il DDL, carichiamo lo storico, installiamo il package prima dei trigger che lo chiamano e infine installiamo le viste. Da una shell SSH il runner Python apre una sessione Oracle ed esegue questi passi. Oracle compila gli oggetti e applica i vincoli. L’accesso remoto serve per comandare il runner. Le dashboard sono pagine web che leggono tramite FastAPI.»

**Voce C · 4:35–7:00**

«Per Cabozantinib l’atto elenca 19 sedi. L’app mostra 15 centri riconciliati per IND0019 al 30 settembre 2026. La dashboard usa FastAPI e Oracle e dichiara il periodo e il denominatore. Riscrivendo cinque sottoquery in due aggregati abbiamo ottenuto gli stessi valori nei casi testati, con circa il 68 per cento di letture logiche in meno nel riepilogo generale. Come extra, l’assistente interpreta le richieste rivolgendo le query alle fonti. Anche il telefono accede ai dati pubblici: al primo gennaio 2024, per ivosidenib Oracle restituisce zero centri documentati. Qui scegliamo un periodo nella dashboard e leggiamo la spesa media. Due pazienti possono avere un piano attivo anche se solo uno ha erogazioni. Se quel paziente ha ricevuto due erogazioni da trenta e settanta euro, la media per paziente con erogazioni è cento euro. Il telefono applica lo stesso principio di precisione: la frase viene interpretata, la data filtra i dati e l’audio riproduce il risultato. DDL, caricamento, regole, dashboard e relazione permettono di riprodurre il lavoro.»

## Prova pratica a tre

1. Prima prova con A, B e C assegnati. Seconda prova scambiando i turni. Terza con interruzioni, facendosi fare domande su una parte diversa dalla propria.
2. Prima del proiettore preparare traccia, schema E-R, IND0019, dashboard e il confronto Oracle. Usare pochi click e spiegare a voce origine del dato e filtro. Per la demo offline usare la panoramica E-R, il caso descritto nella relazione e i piani già salvati.
3. Per la demo telefonica preparate la domanda esatta della slide 12. Se la chiamata è lenta o non entra, mostrate in sequenza trascrizione, data ISO e risultato. Se volete mostrare una seconda domanda fuori dal tempo dell’orale, dite «Dove posso ritirare Betaseron?».
4. Se l’orale viene accorciato, conservare requisiti, AUTORIZZAZIONE, anomalia delle erogazioni, una regola PL/SQL, una metrica, il confronto SQL e una frase sul ripristino. Chiudere con l’assistente in una frase.

## Materiali da tenere a portata di mano

- [Traccia originale, in particolare pagine 2–4](../traccia-originale.pdf)
- [Relazione tecnica, 18 capitoli e appendice](../relazione/RELAZIONE.md)
- [Laboratorio d’esame con esempi SQL](LABORATORIO-ORALE.md)
- [Evidenze della revisione Oracle](../verifica-sql/README.md)
- [Strategie di affidabilità](../affidabilita.md)
- [Canale telefonico e trattamento dei dati](../../deploy/PHONE.md)
