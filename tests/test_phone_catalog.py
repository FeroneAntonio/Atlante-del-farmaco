from datetime import date

from health import phone_catalog


def empty_oracle(*args):
    raise AssertionError('Query non prevista per questa fonte')


def test_phone_reads_documented_pickup_locations_via_product_lookup(monkeypatch):
    monkeypatch.setattr(phone_catalog.pharmacies, 'products', lambda *, q: [
        {'aic': '000000123', 'principio': q, 'nome': 'Medicinale'}])
    monkeypatch.setattr(phone_catalog.pharmacies, 'pickup_paths', lambda aic: [
        {'sedi': [{'nome': 'Farmacia ospedaliera', 'comune': 'Napoli'}]}])
    spoken = phone_catalog.answer('dove posso ritirare ivosidenib a napoli', empty_oracle, None)
    assert 'Farmacia ospedaliera, Napoli' in spoken and 'non è una conferma di scorta' in spoken


def test_phone_reads_stock_observations_without_triggering_a_refresh(monkeypatch):
    monkeypatch.setattr(phone_catalog.pharmacies, 'products', lambda *, q: [
        {'aic': q, 'principio': 'esempio', 'nome': 'Medicinale'}])
    monkeypatch.setattr(phone_catalog.pharmacies, 'use_oracle', lambda: True)
    def read(sql, binds):
        assert sql == phone_catalog.pharmacy_store.QUERY_STOCK
        assert binds == {'aic': '000000123'}
        return [
            {'nome_fonte': 'Fonte scaduta', 'fresco': 0, 'esito': 'confermato', 'indirizzo_fonte': 'Napoli'},
            {'nome_fonte': 'Farmacia pubblica', 'fresco': 1, 'esito': 'disponibile', 'indirizzo_fonte': 'Napoli'},
        ]
    monkeypatch.setattr(phone_catalog.pharmacy_store.database, 'query', read)
    spoken = phone_catalog.answer('disponibilità per aic 000000123', empty_oracle, None)
    assert 'Farmacia pubblica' in spoken and 'Fonte scaduta' not in spoken


def test_phone_reads_research_and_centers_from_public_sources(monkeypatch):
    research = {'molecole': [{'nome': 'tominersen', 'area': 'Huntington', 'alias': [],
                              'studi': [{'id': 'NCT12345678', 'stato': 'RECRUITING', 'condizioni': ['Huntington']}]}]}
    monkeypatch.setattr(phone_catalog, 'trials', lambda: research)
    monkeypatch.setattr(phone_catalog.catalog, 'centers', lambda **kwargs: {
        'items': [{'site_name': 'Cardarelli', 'address': 'Via Cardarelli', 'municipality': 'Napoli'}]})
    assert '1 in reclutamento' in phone_catalog.answer('quali studi clinici su tominersen', empty_oracle, None)
    assert 'Via Cardarelli' in phone_catalog.answer('dove si trova il cardarelli', empty_oracle, None)


def test_phone_reads_public_regulatory_sources_for_correct_period(monkeypatch):
    monkeypatch.setattr(phone_catalog.medicine_path, 'search', lambda *_: {
        'indicazioni': [{'principio': 'ivosidenib', 'codice': 'IND0100'}]})
    monkeypatch.setattr(phone_catalog.medicine_path, 'detail', lambda *_: {
        'italia': [{'numero': '99', 'data_determina': date(2026, 1, 25), 'gu_data': None, 'gu_numero': None},
                   {'numero': '5', 'data_determina': date(2024, 1, 25), 'gu_data': date(2024, 2, 1), 'gu_numero': '7'}]})
    spoken = phone_catalog.answer('quale determina aifa per ivosidenib', empty_oracle, date(2025, 1, 1))
    assert 'determina AIFA 5' in spoken and 'Gazzetta Ufficiale numero 7' in spoken and '99' not in spoken
