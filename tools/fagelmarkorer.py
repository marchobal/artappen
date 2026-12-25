#!/usr/bin/env python3
"""Pixeldjuren i fagelmarkorer/, daggdjursmarkorer/ och grod-och-kraldjursmarkorer/ (ritade av ChatGPT) → artikoner och kartmarkörer i appen.

Användning (kräver Pillow):
    python3 tools/fagelmarkorer.py

Lägg nya bilder i mappens 32px/ med artens namn utan prickar och med bindestreck: storre-hackspett.png.
Arten slås upp i mappens listor *.json (vetenskapligtNamn, annars taxonId), och annars på det svenska namnet.
Alla djur ska titta åt höger: lägg till namnet i VANSTER om originalet tittar åt vänster, så spegelvänds det här.
Originalen ändras inte. neutral-fagelmarkor.png används för fågelarter utan egen bild,
och neutral-tassmarkor.png för däggdjur utan egen bild.

Skriver img/markorer/<speciesKey>.png (32 px, ikon) och <speciesKey>-karta.png (34 px, med vit kant så att
fågeln syns mot kartan), samma sak för "neutral" och "neutral-tass", och data/markorer.json: ["<speciesKey>", ...]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
KALLA, UT = ROOT / "fagelmarkorer/32px", ROOT / "img/markorer"
MAPPAR = {"fagelmarkorer": {"birds"}, "daggdjursmarkorer": {"mammals"}, "grod-och-kraldjursmarkorer": {"herps"}}
# Arter som inte finns i data/arter.json, till exempel rovdjur med dolda fynd: GBIF-nycklar
EXTRA = {"brunbjorn": "2433433", "fjallrav": "5219303", "jarv": "5219073", "lodjur": "2435240", "varg": "5219173", "grasiding": "5706769"}
VANSTER = {"arta", "artsangare", "backsvala", "bandelkorsnabb", "bergfink", "bla-karrhok", "blahake", "blames",
           "blasgas", "bofink", "brandkronad-kungsfagel", "brun-glada", "drillsnappa", "dvargbeckasin", "dvargmas",
           "dvargsparv", "entita", "fjallpipare", "fjallvrak", "flodsangare", "gardsmyg", "gra-flugsnappare",
           "grahakedopping", "grashoppsangare", "grasiska", "grasparv", "gronbena", "gronfink", "grongoling",
           "gronsangare", "gronsiska", "gulhampling", "gulsparv", "havssula", "hokuggla", "karrsnappa",
           "kaspisk-trut", "kornknarr", "kraka", "kungsfagel", "kustlabb", "kustsnappa", "lappmes", "lappsparv",
           "lappuggla", "lavskrika", "ljungpipare", "lovsangare", "mindre-flugsnappare", "mindre-hackspett",
           "mindre-korsnabb", "mindre-strandpipare", "morkulla", "mosnappa", "neutral-fagelmarkor", "nordsangare",
           "notskrika", "ortolansparv", "pilfink", "pungmes", "ringtrast", "rodhake", "rodspov",
           "rodstrupig-piplarka", "rorsangare", "rosenfink", "sadgas", "sanglarka", "savsangare", "sidensvans",
           "silltrut", "silvertarna", "sjoorre", "skarpiplarka", "skarsnappa", "skata", "skogsduva", "skrantarna",
           "smasnappa", "smaspov", "smatarna", "snatterand", "snosparv", "sparvuggla", "spillkraka",
           "steglits", "stenfalk", "stenknack", "stjartmes", "storre-hackspett", "svart-stork",
           "svarthakad-buskskvatta", "svarthatta", "svartmes", "talgoxe", "talltita", "taltrast", "tofsmes",
           "tofsvipa", "tornuggla", "tradgardstradkrypare", "tradkrypare", "tradpiplarka", "trastsangare",
           "varfagel", "vitryggig-hackspett"}
HOGER = {"aftonfalk", "mandarinand", "rodhalsad-gas", "rodhuvad-dykand", "stapphok", "stripgas", "tajgasangare", "tundragas",
         "aftonfalk", "agretthager", "alfagel", "angshok", "angspiplarka", "bergand", "berglarka", "berguv", "bivrak",
         "bjorktrast", "blasand", "brun-karrhok", "brunand", "brushane", "busksangare", "buskskvatta", "dalripa",
         "domherre", "dubbelbeckasin", "dubbeltrast", "duvhok", "ejder", "enkelbeckasin", "faltpiplarka", "fasan",
         "fiskgjuse", "fiskmas", "fisktarna", "fjallabb", "fjallgas", "fjallripa", "fjalluggla", "forsarla",
         "gluttsnappa", "gok", "goktyta", "gragas", "grahager", "gransangare", "grasand", "graspett", "gratrut",
         "gravand", "gularla", "halsbandsflugsnappare", "hampling", "harmsangare", "havsorn", "havstrut",
         "hoksangare", "hornuggla", "hussvala", "jaktfalk", "jarnsparv", "jarpe", "jorduggla", "kaja", "kanadagas",
         "karrsangare", "kattuggla", "kentsk-tarna", "knipa", "knolsvan", "koltrast", "kornsparv", "korp", "kricka",
         "kungsfiskare", "kungsorn", "kustpipare", "ladusvala", "larkfalk", "lundsangare", "mindre-sangsvan",
         "mandarinand", "myrsnappa", "myrspov", "naktergal", "nattskarra", "notkraka", "notvacka", "ormvrak", "orre", "parluggla",
         "pilgrimsfalk", "prutgas", "raka", "rapphona", "ringduva", "rod-glada", "rodbena", "rodhuvad-dykand", "rodhalsad-gas", "rodstjart",
         "rodvingetrast", "rordrom", "rorhona", "roskarl", "sadesarla", "salskrake", "sandlopare", "sangsvan",
         "savsparv", "sillgrissla", "skaggdopping", "skaggmes", "skarflacka", "skedand", "skogssnappa", "skrattmas",
         "slaguggla", "smadopping", "smaflackig-sumphona", "smalnabbad-simsnappa", "smalom", "smaskrake",
         "sommargylling", "sothona", "sparvhok", "spovsnappa", "stapphok", "stripgas", "stadsduva", "stare", "stenskvatta", "stjartand",
         "spetsbergsgas", "storlom", "storre-korsnabb", "storre-strandpipare", "storskarv", "storskrake", "storspov", "strandskata",
         "stromstare", "svart-rodstjart", "svarta", "svarthakedopping", "svarthalsad-dopping", "svartsnappa",
         "svarttarna", "svartvit-flugsnappare", "tajgasangare", "tallbit", "tjader", "tobisgrissla", "toppskarv", "tordmule",
         "tornfalk", "tornsangare", "tornseglare", "tornskata", "tradgardssangare", "tradlarka", "trana",
         "tretaig-hackspett", "tretaig-mas", "tundragas", "turkduva", "vaktel", "vassangare", "vattenrall", "videsparv", "vigg", "vinterhampling",
         "vit-stork", "vitkindad-gas"}

VANSTER_DJUR = {"akergroda", "atlig-groda", "bisam", "brunbjorn", "brunratta", "dovhjort", "dvargnabbmus",
                "falthare", "grasiding", "gravling", "hasselsnok", "igelkott", "iller", "knubbsal",
                "kopparodla", "lappnabbmus", "lokgroda", "lovgroda", "mardhund", "mindre-dvargnabbmus",
                "mindre-skogsmus", "mullvad", "radjur", "skogshare",
                "skogslammel", "skogsmard", "skogssork", "smavessla", "strandpadda", "tumlare", "varg", "vattensork"}   # däggdjur, grod- och kräldjur
# Övriga djur tittar åt höger eller rakt fram.

# Filnamn utan .png på bilder som inte ska användas än. GBIF räknar ätlig groda som gölgroda, så appen kan inte skilja dem åt.
VANTAR = {"atlig-groda"}


def slug(namn):
    return namn.lower().translate(str.maketrans("åäöéü ", "aaoeu-"))


def med_kant(im):
    """Vit kant, en pixel bred, runt figuren."""
    w, h = im.size
    ut = Image.new("RGBA", (w + 2, h + 2))
    for dx in (0, 1, 2):
        for dy in (0, 1, 2):
            ut.paste((255, 255, 255, 255), (dx, dy), im)
    ut.paste(im, (1, 1), im)
    return ut


def nycklar(mapp, grupper):
    """Filnamn → speciesKey för en mapp."""
    alla = json.loads((ROOT / "data/arter.json").read_text())
    arter = {k: v for k, v in alla.items() if v[2] in grupper}
    # samma namn på två arter (Kråka): den med flest fynd gäller
    nyckel = {slug(v[0]): k for k, v in sorted(arter.items(), key=lambda x: x[1][3]) if v[0]}
    dyntaxa = {v[4]: k for k, v in arter.items()}
    latin = {v[1]: k for k, v in arter.items()}
    for lista in sorted((ROOT / mapp).glob("*.json")):
        for a in json.loads(lista.read_text()):
            # latinska namnet först: listan kan ha fel id (kråkan hade svartkråkans)
            k = latin.get(a.get("vetenskapligtNamn")) or dyntaxa.get(a.get("taxonId"))
            if k:
                nyckel[Path(a["png32"]).stem] = k
    return nyckel | EXTRA | {"neutral-fagelmarkor": "neutral", "neutral-tassmarkor": "neutral-tass"}


def main():
    UT.mkdir(parents=True, exist_ok=True)
    klara = []
    for mapp, grupper in MAPPAR.items():
        nyckel = nycklar(mapp, grupper)
        for f in sorted((ROOT / mapp / "32px").glob("*.png")):
            if f.stem in VANTAR:
                print("väntar med", f.name)
                continue
            if f.stem not in nyckel:
                print("hittar ingen art för", f.name, file=sys.stderr)
                continue
            if mapp == "fagelmarkorer" and f.stem not in VANSTER | HOGER:
                print("OBS:", f.name, "står inte i VANSTER eller HOGER, läggs in som den är", file=sys.stderr)
            egen = f.parent.parent / "egna/32px" / f.name   # ritad av tools/rita_groddjur.py, tittar redan åt höger
            im = Image.open(egen if egen.exists() else f).convert("RGBA")
            if im.size != (32, 32):
                print("hoppar över", f.name, im.size, "(ska vara 32 × 32)", file=sys.stderr)
                continue
            if not egen.exists() and f.stem in (VANSTER if mapp == "fagelmarkorer" else VANSTER_DJUR):
                im = ImageOps.mirror(im)
            im.save(UT / f"{nyckel[f.stem]}.png", optimize=True)
            med_kant(im).save(UT / f"{nyckel[f.stem]}-karta.png", optimize=True)
            klara.append(nyckel[f.stem])
    (ROOT / "data/markorer.json").write_text(json.dumps([k for k in klara if not k.startswith("neutral")]) + "\n")
    print(len(klara), "bilder klara")


if __name__ == "__main__":
    main()
