#!/usr/bin/env python3
"""Topplistor och höjdpunkter för alla kommuner, till startsidan och topplistorna.

    security find-generic-password -s api.artdatabanken.se -a sos -w | python3 tools/topplistor.py MELLANLAGRING [--hamta-aret] [--dag 2026-05-20 --ut MAPP]

Hämtar de senaste 30 dagarnas fynd i hela landet från SLU Artdatabanken (SOS), dag för dag, och skriver en fil per kommun:
data/kommun/<kommunkod>.json med topplistor för veckan, månaden och året, och veckans höjdpunkter (tools/hojdpunkter.py).

Året är nästan fem miljoner fynd. Det hämtas bara en gång, med --hamta-aret (ett par timmar), och ligger sedan i MELLANLAGRING/aret.gz.
Varje natt läggs dagen som blivit äldre än en månad till. Utan den filen bygger namnen på månaden,
och "I år" finns bara så länge årets alla dagar ryms i månaden, alltså till slutet av januari.
Hela namn finns bara i minnet och i mellanlagringen. Den ska aldrig in i projektet eller sparas på GitHub.
I filerna heter alla förnamn + den art de rapporterat flest gånger det senaste året: Jan Talgoxe, Mats Kråka.
Perioder med färre än MINST_PERSONER personer visas inte alls: där skulle det synas vem som är vem.
Körs varje natt på GitHub (.github/workflows/topplistor.yml).
"""
import array, collections as C, concurrent.futures as cf, csv, datetime as D, gzip, io, json, math, pathlib, pickle, re, sys, threading, zipfile, time, urllib.error, urllib.request

ROT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT / "tools"))
GRUPPER = {"birds": [4000104], "mammals": [4000107], "herps": [4000105, 3000297, 3000296]}
FALT = ["taxon.scientificName", "taxon.vernacularName", "taxon.taxonRank", "location.decimalLatitude", "location.decimalLongitude", "location.coordinateUncertaintyInMeters",
        "location.locality", "location.municipality", "event.startDate", "occurrence.recordedBy", "occurrence.isPositiveObservation", "occurrence.individualCount"]
IDAG = D.date.today()
ANTAL, MINST_PERSONER, SIDA = 10, 5, 1000


# Artdatabanken tillåter ungefär 60 anrop i minuten på nyckeln, och appens mellanserver använder samma nyckel.
# Därför hålls en jämn takt: ett anrop per TAKT sekunder. Året är många anrop och går långsammare, så att appen får plats.
TAKT, _las, _nasta = 1.2, threading.Lock(), [0.0]
SOS = "https://api.artdatabanken.se/species-observation-system/v1/"


def fraga(nyckel, vag, kropp):
    with _las:
        nu = time.monotonic(); start = max(nu, _nasta[0]); _nasta[0] = start + TAKT
    time.sleep(max(0, start - nu))
    # Appens mellanserver delar nyckeln: högst två anrop åt gången, och vänta när Artdatabanken säger ifrån
    for forsok in range(8):
        try:
            r = urllib.request.Request(SOS + "Observations/" + vag, data=json.dumps(kropp).encode(), headers={
                "content-type": "application/json", "Ocp-Apim-Subscription-Key": nyckel, "User-Agent": "ArtappenTools/1.1"})
            return json.load(urllib.request.urlopen(r, timeout=90))
        except (urllib.error.URLError, TimeoutError) as e:
            if getattr(e, "code", 0) in (400, 401, 403): raise
            vanta = getattr(e, "headers", None) and e.headers.get("Retry-After") or ""
            paus = min(120, int(vanta) + 1 if vanta.isdigit() else 5 * 2 ** forsok)
            print("väntar", paus, "s:", getattr(e, "code", e), flush=True); time.sleep(paus)
    raise SystemExit("Artdatabanken svarar inte")


def sida(nyckel, dag, grupp, skip, ordning="Asc"):
    return fraga(nyckel, f"Search?skip={skip}&take={SIDA}&sortBy=event.startDate&sortOrder={ordning}", {
        "taxon": {"ids": GRUPPER[grupp], "includeUnderlyingTaxa": True}, "dataProvider": {"ids": [1]},
        "date": {"startDate": dag, "endDate": dag, "dateFilterType": "OnlyStartDate"}, "output": {"fields": FALT}})


