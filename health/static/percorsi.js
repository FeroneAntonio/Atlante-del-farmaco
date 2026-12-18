(() => {
  const get = id => document.getElementById(id);
  const term = get('path-term');
  const combo = get('path-combo');
  const panel = get('path-combo-panel');
  const suggestions = get('path-suggestions');
  const searchStatus = get('path-search-status');
  const resultList = get('path-results');
  const selectDate = get('path-date');
  const detail = get('path-detail');
  const groups = { tutto: 'Tutto', patologie: 'Patologie', principi: 'Principi attivi' };
  const provinces = { AV: 'Avellino', BN: 'Benevento', CE: 'Caserta', NA: 'Napoli', SA: 'Salerno' };
  const pageSize = 10;
  let suggestionRequest;
  let suggestionTimer;
  let detailRequest;
  let searchRequest;
  let suggested = [];
  let activeIndex = -1;
  let suggestionGroup = 'tutto';
  let suggestionOffset = 0;
  let searchState;

  function node(tag, value) {
    const item = document.createElement(tag);
    if (value !== undefined) item.textContent = value;
    return item;
  }

  function address(code, date) {
    const query = new URLSearchParams({ indicazione: code });
    if (date) query.set('al', date);
    return `/percorsi?${query}`;
  }

  function selected() {
    const query = new URLSearchParams(location.search);
    return { code: query.get('indicazione'), date: query.get('al') || '' };
  }

  async function json(url, request, body) {
    const options = { signal: request.signal };
    if (body) {
      options.method = 'POST';
      options.headers = { 'Content-Type': 'application/json' };
      options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    if (!response.ok) throw new Error(response.status === 404 ? 'Indicazione assente dai dati della traccia.' : 'Ricerca non disponibile. Riprova tra poco.');
    return response.json();
  }

  function searchCatalog(query, group, offset, request) {
    return json('/api/percorsi/cerca', request, { q: query, gruppo: group, offset });
  }

  const title = value => value ? value[0].toLocaleUpperCase('it-IT') + value.slice(1) : '';
  const day = value => value?.slice(0, 10);
  const hasDate = (value, snapshot) => !!day(value) && day(value) <= snapshot;
  const dateFormatter = new Intl.DateTimeFormat('it-IT', { dateStyle: 'long', timeZone: 'UTC' });
  const readableDate = value => value ? dateFormatter.format(new Date(`${day(value)}T00:00:00Z`)) : 'Data non indicata';
  const dateStatus = (value, snapshot) => `${readableDate(value)}${day(value) > snapshot ? ' · dopo la data scelta' : ''}`;
  const join = values => values.filter(Boolean).join(' · ');

  function filters(target, active, counts, change) {
    for (const [key, label] of Object.entries(groups)) {
      let button = target.querySelector(`button[data-group="${key}"]`);
      if (!button) {
        button = node('button');
        button.type = 'button';
        button.dataset.group = key;
        target.append(button);
      }
      button.textContent = `${label} (${counts[key]})`;
      button.setAttribute('aria-pressed', String(active === key));
      button.onclick = () => change(key);
    }
  }

  function activateOption(index) {
    activeIndex = index;
    [...suggestions.children].forEach((option, position) => {
      option.setAttribute('aria-selected', String(position === index));
    });
    if (index >= 0) {
      const option = suggestions.children[index];
      term.setAttribute('aria-activedescendant', option.id);
      option.scrollIntoView({ block: 'nearest' });
    } else term.removeAttribute('aria-activedescendant');
  }

  function closeSuggestions() {
    clearTimeout(suggestionTimer);
    suggestionRequest?.abort();
    panel.hidden = true;
    term.setAttribute('aria-expanded', 'false');
    activateOption(-1);
  }

  function renderSuggestions(data) {
    suggested = data.indicazioni;
    const options = suggested.map((item, index) => {
      const option = node('li');
      option.id = `path-option-${index}`;
      option.setAttribute('role', 'option');
      option.append(node('strong', title(item.principio)), node('small', join([item.area, item.codice, item.estratto])));
      option.addEventListener('mousedown', event => event.preventDefault());
      option.addEventListener('click', () => pick(item));
      option.addEventListener('mouseenter', () => activateOption(index));
      return option;
    });
    suggestions.replaceChildren(...options);
    activateOption(-1);
    filters(get('path-combo-filters'), suggestionGroup, data.conteggi, group => {
      suggestionGroup = group;
      suggest(0);
    });
    get('path-combo-empty').hidden = options.length > 0;
    get('path-combo-prev').disabled = suggestionOffset === 0;
    get('path-combo-next').disabled = suggestionOffset + pageSize >= data.totale;
    get('path-combo-range').textContent = `Risultati ${suggestionOffset + 1}–${Math.min(data.totale, suggestionOffset + pageSize)} di ${data.totale}`;
    get('path-combo-page').hidden = data.totale <= pageSize;
    panel.hidden = false;
    term.setAttribute('aria-expanded', 'true');
  }

  function suggest(offset = 0) {
    clearTimeout(suggestionTimer);
    suggestionRequest?.abort();
    if (term.value.trim().length < 2) return closeSuggestions();
    suggestionOffset = offset;
    const request = new AbortController();
    suggestionRequest = request;
    suggestionTimer = setTimeout(async () => {
      try {
        const data = await searchCatalog(term.value, suggestionGroup, offset, request);
        if (!request.signal.aborted) renderSuggestions(data);
      } catch {
        if (!request.signal.aborted) closeSuggestions();
      }
    }, 160);
  }

  async function search(query, group = 'tutto', offset = 0) {
    searchRequest?.abort();
    closeSuggestions();
    const request = new AbortController();
    searchRequest = request;
    searchStatus.textContent = 'Ricerca in corso…';
    get('path-more').hidden = true;
    try {
      const data = await searchCatalog(query, group, offset, request);
      if (request.signal.aborted) return;
      searchState = { query, group, offset: offset + data.indicazioni.length };
      const resultFilters = get('path-result-filters');
      filters(resultFilters, group, data.conteggi, next => search(query, next));
      resultFilters.hidden = false;
      get('path-example').hidden = true;
      searchStatus.textContent = `${data.totale} ${data.totale === 1 ? 'risultato' : 'risultati'} per «${query}»`;
      const entries = data.indicazioni.map(item => {
        const li = node('li');
        const link = node('a');
        const label = node('span');
        link.href = address(item.codice);
        link.dataset.code = item.codice;
        label.append(node('strong', title(item.principio)), node('small', join([item.area, item.codice, item.estratto])));
        const arrow = node('span', '→');
        arrow.setAttribute('aria-hidden', 'true');
        link.append(label, arrow);
        li.append(link);
        return li;
      });
      if (!offset) resultList.replaceChildren();
      resultList.append(...entries);
      get('path-more').hidden = searchState.offset >= data.totale;
    } catch (error) {
      if (!request.signal.aborted) searchStatus.textContent = error.message;
    }
  }

  function evidence(label, description) {
    const item = node('li');
    item.append(node('strong', label));
    if (description) item.append(node('p', description));
    return item;
  }

  function sourceCitation(row) {
    if (row.atto_id === 86 && row.protocollo === 'PG/2024/0097721') {
      return {
        page: 2,
        conditions: 'Per questa indicazione l’atto autorizza le U.O. di Oncologia aderenti a un GOM tiroide aziendale o interaziendale.',
        // A p. 2 l’atto elenca 19 sedi; la fonte regionale CSV ne riporta 16 e
        // una è senza codice struttura. Queste non risultano tra i centri sotto.
        listed: 19,
        unreconciled: [
          'A.O.U. Luigi Vanvitelli (Napoli): riga della fonte senza codice struttura',
          'ASL Napoli 2 Nord, PO Giugliano: assente nella fonte regionale',
          'ASL Caserta, PO Piedimonte: nella fonte è unito a PO Sessa Aurunca',
          'ASL Napoli 1, Osp. S.M. Loreto Nuovo: nella fonte è unito a Ospedale del Mare',
        ],
      };
    }
    return null;
  }

  function pdfLink(row) {
    const page = sourceCitation(row)?.page;
    const pdf = node('a', page ? `PDF originale · p. ${page} ↗` : 'PDF originale ↗');
    pdf.className = 'path-document';
    pdf.href = `/api/atti/${encodeURIComponent(row.atto_id)}/documento${page ? `#page=${page}` : ''}`;
    return pdf;
  }

  function renderStages(stages, snapshot) {
    const rail = get('path-stages');
    const content = get('path-evidence');
    const current = stages.findLastIndex(stage => stage.dates.some(date => hasDate(date, snapshot)));
    const states = stages.map((stage, index) => index === current ? 'current' : stage.dates.some(date => hasDate(date, snapshot))
      ? 'complete' : stage.dates.some(Boolean) ? 'future' : 'unknown');
    const descriptions = { current: 'Ultima tappa documentata alla data', complete: 'Documentata alla data', future: 'Successiva alla data', unknown: 'Data non documentata' };
    content.hidden = true;
    rail.replaceChildren(...stages.map((stage, index) => {
      const li = node('li');
      const state = states[index];
      li.className = 'path-stage';
      li.dataset.state = state;
      if (state === 'complete' && ['complete', 'current'].includes(states[index + 1])) li.dataset.joined = '';
      if (state === 'current') li.setAttribute('aria-current', 'step');
      const button = node('button');
      button.type = 'button';
      button.setAttribute('aria-controls', content.id);
      button.setAttribute('aria-expanded', 'false');
      button.setAttribute('aria-label', `${stage.label} · ${descriptions[state]}`);
      const marker = node('span', state === 'complete' ? '✓' : String(index + 1));
      marker.className = 'path-stage-mark';
      marker.setAttribute('aria-hidden', 'true');
      button.append(marker, node('span', stage.label));
      button.addEventListener('click', () => {
        const wasOpen = button.getAttribute('aria-expanded') === 'true';
        rail.querySelector('[aria-expanded="true"]')?.setAttribute('aria-expanded', 'false');
        content.hidden = wasOpen;
        if (wasOpen) return;
        button.setAttribute('aria-expanded', 'true');
        const list = node('ul');
        list.append(...stage.items());
        content.replaceChildren(node('strong', join([stage.label, descriptions[state]])), list.children.length ? list : node('p', 'Nessuna evidenza presente nei dati della traccia.'));
      });
      li.append(button);
      return li;
    }));
  }

  function renderChronology(acts, determinations, snapshot) {
    const linked = [...acts.values()].find(act => determinations.has(act.row.determina_id) && hasDate(act.row.data_atto, snapshot))
      || [...acts.values()].find(act => determinations.has(act.row.determina_id));
    const aifa = linked && determinations.get(linked.row.determina_id);
    const region = linked?.row;
    const timeline = [ ['Determina AIFA', aifa?.data_determina, aifa?.numero], ['Gazzetta Ufficiale', aifa?.gu_data, aifa?.gu_numero], ['Atto regionale', region?.data_atto, region?.protocollo] ];
    const current = timeline.findLastIndex(stop => hasDate(stop[1], snapshot));
    const timing = hasDate(aifa?.gu_data, snapshot) && hasDate(region?.data_atto, snapshot)
      ? (Date.parse(day(region.data_atto)) - Date.parse(day(aifa.gu_data))) / 86400000 : null;
    get('path-chronology-summary').textContent = timing === null ? 'Intervallo GU–Regione non determinabile alla data scelta.'
      : timing < 0 ? 'La data dell’atto precede la pubblicazione in GU nelle fonti importate.'
      : `${timing} ${timing === 1 ? 'giorno' : 'giorni'} tra la Gazzetta Ufficiale e l’atto regionale mostrato.`;
    get('path-dates').replaceChildren(...timeline.map(([label, date, code], index) => {
      const stop = node('li');
      stop.className = 'path-date';
      if (hasDate(date, snapshot)) stop.dataset.state = 'complete';
      if (index === current) stop.setAttribute('aria-current', 'step');
      if (hasDate(date, snapshot) && hasDate(timeline[index + 1]?.[1], snapshot)) stop.dataset.joined = '';
      stop.append(node('strong', label), node('span', join([dateStatus(date, snapshot), code])));
      return stop;
    }));
  }

  function renderBars(centers, data) {
    const counts = Object.fromEntries([...Object.keys(provinces), '?'].map(code => [code, 0]));
    for (const center of centers.values()) counts[Object.hasOwn(provinces, center.provincia) ? center.provincia : '?'] += 1;
    const max = Math.max(1, ...Object.values(counts));
    get('path-bars').replaceChildren(...Object.entries(counts).filter(([key, count]) => key !== '?' || count).map(([code, count]) => {
      const row = node('li');
      const bar = node('meter');
      bar.min = 0;
      bar.max = max;
      bar.value = count;
      bar.setAttribute('aria-hidden', 'true');
      row.append(node('span', provinces[code] || 'Provincia non indicata'), node('strong', String(count)), bar);
      return row;
    }));
    const unresolved = data.righe_efficaci_senza_codice;
    get('path-chart-note').textContent = `Codici struttura distinti con autorizzazione efficace al ${readableDate(data.al)}.${unresolved ? ` Righe efficaci con centro da riconciliare: ${unresolved}.` : ''}`;
  }

  function renderDetail(data) {
    const { indicazione, europa, italia, regione, al } = data;
    const outsideCoverage = al > day(data.riferimento);
    const datedActs = regione.filter(row => hasDate(row.data_atto, al));
    const hasMissingSources = regione.some(row => row.stato === 'efficace'
      && (!row.pdf || !row.protocollo || !row.struttura_codice || !hasDate(row.data_atto, al)));
    const hasUnknownDates = regione.some(row => !row.data_atto);
    const status = data.esito_regionale || (outsideCoverage || !regione.length || hasUnknownDates
      ? 'non_verificabile'
      : hasMissingSources ? 'parziale'
        : data.centri_efficaci ? 'documentato' : 'nessun_centro_documentato');
    const name = title(indicazione.principio);
    get('path-area').textContent = join([indicazione.area, indicazione.codice, indicazione.registro_codice]);
    get('path-principle').textContent = get('path-crumb').textContent = get('path-ingredient-name').textContent = name;
    get('path-description').textContent = indicazione.descrizione;
    get('path-medicines').textContent = data.medicinali.map(row => row.medicinale).join(' · ') || 'Medicinale non indicato';
    const related = get('path-related');
    related.hidden = data.correlate.length < 2;
    related.replaceChildren(...data.correlate.map(item => {
      const link = node('a');
      link.href = address(item.codice, selected().date);
      link.dataset.code = item.codice;
      if (item.codice === indicazione.codice) link.setAttribute('aria-current', 'page');
      link.append(node('strong', join([item.area, item.codice])), node('small', item.estratto));
      return link;
    }));
    selectDate.value = al;
    document.title = `${name} · Percorsi · Atlante del farmaco`;
    const count = data.centri_efficaci;
    const statusTitles = {
      // Senza atti nei dati il limite non è la data: lo dice il titolo.
      non_verificabile: !outsideCoverage && !regione.length
        ? 'Nessun atto regionale nei dati della traccia'
        : 'Non verificabile per la data scelta',
      parziale: 'Verifica parziale delle autorizzazioni',
      documentato: `${count} ${count === 1 ? 'centro con autorizzazione documentata' : 'centri con autorizzazione documentata'}`,
      nessun_centro_documentato: 'Nessun centro documentato alla data scelta',
    };
    const limit = `Dati della traccia al ${readableDate(data.riferimento)}.`;
    let explanation = 'L’atto stabilisce le condizioni applicabili a ciascun centro.';
    if (outsideCoverage) explanation = 'La data richiesta supera il riferimento. Gli atti sotto sono consultabili come fonti storiche.';
    else if (!regione.length) explanation = 'Nessun atto regionale associato a questa indicazione nelle fonti della traccia.';
    else if (hasUnknownDates || status === 'parziale') explanation = 'Alcuni riscontri richiedono una verifica della data, del centro o del documento.';
    else if (!datedActs.length) explanation = 'Gli atti regionali associati sono successivi alla data richiesta.';
    else if (!count) explanation = 'Gli atti associati non documentano un centro efficace in questa data.';
    // Un atto che elenca più sedi di quelle riconosciute nei dati: il conteggio
    // non è l’elenco completo e la pagina lo dice accanto al numero.
    const incomplete = !outsideCoverage && datedActs.map(sourceCitation).find(citation => citation?.unreconciled?.length);
    if (incomplete && count) explanation = `L’atto elenca ${incomplete.listed} sedi: ${incomplete.unreconciled.length} non sono ancora riconciliate nei dati e non rientrano nel conteggio. ${explanation}`;
    get('path-status-title').textContent = statusTitles[status];
    get('path-status-head').dataset.tone = get('path-ingredient-badge').dataset.tone = status === 'documentato' ? 'ok' : 'warn';
    get('path-ingredient-badge').textContent = status === 'documentato' ? 'Atti regionali disponibili' : statusTitles[status];
    get('path-reference').textContent = `${limit} ${explanation}`;
    const determinations = new Map(italia.map(row => [row.determina_id, row]));
    const acts = new Map();
    const centers = new Map();
    const canShowCenters = status === 'documentato' || status === 'parziale';
    for (const row of regione) {
      if (!acts.has(row.atto_id)) acts.set(row.atto_id, { row, centers: [] });
      acts.get(row.atto_id).centers.push(row);
      if (!canShowCenters || row.stato !== 'efficace' || !row.struttura_codice
          || !row.pdf || !row.protocollo || !hasDate(row.data_atto, al)) continue;
      if (!centers.has(row.struttura_codice)) centers.set(row.struttura_codice, []);
      centers.get(row.struttura_codice).push(row);
    }
    const centerSources = [...centers.values()];
    const countableCenters = new Map([...centers].map(([code, rows]) => [code, rows[0]]));
    const actRows = [...acts.values()].map(item => item.row);
    const publications = [...determinations.values()].filter(row => row.gu_numero);
    renderStages([
      { label: 'Parere EMA', dates: europa.map(row => row.parere_data), items: () => europa.map(row => evidence(row.medicinale, join([row.procedura, dateStatus(row.parere_data, al), row.parere_esito]))) },
      { label: 'Decisione UE', dates: europa.map(row => row.decisione_data), items: () => europa.map(row => evidence(row.medicinale, join([row.procedura, dateStatus(row.decisione_data, al)]))) },
      { label: 'Determina AIFA', dates: italia.map(row => row.data_determina), items: () => italia.map(row => evidence(join([row.medicinale, row.numero]), join([dateStatus(row.data_determina, al), row.tipo, row.esito]))) },
      { label: 'Gazzetta Ufficiale', dates: publications.map(row => row.gu_data), items: () => publications.map(row => evidence(join([row.gu_serie, `n. ${row.gu_numero}`]), join([dateStatus(row.gu_data, al), row.numero]))) },
      { label: 'Atto regionale', dates: actRows.map(row => row.data_atto), items: () => actRows.map(row => {
        const item = evidence(row.protocollo || 'Atto senza protocollo', join([dateStatus(row.data_atto, al), row.tipo]));
        if (row.pdf) item.append(pdfLink(row));
        return item;
      }) },
      { label: 'Centri documentati', dates: centerSources.flatMap(rows => rows.map(row => row.data_inizio)), items: () => centerSources.map(rows => {
        const first = rows[0];
        const item = evidence(first.struttura || first.denominazione_fonte, first.comune);
        const sources = node('ul');
        for (const row of rows) {
          const citation = sourceCitation(row);
          const source = evidence(row.protocollo, citation?.conditions || 'Consulta l’atto per reparti e condizioni applicabili.');
          source.append(pdfLink(row));
          sources.append(source);
        }
        item.append(sources);
        return item;
      }) },
    ], al);
    renderChronology(acts, determinations, al);
    get('path-chart').hidden = !canShowCenters || !countableCenters.size;
    if (canShowCenters && countableCenters.size) renderBars(countableCenters, data);
    const states = { efficace: 'Efficace', conclusa: 'Conclusa', successiva: 'Successiva alla data scelta' };
    const documents = [...acts.values()].map(({ row, centers }) => {
      const act = node('details');
      act.className = 'path-act';
      act.append(node('summary', join([row.protocollo || 'Atto senza protocollo', dateStatus(row.data_atto, al)])));
      const aifa = determinations.get(row.determina_id);
      if (aifa?.numero) act.append(node('p', `Richiama la determina ${aifa.numero}`));
      if (row.pdf) act.append(pdfLink(row));
      const citation = sourceCitation(row);
      if (citation) act.append(node('p', `Condizioni · p. ${citation.page}. ${citation.conditions}`));
      if (citation?.unreconciled?.length) {
        // Paragrafo e non elenco: non deve confondersi con i centri riconosciuti.
        act.append(node('p', `Non riconciliate nei dati, ${citation.unreconciled.length} delle ${citation.listed} sedi dell’atto: ${citation.unreconciled.join('; ')}.`));
        act.append(node('p', `Centri riconosciuti nei dati (${centers.length}):`));
      }
      const intervals = node('ul');
      for (const center of centers) {
        const end = center.data_fine ? `fino al ${readableDate(center.data_fine)}` : 'fine non indicata';
        intervals.append(evidence(center.struttura || `${center.denominazione_fonte} (codice assente)`,
          join([outsideCoverage ? 'Riscontro storico' : states[center.stato],
            `dal ${readableDate(center.data_inizio)}`, end])));
      }
      act.append(intervals);
      return act;
    });
    get('path-acts').replaceChildren(...(documents.length ? documents : [node('p', 'Nessun atto regionale associato all’indicazione nei dati della traccia.')]));
  }

  async function route(focus = false) {
    detailRequest?.abort();
    const { code, date } = selected();
    const catalog = get('path-catalog');
    const report = get('path-report');
    catalog.hidden = !!code;
    report.hidden = !code;
    if (!code) {
      document.title = 'Patologie e principi attivi · Atlante del farmaco';
      if (focus || location.hash === '#cerca-catalogo') term.focus({ preventScroll: true });
      return;
    }
    const request = new AbortController();
    detailRequest = request;
    const status = get('path-detail-status');
    get('path-detail-return').hidden = true;
    detail.hidden = true;
    report.setAttribute('aria-busy', 'true');
    status.textContent = 'Caricamento delle evidenze…';
    try {
      const params = date ? `?${new URLSearchParams({ al: date })}` : '';
      const data = await json(`/api/percorsi/${encodeURIComponent(code)}${params}`, request);
      if (request.signal.aborted) return;
      renderDetail(data);
      status.textContent = '';
      detail.hidden = false;
      if (focus) get('path-principle').focus({ preventScroll: true });
    } catch (error) {
      if (request.signal.aborted) return;
      status.textContent = error.message;
      get('path-detail-return').hidden = false;
    } finally {
      if (!request.signal.aborted) report.setAttribute('aria-busy', 'false');
    }
  }

  function navigate(url) {
    closeSuggestions();
    history.pushState(null, '', url);
    window.scrollTo(0, 0);
    route(true);
  }

  function pick(item) {
    term.value = title(item.principio);
    navigate(address(item.codice));
  }

  term.addEventListener('input', () => suggest());
  term.addEventListener('focus', () => suggest());
  term.addEventListener('keydown', event => {
    if (event.key === 'Escape') return closeSuggestions();
    if (panel.hidden || !suggested.length) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const direction = event.key === 'ArrowDown' ? 1 : -1;
      const next = activeIndex < 0 && direction < 0 ? suggested.length - 1 : (activeIndex + direction + suggested.length) % suggested.length;
      activateOption(next);
    } else if (event.key === 'Enter' && activeIndex >= 0) {
      event.preventDefault();
      pick(suggested[activeIndex]);
    }
  });
  combo.addEventListener('focusout', event => {
    if (!combo.contains(event.relatedTarget)) closeSuggestions();
  });
  get('path-combo-prev').addEventListener('click', () => suggest(suggestionOffset - pageSize));
  get('path-combo-next').addEventListener('click', () => suggest(suggestionOffset + pageSize));
  get('path-search').addEventListener('submit', event => {
    event.preventDefault();
    if (term.value.trim()) search(term.value.trim());
  });
  get('path-more').addEventListener('click', () => search(searchState.query, searchState.group, searchState.offset));
  get('percorsi').addEventListener('click', event => {
    const link = event.target.closest('a[data-code], a[data-catalog], #path-example a');
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(link.getAttribute('href'));
  });
  get('path-date-form').addEventListener('submit', event => {
    event.preventDefault();
    const { code } = selected();
    if (code) navigate(address(code, selectDate.value));
  });
  window.addEventListener('popstate', () => route());
  route();
})();
