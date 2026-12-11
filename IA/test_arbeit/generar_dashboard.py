#!/usr/bin/env python3
"""
Genera un dashboard interactivo (un único HTML, sin servidor) a partir de
ofertas_limpias.json.

Uso:
    python generar_dashboard.py [-i ofertas_limpias.json] [-o dashboard.html]

- Las coordenadas de las ciudades se obtienen de GeoNames (cache/cities500.zip,
  que descarga limpiar_ofertas.py la primera vez).
- La plantilla visual está en plantilla_dashboard.html; los datos se incrustan
  en ella de forma compacta (sin descripciones).
- Regla acordada: las ofertas sin modalidad indicada cuentan como "On-site".
"""

import argparse
import io
import json
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
TEMPLATE = HERE / "plantilla_dashboard.html"
URL_PREFIX = "https://www.arbeitnow.com/jobs/companies/"

WORK_MODES = ["Remote", "Hybrid", "On-site"]
LANGS = ["en", "de", "fr", "nl", "xx"]          # xx = desconocido
SENIORITY_ORDER = ["Student / No Experience", "Entry Level", "Associate", "Mid Level",
                   "Experienced", "Mid-Senior Level", "Team Lead", "Manager",
                   "Senior Manager", "Director", "Executive"]
# Lugares que GeoNames tiene con otro nombre o en otro "país" (Martinica = MQ)
MANUAL_COORDS = {
    ("Ashby", "GB"): (52.7460, -1.4760),            # Ashby-de-la-Zouch
    ("Fort-de-France", "FR"): (14.6037, -61.0742),
    ("Brantôme-en-Périgord", "FR"): (45.3617, 0.6497),
}
CC_OVERRIDES = {"United Kingdom": "GB", "Netherlands": "NL", "United States": "US"}


