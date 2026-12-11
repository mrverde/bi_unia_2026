#!/usr/bin/env python3
"""
Limpieza de las ofertas descargadas con arbeitnow_scraper.py.

Entrada : ofertas.json            (no se modifica)
Salida  : ofertas_limpias.json    (datos limpios)
          informe_limpieza.json   (estadísticas antes/después y valores no resueltos)

Qué hace:
  1. Elimina caracteres extraños (invisibles, de uso privado, emojis, mojibake)
     y normaliza comillas, guiones, viñetas y espacios tipográficos.
  2. Estandariza ubicaciones -> city / cities / country / countries / work_mode
     (nombres en inglés; el país se deduce con los propios datos y con GeoNames).
     Corrige el campo `remote` cuando la ubicación indica lo contrario.
  3. Estandariza tags (mayúsculas, puntuación, sinónimos, traducción al inglés)
     y separa el nivel de estudios a `education_level`.
  4. Estandariza job_types y los separa en contract_type / schedule / seniority.
  5. Elimina el HTML de las descripciones (incluido el doblemente escapado).
  Además: unifica nombres de empresa, limpia títulos (añade `title_clean`
  sin la coletilla de género) y elimina ofertas duplicadas.

Los valores originales se conservan en campos *_raw.

Uso:
    python limpiar_ofertas.py [-i ofertas.json] [-o ofertas_limpias.json]

GeoNames (cities500, CC-BY 4.0) se descarga la primera vez en ./cache/.
"""

import argparse
import html
import io
import json
import re
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
GEONAMES_URL = "https://download.geonames.org/export/dump/cities500.zip"
COUNTRYINFO_URL = "https://download.geonames.org/export/dump/countryInfo.txt"


# =========================================================================== #
# 1. Limpieza de caracteres
# =========================================================================== #
_MOJIBAKE_RE = re.compile(
    "[Â-ô][\u0080-¿ŒœŠšŸŽžƒ"
    "ˆ˜–—‘’‚“”„†‡•"
    "…‰‹›€™]+"
)
_TRANSLATE = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'", "`": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
    "«": '"', "»": '"', "‹": "'", "›": "'",
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-",
    "―": "-", "−": "-", "⁃": "-",
    "→": "->", "←": "<-", "⇒": "=>",
    "": "\n", "": "\n", "\r": "\n",
})
# Caracteres que, al principio de una línea, funcionan como viñeta.
_BULLETS = set("•·●○◦▪▫■□►▶▸▹‣⁃∙⦿✓✔✗✘☑✅➤➢➔➜➡→⇒★☆❖◆◇♦-*")
_KEEP_SYMBOLS = set("©®°")


def fix_mojibake(text):
    """Repara texto UTF-8 leído como cp1252 (p. ej. 'worldâ€™s' -> "world's")."""
    def repl(m):
        s = m.group(0)
        try:
            return s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return _MOJIBAKE_RE.sub(repl, text)


def clean_chars(text, multiline=False):
    """Elimina caracteres extraños y normaliza la tipografía."""
    if not text:
        return ""
    text = fix_mojibake(text)
    text = unicodedata.normalize("NFKC", text).translate(_TRANSLATE)
    out = []
    for ch in text:
        if ch in "\n\t":
            out.append(ch if multiline else " ")
            continue
        cat = unicodedata.category(ch)
        if cat == "Zs":                      # espacios raros (nbsp, estrecho...)
            out.append(" ")
        elif cat == "Co":                    # uso privado (viñetas de Word: )
            out.append("•")             # marcador temporal de viñeta
        elif cat in ("Cc", "Cf", "Cs", "Cn", "Me", "Sk") or "︀" <= ch <= "️":
            continue                         # control, invisibles, selectores
        elif "─" <= ch <= "▟":     # dibujo de cajas
            continue
        elif cat == "So" and ch not in _KEEP_SYMBOLS and ch not in _BULLETS:
            continue                         # emojis y pictogramas
        elif cat == "Mn" and not out:
            continue
        else:
            out.append(ch)
    text = unicodedata.normalize("NFC", "".join(out))

    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        # Viñetas al inicio de línea -> "- "
        m = re.match(r"^([" + re.escape("".join(_BULLETS)) + r"]\s*)+", line)
        if m and (len(line) > len(m.group(0))):
            line = "- " + line[m.end():].lstrip()
        elif m:
            line = ""
        # Viñetas/separadores en mitad de línea
        line = re.sub(r"\s*[•●▪■►▶‣∙✓✔➤➢➔➜➡★]\s*", " - ", line)
        line = re.sub(r"\s·\s", " - ", line)
        # Pictogramas/flechas que sobrevivan (p. ej. '✅', '⤵') fuera del inicio de línea
        line = "".join(ch for ch in line if not (
            (unicodedata.category(ch) == "So" and ch not in _KEEP_SYMBOLS)
            or "\u2190" <= ch <= "\u21ff" or "\u27f0" <= ch <= "\u27ff"
            or "\u2900" <= ch <= "\u297f" or "\u2b00" <= ch <= "\u2bff"))
        line = re.sub(r" {2,}", " ", line)
        lines.append(line.strip())
    if multiline:
        text = "\n".join(lines)
        return re.sub(r"\n{3,}", "\n\n", text).strip()
    return " ".join(l for l in lines if l).strip()


# =========================================================================== #
# 5. HTML -> texto
# =========================================================================== #
_DROP_BLOCKS = re.compile(r"<(script|style|iframe|noscript|svg)\b.*?</\1\s*>", re.I | re.S)
_LI = re.compile(r"<li\b[^>]*>", re.I)
_BLOCK = re.compile(r"</?(p|div|ul|ol|li|h[1-6]|br|hr|tr|table|section|figure|figcaption|pre|blockquote|center)\b[^>]*>", re.I)
_TAG = re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*\b[^<>]*>|<!--.*?-->", re.S)
# Arbeitnow oculta emails/enlaces con "-----", lo que deja etiquetas sin cerrar: '<a rel="x" ----------'
_BROKEN_TAG = re.compile(r"<[a-zA-Z][a-zA-Z0-9]*(?:\s+[\w:-]+(?:=(?:\"[^\"<>]*\"|'[^'<>]*'|[^\s<>]+))?)*"
                         r"(?:\s+-{3,})+")
