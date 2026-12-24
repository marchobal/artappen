#!/usr/bin/env python3
"""Topplistor för ett område: vilka som sett flest fågelarter, rapporterat flest fynd, och de mest besökta platserna.

Hämtar alla fågelfynd inom 10 km från SLU Artdatabanken (SOS), månad för månad, och skriver data/topp.json.
"Någonsin" är många hundra tusen fynd, för många för att räkna medan appen är öppen. Därför görs det här på Macen.
Hela namn finns bara i minnet och i mellanlagringen (som ligger utanför projektet). I data/topp.json står bara förnamn.

  security find-generic-password -s api.artdatabanken.se -a sos -w | python3 tools/topplistor.py MELLANLAGRING [--bara-hamta]
Gamla månader hämtas en gång. Månaderna i år och i fjol hämtas om när filen är äldre än ett dygn.
"""
import collections as C, concurrent.futures as cf, datetime as D, gzip, json, math, pathlib, re, sys, time, urllib.error, urllib.request

ROT = pathlib.Path(__file__).resolve().parent.parent
OMRADEN = [{"namn": "Nyköping", "lat": 58.753, "lon": 17.009, "km": 10}]
URL = "https://api.artdatabanken.se/species-observation-system/v1/Observations/"
FALT = ["taxon.scientificName", "taxon.taxonRank", "location.decimalLatitude", "location.decimalLongitude", "location.coordinateUncertaintyInMeters",
        "location.locality", "event.startDate", "occurrence.recordedBy", "occurrence.isPositiveObservation"]
IDAG = D.date.today()
ANTAL = 10


def fraga(nyckel, vag, kropp):
    # Appens mellanserver delar nyckeln: högst två anrop åt gången, och vänta när Artdatabanken säger ifrån
    for forsok in range(8):
        try:
            r = urllib.request.Request(URL + vag, data=json.dumps(kropp).encode(), headers={
                "content-type": "application/json", "Ocp-Apim-Subscription-Key": nyckel, "User-Agent": "ArtappenTools/1.1"})
            return json.load(urllib.request.urlopen(r, timeout=90))
        except (urllib.error.URLError, TimeoutError) as e:
            if getattr(e, "code", 0) in (400, 401, 403): raise
            vanta = getattr(e, "headers", None) and e.headers.get("Retry-After") or ""
            paus = min(120, int(vanta) + 1 if vanta.isdigit() else 5 * 2 ** forsok)
            print("väntar", paus, "s:", getattr(e, "code", e), flush=True); time.sleep(paus)
    raise SystemExit("Artdatabanken svarar inte")


def perioder():
    yield "1800-01-01", "1979-12-31"
    for ar in range(1980, IDAG.year + 1):
        if ar < 2000: yield f"{ar}-01-01", f"{ar}-12-31"; continue
        for m in range(1, 13):
            a = D.date(ar, m, 1); b = (a + D.timedelta(days=32)).replace(day=1) - D.timedelta(days=1)
            if a <= IDAG: yield str(a), str(min(b, IDAG))


def hamta(nyckel, o, a, b, mapp):
    fil = mapp / f"{o['namn']}-{a[:7]}.json.gz"
    if fil.exists() and (int(a[:4]) < IDAG.year - 1 or time.time() - fil.stat().st_mtime < 86400): return fil
    rader, skip = [], 0
    while True:
        d = fraga(nyckel, f"Search?skip={skip}&take=1000&sortBy=event.startDate&sortOrder=Asc", {
            "taxon": {"ids": [4000104], "includeUnderlyingTaxa": True}, "dataProvider": {"ids": [1]},
            "date": {"startDate": a, "endDate": b, "dateFilterType": "OnlyStartDate"},
            "geographics": {"geometries": [{"type": "point", "coordinates": [o["lon"], o["lat"]]}], "maxDistanceFromPoint": o["km"] * 1000},
            "output": {"fields": FALT}})
        for x in d["records"]:
            t, l, h = x.get("taxon") or {}, x.get("location") or {}, x.get("occurrence") or {}
            if h.get("isPositiveObservation") is False: continue
            rader.append([t.get("scientificName"), t.get("taxonRank"), l.get("decimalLatitude"), l.get("decimalLongitude"),
                          l.get("coordinateUncertaintyInMeters") or 0, l.get("locality") or "", x["event"]["startDate"][:10], h.get("recordedBy") or ""])
        skip += 1000
        if skip >= d["totalCount"] or not d["records"]: break
        if skip >= 49000: raise SystemExit(f"För många fynd {a}–{b}")
    with gzip.open(fil, "wt") as f: json.dump(rader, f, ensure_ascii=False)
    print(a, len(rader), flush=True)
    return fil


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
    return {"personer": len(fynd), "arter": topp((n, len(a)) for n, a in arter.items()), "fynd": topp(fynd.items())}


