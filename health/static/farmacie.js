(() => {
  const get = id => document.getElementById(id);
  const form = get('farmaco-search'), choice = get('farmaco-package'), filter = get('farmacia-filter');
  const map = get('farmacia-map'), markers = get('pharmacy-markers');
  const googleHost = get('farmacia-google-map'), mapCredit = get('pharmacy-map-credit');
  const externalCheck = get('farmacia-live');
  const coverage = get('farmacia-copertura'), portals = get('farmacia-portali');
  const labels = new Map(), confirmations = new Map(), reports = new Map();
  const ns = 'http://www.w3.org/2000/svg';
  const extent = { x: 0, y: 0, width: 640, height: 410 };
  const bbox = { west: 13.65, east: 16.35, north: 41.65, south: 39.9 };
  let registry, origin, selected, request, stockRequest, stockTimer, googleMap, rows = [];
  let viewport = { ...extent }, offset = 0;
  let directorySelection;
  const size = 4;
  const value = input => input.normalize('NFD').replace(/\p{Diacritic}/gu, '').trim().toLowerCase();
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const anchor = (label, href) => { const link = node('a', label); link.href = href; return link; };
  const svg = (tag, attributes) => { const el = document.createElementNS(ns, tag); for (const [k,v] of Object.entries(attributes)) el.setAttribute(k, v); return el; };
  const it = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 });
  const when = date => new Intl.DateTimeFormat('it-IT', {dateStyle:'short',timeStyle:'short',timeZone:'Europe/Rome'}).format(new Date(date));
  const available = id => confirmations.has(id) || reports.has(id);
  const project = ([lat, lng]) => [(lng - bbox.west) * extent.width / (bbox.east - bbox.west), (bbox.north - lat) * extent.height / (bbox.north - bbox.south)];
  const radians = degrees => degrees * Math.PI / 180;
  function distance(position, other) {
    const [lat, lng] = position.map(radians);
    const [otherLat, otherLng] = other.map(radians);
    const fraction = Math.sin((otherLat-lat)/2)**2 + Math.cos(lat)*Math.cos(otherLat)*Math.sin((otherLng-lng)/2)**2;
    return 12742 * Math.asin(Math.min(1, Math.sqrt(fraction)));
  }
  function frame() {
    if (googleMap) {
      googleMap.update(rows, selected, new Set(confirmations.keys()), new Set(reports.keys()));
      return;
    }
    map.setAttribute('viewBox', `${viewport.x} ${viewport.y} ${viewport.width} ${viewport.height}`);
    markers.replaceChildren();
    const points = new Map();
    const step = viewport.width / 22;
    for (const item of rows) {
      if (!item.posizione || item.id === selected) continue;
      const [x,y] = project(item.posizione);
      if (x < viewport.x || x > viewport.x + viewport.width || y < viewport.y || y > viewport.y + viewport.height) continue;
      const key = `${Math.floor(x/step)}:${Math.floor(y/step)}`;
      if (!points.has(key)) points.set(key, []);
      points.get(key).push(item);
    }
    function mark([item, ...others], highlight = false) {
      const [x,y] = project(item.posizione);
      const pin = svg('g', {role:'button',tabindex: highlight ? '0' : '-1','aria-label':others.length ? `${others.length + 1} farmacie vicine, prima ${item.nome}` : item.nome});
      if (highlight) pin.classList.add('map-highlight');
      const circle = svg('circle', {cx:x,cy:y,r:viewport.width/(others.length ? 76 : 94)});
      const help = svg('title', {}); help.textContent = item.nome; circle.append(help); pin.append(circle);
      pin.addEventListener('click', () => selectSite(item.id, true));
      pin.addEventListener('keydown', event => { if (['Enter',' '].includes(event.key)) { event.preventDefault(); selectSite(item.id, true); } });
      markers.append(pin);
    }
    for (const places of points.values()) mark(places);
    const active = rows.find(row => row.id === selected);
    if (active?.posizione) mark([active], true);
    if (origin && origin[0] <= bbox.north && origin[0] >= bbox.south && origin[1] >= bbox.west && origin[1] <= bbox.east) {
      const [cx,cy] = project(origin);
      markers.append(svg('circle',{cx,cy,r:viewport.width/100,class:'map-origin','aria-hidden':'true'}));
    }
  }
  function selectSite(id, focus = false) {
    const index = rows.findIndex(row => row.id === id);
    if (index < 0) return;
    selected = id;
    offset = Math.floor(index/size)*size;
    renderRows(); frame();
    if (focus) document.querySelector('#farmacia-results [data-selected] button')?.focus({preventScroll:true});
  }
  function renderRows() {
    const list = get('farmacia-results');
    const nearest = origin && rows.find(row => row.posizione && available(row.id));
    list.replaceChildren();
    for (const row of rows.slice(offset, offset+size)) {
      const item = node('li');
      if (row.id === selected) item.dataset.selected = '';
      const heading = node('button', row.nome, 'pharmacy-pick');
      heading.type='button'; heading.addEventListener('click', () => {
        if (row.posizione) focusSite(row.posizione);
        selectSite(row.id, true);
      });
      item.append(heading,node('p',`${row.indirizzo} · ${row.comune} (${row.provincia})`, 'path-fine'));
      if (origin && row.posizione) item.append(node('p', `${it.format(distance(origin,row.posizione))} km in linea d’aria`, 'path-fine'));
      const stock = confirmations.get(row.id), report = reports.get(row.id), website = labels.get(row.id);
      if (row.id === nearest?.id) item.append(node('p', 'Più vicina tra le sedi con disponibilità', 'path-badge'));
      if (stock) item.append(node('p', `Ritiro in sede confermato · ${when(stock.verificata_il)}`, 'path-badge'));
      else if (report) item.append(node('p', `Disponibile sul sito della farmacia · ${when(report.verificata_il)}`, 'path-badge pharmacy-reported'));
      else item.append(node('p', 'Giacenza non verificata', 'path-fine'));
      const links = node('div', undefined, 'pharmacy-links');
      if (stock) links.append(anchor('Fonte disponibilità ↗',stock.fonte));
      if (report) links.append(anchor('Verifica ritiro sul sito della farmacia ↗', report.fonte));
      if (website) links.append(anchor('Sito della farmacia ↗', website.url));
      const destination = report?.indirizzo_fonte || [row.nome, row.indirizzo, row.comune].join(', ');
      links.append(anchor('Apri indicazioni ↗', `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(destination)}`));
      item.append(links); list.append(item);
    }
    get('farmacia-prev').disabled = offset <= 0;
    get('farmacia-next').disabled = offset + size >= rows.length;
    get('farmacia-count').textContent = rows.length ? `${offset+1}–${Math.min(offset+size,rows.length)} di ${rows.length} sedi` : 'Nessuna sede corrispondente';
  }
  function update(reset = true) {
    if (!registry) return;
    const query = value(filter.value).split(/\s+/).filter(Boolean);
    const scope = get('farmacia-scope').value;
    rows = registry.sedi.filter(row => {
      const label = value([row.nome,row.comune,row.provincia,row.indirizzo,row.cap].join(' '));
      const matchesScope = scope === 'tutte' || (scope === 'fonti' ? labels.has(row.id) : available(row.id));
      const matchesQuery = directorySelection
        ? row[directorySelection.field] === directorySelection.value
        : query.every(word => label.includes(word));
      return matchesScope && matchesQuery;
    });
    if (origin) rows.sort((a,b) => (a.posizione ? distance(origin,a.posizione) : Infinity) - (b.posizione ? distance(origin,b.posizione) : Infinity));
    if (reset) offset = 0;
    if (!rows.some(row => row.id === selected)) selected = undefined;
    renderRows(); frame();
  }
  function centerMap(position) {
    const [x,y] = project(position);
    viewport = {x:x-160,y:y-102.5,width:320,height:205};
  }
  function focusSite(position) {
    centerMap(position);
    googleMap?.focus(position);
  }
  function focusNearest() {
    const candidates = rows.filter(row => row.posizione && available(row.id));
    if (!origin && candidates.length !== 1) return;
    const [nearest] = candidates;
    if (nearest) {
      focusSite(nearest.posizione);
      selectSite(nearest.id);
    }
  }
  function zoom(scale) {
    const width = Math.min(640, Math.max(50, viewport.width*scale));
    const height = width * 410/640;
    viewport = {x:viewport.x+(viewport.width-width)/2,y:viewport.y+(viewport.height-height)/2,width,height};
    frame();
  }
  get('map-plus').onclick = () => googleMap ? googleMap.zoom(1) : zoom(0.7);
  get('map-minus').onclick = () => googleMap ? googleMap.zoom(-1) : zoom(1/0.7);
  get('map-home').onclick = () => {
    viewport = {...extent};
    if (googleMap) googleMap.reset();
    else frame();
  };
  let drag;
  map.addEventListener('pointerdown', event => {
    if (event.pointerType === 'touch' || event.target.closest('[role=button]')) return;
    drag = {x:event.clientX,y:event.clientY,view:{...viewport}};
    map.setPointerCapture(event.pointerId);
  });
  map.addEventListener('pointermove', event => {
    if (!drag) return;
    const ratio = drag.view.width / map.getBoundingClientRect().width;
    viewport.x = drag.view.x - ratio*(event.clientX-drag.x);
    viewport.y = drag.view.y - ratio*(event.clientY-drag.y);
    frame();
  });
  map.addEventListener('lostpointercapture', () => { drag = undefined; });
  get('farmacia-prev').onclick = () => { offset -= size; renderRows(); };
  get('farmacia-next').onclick = () => { offset += size; renderRows(); };
  get('farmacia-scope').onchange = () => update();
  filter.onchange = () => {
    const sameCity = registry?.sedi.find(row => value(row.comune) === value(filter.value) && row.posizione);
    if (sameCity) { focusSite(sameCity.posizione); frame(); }
  };
  get('farmacia-comune-origin').onclick = () => {
    const status = get('location-status');
    const city = value(filter.value);
    const candidates = registry?.sedi.filter(row => row.posizione && value(row.comune) === city) || [];
    if (!registry) {
      status.textContent = 'Il registro delle sedi si sta caricando. Riprova tra poco.';
      return;
    }
    if (!candidates.length) {
      status.textContent = 'Scrivi il nome completo di un comune campano presente nel registro.';
      return;
    }
    origin = [0,1].map(index => candidates.reduce((sum,row) => sum + row.posizione[index],0)/candidates.length);
    status.textContent = `Distanze dal punto approssimativo di ${candidates[0].comune}, calcolato dalle sedi del comune.`;
    filter.value = '';
    directorySelection = undefined;
    siteSuggestions.close();
    focusSite(candidates[0].posizione);
    update(); focusNearest();
  };
  async function json(url, signal) { const response = await fetch(url,{signal}); if (!response.ok) throw new Error('Dati momentaneamente indisponibili.'); return response.json(); }
  const centerSection = get('farmaco-centri'), centerResults = get('centri-results');
  const mapSection = get('farmacia-map-section');
  const pickupSection = get('farmaco-ritiro'), pickupResults = get('ritiro-results');
  const pickupDirectory = get('ritiro-elenco');
  const regimes = {
    OTC: 'Da banco', RR: 'Ricetta medica · percorso specialistico', RRL: 'Ricetta specialistica', RNRL: 'Ricetta specialistica non ripetibile',
    OSP: 'Uso ospedaliero', USPL: 'Uso riservato allo specialista',
  };

  function renderCenters(info) {
    const centers = new Map();
    for (const row of info.centri || []) {
      if (!centers.has(row.struttura)) centers.set(row.struttura, new Set());
      centers.get(row.struttura).add(`${row.registro} · ${row.patologia}`);
    }
    centerSection.hidden = info.regime === 'OTC';
    centerResults.replaceChildren();
    if (info.fonte_centri) get('centri-fonte').href = info.fonte_centri;
    const edition = info.centri?.[0]?.edizione;
    const date = edition?.split('-').reverse().join('/');
    get('centri-status').textContent = centers.size
      ? `${centers.size} ${centers.size === 1 ? 'struttura abilitata' : 'strutture abilitate'} per le indicazioni riportate nel Registro AIFA del ${date}. Contatta il centro per il percorso di accesso e la disponibilità.`
      : 'Nessun centro campano associato a questo medicinale nel catalogo dell’Atlante del farmaco.';
    for (const [name, indications] of centers) {
      const row = node('li');
      const detail = node('details');
      const list = node('ul', undefined, 'path-fine');
      for (const indication of indications) list.append(node('li', indication));
      detail.append(node('summary', name), list);
      row.append(detail);
      centerResults.append(row);
    }
  }

  function pickupSite(site) {
    const row = node('li');
    row.append(node('strong', site.nome));
    row.append(node('p', [site.tipo, site.comune, site.indirizzo].filter(Boolean).join(' · '), 'path-fine'));
    if (site.note) row.append(node('p', site.note, 'path-fine'));
    const links = node('p', undefined, 'path-fine pharmacy-links');
    if (site.telefono) links.append(anchor(site.telefono, 'tel:+39' + site.telefono));
    links.append(anchor('Scheda della struttura ↗', site.fonte));
    row.append(links);
    return row;
  }

  function renderPickup(info) {
    if (!pickupSection) return;
    pickupResults.replaceChildren();
    pickupSection.hidden = info.regime === 'OTC';
    const paths = info.percorsi_ritiro || [];
    const fallback = info.regime === 'OSP'
      ? 'Medicinale a uso ospedaliero. Per l’accesso alla terapia contatta il centro che ti segue.'
      : info.regime === 'USPL'
        ? 'Medicinale riservato allo specialista. Contatta il servizio che ti segue per l’accesso alla terapia.'
        : 'Per questa confezione non è pubblicato un punto di ritiro nel catalogo dell’Atlante del farmaco. Consulta i contatti della distribuzione diretta.';
    get('ritiro-status').textContent = paths.length
      ? 'Le fonti indicano il percorso di erogazione. Verifica la sede operativa e le scorte con il servizio prima di spostarti.'
      : fallback;
    for (const path of paths) {
      const row = node('li');
      const title = path.titolo || (path.tipo === 'condizionale'
        ? 'Ritiro secondo prescrizione e requisiti' : 'Percorso di erogazione documentato');
      row.append(node('strong', title), node('p', path.note, 'path-fine'));
      if (path.sedi.length) {
        const sites = node('ul', undefined, 'path-stack');
        for (const site of path.sedi) sites.append(pickupSite(site));
        if (path.sedi.length > 3) {
          const details = node('details');
          details.append(node('summary', `${path.sedi.length} sportelli documentati`), sites);
          row.append(details);
        } else {
          row.append(sites);
        }
      }
      const sources = node('p', undefined, 'path-fine pharmacy-links');
      sources.append(anchor(`Fonte ufficiale · ${path.edizione} ↗`, path.fonte));
      for (const document of path.documenti || []) sources.append(anchor(document.titolo + ' ↗', document.url));
      row.append(sources);
      pickupResults.append(row);
    }
  }

  if (pickupDirectory) {
    pickupDirectory.addEventListener('toggle', async () => {
      if (!pickupDirectory.open || pickupDirectory.dataset.loaded) return;
      pickupDirectory.dataset.loaded = 'loading';
      const status = get('ritiro-elenco-status'), results = get('ritiro-elenco-results');
      status.textContent = 'Caricamento delle sedi…';
      try {
        const {sedi} = await json('/api/farmacie/punti-ritiro');
        const groups = new Map();
        for (const site of sedi) {
          if (!groups.has(site.ente)) groups.set(site.ente, []);
          groups.get(site.ente).push(site);
        }
        for (const [name, sites] of [...groups].sort(([first], [second]) => first.localeCompare(second, 'it'))) {
          const row = node('li'), group = node('details'), list = node('ul', undefined, 'path-stack');
          for (const site of sites) list.append(pickupSite(site));
          group.append(node('summary', name), list);
          row.append(group);
          results.append(row);
        }
        pickupDirectory.dataset.loaded = 'yes';
        status.textContent = '';
      } catch {
        delete pickupDirectory.dataset.loaded;
        status.textContent = 'Elenco momentaneamente indisponibile. Chiudi e riapri per riprovare.';
      }
    });
  }

  async function checkStock() {
    clearTimeout(stockTimer);
    stockRequest?.abort();
    const controller = new AbortController(); stockRequest = controller;
    confirmations.clear(); reports.clear();
    externalCheck.hidden = true;
    coverage.hidden = true;
    portals.replaceChildren();
    centerSection.hidden = true;
    if (pickupSection) pickupSection.hidden = true;
    update();
    if (!choice.value) { update(); return; }
    const status = get('farmaco-status'); status.textContent = 'Verifica della confezione…';
    try {
      const info = await json('/api/farmacie/disponibilita/'+encodeURIComponent(choice.value),controller.signal);
      if (controller.signal.aborted) return;
      renderPickup(info);
      renderCenters(info);
      mapSection.hidden = !info.cercafarmaco;
      if (mapSection.hidden) {
        status.textContent = regimes[info.regime];
        return;
      }
      for (const row of info.conferme) confirmations.set(row.farmacia, row);
      for (const row of info.segnalazioni || []) {
        if (!confirmations.has(row.farmacia)) reports.set(row.farmacia, row);
      }
      coverage.hidden = false;
      coverage.textContent = info.copertura
        ? `Per questa confezione l’Atlante del farmaco consulta ${info.copertura} ${info.copertura === 1 ? 'sede' : 'sedi'} collegate.`
        : 'Per questa confezione puoi consultare i portali esterni.';
      for (const portal of info.portali || []) {
        const link = anchor(`Verifica su ${portal.nome} ↗`, portal.url);
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        portals.append(link);
      }
      if (info.cercafarmaco) {
        externalCheck.href = info.cercafarmaco;
        externalCheck.hidden = false;
      }
      const count = confirmations.size + reports.size;
      const searching = info.ricerca_in_corso || 0;
      get('farmacia-scope').value = count ? 'verificate' : 'tutte';
      status.textContent = count
        ? `${count} ${count === 1 ? 'sede indica' : 'sedi indicano'} disponibilità per AIC ${info.aic}. Verifica il ritiro con la farmacia.`
        : info.riprovare_fra ? 'Verifica in corso nei cataloghi collegati…'
          : `Giacenza non confermata sull’Atlante del farmaco per AIC ${info.aic}. Puoi verificare la confezione sul portale CercaFarmaco.`;
      if (searching) coverage.textContent = `${coverage.textContent} Ricerca in corso in ${searching} ${searching === 1 ? 'sede' : 'sedi'}.`;
      update(); focusNearest();
      if (info.riprovare_fra) {
        stockTimer = setTimeout(checkStock, (info.riprovare_fra + 1) * 1000);
      } else if (count) {
        const timestamps = [...confirmations.values(), ...reports.values()].map(row => Date.parse(row.valida_fino));
        const expiry = Math.min(...timestamps.filter(Number.isFinite));
        if (Number.isFinite(expiry)) stockTimer = setTimeout(checkStock, Math.max(1000, expiry - Date.parse(info.verificato_il)));
      }
    } catch (error) { if (!controller.signal.aborted) status.textContent = error.message; }
  }
  function combobox(input, panel, list, pick, cancel = () => {}) {
    let choices = [];
    let active = -1;

    function activate(index) {
      active = index;
      [...list.children].forEach((option, position) => {
        option.setAttribute('aria-selected', String(position === index));
      });
      if (index < 0) {
        input.removeAttribute('aria-activedescendant');
        return;
      }
      const option = list.children[index];
      input.setAttribute('aria-activedescendant', option.id);
      option.scrollIntoView({ block: 'nearest' });
    }

    function close() {
      cancel();
      choices = [];
      list.replaceChildren();
      panel.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      activate(-1);
    }

    function choose(item) {
      close();
      pick(item);
    }

    function show(items) {
      choices = items;
      list.replaceChildren(...items.map((item, index) => {
        const option = node('li');
        option.id = list.id + '-' + index;
        option.setAttribute('role', 'option');
        option.append(node('strong', item.label), node('small', item.detail));
        option.addEventListener('mousedown', event => event.preventDefault());
        option.addEventListener('click', () => choose(item));
        return option;
      }));
      activate(-1);
      panel.hidden = !items.length;
      input.setAttribute('aria-expanded', String(!panel.hidden));
    }

    input.addEventListener('keydown', event => {
      if (event.key === 'Escape' || event.key === 'Tab') {
        if (event.key === 'Escape' && !panel.hidden) event.preventDefault();
        close();
        return;
      }
      if (!choices.length) return;
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const step = event.key === 'ArrowDown' ? 1 : -1;
        const initial = step === 1 ? 0 : choices.length - 1;
        activate(active < 0 ? initial : (active + step + choices.length) % choices.length);
      } else if (event.key === 'Enter' && active >= 0) {
        event.preventDefault();
        choose(choices[active]);
      }
    });
    document.addEventListener('pointerdown', event => {
      if (event.target !== input && !panel.contains(event.target)) close();
    });
    return { close, show };
  }

  const term = get('farmaco-term');
  let suggestionRequest, suggestionTimer;
  const productSuggestions = combobox(term, get('farmaco-suggestion-panel'), get('farmaco-suggestions'), product => {
    term.value = product.aic;
    form.requestSubmit();
  }, () => {
    clearTimeout(suggestionTimer);
    suggestionRequest?.abort();
  });

  function findProducts(text, signal) {
    return json('/api/farmacie/prodotti?' + new URLSearchParams({ q: text }), signal);
  }

  term.addEventListener('input', () => {
    productSuggestions.close();
    const text = term.value.trim();
    if (text.length < 2) return;

    suggestionTimer = setTimeout(async () => {
      suggestionRequest = new AbortController();
      const { signal } = suggestionRequest;
      try {
        const products = await findProducts(text, signal);
        if (signal.aborted || term.value.trim() !== text) return;
        productSuggestions.show(products.slice(0, 6).map(product => ({
          aic: product.aic,
          label: product.nome,
          detail: [product.confezione, 'AIC ' + product.aic].filter(Boolean).join(' · '),
        })));
      } catch {
        if (!signal.aborted) productSuggestions.close();
      }
    }, 200);
  });

  const siteSuggestions = combobox(filter, get('farmacia-suggestion-panel'), get('farmacia-suggestions'), item => {
    filter.value = item.label;
    directorySelection = item;
    update();
    const position = rows.find(row => row.posizione)?.posizione;
    if (position) {
      focusSite(position);
      frame();
    }
    if (item.field === 'id') selectSite(item.value);
  });

  function suggestSites() {
    const text = value(filter.value);
    if (text.length < 2) return siteSuggestions.close();
    const places = new Map();
    const sites = [];
    const postal = /^\d+$/.test(text);
    for (const row of rows) {
      const field = postal ? 'cap' : 'comune';
      const place = row[field];
      if (place && value(place).startsWith(text) && !places.has(place)) {
        const detail = postal ? 'CAP · ' + row.comune : 'Comune · ' + row.provincia;
        places.set(place, { label: place, detail, field, value: place });
      }
      if (sites.length < 6) {
        sites.push({ label: row.nome, detail: [row.comune, row.indirizzo].filter(Boolean).join(' · '),
          field: 'id', value: row.id });
      }
    }
    siteSuggestions.show([...places.values()].slice(0, 3).concat(sites).slice(0, 6));
  }

  filter.addEventListener('input', () => {
    directorySelection = undefined;
    update();
    suggestSites();
  });

  form.onsubmit = async event => {
    event.preventDefault(); productSuggestions.close(); request?.abort(); stockRequest?.abort(); clearTimeout(stockTimer);
    confirmations.clear(); reports.clear(); externalCheck.hidden = true;
    coverage.hidden = true;
    portals.replaceChildren();
    centerSection.hidden = true;
    if (pickupSection) pickupSection.hidden = true;
    mapSection.hidden = false;
    get('farmacia-scope').value = 'tutte';
    request = new AbortController(); const {signal} = request;
    const status = get('farmaco-status'); status.textContent = 'Ricerca confezioni…';
    choice.hidden = get('package-label').hidden = true; choice.replaceChildren(); update();
    try {
      const data = await findProducts(term.value, signal);
      if (signal.aborted) return;
      if (!data.length) { status.textContent = 'Nessuna confezione trovata. Prova il nome commerciale o un AIC di nove cifre.'; return; }
      for (const row of data) { const option = node('option', `${row.nome} · ${row.confezione} · ${regimes[row.regime]} · AIC ${row.aic}`); option.value = row.aic; choice.append(option); }
      choice.hidden = get('package-label').hidden = false;
      await checkStock();
    } catch (error) { if (!signal.aborted) status.textContent = error.message; }
  };
  choice.onchange = checkStock;
  const sharedQuery = new URLSearchParams(location.hash.slice(1)).get('q');
  if (sharedQuery?.trim() && sharedQuery.length <= 100) {
    get('farmaco-term').value = sharedQuery;
    form.requestSubmit();
  }
  const background = map.querySelector('image');
  const [left,top] = project([52,-12]); const [right,bottom] = project([32,37]);
  for (const [key, number] of Object.entries({x:left,y:top,width:right-left,height:bottom-top})) background.setAttribute(key,number);
  const defaultCredit = mapCredit.textContent;
  const restoreMap = () => {
    googleMap = undefined;
    map.removeAttribute('hidden');
    googleHost.inert = true;
    mapCredit.textContent = defaultCredit;
    frame();
  };
  const mapObserver = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting || document.hidden) return;
    mapObserver.disconnect();
    document.removeEventListener('visibilitychange', watchMap);
    window.mountPharmacyMap(googleHost, id => selectSite(id, true), restoreMap).then(instance => {
      googleMap = instance;
      googleHost.inert = false;
      map.setAttribute('hidden', '');
      mapCredit.textContent = 'Mappa Google · Coordinate del registro, in parte OpenStreetMap';
      const active = rows.find(row => row.id === selected);
      if (active?.posizione) googleMap.focus(active.posizione);
      frame();
    }).catch(restoreMap);
  });
  function watchMap() {
    if (document.hidden) return;
    mapObserver.unobserve(googleHost);
    mapObserver.observe(googleHost);
  }
  document.addEventListener('visibilitychange', watchMap);
  watchMap();
  json('/api/farmacie/sedi').then(data => {
    registry = data;
    get('map-title').textContent = `Farmacie in Campania · ${it.format(data.totale)} sedi`;
    update();
    if (document.activeElement === filter) suggestSites();
  }).catch(error => { get('farmacia-count').textContent = error.message; });
  json('/api/farmacie/fonti').then(sources => {
    for (const source of sources) {
      if (source.farmacia) labels.set(source.farmacia,source);
      const item = node('li');
      item.append(anchor(source.nome+' ↗',source.url),node('p',source.tipo,'path-fine'));
      if (source.verificato_il) item.append(node('p', `Ultima lettura · ${when(source.verificato_il)}`, 'path-fine'));
      get('pharmacy-monitored').append(item);
    }
    get('monitor-status').textContent = 'Le schede con disponibilità per AIC si aggiornano alla consultazione.';
    update(false);
  }).catch(error => { get('monitor-status').textContent = error.message; });
})();