_REDACTED = re.compile(r"(?<![\w-])-{5,}(?:\s+-{5,})*(?![\w-])")
_RULE_LINE = re.compile(r"^\s*[_=~*#-]{5,}\s*$", re.M)


def html_to_text(raw):
    if not raw:
        return ""
    text = raw
    # Algunas descripciones vienen escapadas dos veces (&lt;p&gt;): desescapar hasta estabilizar
    for _ in range(3):
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
        if not re.search(r"&(lt|gt|amp|quot|#\d+|#x[0-9a-f]+|[a-z]+);", text, re.I):
            break
    text = _DROP_BLOCKS.sub(" ", text)
    text = _BROKEN_TAG.sub(" [redacted]", text)
    text = _LI.sub("\n- ", text)
    text = _BLOCK.sub("\n", text)
    text = _TAG.sub("", text)
    text = html.unescape(text)
    text = _RULE_LINE.sub("", text)
    text = _REDACTED.sub("[redacted]", text)
    return clean_chars(text, multiline=True)


# =========================================================================== #
# Utilidades de mayúsculas
# =========================================================================== #
def smart_case(s):
    """Arregla cadenas TODO MAYÚSCULAS o todo minúsculas, respetando siglas cortas."""
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return s
    if all(c.isupper() for c in letters) and any(len(w) > 3 for w in re.findall(r"[^\W\d_]+", s)):
        return re.sub(r"[^\W\d_]+", lambda m: m.group(0) if len(m.group(0)) <= 3 else m.group(0).capitalize(), s)
    if all(c.islower() for c in letters):
        return s[0].upper() + s[1:]
    return s


# =========================================================================== #
# 2. Ubicaciones
# =========================================================================== #
COUNTRY_ALIASES = {
    "germany": "Germany", "deutschland": "Germany", "allemagne": "Germany", "de": "Germany",
    "duitsland": "Germany", "alemania": "Germany",
    "uk": "United Kingdom", "united kingdom": "United Kingdom", "gb": "United Kingdom",
    "great britain": "United Kingdom", "england": "United Kingdom", "scotland": "United Kingdom",
    "wales": "United Kingdom", "northern ireland": "United Kingdom", "royaume-uni": "United Kingdom",
    "netherlands": "Netherlands", "the netherlands": "Netherlands", "nederland": "Netherlands",
    "nl": "Netherlands", "pays-bas": "Netherlands", "países bajos": "Netherlands", "holland": "Netherlands",
    "france": "France", "fr": "France", "frankrijk": "France", "frankreich": "France", "francia": "France",
    "switzerland": "Switzerland", "schweiz": "Switzerland", "suisse": "Switzerland", "ch": "Switzerland",
    "svizzera": "Switzerland", "zwitserland": "Switzerland",
    "austria": "Austria", "österreich": "Austria", "at": "Austria",
    "spain": "Spain", "españa": "Spain", "es": "Spain", "belgium": "Belgium", "belgië": "Belgium",
    "ireland": "Ireland", "hungary": "Hungary", "australia": "Australia", "cyprus": "Cyprus",
    "india": "India", "canada": "Canada", "italy": "Italy", "portugal": "Portugal", "poland": "Poland",
    "us": "United States", "usa": "United States", "united states": "United States",
    "us east coast": "United States", "luxembourg": "Luxembourg",
}
# Regiones / provincias / estados -> país (para deducir el país y no confundirlas con ciudades)
REGIONS = {
    "Germany": ["bayern", "bavaria", "hessen", "hesse", "nordrhein-westfalen", "north rhine-westphalia",
                "baden-württemberg", "baden-wurttemberg", "niedersachsen", "lower saxony", "sachsen",
                "saxony", "sachsen-anhalt", "saxony-anhalt", "thüringen", "thuringia",
                "schleswig-holstein", "mecklenburg-vorpommern", "rheinland-pfalz", "rhineland-palatinate",
                "saarland", "bundesland bremen", "mittelfranken", "landkreis bergstraße", "brandenburg"],
    "Netherlands": ["noord-holland", "north holland", "hollande septentrionale", "zuid-holland",
                    "south holland", "noord-brabant", "north brabant", "overijssel", "gelderland",
                    "flevoland", "limburg", "limburgo", "zeeland", "groningen", "utrecht", "friesland",
                    "drenthe"],
    "France": ["île-de-france", "auvergne-rhône-alpes", "provence-alpes-côte-d'azur",
               "provence-alpes-côte d'azur", "nouvelle-aquitaine", "occitanie", "hauts-de-france",
               "grand est", "grand-est", "bourgogne-franche-comté", "pays de la loire", "pays-de-la-loire",
               "normandie", "bretagne", "centre-val de loire", "martinique", "nord", "loire-atlantique",
               "ain", "aube", "bas-rhin", "doubs", "haut-rhin", "haute-marne", "haute-savoie",
               "hauts-de-seine", "jura", "marne", "meuse", "yonne", "saône et loire", "côte d'or"],
    "Switzerland": ["aargau", "zürich", "zurich", "zug", "schwyz", "basel-landschaft", "berne", "luzern",
                    "lucerne", "zg"],
    "United Kingdom": ["greater london", "cheshire", "cheshire west and chester", "bracknell forest",
                       "oxfordshire", "gloucestershire", "norfolk"],
}
REGION_TO_COUNTRY = {r: c for c, rs in REGIONS.items() for r in rs}
# Regiones que nunca son ciudad, aunque vayan en primera posición
REGION_ONLY = {r for r in REGION_TO_COUNTRY} - {
    "utrecht", "groningen", "zürich", "zurich", "zug", "luzern", "lucerne", "brandenburg", "nord"}

