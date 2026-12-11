#!/usr/bin/env python3
"""
Extractor de ofertas de empleo de la API pública de Arbeitnow.

Documentación: https://documenter.getpostman.com/view/18545278/UVJbJdKh
Endpoint:      https://www.arbeitnow.com/api/job-board-api?page=N

La API devuelve páginas de hasta 300 ofertas con la estructura:
    {"data": [...], "links": {"next": ...}, "meta": {...}}

El script recorre todas las páginas, elimina duplicados, enriquece cada oferta
con campos derivados útiles para análisis y guarda todo en un fichero JSON.

Uso:
    python arbeitnow_scraper.py                       # todas las páginas
    python arbeitnow_scraper.py --max-pages 3         # solo 3 páginas
    python arbeitnow_scraper.py -o ofertas.json --delay 2
    python arbeitnow_scraper.py --visa-sponsorship    # solo con patrocinio de visado

Solo usa la librería estándar de Python (3.8+).
"""

import argparse
import html
import json
import logging
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://www.arbeitnow.com/api/job-board-api"
USER_AGENT = "arbeitnow-data-extractor/1.0 (python-urllib)"

log = logging.getLogger("arbeitnow")


# --------------------------------------------------------------------------- #
# Descarga
# --------------------------------------------------------------------------- #
def fetch_page(page, visa_sponsorship=False, retries=5, timeout=30):
    """Descarga una página de la API con reintentos y backoff exponencial."""
    params = {"page": page}
    if visa_sponsorship:
        params["visa_sponsorship"] = "true"
    url = f"{BASE_URL}?{urlencode(params)}"

    for attempt in range(1, retries + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT,
                                        "Accept": "application/json"})
            with urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except HTTPError as e:
            # 429 (rate limit) y 5xx se reintentan; otros errores no.
            if e.code != 429 and e.code < 500:
                raise
            wait = int(e.headers.get("Retry-After", 0) or 0) or 2 ** attempt
            log.warning("HTTP %s en página %s (intento %s/%s). Esperando %ss",
                        e.code, page, attempt, retries, wait)
        except (URLError, TimeoutError, json.JSONDecodeError) as e:
            wait = 2 ** attempt
            log.warning("Error en página %s (intento %s/%s): %s. Esperando %ss",
                        page, attempt, retries, e, wait)
        time.sleep(wait)

    raise RuntimeError(f"No se pudo descargar la página {page} tras {retries} intentos")


def fetch_all(max_pages=None, delay=1.0, visa_sponsorship=False):
    """Recorre todas las páginas hasta que la API deje de devolver 'next'."""
    jobs, api_meta = [], {}
    page = 1
    while True:
        log.info("Descargando página %s ...", page)
        payload = fetch_page(page, visa_sponsorship=visa_sponsorship)
        data = payload.get("data") or []
        if page == 1:
            api_meta = payload.get("meta", {})
        log.info("  -> %s ofertas", len(data))
        if not data:
            break
        jobs.extend(data)

        if not (payload.get("links") or {}).get("next"):
            break
        if max_pages and page >= max_pages:
            log.info("Alcanzado el límite de %s páginas", max_pages)
            break
        page += 1
        time.sleep(delay)  # ser respetuosos con la API gratuita

    return jobs, api_meta, page


# --------------------------------------------------------------------------- #
# Limpieza y enriquecimiento
# --------------------------------------------------------------------------- #
_TAG_RE = re.compile(r"<[^>]+>")
_BLOCK_RE = re.compile(r"<\s*(br|/p|/li|/h\d|/div)\s*/?>", re.I)
_WS_RE = re.compile(r"[ \t]+")
_NL_RE = re.compile(r"\n\s*\n+")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_SALARY_RE = re.compile(
    r"(\d{1,3}(?:[.,]\d{3})+|\d{2,3}\s?[kK])\s*(?:€|EUR|Euro)"
    r"|(?:€|EUR)\s*(\d{1,3}(?:[.,]\d{3})+|\d{2,3}\s?[kK])"
)
_LANG_HINTS = {
    "de": {" und ", " der ", " die ", " wir ", " sie ", " für ", " mit "},
    "en": {" and ", " the ", " we ", " you ", " with ", " for ", " our "},
}


def html_to_text(raw):
    if not raw:
        return ""
    text = _BLOCK_RE.sub("\n", raw)
    text = html.unescape(_TAG_RE.sub("", text))
    text = _WS_RE.sub(" ", text)
    return _NL_RE.sub("\n\n", text).strip()


