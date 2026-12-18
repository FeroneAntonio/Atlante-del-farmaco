"""Brevi risposte vocali sulle stesse fonti pubbliche del sito."""
from datetime import datetime
from functools import lru_cache
import json
import re
import unicodedata

from health import catalog, medicine_path, pharmacies, pharmacy_store
from health.config import ROOT

PICKUP = re.compile(r'\b(?:ritir\w*|punt[oi] (?:di )?ritiro|dove (?:trovo|reperire|comprare)|'
                    r'in quale farmacia (?:trovo|posso trovare))\s+(?:(?:il|lo|la|per|di) |l\x27)?(.+)$')
STOCK = re.compile(r'\b(?:disponibilit[aà]|giacenza|in stock|è disponibile)\s+(?:(?:del|della|di|per|il|la) |l\x27)?(.+)$')
PACKAGE = re.compile(r'\b(?:confezion[ei]|codic[ei] aic|catalogo(?: del farmaco)?)\s+'
                     r'(?:(?:sono disponibili|ci sono) )?(?:(?:di|per|del|della) )?(.+)$')
PHARMACY = re.compile(r'\b(?:farmacie|farmacia) (?:ci sono |si trovano )?(?:a|di|nel comune di) (.+)$')
RESEARCH = re.compile(r'\b(?:studi?|ricerca|sperimentazion[ei]|trial) (?:clinic[ioa] |attivi )?'
                      r'(?:(?:ci sono|risultano|esistono) )?'
                      r'(?:su|sul|sulla|per|di|del|sull\x27)\s*(.+)$')
PATH = re.compile(r'\b(percorso regolatorio|percorso|indicazion[ei]|'
                  r'determin[ae] aifa|gazzetta ufficiale|atti regionali|registro aifa)\s+(?:terapeutic[aehe]+ )?'
                  r'(?:(?:ci sono|sono previste|è previsto) )?(?:per|di|del|della|su|sul) (.+)$')
CENTER = re.compile(r'\b(?:dove si trova|indirizzo (?:del|di)|telefono (?:del|di)|'
                    r'(?:centri|ospedali|strutture) (?:sanitari[ei] )?(?:ci sono )?(?:a|di|in)) '
                    r"(?:(?:il|lo|la|l')\s*)?(.+)$")
AIC = re.compile(r'\b[0-9]{9}\b')
NCT = re.compile(r'\bnct\s*[0-9]{8}\b')
PLACE = re.compile(r'^(.+) (?:a|nel comune di) ([a-zàèéìòù][a-zàèéìòù\x27 -]+)$')


def matches_text(fragment, text):
    return fragment.casefold() in text.casefold()


def lookup_terms(value):
    aic = AIC.search(value)
    place = PLACE.fullmatch(value)
    if aic:
        return aic[0], place[2] if place else ''
    return (place[1].strip(), place[2]) if place else (value.strip(), '')


def three(values):
    return ', '.join(list(dict.fromkeys(value for value in values if value))[:3])


def dated(value):
    if isinstance(value, datetime):
        return value.date()
    return value


def reference(value):
    return value.strftime('%d/%m/%Y') if value else 'data non indicata'


