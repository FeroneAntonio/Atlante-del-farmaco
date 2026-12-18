# Operatività dell’Atlante del farmaco

Stato del 12 novembre 2026. Questo documento riguarda il sito Atlante del farmaco sul server condiviso Row Tech. I percorsi dei segreti sono riferimenti operativi, non contengono i segreti stessi.

## Accessi e responsabilità

- Sito: https://health.rowtech.it/workspace.html; dashboard didattica: https://health.rowtech.it.
- Backend FastAPI e Oracle sono separati dalla webroot Apache. Le configurazioni gestite da ISPConfig si modificano tramite il pannello.
- Deploy dei file applicativi con l’utenza SSH dedicata al sito, senza sudo. Root soltanto per infrastruttura Atlante del farmaco, controlli e riavvii dei servizi dedicati.
- Prima di un rilascio: verifica spazio/mount, copia privata dei file modificati, test proporzionati e percorso di ripristino. Non copiare una vecchia cartella di staging sopra sorgenti più recenti.
- Niente credenziali proprietario Oracle o SYSTEM nell’ambiente web. Le migrazioni si eseguono dall’ambiente di manutenzione.

## Primo amministratore

Lo script `scripts/bootstrap_admin.py --email EMAIL --output PERCORSO_PRIVATO` crea un invito di 48 ore solo se non esiste un amministratore attivo o un invito amministratore valido. Il file di destinazione deve essere nuovo; permessi 600. Non crea una password o un autenticatore al posto della persona.

Per Antonio è stato preparato un invito privato associato a `info@rowtech.it`. Registrarsi con questa email e una password propria, oppure accedere e riscattare il codice in Protezione. Configurare poi il proprio autenticatore TOTP e conservare offline i dieci codici di recupero mostrati una sola volta. Le funzioni di amministrazione, revisione e accesso medico richiedono MFA in produzione.

Non pubblicare il file dell’invito o il QR/segreto TOTP nei documenti condivisi. Gli altri profili verificati vengono invitati dall’amministratore dopo riscontro dell’identità e del ruolo. Il codice fiscale identifica un profilo verificato, non costituisce autenticazione.

## Ruoli e sessioni

| Ruolo | Capacità |
|---|---|
| Account base | Preferiti, domande e avvisi salvati, propri ticket e Protezione |
| Paziente verificato | Dati sintetici associati, documenti propri, deleghe con scadenza/revoca, audit consultazioni |
| Medico verificato | Ticket assegnati; accesso straordinario sintetico motivato e tracciato, valido 30 minuti |
| Revisore | Scrivania regolatoria, decisione su bozze di altro autore, analista SQL su aggregati |
| Amministratore | Inviti, assegnazioni, recupero assistito e attivazione/revoca del profilo vocale |

Le sessioni durano al massimo otto ore, massimo cinque per account. La sezione Protezione consente revoca delle altre sessioni e cambio password. Il recupero password richiede un codice consegnato privatamente dopo verifica dell’identità; non è collegato a un invio email automatico. Se è attivo MFA, il recupero password non lo disabilita.

## Deleghe: due account collegati

Nella sezione Deleghe il destinatario genera un codice valido 15 minuti e lo condivide privatamente con il paziente insieme all’email. Il paziente conferma dal proprio account con email, codice e durata da 1 a 90 giorni; massimo venti deleghe attive. L’email di un account base è autodichiarata: il codice dimostra controllo dell’account, non identità legale o verifica della casella. Confermare direttamente con la persona prima di condividere.

Il codice è monouso, memorizzato soltanto come hash, non incluso nell’URL o nell’audit. Nuova generazione e annullamento toccano soltanto codici non usati e non revocano deleghe già create. Il paziente revoca una delega con effetto sulle richieste successive. Le deleghe storiche senza collegamento sono visibili ma non permettono letture: ricrearle usando un nuovo codice. Nessuna email viene inviata automaticamente.

Il controllo MFA resta obbligatorio per amministratori, revisori e medici anche in una consultazione tramite delega. Un codice perso o scaduto si rigenera; non recuperare il valore da database o log. Per conflitti di registrazione/identità non consegnare un account preesistente in base alla sola email: serve verifica del referente e dei dati già associati.

## AI e budget

Qwen locale è il percorso primario. Il fallback GPT è una scelta esplicita per domanda e riceve esclusivamente termini del vocabolario pubblico e nomi di principi presenti nel dataset, non il testo originale, cartelle o documenti. Le date validate si applicano localmente.