# Nombre canónico en inglés (clave en minúsculas)
CITY_ALIASES = {
    "münchen": "Munich", "munich": "Munich", "schwabing-west": "Munich",
    "köln": "Cologne", "koeln": "Cologne", "cologne": "Cologne",
    "zürich": "Zurich", "zurich": "Zurich", "zuerich": "Zurich",
    "nürnberg": "Nuremberg", "nuremberg": "Nuremberg",
    "hannover": "Hanover", "hanover": "Hanover",
    "den haag": "The Hague", "the hague": "The Hague",
    "'s-hertogenbosch": "'s-Hertogenbosch", "'s hertogenbosch": "'s-Hertogenbosch",
    "den bosch": "'s-Hertogenbosch",
    "luzern": "Lucerne", "lucerne": "Lucerne",
    "genève": "Geneva", "genf": "Geneva", "geneva": "Geneva",
    "frankfurt": "Frankfurt am Main", "frankfurt am main": "Frankfurt am Main",
    "dusseldorf": "Düsseldorf", "duesseldorf": "Düsseldorf",
    "freiburg": "Freiburg im Breisgau", "freiburg im breisgau": "Freiburg im Breisgau",
    "halle": "Halle (Saale)", "halle (saale)": "Halle (Saale)",
    "ludwigshafen": "Ludwigshafen am Rhein",
    "berne": "Bern", "bâle": "Basel",
    "saint etienne": "Saint-Étienne", "saint-etienne": "Saint-Étienne",
    "wessling": "Weßling", "biel/bienne": "Biel/Bienne",
    "paris la défense": "Paris", "la défense": "Paris", "9th arrondissement of paris": "Paris",
    "amsterdam zuidoost": "Amsterdam", "charlottenburg": "Berlin", "mitte": "Berlin",
    "strava berlin": "Berlin",
    "mayfair": "London", "southwark": "London", "westminster": "London", "farringdon": "London",
    "finchley central": "London", "north london": "London", "moorgate london": "London",
    "croydon": "London", "nyc": "New York",
    "baar zg": "Baar", "köthen ot baasdorf": "Köthen", "qfi gilching": "Gilching",
    "biederbach baden-wurttemberg": "Biederbach", "bischofsheim bei frankfurt": "Bischofsheim",
    "saint ouen": "Saint-Ouen", "biel": "Biel/Bienne",
    "uk london": "London", "erfstadt": "Erftstadt", "maugio": "Mauguio", "landkreis bergstraße": None,
}
# País conocido de ciudades canónicas y de pueblos pequeños ausentes en GeoNames cities500
KNOWN_CITY_COUNTRY = {
    "Munich": "Germany", "Cologne": "Germany", "Nuremberg": "Germany", "Hanover": "Germany",
    "Frankfurt am Main": "Germany", "Düsseldorf": "Germany", "Freiburg im Breisgau": "Germany",
    "Halle (Saale)": "Germany", "Ludwigshafen am Rhein": "Germany", "Weßling": "Germany",
    "Berlin": "Germany", "Hamburg": "Germany", "Köthen": "Germany", "Gilching": "Germany",
    "Biederbach": "Germany", "Bischofsheim": "Germany", "Karlsbad": "Germany", "Grafschaft": "Germany",
    "Eschenburg": "Germany", "Saterland": "Germany", "Niddatal": "Germany", "Kösching": "Germany",
    "Windberge": "Germany", "Schemmerhofen": "Germany", "Lietzow": "Germany", "Waldsolms": "Germany",
    "Zurich": "Switzerland", "Lucerne": "Switzerland", "Geneva": "Switzerland", "Bern": "Switzerland",
    "Basel": "Switzerland", "Biel/Bienne": "Switzerland", "Baar": "Switzerland", "Birr": "Switzerland",
    "Stallikon": "Switzerland", "Widnau": "Switzerland", "Rapperswil-Jona": "Switzerland",
    "Lupfig": "Switzerland", "Döttingen": "Switzerland", "Root": "Switzerland",
    "The Hague": "Netherlands", "'s-Hertogenbosch": "Netherlands", "Amsterdam": "Netherlands",
    "Koudekerk aan den Rijn": "Netherlands",
    "Paris": "France", "Saint-Étienne": "France", "Saint-Ouen": "France", "Hossegor": "France",
    "London": "United Kingdom", "Ashby": "United Kingdom", "Calmsden": "United Kingdom",
    "Danehill": "United Kingdom", "New York": "United States",
}
# Ubicaciones completas que necesitan una interpretación manual
LOCATION_OVERRIDES = {
    "zilch uk": ([], ["United Kingdom"]),
    "undisclosed test site 35km from munich": ([], ["Germany"]),
}
# Ubicaciones que en realidad son varias ciudades juntas
SPLIT_ALIASES = {"köln-düsseldorf": ["Cologne", "Düsseldorf"], "freiburg-basel": ["Freiburg im Breisgau", "Basel"]}
# Fragmentos que no son ubicaciones
JUNK = {"headquarters", "hq", "neno hq", "nous hq", "some unzer locations", "welcome building",
        "edmo manufacturing & testing facility", "undisclosed test site 35km from munich",
        "emea", "europe", "eu", "global team", "hub", "editions", "the gent", "upline", "zilch",
        "timezone", "europe timezone", "home based", "acton", "employee", "office", "studio",
        "london studio", "berlin studio"}
REMOTE_RE = re.compile(r"remote|home\s?office|home based|poste à distance|werken op afstand|"
                       r"travail à distance|télétravail|anywhere", re.I)
HYBRID_RE = re.compile(r"hybrid|hybride", re.I)
ONSITE_RE = re.compile(r"on-?site", re.I)
NOISE_WORDS_RE = re.compile(
    r"\b(fully remote|full remote|remote job|remote location|remote|home ?office|home based|"
    r"poste à distance|werken op afstand|hybrid|on-?site|office|hq|headquarters|hub|wide|"
    r"anywhere in( the)?|all|within( the)?|from|only|hours|timezone|location)\b", re.I)
SPLIT_RE = re.compile(r"\s*;\s*|\s*\|\s*|\s+/\s*|\s*/\s+|(?<=[a-z])/(?=[A-Z])|\s+or\s+|\s+I\s+", re.I)


