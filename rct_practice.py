"""OgmaLab – essais fictifs du projet d'entraînement (leçons F) : essai parallèle, essai croisé, essai en grappes.

Les données sont simulées avec des graines fixes : mêmes valeurs à chaque création du projet. Les noms des variables
suivent la langue de l'interface (PRACTICE_NAMES).
"""
from i18n import tr, trf  # noqa: E402,F401
import numpy as np
import pandas as pd

import i18n
import quant_data as qd
import rct_random as rr

PRACTICE_NAMES = {"en": {"sexe": "sex", "bras": "arm", "isi_initial": "isi_baseline", "isi_6sem": "isi_wk6",
                         "isi_12sem": "isi_wk12", "adhesion": "adherence", "semaines_suivi": "weeks_followup",
                         "rechute": "relapse", "douleur_p1": "pain_p1", "douleur_p2": "pain_p2", "eleve": "pupil",
                         "ecole": "school", "bienetre": "wellbeing"}}


def _names():
    return PRACTICE_NAMES.get(i18n.lang(), {})


def _dataset(df, name, meta):
    names = _names()
    ds = qd.Dataset(df.rename(columns=names), name=name)
    for k, (lab, vals, dec, ms) in meta.items():
        ds.var(names.get(k, k)).update({"label": lab, "values": vals, "decimals": dec, "measure": ms})
    return ds


def sleep_trial():
    """Essai parallèle : application de TCC pour l'insomnie contre conseils d'hygiène du sommeil (n = 160)."""
    n_site = [60, 56, 44]
    settings = {"arms": [{"name": "1", "code": "A", "ratio": 1}, {"name": "2", "code": "B", "ratio": 1}],
                "method": "blocks", "block_sizes": [4, 6], "random_blocks": True,
                "strata": [{"name": "site", "levels": ["1", "2", "3"]}], "n_per_stratum": 60, "seed": 4242, "blinded": False}
    slots = rr.generate(settings)
    rng = np.random.default_rng(31)
    rows = []
    for s, n in enumerate(n_site, 1):
        arms = [int(arm) for key, _, _, arm in slots if key == f"site={s}"][:n]
        rows += [(s, a) for a in arms]
    n = len(rows)
    site = np.array([r[0] for r in rows])
    arm = np.array([r[1] for r in rows])
    trt = (arm == 2).astype(float)
    sexe = rng.choice([1, 2], n, p=[0.38, 0.62])
    age = rng.normal(46, 12, n).round().clip(18, 75)
    base = rng.normal(17, 3.4, n).round().clip(9, 28)
    u = rng.normal(0, 2.6, n)
    adh = np.where(trt == 1, rng.random(n) < 0.80, rng.random(n) < 0.96).astype(float)
    gain6 = 2.0 + trt * (2.6 + 1.0 * adh)
    gain12 = 3.0 + trt * (3.3 + 1.6 * adh)
    w6 = (base - gain6 + 0.25 * (base - 17) + u + rng.normal(0, 2.4, n)).round().clip(0, 28)
    w12 = (base - gain12 + 0.2 * (base - 17) + u + rng.normal(0, 2.6, n)).round().clip(0, 28)
    p6 = 1 / (1 + np.exp(-(-3.4 + 0.10 * (base - 17) + 0.5 * trt)))
    miss6 = rng.random(n) < p6
    p12 = 1 / (1 + np.exp(-(-2.5 + 0.12 * (w6 - 13) + 0.55 * trt)))
    miss12 = miss6 | (rng.random(n) < p12)
    w6[miss6] = np.nan
    w12[miss12] = np.nan
    remission = np.where(np.isnan(w12), np.nan, (w12 < 8).astype(float))
    hazard = np.log(2) / np.where(trt == 1, 48.0, 26.0)
    t_event = rng.exponential(1 / hazard)
    t_cens = np.where(rng.random(n) < 0.15, rng.uniform(8, 52, n), 52.0)
    weeks = np.minimum(t_event, t_cens)
    relapse = (t_event <= t_cens).astype(float)
    df = pd.DataFrame({"id": np.arange(1, n + 1), "site": site, "sexe": sexe, "age": age, "bras": arm,
                       "isi_initial": base, "isi_6sem": w6, "isi_12sem": w12, "remission": remission, "adhesion": adh,
                       "semaines_suivi": np.ceil(weeks).clip(1, 52), "rechute": relapse})
    no_yes = {"0": tr("Non"), "1": tr("Oui")}
    meta = {"id": (tr("Identifiant"), {}, 0, "nominal"),
            "site": (tr("Site de recrutement"), {"1": tr("Site A"), "2": tr("Site B"), "3": tr("Site C")}, 0, "nominal"),
            "sexe": (tr("Sexe"), {"1": tr("Homme"), "2": tr("Femme")}, 0, "nominal"),
            "age": (tr("Âge (années)"), {}, 0, "scale"),
            "bras": (tr("Bras de randomisation"), {"1": tr("Hygiène du sommeil (contrôle)"), "2": tr("Application TCC-I")}, 0, "nominal"),
            "isi_initial": (tr("Sévérité de l'insomnie, initiale (ISI 0-28)"), {}, 0, "scale"),
            "isi_6sem": (tr("Sévérité de l'insomnie, 6 semaines (ISI 0-28)"), {}, 0, "scale"),
            "isi_12sem": (tr("Sévérité de l'insomnie, 12 semaines (ISI 0-28)"), {}, 0, "scale"),
            "remission": (tr("Rémission à 12 semaines (ISI < 8)"), no_yes, 0, "nominal"),
            "adhesion": (tr("A suivi l'intervention allouée"), no_yes, 0, "nominal"),
            "semaines_suivi": (tr("Semaines de suivi après 12 semaines"), {}, 0, "scale"),
            "rechute": (tr("Rechute de l'insomnie pendant le suivi"), no_yes, 0, "nominal")}
    return _dataset(df, tr("Essai SOMMEIL – application TCC-I (entraînement, fictif)"), meta)