Il 12 novembre Antonio ha autorizzato **5 USD/mese con blocco rigido**, massimo dieci tentativi al giorno. Il progetto OpenAI Health ha il limite di 5 USD con enforcement attivo e consente soltanto `gpt-5.4-mini-2026-03-17`. Il provider documenta che l’applicazione del blocco non è istantanea: [documentazione ufficiale](https://developers.openai.com/api/docs/guides/spend-limits).

Il backend aggiunge una prenotazione conservativa di **0,02 USD per tentativo**, eseguita sotto lock Oracle prima della chiamata, senza rimborsi automatici su errori. Con un budget di cinque dollari si autorizzano al massimo 250 tentativi mensili attraverso questo backend. Non è la fattura: è un margine protettivo calcolato sul solo modello fissato, massimo 16.000 byte di payload e 800 token di uscita. Cambiare modello, prezzi o limiti richiede ricalcolo e test. Non aumentare il budget senza una nuova decisione di Antonio.

Configurazione attiva: `HEALTH_GPT_DAILY_CALLS=10`, `HEALTH_GPT_MONTHLY_MICRO_USD=5000000`. Con budget mensile assente/zero il fallback resta disabilitato. Una chiave scaduta o il limite del provider produce indisponibilità gestita; filtri e ricerca restano utilizzabili.

La chiave beta è dedicata, con permessi Responses Write e scadenza di 30 giorni dalla creazione. Prima della scadenza: creare nuova chiave con gli stessi vincoli, conservarla privatamente, aggiornare solo l’ambiente del servizio Atlante del farmaco, verificare una richiesta minimizzata e revocare la precedente. Mai inserire chiavi in chat, frontend, Git, report o archivio Teams. Non riutilizzare chiavi di altri progetti.

## Analista SQL

La scrivania offre anteprima e conferma prima di eseguire SQL locale generato dall’AI. Account Oracle `health_analyst` con soli CREATE SESSION e SELECT su `ha_spesa`, `ha_conformita`, `ha_centri`; nessun accesso a cartelle, account o tabelle cliniche. Il validatore usa AST Oracle, esclude join/sottoquery/CTE e funzioni non consentite, trasforma i valori in bind e impone righe e timeout. Il modello può comunque fraintendere la domanda: controllare SQL, filtri e risultato. I controlli aggiunti su raggruppamento esplicito e mesi intercettano casi noti, non dimostrano correttezza generale.

## Voce

Worker con identità dinamica distinta, rete disabilitata, Qwen3-TTS 1.7B Base su CPU e socket privato 0600. La chiave di firma dei ticket è solo API e distinta dall’autenticazione interna. Limite 16 GB RAM, quattro CPU e una sintesi alla volta. Modello e riferimento sono fissati per hash/revisione, caricati offline; l’uscita corrente non viene accelerata o corretta con filtri audio. La prova dal sito è riuscita, con circa 68,5 s di TTS a modello già caricato: qualità e latenza restano grandezze distinte. L’utente ha valutato il campione 1.7B più vicino alla voce desiderata, senza dichiararlo perfetto. Consentire soltanto sintesi di risposte firmate dal backend; profilazione e revoca amministratore sono tracciate. Disattivare il profilo blocca nuove consegne, comprese quelle in elaborazione, ma non cancella file già scaricati. Il vecchio servizio TCP è disabilitato. Configurazione e recupero in deploy/VOICE.md. Non sovrascrivere `worker.env` perdendo i percorsi cache Numba/Hugging Face: la directory dell’ambiente Python è protetta in sola lettura.

Il consenso è stato dichiarato dall’utente per il professor Francesco Bonavolontà. I campioni sono sintetici; somiglianza e qualità devono essere valutate all’ascolto. Non dichiarare un addestramento personalizzato: il modello usa un riferimento vocale. La dettatura trascrive localmente e lascia correggere la domanda prima dell’invio. Non attivare il microfono senza azione e permesso della persona.

## Backup e recupero

È stata eseguita una prova Data Pump a SCN consistente e importata in uno schema distinto, bloccato e privo di accesso per le utenze web. Tutte le 43 tabelle della fotografia coincidono; il live non è stato sovrascritto. Dump e configurazioni Atlante del farmaco sono cifrati, verificati anche dopo decifratura e copiati fuori host con chiave separata. Il backup precede le ultime migrazioni: acquisire e ricollaudare una fotografia finale prima della release.

Questo non è ancora un servizio di backup periodico, PITR o failover automatico. RPO/RTO e retention restano obiettivi da approvare e misurare; controllare accesso alla chiave e disponibilità effettiva della copia fuori host. Un volume persistente non è un backup.

## Limiti da chiudere prima di dati sanitari reali

PDF fino a 5 MB/100 pagine: antivirus Atlante del farmaco aggiornato prima del parser isolato, rifiuto su indisponibilità, cifratura dopo i controlli e download come allegato. La prova dal sito è riuscita; configurazione e rollback in deploy/README.md. Non vengono archiviati in chiaro PDF in quarantena. Commit incerto può lasciare un file cifrato da riconciliare; il controllo di sicurezza non dimostra assenza di ogni exploit. Nessun connettore FSE/SPID/CIE reale. Worker voce, parser PDF e modello testuale sono isolati. Ollama Atlante del farmaco usa il gateway Unix privato descritto in deploy/LLM.md, senza porte host; la precedente11436 è chiusa. Audit append-only per il runtime non impedisce interventi del proprietario DB. I test automatici e i 100 agenti non sono un audit indipendente né una validazione clinica.

### Riscontri prima della decisione

Eseguire scripts/review_evidence_setup.py nell’ambiente di manutenzione dopo le estensioni precedenti. Applica07/08 e riconcilia i grant, compresa revoca DELETE sulla bozza padre e UPDATE/DELETE sulle attestazioni. Verificare i grant effettivi e i test di rifiuto: la sola riuscita del GRANT non revoca privilegi preesistenti. La scrivania richiede poi riscontri applicabili, seconda dichiarazione motivata e versione corrente. Non equivale ancora a pubblicazione. Procedura in deploy/REVIEW-EVIDENCE.md.
