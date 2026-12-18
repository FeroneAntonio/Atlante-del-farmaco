# Schema concettuale dell’Atlante del farmaco

Il diagramma sul sito parte da `schema-er-originale.erdplus`, disegnato da Antonio Ferone. L’originale non contiene cardinalità. Sono preservati i 19 nomi delle entità, le 25 relazioni, i loro 50 collegamenti e la disposizione di partenza. Le coppie `(min,max)` sono annotazioni introdotte nella rappresentazione web.

Le cardinalità contano quante volte **un’istanza dell’entità accanto alla label** partecipa alla relazione. Per esempio, un paziente può seguire zero o più piani, e un piano riguarda esattamente un paziente. Lo schema è concettuale. Il DDL in `sql/01_ddl.sql` contiene anche tabelle tecniche, vincoli e dettagli fisici.

- `farmaco` distingue, nella traduzione fisica, `medicinale` (confezioni, UE, determina) e `principio_attivo` (indicazioni).
- `ambito_aifa` corrisponde principalmente a `determina_farmaco`. Il suo eventuale legame con un’indicazione è una scelta concettuale, senza FK diretta nel DDL. La label `(0,1)` ammette un ambito generale.
- `atto_regionale`, `determina_aifa`, `registro_aifa`, `autorizzazione_regionale`, `piano_terapeutico` e `visita_followup` corrispondono ad `atto`, `determina`, `registro`, `autorizzazione`, `piano` e `visita`.
- `atto_regionale` partecipa anche alla relazione ricorsiva diretta `ATTO_RELAZIONE`. Ogni riga collega un atto successore a un atto precedente mediante due FK verso `ATTO.ID`. Un atto può comparire da zero a molte volte in entrambi i ruoli. I tipi sono `RICHIAMA` e `SOSTITUISCE`. Una sostituzione completa chiude le precedenti autorizzazioni efficaci al giorno prima del subentro. Il vincolo `atto_id <> precedente_id` esclude il collegamento diretto dell’atto con sé stesso.
- `farmacia` è un’entità concettuale. Il DDL conserva il nome della farmacia come attributo obbligatorio dell’erogazione.
- I due legami con il registro coinvolgono le tabelle `abilitazione_registro` e `medico_registro`. I riferimenti non riconciliati a strutture o prescrizioni rimangono opzionali per conservare lo storico.
- Il minimo zero sul lato padre indica che l’appartenenza di un figlio non implica, da sola, la presenza obbligatoria di almeno un figlio per ogni padre.

La pagina presenta due percorsi commentati e l’elenco ricercabile delle 28 tabelle della traccia con PK e FK. Il download SQL riproduce byte per byte il DDL del progetto. Le estensioni del portale sono documentate nelle migrazioni separate.

Per rigenerare SVG, DDL scaricabile e pagina testuale dalla radice del repository:

```sh
python3 scripts/render_erd.py docs/schema-er-originale.erdplus docs/schema-er.template.html health/static
```

`INDICAZIONE` ha anche una chiave univoca `(codice, principio_id)`. Le FK composte in `PIANO` e `AUTORIZZAZIONE` richiedono la stessa coppia e rendono esplicito il legame concettuale. Le FK singole documentano i riferimenti già presenti nel DDL.
