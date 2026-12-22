#!/usr/bin/env python3
"""Svenska och latinska namn för alla arter i appen, till sökfältet på kartan.

Användning:
    python3 -I tools/artnamn.py

Läser artnycklarna ur data/raritet.json och hämtar namnen från GBIF med samma regel som appen
(speciesName i index.html): Dyntaxas föredragna svenska namn i första hand.

Skriver data/arter.json: {"<speciesKey>": ["Svenskt namn", "Latinskt namn", "birds", antal fynd, Dyntaxa-id], ...}
Kör om efter tools/raritet.py. Källa: GBIF.org (Dyntaxa, SLU Artdatabanken).
"""
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET = "38b4c89f-584c-41bb-bd8f-cd1def33e92f"
UA = "ArtappenTools/1.1 (https://github.com/marchobal/artappen; privat artapp) python-urllib"

# Arter som bytt släkte i Dyntaxa (se NYTT_NAMN i index.html och tools/raritet.py): namn och Dyntaxa-id sätts här
NYTT_NAMN = {
    "2480589": ("Duvhök", "Astur gentilis", 100001),
    "7937336": ("Mindre strandpipare", "Thinornis dubius", 100028),
    "7261816": ("Nordfladdermus", "Cnephaeus nilssonii", 205998),
    "2432359": ("Sydfladdermus", "Cnephaeus serotinus", 100051),
    "5846383": ("Rostgumpsvala", "Cecropis rufula", 6003894),
    "2480850": ("Dvärgrördrom", "Botaurus minutus", 205492),
    "11705322": ("Tibetpipare", "Anarhynchus atrifrons", 6324139),
    "9722670": ("Kamtjatkapipare", "Anarhynchus mongolus", 6324140),
    "6542444": ("Stenpiplärka", "Anthus japonicus", 205946),
}


def get(url):
    for attempt in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print(f"  fel ({e}), försöker igen", flush=True)
            time.sleep(2 ** attempt)
    raise RuntimeError("GBIF svarar inte")


def namn(key):
    if key in NYTT_NAMN:
        return NYTT_NAMN[key]
    v = get(f"https://api.gbif.org/v1/species/{key}/vernacularNames?limit=300")
    s = get(f"https://api.gbif.org/v1/species/{key}")
    swe = [r for r in v["results"] if r.get("language") == "swe"]
    regler = [lambda r: "Dyntaxa" in r.get("source", "") and r.get("preferred"), lambda r: r.get("preferred"),
              lambda r: re.search("Dyntaxa|Red List", r.get("source", "")), lambda r: True]
    hit = next((r for regel in regler for r in swe if regel(r)), None)
    sv = hit["vernacularName"] if hit else None
    # Dyntaxa-id (för frågor till Artdatabanken): står i Artportalens fynd hos GBIF
    f = get(f"https://api.gbif.org/v1/occurrence/search?datasetKey={DATASET}&speciesKey={key}&taxonRank=SPECIES&limit=1")["results"]
    dyn = int(f[0]["taxonID"].split(":")[-1]) if f and f[0].get("taxonID") else 0
    return sv and sv[0].upper() + sv[1:], s.get("canonicalName") or s.get("scientificName"), dyn


def main():
    grupper = json.loads((ROOT / "data/raritet.json").read_text())["grupper"]
    arter = [(k, g, n) for g, m in grupper.items() for k, (_, n) in m.items()]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda a: namn(a[0]), arter))
    ut = {k: [sv, sci, g, n, dyn] for (k, g, n), (sv, sci, dyn) in zip(arter, res) if sci}
    (ROOT / "data/arter.json").write_text(json.dumps(ut, ensure_ascii=False, separators=(",", ":")))
    print(len(ut), "arter,", sum(1 for v in ut.values() if not v[0]), "utan svenskt namn,", sum(1 for v in ut.values() if not v[4]), "utan Dyntaxa-id")


if __name__ == "__main__":
    main()