class Gazetteer:
    """Índice de ciudades de GeoNames: nombre -> [(nombre, país, población)]."""

    PREFERRED = {"DE", "CH", "AT", "NL", "BE", "LU", "FR", "GB", "IE"}

    def __init__(self):
        self.primary, self.alternate, self.cc_name = defaultdict(list), defaultdict(list), {}
        self.available = False
        try:
            self._load()
            self.available = True
        except Exception as e:  # sin red y sin caché: seguimos sin GeoNames
            print(f"AVISO: GeoNames no disponible ({e}); el país solo se deducirá de los datos.",
                  file=sys.stderr)

    @staticmethod
    def _download(url, dest):
        if not dest.exists():
            CACHE.mkdir(exist_ok=True)
            print(f"Descargando {url} ...", file=sys.stderr)
            req = Request(url, headers={"User-Agent": "arbeitnow-data-cleaner/1.0"})
            with urlopen(req, timeout=120) as r:
                dest.write_bytes(r.read())
        return dest

    def _load(self):
        info = self._download(COUNTRYINFO_URL, CACHE / "countryInfo.txt")
        for line in info.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                f = line.split("\t")
                self.cc_name[f[0]] = f[4]
        self.cc_name.update({"GB": "United Kingdom", "NL": "Netherlands", "US": "United States"})
        zpath = self._download(GEONAMES_URL, CACHE / "cities500.zip")
        with zipfile.ZipFile(zpath) as z, z.open("cities500.txt") as fh:
            for line in io.TextIOWrapper(fh, encoding="utf-8"):
                f = line.rstrip("\n").split("\t")
                name, ascii_, alts, cc, pop = f[1], f[2], f[3], f[8], int(f[14] or 0)
                entry = (name, cc, pop)
                keys = {name.lower(), ascii_.lower()}
                for k in keys:
                    self.primary[k].append(entry)
                if pop >= 1000 and alts:
                    for a in alts.split(","):
                        a = a.lower()
                        if a not in keys:
                            self.alternate[a].append(entry)

    def candidates(self, name):
        k = name.lower()
        return self.primary.get(k) or self.alternate.get(k) or []

    def best(self, name, country=None):
        """Mejor coincidencia (nombre, país, población); prioriza Europa occidental."""
        cands = self.candidates(name)
        if not cands:
            return None
        if country:
            same = [c for c in cands if self.cc_name.get(c[1]) == country]
            if same:
                return max(same, key=lambda c: c[2])
        pref = [c for c in cands if c[1] in self.PREFERRED]
        return max(pref or cands, key=lambda c: c[2])

    def country_of(self, name, prefer=None):
        b = self.best(name, prefer)
        return self.cc_name.get(b[1]) if b else None

    def has_country(self, name, country):
        return any(self.cc_name.get(c[1]) == country for c in self.candidates(name))


def _canon_city(token, gaz):
    k = token.lower()
    if k in CITY_ALIASES and CITY_ALIASES[k] is None:
        return None
    if k in CITY_ALIASES:
        return CITY_ALIASES[k]
    if gaz.available and gaz.primary.get(k):
        return gaz.best(token)[0]
    return token.title() if (token.isupper() or token.islower()) else token


def _parse_component(comp):
    """Clasifica un fragmento: ('country'|'region'|'city'|None, valor)."""
    c = comp.strip(" .,-:\"").strip()
    if c.startswith("'") and not c.lower().startswith("'s"):
        c = c.strip("'")
    if c.count("(") != c.count(")"):
        c = c.strip("()").strip()
    if not c or not re.search(r"[^\W\d_]", c) or re.search(r"\d", c) and not re.search(r"[a-z]{4}", c, re.I):
        return None, None
    if re.search(r"\d{2,}", c):            # direcciones / códigos postales
        return None, None
    k = c.lower()
    if k in JUNK:
        return None, None
    if k in COUNTRY_ALIASES:
        return "country", COUNTRY_ALIASES[k]
    if k in REGION_TO_COUNTRY:
        return "region", k
    return "city", c


def parse_location(raw, gaz):
    """Devuelve dict con cities (lista de (ciudad, país_explícito)), countries, work_mode."""
    text = clean_chars(raw)
    res = {"cities": [], "countries": [], "work_mode": None}
    if not text:
        return res
    if REMOTE_RE.search(text):
        res["work_mode"] = "Remote"
    elif HYBRID_RE.search(text):
        res["work_mode"] = "Hybrid"
    elif ONSITE_RE.search(text):
        res["work_mode"] = "On-site"

    if text.lower() in LOCATION_OVERRIDES:
        cities, countries = LOCATION_OVERRIDES[text.lower()]
        res["cities"] = [(c, None, None) for c in cities]
        res["countries"] = list(countries)
        return res
    text = re.sub(r"biel/bienne", "Biel", text, flags=re.I)
    text = re.sub(r"\bElsloo of Hoensbroek\b", "Elsloo; Hoensbroek", text, flags=re.I)
    # direcciones postales ("Stuttgart Schockenriedstr. 17")
    text = re.sub(r"\s+\S*(?:str\.|straße|strasse|street|road)\s*\d+\w*", "", text, flags=re.I)
    if text.lower() in SPLIT_ALIASES:
        res["cities"] = [(c, None, None) for c in SPLIT_ALIASES[text.lower()]]
        return res

    # Paréntesis: su contenido pasa a ser un fragmento más
    text = re.sub(r"\(([^)]*)\)", lambda m: "" if m.group(0).lower() in CITY_ALIASES else f", {m.group(1)}", text) \
        if not text.lower() in CITY_ALIASES else text
    for chunk in SPLIT_RE.split(text):
        if not chunk:
            continue
        chunk = re.sub(r"\s+-\s+|\s+-(?=\w)|(?<=\w)-\s+|:\s*", ", ", chunk)
        chunk = re.sub(r"^\s*(?:uk|gb|fr|nl|de)\s*-\s*", lambda m: m.group(0).strip(" -") + ", ", chunk, flags=re.I)
        comps = []
        for comp in chunk.split(","):
            comp = comp.strip()
            if comp.lower() in JUNK:
                continue
            if comp.lower() not in CITY_ALIASES:
                comp = NOISE_WORDS_RE.sub(" ", comp)
                comp = re.sub(r"\s+", " ", comp).strip(" -")
            comps.append(_parse_component(comp))
        country = next((v for t, v in comps if t == "country"), None)
        region = next((v for t, v in comps if t == "region"), None)
        country = country or (REGION_TO_COUNTRY.get(region) if region else None)
        found_city = False
        for i, (t, v) in enumerate(comps):
            if t == "country" and v not in res["countries"]:
                res["countries"].append(v)
            if t == "region" and i == 0 and v not in REGION_ONLY:
                t, v = "city", v          # 'Utrecht', 'Zug'... en primera posición son ciudad
            if t != "city":
                continue
            if v.lower() in REGION_ONLY:
                continue
            canon = _canon_city(v, gaz)
            if canon is None:
                continue
            known = v.lower() in CITY_ALIASES or (gaz.available and gaz.candidates(v))
            if found_city:
                # Fragmentos posteriores: solo si son ciudades grandes (p. ej. "Munich, Berlin, Kiel")
                b = gaz.best(v) if gaz.available else None
                if not (v.lower() in CITY_ALIASES or (b and b[2] >= 50000)):
                    continue
            elif i > 0 and not known:
                continue
            res["cities"].append((canon, country, region))
            found_city = True
        if not found_city and country and country not in res["countries"]:
            res["countries"].append(country)
    return res


