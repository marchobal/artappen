#!/usr/bin/env python3
"""Vilken kommun ligger en plats i? Kommungränserna som ett rutnät, till data/kommunrutor.json.

    security find-generic-password -s api.artdatabanken.se -a sos -w | python3 tools/kommunrutor.py MELLANLAGRING

Rutorna är 0,01 x 0,02 grader (cirka 1,1 km). Varje rad: [antal rutor, kommunkod, antal rutor, kommunkod, ...], 0 = utanför Sverige.
Gränserna kommer från SLU Artdatabanken (SOS). Behöver bara köras om när kommunerna ändras.
"""
import io, json, math, pathlib, sys, time, urllib.error, urllib.request, zipfile

ROT, DLAT, DLON = pathlib.Path(__file__).resolve().parent.parent, .01, .02
BAS = "https://api.artdatabanken.se/species-observation-system/v1/Areas"


def get(nyckel, vag):
    for i in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(BAS + vag, headers={"Ocp-Apim-Subscription-Key": nyckel, "User-Agent": "ArtappenTools/1.1"}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(int(e.headers.get("Retry-After") or 20) + 1)
    raise SystemExit("Artdatabanken svarar inte")


def main():
    nyckel, mapp = sys.stdin.read().strip(), pathlib.Path(sys.argv[1]); mapp.mkdir(parents=True, exist_ok=True)
    kom = {x["featureId"]: x["name"] for x in json.loads(get(nyckel, "?areaTypes=Municipality&take=400"))["records"]}
    rutor = {}
    for k in kom:
        fil = mapp / f"{k}.geojson"
        if not fil.exists():
            z = zipfile.ZipFile(io.BytesIO(get(nyckel, f"/Municipality/{k}/Export?format=GeoJson"))); fil.write_bytes(z.read(z.namelist()[0])); time.sleep(.7)
        g = json.loads(fil.read_text())["geometry"]
        ringar = [r for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]) for r in p]
        kors = {}                                                              # rad → där gränsen korsar radens mitt
        for ring in ringar:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
                a, b = sorted((y1, y2))
                for y in range(math.ceil(a / DLAT - .5), math.ceil(b / DLAT - .5)):
                    kors.setdefault(y, []).append(x1 + ((y + .5) * DLAT - y1) * (x2 - x1) / (y2 - y1))
        for y, xs in kors.items():
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                for x in range(math.ceil(a / DLON - .5), math.ceil(b / DLON - .5)): rutor[y, x] = int(k)
    y0, y1, x0, x1 = min(y for y, _ in rutor), max(y for y, _ in rutor), min(x for _, x in rutor), max(x for _, x in rutor)
    rader = []
    for y in range(y0, y1 + 1):
        rad = []
        for x in range(x0, x1 + 1):
            k = rutor.get((y, x), 0)
            if rad and rad[-1] == k: rad[-2] += 1
            else: rad += [1, k]
        if rad[-1] == 0: rad = rad[:-2]
        rader.append(rad)
    (ROT / "data/kommunrutor.json").write_text(json.dumps({"dlat": DLAT, "dlon": DLON, "y0": y0, "x0": x0, "kommuner": kom, "rader": rader}, ensure_ascii=False, separators=(",", ":")))
    print(len(kom), "kommuner,", len(rutor), "rutor")


if __name__ == "__main__":
    main()
