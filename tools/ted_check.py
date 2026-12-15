#!/usr/bin/env python3
"""TED napi lekérdezés a Pályázatfigyelőhöz.
Kiírja a még nem látott, releváns hirdetményeket (ted_new.json), és megjegyzi őket (ted_seen.json).
Használat: python3 ted_check.py"""
import json, os, subprocess, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SEEN = os.path.join(HERE, "ted_seen.json")
OUT = os.path.join(HERE, "ted_new.json")

# Magyarországi építési / műemléki / műalkotás CPV-kódok
HU_CPV = ("45212000 45212300 45212310 45212313 45212314 45212350 45212360 45453000 45453100 "
          "45262500 45262510 45262520 45443000 92311000 92312000 92310000 92522200 39298000 "
          "37535200 37535210 37535220 37535230 37535240 37535250 37535280 37535290 43325000 34928400 44912400")
TODAY = datetime.date.today()
SINCE = (TODAY - datetime.timedelta(days=45)).strftime("%Y%m%d")
QUERIES = {
    # nyitott magyar eljárások (ajánlattétel még lehetséges)
    "hu_open": f"buyer-country IN (HUN) AND notice-type IN (cn-standard cn-social cn-desg pin-cfc-standard pin-cfc-social) AND classification-cpv IN ({HU_CPV})",
    # magyar eredményhirdetések: nyertes fővállalkozók (alvállalkozói kapcsolat)
    "hu_award": f"buyer-country IN (HUN) AND notice-type IN (can-standard can-modif can-social) AND classification-cpv IN (45212314 45212350 45453100 45262500 92311000 92312000 92522200)",
    # EU-szerte: műalkotás-tervpályázatok és megbízások (Kunst am Bau, 1% artistique …)
    "eu_art": "notice-type IN (cn-desg cn-standard) AND classification-cpv IN (92311000 92312000)",
    # színház, állatkert, kiállítás, installáció, díszlet – szöveges keresés magyar ajánlatkérőknél
    "hu_scene": "buyer-country IN (HUN) AND FT IN (díszlet díszletek díszletgyártás díszletelemek díszletkivitelezés színpadi installáció kiállításépítés látványelem tematizálás műszikla állatkert vadaspark szobrászati figurális műgyanta üvegszálas polisztirol makett plasztika fafaragás stukkó játszótér játszóeszköz)",
}
FIELDS = ["publication-number", "notice-type", "notice-title", "buyer-name", "buyer-country",
          "deadline-receipt-tender-date-lot", "publication-date", "classification-cpv",
          "organisation-name-tenderer", "total-value", "place-of-performance"]


def search(query, days=45):
    since = (TODAY - datetime.timedelta(days=days)).strftime("%Y%m%d")
    body = json.dumps({"query": f"({query}) AND publication-date>={since}", "fields": FIELDS, "limit": 100, "scope": "ACTIVE"})
    r = subprocess.run(["curl", "-s", "-m", "60", "-X", "POST", "https://api.ted.europa.eu/v3/notices/search",
                        "-H", "Content-Type: application/json", "-d", body], capture_output=True, text=True)
    return json.loads(r.stdout).get("notices", [])


def pick(v):
    """A többnyelvű mezőből a magyar, ennek híján az angol, ennek híján az első szöveg."""
    if isinstance(v, dict):
        for k in ("hun", "eng"):
            if v.get(k):
                return v[k]
        return next(iter(v.values()), None)
    return v


seen = set(json.load(open(SEEN))) if os.path.exists(SEEN) else set()
new = []
for name, q in QUERIES.items():
    for n in search(q, 400 if name == "hu_scene" else 45):
        pn = n["publication-number"]
        if pn in seen:
            continue
        dl = [d[:10] for d in (n.get("deadline-receipt-tender-date-lot") or [])]
        if name != "hu_award" and dl and max(dl) < TODAY.isoformat():
            continue  # lejárt határidő
        seen.add(pn)
        new.append({
            "csoport": name,
            "szam": pn,
            "tipus": n.get("notice-type"),
            "cim": pick(n.get("notice-title")),
            "ajanlatkero": pick(n.get("buyer-name")),
            "orszag": n.get("buyer-country"),
            "hatarido": n.get("deadline-receipt-tender-date-lot"),
            "megjelent": n.get("publication-date"),
            "cpv": sorted(set(n.get("classification-cpv") or [])),
            "nyertes": pick(n.get("organisation-name-tenderer")),
            "ertek": n.get("total-value"),
            "link": f"https://ted.europa.eu/hu/notice/-/detail/{pn}",
        })
json.dump(sorted(seen), open(SEEN, "w"))
json.dump(new, open(OUT, "w"), ensure_ascii=False, indent=1)
print(len(new), "új TED-hirdetmény →", OUT)
