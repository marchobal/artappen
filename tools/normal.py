#!/usr/bin/env python3
"""Vad är normalt i varje kommun? Underlag för höjdpunkterna på startsidan (tools/topplistor.py).

    python3 tools/normal.py MELLANLAGRING

För varje art och kommun: vilka av de fem senaste hela åren den hittats, och antal fynd per månad under samma tid.
Skriver data/normal.json.gz: {"ar": "2021,2025", "kommuner": {"Nyköping": {"<speciesKey>": [antal år, [12 månader]]}}}
Kör om en gång om året, i januari. Källa: GBIF.org, Artportalen (SLU Artdatabanken), CC0.
"""
import concurrent.futures as cf, gzip, json, pathlib, sys, time, urllib.request
from datetime import date
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from raritet import DATASET, UA, GROUPS, NYTT_NAMN, ROOT

SLUT = date.today().year - 1
AR = list(range(SLUT - 4, SLUT + 1))
NYTT = {str(d): k for m in NYTT_NAMN.values() for k, d in m.items()}
TAX = "".join(f"&taxonKey={k}" for g in GROUPS.values() for k in g)


def get(url):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90))
        except Exception as e: time.sleep(min(30, 2 ** i))
    raise SystemExit("GBIF svarar inte")


def arter(gid, tid):
    d = get(f"https://api.gbif.org/v1/occurrence/search?datasetKey={DATASET}{TAX}&gadmGid={gid}&{tid}&occurrenceStatus=PRESENT&limit=0&facet=speciesKey&facet=taxonId&facetLimit=1500")
    f = {x["field"]: x["counts"] for x in d["facets"]}
    ut = {c["name"]: c["count"] for c in f.get("SPECIES_KEY", []) if c["name"] not in NYTT.values()}
    for c in f.get("TAXON_ID", []):
        k = NYTT.get(c["name"].split(":")[-1])
        if k: ut[k] = c["count"]
    return ut


NAMN = {"Malung": "Malung-Sälen", "Upplands-Väsby": "Upplands Väsby"}      # GADM stavar två kommuner på ett annat sätt än Artdatabanken


def kommun(gid, mapp):
    fil = mapp / f"{gid}.json"
    if fil.exists(): return json.loads(fil.read_text())
    ut = {}
    for a in AR:
        for k in arter(gid, f"year={a}"): ut.setdefault(k, [0, [0] * 12])[0] += 1
    for m in range(12):
        for k, n in arter(gid, f"year={AR[0]},{AR[-1]}&month={m + 1}").items(): ut.setdefault(k, [0, [0] * 12])[1][m] = n
    fil.write_text(json.dumps(ut)); return ut


if __name__ == "__main__":
    mapp = pathlib.Path(sys.argv[1]); mapp.mkdir(parents=True, exist_ok=True)
    kom = []
    for l in get("https://api.gbif.org/v1/geocode/gadm/SWE/subdivisions?limit=100"):
        kom += [(x["id"], x["name"]) for x in get(f"https://api.gbif.org/v1/geocode/gadm/{l['id']}/subdivisions?limit=200")]
    print(len(kom), "kommuner", flush=True)
    with cf.ThreadPoolExecutor(6) as ex: data = list(ex.map(lambda k: kommun(k[0], mapp), kom))
    with gzip.GzipFile(ROOT / "data/normal.json.gz", "wb", mtime=0) as f:
        f.write(json.dumps({"ar": f"{AR[0]},{AR[-1]}", "kommuner": {NAMN.get(n, n): d for (_, n), d in zip(kom, data)}}, ensure_ascii=False, separators=(",", ":")).encode())
    print("klart")
