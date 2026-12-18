"""OgmaLab – connecteur de navigateur : normalisation des articles capturés sur le web.

L'extension Chrome/Edge (dossier browser_connector) lit les métadonnées de la page (balises citation_*, Dublin Core,
JSON-LD…) et les envoie au serveur local d'OgmaLab (127.0.0.1:8000). Ce module, sans Qt, nettoie ces données :
auteurs au format « Nom, I. », DOI, année, nom de fichier du PDF, clé de citation, et télécharge un PDF en accès libre.
"""
from i18n import tr, trf  # noqa: E402,F401
import base64
import os
import re
import secrets
import unicodedata

import requests

MAX_PDF_BYTES = 80 * 1024 * 1024
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.I)
PAIR_CODE_LEN = 6


def new_pair_code():
    return "".join(secrets.choice("0123456789") for _ in range(PAIR_CODE_LEN))


def new_token():
    return secrets.token_urlsafe(32)


def clean_doi(value):
    """Extrait un DOI d'un texte, d'une adresse doi.org ou d'un préfixe « doi: »."""
    if not value:
        return ""
    m = DOI_RE.search(str(value))
    return m.group(1).rstrip(".,;)]}").strip() if m else ""


def clean_year(value):
    m = re.search(r"(1[5-9]\d\d|20\d\d|21\d\d)", str(value or ""))
    return m.group(1) if m else ""


def _initials(given):
    parts = [g for g in re.split(r"[\s.]+", given) if g]
    out = []
    for g in parts:
        if "-" in g:                                   # Jean-Pierre -> J.-P.
            out.append("-".join(f"{h[0]}." for h in g.split("-") if h))
        else:
            out.append(f"{g[0]}.")
    return " ".join(out)


def normalize_author(name):
    """« Marie Dupont », « Dupont, Marie », « DUPONT Marie-Claire » -> « Dupont, M. » (format APA du projet)."""
    name = " ".join(str(name or "").replace(" ", " ").split()).strip(" ,;")
    if not name:
        return ""
    if "," in name:
        family, given = [p.strip() for p in name.split(",", 1)]
    else:
        tokens = name.split(" ")
        if len(tokens) == 1:
            return tokens[0]
        caps = [t for t in tokens if t.isupper() and len(t) > 1]
        if caps and len(caps) < len(tokens):           # « DUPONT Marie » : le nom est en capitales
            family = " ".join(caps)
            given = " ".join(t for t in tokens if t not in caps)
        else:
            particles = {"de", "da", "del", "della", "der", "di", "du", "la", "le", "van", "von", "dos", "des"}
            i = len(tokens) - 1
            while i > 1 and tokens[i - 1].lower() in particles:
                i -= 1
            family, given = " ".join(tokens[i:]), " ".join(tokens[:i])
    if family.isupper() and len(family) > 2:
        family = family.title()
    ini = _initials(given)
    return f"{family}, {ini}" if ini else family


def normalize_authors(authors):
    """Liste (ou texte séparé par « ; ») -> « Nom, I.; Nom2, I. » sans doublons."""
    if isinstance(authors, str):
        authors = re.split(r";|\n| and | et ", authors)
    seen, out = set(), []
    for a in authors or []:
        n = normalize_author(a)
        if n and n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return "; ".join(out)


def citation_key(authors, year, title=""):
    first = authors.split(";")[0].split(",")[0] if authors else ""
    if not first and title:
        first = title.split()[0]
    first = unicodedata.normalize("NFKD", first).encode("ascii", "ignore").decode()
    first = re.sub(r"\W+", "", first) or "Anon"
    return f"{first}{year or 'sd'}"


def safe_filename(title, fallback="article"):
    base = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    base = re.sub(r"[^\w\- ]+", "", base).strip()
    base = re.sub(r"\s+", "_", base)[:80].strip("_")
    return (base or fallback) + ".pdf"


def unique_path(folder, filename):
    os.makedirs(folder, exist_ok=True)
    root, ext = os.path.splitext(filename)
    path, n = os.path.join(folder, filename), 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{root}_{n}{ext}")
        n += 1
    return path


def is_pdf(data):
    return isinstance(data, (bytes, bytearray)) and data[:1024].lstrip().startswith(b"%PDF")


def decode_pdf(b64):
    """PDF envoyé par l'extension (base64) -> octets ; ValueError s'il ne s'agit pas d'un PDF."""
    try:
        data = base64.b64decode(b64, validate=False)
    except (ValueError, TypeError) as exc:
        raise ValueError(trf("PDF illisible : {0}", exc)) from exc
    if len(data) > MAX_PDF_BYTES:
        raise ValueError(tr("PDF trop volumineux (plus de 80 Mo)."))
    if not is_pdf(data):
        raise ValueError(tr("Le fichier reçu n'est pas un PDF (page de connexion de l'éditeur ?)."))
    return data


def download_pdf(url, user_agent):
    """Télécharge un PDF en accès libre (sans les cookies du navigateur) ; ValueError en cas d'échec."""
    if not re.match(r"^https?://", url or "", re.I):
        raise ValueError(tr("Adresse du PDF invalide."))
    try:
        with requests.get(url, timeout=30, stream=True, headers={"User-Agent": user_agent}) as r:
            r.raise_for_status()
            chunks, size = [], 0
            for chunk in r.iter_content(65536):
                size += len(chunk)
                if size > MAX_PDF_BYTES:
                    raise ValueError(tr("PDF trop volumineux (plus de 80 Mo)."))
                chunks.append(chunk)
    except requests.RequestException as exc:
        raise ValueError(trf("Téléchargement du PDF impossible : {0}", exc)) from exc
    data = b"".join(chunks)
    if not is_pdf(data):
        raise ValueError(tr("Le fichier reçu n'est pas un PDF (page de connexion de l'éditeur ?)."))
    return data


def normalize_capture(payload):
    """Données brutes de l'extension -> champs propres pour la bibliographie."""
    p = payload or {}

    def text(key, limit):
        return " ".join(str(p.get(key) or "").split())[:limit]

    title = text("title", 1000)
    authors = normalize_authors(p.get("authors") or [])
    year = clean_year(p.get("year") or p.get("date"))
    doi = clean_doi(p.get("doi")) or clean_doi(p.get("url") if "doi.org/" in str(p.get("url") or "") else "")
    url = text("url", 2000)
    if url and not re.match(r"^https?://", url, re.I):
        url = ""
    return {"title": title, "authors": authors, "year": year, "journal": text("journal", 500), "doi": doi,
            "url": url, "abstract": str(p.get("abstract") or "").strip()[:20000],
            "pdf_url": text("pdf_url", 2000), "import_pdf": bool(p.get("import_pdf")),
            "key": citation_key(authors, year, title)}