def country_codes():
    codes = {}
    for line in (CACHE / "countryInfo.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            f = line.split("\t")
            codes[f[4]] = f[0]
    codes.update(CC_OVERRIDES)
    return codes


def load_coords(pairs):
    """pairs: {(ciudad, código_país)} -> {(ciudad, código_país): (lat, lon)}."""
    names = {c.lower() for c, _ in pairs}
    best = {}
    with zipfile.ZipFile(CACHE / "cities500.zip") as z, z.open("cities500.txt") as fh:
        for line in io.TextIOWrapper(fh, encoding="utf-8"):
            f = line.split("\t")
            primary = {f[1].lower(), f[2].lower()}
            keys = primary | ({a.lower() for a in f[3].split(",")} if f[3] else set())
            hit = keys & names
            if not hit:
                continue
            cc, pop = f[8], int(f[14] or 0)
            for k in hit:
                score = (k in primary, pop)       # nombre principal > alternativo; luego población
                if (k, cc) not in best or score > best[(k, cc)][0]:
                    best[(k, cc)] = (score, round(float(f[4]), 4), round(float(f[5]), 4))
    return {(c, cc): best[(c.lower(), cc)][1:] for c, cc in pairs if (c.lower(), cc) in best}


def load_coords_country_files(missing):
    """Respaldo para pueblos que no están en cities500: ficheros completos por país
    (https://download.geonames.org/export/dump/<CC>.zip), cacheados en ./cache/."""
    from urllib.request import Request, urlopen
    by_cc = {}
    for c, cc in missing:
        by_cc.setdefault(cc, set()).add(c.lower())
    found = {}
    for cc, names in by_cc.items():
        path = CACHE / f"{cc}.zip"
        if not path.exists():
            print(f"Descargando GeoNames {cc}.zip ...", file=sys.stderr)
            req = Request(f"https://download.geonames.org/export/dump/{cc}.zip",
                          headers={"User-Agent": "arbeitnow-dashboard/1.0"})
            with urlopen(req, timeout=300) as r:
                path.write_bytes(r.read())
        with zipfile.ZipFile(path) as z, z.open(f"{cc}.txt") as fh:
            for line in io.TextIOWrapper(fh, encoding="utf-8"):
                f = line.split("\t")
                if f[6] not in ("P", "A", "L", "S"):   # poblaciones, divisiones, áreas, lugares
                    continue
                primary = {f[1].lower(), f[2].lower()}
                hit = primary & names
                if not hit:
                    continue
                rank = {"P": 3, "A": 2, "L": 1, "S": 0}[f[6]]
                for k in hit:
                    score = (rank, int(f[14] or 0))
                    if (k, cc) not in found or score > found[(k, cc)][0]:
                        found[(k, cc)] = (score, round(float(f[4]), 4), round(float(f[5]), 4))
    return {(c, cc): found[(c.lower(), cc)][1:] for c, cc in missing if (c.lower(), cc) in found}


def main():
    ap = argparse.ArgumentParser(description="Genera dashboard.html")
    ap.add_argument("-i", "--input", default=str(HERE / "ofertas_limpias.json"))
    ap.add_argument("-o", "--output", default=str(HERE / "dashboard.html"))
    args = ap.parse_args()

    data = json.load(open(args.input, encoding="utf-8"))
    jobs = data["jobs"]
    codes = country_codes()

    # ---- dimensiones (valores únicos -> índice) ----
    def ordered(values, order=None):
        cnt = Counter(values)
        if order:
            return [v for v in order if v in cnt] + sorted(v for v in cnt if v not in order)
        return [v for v, _ in cnt.most_common()]

    companies = ordered(j["company_name"] for j in jobs)
    countries = ordered(j["country"] for j in jobs if j["country"])
    places = ordered((j["city"], j["country"]) for j in jobs if j["city"])
    tags = ordered(t for j in jobs for t in j["tags"])
    contracts = ordered(v for j in jobs for v in j["contract_type"])
    schedules = ordered(v for j in jobs for v in j["schedule"])
    seniorities = ordered((v for j in jobs for v in j["seniority"]), SENIORITY_ORDER)
    days = sorted({j["derived"]["created_date"] for j in jobs})

    idx = lambda lst: {v: i for i, v in enumerate(lst)}
    i_co, i_cn, i_pl, i_tg = idx(companies), idx(countries), idx(places), idx(tags)
    i_ct, i_sc, i_se, i_dy = idx(contracts), idx(schedules), idx(seniorities), idx(days)

    pairs = {(c, codes.get(cn)) for c, cn in places if codes.get(cn)}
    coords = load_coords(pairs)
    coords.update({k: v for k, v in MANUAL_COORDS.items() if k in pairs})
    missing_pairs = pairs - coords.keys()
    if missing_pairs:
        coords.update(load_coords_country_files(missing_pairs))
    place_rows = []
    for city, cn in places:
        ll = coords.get((city, codes.get(cn)))
        place_rows.append([city, i_cn.get(cn, -1), ll[0] if ll else None, ll[1] if ll else None])
    missing = [p for p, r in zip(places, place_rows) if r[2] is None]

    rows = []
    for j in jobs:
        wm = j["work_mode"] if j["work_mode"] in ("Remote", "Hybrid") else "On-site"
        lang = j["derived"].get("description_language") or "xx"
        url = j["url"] or ""
        rows.append([
            j["title_clean"] or j["title"],
            i_co[j["company_name"]],
            i_pl[(j["city"], j["country"])] if j["city"] else -1,
            i_cn[j["country"]] if j["country"] else -1,
            WORK_MODES.index(wm),
            [i_ct[v] for v in j["contract_type"]],
            [i_sc[v] for v in j["schedule"]],
            [i_se[v] for v in j["seniority"]],
            [i_tg[v] for v in j["tags"]],
            LANGS.index(lang) if lang in LANGS else LANGS.index("xx"),
            i_dy[j["derived"]["created_date"]],
            url[len(URL_PREFIX):] if url.startswith(URL_PREFIX) else url,
        ])

    payload = {
        "meta": {
            "generated": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
            "extracted": (data.get("extraction") or {}).get("extracted_at", "")[:10],
            "urlPrefix": URL_PREFIX,
        },
        "dims": {
            "company": companies, "country": countries, "place": place_rows, "tag": tags,
            "contract": contracts, "schedule": schedules, "seniority": seniorities, "day": days,
            "workMode": WORK_MODES, "lang": LANGS,
        },
        "jobs": rows,
    }
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", blob)
    Path(args.output).write_text(html, encoding="utf-8")

    print(f"Ofertas: {len(rows)} | ciudades: {len(places)} (sin coordenadas: {len(missing)})", file=sys.stderr)
    if missing:
        print("  Sin coordenadas:", ", ".join(f"{c} ({cn})" for c, cn in missing[:30]), file=sys.stderr)
    print(f"Dashboard: {args.output} ({len(html) / 1e6:.1f} MB)", file=sys.stderr)


if __name__ == "__main__":
    main()
