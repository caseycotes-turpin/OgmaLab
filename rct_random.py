"""OgmaLab – moteur de randomisation des essais cliniques (inspiré du module de REDCap), sans interface.

Un essai est décrit par un dictionnaire de réglages :

    {"arms": [{"name": "Contrôle", "code": "A", "ratio": 1}, {"name": "Intervention", "code": "B", "ratio": 1}],
     "method": "blocks",              # "simple" (tirage indépendant) ou "blocks" (blocs permutés)
     "block_sizes": [4, 6],           # tailles de bloc (multiples de la somme des ratios)
     "random_blocks": True,           # taille tirée au hasard parmi block_sizes pour chaque bloc
     "strata": [{"name": "Site", "levels": ["Montréal", "Québec"]}],
     "n_per_stratum": 60,             # nombre minimal de rangs générés dans chaque strate
     "seed": 20261217,                # graine : la même graine redonne exactement la même liste
     "blinded": True}                 # l'équipe ne voit que les codes (A, B) jusqu'à la levée d'aveugle

La liste d'allocation est générée une fois, puis chaque participant reçoit le prochain rang libre de sa strate :
l'allocation est dissimulée (on ne peut pas prévoir le bras suivant sans consulter la liste).
"""
from i18n import tr, trf  # noqa: E402,F401
import itertools
import math

import numpy as np

NO_STRATUM = "—"
METHODS = {"simple": tr("Randomisation simple"), "blocks": tr("Blocs permutés")}


def default_settings():
    return {"arms": [{"name": tr("Contrôle"), "code": "A", "ratio": 1},
                     {"name": tr("Intervention"), "code": "B", "ratio": 1}],
            "method": "blocks", "block_sizes": [4, 6], "random_blocks": True, "strata": [],
            "n_per_stratum": 60, "seed": int(np.random.default_rng().integers(10_000, 99_999_999)), "blinded": True}


def validate(settings):
    """Contrôle les réglages ; lève ValueError avec un message destiné à l'utilisateur."""
    arms = settings.get("arms") or []
    if len(arms) < 2:
        raise ValueError(tr("Un essai doit compter au moins deux bras."))
    names = [a["name"].strip() for a in arms]
    codes = [str(a["code"]).strip() for a in arms]
    if any(not n for n in names) or len(set(names)) != len(names):
        raise ValueError(tr("Chaque bras doit avoir un nom, différent des autres."))
    if any(not c for c in codes) or len(set(codes)) != len(codes):
        raise ValueError(tr("Chaque bras doit avoir un code (ex. A, B), différent des autres."))
    for a in arms:
        if int(a["ratio"]) < 1:
            raise ValueError(tr("Le ratio d'allocation de chaque bras doit être un entier supérieur ou égal à 1."))
    if settings.get("method") not in METHODS:
        raise ValueError(tr("Méthode de randomisation inconnue."))
    total = sum(int(a["ratio"]) for a in arms)
    if settings["method"] == "blocks":
        sizes = settings.get("block_sizes") or []
        if not sizes:
            raise ValueError(tr("Indiquez au moins une taille de bloc."))
        bad = [s for s in sizes if s < total or s % total]
        if bad:
            raise ValueError(trf("Taille(s) de bloc impossible(s) : {0}. Une taille de bloc doit être un multiple de la "
                                 "somme des ratios ({1}).", ", ".join(str(b) for b in bad), total))
    for st in settings.get("strata") or []:
        if not st["name"].strip():
            raise ValueError(tr("Chaque facteur de stratification doit avoir un nom."))
        levels = [lv.strip() for lv in st["levels"]]
        if len(levels) < 2 or any(not lv for lv in levels) or len(set(levels)) != len(levels):
            raise ValueError(trf("Le facteur « {0} » doit avoir au moins deux modalités distinctes.", st["name"]))
    if int(settings.get("n_per_stratum", 0)) < 2:
        raise ValueError(tr("Générez au moins 2 rangs par strate."))


def stratum_key(settings, values):
    """Clé texte d'une strate à partir des modalités {facteur: modalité}."""
    strata = settings.get("strata") or []
    if not strata:
        return NO_STRATUM
    parts = []
    for st in strata:
        v = values.get(st["name"])
        if v not in st["levels"]:
            raise ValueError(trf("Choisissez une modalité valide pour « {0} ».", st["name"]))
        parts.append(f"{st['name']}={v}")
    return " | ".join(parts)


def stratum_keys(settings):
    strata = settings.get("strata") or []
    if not strata:
        return [NO_STRATUM]
    return [" | ".join(f"{st['name']}={v}" for st, v in zip(strata, combo))
            for combo in itertools.product(*[st["levels"] for st in strata])]


