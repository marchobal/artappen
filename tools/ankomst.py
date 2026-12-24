#!/usr/bin/env python3
"""När kommer flyttfåglarna? Till flytt/spiral.html ("Kommer våren tidigare?"). Skriver data/ankomst.json.

    python3 tools/ankomst.py MELLANLAGRING

Bara långflyttare som inte övervintrar i Sverige, och bara fynd söder om 60° N, så att ankomsten inte blandas ihop med
var i landet folk är ute eller med fåglar som stannat över vintern. Källa: Artportalen via GBIF.

Folk rapporterar mycket mer i dag än 1990, och på andra tider. Därför räknas artens ANDEL av alla fågelrapporter varje dag
(medel över sju dagar). Ankomstdagen är dagen då andelen når en femtedel av artens vanliga nivå (medel av de 14 bästa
dagarna) och sedan stannar över den. Så lurar inte en ensam övervintrare som många åker för att se, vilket hände med
göktyta och gulärla från 2019.
Ett år med färre än MINST vårfynd räknas inte. Trenden är en rak linje genom åren, med 95 procents felmarginal.

"saker": 2 = tydlig förändring: utanför felmarginalen med gränserna 10, 20 och 50 procent, och även räknat från 2000
(Artportalen kom på nätet 2000, och äldre fynd är inlagda i efterhand). 1 = bara utanför felmarginalen från 1990. 0 = ingen.
"""
import calendar, concurrent.futures as cf, datetime as D, json, math, pathlib, sys, time, urllib.request

ROT, AR, MINST = pathlib.Path(__file__).resolve().parent.parent, range(1990, 2026), 100
BAS = "https://api.gbif.org/v1/occurrence/search?datasetKey=38b4c89f-584c-41bb-bd8f-cd1def33e92f&country=SE&decimalLatitude=55,60&limit=0"
UA = {"User-Agent": "ArtappenTools/1.1 (https://github.com/marchobal/artappen; privat artapp) python-urllib"}
ARTER = """Backsvala Bivråk Buskskvätta Drillsnäppa Fiskgjuse Fisktärna Gransångare Gulärla Gök Göktyta Härmsångare Hussvala Ladusvala Lärkfalk
Lövsångare Näktergal Rödstjärt Rörsångare Stenskvätta Svarthätta Svartvit_flugsnappare Sädesärla Sävsångare Tornseglare Trädgårdssångare Trädpiplärka
Törnsångare Törnskata Ärtsångare Ängshök Grå_flugsnappare Grönsångare""".split()


def get(q):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(BAS + q, headers=UA), timeout=90))["facets"][0]["counts"]
        except Exception: time.sleep(2 * (i + 1))
    raise SystemExit("GBIF svarar inte: " + q)


def cachad(fil, gor):
    if fil.exists(): return json.loads(fil.read_text())
    d = gor(); fil.write_text(json.dumps(d)); return d


def alla(mapp, y):                                            # alla fågelrapporter per dag
    def gor():
        ut = [0] * 366
        for m in range(1, 7):
            for c in get(f"&taxonKey=212&year={y}&month={m}&facet=day&facetLimit=40"): ut[D.date(y, m, int(c["name"])).timetuple().tm_yday - 1] = c["count"]
        return ut
    return cachad(mapp / f"alla-{y}.json", gor)


def art(mapp, k, y):                                          # dag på året direkt: listor per klockslag kapas av GBIF
    def gor():
        ut = [0] * 366
        for c in get(f"&speciesKey={k}&year={y}&month=1,6&facet=startDayOfYear&facetLimit=400"): ut[int(c["name"]) - 1] = c["count"]
        return ut
    return cachad(mapp / f"dag-{k}-{y}.json", gor)


def ankomst(c, n, del_=.2):
    if sum(c[31:181]) < MINST: return None
    v = []
    for i in range(31, 181):
        a, b = max(0, i - 3), min(181, i + 4); v.append(sum(c[a:b]) / max(1, sum(n[a:b])))
    full = sum(sorted(v)[-14:]) / 14                          # artens vanliga nivå när den är på plats
    i = next(i for i, x in enumerate(v) if x >= full / 2)     # på plats; gå sedan bakåt till starten av uppgången
    while i > 0 and v[i - 1] >= full * del_: i -= 1
    if i == 0: return None
    return round(31 + i + (full * del_ - v[i - 1]) / (v[i] - v[i - 1]), 1)      # dag på året, med decimal


def linje(P):
    n = len(P); mx, my = sum(x for x, _ in P) / n, sum(y for _, y in P) / n; sx = sum((x - mx) ** 2 for x, _ in P)
    b = sum((x - mx) * (y - my) for x, y in P) / sx; e = sum((y - my - b * (x - mx)) ** 2 for x, y in P)
    return round(b * 10, 2), round(2.03 * math.sqrt(e / (n - 2) / sx) * 10, 2)


if __name__ == "__main__":
    mapp = pathlib.Path(sys.argv[1]); mapp.mkdir(parents=True, exist_ok=True)
    A = json.loads((ROT / "data/arter.json").read_text()); nyckel = {v[0]: k for k, v in A.items() if v[2] == "birds"}
    namn = [a.replace("_", " ") for a in ARTER]
    with cf.ThreadPoolExecutor(5) as ex:
        N = dict(zip(AR, ex.map(lambda y: alla(mapp, y), AR)))
        jobb = {(n, y): ex.submit(art, mapp, nyckel[n], y) for n in namn for y in AR}
        D_ = {k: f.result() for k, f in jobb.items()}
    ut = []
    for n in namn:
        dag = [d and round(d - calendar.isleap(y), 1) for y in AR for d in [ankomst(D_[n, y], N[y])]]; P = [(y, d) for y, d in zip(AR, dag) if d]
        vinter = sum(sum(D_[n, y][:31]) for y in AR) / max(1, sum(sum(D_[n, y][:181]) for y in AR))
        if len(P) < 30: print("för få år:", n, len(P)); continue
        t, fel = linje(P)
        prov = [linje([(y, d) for y in AR if y >= fran for d in [ankomst(D_[n, y], N[y], q)] if d]) for q, fran in ((.1, 1990), (.2, 1990), (.5, 1990), (.2, 2000))]
        saker = 2 if all(abs(a) > b and a * t > 0 for a, b in prov) else 1 if abs(t) > fel else 0
        ut.append({"key": nyckel[n], "namn": n, "dag": dag, "trend": t, "fel": fel, "saker": saker})
        print(f"{n:22} {t:5.1f} ±{fel:.1f}  1990-tal {sum(d for y, d in P if y < 2000) / max(1, sum(y < 2000 for y, _ in P)):.0f}  2016–25 {sum(d for y, d in P if y > 2015) / 10:.0f}  jan {vinter:.2%}  säker {saker}")
    (ROT / "data/ankomst.json").write_text(json.dumps({"ar": [AR[0], AR[-1]], "arter": ut}, ensure_ascii=False, separators=(",", ":")) + "\n")
