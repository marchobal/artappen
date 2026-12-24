"""Veckans höjdpunkter i en kommun, till startsidan. Används av tools/topplistor.py.

Varje art får poäng för det som gör den till en nyhet just här:
  har      nästan aldrig sedd i kommunen de fem senaste åren
  arstid   finns i kommunen, men nästan aldrig den här månaden
  sverige  ovanlig i hela landet, eller en raritet
  flock    många på en gång
Fler som sett den, en egen text och ett bra foto ger lite till. Poängen sjunker för varje dag sedan arten sågs.
Räcker ingen art till en nyhet blir det "Veckans art": en vanligare art med en bra text.
"""
import collections as C, gzip, json, math, pathlib, re

ROT = pathlib.Path(__file__).resolve().parent.parent
las = lambda f: json.loads((ROT / "data" / f).read_text())
ARTER, BLAD, FOTO, RK, _r = las("arter.json"), las("faktablad.json"), las("foton.json"), las("rk.json")["arter"], las("raritet.json")
NORMAL = json.loads(gzip.open(ROT / "data/normal.json.gz").read())["kommuner"] if (ROT / "data/normal.json.gz").exists() else {}
ANDEL = {k: v[0] / _r["omraden"] for g in _r["grupper"].values() for k, v in g.items()}
SV = {v[0].lower(): k for k, v in sorted(ARTER.items(), key=lambda x: x[1][3]) if v[0]}      # två arter med samma namn: den vanligaste
SCI = {v[1]: k for k, v in ARTER.items()}
SV.update({"gråkråka": "2482515", "svartkråka": "9409796"})                                 # Artdatabanken har dem som underarter av kråka
NYHET = 20                                                                                    # så mycket krävs för en höjdpunkt
# Häckar de här just nu visas inte platsen, så att startsidan inte lockar folk till ett bo
KANSLIG = re.compile(r"uggla|uv$|falk$|örn$|hök$|glada$|fjällgås|vitryggig hackspett|varg|björn|lodjur|järv|utter", re.I)


def plats(lokal, kommun, brett=()):
    d = [x.strip() for x in lokal.split(",") if x.strip()]
    if len(d) > 1 and re.fullmatch(r"(?:[A-ZÅÄÖ][a-zåäö]{0,2}|[A-Z] ?lm|[A-ZÅÄÖ][a-zåäö]{1,2} ?lm)", d[-1]): d.pop()
    bra = [x for x in d if not re.search(r"\d|\(|\bobs\b|lgh|matning|parkering|kommun|^" + re.escape(kommun or "-") + "$", x, re.I) and len(x) <= 34 and x not in brett]
    return bra[0] if bra else ""


def poang(rader, kommun, idag):
    normal, A = NORMAL.get(kommun, {}), {}
    m, granne = idag.month - 1, (idag.month - 2) % 12 if idag.day <= 7 else idag.month % 12 if idag.day >= 24 else idag.month - 1
    for r in rader:
        k = SV.get(r[8].lower()) or SCI.get(" ".join((r[0] or "").split()[:2]))
        if not k or " x " in r[8] or "/" in r[8] or r[1] not in ("species", "subspecies"): continue
        a = A.setdefault(k, {"r": 0, "max": 0, "folk": set(), "sen": None, "flock": None}); a["r"] += 1
        a["folk"].update(x.strip() for x in r[7].split(",") if x.strip())
        if r[10] > a["max"]: a["max"], a["flock"] = r[10], r
        if not a["sen"] or r[9] > a["sen"][9]: a["sen"] = r
    N, M = sum(sum(v[1]) for v in normal.values()), sum(v[1][m] for v in normal.values())
    # däggdjur rapporteras för sällan i de flesta kommuner för att "inte sedd på flera år" ska betyda något
    Nd = sum(sum(v[1]) for k, v in normal.items() if len(ARTER.get(k, ())) > 2 and ARTER[k][2] != "birds")
    ut = []
    for k, a in A.items():
        ar, man = normal.get(k, [0, [0] * 12]); n5, m5, s = sum(man), max(man[m], man[granne]), ANDEL.get(k, 0)
        alder, vantat = (idag - idag.fromisoformat(a["sen"][6])).days, n5 * M / max(N, 1)
        rar = k in RK and s < .25 and RK[k].get("kat") not in ("D", "E") and not RK[k].get("slutat")
        P = {"har": [50, 42, 32, 0, 0, 0][ar] * (.3 if s > .95 else 1) * min(1, N / 5000 if a["sen"][11] == "birds" else Nd / 3000),    # finns den i hela landet är den nog bara orapporterad här
             "arstid": 34 * (1 - m5 / vantat / .12) if ar >= 3 and vantat >= 8 and m5 < .12 * vantat else 0,
             "sverige": 60 if rar else 24 * max(0, 1 - s) if a["sen"][11] == "birds" else 0, "flock": min(20, 10 * math.log10(a["max"] / 30)) if a["max"] >= 60 else 0}
        nyhet, skal = sum(P.values()), max(P, key=P.get)
        p = (nyhet + min(20, 4 * (len(a["folk"]) - 1)) + (6 if k in BLAD else 0) + (3 if k in FOTO else 0)) * (1 - .06 * alder)
        ut.append({**a, "k": k, "g": a["sen"][11], "p": p, "nyhet": nyhet, "skal": "raritet" if rar else skal if P[skal] >= 8 else "", "ar": ar, "P": P})
    return sorted(ut, key=lambda x: (-x["p"], x["k"]))


def valj(rader, kommun, idag, brett=()):
    alla = poang(rader, kommun, idag); u = [x for x in alla if x["k"] in FOTO or x["g"] != "birds"]
    if not u: return None
    hacktid = 2 <= idag.month <= 7
    where = lambda r: "" if hacktid and KANSLIG.search(r[8]) else plats(r[5], kommun, brett)
    def kort(typ, x):
        r = x["flock"] if x["skal"] == "flock" or typ == "flock" else x["sen"]
        dold = hacktid and KANSLIG.search(r[8])
        return {"typ": typ, "k": x["k"], "g": x["g"], "skal": x["skal"], "ar": x["ar"], "antal": x["max"], "folk": len(x["folk"]), "r": x["r"], "t": r[9], "lok": where(r),
                **({} if dold or r[2] is None else {"lat": round(r[2], 3), "lon": round(r[3], 3)})}
    nytt = [x for x in u if x["nyhet"] >= NYHET and x["p"] >= 15]
    if nytt: forst = kort("nyhet", nytt[0])
    else:
        c = [x for x in u if x["k"] in BLAD] or u
        forst = kort("art", max(c, key=lambda x: (x["P"]["flock"], len(x["folk"]), x["p"])))
    tagna, lok, ut = {forst["k"]}, C.Counter([forst["lok"]]), []
    def ta(typ, l):
        for x in l:
            y = kort(typ, x)
            if x["k"] in tagna or y["lok"] and lok[y["lok"]] > 1: continue
            tagna.add(x["k"]); lok[y["lok"]] += 1; ut.append(y); return
    ta("ovanlig", [x for x in nytt if x["skal"] not in ("flock", "")])
    ta("flock", sorted((x for x in u if x["max"] >= 30), key=lambda x: -x["max"]))
    ta("daggdjur", [x for x in u if x["g"] == "mammals"])
    ta("folk", sorted((x for x in u if len(x["folk"]) > 1), key=lambda x: (-len(x["folk"]), -x["p"])))
    ta("nyss", sorted((x for x in u if x["k"] in BLAD), key=lambda x: x["sen"][9], reverse=True))
    return {"arter": len(alla), "forst": forst, "kort": ut[:4]}
