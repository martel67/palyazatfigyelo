#!/usr/bin/env python3
"""EKR (ekr.gov.hu) napi lekérdezés a Pályázatfigyelőhöz.
A nyilvános hirdetménykeresőből gyűjti ki a még élő, kulcsszóra illeszkedő felhívásokat,
amelyeket még nem látott (ekr_new.json), és megjegyzi őket (ekr_seen.json).
Használat: python3 ekr_check.py"""
import datetime, json, os, subprocess, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SEEN = os.path.join(HERE, "ekr_seen.json")
OUT = os.path.join(HERE, "ekr_new.json")
API = "https://ekr.gov.hu/api/publikus/kozbeszerzesi-hirdetmenyek"
WORDS = ["restaurálás", "restaurálása", "restaurátori", "kőfaragó", "kőfaragás", "kőrestaurálás",
         "szobor", "szobrászati", "műalkotás", "emlékmű", "műemlék", "műemléki", "díszletgyártás",
         "díszlet", "homlokzatfelújítás", "oltár", "kálvária", "templom", "kastély",
         # színházak, állatkertek, kiállítások, installációk
         "díszletelem", "díszletek", "díszletkivitelezés", "színpadi", "színházi", "kellék",
         "installáció", "kiállításépítés", "látványelem", "tematizálás",
         "tematikus", "műszikla", "sziklafal", "állatkert", "vadaspark", "élménypark", "makett",
         "dekoráció", "figura", "plasztika", "faragott", "öntött",
         # kültéri játszótéri eszközök, köztéri bútorok
         "játszótér", "játszótéri", "játszóeszköz", "játszóeszközök", "mászóka", "homokozó",
         "utcabútor", "utcabútorok", "ivókút", "díszkút", "szökőkút",
         # anyagok, technológiák (nem csak kő: műanyagtól a kőig)
         "műgyanta", "üvegszálas", "kompozit", "polisztirol", "habszobor", "gipszöntés", "stukkó",
         "bronzöntés", "fémszobor", "faszobor", "fafaragás", "3D nyomtatás", "CNC", "látványtervezés",
         "kiállításrendezés", "tárlatépítés"]


def get(params):
    url = API + "?" + urllib.parse.urlencode(params)
    r = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True, text=True)
    if not r.stdout.strip().startswith("{"):
        raise SystemExit("EKR nem érhető el (hálózati engedély kell az ekr.gov.hu címre): " + (r.stderr or r.stdout)[:200])
    return json.loads(r.stdout)



import re, tempfile
def pdf_deadline(hid):
    """A hirdetmény PDF-jében a határidő-sorok közelében álló legkésőbbi dátum (ÉÉÉÉ-HH-NN) vagy None."""
    try:
        with tempfile.TemporaryDirectory() as d:
            pdf = os.path.join(d, "h.pdf")
            subprocess.run(["curl", "-s", "-m", "60", "-o", pdf, f"{API}/{hid}/dokumentum-letoltes"], check=True)
            txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    except Exception:
        return None
    lines = txt.splitlines()
    best = None
    for i, ln in enumerate(lines):
        if not re.search(r"benyújtásának határid|ajánlattételi határid", ln, re.I):
            continue
        chunk = " ".join(lines[i:i + 8])
        for y, m, dd in re.findall(r"(20\d\d)[.\-/] ?(\d{1,2})[.\-/] ?(\d{1,2})", chunk):
            v = f"{y}-{int(m):02d}-{int(dd):02d}"
            if best is None or v > best:
                best = v
    return best

now = datetime.datetime.now(datetime.timezone.utc)
seen = set(json.load(open(SEEN))) if os.path.exists(SEEN) else set()
found = {}
for w in WORDS:
    j = get({"oldal": 1, "elemszam": 100, "rendezes": "hirdetmenyKozzetetelDatuma", "novekvo": "false",
             "tartalombanSzereploSzavak": w})
    for x in j.get("lista", []):
        dl = x.get("eljarasAjanlatteteliHatarido")
        if not dl or "felhívás" not in (x.get("hirdetmenyTipusa") or "").lower():
            continue
        # Az EKR-lista a hirdetmény EREDETI határidejét adja; meghosszabbításnál ez már elmúlt lehet.
        # Ezért a legfeljebb 45 napja lejártakat is visszaadjuk, ellenőrzendőként.
        lejart = datetime.datetime.fromisoformat(dl.replace("+0000", "+00:00")) <= now
        if lejart and datetime.datetime.fromisoformat(dl.replace("+0000", "+00:00")) <= now - datetime.timedelta(days=45):
            continue
        key = x["hirdetmenyEKRazonosito"].split("/")[0]
        if key in seen:
            continue
        item = found.setdefault(key, {
            "ekr": key,
            "targy": (x.get("eljarasTargya") or "").strip(),
            "ajanlatkero": (x.get("ajanlatkeroNeve") or "").lstrip("-\t "),
            "hatarido": dl[:10],
            "tipus": x.get("hirdetmenyTipusa"),
            "ted": x.get("tedAzonosito"),
            "hirdetmeny_id": x.get("id"),
            "link": f"https://ekr.gov.hu/portal/kozbeszerzes/eljarasok/{key}/reszletek",
            "kulcsszavak": [],
            "hatarido_ellenorizendo": lejart,
        })
        if w not in item["kulcsszavak"]:
            item["kulcsszavak"].append(w)
# Lejárt listaadatú eljárások: csak akkor tartjuk meg, ha az eljárásban később újabb hirdetmény
# (módosítás) jelent meg – ilyenkor a valódi határidő a módosító hirdetmény PDF-jében van.
for key in [k for k, v in found.items() if v.get("hatarido_ellenorizendo")]:
    try:
        lst = get({"oldal": 1, "elemszam": 50, "eljarasTechnikaiAzonosito": key}).get("lista", [])
    except Exception:
        lst = []
    pubs = sorted((x.get("hirdetmenyKozzetetelDatuma") or "", x.get("id")) for x in lst)
    if len(pubs) < 2 or pubs[-1][0] <= pubs[0][0]:
        del found[key]
        continue
    # A módosító hirdetmény PDF-jéből kiolvassuk az ajánlattételi határidőt.
    real = pdf_deadline(pubs[-1][1])
    if not real or real <= now.date().isoformat():
        del found[key]
        continue
    found[key]["modosito_hirdetmeny_id"] = pubs[-1][1]
    found[key]["modositas_datuma"] = pubs[-1][0][:10]
    found[key]["hatarido"] = real
    found[key]["hatarido_forras"] = "módosító hirdetmény PDF-je (ellenőrizd)"
seen.update(found)
json.dump(sorted(seen), open(SEEN, "w"))
json.dump(list(found.values()), open(OUT, "w"), ensure_ascii=False, indent=1)
print(len(found), "új EKR-felhívás →", OUT)
