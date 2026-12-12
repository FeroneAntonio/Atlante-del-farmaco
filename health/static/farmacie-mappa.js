(() => {
  const campania = { north: 41.55, south: 39.98, west: 13.72, east: 16.28 };
  const place = ([lat, lng]) => ({ lat, lng });

  async function loadMaps(onFailure) {
    const response = await fetch('/static/farmacie-google-config.json');
    if (!response.ok) throw new Error('Configurazione mappa assente');
    const { key, mapId } = await response.json();
    if (!/^AIza[\w-]{35}$/.test(key)) throw new Error('Configurazione mappa non valida');
    await new Promise((resolve, reject) => {
      const error = () => reject(new Error('Google Maps non disponibile'));
      const timer = setTimeout(error, 12000);
      window.healthMapsReady = () => { clearTimeout(timer); resolve(); };
      window.gm_authFailure = () => { clearTimeout(timer); error(); onFailure('autorizzazione'); };
      const script = document.createElement('script');
      const params = new URLSearchParams({
        key, callback: 'healthMapsReady', loading: 'async', language: 'it',
        region: 'IT', v: 'weekly', auth_referrer_policy: 'origin',
      });
      script.async = true;
      script.referrerPolicy = 'origin';
      script.src = 'https://maps.googleapis.com/maps/api/js?' + params;
      script.onerror = () => { clearTimeout(timer); error(); };
      document.head.append(script);
    });
    return mapId || 'DEMO_MAP_ID';
  }

  window.mountPharmacyMap = async (host, onChoose, onFailure) => {
    let map;
    let pins = [];
    let current = [];
    let selected;
    let confirmed = new Set();
    let reported = new Set();
    host.dataset.mapState = 'caricamento';
    const fallback = reason => {
      for (const pin of pins) pin.map = null;
      pins = [];
      if (map) google.maps.event.clearInstanceListeners(map);
      host.replaceChildren();
      host.dataset.mapState = reason;
      onFailure();
    };
    const mapId = await loadMaps(fallback);
    const [{ Map: GoogleMap }, { AdvancedMarkerElement, PinElement }] = await Promise.all([
      google.maps.importLibrary('maps'), google.maps.importLibrary('marker'),
    ]);
    map = new GoogleMap(host, {
      center: { lat: 40.89, lng: 14.80 }, zoom: 8, minZoom: 6, maxZoom: 19, mapId,
      renderingType: google.maps.RenderingType.RASTER, gestureHandling: 'cooperative',
      mapTypeControl: false, streetViewControl: false, zoomControl: false, fullscreenControl: false,
      clickableIcons: false,
    });
    function render() {
      const bounds = map.getBounds();
      if (!bounds) return;
      const step = 360 / (2 ** map.getZoom()) * 0.13;
      const groups = new Map();
      for (const site of current) {
        if (!site.posizione || site.id === selected) continue;
        const [lat, lng] = site.posizione;
        if (!bounds.contains({ lat, lng })) continue;
        const cell = `${Math.floor(lat / step)}:${Math.floor(lng / step)}`;
        if (!groups.has(cell)) groups.set(cell, []);
        groups.get(cell).push(site);
      }
      for (const pin of pins) pin.map = null;
      pins = [];
      const active = current.find(site => site.id === selected && site.posizione);
      if (active) groups.set('selected', [active]);
      for (const [site, ...others] of groups.values()) {
        const count = others.length + 1;
        const available = confirmed.has(site.id);
        const activePin = site.id === selected;
        const signal = reported.has(site.id);
        const color = activePin ? '#b9f46c' : available ? '#01784e' : signal ? '#146798' : '#53646c';
        const marker = new AdvancedMarkerElement({
          map, position: place(site.posizione), gmpClickable: true, zIndex: activePin ? 2 : 1,
          title: count > 1 ? `${count} farmacie nelle vicinanze` : site.nome,
        });
        marker.append(new PinElement({
          background: color, borderColor: activePin ? '#032b1d' : '#fff',
          glyphColor: activePin ? '#032b1d' : '#fff',
          glyphText: count > 1 ? String(count) : available ? '✓' : signal ? '•' : '',
          scale: activePin ? 1.05 : 0.84,
        }));
        marker.addEventListener('gmp-click', () => {
          if (count === 1) onChoose(site.id);
          else focus(site.posizione, Math.min(19, map.getZoom() + 2));
        });
        pins.push(marker);
      }
    }
    function focus(position, zoom = 13) {
      map.panTo(place(position));
      map.setZoom(zoom);
    }
    function reset() { map.fitBounds(campania, 20); }
    const ready = new Promise((resolve, reject) => {
      const timer = setTimeout(() => { fallback('cartografia'); reject(new Error('Mappa non caricata')); }, 12000);
      google.maps.event.addListenerOnce(map, 'tilesloaded', () => {
        clearTimeout(timer);
        resolve();
      });
    });
    reset();
    await ready;
    host.dataset.mapState = 'google';
    map.addListener('idle', render);
    return {
      update(rows, id, stock, websiteStock) {
        current = rows; selected = id; confirmed = stock; reported = websiteStock; render();
      },
      focus, reset,
      zoom(delta) { map.setZoom(Math.max(6, Math.min(19, map.getZoom() + delta))); },
    };
  };
})();