def resolve_locations(jobs, gaz):
    """Segunda pasada: asigna país a cada ciudad usando los propios datos y GeoNames."""
    parsed = [parse_location(j.get("location", ""), gaz) for j in jobs]
    learned = defaultdict(Counter)
    for p in parsed:
        for city, ctry, _ in p["cities"]:
            if ctry:
                learned[city][ctry] += 1

    def country_for(city, explicit, loc_countries):
        if city in KNOWN_CITY_COUNTRY:
            return KNOWN_CITY_COUNTRY[city]
        for cand in ([explicit] if explicit else []) + loc_countries:
            if not gaz.available or not gaz.candidates(city) or gaz.has_country(city, cand) \
                    or city in learned and cand in learned[city]:
                return cand
        if city in learned:
            return learned[city].most_common(1)[0][0]
        return gaz.country_of(city) if gaz.available else None

    results = []
    for p in parsed:
        cities, countries = [], []
        for city, ctry, _ in p["cities"]:
            c = country_for(city, ctry, p["countries"])
            if city not in cities:
                cities.append(city)
            if c and c not in countries:
                countries.append(c)
        for c in p["countries"]:
            if c not in countries:
                countries.append(c)
        results.append({
            "city": cities[0] if cities else None,
            "cities": cities,
            "country": countries[0] if countries else None,
            "countries": countries,
            "work_mode": p["work_mode"],
        })
    return results


# =========================================================================== #
# 3. Tags
# =========================================================================== #
EDUCATION_TAGS = {
    "high school or equivalent": "High School", "high school": "High School",
    "high school coursework": "Some High School", "some high school coursework": "Some High School",
    "college coursework completed": "Some College", "some college coursework completed": "Some College",
    "associate degree": "Associate Degree", "associate's degree": "Associate Degree",
    "bachelor's degree": "Bachelor's Degree", "bachelor degree": "Bachelor's Degree",
    "master's degree": "Master's Degree", "master degree": "Master's Degree",
    "doctorate": "Doctorate", "phd": "Doctorate", "vocational": "Vocational Training",
    "professional": "Professional Qualification", "certification": "Certification",
}
TAG_TRANSLATIONS = {
    "achats": "Purchasing", "afstudeerstage": "Graduation Internship", "atelier": "Workshop",
    "ausbildung & studium": "Apprenticeship & Studies",
    "bouw en vastgoed den bosch": "Construction & Real Estate Den Bosch",
    "bouw en vastgoed utrecht": "Construction & Real Estate Utrecht",
    "commerce et vente": "Commerce & Sales",
    "dops - centre de services transverses - data": "DOPS - Shared Services Center - Data",
    "dops - centre de services transverses - production": "DOPS - Shared Services Center - Production",
    "direction à la formation et à la pédagogie": "Training & Pedagogy Department",
    "divisie bouw en vastgoed": "Construction & Real Estate Division",
    "er: trassierung und genehmigung": "ER: Route Planning & Permitting",
    "electronique et mécanique": "Electronics & Mechanics",
    "energies renouvelables et ressources": "Renewable Energy & Resources",
    "enseignement": "Teaching", "entwicklung": "Development",
    "exploitation assainissement - step": "Wastewater Treatment Operations - STEP",
    "finances et comptabilité": "Finance & Accounting", "financieel": "Finance",
    "fonction support": "Support Functions", "génie des procédés": "Process Engineering",
    "génie informatique heudiasyc": "Computer Engineering Heudiasyc", "hoofdkantoor": "Headquarters",
    "inl - institut des nanotechnologies de lyon": "INL - Lyon Institute of Nanotechnology",
    "in de fabriek": "Factory", "informatique": "IT", "ingenieurwesen": "Engineering",
    "ingénierie": "Engineering", "ingénierie pédagogique": "Instructional Design",
    "inkoop - verkoop": "Purchasing - Sales",
    "innovation et recherche académique et partenariale": "Innovation, Academic & Partnership Research",
    "installatie": "Installation", "juridisch": "Legal", "kantoor": "Office",
    "liris - laboratoire d'informatique en image et systèmes d'information":
        "LIRIS - Laboratory of Computer Imaging & Information Systems",
    "ltds - laboratoire de tribologie et dynamique des systèmes":
        "LTDS - Laboratory of Tribology & System Dynamics",
    "logistiek & transport": "Logistics & Transport", "logistique et supply chain": "Logistics & Supply Chain",
    "matériaux à haute performance et éco-matériaux": "High-Performance Materials & Eco-Materials",
    "migration / intégration": "Migration / Integration", "opérations": "Operations", "overig": "Other",
    "produkt entwicklung": "Product Development", "projecten en planning": "Projects & Planning",
    "prévenir - médecine du travail": "Prevention - Occupational Medicine",
    "racingnews365 - partner van handpicked": "RacingNews365 - Handpicked Partner",
    "recherche": "Research", "recherche & développement": "R&D", "stage": "Internship",
    "stage & afstuderen": "Internship & Graduation", "stage of afstuderen": "Internship & Graduation",
    "stage/alternance": "Internship / Work-Study", "vente": "Sales", "vertrieb": "Sales",
    "verwaltung": "Administration", "vie de campus": "Campus Life", "alle": "All",
    "beleid & handhaving": "Policy & Enforcement", "inspectie & milieu": "Inspection & Environment",
    "kwaliteit": "Quality", "système de production et fabrication avancée":
        "Production Systems & Advanced Manufacturing",
    "thermique et fluide": "Thermal & Fluid Engineering", "traitement et réseaux": "Processing & Networks",
    "ärztliches fachpersonal": "Medical Staff", "arbo": "Occupational Health & Safety",
    "aü-hensoldt": "Temporary Staffing - Hensoldt", "aü-tesat": "Temporary Staffing - Tesat",
    "aü-zeiss": "Temporary Staffing - Zeiss", "ia": "AI",
    # erratas
    "costumer": "Customer", "commerical": "Commercial",
}
# Sinónimos claros: clave normalizada -> forma canónica
TAG_SYNONYMS = {
    "gotomarket": "Go-to-Market", "gotomarketgtm": "Go-to-Market", "gtm": "Go-to-Market",
    "backend": "Backend", "frontend": "Frontend", "fullstack": "Full Stack",
    "rd": "R&D", "researchdevelopment": "R&D",
    "artificialintelligence": "AI", "ai": "AI",
    "ml": "Machine Learning", "machinelearning": "Machine Learning",
    "ma": "M&A", "mergersacquisitions": "M&A",
    "projectmanagement": "Project Management", "backoffice": "Back Office",
    "presales": "Pre-Sales", "ecommerce": "E-Commerce", "devops": "DevOps",
}


