# Atlante del farmaco · Oracle, IA e dati della Campania

**Brief di prodotto e piano di lavoro per il gruppo di Basi di Dati**
**Versione 0.1 · 6 novembre 2026**

## 1. Obiettivo e confini della consegna

Costruire una piattaforma web, iOS e Android per consultare le strutture sanitarie della Campania e ricostruire il percorso dei farmaci innovativi. La domanda centrale è **«Questa struttura è autorizzata a prescrivere questo farmaco, per questa indicazione, a questa data?»**. Il prodotto deve rispondere con le evidenze disponibili e permettere di risalire all’atto. Include una dashboard, un assistente italiano anche vocale, un’area personale e un percorso controllato per il pronto soccorso.

**La consegna è un prodotto funzionante.** Le versioni intermedie servono a integrare e collaudare il lavoro. L’ambiente d’esame usa lo stesso software con dati clinici sintetici e identità di test. Il servizio con cartelle reali richiede in aggiunta un’integrazione ufficiale, l’abilitazione dei soggetti coinvolti e un collaudo con gli enti. Un esito positivo sui dati sintetici certifica il percorso software di prova. L’attivazione reale ha un proprio criterio di accettazione.

| Ambito | Contenuto |
|---|---|
| **Obbligatorio per l’esame** | Oracle, progettazione concettuale/logica/fisica, import dei dati, procedure, trigger, query, viste, indici, concorrenza, strategie di affidabilità, dashboard e relazione. |
| **Facoltativo nella traccia, incluso nel prodotto** | Assistente Text-to-SQL con schema descritto dal gruppo, query visibile, esecuzione in sola lettura e risultato in tabella o grafico. |
| **Funzioni di prodotto concordate** | Censimento Campania, sito e app Flutter, assistente pubblico, suggerimenti contestuali, voce personalizzata, area personale, accesso in emergenza, revisione degli atti e beta con segnalazioni. |
| **Condizioni esterne da verificare** | Fonti per la copertura regionale, consenso e disponibilità della voce, accesso ai canali ufficiali FSE, accordi con gli enti, capacità del server e account di distribuzione mobile. |

Il PDF identifica il Corso di Basi di Dati, a.a. 2026/2027, del prof. Vincenzo Moscato. Nei materiali esaminati non emerge un collegamento documentato con la Apple Developer Academy. La traccia non indica pesi di valutazione, scadenza o modalità della dimostrazione. Questi dettagli vanno confermati sul canale del corso.

## 2. Materiali e audit iniziale

L’archivio `Health.zip` contiene la traccia di quattro pagine e `Traccia_Health_AIFA_Datasets.zip`. Dimensioni rilevate, circa **103 MB compressi e 122 MB di materiali estratti**. Il dataset contiene **63.906 record CSV**. La traccia attribuisce i primi nove file a fonti pubbliche regolatorie e gli altri otto a dati sintetici. I 209 PDF regionali coprono i lotti 2022–2026. Delle 580 pagine, 286 avevano testo estraibile, 282 hanno prodotto testo OCR e 12 appaiono bianche o con soli artefatti di scansione. I dettagli estratti via OCR vanno verificati sull’originale prima di correggere i dati.

| Gruppo | File e record |
|---|---|
| Iter europeo e nazionale | `AUTORIZZAZIONE_UE` 177, `DETERMINA_AIFA` 110 |
| Atti regionali | `ATTO_REGIONALE` 209, `TESTO_ATTO` 286 |
| Catalogo e abilitazioni | `FARMACO` 408, `INDICAZIONE` 267, `STRUTTURA` 85, `REGISTRO_AIFA` 3.282, `CENTRO_AUTORIZZATO` 1.595 |
| Persone e diagnosi | `MEDICO` 257, `ANAGRAFICA` 3.000, `DIAGNOSI` 3.377 |
| Terapia e dispensazione | `PIANO_TERAPEUTICO` 3.853, `PRESCRIZIONE` 16.061, `EROGAZIONE` 15.943 |
| Follow-up | `VISITA_FOLLOWUP` 7.498, `NOTA_CLINICA` 7.498 |