# ---- Platserna ----
# Lokaler inom RADIE km från en välbesökt lokal räknas som samma plats. Poängen är summan av roten ur antalet dagar per person:
# många olika besökare väger tyngre än en som rapporterar varje dag hemifrån. Den avgör vilka lokaler som drar till sig andra och vilket namn
# platsen får. Listan rankas på antal besökare, och platser med färre än MINST personer tas inte med.
RADIE, MINST = .5, 5


def platser(rader, o):
    kx = 111.2 * math.cos(math.radians(o["lat"]))
    lok = {}
    for r in rader:
        if r[2] is None or r[4] > 1500 or not r[5]: continue
        l = lok.setdefault((r[5], round(r[2], 4), round(r[3], 4)), {"p": (r[2] * 111.2, r[3] * kx), "b": set()})
        for n in personer(r[7]): l["b"].add((n, r[6]))
    poang = lambda b: sum(math.sqrt(x) for x in C.Counter(n for n, _ in b).values())
    lok = [{**l, "n": k[0], "s": poang(l["b"])} for k, l in lok.items() if l["b"]]
    var = C.defaultdict(list)
    for l in lok:
        d = [x.strip() for x in l["n"].split(",") if x.strip()]
        if len(d) > 1 and re.fullmatch(r"[A-ZÅÄÖ][a-zåäö]{1,3}", d[-1]): d.pop()          # landskapet
        l["d"] = [x for x in d if not re.search(r"\d|\(|obs |lgh|matning|parkering", x, re.I)]   # adresser och anvisningar duger inte som namn
        for x in l["d"]: var[x].append(l["p"])

    def spridning(P):
        c = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))
        return sorted(math.dist(p, c) for p in P)[int(len(P) * .8)] if len(P) > 1 else 0
    brett = {x for x, P in var.items() if spridning(P) > 1.8}                               # "Nyköping" säger inte var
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
    for g in ut:                                                                             # samma namn intill varandra är samma plats
        h = next((h for h in ihop if h["namn"] == g["namn"] and math.dist(h["p"], g["p"]) < 2), None)
        if h: h["b"] |= g["b"]
        else: ihop.append(g)
    klar = [(len({n for n, _ in g["b"]}), g) for g in ihop]                                  # rankas på antal besökare, det som visas
    klar = sorted((k for k in klar if k[0] >= MINST), key=lambda k: (-k[0], -len(k[1]["b"]), k[1]["namn"]))[:ANTAL]
    return [{"namn": g["namn"], "lat": round(g["p"][0] / 111.2, 4), "lon": round(g["p"][1] / kx, 4), "personer": n, "besok": len(g["b"])} for n, g in klar]


def rakna(o, rader):
    iar = [r for r in rader if r[6] >= f"{IDAG.year}-01-01"]
    del_ = lambda R: {"fynd": len(R), "observatorer": observatorer(R), "platser": platser(R, o)}
    ut = {**o, "fran": min(r[6] for r in rader), "ar": IDAG.year, "iar": del_(iar), "alla": del_(rader)}
    # Bara förnamn lämnar den här funktionen. Heter flera i listorna likadant numreras de, så att samma person heter likadant överallt.
    listor = [ut[t]["observatorer"][m] for t in ("alla", "iar") for m in ("arter", "fynd")]
    lika = C.defaultdict(list)
    for l in listor:
        for n, _ in l:
            if n not in lika[fornamn(n)]: lika[fornamn(n)].append(n)
    for l in listor:
        for x in l:
            f = fornamn(x[0]); x[0] = f if len(lika[f]) == 1 else f"{f} {lika[f].index(x[0]) + 1}"
    return ut


if __name__ == "__main__":
    nyckel, mapp = sys.stdin.read().strip(), pathlib.Path(sys.argv[1]); mapp.mkdir(parents=True, exist_ok=True)
    ut = []
    for o in OMRADEN:
        with cf.ThreadPoolExecutor(2) as ex: filer = list(ex.map(lambda p: hamta(nyckel, o, *p, mapp), perioder()))
        if "--bara-hamta" in sys.argv: continue
        rader = [r for f in filer for r in json.load(gzip.open(f, "rt"))]
        ut.append(rakna(o, rader))
    if ut: (ROT / "data/topp.json").write_text(json.dumps({"hamtat": str(IDAG), "omraden": ut}, ensure_ascii=False, indent=1) + "\n")