def tag_key(t):
    t = t.lower().replace("&", " ").replace("+", " ")
    t = re.sub(r"\band\b", " ", t)
    return re.sub(r"[\W_]+", "", t)


def pre_clean_tag(t):
    t = clean_chars(t)
    t = re.sub(r"^[*#\s]+|^\d{1,2}\.\s*|^and\s+", "", t).strip(" -_.,;:")
    t = re.sub(r"\s*&\s*", " & ", t)
    t = re.sub(r"(?<=\w) and (?=\w)", " & ", t)      # conector homogéneo: siempre '&'
    t = re.sub(r"\s+", " ", t)
    return t


def standardize_tags(jobs):
    """Devuelve, por oferta, (tags, education_level)."""
    staged = []
    for j in jobs:
        tags, edu = [], []
        for raw in j.get("tags") or []:
            t = pre_clean_tag(raw)
            if not t:
                continue
            k = t.lower()
            if k in EDUCATION_TAGS:
                edu.append(EDUCATION_TAGS[k])
                continue
            t = TAG_TRANSLATIONS.get(k, smart_case(t))
            tags.append(t)
        staged.append((tags, edu))

    # Forma canónica por grupo: la más frecuente (con sinónimos fijados)
    forms = defaultdict(Counter)
    for tags, _ in staged:
        for t in tags:
            forms[tag_key(t)][t] += 1
    canon = {}
    for k, cnt in forms.items():
        canon[k] = TAG_SYNONYMS.get(k) or max(cnt.items(), key=lambda kv: (kv[1], not kv[0].isupper()))[0]

    out = []
    for tags, edu in staged:
        seen, final = set(), []
        for t in tags:
            c = canon[tag_key(t)]
            if c not in seen:
                seen.add(c)
                final.append(c)
        out.append((final, list(dict.fromkeys(edu))))
    return out


# =========================================================================== #
# 4. Job types -> contract_type / schedule / seniority
# =========================================================================== #
JOB_TYPE_RULES = [
    # (regex sobre el valor en minúsculas, campo, valor canónico)
    (r"unbefristet|permanent|\bcdi\b|durée indéterminée|vast (contract|dienstverband)|onbepaalde tijd|"
     r"contrato indefinido|indefinite contract|open-ended", "contract_type", "Permanent"),
    (r"(?<!un)befristet|fixed[- ]term|\bcdd\b|durée déterminée|tijdelijk|(?<!on)bepaalde tijd",
     "contract_type", "Fixed-term"),
    (r"freelanc|selbstständig|independent contractor|auto-entrepreneur|indépendant|\bzzp\b|"
     r"self-employed|\bb2b\b", "contract_type", "Freelance"),
    (r"^contract$", "contract_type", "Contract"),
    (r"\bintern(ship)?\b|praktikum|\bstage\b|convention de stage", "contract_type", "Internship"),
    (r"working[- ]student|werkstudent", "contract_type", "Working Student"),
    (r"apprentice|ausbildung", "contract_type", "Apprenticeship"),
    (r"duales studium|dual studies", "contract_type", "Dual Study Program"),
    (r"trainee", "contract_type", "Traineeship"),
    (r"minijob|geringfügig|marginal employment", "contract_type", "Mini-job"),
    (r"^side$|nebentätigkeit|bijbaan", "contract_type", "Side Job"),
    (r"temporary|interim|zeitarbeit|arbeitnehmerüberlassung", "contract_type", "Temporary"),
    (r"payroll", "contract_type", "Payroll Employment"),
    (r"zero-hours|nul-uren|oproepcontract", "contract_type", "Zero-hours"),
    (r"full[- ]?time|vollzeit|\(100%\)|100-80%", "schedule", "Full-time"),
    (r"part[- ]?time|teilzeit|temps partiel|minijob|100-80%", "schedule", "Part-time"),
    (r"^entry$|berufseinstieg|débutant|entry[- ]level", "seniority", "Entry Level"),
    (r"^mid$", "seniority", "Mid Level"),
    (r"mid-senior", "seniority", "Mid-Senior Level"),
    (r"experienced|berufserfahren|expérimenté|ervaren|esperto|con experiencia|^professional$",
     "seniority", "Experienced"),
    (r"(?<!working )(?<!working-)\bstudent\b|no experience|aucune expérience|geen ervaring|hilfstätigkeit",
     "seniority", "Student / No Experience"),
    (r"teamleitung|team lead", "seniority", "Team Lead"),
    (r"^manager$|manager / supervisor|manager / superviseur", "seniority", "Manager"),
    (r"senior manager", "seniority", "Senior Manager"),
    (r"executive|geschäftsleitung|dirigeant|cadre", "seniority", "Executive"),
    (r"^director$", "seniority", "Director"),
    (r"^associate$", "seniority", "Associate"),
]
JOB_TYPE_RULES = [(re.compile(p), f, v) for p, f, v in JOB_TYPE_RULES]
# Valores genéricos que no aportan información (no se consideran "no resueltos")
JOB_TYPE_GENERIC = {"employee", "worker", "not specified", "employee - permanent"}


