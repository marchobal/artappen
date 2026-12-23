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
  const strecka = (a, b, t, stil) => L.polyline(Array.from({ length: 25 }, (_, k) => bage(a, b, t * k / 24)), stil);
  function ritaKarta() {
    if (!karta) {
      karta = L.map('spKarta', { zoomControl: false, scrollWheelZoom: false, dragging: !touchOnly, zoomSnap: .1 });
      karta.attributionControl.setPrefix(false);
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 13, className: 'basemap', attribution: '© OpenStreetMap · Data: SLU Artdatabanken, GBIF' }).addTo(karta);
      lager = L.layerGroup().addTo(karta); linjer = L.layerGroup().addTo(karta);
    }
    lager.clearLayers(); nummer = [];
    const lapp = (m, v, text, y) => m.bindTooltip(`${esc(v)}<br><small>${text}</small>`, { permanent: true, direction: 'bottom', offset: [0, y], className: 'splapp' });
    for (const o of S.andra) {
      o.k.forEach((v, i) => { if (i) strecka(o.k[i - 1], v, 1, { color: o.farg, weight: 1.5, dashArray: '2 5', opacity: .55, interactive: false }).addTo(lager);
        const m = L.circleMarker([v.lat, v.lon], { radius: v.n >= 5 ? 6 : 3, color: '#fff', weight: 1.5, fillColor: o.farg, fillOpacity: .75 }).addTo(lager);
        if (v.n >= 5 && !S.rader.some(r => distKm(r, v) <= BESOK_KM)) lapp(m, v.namn, spann(v), 6); });
    }
    for (const r of S.rader) {
      if (Math.min(...r.s.map(s => s.acc)) >= GROV) L.circle([r.lat, r.lon], { radius: Math.min(...r.s.map(s => s.acc)), color: ROSA, weight: 1, dashArray: '3 4', fillOpacity: .06, interactive: false }).addTo(lager);
      const nr = r.s.map(s => S.spar.indexOf(s) + 1);
      const m = L.marker([r.lat, r.lon], { icon: L.divIcon({ className: '', html: `<div class="spnr${nr.length > 1 ? ' fler' : ''}">${nr.join(' · ')}</div>`, iconSize: [26, 26] }) }).addTo(lager);
      lapp(m, r.visa, r.s.map(s => dag(s.a)).join(', '), 10); nummer.push([m, r.s[0].a]);
      m.on('click', () => { stopp(); T = r.s.at(-1).b + .01; visa(); });
    }
    figur?.remove();
    figur = L.marker([S.spar[0].lat, S.spar[0].lon], { interactive: false, zIndexOffset: 1000, icon: L.divIcon({ className: 'spfigur', html: `<img src="${esc(S.bild)}" alt="">`, iconSize: [52, 52], iconAnchor: [26, 60] }) }).addTo(karta);
    karta.invalidateSize();
    const p = S.rader.map(r => [r.lat, r.lon]);
    if (p.length > 1) karta.fitBounds(p, { paddingTopLeft: [56, 70], paddingBottomRight: [56, 64], maxZoom: 10 }); else karta.setView(p[0], 9);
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
  function visa() {
    const nu = el('spNu'); if (!S?.spar || !nu) return;
    const { spar, slut } = S, xx = x(Math.min(T, slut)); nu.setAttribute('x1', xx); nu.setAttribute('x2', xx);
    let i = -1; spar.forEach((s, k) => { if (s.a <= T) i = k; });
    linjer.clearLayers();
    const drag = (k, t) => strecka(spar[k - 1], spar[k], t, { color: ROSA, weight: S.steg[k - 1].tro === 'svagt' ? 1.5 : 2.5, dashArray: S.steg[k - 1].tro === 'svagt' ? '2 7' : '6 7', opacity: S.steg[k - 1].tro === 'svagt' ? .6 : .85, interactive: false }).addTo(linjer);
    for (let k = 1; k <= i; k++) drag(k, 1);
    const s = spar[Math.max(0, i)], n = spar[i + 1]; let pos = [s.lat, s.lon], text, borta = i < 0;
    const tyst = Math.floor(Math.min(T, slut - 1)) - Math.floor(s.b);
    if (i < 0) text = `${dag(T)}<small>inga rapporter än</small>`;
    else if (T >= slut) { borta = tyst > 1; text = `${slut > idag() ? 'I dag' : dag(slut - 1)}<small>${esc(s.rad.visa)}: ${tyst <= 0 ? 'rapporterad i dag' : tyst === 1 ? 'senast rapporterad i går' : `inga rapporter på ${dagar(tyst)}, och inget möjligt nytt fynd`}</small>`; }
    else if (T <= s.b + 1) {
      // tysta dagar mitt i ett besök visas också som tysta
      let sist = Math.floor(s.a); for (const d of s.dag.keys()) if (d <= T && d > sist) sist = d;
      for (const [a, b] of s.span) if (a <= T) sist = Math.max(sist, Math.min(b, Math.floor(T)));
      const u = Math.floor(T) - sist; borta = u > 1;
      text = `${dag(T)}<small>${esc(s.rad.visa)}${borta ? `: inga rapporter på ${dagar(u)}` : ''}</small>`;
    }
    else { borta = true; text = `${dag(T)}<small>inga rapporter på ${dagar(Math.max(1, tyst))}</small>`;
      if (n) { const t = Math.min(1, (T - s.b - 1) / Math.max(.1, n.a - s.b - 1)); pos = bage(s, n, t); drag(i + 1, t); } }
    figur.setLatLng(pos); const fe = figur.getElement(); fe.classList.toggle('tyst', borta); fe.classList.toggle('hopp', !borta && !!raf);
    nummer.forEach(([m, a]) => m.getElement()?.firstChild.classList.toggle('v', a > T));
    const b = el('spNuBild'); b.setAttribute('x', Math.min(W - 26, xx - 12)); b.setAttribute('opacity', borta ? .4 : 1);
    el('spLage').innerHTML = text;
    stoppet(i >= 0 && n && T > Math.min(s.b + 3, (s.b + n.a) / 2) ? i + 1 : Math.max(0, i));
  }
  function stopp() { cancelAnimationFrame(raf); raf = 0; el('spSpela').textContent = '▶'; }
  el('spSpela').onclick = () => {
    if (!S?.spar) return;
    if (raf) { stopp(); visa(); return; }
    if (T >= S.slut) T = S.spar[0].a - 1.5;
    el('spSpela').textContent = '❚❚';
    const fart = Math.max(5, (S.slut - S.d0) / 8); let f = performance.now();
    const ett = n => { const dt = Math.min(250, n - f) / 1000; f = n;
      const s = S.spar.find(s => T >= s.a && T <= s.b + 1);
      T += dt * (s ? Math.max(1.1, (s.b - s.a) / 1.6) : fart);
      if (T >= S.slut) { T = S.slut; stopp(); visa(); return; }
      raf = requestAnimationFrame(ett); visa(); };
    raf = requestAnimationFrame(ett);
  };
  { // dra i tidslinjen
    const svg = el('spTid'); let ner = false;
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
    ritaKarta(); tidslinje(); visa();
    hamtaTyst(S.spar, S.id);
  }
  el('spOm').onclick = () => { S.valda = []; ritaAllt(); };

  const besked = t => { el('spInnehall').hidden = true; el('spBesked').hidden = false; el('spBesked').textContent = t; };
  async function starta(mal) {
    const id = {}; S = { id, key: mal.key, valda: [] };
    const namn = nameOf(mal.key), pal = palettes[mal.key];
    S.bild = markorer.has(String(mal.key)) || !pal ? (mal.gid === 'birds' ? fagelBild(mal.key, true) : GROUP_IMG[mal.gid]) : pal.sprite;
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
