"""OgmaLab – accord inter-codeurs : unités de codage et mesures d'accord (module sans Qt ni SQL).

Une décision = une unité (paragraphe, phrase ou tranche de temps) et un thème : la personne a-t-elle appliqué ce
thème ici (1) ou non (0) ? None : la personne n'a pas codé ce document. Les kappas viennent de statsmodels ;
l'alpha de Krippendorff (nominal, données manquantes admises) est calculé ici.
"""
import re
import subprocess
import sys
from collections import Counter
from itertools import combinations

import numpy as np

from db_manager import utf16_len
from i18n import decimal_sep, tr, trf

UNIT_PARAGRAPH, UNIT_SENTENCE = "paragraph", "sentence"
SENTENCE = re.compile(r"[^.!?…\n]*(?:[.!?…]+[\"»”’)\]]*|(?=\n)|$)")


# ---------------------------------------------------------------------- mesures
def percent_agreement(columns):
    """Part des paires de décisions identiques, sur les unités codées par au moins deux personnes ; None sans paire."""
    same = total = 0
    for values in columns:
        for a, b in combinations([v for v in values if v is not None], 2):
            total += 1
            same += a == b
    return same / total if total else None


def _complete(columns):
    return [c for c in columns if None not in c]


def cohen_kappa(columns):
    """Kappa de Cohen (deux personnes) ; None si toutes les décisions sont identiques et constantes."""
    from statsmodels.stats.inter_rater import cohens_kappa
    rows = _complete(columns)
    if not rows or len({v for r in rows for v in r}) < 2:
        return None
    table = np.zeros((2, 2))
    for a, b in rows:
        table[int(a), int(b)] += 1
    return float(cohens_kappa(table, return_results=False))


def fleiss_kappa(columns):
    """Kappa de Fleiss (trois personnes ou plus), sur les unités codées par toutes."""
    from statsmodels.stats.inter_rater import fleiss_kappa as fk
    rows = _complete(columns)
    if not rows or len({v for r in rows for v in r}) < 2:
        return None
    return float(fk(np.array([[r.count(0), r.count(1)] for r in rows], dtype=float)))


def krippendorff_alpha(columns):
    """Alpha de Krippendorff pour des catégories nominales : 1 − désaccord observé / désaccord attendu.

    `columns` : une liste de valeurs par unité (None = pas de réponse). Chaque unité de m réponses ajoute à la
    matrice de coïncidences ses paires ordonnées, pondérées par 1 / (m − 1) ; une unité d'une seule réponse ne
    compte pas. None quand une seule catégorie est utilisée (le désaccord attendu est nul)."""
    totals, disagree, n = Counter(), 0.0, 0
    for values in columns:
        counts = Counter(v for v in values if v is not None)
        m = sum(counts.values())
        if m < 2:
            continue
        n += m
        totals.update(counts)
        disagree += (m * m - sum(c * c for c in counts.values())) / (m - 1)
    expected = n * n - sum(c * c for c in totals.values())
    if expected == 0:
        return None
    return 1.0 - (n - 1) * disagree / expected


# ---------------------------------------------------------------------- unités
def text_units(content, kind=UNIT_PARAGRAPH):
    """[(début, fin, texte)] des paragraphes ou des phrases non vides, en positions QTextCursor (UTF-16)."""
    out, base = [], 0
    for line in (content or "").split("\n"):
        pieces = [(0, line)] if kind == UNIT_PARAGRAPH else [(m.start(), m.group()) for m in SENTENCE.finditer(line)]
        for offset, piece in pieces:
            text = piece.strip()
            if not any(ch.isalnum() for ch in text):
                continue
            start = base + utf16_len(line[:offset + len(piece) - len(piece.lstrip())])
            out.append((start, start + utf16_len(text), text))
        base += utf16_len(line) + 1
    return out