def pickup_or_stock(value, stock):
    term, place = lookup_terms(value)
    if len(term) < 2:
        return 'Mi dica il nome del farmaco o il codice AIC della confezione.'
    products = pharmacies.products(q=term[:100])
    if not products:
        return 'Non risulta una confezione con questo nome nel catalogo pubblico dell’Atlante del farmaco. Può dirmi il codice AIC?'
    if len({row['principio'].casefold() for row in products}) > 1:
        return 'Il nome corrisponde a più principi attivi. Per scegliere la confezione mi dica il codice AIC.'
    name = products[0]['nome']
    if stock:
        if len(products) != 1:
            return f'Per {name} ci sono più confezioni. Mi dica il codice AIC per controllare le segnalazioni di disponibilità.'
        if pharmacies.use_oracle():
            rows = pharmacy_store.database.query(pharmacy_store.QUERY_STOCK, {'aic': products[0]['aic']})
            sites = three(row['nome_fonte'] for row in rows
                          if row['fresco'] and row['esito'] in {'confermato', 'disponibile'}
                          and (not place or matches_text(place, row['indirizzo_fonte'] or '')))
            if sites:
                return f'Per la confezione richiesta di {name} l’Atlante del farmaco ha riscontri recenti da {sites}. Confermi la disponibilità con la sede prima di recarsi.'
        return f'Per quella confezione di {name} l’Atlante del farmaco non ha una segnalazione recente di disponibilità al banco.'
    names = three(
        f"{site['nome']}, {site['comune']}" if site['comune'] else site['nome']
        for product in products for path in pharmacies.pickup_paths(product['aic']) for site in path['sedi']
        if not place or matches_text(place, site['comune'] or '')
    )
    if not names:
        where = f' a {place}' if place else ''
        return f'Per {name} l’Atlante del farmaco non ha un punto di ritiro documentato{where}. Può provare con il codice AIC esatto.'
    qualifier = 'Tra i punti di ritiro documentati per le confezioni corrispondenti' if len(products) > 1 else 'Tra i punti di ritiro documentati'
    return f'{qualifier} di {name}: {names}. Il punto di ritiro non è una conferma di scorta.'


def package_answer(value):
    term, _ = lookup_terms(value)
    products = pharmacies.products(q=term[:100])
    if not products:
        return 'Non risulta una confezione corrispondente nel catalogo pubblico dell’Atlante del farmaco.'
    compact = three(f"{row['nome']}, AIC {' '.join(row['aic'])}" for row in products[:2])
    return f'Nel catalogo dell’Atlante del farmaco ho trovato: {compact}. Per cercare un punto di ritiro mi dica il codice AIC.'


def pharmacies_in(place):
    if pharmacies.use_oracle():
        rows = pharmacy_store.database.query("""
            SELECT nome, comune, indirizzo FROM health.hf_sede
            WHERE LOWER(comune) = :place ORDER BY nome FETCH FIRST 3 ROWS ONLY
        """, {'place': place})
    else:
        rows = [row for row in pharmacies.directory()['sedi'] if row['comune'].casefold() == place][:3]
    if not rows:
        return f'Non trovo farmacie a {place} nell’elenco pubblico dell’Atlante del farmaco. Provi con il nome del comune.'
    return f"Tra le farmacie dell’elenco dell’Atlante del farmaco a {rows[0]['comune']}: " + three(row['nome'] for row in rows) + '.'


def structures(term):
    data = catalog.centers(q=term[:100], limit=3)
    if not data['items']:
        return 'Il censimento consultabile sull’Atlante del farmaco non contiene una sede di ricovero con quel nome o comune.'
    items = data['items']
    if len(items) == 1 and items[0].get('address'):
        row = items[0]
        return f"Nel censimento del sito risulta {row['site_name']}, {row['address']}, {row['municipality']}."
    return 'Tra le strutture del censimento dell’Atlante del farmaco: ' + three(f"{row['site_name']}, {row['municipality']}" for row in items) + '.'