def standardize_job_types(values, unmapped):
    res = {"contract_type": [], "schedule": [], "seniority": []}
    for raw in values or []:
        v = clean_chars(raw).lower().strip()
        v = re.sub(r"^(fr|uk)\s+", "", v)
        hit = False
        for rx, field, canon in JOB_TYPE_RULES:
            if rx.search(v):
                hit = True
                if canon not in res[field]:
                    res[field].append(canon)
        if not hit and v not in JOB_TYPE_GENERIC:
            unmapped[raw] += 1
    return res


# =========================================================================== #
# Empresas y títulos
# =========================================================================== #
_LEGAL = r"\b(gmbh|ag|se|ltd|limited|inc|llc|b\.?v\.?|n\.?v\.?|sas|sarl|s\.?a\.?|plc|co\.?\s*kg|kg|ug|e\.?v\.?)\b"


def company_key(name):
    k = re.sub(_LEGAL, "", name.lower())
    return re.sub(r"[\W_]+", "", k)


def standardize_companies(names):
    groups = defaultdict(Counter)
    for n in names:
        groups[company_key(n)][n] += 1

    def score(item):
        n, c = item
        mixed = not (n.isupper() or n.islower())
        return (mixed, n.count(" "), sum(ch.isupper() for ch in n), c, len(n))
    return {n: max(cnt.items(), key=score)[0] for cnt in groups.values() for n in cnt}


_GENDER_TOKEN = r"(?:[mwfdhxvi]|div\.?|divers|inter|nb|\*)"
_GENDER = re.compile(
    r"\s*[\(\[]\s*(?:all genders?|alle geschlechter|gn\*?|" + _GENDER_TOKEN +
    r"\s*\*?(?:\s*[/|,]\s*(?:" + _GENDER_TOKEN + r")?\s*\*?)+)\s*[\)\]]"
    r"|\s*[-|,]?\s*\b[mwf]\s*/\s*[wmf]\s*/\s*[dx]\b",
    re.I,
)


def clean_title(raw):
    t = clean_chars(html.unescape(html.unescape(raw or "")))
    t = smart_case(t) if t.isupper() else t
    t_clean = _GENDER.sub("", t)
    t_clean = re.sub(r"\(\s*\)", "", t_clean)
    t_clean = re.sub(r"\s+", " ", t_clean).strip(" -|,*")
    return t, t_clean


# =========================================================================== #
# Campos derivados y resumen (mismo formato que arbeitnow_scraper.py)
# =========================================================================== #
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_SALARY_RE = re.compile(
    r"(\d{1,3}(?:[.,]\d{3})+|\d{2,3}\s?[kK])\s*(?:€|EUR|Euro)"
    r"|(?:€|EUR)\s*(\d{1,3}(?:[.,]\d{3})+|\d{2,3}\s?[kK])"
)
_LANG_HINTS = {
    "de": {" und ", " der ", " die ", " wir ", " sie ", " für ", " mit "},
    "en": {" and ", " the ", " we ", " you ", " with ", " for ", " our "},
    "fr": {" et ", " les ", " des ", " nous ", " vous ", " pour ", " avec "},
    "nl": {" en ", " het ", " een ", " wij ", " je ", " voor ", " met "},
}