def hamta(nyckel, dag, mapp, grupper):
    """En dags fynd: [[latin, rang, lat, lon, osäkerhet, lokal, dag, vilka, svenskt namn, tid, antal, grupp, kommunkod, kommun], ...]"""
    fil = mapp / f"{dag}-{'-'.join(grupper)}.json.gz"
    if fil.exists() and (time.time() - fil.stat().st_mtime < 72000 or D.date.fromisoformat(dag) < IDAG - D.timedelta(days=40)): return json.load(gzip.open(fil, "rt"))
    rader = []
    for g in grupper:
        poster, skip, tot = {}, 0, 1
        while skip < min(tot, 49000):
            d = sida(nyckel, dag, g, skip); tot = d["totalCount"]
            poster.update(((skip, i), x) for i, x in enumerate(d["records"])); skip += SIDA
        # Artdatabanken lämnar högst 50 000 per fråga: resten av en stor dag tas bakifrån
        for bak in range(0, max(0, tot - 49000), SIDA):
            d = sida(nyckel, dag, g, bak, "Desc")
            poster.update(((tot - 1 - bak - i, -1), x) for i, x in enumerate(d["records"]) if tot - 1 - bak - i >= 49000)
        for x in poster.values():
            t, l, h = x.get("taxon") or {}, x.get("location") or {}, x.get("occurrence") or {}
            k = l.get("municipality") or {}
            if h.get("isPositiveObservation") is False or not k.get("featureId"): continue
            try: n = int(h.get("individualCount") or 1)
            except ValueError: n = 1
            tid = x["event"]["startDate"]
            rader.append([t.get("scientificName"), t.get("taxonRank"), l.get("decimalLatitude"), l.get("decimalLongitude"), l.get("coordinateUncertaintyInMeters") or 0,
                          l.get("locality") or "", tid[:10], h.get("recordedBy") or "", t.get("vernacularName") or "", tid[:16], n, g, k["featureId"], k["name"]])
    with gzip.open(fil, "wt", compresslevel=3) as f: json.dump(rader, f, ensure_ascii=False)
    return rader


def dagar(fran, till): return [str(fran + D.timedelta(days=i)) for i in range((till - fran).days + 1)]


# ---- Observatörerna ----
def personer(s):
    """Alla som var med och såg fågeln. "Via"/"genom" är den som rapporterat åt någon annan."""
    ut = []
    for n in s.split(","):
        n = re.sub(r"^(via|genom)\s+", "", n.strip(), flags=re.I)
        if n and " " in n and not INTE_PERSON.search(n): ut.append(n)
    return ut
# Klubbar, projekt och skolor rapporterar också, men är inga personer
INTE_PERSON = re.compile(r"\d|okänd|anonym|förening|klubb|kommun|länsstyrelse|projekt|station|artportalen|inventering|museum|museet|skola|grupp|sällskap|universitet|@|\b(OF|AB|OK|SOF|NOF|SLU|m\.? ?fl)\b", re.I)
fornamn = lambda n: n.split()[0]


def art(namn, rang):
    """Arten, även för underarter. Hybrider, släkten och obestämda räknas inte som arter."""
    if not namn or rang not in ("species", "subspecies") or " x " in namn or "×" in namn: return None
    d = namn.split()
    return " ".join(d[:2]) if len(d) > 1 else None


def observatorer(rader):
    arter, fynd = C.defaultdict(set), C.Counter()
    for r in rader:
        a = art(r[0], r[1])
        for n in set(personer(r[7])):
            fynd[n] += 1
            if a: arter[n].add(a)
    topp = lambda c: [[n, v] for n, v in sorted(c, key=lambda x: (-x[1], x[0]))[:ANTAL]]
    return {"alla": [n for n, _ in fynd.most_common()], "personer": len(fynd), "arter": topp((n, len(a)) for n, a in arter.items()), "fynd": topp(fynd.items())}


def heter(ordning, fav):
    """{hela namnet: "Jan Talgoxe"} i en kommun. Den som rapporterat mest väljer först. Är namnet upptaget tas personens nästa art."""
    ut, tagna = {}, set()
    for n in ordning:
        val = [f"{fornamn(n)} {a}" for a in fav.get(n, [])]
        ut[n] = next((v for v in val if v not in tagna), fornamn(n)); tagna.add(ut[n])
    return ut


# ---- Platserna ----
# Lokaler inom RADIE km från en välbesökt lokal räknas som samma plats. Poängen är summan av roten ur antalet dagar per person:
# många olika besökare väger tyngre än en som rapporterar varje dag hemifrån. Den avgör vilka lokaler som drar till sig andra och vilket namn
# platsen får. Listan rankas på antal besökare, och platser med för få personer tas inte med.
RADIE = .5


