#!/usr/bin/env python3
"""Familjerutorna i trend/index.html (Vinnare och förlorare). Skriver data/trend/sft/familjer.json.

    python3 tools/sft_familjer.py ["/sökväg/till/Svenska djur"]

Familjernas svenska namn, ordning och arter kommer från Svenska djur (data/alla-arter.json). Bara namnen används, inga bilder.
Rutans bild är den art i familjen som setts på flest rutter och har en egen pixelbild i Artappen.
"""
import json, pathlib, sys

ROT = pathlib.Path(__file__).resolve().parent.parent
if __name__ == "__main__":
    svd = json.loads((pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROT.parent / "Svenska djur") / "data/alla-arter.json").read_text())
    mapp = ROT / "data/trend/sft"; index = json.loads((mapp / "index.json").read_text())["arter"]
    A = [a for a in json.loads((mapp / "arter.json").read_text())["arter"] if a["namn"] in index]
    latin = {k: v[1] for k, v in json.loads((ROT / "data/arter.json").read_text()).items()}
    egna = set(map(str, json.loads((ROT / "data/markorer.json").read_text())))
    pa_namn, pa_latin = {a["namn"].lower(): a for a in svd["arter"]}, {a["latin"]: a for a in svd["arter"]}
    F, utan = {}, []
    for a in A:
        s = pa_namn.get(a["namn"].lower()) or pa_latin.get(latin.get(str(a["key"])))
        if s: F.setdefault(s["familjLatin"], []).append((s["nummer"], a))
        else: utan.append(a["namn"])
    if utan: raise SystemExit(f"Saknas i Svenska djur: {utan}")
    ut = []
    for f in svd["familjer"]:
        if not (l := F.get(f["latin"])): continue
        mest = sorted((a for _, a in l), key=lambda a: -a["rutter"])
        ut.append({"id": f["latin"].lower(), "namn": f["namn"], "bild": str(next((a["key"] for a in mest if str(a["key"]) in egna), "neutral")), "arter": [str(a["key"]) for _, a in sorted(l, key=lambda p: p[0])]})
        print(f"{f['namn']:26} {len(l):3}  {', '.join(a['namn'] for _, a in sorted(l, key=lambda p: p[0]))}")
    (mapp / "familjer.json").write_text(json.dumps(ut, ensure_ascii=False, separators=(",", ":")) + "\n"); print(len(ut), "familjer", sum(len(f["arter"]) for f in ut), "arter")
