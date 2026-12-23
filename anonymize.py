"""OgmaLab – anonymisation des textes, hors ligne (module sans Qt ni SQL).

Repérage : modèles spaCy français et anglais (personnes, lieux, organisations), étiquettes de locuteurs des
transcriptions, et règles pour les dates, courriels et téléphones. Le repérage oublie des noms : il prépare la
relecture, il ne la remplace pas. Remplacement : chaque terme accepté est cherché partout, et les positions des
codages suivent le texte. Clé : table terme → pseudonyme, chiffrée par mot de passe dans un fichier séparé.
"""
import base64
import bisect
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter

from db_manager import utf16_len
from i18n import tr, trf

PERSON, PLACE, ORG, DATE, EMAIL, PHONE, OTHER = "person", "place", "org", "date", "email", "phone", "other"
KINDS = {PERSON: tr("Personne"), PLACE: tr("Lieu"), ORG: tr("Organisation"), DATE: tr("Date"), EMAIL: tr("Courriel"),
         PHONE: tr("Téléphone"), OTHER: tr("Autre")}
MODELS = {"fr": "fr_core_news_md", "en": "en_core_web_md"}
LABELS = {"PER": PERSON, "PERSON": PERSON, "LOC": PLACE, "GPE": PLACE, "FAC": PLACE, "ORG": ORG}

_MONTHS = (r"(?:janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre|"
           r"january|february|march|april|may|june|july|august|september|october|november|december|"
           r"janv\.?|févr\.?|avr\.?|juil\.?|sept\.?|oct\.?|nov\.?|déc\.?|jan\.?|feb\.?|mar\.?|apr\.?|jun\.?|jul\.?|aug\.?|"
           r"sep\.?|dec\.?)")