def regulatory(topic, term, database, on_date):
    rows = medicine_path.search(database, term[:160], 0)['indicazioni']
    if not rows:
        return 'Non trovo un percorso corrispondente nell’archivio pubblico dell’Atlante del farmaco. Può indicare il principio attivo o il codice IND?'
    principles = list(dict.fromkeys(row['principio'] for row in rows))
    if len(principles) > 1:
        return f"Ho trovato diversi principi attivi, tra cui {three(principles)}. Quale le interessa?"
    principle = principles[0]
    if topic.startswith('indicazion'):
        titles = three(row['area'] for row in rows)
        codes = ', '.join(row['codice'] for row in rows[:3])
        return f"Per {principle}, l’Atlante del farmaco documenta indicazioni nell’area {titles}. Tra i codici di riferimento: {codes}."
    if topic in {'atti regionali', 'registro aifa'} and len(rows) > 1:
        return f"Per {principle} ho trovato più indicazioni, tra cui {', '.join(row['codice'] for row in rows[:3])}. Quale codice vuole consultare?"
    result = medicine_path.detail(database, rows[0]['codice'], on_date)
    if not result:
        return 'Il percorso trovato non contiene un dettaglio consultabile.'
    if topic == 'registro aifa':
        registry = result['indicazione'].get('registro_codice')
        if registry:
            return f"Per {principle}, indicazione {result['indicazione']['codice']}, l’Atlante del farmaco riporta il registro AIFA {registry}."
        return f"Per {principle}, indicazione {rows[0]['codice']}, l’Atlante del farmaco non riporta un codice di registro AIFA."
    if topic == 'atti regionali':
        acts = [r for r in result['regione'] if r['protocollo'] and (not on_date or (
            r['data_atto'] and dated(r['data_atto']) <= on_date
        ))]
        if acts:
            row = acts[0]
            return f"Per {principle}, indicazione {rows[0]['codice']}, l’atto regionale più recente nel risultato è il protocollo {row['protocollo']} del {reference(row['data_atto'])}."
        return 'Il percorso non contiene un atto regionale con protocollo per la ricerca richiesta.'
    italian = [r for r in result['italia'] if not on_date or (
        r['data_determina'] and dated(r['data_determina']) <= on_date
    )]
    if topic == 'gazzetta ufficiale':
        italian = [r for r in italian if r['gu_data']]
    if italian:
        row = italian[0]
        gazette = f" Gazzetta Ufficiale numero {row['gu_numero']} del {reference(row['gu_data'])}." if row['gu_data'] and row['gu_numero'] else ''
        return f"Per {principle}, l’Atlante del farmaco documenta la determina AIFA {row['numero']} del {reference(row['data_determina'])}.{gazette}"
    return f"Nel percorso dell’Atlante del farmaco per {principle} non trovo un atto AIFA corrispondente alla ricerca."


def fold(value):
    return ''.join(char for char in unicodedata.normalize('NFD', value.casefold()) if not unicodedata.combining(char))


@lru_cache(maxsize=1)
def trials():
    return json.loads((ROOT / 'health/static/sviluppo-studi.json').read_text(encoding='utf-8'))


def research(term):
    query = fold(term)
    records = trials()['molecole']
    for record in records:
        studies = record['studi']
        keywords = ' '.join([record['nome'], record['area'], *record['alias'],
                            *(label for study in studies for label in study['condizioni'])])
        ids = {study['id'].casefold(): study for study in studies}
        if query in ids:
            row = ids[query]
            labels = {'RECRUITING': 'in reclutamento', 'ACTIVE_NOT_RECRUITING': 'attivo senza reclutamento',
                      'COMPLETED': 'completato', 'NOT_YET_RECRUITING': 'reclutamento previsto',
                      'TERMINATED': 'terminato', 'SUSPENDED': 'sospeso', 'WITHDRAWN': 'ritirato'}
            return f"Nella selezione dell’Atlante del farmaco, lo studio {row['id']} riguarda {record['nome']} e risulta {labels.get(row['stato'], 'con stato consultabile nel registro')}."
        if query and all(word in fold(keywords) for word in query.split()):
            active = sum(study['stato'] == 'RECRUITING' for study in studies)
            return f"Per {record['nome']} la selezione dell’Atlante del farmaco da ClinicalTrials.gov contiene {len(studies)} studi, di cui {active} in reclutamento nell’estratto."
    return 'Non trovo quel nome nella selezione di studi pubblicata dall’Atlante del farmaco. Mi dica la molecola, la patologia o il codice NCT.'


def answer(question, database, on_date):
    if match := NCT.search(question):
        return research(''.join(match[0].split()))
    if match := RESEARCH.search(question):
        return research(match[1])
    if match := STOCK.search(question):
        return pickup_or_stock(match[1], stock=True)
    if match := PHARMACY.search(question):
        return pharmacies_in(match[1])
    if match := PICKUP.search(question):
        return pickup_or_stock(match[1], stock=False)
    if match := PACKAGE.search(question):
        return package_answer(match[1])
    if match := PATH.search(question):
        return regulatory(match[1], match[2], database, on_date)
    if match := CENTER.search(question):
        return structures(match[1])
    return None
