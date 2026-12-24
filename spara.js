// Spåra: ett möjligt spår av en ovanlig besökare (#spara, öppnas från Ovanliga besökare på startsidan).
// Laddas efter skriptet i index.html och använder dess hjälpfunktioner (getJSON, artFinds, distKm, fagelBild …).
//
// Så räknas spåret, helt utan att någon tolkar fynden:
//   1. Rapporter inom 8 km med högst 14 tysta dagar emellan är ett besök. Ett uppehåll är alltså ingen flytt.
//   2. Två besök kan höra ihop om det ena slutar innan det andra börjar, inom 150 km och 30 dagar, och sträckan
//      inte kräver mer än 60 km per dygn. Rapporter som krockar i tid hamnar därför aldrig i samma spår.
//   3. Alla besök i området kopplas ihop samtidigt, närmast i avstånd och tid först. Varje besök får högst en
//      föregångare och en efterföljare, så att flera individer följs var för sig.
//   4. Varje steg bedöms: troligt, möjligt eller svagt, sämre ju längre det är och ju fler platser som passar lika bra.
// Appen säger aldrig att det är samma individ.
{
  const RAD = 200, BAK = 60, FRAM = 60, BESOK_KM = 8, BESOK_GLAPP = 14, KM_DYGN = 60, STEG_KM = 150, STEG_DAGAR = 30;
  const MAX_FYND = 1500, MAX_BESOK = 150, GROV = 2000, MAX_STEG = 6;
  const ROSA = '#d6336c', ANDRA = ['#1c7ed6', '#e8590c', '#2b8a3e'];
  const MANADER = ['januari', 'februari', 'mars', 'april', 'maj', 'juni', 'juli', 'augusti', 'september', 'oktober', 'november', 'december'];
  const VDAG = ['sön', 'mån', 'tis', 'ons', 'tor', 'fre', 'lör'];
  // Några orter att känna igen sig på. Bakgrundskartan har inga ortsnamn här, så att inget namn skrivs två gånger.
  const ORTER = [['Stockholm', 59.33, 18.06], ['Göteborg', 57.71, 11.97], ['Malmö', 55.6, 13], ['Uppsala', 59.86, 17.64], ['Västerås', 59.61, 16.55], ['Örebro', 59.27, 15.21], ['Linköping', 58.41, 15.62], ['Norrköping', 58.59, 16.18], ['Jönköping', 57.78, 14.16], ['Helsingborg', 56.05, 12.69],
    ['Umeå', 63.83, 20.26], ['Sundsvall', 62.39, 17.31], ['Gävle', 60.67, 17.14], ['Luleå', 65.58, 22.15], ['Östersund', 63.18, 14.64], ['Kalmar', 56.66, 16.36], ['Karlskrona', 56.16, 15.59], ['Växjö', 56.88, 14.81], ['Halmstad', 56.67, 12.86], ['Karlstad', 59.38, 13.5], ['Falun', 60.61, 15.63],
    ['Visby', 57.64, 18.3], ['Nyköping', 58.75, 17.01], ['Eskilstuna', 59.37, 16.51], ['Södertälje', 59.2, 17.63], ['Västervik', 57.76, 16.64], ['Skövde', 58.39, 13.85], ['Borås', 57.72, 12.94], ['Kristianstad', 56.03, 14.16], ['Norrtälje', 59.76, 18.7], ['Kiruna', 67.86, 20.23], ['Skellefteå', 64.75, 20.95],
    ['Örnsköldsvik', 63.29, 18.72], ['Hudiksvall', 61.73, 17.1], ['Mora', 61.01, 14.54], ['Nynäshamn', 58.9, 17.95], ['Enköping', 59.64, 17.08], ['Varberg', 57.11, 12.25], ['Trollhättan', 58.28, 12.29], ['Oskarshamn', 57.26, 16.45], ['Borgholm', 56.88, 16.66], ['Laholm', 56.51, 13.04]];
  const el = id => document.getElementById(id);

  // Tiden räknas i dygn (decimaltal) i klockan som fyndet rapporterades med
  const dygn = t => { const m = /^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d))?/.exec(t || ''); if (!m) return null;
    const tid = m[4] && !(m[4] === '00' && m[5] === '00');
    return { x: Date.UTC(m[1], m[2] - 1, m[3]) / 864e5 + (tid ? (m[4] * 60 + +m[5]) / 1440 : 0.5), tid }; };
  const idag = () => Math.floor(dygn(ymd(new Date())).x);
  const datum = d => new Date(Math.floor(d) * 864e5);
  const iso = d => datum(d).toISOString().slice(0, 10);
  const dag = d => `${datum(d).getUTCDate()} ${MON[datum(d).getUTCMonth()]}`;
  const spann = s => { const a = Math.floor(s.a), b = Math.floor(s.b); return a === b ? dag(a)
    : `${datum(a).getUTCMonth() === datum(b).getUTCMonth() ? datum(a).getUTCDate() : dag(a)}–${dag(b)}`; };
  const antal = (n, en, fl) => `${fmtN(n)} ${n === 1 ? en : fl}`;
  const dagar = n => antal(n, 'dag', 'dagar');

  // ---- Hämta ----
  async function hamta(key, here, last) {
    const L = Math.floor(dygn(last).x), fr = L - BAK, till = Math.min(idag(), L + FRAM);
    const url = `${OCC}?datasetKey=${DATASET}${spParam(key)}&occurrenceStatus=PRESENT&hasCoordinate=true&geoDistance=${here.lat},${here.lon},${RAD}km&eventDate=${iso(fr)},${iso(till)}&limit=300`;
    const sos = idag() - till < 31 ? artFinds(key, here, RAD, 31) : Promise.resolve([]);
    const d = await getJSON(url);
    if (d.count > MAX_FYND) return { formanga: d.count };
    const sidor = []; for (let o = 300; o < d.count; o += 300) sidor.push(o);
    const alla = [...d.results]; await mapLimit(sidor, 2, async o => { alla.push(...(await getJSON(`${url}&offset=${o}`)).results); });
    const ut = new Map();
    for (const r of alla) {
      const [t0, t1] = (r.eventDate || '').split('/'), a = dygn(t0), b = dygn(t1) || a;
      if (!a || b.x - a.x > 31) continue;
      ut.set((r.occurrenceID || '').split(':').pop() || String(r.key), { lat: r.decimalLatitude, lon: r.decimalLongitude, a: a.x, b: Math.max(a.x, b.x),
        loc: r.locality || '', kommun: r.gadm?.level2?.name || r.municipality || '', rm: r.occurrenceRemarks || '', acc: r.coordinateUncertaintyInMeters || 0 });
    }
    const farska = await sos;
    for (const f of farska || []) {
      const a = dygn(f.t), id = String(f.id); if (!a || a.x < fr || a.x > till + 1) continue;
      if (ut.has(id)) { if (!ut.get(id).rm) ut.get(id).rm = f.rm || ''; continue; }
      ut.set(id, { lat: f.lat, lon: f.lon, a: a.x, b: a.x, loc: f.loc || '', kommun: '', rm: f.rm || '', acc: f.acc || 0 });
    }
    return { fynd: [...ut.values()].sort((x, y) => x.a - y.a), utanFarska: !farska };
  }

  // ---- Räkna ----
  function besok(fynd) {
    const V = [];
    for (const f of fynd) {
      let v = null, bast = BESOK_KM;
      for (const w of V) if (f.a - w.b <= BESOK_GLAPP) { const d = distKm(w, f); if (d <= bast) { bast = d; v = w; } }
      if (!v) V.push(v = { i: V.length, lat: f.lat, lon: f.lon, a: f.a, b: f.b, n: 0, dag: new Map(), span: [], fynd: [] });
      v.b = Math.max(v.b, f.b); v.n++; v.fynd.push(f);
      const d = Math.floor(f.a); v.dag.set(d, (v.dag.get(d) || 0) + 1);
      if (Math.floor(f.b) > d) v.span.push([d, Math.floor(f.b)]);
    }
    const vanligast = l => { const m = {}; l.forEach(x => { if (x) m[x] = (m[x] || 0) + 1; }); return Object.keys(m).sort((a, b) => m[b] - m[a])[0] || ''; };
    const med = fynd.filter(f => f.kommun);
    for (const v of V) {
      v.lat = v.fynd.reduce((s, f) => s + f.lat, 0) / v.n; v.lon = v.fynd.reduce((s, f) => s + f.lon, 0) / v.n;
      v.acc = Math.min(...v.fynd.map(f => f.acc));
      // bara grova positioner (skyddade arter): väg inte ihop dem, det skulle se ut som en exakt plats
      if (v.acc >= GROV) { const f = v.fynd.reduce((a, b) => b.acc < a.acc ? b : a); v.lat = f.lat; v.lon = f.lon; }
      v.lokal = vanligast(v.fynd.map(f => f.loc.split(',')[0].trim()));
      // de allra färskaste fynden saknar kommun: ta den från närmaste fynd som har en
      v.namn = vanligast(v.fynd.map(f => f.kommun));
      if (!v.namn) { let d = 15; for (const f of med) { const k = distKm(v, f); if (k < d) { d = k; v.namn = f.kommun; } } }
      v.namn ||= v.lokal || 'Okänd plats';
    }
    return V;
  }
  function lankar(V) {
    const ut = [];
    for (const a of V) for (const b of V) {
      const dt = b.a - a.b; if (a === b || dt <= 0 || dt > STEG_DAGAR) continue;
      const d = distKm(a, b); if (d > STEG_KM || d / Math.max(dt, .5) > KM_DYGN) continue;
      ut.push({ a: a.i, b: b.i, d, dt, pris: d + 2 * dt });
    }
    return ut.sort((x, y) => x.pris - y.pris);
  }
  // Billigast först; de steg man själv valt går före
  function koppla(L, valda) {
    const ut = new Map(), inn = new Map(), ta = l => { if (!ut.has(l.a) && !inn.has(l.b)) { ut.set(l.a, l); inn.set(l.b, l); } };
    valda.forEach(ta); L.forEach(ta);
    return { ut, inn };
  }
  function bedom(l, L) {
    const lika = L.filter(o => o !== l && (o.a === l.a || o.b === l.b) && o.pris <= l.pris * 1.5 + 10).length;
    if (l.d <= 15 || (l.d <= 40 && l.dt <= 14 && lika <= 1)) return 'troligt';
    if (l.d > 100 || lika >= 4 || (l.dt > 14 && l.d > 40)) return 'svagt';
    return 'möjligt';
  }
  function raknaSpar() {
    const { V, L, mal } = S, { ut, inn } = koppla(L, S.valda);
    const spar = [mal], steg = [];
    for (let l; spar.length <= MAX_STEG && (l = inn.get(spar[0].i)); ) { spar.unshift(V[l.a]); steg.unshift(l); }
    const bakat = spar.length;
    for (let l; spar.length < bakat + MAX_STEG && (l = ut.get(spar.at(-1).i)); ) { spar.push(V[l.b]); steg.push(l); }
    S.spar = spar; S.steg = steg.map(l => ({ ...l, tro: bedom(l, L) })); S.malNr = bakat - 1;
    // de andra individerna: spåren med flest rapporter under samma tid
    const med = new Set(spar), andra = [];
    for (const v of V) if (!inn.has(v.i) || med.has(V[inn.get(v.i).a])) {
      if (med.has(v)) continue;
      const k = [v]; for (let l; (l = ut.get(k.at(-1).i)) && !med.has(V[l.b]); ) k.push(V[l.b]);
      andra.push({ k, n: k.reduce((s, x) => s + x.n, 0) });
    }
    S.d0 = Math.floor(spar[0].a) - 4;
    S.slut = Math.min(idag() + 1, Math.floor(spar.at(-1).b) + 31);
    if (S.slut - S.d0 < 21) S.d0 = S.slut - 21;
    S.andra = andra.map(o => ({ ...o, k: o.k.filter(v => v.b >= S.d0 && v.a < S.slut) })).filter(o => o.k.some(v => v.n >= 5))
      .sort((a, b) => b.n - a.n).slice(0, 3).map((o, i) => ({ ...o, farg: ANDRA[i] }));
    // När figuren flyttar sig: under tystnaden mellan två besök, minst ett och ett halvt dygn så att det aldrig blir ett ryck
    S.resa = []; let fore = -Infinity;
    for (let k = 1; k < spar.length; k++) { const a = spar[k - 1].b, b = spar[k].a, m = (a + b) / 2;
      const t0 = Math.max(fore, Math.min(a + .5, m - .75)), t1 = Math.min(S.slut - .1, Math.max(t0 + .75, b, m + .75)); S.resa.push([t0, t1]); fore = t1; }
    S.perDag = new Map(); for (const s of spar) for (const [d, n] of s.dag) S.perDag.set(d, (S.perDag.get(d) || 0) + n);
    // en rad per plats i tidslinjen
    S.rader = [];
    for (const s of spar) { let r = S.rader.find(r => distKm(r, s) <= BESOK_KM); if (!r) S.rader.push(r = { lat: s.lat, lon: s.lon, namn: s.namn, lokal: s.lokal, s: [] }); r.s.push(s); s.rad = r; }
    for (const r of S.rader) r.visa = S.rader.some(o => o !== r && o.namn === r.namn) && r.lokal ? `${r.namn}, ${r.lokal}` : r.namn;
  }
  // Andra steg som också är möjliga: bakåt för stoppen till och med utgångspunkten, framåt för de senare
  function alternativ(nr) {
    const s = S.spar[nr], med = new Set(S.spar.map(x => x.i));
    const bak = nr <= S.malNr ? S.L.filter(l => l.b === s.i && !med.has(l.a)).slice(0, 2).map(l => ({ l, v: S.V[l.a], bak: true })) : [];
    const fram = nr >= S.malNr ? S.L.filter(l => l.a === s.i && !med.has(l.b)).slice(0, 2).map(l => ({ l, v: S.V[l.b] })) : [];
    return [...bak, ...fram];
  }
  // Hur länge var det tyst inom 10 km före besöket? Hämtas efter hand för stoppen i spåret.
  async function hamtaTyst(lista, id) {
    await mapLimit(lista.filter(s => s.tyst === undefined), 2, async s => {
      const f = Math.floor(s.a) - 1; let sist = null;
      try {
        const d = await getJSON(`${OCC}?datasetKey=${DATASET}${spParam(S.key)}&occurrenceStatus=PRESENT&geoDistance=${s.lat.toFixed(4)},${s.lon.toFixed(4)},10km&eventDate=1970-01-01,${iso(f)}&limit=0&facet=eventDate&facetLimit=5000`);
        for (const c of d.facets?.[0]?.counts || []) { const t = dygn(c.name.split('/').pop()); if (t && t.x < s.a && (sist === null || t.x > sist)) sist = t.x; }
      } catch { return; }
      if (S?.id !== id) return;
      for (const v of S.V) if (v !== s) for (const x of v.fynd) if (x.b < s.a && distKm(s, x) <= 10 && (sist === null || x.b > sist)) sist = x.b;
      s.tyst = sist === null ? null : Math.floor(s.a) - Math.floor(sist);
      tidslinje(); visa();
    });
  }
  const tystText = s => s.tyst === undefined ? '' : s.tyst === null ? 'aldrig rapporterad här förut'
    : `0 rapporter på ${s.tyst >= 700 ? `${(s.tyst / 365.25).toFixed(1).replace('.', ',').replace(',0', '')} år` : s.tyst >= 61 ? `${Math.round(s.tyst / 30.4)} månader` : dagar(s.tyst)} innan`;

  // ---- Rita ----
  let S = null, T = 0, raf = 0, karta = null, lager, linjer, figur, nummer = [];
  function bage(a, b, t) {
    const mx = (a.lat + b.lat) / 2 + (b.lon - a.lon) * .09, my = (a.lon + b.lon) / 2 - (b.lat - a.lat) * .3, u = 1 - t;
    return [u * u * a.lat + 2 * u * t * mx + t * t * b.lat, u * u * a.lon + 2 * u * t * my + t * t * b.lon];
  }
  const bagen = (a, b, n = 60) => Array.from({ length: n + 1 }, (_, k) => bage(a, b, k / n));
  const lugn = matchMedia('(prefers-reduced-motion: reduce)');
  let etiketter = [], linje = [];
  function ritaKarta() {
    if (!karta) {
      karta = L.map('spKarta', { zoomControl: !touchOnly, dragging: !touchOnly, zoomSnap: .1, zoomDelta: 1, minZoom: 4, maxZoom: 14 });
      karta.attributionControl.setPrefix(false);
      mjukZoom(karta, { medCtrl: true });
      lager = L.layerGroup().addTo(karta); linjer = L.layerGroup().addTo(karta);
      karta.on('zoomend', placeraNamn);
    }
    lager.clearLayers(); linjer.clearLayers(); nummer = []; etiketter = [];
    const lapp = (p, html, r, viktig, klass = '') => etiketter.push({ r, viktig, m: L.marker(p, { interactive: false, keyboard: false, icon: L.divIcon({ className: '', iconSize: [0, 0], html: `<div class="splapp ${klass}">${html}</div>` }) }).addTo(lager) });
    for (const o of S.andra) {
      o.k.forEach((v, i) => { if (i) L.polyline(bagen(o.k[i - 1], v, 30), { color: o.farg, weight: 1.5, dashArray: '2 5', opacity: .6, interactive: false }).addTo(lager);
        L.circleMarker([v.lat, v.lon], { radius: v.n >= 5 ? 6 : 3, color: '#fff', weight: 1.5, fillColor: o.farg, fillOpacity: .85, interactive: false }).addTo(lager); });
    }
    for (const r of S.rader) {
      if (Math.min(...r.s.map(s => s.acc)) >= GROV) L.circle([r.lat, r.lon], { radius: Math.min(...r.s.map(s => s.acc)), color: ROSA, weight: 1, dashArray: '3 4', fillOpacity: .06, interactive: false }).addTo(lager);
      const nr = r.s.map(s => S.spar.indexOf(s) + 1);
      const m = L.marker([r.lat, r.lon], { icon: L.divIcon({ className: '', html: `<div class="spnr${nr.length > 1 ? ' fler' : ''}">${nr.join(' · ')}</div>`, iconSize: [26, 26] }) }).addTo(lager);
      lapp([r.lat, r.lon], `${esc(r.visa)}<br><small>${r.s.map(s => dag(s.a)).join(', ')}</small>`, 14, true); nummer.push([m, r.s[0].a]);
      m.on('click', () => { stopp(); T = r.s.at(-1).b + .01; visa(); });
    }
    const namngivna = [...S.rader];
    for (const o of S.andra) for (const v of o.k) if (v.n >= 5 && !namngivna.some(r => distKm(r, v) <= BESOK_KM)) {
      namngivna.push(v); lapp([v.lat, v.lon], `${esc(v.namn)}<br><small>${spann(v)}</small>`, 8, false); }
    for (const [namn, lat, lon] of ORTER) if (!namngivna.some(v => v.namn === namn || distKm(v, { lat, lon }) < 12)) lapp([lat, lon], esc(namn), 0, false, 'ort');
    linje = S.steg.map((l, k) => { const svag = l.tro === 'svagt';
      return { p: bagen(S.spar[k], S.spar[k + 1]), t: 0, l: L.polyline([], { color: ROSA, weight: svag ? 2 : 3, dashArray: svag ? '2 7' : '7 7', opacity: svag ? .7 : .9, smoothFactor: 0, interactive: false }).addTo(linjer) }; });
    figur?.remove();
    figur = L.marker([S.spar[0].lat, S.spar[0].lon], { interactive: false, zIndexOffset: 1000, icon: L.divIcon({ className: 'spfigur', html: `<div><img src="${esc(S.bild)}" alt=""></div>`, iconSize: [52, 52], iconAnchor: [26, 60] }) }).addTo(karta);
    karta.invalidateSize();
    const p = S.rader.map(r => [r.lat, r.lon]);
    if (p.length > 1) karta.fitBounds(p, { paddingTopLeft: [56, 76], paddingBottomRight: [56, 64], maxZoom: 10, animate: false }); else karta.setView(p[0], 9, { animate: false });
    if (!karta.bakgrundLagd) { karta.bakgrundLagd = true; bakgrundskarta(karta, { ortsnamn: false }); }
    placeraNamn();
  }
  // Namnen får aldrig hamna på varandra eller på en siffra: prova under, höger, vänster och över.
  // Stoppen i spåret syns alltid, andra namn bara om de får plats.
  function placeraNamn() {
    if (!S?.rader) return;
    const pt = p => karta.latLngToContainerPoint(p), krock = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
    const tagna = S.rader.map(r => { const p = pt([r.lat, r.lon]), w = r.s.length > 1 ? 11 + 9 * r.s.length : 14; return [p.x - w, p.y - 14, p.x + w, p.y + 14]; });
    for (const o of S.andra) for (const v of o.k) if (v.n >= 5) { const p = pt([v.lat, v.lon]); tagna.push([p.x - 6, p.y - 6, p.x + 6, p.y + 6]); }
    const stor = karta.getSize();
    for (const e of etiketter) {
      const d = e.m.getElement()?.firstChild; if (!d) continue;
      const w = d.offsetWidth, h = d.offsetHeight, r = e.r + 2, p = pt(e.m.getLatLng());
      const val = e.r ? [[-w / 2, r], [r + 2, -h / 2], [-w - r - 2, -h / 2], [-w / 2, -h - r]] : [[-w / 2, -h / 2]];
      const ruta = ([x, y]) => [p.x + x, p.y + y, p.x + x + w, p.y + y + h];
      const bra = val.find(v => { const b = ruta(v); return b[0] > 2 && b[1] > 2 && b[2] < stor.x - 2 && b[3] < stor.y - 18 && !tagna.some(t => krock(b, t)); }) || (e.viktig ? val[0] : null);
      d.style.visibility = bra ? '' : 'hidden'; if (!bra) continue;
      d.style.left = `${bra[0]}px`; d.style.top = `${bra[1]}px`; tagna.push(ruta(bra));
    }
  }

  let W = 360; const X0 = 14, RH = 108, TOP = 36;
  const x = d => X0 + (d - S.d0) * (W - 2 * X0) / (S.slut - S.d0);
  function tidslinje() {
    W = Math.max(330, Math.min(640, el('spTid').clientWidth || 360));   // samma textstorlek i mobil och dator
    const rader = [...S.rader.map(r => ({ namn: `${r.s.map(s => S.spar.indexOf(s) + 1).join(' och ')}. ${r.visa}`, hoger: r.s[0].tyst === undefined ? '' : tystText(r.s[0]).replace(' innan', ` före ${dag(r.s[0].a)}`), besok: r.s, farg: ROSA })),
      ...S.andra.map(o => ({ namn: `Annan: ${o.k.filter(v => v.n >= 5).map(v => v.namn).filter((n, i, l) => n !== l[i - 1]).join(' → ')}`, hoger: '', besok: o.k, farg: o.farg }))];
    const H = TOP + rader.length * RH + 16, px = (W - 2 * X0) / (S.slut - S.d0);
    let h = '', k = 0;
    // månaderna som växlande fält, och datum var sjunde dag
    for (let d = S.d0; d < S.slut; k++) {
      const m = datum(d), n = Math.min(S.slut, Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1) / 864e5), b = (n - d) * px;
      h += `<rect x="${x(d)}" y="0" width="${b}" height="${H}" fill="${k % 2 ? '#fff' : '#f7f5f0'}"/>`;
      if (b > 26) h += `<text class="m" x="${x(d) + b / 2}" y="15" text-anchor="middle">${b > 62 ? MANADER[m.getUTCMonth()] : MON[m.getUTCMonth()]}</text>`;
      d = n;
    }
    for (let d = S.d0; d < S.slut; d++) { const n = datum(d).getUTCDate(); if (![1, 8, 15, 22].includes(n) || (px < 3 && n !== 1 && n !== 15)) continue;
      h += `<line x1="${x(d)}" x2="${x(d)}" y1="${TOP - 4}" y2="${H - 14}" stroke="#e6e3db"/><text class="d" x="${x(d)}" y="${TOP - 8}" text-anchor="middle">${n}</text><text class="d" x="${x(d)}" y="${H - 3}" text-anchor="middle">${n}</text>`; }
    rader.forEach((r, i) => {
      const y = TOP + i * RH + RH - 20, bredd = Math.max(2, Math.min(5, px * .85));
      const max = 46, namn = r.namn.length > max ? r.namn.slice(0, max - 1) + '…' : r.namn;
      h += `<text class="n" x="${X0}" y="${y - 68}">${esc(namn)}</text><text class="u" x="${X0}" y="${y - 54}">${esc(r.hoger)}</text>`
        + `<line x1="${X0}" x2="${W - X0}" y1="${y}" y2="${y}" stroke="#a9a69c" stroke-width="1.5"/>`;
      let slut = -99;
      for (const v of r.besok) {
        // "hörd under perioden": en tunn list över dagarna
        for (const [a, b] of v.span) h += `<rect x="${x(a)}" y="${y - 4}" width="${(b - a + 1) * px}" height="4" rx="2" fill="${r.farg}" opacity=".55"/>`;
        for (const [d, n] of v.dag) { if (d < S.d0 || d >= S.slut) continue; const hh = Math.min(30, 3 + Math.sqrt(n) * 3.2);
          h += `<rect x="${x(d + .5) - bredd / 2}" y="${y - hh}" width="${bredd}" height="${hh}" rx="1.5" fill="${r.farg}"/>`; }
        if (r.farg !== ROSA && v.n < 5) continue;
        const c = Math.max(46, Math.min(W - 46, (x(Math.max(S.d0, v.a)) + x(Math.min(S.slut, v.b))) / 2));
        if (c - slut < 72) { if (c - slut < 40) continue; h += `<text class="s" x="${c}" y="${y + 13}" text-anchor="middle" style="fill:${r.farg}">${spann(v)}</text>`; continue; }
        slut = c;
        h += `<text class="s" x="${c}" y="${y - 33}" text-anchor="middle" style="fill:${r.farg}">${antal(v.n, 'rapport', 'rapporter')}</text><text class="s" x="${c}" y="${y + 13}" text-anchor="middle" style="fill:${r.farg}">${spann(v)}</text>`;
      }
    });
    h += `<line id="spNu" y1="${TOP - 4}" y2="${H - 14}" stroke="#1d1f1c" stroke-width="1.2" opacity=".5"/><image id="spNuBild" href="${esc(S.bild)}" width="24" height="24" y="-1" style="image-rendering:pixelated"/>`;
    const svg = el('spTid'); svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.innerHTML = h;
  }
  // Dagarna direkt under kartan: spårets rapporter dag för dag, och en markör som går jämnt framåt
  function dagremsa() {
    const px = (W - 2 * X0) / (S.slut - S.d0), b = Math.max(2, Math.min(7, px * .8)), mx = Math.max(...S.perDag.values());
    let staplar = '', h = '';
    for (const [d, n] of S.perDag) { const hh = 4 + 22 * Math.sqrt(n / mx); staplar += `<rect x="${x(d + .5) - b / 2}" y="${32 - hh}" width="${b}" height="${hh}" rx="1.5"/>`; }
    for (let d = S.d0; d < S.slut; d++) { const n = datum(d).getUTCDate(), stor = n === 1, halv = [8, 15, 22].includes(n) && px >= 3; h += `<line x1="${x(d)}" x2="${x(d)}" y1="32" y2="${stor ? 40 : halv ? 38 : 35}" stroke="#b9b6ac"/>`;
      if ((stor || (halv && px * 7 > 38) || (n === 15 && px * 15 > 38)) && x(d) > 24 && x(d) < W - 24) h += `<text x="${x(d)}" y="51" text-anchor="middle"${stor ? ' style="font-weight:700"' : ''}>${dag(d)}</text>`; }
    const svg = el('spDagar'); svg.setAttribute('viewBox', `0 0 ${W} 58`);
    svg.innerHTML = `<clipPath id="spKlipp"><rect id="spGatt" x="0" y="0" width="0" height="33"/></clipPath><g fill="${ROSA}" opacity=".25">${staplar}</g><g fill="${ROSA}" clip-path="url(#spKlipp)">${staplar}</g>${h}`
      + `<line x1="${X0}" x2="${W - X0}" y1="32" y2="32" stroke="#b9b6ac" stroke-width="1.5"/><line id="spGatt2" x1="${X0}" x2="${X0}" y1="32" y2="32" stroke="${ROSA}" stroke-width="3" stroke-linecap="round"/><circle id="spKnopp" cy="32" r="7" fill="${ROSA}" stroke="#fff" stroke-width="2"/>`;
  }
  // Ett stopp i närbild, dag för dag
  function stoppet(nr) {
    const s = S.spar[nr], a = Math.floor(s.a), b = Math.floor(s.b);
    let f = a - 5, t = Math.max(b + 2, f + 11); if (t - f > 23) f = t - 23; if (t >= S.slut) t = S.slut - 1;
    const mx = Math.max(...s.dag.values()); let h = '', sum = 0;
    for (const [d, n] of s.dag) if (d <= T) sum += n;
    for (let d = f; d <= t; d++) { const n = s.dag.get(d) || 0, ej = d > T, dt = dag(d).split(' ');
      h += `<div class="${ej ? 'ej' : ''}${d === Math.floor(T) ? ' nu' : ''}"><i${!ej && n ? ` style="--h:${Math.round(4 + 40 * Math.sqrt(n / mx))}px"` : ''}>${!ej && n ? n : ''}</i>${dt[0]}<br>${d === f || dt[0] === '1' ? dt[1] : '&nbsp;'}</div>`; }
    const l = S.steg[nr - 1], ca = s.acc >= GROV || (l && S.spar[nr - 1].acc >= GROV) ? 'cirka ' : '';
    const rad = [tystText(s), l ? `${dagar(Math.max(1, Math.round(l.dt)))} och ${ca}${Math.round(l.d)} km från ${esc(S.spar[nr - 1].rad.visa)} <span class="sptro ${l.tro}">${l.tro}</span>` : S.spar.length > 1 ? 'här börjar spåret' : '',
      s.span.length ? 'rapporterad för en längre period, inte dag för dag' : '', s.acc >= GROV ? `grov position, ± ${Math.round(s.acc / 1000)} km` : ''].filter(Boolean);
    const alt = alternativ(nr).map((o, i) => `<button type="button" data-alt="${i}">${o.bak ? 'Från' : 'Till'} ${esc(o.v.namn)} ${dag(o.bak ? o.v.b : o.v.a)}<small>${Math.round(o.l.d)} km · ${antal(o.v.n, 'rapport', 'rapporter')}</small></button>`).join('');
    const sagt = [...new Map(s.fynd.filter(x => x.rm.length > 25).map(x => [x.rm, x])).values()].sort((p, q) => q.a - p.a).slice(0, 2);
    const html = `<h2><span>${nr + 1}. ${esc(s.rad.visa)}</span><b>${antal(sum, 'rapport', 'rapporter')}</b></h2><p>${rad.join('<br>')}</p><div class="spdagar${t - f > 16 ? ' tat' : ''}">${h}</div>`
      + sagt.map(x => `<blockquote>${esc(x.rm.length > 150 ? x.rm.slice(0, 148) + '…' : x.rm)} <small>${dag(x.a)}</small></blockquote>`).join('')
      + (alt ? `<div class="spalt"><span>Kan också vara</span>${alt}</div>` : '');
    if (S.html !== html) { S.html = html; S.stoppNr = nr; el('spStopp').innerHTML = html; }
  }
  const mjuk = t => t * t * t * (t * (6 * t - 15) + 10);
  let text0 = '';
  function visa() {
    const nu = el('spNu'); if (!S?.spar || !nu || !el('spKnopp')) return;
    const { spar, slut } = S, xx = x(Math.min(T, slut)); nu.setAttribute('x1', xx); nu.setAttribute('x2', xx);
    el('spNuBild').setAttribute('x', Math.min(W - 26, xx - 12));
    el('spKnopp').setAttribute('cx', xx); el('spGatt').setAttribute('width', xx); el('spGatt2').setAttribute('x2', xx);
    let i = -1; spar.forEach((s, k) => { if (s.a <= T) i = k; });
    // var figuren är, och linjen bakom den
    let pos = [spar[0].lat, spar[0].lon];
    S.resa.forEach(([t0, t1], k) => {
      const t = T >= t1 ? 1 : T <= t0 ? 0 : mjuk((T - t0) / (t1 - t0)), o = linje[k];
      if (t) pos = bage(spar[k], spar[k + 1], t);
      if (t !== o.t) { o.t = t; const n = Math.floor(t * 60); o.l.setLatLngs(t ? [...o.p.slice(0, n + 1), bage(spar[k], spar[k + 1], t)] : []); }
    });
    // texten
    const s = spar[Math.max(0, i)], n = spar[i + 1], d = Math.floor(Math.min(T, slut - 1));
    let sist = Math.floor(s.a); for (const k of s.dag.keys()) if (k <= d && k > sist) sist = k;
    for (const [a, b] of s.span) if (a <= T) sist = Math.max(sist, Math.min(b, d));
    const tyst = d - sist, idagN = s.dag.get(d), har = i >= 0 && !tyst, borta = i < 0 || tyst > 1;
    const rubrik = T >= slut ? (slut > idag() ? 'I dag' : dag(slut - 1)) : `${VDAG[datum(d).getUTCDay()]} ${dag(d)}`;
    const text = `${rubrik}<small>${i < 0 ? 'inga rapporter än' : har ? `${esc(s.rad.visa)}: ${idagN ? antal(idagN, 'rapport', 'rapporter') : 'rapporterad'}`
      : T >= slut ? `${esc(s.rad.visa)}: ${tyst === 1 ? 'senast rapporterad i går' : `inga rapporter på ${dagar(tyst)}, och inget möjligt nytt fynd`}`
      : `${esc(s.rad.visa)}: inga rapporter på ${dagar(tyst)}`}</small>`;
    if (text !== text0) { text0 = text; el('spLage').innerHTML = text; el('spNuBild').setAttribute('opacity', borta ? .4 : 1); }
    // Leaflet avrundar till hela bildpunkter: lägg till resten, annars går figuren i små ryck. Ett litet skutt per dag med rapporter.
    figur.setLatLng(pos); const fe = figur.getElement(); fe.classList.toggle('tyst', borta);
    const p = karta.project(pos).subtract(karta.getPixelOrigin()), q = p.round(), hopp = raf && har && !lugn.matches ? 8 * Math.sin(Math.PI * (T - Math.floor(T))) : 0;
    fe.firstChild.style.transform = `translate3d(${(p.x - q.x).toFixed(2)}px,${(p.y - q.y - hopp).toFixed(2)}px,0)`;
    nummer.forEach(([m, a]) => m.getElement()?.firstChild.classList.toggle('v', a > T));
    stoppet(i >= 0 && n && T > Math.min(s.b + 3, (s.b + n.a) / 2) ? i + 1 : Math.max(0, i));
  }
  function stopp() { cancelAnimationFrame(raf); raf = 0; el('spSpela').textContent = '▶'; el('spStopp').style.minHeight = ''; }
  el('spSpela').onclick = () => {
    if (!S?.spar) return;
    if (raf) { stopp(); visa(); return; }
    if (T >= S.slut) T = S.spar[0].a - 1.5;
    el('spSpela').textContent = '❚❚';
    // alla dagar går lika fort: tre dagar per sekund, lite fortare bara om spåret är riktigt långt
    const fart = Math.max(3, (S.slut - S.d0) / 26); let f = performance.now();
    el('spStopp').style.minHeight = `${el('spStopp').offsetHeight}px`;   // så att sidan inte hoppar medan den spelar
    const ett = n => { const dt = Math.max(0, Math.min(100, n - f)) / 1000; f = n; T += dt * fart;
      if (T >= S.slut) { T = S.slut; stopp(); visa(); return; }
      raf = requestAnimationFrame(ett); visa(); };
    raf = requestAnimationFrame(ett);
  };
  for (const svg of [el('spTid'), el('spDagar')]) { // dra i dagarna eller i tidslinjen
    let ner = false;
    const till = e => { if (!S?.spar) return; const b = svg.getBoundingClientRect(), px = (W - 2 * X0) / (S.slut - S.d0);
      stopp(); T = Math.max(S.d0, Math.min(S.slut, S.d0 + ((e.clientX - b.left) / b.width * W - X0) / px)); visa(); };
    svg.onpointerdown = e => { ner = true; svg.setPointerCapture(e.pointerId); };
    svg.onpointermove = e => { if (ner) till(e); };
    svg.onpointerup = e => { if (ner) till(e); ner = false; };
    svg.onpointercancel = () => { ner = false; };
  }
  el('spStopp').onclick = e => {
    const b = e.target.closest('[data-alt]'); if (!b) return;
    const { l } = alternativ(S.stoppNr)[+b.dataset.alt];
    // valet ersätter tidigare val som rör samma besök
    S.valda = [l, ...S.valda.filter(o => o.a !== l.a && o.b !== l.b)];
    ritaAllt();
    el('spKarta').scrollIntoView({ behavior: 'smooth', block: 'center' });
  };
  function ritaAllt() {
    stopp(); raknaSpar(); S.html = ''; T = S.slut;
    let km = 0; S.steg.forEach(l => { km += l.d; });
    const n = S.spar.length;
    el('spSumma').textContent = n === 1 ? 'Inget spår till andra platser' : `${n} stopp · ${dagar(Math.floor(S.spar.at(-1).b) - Math.floor(S.spar[0].a) + 1)} · ${Math.round(km / 10) * 10} km`;
    el('spOm').hidden = !S.valda.length;
    ritaKarta(); tidslinje(); dagremsa(); visa();
    hamtaTyst(S.spar, S.id);
  }
  el('spOm').onclick = () => { S.valda = []; ritaAllt(); };

  const besked = t => { el('spInnehall').hidden = true; el('spBesked').hidden = false; el('spBesked').textContent = t; };
  async function starta(mal) {
    const id = {}; S = { id, key: mal.key, valda: [] };
    const namn = nameOf(mal.key), pal = palettes[mal.key];
    S.bild = markorer.has(String(mal.key)) || !pal ? (harBild(mal.key, mal.gid) ? fagelBild(mal.key, true, mal.gid) : GROUP_IMG[mal.gid]) : pal.sprite;
    stopp(); el('spNamn').textContent = `Möjligt spår av ${namn.toLowerCase()}`; el('spSumma').textContent = ''; el('spBild').src = S.bild; el('spOm').hidden = true;
    besked('Hämtar fynden…');
    try {
      await edgeReady;
      const d = await hamta(mal.key, mal.here, mal.last);
      if (S.id !== id) return;
      if (d.formanga) return besked(`${namn} rapporteras på för många ställen just nu för att gå att följa: ${fmtN(d.formanga)} fynd inom ${RAD} km på två månader.`);
      const V = besok(d.fynd);
      if (V.length > MAX_BESOK) return besked(`${namn} rapporteras på för många ställen just nu för att gå att följa: ${V.length} platser inom ${RAD} km på två månader.`);
      const L0 = Math.floor(dygn(mal.last).x);
      const nara = V.filter(v => v.fynd.some(f => distKm(mal.here, f) <= HOME_KM + 1 && Math.floor(f.b) <= L0)).sort((a, b) => b.b - a.b)[0];
      if (!nara) return besked('Kunde inte hitta fyndet att utgå från. Försök igen om en stund.');
      Object.assign(S, { V, L: lankar(V), mal: nara });
      el('spBesked').hidden = !d.utanFarska; el('spBesked').textContent = d.utanFarska ? 'De senaste dagarnas fynd kunde inte hämtas just nu.' : '';
      el('spInnehall').hidden = false;
      ritaAllt();
    } catch (e) { console.warn('Spåra:', e); if (S.id === id) besked('Kunde inte hämta fynden just nu. Försök igen om en stund.'); }
  }
  // Öppnas från startsidan. Valet sparas så att sidan tål att laddas om.
  const MAL = 'artappen.spara'; let oppen = '';
  window.sparaArt = mal => { try { sessionStorage.setItem(MAL, JSON.stringify(mal)); } catch {} oppen = ''; location.hash = '#spara'; };
  window.visaSpara = async () => {
    let m = null; try { m = JSON.parse(sessionStorage.getItem(MAL)); } catch {}
    if (!m) { location.hash = '#hem'; return; }
    const id = JSON.stringify(m); if (id === oppen) { karta?.invalidateSize(); return; }
    oppen = id; await Promise.all([taxaReady, rarityReady]); if (oppen === id) starta(m);
  };
  window.stoppaSpara = () => { if (raf) { stopp(); visa(); } };
  if (location.hash === '#spara') window.visaSpara();
}