def stratum_values(key):
    if key == NO_STRATUM:
        return {}
    return dict(part.split("=", 1) for part in key.split(" | "))


def _block(arms, size, rng):
    total = sum(int(a["ratio"]) for a in arms)
    content = [a["name"] for a in arms for _ in range(int(a["ratio"]) * size // total)]
    rng.shuffle(content)
    return content


def generate(settings):
    """Liste d'allocation complète : [(strate, rang, bloc, bras)]. Reproductible à partir de la graine."""
    validate(settings)
    arms = settings["arms"]
    n = int(settings["n_per_stratum"])
    out = []
    for s_index, key in enumerate(stratum_keys(settings)):
        rng = np.random.default_rng([int(settings["seed"]), s_index])
        seq = []
        if settings["method"] == "simple":
            weights = np.array([int(a["ratio"]) for a in arms], dtype=float)
            picks = rng.choice(len(arms), size=n, p=weights / weights.sum())
            seq = [(0, arms[i]["name"]) for i in picks]
        else:
            sizes = [int(s) for s in settings["block_sizes"]]
            block = 0
            while len(seq) < n:
                block += 1
                size = int(rng.choice(sizes)) if settings.get("random_blocks") else sizes[(block - 1) % len(sizes)]
                seq += [(block, arm) for arm in _block(arms, size, rng)]
        out += [(key, i + 1, blk, arm) for i, (blk, arm) in enumerate(seq)]
    return out


def arm_by_name(settings, name):
    for a in settings["arms"]:
        if a["name"] == name:
            return a
    raise KeyError(name)


def shown_arm(settings, name, unblinded=False):
    """Ce que l'équipe voit : le code si l'essai est en aveugle (sauf levée), sinon le nom du bras."""
    arm = arm_by_name(settings, name)
    if settings.get("blinded") and not unblinded:
        return trf("Code {0}", arm["code"])
    return arm["name"]


def describe(settings):
    """Résumé lisible du plan de randomisation (affiché et consigné dans le journal)."""
    arms = settings["arms"]
    ratio = ":".join(str(int(a["ratio"])) for a in arms)
    lines = [trf("Bras : {0} (ratio {1})", ", ".join(f"{a['name']} [{a['code']}]" for a in arms), ratio),
             trf("Méthode : {0}", METHODS[settings["method"]])]
    if settings["method"] == "blocks":
        sizes = ", ".join(str(s) for s in settings["block_sizes"])
        lines.append(trf("Tailles de bloc : {0}{1}", sizes,
                         tr(" (tirées au hasard)") if settings.get("random_blocks") and len(settings["block_sizes"]) > 1 else ""))
    strata = settings.get("strata") or []
    lines.append(trf("Stratification : {0}", "; ".join(f"{s['name']} ({', '.join(s['levels'])})" for s in strata))
                 if strata else tr("Stratification : aucune"))
    lines.append(trf("Rangs générés par strate : au moins {0} ; graine : {1}", settings["n_per_stratum"], settings["seed"]))
    lines.append(tr("Aveugle : l'équipe voit seulement les codes des bras") if settings.get("blinded")
                 else tr("Ouvert : les noms des bras sont affichés"))
    return lines


def balance(settings, allocated):
    """Effectifs par strate et par bras à partir des rangs attribués [(strate, bras)] → (lignes, colonnes)."""
    arms = [a["name"] for a in settings["arms"]]
    counts = {key: dict.fromkeys(arms, 0) for key in stratum_keys(settings)}
    for key, arm in allocated:
        counts.setdefault(key, dict.fromkeys(arms, 0))[arm] += 1
    rows = []
    totals = dict.fromkeys(arms, 0)
    for key, c in counts.items():
        rows.append([key] + [c[a] for a in arms] + [sum(c.values()), max(c.values()) - min(c.values())])
        for a in arms:
            totals[a] += c[a]
    rows.append([tr("Total")] + [totals[a] for a in arms] + [sum(totals.values()),
                                                            max(totals.values()) - min(totals.values())])
    return rows, arms


def expected_share(settings):
    total = sum(int(a["ratio"]) for a in settings["arms"])
    return {a["name"]: int(a["ratio"]) / total for a in settings["arms"]}


def max_imbalance_simple(n, settings):
    """Écart attendu (≈ 2 écarts types) entre deux bras avec une randomisation simple 1:1 de n participants."""
    return 2 * math.sqrt(n) if n else 0.0
