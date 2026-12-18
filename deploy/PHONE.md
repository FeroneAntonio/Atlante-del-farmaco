# Chiamate in ingresso · Atlante del farmaco

L’integrazione usa lo stesso schema di configurazione Twilio Voice già adottato da Row Tech. Non avvia chiamate in uscita. Riutilizza la classificazione e le query pubbliche dell’Atlante del farmaco. La chiamata consente fino a tre turni di consultazione in lettura delle fonti pubbliche del sito. Il portale personale e le analisi riservate richiedono l’accesso web appropriato.

## Configurazione

Inserire i valori nell’ambiente privato dell’Atlante del farmaco utilizzando il canale sicuro già previsto e il numero Voice verificato per questo progetto. Le variabili esistenti sono `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` e `TWILIO_VOICE_FROM`, con supporto per `TWILIO_FROM`. Il token del conto serve a verificare la firma dei webhook. La chiave REST usata per l’invio di altre chiamate non lo sostituisce. La pubblicazione del codice lascia la funzione disattivata finché `HEALTH_INBOUND_PHONE=1` e la configurazione sono presenti. Il core gira senza il pacchetto Twilio. Per attivare il canale installare l’estensione opzionale da `requirements-phone.lock` nell’ambiente API e usare `HEALTH_PUBLIC_ORIGIN=https://health.rowtech.it`.

Il webhook Voice in ingresso usa `POST https://health.rowtech.it/api/phone/incoming`. Verificare prima a cosa è già associato il numero e conservare la configurazione di ingresso precedente per il ripristino. L’applicazione valida la firma con l’SDK Twilio, controlla il conto e il destinatario atteso, apre la raccolta del parlato direttamente dopo il saluto. La callback di risposta deve includere un’autorizzazione temporanea legata al CallSid e al numero del turno. Il limite per chiamata e quello globale sono applicati per processo, coerentemente con il rate limiter web.

## Flusso e confini

1. Il messaggio iniziale identifica il servizio come automatico, spiega che il parlato è trascritto dal servizio telefonico e invita a escludere dati personali e clinici. La domanda vocale parte senza tastiera.
2. L’assistente usa le query pubbliche di Oracle per le autorizzazioni, le confezioni, le farmacie, le strutture e il percorso regolatorio. Usa le fonti pubblicate dall’Atlante del farmaco per i punti di ritiro e l’estratto degli studi. Verifica le segnalazioni di disponibilità già salvate senza avviare ricerche esterne. Capisce anche una data pronunciata come «il primo gennaio duemilaventiquattro». Per una data non leggibile chiede di ripeterla. Il fallback locale interpreta domande pertinenti fuori dallo schema diretto con un timeout breve. Il ramo telefonico esclude il fallback GPT esterno.
3. Atlante del farmaco invia al provider il testo breve composto da risultati pubblici verificabili o un messaggio di chiarimento. Dopo la risposta Atlante del farmaco chiede se l’utente vuole sapere altro. Un rifiuto, il silenzio o il limite di tre turni chiudono la chiamata. Atlante del farmaco non salva l’audio o la trascrizione. Provider, impostazioni di trattamento e metadati telefonici si verificano separatamente prima dell’uso reale. Il numero chiamante non autentica un profilo Atlante del farmaco.

## Sintesi telefonica

Il profilo in uso nella demo pubblica è Luca - Warm Italian Narrator, servito con eleven_flash_v2_5. Per l’evoluzione del canale e le misure della callback su ivosidenib consultare il [capitolo 18 della relazione](../docs/relazione/RELAZIONE.md#18--revisione-finale-e-verifica-telefonica).

Il profilo ElevenLabs autorizzato si configura con `HEALTH_ELEVEN_VOICE_ID` e `HEALTH_ELEVEN_API_KEY` nell’ambiente privato dell’Atlante del farmaco. Saluto, domanda di seguito, congedo e alcune risposte pubbliche già verificate si possono preparare in formato µ-law mono a 8 kHz. I file restano nella directory privata `phone-audio/<voice-id>`. Twilio li riproduce con URL firmati e a scadenza. La scelta della clip corrisponde al testo generato dai risultati Oracle effettivi. Se il testo cambia, Atlante del farmaco può sintetizzare la nuova risposta con un timeout breve e riusarla da una cache a dimensione limitata. A ElevenLabs va il testo della risposta pubblica da pronunciare. L’audio del chiamante e la trascrizione non sono inoltrati.

`HEALTH_PHONE_VOICE=Polly.Bianca-Neural` seleziona la voce Twilio di ripiego per Atlante del farmaco quando la clip ElevenLabs manca. Il sito web mantiene il proprio percorso vocale.

## Collaudo

I test simulano le callback firmate e verificano l’esito di firma errata, autorizzazione mancante, doppio invio, saluto diretto, continuazione e chiusura, data in italiano, accesso alle sole query pubbliche e messaggi fuori ambito. Verificare dal telefono, su un destinatario di prova autorizzato, tempo dopo fine frase, correttezza dei nomi e resa audio. Il tempo dipende da rete telefonica, trascrizione del fornitore, query e sintesi. La prova locale con callback non misura il tempo udito al telefono.

Riferimenti tecnici. [Webhook firmati](https://www.twilio.com/docs/usage/security), [raccolta della voce e dei tasti](https://www.twilio.com/docs/voice/twiml/gather).