def namndelar(lokal):
    d = [x.strip() for x in lokal.split(",") if x.strip()]
    if len(d) > 1 and re.fullmatch(r"[A-ZÅÄÖ][a-zåäö]{1,3}", d[-1]): d.pop()                 # landskapet
    return [x for x in d if not re.search(r"\d|\(|obs |lgh|matning|parkering", x, re.I)]     # adresser och anvisningar duger inte som namn


def breda(rader, o):
    """Namn som används över ett stort område, som "Nyköping", säger inte var. Räknas ur hela året så att de syns även en lugn vecka."""
    kx, var = 111.2 * math.cos(math.radians(o["lat"])), C.defaultdict(set)
    for r in rader:
        if r[2] is None or r[4] > 1500: continue
        for x in namndelar(r[5]): var[x].add((round(r[2], 4) * 111.2, round(r[3], 4) * kx))

    def spridning(P):
        c = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))
        return sorted(math.dist(p, c) for p in P)[int(len(P) * .8)] if len(P) > 1 else 0
    return {x for x, P in var.items() if spridning(P) > 1.8}


def platser(rader, o, brett, minst):
    kx = 111.2 * math.cos(math.radians(o["lat"]))
    lok = {}
    for r in rader:
        if r[2] is None or r[4] > 1500 or not r[5]: continue
        l = lok.setdefault((r[5], round(r[2], 4), round(r[3], 4)), {"p": (r[2] * 111.2, r[3] * kx), "b": set()})
        for n in personer(r[7]): l["b"].add((n, r[6]))
    poang = lambda b: sum(math.sqrt(x) for x in C.Counter(n for n, _ in b).values())
    lok = [{**l, "n": k[0], "s": poang(l["b"])} for k, l in lok.items() if l["b"]]
    for l in lok: l["d"] = namndelar(l["n"])
    ruta, tagna, ut = C.defaultdict(list), set(), []
    cell = lambda p: (int(p[0] // RADIE), int(p[1] // RADIE))
    for l in lok: ruta[cell(l["p"])].append(l)
    for c in sorted(lok, key=lambda l: (-l["s"], l["n"])):
        if id(c) in tagna: continue
        x, y = cell(c["p"])
        m = [l for i in (-1, 0, 1) for j in (-1, 0, 1) for l in ruta.get((x + i, y + j), []) if id(l) not in tagna and math.dist(l["p"], c["p"]) <= RADIE]
        tagna.update(map(id, m))
        w = C.Counter()
        for l in m:
            for i, x in enumerate(l["d"]):
                if x not in brett: w[x] += l["s"] * (1.3 if i and i == len(l["d"]) - 1 else 1)
        if not w: continue
        ut.append({"namn": max(w, key=lambda n: (w[n], n)), "p": c["p"], "b": set().union(*(l["b"] for l in m))})
    ihop = []
    for g in ut:                                                                             # samma namn i närheten är samma plats
        h = next((h for h in ihop if h["namn"] == g["namn"] and math.dist(h["p"], g["p"]) < 6), None)
        if h: h["b"] |= g["b"]
        else: ihop.append(g)
    klar = [(len({n for n, _ in g["b"]}), g) for g in ihop]                                  # rankas på antal besökare, det som visas
    klar = sorted((k for k in klar if k[0] >= minst), key=lambda k: (-k[0], -len(k[1]["b"]), k[1]["namn"]))[:ANTAL]
    return [{"namn": g["namn"], "lat": round(g["p"][0] / 111.2, 4), "lon": round(g["p"][1] / kx, 4), "personer": n, "besok": len(g["b"])} for n, g in klar]


def mitten(rader):
    la = sorted(r[2] for r in rader if r[2] is not None)
    return {"lat": la[len(la) // 2] if la else 60}


def lista(rader, fran, minst, brett, namn):
    """Topplistorna för en period, eller None om för få personer rapporterat"""
    obs = observatorer(rader); del obs["alla"]
    if obs["personer"] < MINST_PERSONER: return None
    for m in ("arter", "fynd"): obs[m] = [[namn[n], v] for n, v in obs[m]]            # bara de här namnen lämnar funktionen
    return {"fran": str(fran), "till": str(IDAG), "fynd": len(rader), "observatorer": obs, "platser": platser(rader, mitten(rader), brett, minst)}


class Aret:
    """Fågelfynden från ett år tillbaka fram till för en månad sedan, packade som heltal: miljontals rader ryms annars inte i minnet"""
    def __init__(s): s.post, s.poster, s.vem, s.namn, s.rader, s.till = {}, [], {}, [], {}, None

    def nr(s, d, l, x):
        if x not in d: d[x] = len(l); l.append(x)
        return d[x]

    def lagg(s, rader):
        for r in rader:
            s.rader.setdefault(r[12], array.array("I")).extend((s.nr(s.post, s.poster, (r[0], r[1], r[2], r[3], r[4], r[5], r[8])), D.date.fromisoformat(r[6]).toordinal(), s.nr(s.vem, s.namn, r[7])))

    def kommun(s, k, fran):
        a, dag, tidigast = s.rader.get(k, ()), {}, fran.toordinal()
        for i in range(0, len(a), 3):
            d = a[i + 1]
            if d < tidigast: continue
            p = s.poster[a[i]]
            yield (p[0], p[1], p[2], p[3], p[4], p[5], dag.get(d) or dag.setdefault(d, str(D.date.fromordinal(d))), s.namn[a[i + 2]], p[6])

    def spara(s, fil):
        with gzip.open(fil, "wb", compresslevel=5) as f: pickle.dump((s.poster, s.namn, s.rader, s.till), f, protocol=5)

    def las(fil):
        s = Aret()
        with gzip.open(fil) as f: s.poster, s.namn, s.rader, s.till = pickle.load(f)
        s.post, s.vem = {x: i for i, x in enumerate(s.poster)}, {x: i for i, x in enumerate(s.namn)}
        return s


def exportera(nyckel, dag1, dag2, koder):
    """Upp till 25 000 fynd i ett anrop. Artdatabanken tillåter ungefär en export i minuten, utan att det tar av appens anrop."""
    kropp = json.dumps({"taxon": {"ids": GRUPPER["birds"], "includeUnderlyingTaxa": True}, "dataProvider": {"ids": [1]},
                        "date": {"startDate": dag1, "endDate": dag2, "dateFilterType": "OnlyStartDate"}}).encode()
    for _ in range(12):
        try:
            b = urllib.request.urlopen(urllib.request.Request(SOS + "Exports/Download/Csv?outputFieldSet=Minimum&propertyLabelType=PropertyName&cultureCode=sv-SE&gzip=true", data=kropp,
                headers={"content-type": "application/json", "Ocp-Apim-Subscription-Key": nyckel, "User-Agent": "ArtappenTools/1.1"}), timeout=300).read(); break
        except (urllib.error.URLError, TimeoutError) as e:
            if getattr(e, "code", 0) in (400, 401, 403): raise
            time.sleep(int((getattr(e, "headers", None) or {}).get("Retry-After") or 60) + 1)
    else: raise SystemExit("Exporten svarar inte")
    z = zipfile.ZipFile(io.BytesIO(b)); fil = next(n for n in z.namelist() if n.endswith(".csv"))
    tal = lambda x: float(x) if x else None
    return [[r["ScientificName"], r["TaxonRank"], tal(r["DecimalLatitude"]), tal(r["DecimalLongitude"]), tal(r["CoordinateUncertaintyInMeters"]) or 0, r["Locality"], r["StartDate"][:10],
             r["RecordedBy"], r["VernacularName"], "", 1, "birds", koder[r["Municipality"]], r["Municipality"]]
            for r in csv.DictReader(io.StringIO(z.read(fil).decode("utf-8-sig")), delimiter="\t") if r["IsPositiveObservation"] != "False" and r["Municipality"] in koder]


def hamta_aret(nyckel, mapp, fran, till):
    """Hela året, en gång. Små dagar slås ihop till exporter, och dagar som är för stora för en export hämtas sida för sida samtidigt."""
    global TAKT
    snabb, TAKT = TAKT, 2.2
    koder = {n: k for k, n in json.loads((ROT / "data/kommunrutor.json").read_text())["kommuner"].items()}
    antal = {d: fraga(nyckel, "Count", {"taxon": {"ids": GRUPPER["birds"], "includeUnderlyingTaxa": True}, "dataProvider": {"ids": [1]},
                                        "date": {"startDate": d, "endDate": d, "dateFilterType": "OnlyStartDate"}}) for d in dagar(fran, till)}
    grupper, stora = [], [d for d, n in antal.items() if n > 24000]
    for d, n in antal.items():
        if n > 24000: grupper.append(None)
        elif grupper and grupper[-1] and grupper[-1][2] + n <= 24000: grupper[-1][1] = d; grupper[-1][2] += n
        else: grupper.append([d, d, n])
    grupper = [g for g in grupper if g]
    print(sum(antal.values()), "fynd:", len(grupper), "exporter och", len(stora), "stora dagar", flush=True)
    A, las = Aret(), threading.Lock()
    def export():
        for i, g in enumerate(grupper):
            fil = mapp / f"export-{g[0]}-{g[1]}.json.gz"
            if fil.exists(): R = json.load(gzip.open(fil, "rt"))
            else:
                R = exportera(nyckel, g[0], g[1], koder)
                with gzip.open(fil, "wt", compresslevel=3) as f: json.dump(R, f, ensure_ascii=False)
            with las: A.lagg(R)
            if i % 10 == 0: print("export", i + 1, "av", len(grupper), g[1], len(R), flush=True)
    def sidor():
        for d in stora:
            R = hamta(nyckel, d, mapp, ["birds"])
            with las: A.lagg(R)
    with cf.ThreadPoolExecutor(2) as ex:
        for f in [ex.submit(export), ex.submit(sidor)]: f.result()
    TAKT = snabb; n = sum(len(a) for a in A.rader.values()) // 3
    if n < .95 * sum(antal.values()): raise SystemExit(f"Fick bara {n} av {sum(antal.values())} fynd")
    A.till = str(till); return A


def main():
    global IDAG
    import hojdpunkter
    val = lambda f: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else None
    nyckel, mapp, ut = sys.stdin.read().strip(), pathlib.Path(sys.argv[1]), pathlib.Path(val("--ut") or ROT / "data/kommun")
    if val("--dag"): IDAG = D.date.fromisoformat(val("--dag"))
    mapp.mkdir(parents=True, exist_ok=True); ut.mkdir(parents=True, exist_ok=True)
    manad = dagar(IDAG - D.timedelta(days=29), IDAG); vecka = manad[-7]
    arfran, artill, nyar = IDAG - D.timedelta(days=364), IDAG - D.timedelta(days=30), IDAG.replace(month=1, day=1)
    with cf.ThreadPoolExecutor(2) as ex: rader = [r for d in ex.map(lambda d: hamta(nyckel, d, mapp, list(GRUPPER)), manad) for r in d]
    # Hellre gamla listor än tomma, om Artdatabanken svarar konstigt
    if len(rader) < 40000 or sum(r[6] >= vecka for r in rader) < 5000: raise SystemExit(f"För få fynd: {len(rader)} på en månad. Listorna ändras inte.")

    fil = mapp / "aret.gz"
    A = hamta_aret(nyckel, mapp, arfran, artill) if "--hamta-aret" in sys.argv else Aret.las(fil) if fil.exists() else None
    if A:
        saknas = [d for d in dagar(D.date.fromisoformat(A.till) + D.timedelta(days=1), artill)]
        for d in saknas: A.lagg(hamta(nyckel, d, mapp, ["birds"]))
        if saknas: A.till = saknas[-1]
        A.spara(fil)

    per, namn, arter = C.defaultdict(list), {}, C.defaultdict(C.Counter)
    for r in rader: per[r[12]].append(r); namn[r[12]] = r[13]
    def rakna_arter(rr):                                             # vilka arter var och en rapporterat, i hela landet
        for r in rr:
            if r[8] and art(r[0], r[1]):
                for n in set(personer(r[7])): arter[n]["kråka" if r[8] == "gråkråka" else r[8]] += 1
    rakna_arter(r for r in rader if r[11] == "birds")
    if A:
        for k in A.rader: rakna_arter(A.kommun(k, arfran))
    fav = {n: [a.capitalize() for a, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:6]] for n, c in arter.items()}

    alla_kommuner = json.loads((ROT / "data/kommunrutor.json").read_text())["kommuner"]
    for k, kommun in alla_kommuner.items():
        R = per.get(k, []); F = [r for r in R if r[11] == "birds"]
        hela = [*(A.kommun(k, arfran) if A else ()), *F]
        brett = breda(hela, mitten(hela)) | {kommun}; namnge = heter(observatorer(hela)["alla"], fav)
        tider = {"vecka": lista([r for r in F if r[6] >= vecka], vecka, 3, brett, namnge), "manad": lista(F, manad[0], 5, brett, namnge),
                 "iar": lista([r for r in hela if r[6] >= str(nyar)], nyar, 5, brett, namnge) if A or str(nyar) >= manad[0] else None}
        d = {"namn": kommun, "hamtat": str(IDAG), "tider": {t: x for t, x in tider.items() if x}, "veckan": hojdpunkter.valj([r for r in R if r[6] >= vecka], kommun, IDAG, brett)}
        (ut / f"{k}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(len(per), "kommuner med fynd,", len(rader), "fynd på en månad,", "med året" if A else "utan året", flush=True)


if __name__ == "__main__":
    main()
