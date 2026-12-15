# Chiamate in ingresso · Health

L’integrazione usa lo stesso schema di configurazione Twilio Voice già adottato da Row Tech. Non avvia chiamate in uscita. Riutilizza la classificazione e le query pubbliche di Health. Un turno telefonico risponde sulle autorizzazioni per principio attivo. I percorsi di ritiro, il portale e le analisi personali restano consultabili nei rispettivi canali web.

## Configurazione

Inserire i valori nell’ambiente privato di Health utilizzando il canale sicuro già previsto e il numero Voice verificato per questo progetto. Le variabili esistenti sono `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` e `TWILIO_VOICE_FROM`, con supporto per `TWILIO_FROM`. Il token del conto serve a verificare la firma dei webhook. La chiave REST usata per l’invio di altre chiamate non lo sostituisce. La pubblicazione del codice lascia la funzione disattivata finché `HEALTH_INBOUND_PHONE=1` e la configurazione sono presenti. Il core gira senza il pacchetto Twilio. Per attivare il canale installare l’estensione opzionale da `requirements-phone.lock` nell’ambiente API e usare `HEALTH_PUBLIC_ORIGIN=https://health.rowtech.it`.

Il webhook Voice in ingresso usa `POST https://health.rowtech.it/api/phone/incoming`. Verificare prima a cosa è già associato il numero e conservare la configurazione di ingresso precedente per il ripristino. L’applicazione valida la firma con l’SDK Twilio, controlla il conto e il destinatario atteso, legge la scelta da tastiera e quindi abilita la raccolta del parlato. La callback di risposta deve includere un’autorizzazione temporanea legata al CallSid. Il limite per chiamata e quello globale sono applicati per processo, coerentemente con il rate limiter web.

## Flusso e confini

1. Il messaggio iniziale identifica il servizio come automatico, spiega che il parlato è trascritto dal servizio telefonico e invita a escludere dati personali e clinici. Il tasto 1 passa alla domanda vocale.
2. Una domanda di autorizzazione semplice raggiunge la query Oracle predefinita. Il nome o il refuso si confrontano con il catalogo. Il fallback locale interpreta le domande pertinenti che non corrispondono al percorso diretto, con un timeout breve. Il ramo telefonico esclude il fallback GPT esterno.
3. Health invia al provider il testo breve composto da risultati pubblici verificabili o un messaggio di chiarimento. La chiamata termina dopo la risposta e Health non salva l’audio o la trascrizione. Provider, impostazioni di trattamento e metadati telefonici si verificano separatamente prima dell’uso reale. Il numero chiamante non autentica un profilo Health.

## Collaudo

I test simulano le callback firmate e verificano l’esito di firma errata, tasto diverso da 1, autorizzazione mancante, doppio invio, data in italiano, accesso alle sole query pubbliche e messaggi fuori ambito. Verificare dal telefono, su un destinatario di prova autorizzato, tempo dopo fine frase, correttezza dei nomi e resa audio. Il tempo dipende da rete telefonica, trascrizione del fornitore, query e sintesi. La prova locale con callback non misura il tempo udito al telefono.

Riferimenti tecnici. [Webhook firmati](https://www.twilio.com/docs/usage/security), [raccolta della voce e dei tasti](https://www.twilio.com/docs/voice/twiml/gather).