def guess_language(text):
    sample = f" {text[:3000].lower()} "
    scores = {lang: sum(sample.count(w) for w in words)
              for lang, words in _LANG_HINTS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def enrich(job):
    """Añade campos derivados sin modificar los originales de la API."""
    desc_text = html_to_text(job.get("description", ""))
    ts = job.get("created_at")
    created = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None
    url = job.get("url") or ""
    company_slug = None
    m = re.search(r"/companies/([^/]+)/", url)
    if m:
        company_slug = m.group(1)

    salaries = [a or b for a, b in _SALARY_RE.findall(desc_text)]

    job["derived"] = {
        "created_at_iso": created.isoformat() if created else None,
        "created_date": created.date().isoformat() if created else None,
        "created_weekday": created.strftime("%A") if created else None,
        "company_slug": company_slug,
        "description_text": desc_text,
        "description_length": len(desc_text),
        "description_word_count": len(desc_text.split()),
        "description_language": guess_language(desc_text),
        "emails_in_description": sorted(set(_EMAIL_RE.findall(desc_text))),
        "salary_mentions": salaries,
        "num_tags": len(job.get("tags") or []),
        "num_job_types": len(job.get("job_types") or []),
    }
    return job


def deduplicate(jobs):
    seen, unique = set(), []
    for j in jobs:
        key = j.get("slug") or j.get("url")
        if key in seen:
            continue
        seen.add(key)
        unique.append(j)
    return unique


def build_summary(jobs):
    """Estadísticas agregadas para un primer análisis exploratorio."""
    dates = [j["derived"]["created_date"] for j in jobs if j["derived"]["created_date"]]
    top = lambda c, n=20: [{"value": k, "count": v} for k, v in c.most_common(n)]
    return {
        "total_jobs": len(jobs),
        "remote_jobs": sum(1 for j in jobs if j.get("remote")),
        "unique_companies": len({j.get("company_name") for j in jobs}),
        "unique_locations": len({j.get("location") for j in jobs}),
        "date_range": {"oldest": min(dates), "newest": max(dates)} if dates else None,
        "jobs_with_salary_mention": sum(1 for j in jobs if j["derived"]["salary_mentions"]),
        "top_locations": top(Counter(j.get("location") for j in jobs)),
        "top_companies": top(Counter(j.get("company_name") for j in jobs)),
        "top_tags": top(Counter(t for j in jobs for t in j.get("tags") or [])),
        "job_types": top(Counter(t for j in jobs for t in j.get("job_types") or []), 50),
        "description_languages": dict(Counter(j["derived"]["description_language"] for j in jobs)),
        "jobs_per_day": dict(sorted(Counter(dates).items())),
    }


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def parse_args():
    p = argparse.ArgumentParser(description="Extrae ofertas de empleo de la API de Arbeitnow")
    p.add_argument("-o", "--output", default=None,
                   help="Fichero JSON de salida (por defecto: arbeitnow_jobs_<fecha>.json)")
    p.add_argument("--max-pages", type=int, default=None,
                   help="Número máximo de páginas a descargar (por defecto: todas)")
    p.add_argument("--delay", type=float, default=1.0,
                   help="Segundos de espera entre peticiones (por defecto: 1)")
    p.add_argument("--visa-sponsorship", action="store_true",
                   help="Solo ofertas con patrocinio de visado")
    p.add_argument("--no-enrich", action="store_true",
                   help="Guardar los datos tal cual los devuelve la API")
    return p.parse_args()


def main():
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    started = datetime.now(timezone.utc)

    raw_jobs, api_meta, pages = fetch_all(args.max_pages, args.delay, args.visa_sponsorship)
    jobs = deduplicate(raw_jobs)
    log.info("Ofertas descargadas: %s (únicas: %s)", len(raw_jobs), len(jobs))

    result = {
        "extraction": {
            "source": BASE_URL,
            "extracted_at": started.isoformat(),
            "duration_seconds": round((datetime.now(timezone.utc) - started).total_seconds(), 1),
            "pages_fetched": pages,
            "visa_sponsorship_filter": args.visa_sponsorship,
            "raw_count": len(raw_jobs),
            "unique_count": len(jobs),
            "api_meta": api_meta,
        },
    }
    if not args.no_enrich:
        jobs = [enrich(j) for j in jobs]
        result["summary"] = build_summary(jobs)
    result["jobs"] = jobs

    out = args.output or f"arbeitnow_jobs_{started:%Y%m%d_%H%M%S}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    log.info("Guardado en %s", out)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrumpido por el usuario")