def crossover_trial():
    """Essai croisé 2×2 : nouvel antalgique (A) contre placebo (B), douleur 0-10 (n = 24)."""
    rng = np.random.default_rng(57)
    n = 24
    seq = np.repeat([1, 2], n // 2)
    subj = rng.normal(6.2, 1.4, n)
    a_first = seq == 1
    p1 = subj + np.where(a_first, -1.5, 0.0) + rng.normal(0, 0.9, n)
    p2 = subj - 0.3 + np.where(a_first, 0.0, -1.5) + rng.normal(0, 0.9, n)
    df = pd.DataFrame({"id": np.arange(1, n + 1), "sequence": seq, "douleur_p1": p1.round(1).clip(0, 10),
                       "douleur_p2": p2.round(1).clip(0, 10)})
    meta = {"id": (tr("Identifiant"), {}, 0, "nominal"),
            "sequence": (tr("Séquence de traitement"), {"1": "AB", "2": "BA"}, 0, "nominal"),
            "douleur_p1": (tr("Douleur, période 1 (0-10)"), {}, 1, "scale"),
            "douleur_p2": (tr("Douleur, période 2 (0-10)"), {}, 1, "scale")}
    return _dataset(df, tr("Essai croisé – douleur (entraînement, fictif)"), meta)


def cluster_trial():
    """Essai en grappes : programme de bien-être dans 16 écoles (8 par bras)."""
    rng = np.random.default_rng(73)
    rows = []
    pupil = 0
    for school in range(1, 17):
        arm = 1 if school <= 8 else 2
        effect_school = rng.normal(0, 4.2)
        for _ in range(int(rng.integers(18, 31))):
            pupil += 1
            y = 60 + (5.0 if arm == 2 else 0.0) + effect_school + rng.normal(0, 13)
            rows.append((pupil, school, arm, round(float(np.clip(y, 0, 100)), 1)))
    df = pd.DataFrame(rows, columns=["eleve", "ecole", "bras", "bienetre"])
    meta = {"eleve": (tr("Identifiant de l'élève"), {}, 0, "nominal"),
            "ecole": (tr("École (grappe)"), {}, 0, "nominal"),
            "bras": (tr("Bras de l'école"), {"1": tr("Contrôle"), "2": tr("Programme bien-être")}, 0, "nominal"),
            "bienetre": (tr("Score de bien-être (0-100)"), {}, 1, "scale")}
    return _dataset(df, tr("Essai en grappes – écoles (entraînement, fictif)"), meta)


def add_to_project(db):
    for make in (sleep_trial, crossover_trial, cluster_trial):
        ds = make()
        db.add_quant_dataset(ds.name, *ds.to_json())
