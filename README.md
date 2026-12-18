# Atlante del farmaco · Progetto di Basi di Dati

<img src="health/static/mark.svg" width="64" height="64" alt="Logo di Atlante del farmaco">

**Gruppo Neltharion · A.A. 2026/2027**
Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello

L’Atlante del farmaco collega gli atti regolatori dei farmaci innovativi alle autorizzazioni delle strutture campane e ai dati clinici sintetici della traccia. **Quali strutture possono prescrivere un farmaco per una certa indicazione, a una data precisa, e quale atto lo documenta?**

[Relazione sintetica](relazione.pdf) · [Relazione dettagliata](relazione-dettagliata.pdf) · [Copione con la regia delle slide](docs/presentazione/Atlante-del-farmaco-copione-cinque-voci.pdf) · [Traccia originale](docs/traccia-originale.pdf) · [Sito del progetto](https://health.rowtech.it/)

## Dove trovare i materiali

| Area | Punto di ingresso |
|---|---|
| **SQL** | [Tabelle, caricamento, PL/SQL, viste e query](sql/README.md) |
| **Relazione** | [Sintetica, 5 pagine](relazione.pdf) · [Dettagliata, 29 pagine](relazione-dettagliata.pdf) · [Dizionario SQL e API](docs/relazione/APPENDICI-SQL.md) |
| **Codice e dashboard** | [API FastAPI](health/main.py) · [Frontend](health/static/) · [ETL dei CSV](health/import_data.py) · [Query delle dashboard](health/queries.py) |
| **Orale e demo** | [Regia e materiali](docs/presentazione/README.md) · [Schema E-R](https://health.rowtech.it/schema-er) · [Cabozantinib, IND0019](https://health.rowtech.it/percorsi?indicazione=IND0019) |
| **Verifiche** | [Confronti e piani Oracle](docs/verifica-sql/README.md) · [Ripristino Data Pump](deploy/RECOVERY.md) · [Test](tests/) |
| **Estensioni** | [Assistente](assistente/) · [Monitor Farmacie](health/pharmacy_worker.py) · [Chiamate](deploy/PHONE.md) |

Il [dossier tecnico](docs/README.md) raccoglie i dettagli del modello, del data warehouse, dell’operatività e delle prove. Il browser usa HTML, CSS e JavaScript. Apache serve le pagine e inoltra le richieste API a FastAPI tramite Uvicorn. Python usa python-oracledb per interrogare Oracle.

## Ricostruire il progetto

Usare Python 3.11+ e un’istanza Oracle dedicata alla prova, con uno schema inizialmente vuoto. Il file Compose avvia Oracle in locale.

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.lock
    pip install --no-deps -e .
    python scripts/manage.py prepare --archive /percorso/Health.zip
    python scripts/manage.py profile
    python scripts/setup.py env
    docker compose --env-file .env up -d oracle
    docker compose --env-file .env ps

Dopo che Oracle è pronto, creare le utenze e installare il nucleo.

    python scripts/setup.py users
    python scripts/manage.py init
    python scripts/manage.py install
    python scripts/setup.py read-grants
    python scripts/manage.py verify
    HEALTH_COURSE_LOCAL_ANALYTICS=1 uvicorn health.main:app --host 127.0.0.1 --port 8000

Il runner installa in sequenza **DDL → caricamento → package → trigger → viste**. Aprire [Analisi in locale](http://127.0.0.1:8000/analisi). Per il sito e il catalogo senza Oracle, avviare soltanto Uvicorn e aprire la [Home](http://127.0.0.1:8000).

## Consegna

La consegna originale per l’appello del 17 dicembre era **gruppo_Neltharion_Health.zip**. La [guida alla consegna](docs/ESAME.md) spiega dove trovare sql/, il codice delle dashboard, la relazione PDF e l’assistente facoltativo. I [materiali del docente](data/README.md) vanno estratti in locale prima di preparare lo ZIP.

Il codice e la documentazione originali dell’Atlante del farmaco sono distribuiti con [licenza MIT](LICENSE). Dati, font e altri materiali di terze parti seguono le condizioni delle rispettive fonti.
