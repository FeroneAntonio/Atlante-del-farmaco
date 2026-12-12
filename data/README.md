# Dati

La cartella catalog raccoglie snapshot pubblici elaborati per la ricerca istituzionale e farmaceutica. Provenienza e limiti sono descritti in [dossier](../docs/presentazione/DOSSIER.md) e nelle schede delle fonti del catalogo. I percorsi di ritiro associano confezioni AIC a sportelli con fonte. Una relazione con uno sportello non contiene un dato di magazzino.

Per riprodurre Oracle con il dataset del corso, prendere l’archivio Health.zip consegnato dal docente ed eseguire dalla radice:

    python scripts/manage.py prepare --archive /percorso/Health.zip
    python scripts/manage.py profile

Il comando prepara data/materiali con i 17 CSV e i documenti necessari. Quella cartella è ignorata da Git. Non aggiungere credenziali, dump, fascicoli, audio di riferimento o log privati.