### Risultati che incidono sul modello

- **Determine.** La numerazione `35/2024` compare nei PDF di ABECMA e OPZELURA con date e pubblicazioni diverse. Usare un identificativo interno e riconciliare con data, medicinale ed estremi GU. Gestire separatamente le determine che riguardano più farmaci.
- **Atti.** 85 righe sono prive di protocollo e data. Due riferimenti di sostituzione e 13 richiami puntano a protocolli assenti dall’elenco strutturato. I 209 percorsi `file_origine` si risolvono mantenendo il percorso completo e mappando il prefisso `note_regionali/` su `Delibere Regionali/`.
- **Centri e registri.** Mancano codici struttura in 25 righe di `CENTRO_AUTORIZZATO` e in 61 righe di `REGISTRO_AIFA`. In quest’ultimo mancano 1.345 date di abilitazione. Conservare gli alias e distinguere una corrispondenza verificata da una possibile.
- **Piani.** Il confronto preliminare sui file individua 20 piani senza autorizzazione corrispondente alla data di emissione, a parità di struttura, principio attivo e indicazione, assumendo estremi inclusivi nei dati originali. Le combinazioni esistono in altri periodi. La data è decisiva.
- **Erogazioni.** Ci sono sei duplicati esatti. Tra 15.937 record distinti, otto puntano a prescrizioni assenti, nove sono dopo la scadenza del piano e 92 sono collegate ai piani senza autorizzazione valida all’emissione secondo il controllo precedente. Le erogazioni orfane vanno esposte separatamente perché il percorso fornito non permette di attribuirle con certezza a struttura o ASL.
- **Date e follow-up.** I file usano fino a quattro formati di data. Si osservano 24 diagnosi prima della nascita, tre piani emessi dopo il 30/09/2026, 17 scale di follow-up e 991 risultati non numerici. Analizzare le misurazioni per scala, esplicitando unità e tipo.
- **Casi di riferimento.** TIBSOVO collega determina `48/2025`, GU del 30/01/2025 e nota `PG/2025/0093682` del 24/02/2025, con 25 giorni di intervallo, due indicazioni e registro `REG131`. Donanemab mostra, nei materiali, decisione UE positiva ed esito AIFA di non ammissione alla rimborsabilità. Il PDF FASENRA illustra un aggiornamento dei centri con ambito specifico per farmaco e indicazione.

## 3. Dati regionali e modello Oracle

### Censimento Campania