def guess_language(text):
    sample = f" {text[:3000].lower()} "
    scores = {lang: sum(sample.count(w) for w in words) for lang, words in _LANG_HINTS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def build_summary(jobs):
    top = lambda c, n=20: [{"value": k, "count": v} for k, v in c.most_common(n)]
    dates = [j["derived"]["created_date"] for j in jobs if j["derived"].get("created_date")]
    return {
        "total_jobs": len(jobs),
        "remote_jobs": sum(1 for j in jobs if j["remote"]),
        "unique_companies": len({j["company_name"] for j in jobs}),
        "unique_cities": len({c for j in jobs for c in j["cities"]}),
        "unique_countries": len({c for j in jobs for c in j["countries"]}),
        "date_range": {"oldest": min(dates), "newest": max(dates)} if dates else None,
        "jobs_with_salary_mention": sum(1 for j in jobs if j["derived"]["salary_mentions"]),
        "top_countries": top(Counter(j["country"] for j in jobs), 30),
        "top_cities": top(Counter(j["city"] for j in jobs)),
        "work_mode": dict(Counter(j["work_mode"] for j in jobs)),
        "top_companies": top(Counter(j["company_name"] for j in jobs)),
        "top_tags": top(Counter(t for j in jobs for t in j["tags"]), 30),
        "contract_type": top(Counter(v for j in jobs for v in j["contract_type"]), 50),
        "schedule": top(Counter(v for j in jobs for v in j["schedule"]), 50),
        "seniority": top(Counter(v for j in jobs for v in j["seniority"]), 50),
        "education_level": top(Counter(v for j in jobs for v in j["education_level"]), 50),
        "description_languages": dict(Counter(j["derived"]["description_language"] for j in jobs)),
        "jobs_per_day": dict(sorted(Counter(dates).items())),
    }


# =========================================================================== #
# Main
# =========================================================================== #
def main():
    ap = argparse.ArgumentParser(description="Limpia ofertas.json")
    ap.add_argument("-i", "--input", default=str(HERE / "ofertas.json"))
    ap.add_argument("-o", "--output", default=str(HERE / "ofertas_limpias.json"))
    ap.add_argument("-r", "--report", default=str(HERE / "informe_limpieza.json"))
    args = ap.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)
    jobs = data["jobs"] if isinstance(data, dict) else data
    print(f"Ofertas leídas: {len(jobs)}", file=sys.stderr)

    gaz = Gazetteer()
    locations = resolve_locations(jobs, gaz)
    tag_results = standardize_tags(jobs)
    company_map = standardize_companies([clean_chars(j.get("company_name", "")) for j in jobs])
    unmapped_job_types = Counter()

    cleaned = []
    for j, loc, (tags, edu) in zip(jobs, locations, tag_results):
        title, title_clean = clean_title(j.get("title"))
        company = company_map[clean_chars(j.get("company_name", ""))]
        jt = standardize_job_types(j.get("job_types"), unmapped_job_types)
        desc = html_to_text(j.get("description", ""))

        remote = bool(j.get("remote"))
        if loc["work_mode"] == "Remote":
            remote = True
        elif loc["work_mode"] == "On-site":
            remote = False
        work_mode = loc["work_mode"] or ("Remote" if remote else None)

        derived = dict(j.get("derived") or {})
        derived.pop("description_text", None)        # ahora `description` ya es texto plano
        derived.update({
            "description_length": len(desc),
            "description_word_count": len(desc.split()),
            "description_language": guess_language(desc),
            "emails_in_description": sorted(set(_EMAIL_RE.findall(desc))),
            "salary_mentions": [a or b for a, b in _SALARY_RE.findall(desc)],
            "num_tags": len(tags),
            "num_job_types": len(jt["contract_type"]) + len(jt["schedule"]) + len(jt["seniority"]),
        })
        cleaned.append({
            "slug": j.get("slug"),
            "company_name": company,
            "title": title,
            "title_clean": title_clean,
            "description": desc,
            "remote": remote,
            "work_mode": work_mode,
            "url": j.get("url"),
            "tags": tags,
            "education_level": edu,
            "job_types": jt["contract_type"] + jt["schedule"] + jt["seniority"],
            "contract_type": jt["contract_type"],
            "schedule": jt["schedule"],
            "seniority": jt["seniority"],
            "location": loc["city"],
            "city": loc["city"],
            "cities": loc["cities"],
            "country": loc["country"],
            "countries": loc["countries"],
            "created_at": j.get("created_at"),
            "derived": derived,
            "location_raw": j.get("location"),
            "tags_raw": j.get("tags"),
            "job_types_raw": j.get("job_types"),
            "company_name_raw": j.get("company_name"),
        })

    # Duplicados: mismo título (sin coletilla), empresa y ubicación -> se queda la más reciente
    cleaned.sort(key=lambda x: x["created_at"] or 0, reverse=True)
    seen, unique, dups = set(), [], 0
    for j in cleaned:
        key = (j["title_clean"].lower(), j["company_name"].lower(), tuple(j["cities"]),
               tuple(j["countries"]), j["work_mode"])
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        unique.append(j)

    # ---------------- informe ----------------
    before = {
        "jobs": len(jobs),
        "unique_locations": len({j.get("location") for j in jobs}),
        "unique_tags": len({t for j in jobs for t in j.get("tags") or []}),
        "unique_job_types": len({t for j in jobs for t in j.get("job_types") or []}),
        "unique_companies": len({j.get("company_name") for j in jobs}),
        "remote_true": sum(1 for j in jobs if j.get("remote")),
        "descriptions_with_html": sum(1 for j in jobs if re.search(r"<[a-z]|&lt;", j.get("description", ""), re.I)),
    }
    after = {
        "jobs": len(unique),
        "duplicates_removed": dups,
        "unique_cities": len({c for j in unique for c in j["cities"]}),
        "unique_countries": len({c for j in unique for c in j["countries"]}),
        "jobs_without_city": sum(1 for j in unique if not j["city"]),
        "jobs_without_country": sum(1 for j in unique if not j["country"]),
        "unique_tags": len({t for j in unique for t in j["tags"]}),
        "unique_job_types": len({t for j in unique for t in j["job_types"]}),
        "unique_companies": len({j["company_name"] for j in unique}),
        "remote_true": sum(1 for j in unique if j["remote"]),
        "jobs_with_education_level": sum(1 for j in unique if j["education_level"]),
        "descriptions_with_html": sum(1 for j in unique if re.search(r"<[a-z][a-z0-9]*[\s>/]", j["description"], re.I)),
    }
    raw_remote = {j["slug"]: bool(j.get("remote")) for j in jobs}
    after["remote_changed"] = sum(1 for j in unique if j["remote"] != raw_remote[j["slug"]])

    loc_map = defaultdict(Counter)
    for j in unique:
        loc_map[j["location_raw"] or ""][json.dumps([j["cities"], j["countries"], j["work_mode"]],
                                                    ensure_ascii=False)] += 1
    no_country = Counter(j["location_raw"] for j in unique if j["location_raw"] and not j["country"])
    report = {
        "before": before,
        "after": after,
        "unmapped_job_types": dict(unmapped_job_types.most_common()),
        "locations_without_country": dict(no_country.most_common()),
        "location_mapping": {k: json.loads(next(iter(v))) for k, v in sorted(loc_map.items())},
        "company_merges": {c: sorted({j["company_name_raw"] for j in unique if j["company_name"] == c})
                           for c in sorted({j["company_name"] for j in unique})
                           if len({j["company_name_raw"] for j in unique if j["company_name"] == c}) > 1},
        "all_tags": dict(Counter(t for j in unique for t in j["tags"]).most_common()),
        "all_job_types": dict(Counter(t for j in unique for t in j["job_types"]).most_common()),
        "all_cities": dict(Counter(c for j in unique for c in j["cities"]).most_common()),
        "all_countries": dict(Counter(c for j in unique for c in j["countries"]).most_common()),
    }

    result = {
        "extraction": data.get("extraction") if isinstance(data, dict) else None,
        "cleaning": {"source_file": Path(args.input).name, "before": before, "after": after},
        "summary": build_summary(unique),
        "jobs": unique,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(json.dumps({"before": before, "after": after}, indent=2, ensure_ascii=False), file=sys.stderr)
    print(f"Guardado: {args.output}\nInforme:  {args.report}", file=sys.stderr)


if __name__ == "__main__":
    main()