RULES = (
    (EMAIL, re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    (DATE, re.compile(r"(?<![\d/.-])(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2}))(?![\d/-])")),
    (DATE, re.compile(rf"(?<!\w)(?:\d{{1,2}}(?:er|st|nd|rd|th)?\s+(?:of\s+)?{_MONTHS}(?!\w)(?:,?\s+\d{{4}})?|"
                      rf"{_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?(?!\w)(?:,?\s+\d{{4}})?|{_MONTHS}\s+\d{{4}})(?!\w)", re.I)),
    (PHONE, re.compile(r"(?<![\w+])(?:\+\d{1,3}[ .-]?)?(?:\(\d{1,4}\)[ .-]?)?\d{2,4}(?:[ .-]?\d{2,4}){2,5}(?!\w)")),
)
STAMP = re.compile(r"^\s*\[(?:\d+:)?\d+:\d{2}\]\s*")
SPEAKER = re.compile(r"^([^\W\d_][\w’'\- ]{0,30}?)\s?:(?=\s|$)")
ROLE = re.compile(r"^(?:interview(?:er|eur|euse|ee|é|ée)|enquêt(?:eur|rice)|cherch(?:eur|euse)|research(?:er)?|"
                  r"participant(?:e|·e)?|répondant(?:e|·e)?|respondent|animat(?:eur|rice)|modérat(?:eur|rice)|moderator|"
                  r"facilitator|speaker|locut(?:eur|rice)|question|réponse|answer|note|q|r|a|p|i)\s*\d*$", re.I)
FR_WORDS = set("le la les des une est et je tu il elle nous vous dans pour pas que qui avec sur mais mon ma c'est j'ai".split())
EN_WORDS = set("the and is are was i you he she we they in for not that who with on but my it's have of to".split())


def guess_language(text, default="fr"):
    words = Counter(re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", text.lower()))
    fr, en = sum(words[w] for w in FR_WORDS), sum(words[w] for w in EN_WORDS)
    return default if fr == en else "fr" if fr > en else "en"


_loaded = {}


def load_model(lang):
    """Modèle spaCy de la langue ; RuntimeError explicite s'il n'est pas installé."""
    if lang not in _loaded:
        import importlib
        try:
            _loaded[lang] = importlib.import_module(MODELS[lang]).load(exclude=["morphologizer", "tagger", "parser",
                                                                                 "attribute_ruler", "lemmatizer"])
        except ImportError as exc:
            raise RuntimeError(trf("Le modèle de repérage des noms « {0} » n'est pas installé.", MODELS[lang])) from exc
    return _loaded[lang]


def speakers(text):
    """Noms utilisés comme étiquettes de locuteurs (« Paul : … ») au moins deux fois, hors rôles génériques."""
    names = Counter()
    for line in text.split("\n"):
        m = SPEAKER.match(STAMP.sub("", line))
        if m and not ROLE.match(m.group(1)):
            names[m.group(1)] += 1
    return [n for n, c in names.items() if c > 1]


def detect(texts, default_lang="fr", progress=None, cancelled=None):
    """texts : liste de textes. Retourne [(type, terme)] distincts, dans l'ordre d'apparition."""
    found, order = Counter(), {}

    def add(kind, term):
        term = " ".join(term.strip(" \t\n,;:.!?«»“”\"()[]").split())
        if len(term) < 2 and kind != PERSON or not term or ROLE.match(term) and kind in (PERSON, PLACE, ORG):
            return
        key = (kind, term)
        order.setdefault(key, len(order))
        found[key] += 1

    for i, text in enumerate(texts):
        if cancelled is not None and cancelled():
            break
        names = speakers(text)
        for name in names:
            add(PERSON, name)
        lines = [STAMP.sub("", line) for line in text.split("\n")]
        lines = [line for line in lines if line.strip()]
        for line in lines:
            taken = []
            for kind, rx in RULES:
                for m in rx.finditer(line):
                    if kind == PHONE and not 7 <= sum(ch.isdigit() for ch in m.group()) <= 15:
                        continue
                    if any(a < m.end() and b > m.start() for a, b in taken):
                        continue
                    taken.append(m.span())
                    add(kind, m.group())
        nlp = load_model(guess_language(text, default_lang))
        for doc in nlp.pipe(lines, batch_size=64):
            for ent in doc.ents:
                kind = LABELS.get(ent.label_)
                if kind and any(ch.isupper() for ch in ent.text) and ent.text.strip() not in names:
                    add(kind, ent.text.split(":")[0])        # « Paul : Sport » : étiquette et début de phrase
        if progress is not None:
            progress(i + 1, len(texts))
    best = {}                                     # un même terme n'a qu'un type : le plus fréquent
    for (kind, term), n in found.items():
        if n > best.get(term, (0, ""))[0]:
            best[term] = (n, kind)
    return [(kind, term) for kind, term in sorted(found, key=order.get) if best[term][1] == kind]


# ---------------------------------------------------------------------- pseudonymes
def _fold(text):
    return " ".join(unicodedata.normalize("NFC", text).replace("’", "'").casefold().split())


def propose_pseudonyms(terms, taken=()):
    """{terme: pseudonyme}. « Paul » et « Paul Tremblay » reçoivent le même, sauf si « Paul » peut désigner
    plusieurs personnes du projet ; les variantes de casse aussi."""
    out, numbers, by_fold = {}, Counter(), {}
    used = {_fold(t) for t in taken}

    def new(kind):
        while True:
            numbers[kind] += 1
            name = f"[{KINDS[kind]} {numbers[kind]}]"
            if _fold(name) not in used:
                return name

    fulls = [t for k, t in terms if k == PERSON and len(t.split()) > 1]
    for kind, term in terms:
        key = _fold(term)
        if kind == PERSON and len(term.split()) == 1:
            owners = {_fold(f): f for f in fulls if key in _fold(f).split()}
            if len(owners) == 1:
                key = next(iter(owners))
        if (kind, key) not in by_fold:
            by_fold[(kind, key)] = new(kind)
        out[term] = by_fold[(kind, key)]
    return out


# ---------------------------------------------------------------------- recherche et remplacement
def _term_pattern(term):
    def words(form):
        parts = []
        for w in form.split():
            parts.append("".join("['’]" if ch in "'’" else re.escape(ch) for ch in w))
        return r"\s+".join(parts)
    forms = dict.fromkeys(unicodedata.normalize(f, term) for f in ("NFC", "NFD"))
    before = r"(?<!\d)" if term[:1].isdigit() else r"(?<![^\W\d_])" if term[:1].isalpha() else ""
    after = r"(?!\d)" if term[-1:].isdigit() else r"(?![^\W\d_])(?![\u0300-\u036f])" if term[-1:].isalpha() else ""
    return before + "(?:" + "|".join(words(f) for f in forms) + ")" + after


class Term:
    __slots__ = ("text", "kind", "replacement", "accepted", "exact")

    def __init__(self, text, kind=OTHER, replacement="", accepted=True, exact=False):
        self.text, self.kind, self.replacement = text, kind, replacement
        self.accepted, self.exact = accepted, exact


def is_common_word(term, texts):
    """Le terme existe aussi en minuscules dans les textes (« Pierre » et « pierre ») : respecter la casse."""
    low = term.lower()
    if low == term:
        return False
    rx = re.compile(_term_pattern(low))
    return any(rx.search(t) for t in texts)


class Replacer:
    """Cherche les termes acceptés et les remplace. `skips` : {(champ, position)} des occurrences à garder."""

    def __init__(self, terms, skips=()):
        self.terms = sorted((t for t in terms if t.accepted and t.text.strip()), key=lambda t: -len(t.text))
        self.skips = set(skips)
        self._rx = re.compile("|".join(f"({_term_pattern(t.text)})" if t.exact else f"((?i:{_term_pattern(t.text)}))"
                                       for t in self.terms)) if self.terms else None

    def find(self, text):
        """[(début, fin, terme)] en indices Python, sans chevauchement ; le terme le plus long l'emporte."""
        if self._rx is None or not text:
            return []
        return [(m.start(), m.end(), self.terms[m.lastindex - 1]) for m in self._rx.finditer(text) if m.end() > m.start()]

    def apply(self, field, text):
        """Retourne (nouveau texte, PositionMap)."""
        hits = [h for h in self.find(text) if (field, h[0]) not in self.skips]
        out, at, edits = [], 0, []
        for a, b, term in hits:
            out += [text[at:a], term.replacement]
            edits.append((a, b, term.replacement))
            at = b
        out.append((text or "")[at:])
        return "".join(out), PositionMap(text or "", edits)


class PositionMap:
    """Positions QTextCursor (UTF-16) de l'ancien texte → nouveau texte. Une borne au milieu d'un nom remplacé est
    repoussée au bord : le codage couvre tout le pseudonyme."""

    def __init__(self, text, edits):
        self.spans, shift = [], 0                 # (début, fin, nouveau début, nouvelle fin)
        at = pos = 0
        for a, b, new in edits:
            pos += utf16_len(text[at:a])
            size = utf16_len(text[a:b])
            start = pos + shift
            self.spans.append((pos, pos + size, start, start + utf16_len(new)))
            shift += utf16_len(new) - size
            pos += size
            at = b
        self._starts = [s[0] for s in self.spans]

    def _map(self, p, end):
        i = bisect.bisect_right(self._starts, p) - 1
        if i < 0:
            return p
        a, b, na, nb = self.spans[i]
        if p >= b:
            return nb + p - b
        if p == a:
            return na
        return nb if end else na

    def start(self, p):
        return self._map(p, False)

    def end(self, p):
        return self._map(p, True)


# ---------------------------------------------------------------------- clé protégée par mot de passe
KEY_FORMAT = "ogmalab-key"
MIN_PASSWORD = 8


class WrongPassword(Exception):
    pass


def _derive(password, salt, n, r, p):
    raw = hashlib.scrypt(unicodedata.normalize("NFC", password).encode("utf-8"), salt=salt, n=n, r=r, p=p,
                         maxmem=256 * n * r, dklen=32)
    return base64.urlsafe_b64encode(raw)


def save_key(path, password, terms, project, created):
    """Enregistre la table des remplacements, chiffrée (scrypt + Fernet : AES-128 et contrôle d'intégrité)."""
    from cryptography.fernet import Fernet
    if len(password) < MIN_PASSWORD:
        raise ValueError(trf("Le mot de passe doit avoir au moins {0} caractères.", MIN_PASSWORD))
    salt, params = os.urandom(16), {"n": 2 ** 15, "r": 8, "p": 1}
    data = {"project": project, "created": created,
            "terms": [{"text": t.text, "kind": t.kind, "replacement": t.replacement} for t in terms if t.accepted]}
    token = Fernet(_derive(password, salt, **params)).encrypt(json.dumps(data, ensure_ascii=False).encode("utf-8"))
    partial = path + ".partiel"
    with open(partial, "w", encoding="utf-8") as fh:
        json.dump({"format": KEY_FORMAT, "version": 1, "salt": base64.b64encode(salt).decode(), **params,
                   "data": token.decode()}, fh)
    os.replace(partial, path)


def open_key(path, password):
    """Contenu de la clé ; WrongPassword si le mot de passe est faux ou le fichier modifié."""
    from cryptography.fernet import Fernet, InvalidToken
    try:
        with open(path, encoding="utf-8") as fh:
            box = json.load(fh)
        if box["format"] != KEY_FORMAT or box["version"] != 1:
            raise KeyError("format")
        n, r, p = int(box["n"]), int(box["r"]), int(box["p"])
        if not (2 <= n <= 2 ** 20 and 1 <= r <= 32 and 1 <= p <= 16):
            raise ValueError("scrypt")
        key = _derive(password, base64.b64decode(box["salt"]), n, r, p)
        token = box["data"].encode()
    except (KeyError, TypeError, ValueError, AttributeError, UnicodeDecodeError) as exc:
        raise ValueError(tr("Ce fichier n'est pas une clé d'anonymisation OgmaLab.")) from exc
    try:
        return json.loads(Fernet(key).decrypt(token))
    except InvalidToken as exc:
        raise WrongPassword(tr("Mot de passe incorrect, ou fichier abîmé.")) from exc