Coprire ospedali pubblici, cliniche private accreditate e private non accreditate identificabili con fonti verificabili. Le 85 strutture iniziali costituiscono la base di partenza. Riconciliare elenchi regionali e ASL per territorio e categoria. Una scheda distingue ente, presidio e unità operativa, natura pubblica o privata, accreditamento, abilitazione AIFA e autorizzazione per farmaco e indicazione. Ogni dato verificato espone fonte, data e validità. La mappa della copertura mostra le lacune, soprattutto dove l’elenco delle strutture private è incompleto. [Regione Campania — autorizzazioni e accreditamenti](https://www.regione.campania.it/aree-tematiche/sanita/autorizzazioni-accreditamenti-strutture-pubbliche-private).

### Modello relazionale

- Separare principio attivo, medicinale, confezione AIC e indicazione. Distinguere decisione europea, rimborsabilità, abilitazione al registro e autorizzazione regionale.
- Modellare pubblicazione in GU, determina, associazioni ai medicinali, atti regionali e riferimenti tra atti. Un richiamo documentale e una sostituzione operativa sono eventi distinti.
- Modellare l’autorizzazione come relazione tra **atto, struttura, farmaco, indicazione e intervallo temporale**. Tenere tracciati l’ambito e la data di efficacia di una sostituzione.
- Collegare paziente, diagnosi, medico, struttura, piano, prescrizione, erogazione, visita e nota. Convertire l’elenco delle abilitazioni dei medici ai registri in una relazione.
- Separare dati originali, dati integrati, anomalie e dati sintetici generati dal gruppo. Preservare i riferimenti irrisolti e la provenienza, con stati `conforme`, `non conforme` e `non verificabile` per ciascun controllo.

### Regole e collaudo Oracle

Verificare l’autorizzazione alla data di emissione del piano. Come scelta di progetto, verificare anche l’autorizzazione alla data della nuova prescrizione e la validità del piano. Definire separatamente le regole dell’erogazione. Proposta per il modello: inizio incluso, fine esclusa, con conversione esplicita delle date sorgente quando sono intese come inclusive. Registrazione di un atto sostitutivo e aggiornamento delle autorizzazioni coinvolte avvengono nella stessa transazione.

Provare autorizzazioni ai confini temporali, prescrizione dopo scadenza, richiamo, sostituzione parziale e due sessioni Oracle concorrenti. Indicizzare le chiavi di collegamento e le ricerche per struttura, farmaco, indicazione e data, poi verificare i piani di esecuzione. Documentare concorrenza, backup, recovery e replicazione, ed eseguire una prova di ripristino. Le anomalie storiche restano misurabili. Le nuove scritture rispettano i vincoli operativi.

## 4. Funzioni del prodotto

| Area | Percorso previsto |
|---|---|
| **Sito pubblico** | Ricerca, mappa, pagine di struttura e farmaco, filtri per indicazione e data, confronto tra centri, cronologia, riferimenti agli atti e assistente integrato. |
| **App iOS e Android** | Flutter con una base di codice condivisa. Ricerca, mappa, assistente, voce, area personale, preferiti, notifiche e segnalazioni. Collaudo specifico su entrambe le piattaforme per audio, permessi, notifiche e accessibilità. |
| **Scheda di verifica** | Esito motivato con fonte, data, intervallo e atto. Distinzione tra esito negativo verificato e dati insufficienti. Se serve un riscontro, mostrare l’informazione mancante e il recapito ufficiale disponibile. |
| **Scrivania di revisione** | Import del PDF, OCR, dati estratti affiancati alla pagina originale, correzioni tracciate, gestione dei duplicati e approvazione prima di pubblicare. |
| **Simulazione degli atti** | Provare una bozza in ambiente isolato. Confrontare prima e dopo, mostrando centri e periodi interessati e piani da verificare. |
| **Preferiti e domande salvate** | Seguire strutture, farmaci o indicazioni. Ricevere avvisi dopo aggiornamenti verificati. Rieseguire una domanda e confrontare il risultato con quello precedente. |
| **Condivisione** | Link con filtri, data e fonti, nel rispetto dei permessi del destinatario. |
| **Area riservata** | Dashboard, revisione, gestione delle segnalazioni e funzioni professionali secondo ruolo e struttura. |

### Dashboard

1. **Terapie e spesa.** Pazienti distinti per ASL di residenza e struttura prescrivente, spesa media per paziente, spesa per area e principio attivo, concentrazione nei primi N principi attivi, andamento delle erogazioni e dei piani in scadenza.
2. **Conformità.** Percentuali per struttura e ASL, con cause e casi non verificabili separati. Una riga con più anomalie conta una volta nel tasso complessivo. Dichiarare numeratore e denominatore.
3. **Percorso regolatorio.** Ritardo medio dalla GU all’atto regionale per area, contando una volta la coppia determina–atto per area. Confronto tra autorizzazioni regionali e registri AIFA per indicazione, struttura e data.

La dashboard deve mostrare definizioni e unità di misura e poter risalire alle query. Il 30/09/2026 è la data degli esempi della traccia. Si può usare come riferimento riproducibile per i test, con filtro modificabile nel prodotto.

## 5. Assistente, suggerimenti e voce

- **Assistente pubblico.** Il modello propone azioni tipizzate, per esempio `cerca_centri` e `verifica_autorizzazione`. Il backend valida parametri e permessi e invoca le query Oracle parametrizzate. In caso di ambiguità chiede indicazione, struttura o data. La risposta riporta esito, fonte e tabella o grafico quando servono.
- **Text-to-SQL.** Modalità dedicata con descrizione dello schema scritta dal gruppo. L’applicazione genera e mostra il SQL, lo convalida e lo esegue con un account Oracle in sola lettura su viste consentite. La traccia esclude la traduzione automatica tramite funzioni del DBMS.
- **Spiegazione.** «Perché questa risposta?» mostra quale indicazione è stata interpretata, a quale data, con quali evidenze e quale passaggio ha determinato l’esito.
- **Prossima domanda.** Ordinare due o tre suggerimenti in base a intento, filtri e risultato, per esempio confronto con il registro AIFA dopo la ricerca di centri autorizzati. L’utente seleziona il suggerimento prima dell’esecuzione. Valutare pertinenza e copertura con domande di riferimento e, se previsto, statistiche aggregate di utilizzo.
- **Voce.** Trascrizione e sintesi sono componenti distinti. Whisper o un servizio equivalente trascrive la domanda. La sintesi riproduce la risposta con il timbro del nostro amico. Prevedere registrazione su richiesta, correzione della trascrizione e riproduzione del riepilogo. Provare pronuncia italiana, sigle AIFA, date, nomi dei farmaci e rumore. La conversazione continua è un’evoluzione da dimensionare dopo le misure.
- **Voce personalizzata e revoca.** Il titolare registra e verifica la propria voce, autorizza per iscritto uso e durata e può revocarla. Con ElevenLabs Professional Voice Cloning, crea la voce nel proprio account e la condivide privatamente. L’audio è dichiarato sintetico e il servizio può passare a una voce standard o al testo. La modalità locale è da confrontare per qualità, licenze e risorse. XTTS v2 è un candidato per il laboratorio, con pesi la cui licenza non consente l’uso commerciale. [ElevenLabs — condivisione della voce verificata](https://elevenlabs.io/docs/help-center/product/voices/voice-cloning/can-i-create-a-professional-voice-clone-of-someone-elses-voice) · [XTTS v2 e licenza](https://github.com/idiap/coqui-ai-TTS/discussions/216).

## 6. Area personale e pronto soccorso

**Paziente.** Accede con identità digitale verificata, per esempio SPID o CIE secondo l’integrazione ufficiale. Il codice fiscale verificato collega il profilo. L’area mostra referti, terapie, allergie, ricoveri e dimissioni, con fonte e data. Le note del paziente sono distinguibili dalle informazioni cliniche verificate. Sono previsti preparazione alla visita, storico delle consultazioni e percorso di delega con durata e revoca, secondo le modalità applicabili.

**Medico di pronto soccorso.** Accede con account professionale. Il sistema verifica ruolo, struttura e presa in carico. Il codice fiscale aiuta a individuare il paziente insieme alla verifica dell’identità. Quando ricorrono le condizioni previste, il medico motiva l’accesso straordinario. Si consulta prima il profilo sanitario sintetico, poi eventuali documenti ulteriori se necessari, rispettando l’oscuramento. L’accesso ha durata limitata. Il sistema registra chi ha consultato cosa, quando e perché. [Garante Privacy — Fascicolo sanitario e accesso in emergenza](https://www.garanteprivacy.it/faq/fascicolo-sanitario).

**Dati reali.** Verificare con Regione Campania e strutture autorizzate le possibilità di integrazione con FSE e SINFONIA Salute, i ruoli, gli accordi e gli adempimenti, inclusa la valutazione d’impatto ove richiesta. Tenere separati area clinica, assistente pubblico, fornitori audio e Beta Lab. I test devono coprire accesso personale, operatore estraneo, emergenza motivata, fine sessione, documento oscurato e delega revocata. [Regione Campania — FSE](https://www.regione.campania.it/aree-tematiche/sanita/sanita-digitale/fascicolo-sanitario-elettronico) · [GDPR, artt. 9 e 35](https://eur-lex.europa.eu/eli/reg/2016/679/ojv).

## 7. Architettura e repository

| Componente | Scelta |
|---|---|
| DBMS | Oracle AI Database Free per partire, versione fissata dopo il collaudo. Oracle gestisce dati, integrità, vincoli, PL/SQL e transazioni. |
| API | Python, FastAPI e `python-oracledb` Thin. Una sola API per sito e Flutter. |
| Sito e mobile | HTML indicizzabile sul sito pubblico. Flutter per iOS e Android. Streamlit resta un’opzione per la dashboard interna d’esame. |
| File e lavori in background | Archivio separato per PDF e allegati. Code per import, OCR e audio. |
| AI | Adattatori separati per trascrizione, modello testuale e sintesi. Il backend applica permessi, quote e limiti. |
| Esercizio | Sviluppo, staging e produzione separati, avvio ripetibile, metriche, log e backup. |

Struttura proposta del repository:

```text
sql/                  schema, caricamento, trigger, procedure, query
backend/              API, accessi, integrazioni e processi in background
web/                  sito pubblico e area riservata web
mobile/               applicazione Flutter per iOS e Android
assistente/           intenti, Text-to-SQL, suggerimenti e voce
tests/                regressione, dati, app, sicurezza e carico
docs/                 modello, decisioni, operatività e relazione
compose.yaml          avvio ripetibile dell'ambiente di sviluppo
README.md             installazione, uso e collaudo
```

| Repository | Uso proposto |
|---|---|
| [FastAPI](https://github.com/fastapi/fastapi) · [python-oracledb](https://github.com/oracle/python-oracledb) | Backend e accesso Oracle. |
| [Flutter Samples](https://github.com/flutter/samples) | Esempi ufficiali per il client mobile. |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [OpenVoice](https://github.com/myshell-ai/OpenVoice) · [Idiap Coqui TTS](https://github.com/idiap/coqui-ai-TTS) | Prove locali di trascrizione e sintesi. Verificare qualità italiana e licenze dei pesi. |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) · [SQLGlot](https://github.com/tobymao/sqlglot) | Estrazione da PDF e analisi della struttura SQL, con verifica sul dialetto Oracle. |
| [Playwright](https://github.com/microsoft/playwright) · [k6](https://github.com/grafana/k6) · [ZAP](https://github.com/zaproxy/zaproxy) · [Promptfoo](https://github.com/promptfoo/promptfoo) | Test web, carico ripetibile, scansione di staging e valutazione dell’assistente. |

## 8. Server, carico e costi

Oracle Free ha limiti propri: **2 CPU, 2 GB di RAM per il database e 12 GB di dati utente**. Il dataset iniziale è piccolo, mentre i file del DB, le immagini dei container, i log, le copie di backup, i PDF versionati e l’audio incidono sullo spazio operativo. Tenere i media separati da Oracle e definire tempi di conservazione. [Oracle AI Database Free](https://www.oracle.com/database/free/).

| Scenario | Domande/mese | Quota voce | Minuti ingresso/uscita | Picco da provare | AI e voce | Infrastruttura |
|---|---:|---:|---:|---:|---:|---:|
| Favorevole | 500 | 10% | 25 / 50 | 5 sessioni | ~ $24/mese | €30–100/mese |
| Intermedio | 5.000 | 25% | 625 / 1.250 | 25 sessioni | ~ $322/mese | €100–300/mese |
| Pessimistico | 50.000 | 50% | 12.500 / 25.000 | 100 sessioni e raffiche audio | ~ $1.513–5.263/mese | €300–1.000+/mese |

**Ipotesi del preventivo interno.** Una chiamata testuale per domanda, 2.500 token in ingresso e 500 in uscita, 30 secondi di registrazione e un minuto di risposta per ogni domanda vocale. LLM e trascrizione valgono rispettivamente, sommati per scenario, circa $2,18, $23,44 e $262,50. Per la sintesi si sono usati Creator ($22) e Scale ($299) come riferimenti nei primi due scenari. Nel pessimistico si ipotizza un costo effettivo tra $0,05 e $0,20 per minuto, da verificare con un preventivo. Le fasce di hosting sono accantonamenti di progetto. Costi di sviluppo, manutenzione, licenze Oracle ulteriori, agenti QA, imposte e retry sono separati. Per nuovi account store, Apple indica $99/anno e Google Play $25 una tantum. [Prezzi LLM](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Trascrizione](https://developers.openai.com/api/docs/pricing) · [Voce](https://elevenlabs.io/pricing) · [Apple Developer](https://developer.apple.com/help/account/membership/program-enrollment/) · [Google Play](https://support.google.com/googleplay/android-developer/answer/6112435?hl=en).

**Verifica del server Row Tech.** Il server effettivo non è stato misurato. Rilevare vCPU, memoria disponibile nelle ore di punta, swap, disco, I/O, rete, altri servizi e finestre di backup. Con AI esterna, il candidato iniziale da provare è 4 vCPU, 8 GB RAM e 40–60 GB liberi. Per la beta intermedia, 4–8 vCPU, 16 GB RAM e 80–150 GB liberi sono un’ipotesi di collaudo. Eseguire in staging tre prove distinte: ricerca/dashboard, picchi di conversazioni vocali, import/OCR durante le attività ordinarie. Registrare p95, errori, coda, RAM, I/O e impatto sui servizi esistenti. Stabilire soglie e budget prima di aprire. Impostare quote e modalità testo in caso di saturazione o superamento del budget voce.

## 9. Sicurezza e Beta Lab

| Rischio | Difesa e prova |
|---|---|
| SQL injection | Parametri legati, scelte strutturali da liste interne, account separati e Oracle su rete privata. Per Text-to-SQL validare l’intera struttura, limitare viste e funzioni, tempo e righe. Provare input ostili e query fuori perimetro. |
| Accesso incrociato | Controllo server-side di ruolo, struttura e risorsa per ogni richiesta. Provare con due account, scambiando identificativi di documenti, cartelle, ticket e allegati. |
| Prompt injection | Trattare PDF e chat come input non fidati. Il backend autorizza ogni azione proposta dal modello. Provare istruzioni ostili nei prompt e nelle fonti. |
| Web, mobile e upload | HTTPS, sessioni protette, CSRF dove si usano cookie, output sicuro, segreti sul server e token protetti sul dispositivo. Verificare tipo, dimensioni e permessi di PDF, screenshot e audio. |
| Abuso e perdita di dati | Quote, rate limit, MFA per ruoli privilegiati, log minimizzati, backup cifrati e ripristino provato. Staging separato e dati sintetici per le campagne QA. |

Riferimenti: [OWASP SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) · [OWASP LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

**100 sessioni di agenti AI.** Organizzare ondate su staging con account fittizi: 25 su ricerca e correttezza dei dati, 20 su web/mobile, 20 su voce, 20 su autorizzazioni e sicurezza, 15 su accessibilità e recupero dagli errori. Gli agenti esplorano percorsi e producono segnalazioni. I test automatici verificano risultati attesi e k6 misura separatamente la capacità con utenti virtuali. Budget e tempi della campagna QA sono distinti dal traffico mensile del prodotto.

**Segnalazioni e tester umani.** Il ticket include versione, piattaforma, passaggi, esito atteso, esito osservato e ID tecnico. Lo screenshot è facoltativo e oscurabile. Le segnalazioni confermate diventano test di regressione, ripetibili dopo ogni correzione. Su dispositivi reali collaudare microfono, notifiche, accessibilità, permessi e connessione degradata con TestFlight e test chiuso Android. [Apple TestFlight](https://developer.apple.com/testflight/) · [Google Play Console](https://support.google.com/googleplay/android-developer/answer/6112435?hl=en).

## 10. Ordine di lavoro e accettazione

| Fase | Risultato verificabile |
|---|---|
| 1. Fondamenta | Ambiente ripetibile, schema E-R, mappa CSV → tabelle, ruoli e primo percorso completo TIBSOVO da Oracle ad API, sito e Flutter. |
| 2. Dati e regole | Import dei 17 CSV, conteggi riconciliati, registro anomalie, procedure e trigger provati anche con scritture concorrenti. |
| 3. Prodotto regionale | Censimento con copertura dichiarata, ricerca, schede, mappa, revisione, simulazione, dashboard, preferiti e avvisi. |
| 4. Assistente e voce | Query controllate, fonti, suggerimenti, domanda vocale correggibile e voce personalizzata. Errori e indisponibilità dei fornitori gestiti. |
| 5. Area personale e urgenza | Cartella, deleghe, audit, oscuramento, revoca e accesso straordinario collaudati. Avviare in parallelo il confronto con gli enti per l’eventuale servizio reale. |
| 6. Collaudo e rilascio | Beta umana e con agenti, carico, sicurezza, ripristino, verifica su web/iOS/Android e chiusura dei difetti bloccanti. |

La stima iniziale di dieci giornate riguardava il nucleo Oracle e la dashboard d’esame. Per stimare il prodotto completo, assegnare responsabilità alle fasi e misurare il primo percorso integrato. La parte sanitaria reale dipende anche dai tempi degli enti coinvolti.

**Divisione proposta se siamo in quattro:** modello e integrazione regolatoria, caricamento e qualità clinica, Oracle e sicurezza/affidabilità, API e interfacce. Allineare presto le query e il contratto API, distribuire il lavoro Flutter e web in base alle competenze e scrivere la relazione in parallelo.

**Criteri di consegna condivisi.**

- Una persona del gruppo ricostruisce l’ambiente da zero seguendo le istruzioni.
- I percorsi previsti funzionano su tutte e tre le piattaforme, inclusi gli errori recuperabili.
- Risposte e indicatori si riproducono con query, data e fonte. Le lacune nel censimento sono visibili.
- I test critici su SQL, prompt, accesso incrociato, area personale e urgenza passano. Il ripristino è stato eseguito.
- Il carico concordato rientra nelle soglie di latenza, errori e budget fissate prima della beta.
- La consegna Teams contiene `gruppo_[NOME_GRUPPO]_[ARGOMENTO]`, con `sql/` e i file `01_ddl`, `02_caricamento`, `03_trigger`, `04_procedure` e `05_query`, codice o export della dashboard, relazione PDF e cartella `assistente/`. Documentare l’ordine effettivo di esecuzione degli script.
- Il servizio con cartelle reali e accesso in pronto soccorso si dichiara operativo solo dopo integrazione autorizzata e collaudo con gli enti.

## 11. Decisioni da prendere insieme

| Decisione | Punto di partenza |
|---|---|
| Regole temporali | Concordare inclusività nelle fonti, subentro degli atti e data da controllare per prescrizioni ed erogazioni. |
| Copertura Campania | Identificare responsabili, fonti, categorie e criteri per dichiarare il censimento verificato. |
| Ambiente e budget | Identificare il server candidato, raccogliere misure e fissare soglie per la beta e per la spesa AI. |
| Voce | Concordare la partecipazione del titolare, verificare qualità italiana, condivisione, revoca e costo reale. |
| FSE e pronto soccorso | Identificare interlocutori, ambienti di test e condizioni per l’accesso autorizzato ai dati reali. |
| Organizzazione | Confermare componenti del gruppo, responsabilità, scadenza ufficiale e criteri del docente. |

Tenere un registro delle decisioni con data, responsabile, motivazione e prova prevista. Aggiornare questo brief quando il gruppo chiude una decisione o cambia il perimetro.