def time_units(duration_ms, step_ms):
    """[(début, fin)] de tranches égales ; la dernière peut être plus courte."""
    return [(a, min(a + step_ms, duration_ms)) for a in range(0, max(int(duration_ms), 1), int(step_ms))]


def units_of_excerpt(units, start, end):
    """Indices des unités de texte touchées par un extrait [début, fin[."""
    return [i for i, u in enumerate(units) if u[0] < end and u[1] > start]


def units_of_interval(units, step_ms, start, end):
    """Tranches dont le milieu est dans l'intervalle ; à défaut (instant, intervalle bref), celle du début.
    Déborder de quelques millisecondes sur la tranche voisine ne compte donc pas comme un désaccord."""
    if not units:
        return []
    hits = []
    if end is not None:
        last = min(int(end // step_ms), len(units) - 1)
        hits = [i for i in range(int(start // step_ms), last + 1)
                if start <= (units[i][0] + units[i][1]) / 2 < end]
    return hits or [min(int(start // step_ms), len(units) - 1)]


def media_duration_ms(path):
    """Durée du média lue par ffmpeg, ou None (fichier absent, durée inconnue)."""
    import os
    from video_sync import ffmpeg_exe
    if not path or not os.path.exists(path):
        return None
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        proc = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, timeout=30,
                              creationflags=flags)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr.decode("utf-8", "replace"))
    if not m:
        return None
    return int((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) * 1000) or None


# ---------------------------------------------------------------------- comparaison
def compare(documents, participation, coders, text_unit=UNIT_PARAGRAPH, step_ms=1000, group_roots=False):
    """Compare les codages, thème par thème.

    documents : [{"id", "name", "kind", "content", "duration_ms", "codes": [{"coder_id", "name", "start", "end"}]}]
    participation : {(coder_id, doc_id)} : qui a codé quoi. Une personne présente dans un document et qui n'y a rien
    codé a répondu « non » partout ; une personne absente n'a pas de réponse.
    coders : [(id, nom)]. Retourne un dict (enregistrable en JSON) : rows, overall, disagreements, notes…"""
    ids = [c[0] for c in coders]
    notes, units, applied, n_text, n_media = [], [], {}, 0, 0
    for d in documents:
        present = [c for c in ids if (c, d["id"]) in participation]
        if len(present) < 2:
            continue
        is_text = d["kind"] == "text"
        codes = [c for c in d["codes"] if c["coder_id"] in present]
        if is_text:
            local = text_units(d["content"], text_unit)
            lost = sum(1 for c in codes if c["start"] is None)
            if lost:
                notes.append(trf("{0} : {1} extrait(s) sans position dans le texte n'ont pas été comparés.", d["name"], lost))
            n_text += len(local)
        else:
            duration = d.get("duration_ms")
            if not duration:
                duration = max([c["end"] or c["start"] + 1 for c in codes] or [0])
                notes.append(trf("{0} : durée du média inconnue ; la comparaison s'arrête à la dernière annotation.",
                                 d["name"]))
            local = time_units(duration, step_ms) if duration else []
            n_media += len(local)
        base = len(units)
        units += [{"doc_id": d["id"], "doc": d["name"], "kind": d["kind"], "start": u[0], "end": u[1],
                   "text": u[2] if is_text else "", "present": present} for u in local]
        for c in codes:
            if c["start"] is None:
                continue
            hits = units_of_excerpt(local, c["start"], c["end"]) if is_text else \
                units_of_interval(local, step_ms, c["start"], c["end"])
            name = c["name"].split("/")[0] if group_roots else c["name"]
            applied.setdefault(name, {}).setdefault(c["coder_id"], set()).update(base + i for i in hits)
    present = [set(u["present"]) for u in units]
    active = [c for c in ids if any(c in p for p in present)]

    def measures(columns):
        two = len(active) == 2
        return {"percent": percent_agreement(columns), "alpha": krippendorff_alpha(columns),
                "kappa": (cohen_kappa(columns) if two else fleiss_kappa(columns)) if len(active) >= 2 else None}

    rows, everything, differing = [], [], set()
    for name in sorted(applied, key=str.casefold):
        by = applied[name]
        columns = [[(1 if i in by.get(c, ()) else 0) if c in p else None for c in active] for i, p in enumerate(present)]
        differing.update(i for i, col in enumerate(columns) if len({v for v in col if v is not None}) > 1)
        everything += columns
        rows.append({"theme": name, "counts": [len(by.get(c, ())) for c in active], **measures(columns)})
    disagreements = []
    for i in sorted(differing):
        u = units[i]
        on = {c: sorted((n for n in applied if i in applied[n].get(c, ())), key=str.casefold) for c in u["present"]}
        themes = sorted({n for v in on.values() for n in v if not all(n in x for x in on.values())}, key=str.casefold)
        disagreements.append({"doc_id": u["doc_id"], "doc": u["doc"], "kind": u["kind"], "start": u["start"],
                              "end": u["end"], "text": u["text"], "themes": themes,
                              "codes": [on.get(c) for c in active]})
    return {"coders": [n for i, n in coders if i in active], "kappa_name": "cohen" if len(active) == 2 else "fleiss",
            "text_unit": text_unit, "step_ms": step_ms, "group_roots": group_roots, "n_text_units": n_text,
            "n_media_units": n_media, "n_units": len(units), "n_docs": len({u["doc_id"] for u in units}),
            "rows": rows, "overall": measures(everything) if rows else None, "disagreements": disagreements,
            "notes": notes}


# ---------------------------------------------------------------------- présentation
def fmt(value, percent=False):
    if value is None:
        return "—"
    text = f"{value * 100:.1f} %" if percent else f"{value:.2f}".replace("-", "−")
    return text.replace(".", decimal_sep())


def kappa_label(result):
    return tr("Kappa de Cohen") if result["kappa_name"] == "cohen" else tr("Kappa de Fleiss")


def unit_sentence(result):
    """Phrase qui précise l'unité, à garder avec tout résultat : le score en dépend."""
    parts = []
    if result["n_text_units"]:
        parts.append(trf("{0} phrases", result["n_text_units"]) if result["text_unit"] == UNIT_SENTENCE
                     else trf("{0} paragraphes", result["n_text_units"]))
    if result["n_media_units"]:
        parts.append(trf("{0} tranches de {1} s", result["n_media_units"], f"{result['step_ms'] / 1000:g}"))
    return trf("Unités comparées : {0}, dans {1} document(s).", ", ".join(parts) or "0", result["n_docs"])


def table(result):
    """(colonnes, lignes de texte) : tableau des mesures, partagé par la fenêtre, le CSV et les rapports."""
    cols = [tr("Thème")] + [trf("Unités codées par {0}", c) for c in result["coders"]] + [
        tr("Accord (%)"), kappa_label(result), tr("Alpha de Krippendorff")]
    rows = [[r["theme"], *map(str, r["counts"]), fmt(r["percent"], True), fmt(r["kappa"]), fmt(r["alpha"])]
            for r in result["rows"]]
    if result["overall"]:
        o = result["overall"]
        rows.append([tr("Ensemble des décisions"), *[""] * len(result["coders"]), fmt(o["percent"], True),
                     fmt(o["kappa"]), fmt(o["alpha"])])
    return cols, rows


def reading_notes(result):
    notes = [unit_sentence(result)]
    if any(r["kappa"] is None or r["alpha"] is None for r in result["rows"]):
        notes.append(tr("« — » : la mesure ne peut pas être calculée, car le thème est appliqué partout ou nulle part "
                        "dans les unités comparées."))
    if result["kappa_name"] == "fleiss":
        notes.append(tr("Le kappa de Fleiss ne porte que sur les documents codés par toutes les personnes ; l'alpha de "
                        "Krippendorff utilise aussi les autres."))
    return notes + result["notes"]
