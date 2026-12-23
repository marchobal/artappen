// Gemensamt för Artappens kartor (Leaflet): bakgrundskartan och mjuk zoom med mushjul och styrplatta.
//
// Bakgrunden är öppna vektordata från OpenStreetMap via OpenFreeMap (ingen nyckel), ritade med MapLibre i
// milda färger: papper, ljusblått vatten och ljusgröna skogar. Den ligger bakom Leaflets egna lager och följer
// Leaflets vy, så markörer, cirklar och rutor fungerar som förut. Kan MapLibre inte laddas (gammal telefon,
// ingen WebGL) visas i stället OpenStreetMaps färdiga rutor.
{
  const MAPLIBRE = 'https://cdnjs.cloudflare.com/ajax/libs/maplibre-gl/4.7.1/maplibre-gl.min.js';
  const F = { papper: '#f5efdf', skog: '#d3e2ba', park: '#dfe9c8', gras: '#e9edcf', vatmark: '#d0e0cd', vatten: '#a9cbe8', strand: '#87aed2',
    bebyggt: '#eadfc8', hus: '#dfd2b6', vag: '#ffffff', vagkant: '#dccfb1', stig: '#d5c6a2', text: '#4a4a50', vattentext: '#54789f', grans: '#b3a282' };
  const klass = (...k) => ['match', ['get', 'class'], k, true, false];
  const namn = ['coalesce', ['get', 'name:sv'], ['get', 'name']];
  const stora = ['motorway', 'trunk', 'primary'], vagar = klass(...stora, 'secondary', 'tertiary', 'minor');
  const rund = { 'line-cap': 'round', 'line-join': 'round' };
  const lager = (id, type, sl, rest) => ({ id, type, source: 'omt', 'source-layer': sl, ...rest });
  const stil = ortsnamn => ({
    version: 8,
    glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
    sources: { omt: { type: 'vector', url: 'https://tiles.openfreemap.org/planet' },
      // terräng och skogar i stora drag, för de utzoomade lägena där vektordata saknar skog (Natural Earth, fri)
      terrang: { type: 'raster', tiles: ['https://tiles.openfreemap.org/natural_earth/ne2sr/{z}/{x}/{y}.png'], tileSize: 256, maxzoom: 6 } },
    layers: [
      { id: 'papper', type: 'background', paint: { 'background-color': F.papper } },
      { id: 'terrang', type: 'raster', source: 'terrang', maxzoom: 9, paint: { 'raster-opacity': ['interpolate', ['linear'], ['zoom'], 6, .6, 7.5, .5, 9, 0], 'raster-saturation': .25, 'raster-brightness-min': .25 } },
      lager('bebyggt', 'fill', 'landuse', { filter: klass('residential', 'suburb', 'neighbourhood', 'commercial', 'industrial', 'retail'), paint: { 'fill-color': F.bebyggt } }),
      lager('gras', 'fill', 'landcover', { filter: klass('grass', 'farmland'), paint: { 'fill-color': F.gras, 'fill-opacity': .7 } }),
      lager('skog', 'fill', 'landcover', { filter: klass('wood'), paint: { 'fill-color': F.skog } }),
      lager('vatmark', 'fill', 'landcover', { filter: klass('wetland'), paint: { 'fill-color': F.vatmark } }),
      lager('park', 'fill', 'park', { minzoom: 8, paint: { 'fill-color': F.park, 'fill-opacity': .6 } }),
      lager('vattendrag', 'line', 'waterway', { paint: { 'line-color': F.vatten, 'line-width': ['interpolate', ['linear'], ['zoom'], 9, .8, 15, 3] } }),
      lager('vatten', 'fill', 'water', { filter: ['!=', ['get', 'brunnel'], 'tunnel'], paint: { 'fill-color': F.vatten } }),
      lager('strand', 'line', 'water', { paint: { 'line-color': F.strand, 'line-width': ['interpolate', ['linear'], ['zoom'], 4, .4, 10, 1.1], 'line-opacity': .6 } }),
      lager('hus', 'fill', 'building', { minzoom: 14, paint: { 'fill-color': F.hus, 'fill-opacity': .7 } }),
      lager('stigar', 'line', 'transportation', { minzoom: 13, filter: klass('path', 'track'), paint: { 'line-color': F.stig, 'line-width': 1, 'line-dasharray': [2, 2] } }),
      lager('vagkant', 'line', 'transportation', { minzoom: 6, filter: vagar, layout: rund, paint: { 'line-color': F.vagkant,
        'line-width': ['interpolate', ['exponential', 1.5], ['zoom'], 6, ['match', ['get', 'class'], stora, 1.2, .3], 8, ['match', ['get', 'class'], stora, 2.5, .6], 16, ['match', ['get', 'class'], stora, 16, 'minor', 8, 11]] } }),
      lager('vag', 'line', 'transportation', { minzoom: 6, filter: vagar, layout: rund, paint: { 'line-color': F.vag,
        'line-width': ['interpolate', ['exponential', 1.5], ['zoom'], 6, ['match', ['get', 'class'], stora, .6, .1], 8, ['match', ['get', 'class'], stora, 1.3, .2], 16, ['match', ['get', 'class'], stora, 12, 'minor', 5, 8]] } }),
      lager('jarnvag', 'line', 'transportation', { minzoom: 9, filter: klass('rail'), paint: { 'line-color': '#b9ae97', 'line-width': 1, 'line-dasharray': [4, 3] } }),
      lager('grans', 'line', 'boundary', { filter: ['==', ['get', 'admin_level'], 2], paint: { 'line-color': F.grans, 'line-width': 1.4, 'line-dasharray': [3, 2] } }),
      lager('vattennamn', 'symbol', 'water_name', { minzoom: 9, layout: { 'text-field': namn, 'text-font': ['Noto Sans Italic'], 'text-size': 12 }, paint: { 'text-color': F.vattentext, 'text-halo-color': F.vatten, 'text-halo-width': 1 } }),
      ...(ortsnamn ? [lager('orter', 'symbol', 'place', { filter: klass('city', 'town', 'village', 'suburb'),
        layout: { 'text-field': namn, 'text-font': ['Noto Sans Bold'], 'text-size': ['match', ['get', 'class'], 'city', 14, 'town', 12.5, 11.5], 'text-padding': 6 },
        paint: { 'text-color': F.text, 'text-halo-color': F.papper, 'text-halo-width': 1.8 } })] : []),
    ],
  });

  let bibliotek = null;
  const ladda = () => bibliotek ||= new Promise((ok, fel) => {
    const s = document.createElement('script'); s.src = MAPLIBRE;
    s.onload = () => ok(window.maplibregl); s.onerror = () => { bibliotek = null; fel(new Error('MapLibre kunde inte laddas')); };
    document.head.append(s);
  });
  // Samma kurva som Leaflets egen zoomanimation: cubic-bezier(0, 0, .25, 1) på 250 ms
  const kurva = t => { let a = 0, b = 1; for (let i = 0; i < 20; i++) { const m = (a + b) / 2; if (.75 * m * m * (1 - m) + m * m * m < t) a = m; else b = m; }
    const u = (a + b) / 2; return 3 * u * u * (1 - u) + u * u * u; };

  window.bakgrundskarta = (map, { ortsnamn = true } = {}) => {
    const ram = map.getContainer(), box = L.DomUtil.create('div', 'glkarta');
    box.style.cssText = 'position:absolute;inset:0;z-index:0;pointer-events:none';
    ram.style.background = F.papper; ram.prepend(box);
    map.attributionControl?.addAttribution('© <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a> © <a href="https://www.openmaptiles.org/" target="_blank">OpenMapTiles</a> <a href="https://openfreemap.org" target="_blank">OpenFreeMap</a>');
    let borta = false; map.on('unload', () => { borta = true; });
    const vy = () => { const c = map.getCenter(); return { center: [c.lng, c.lat], zoom: map.getZoom() - 1 }; };
    ladda().then(ml => {
      if (borta) return;
      const gl = new ml.Map({ container: box, style: stil(ortsnamn), ...vy(), interactive: false, attributionControl: false, renderWorldCopies: false,
        trackResize: false, fadeDuration: 150, pixelRatio: Math.min(devicePixelRatio || 1, 2) });
      gl.getCanvas().style.position = 'absolute';
      let animerar = false;
      // rita direkt, i samma bildruta som Leaflet flyttar sina lager
      const folj = () => { if (animerar) return; gl.jumpTo(vy()); if (gl.isStyleLoaded()) gl.redraw(); };
      map.on('move zoom viewreset', folj);
      map.on('zoomanim', e => { if (e.noUpdate) return; animerar = true; gl.easeTo({ center: [e.center.lng, e.center.lat], zoom: e.zoom - 1, duration: 250, easing: kurva, essential: true }); });
      map.on('zoomend moveend', () => { if (animerar) { animerar = false; gl.stop(); } folj(); });
      map.on('resize', () => { gl.resize(); folj(); });
      map.on('unload', () => gl.remove());
      map.bakgrund = gl;
      gl.resize(); folj();
    }).catch(e => {
      console.warn('Kartan:', e.message); box.remove();
      if (!borta) L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, zIndex: 0 }).addTo(map);
    });
  };

  // Smal skärm: kartans källor ligger bakom en liten knapp i hörnet i stället för över hela kartans nederkant
  L.Map.addInitHook(function () {
    this.whenReady(() => {
      const c = this.attributionControl?.getContainer(); if (!c) return;
      const smal = () => c.classList.toggle('smal', this.getSize().x < 560);
      smal(); this.on('resize', smal);
      c.addEventListener('click', e => { if (!e.target.closest('a')) c.classList.toggle('visa'); });
      c.title = 'Kartans källor';
    });
  });

  // Leaflets egen hjulzoom tar små steg med en animation för varje. Här följer kartan hjulet eller styrplattan
  // steglöst, mot platsen under pekaren. medCtrl: zooma bara vid nyp eller med Ctrl/⌘, så att sidan går att skrolla.
  window.mjukZoom = (map, { medCtrl = false } = {}) => {
    map.scrollWheelZoom.disable();
    let mal = 0, punkt = null, plats = null, raf = 0, sist = 0;
    const steg = nu => {
      const dt = Math.min(64, nu - sist), z = map.getZoom(); sist = nu;
      let ny = z + (mal - z) * (1 - Math.exp(-dt / 65)); const klar = Math.abs(mal - ny) < .004; if (klar) ny = mal;
      const c = map.unproject(map.project(plats, ny).subtract(punkt.subtract(map.getSize().divideBy(2))), ny);
      map._move(c, ny, klar ? undefined : { pinch: true });
      if (klar) { raf = 0; map._moveEnd(true); } else raf = requestAnimationFrame(steg);
    };
    map.getContainer().addEventListener('wheel', e => {
      if (medCtrl && !e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const px = e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 400 : 1); if (!px) return;
      const nyp = e.ctrlKey && Math.abs(px) < 50;   // nyp på styrplattan kommer som små steg med Ctrl
      if (!raf) mal = map.getZoom();
      const till = Math.max(map.getMinZoom(), Math.min(map.getMaxZoom(), mal - Math.max(-1.5, Math.min(1.5, px / (nyp ? 60 : 130)))));
      if (till === mal && !raf) return;
      mal = till; punkt = map.mouseEventToContainerPoint(e);
      if (!raf) { map._stop(); map._moveStart(true, false); sist = performance.now() - 16; raf = requestAnimationFrame(steg); }
      plats = map.containerPointToLatLng(punkt);
    }, { passive: false });
    // något annat flyttar kartan: släpp taget
    map.on('dragstart unload', () => { if (raf) { cancelAnimationFrame(raf); raf = 0; } });
  };
}
