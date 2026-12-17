"""OgmaLab – analyses des essais cliniques randomisés (menu Analyse › Essais cliniques).

Même contrat que quant_stats : chaque procédure reçoit (ds, df) et renvoie un Result ; les phrases d'interprétation
sont produites à partir des valeurs calculées. Calcul de taille d'échantillon et diagramme CONSORT compris.
"""
from i18n import tr, trf  # noqa: E402,F401
import math
import warnings

import numpy as np
import pandas as pd
from scipy import stats

import i18n

from quant_data import vkey
from quant_stats import (AnalysisError, PALETTE, Result, ap, fig_png, fint, fmt, fp, need_numeric, new_fig, num, pct,
                         q, resolve_value, sig, size_d, sorted_values)

POPULATIONS = {"itt": tr("Intention de traiter (tous les participants randomisés)"),
               "pp": tr("Per protocole (participants ayant suivi le protocole)")}
MISSING = {"cc": tr("Cas complets"), "mi": tr("Imputation multiple (20 jeux)")}
N_IMPUTATIONS = 20


# ====================================================================== outils communs
def _safe(names):
    """Noms de variables → noms sûrs pour les formules (v0, v1…)."""
    return {n: f"v{i}" for i, n in enumerate(names)}


def _arm_values(ds, df, arm, minimum=2):
    if not arm:
        raise AnalysisError(tr("Sélectionnez la variable du bras de randomisation."))
    vals = sorted_values(df[arm])
    if len(vals) < minimum:
        raise AnalysisError(trf("La variable « {0} » doit compter au moins {1} bras (valeurs différentes).", arm, minimum))
    return vals


def _resolve_arm(ds, arm, text, values):
    if not str(text or "").strip():
        return values[0]
    v = resolve_value(ds, arm, text)
    if vkey(v) not in [vkey(x) for x in values]:
        raise AnalysisError(trf("« {0} » ne correspond à aucun bras de « {1} ».", text, arm))
    return [x for x in values if vkey(x) == vkey(v)][0]


def _population(ds, df, population, pp_var):
    if population == "pp":
        if not pp_var:
            raise AnalysisError(tr("Analyse per protocole : indiquez la variable d'adhésion au protocole (1 = protocole suivi)."))
        keep = num(df, pp_var) == 1
        return df[keep.fillna(False)], trf("Per protocole ({0} = 1) : {1} participant(s) sur {2}", ds.label(pp_var),
                                            int(keep.sum()), len(df))
    return df, trf("Intention de traiter : {0} participant(s) randomisé(s)", len(df))


def _is_categorical(ds, v):
    meta = ds.var(v)
    return meta["type"] != "numeric" or meta["measure"] == "nominal"


def _wilson(x, n, z):
    if n == 0:
        return np.nan, np.nan
    p = x / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half, centre + half


def _newcombe(x1, n1, x2, n2, z):
    """IC de Newcombe (méthode 10) de p1 − p2."""
    p1, p2 = x1 / n1, x2 / n2
    l1, u1 = _wilson(x1, n1, z)
    l2, u2 = _wilson(x2, n2, z)
    d = p1 - p2
    return d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def _rubin(estimates, variances):
    """Règles de Rubin : (estimation, erreur type, ddl, fraction d'information manquante)."""
    q_ = np.asarray(estimates, float)
    u = np.asarray(variances, float)
    m = len(q_)
    qbar, ubar, b = q_.mean(), u.mean(), q_.var(ddof=1)
    t = ubar + (1 + 1 / m) * b
    if b <= 0:
        return qbar, math.sqrt(t), np.inf, 0.0
    r = (1 + 1 / m) * b / ubar
    dfr = (m - 1) * (1 + 1 / r) ** 2
    return qbar, math.sqrt(t), dfr, (r + 2 / (dfr + 3)) / (r + 1)


def _impute(frame, m=N_IMPUTATIONS, seed=2026):
    """Jeux imputés (équations chaînées, appariement prédictif sur la moyenne) d'un tableau entièrement numérique."""
    from statsmodels.imputation.mice import MICEData
    imp = MICEData(frame.reset_index(drop=True).copy(), rng=np.random.default_rng(seed))
    out = []
    for _ in range(m):
        imp.update_all(5)
        out.append(imp.data.copy())
    return out


def _numeric_frame(ds, df, arm, arm_values, cols):
    """Tableau numérique pour l'imputation : indicatrices des bras + variables (catégorielles → indicatrices)."""
    out = pd.DataFrame(index=df.index)
    for i, v in enumerate(arm_values[1:], 1):
        out[f"arm{i}"] = (df[arm].map(vkey) == vkey(v)).astype(float)
    for c in cols:
        if _is_categorical(ds, c):
            levels = sorted_values(df[c])
            for j, lv in enumerate(levels[1:], 1):
                ind = (df[c].map(vkey) == vkey(lv)).astype(float)
                ind[df[c].isna()] = np.nan
                out[f"{c}__{j}"] = ind
        else:
            out[c] = num(df, c)
    return out


def _lab(ds, arm, v):
    return ds.value_label(arm, v)


def _pair(a, b):
    """Deux bornes d'intervalle, séparées selon l'usage de la langue (« a ; b » en français, « a, b » en anglais)."""
    return f"{a}, {b}" if i18n.lang() == "en" else f"{a} ; {b}"


def _semi():
    """Séparateur d'énumération : « ; » précédé d'une espace en français seulement."""
    return "; " if i18n.lang() == "en" else " ; "


def _pc():
    """Signe de pourcentage : espace insécable en français, accolé en anglais."""
    return "%" if i18n.lang() == "en" else " %"


def _fmt_ci(lo, hi, d=2):
    return f"[{_pair(fmt(lo, d), fmt(hi, d))}]"


# ====================================================================== taille d'échantillon
def sample_size(outcome="mean", design="superiority", delta=5.0, sd=10.0, p1=0.30, p2=0.45, margin=5.0, alpha=0.05,
                power=0.80, ratio=1.0, dropout=0.10, cluster_size=1, icc=0.0):
    """Nombre de participants par bras (bras 1 = contrôle, bras 2 = intervention, n2 = ratio × n1)."""
    from statsmodels.stats.power import TTestIndPower
    if not (0 < alpha < 0.5) or not (0.5 <= power < 1):
        raise AnalysisError(tr("Choisissez α entre 0 et 0,5 et une puissance entre 0,5 et 0,99."))
    if ratio <= 0 or not (0 <= dropout < 0.9):
        raise AnalysisError(tr("Le ratio doit être positif et le taux d'abandon compris entre 0 et 90 %."))
    k = ratio
    ni = design == "noninferiority"
    z_a = stats.norm.ppf(1 - alpha) if ni else stats.norm.ppf(1 - alpha / 2)
    z_b = stats.norm.ppf(power)
    r = Result(tr("Essais cliniques – Taille d'échantillon"))
    params = []
    if outcome == "mean":
        if sd <= 0:
            raise AnalysisError(tr("L'écart type doit être positif."))
        eff = (delta + margin) / sd if ni else delta / sd
        if eff <= 0:
            raise AnalysisError(tr("La différence attendue (plus la marge en non-infériorité) doit être positive."))
        n1 = TTestIndPower().solve_power(effect_size=eff, alpha=alpha, power=power, ratio=k,
                                         alternative="larger" if ni else "two-sided")
        params += [[tr("Critère"), tr("Moyenne (variable continue)")], [tr("Différence attendue"), fmt(delta, 2)],
                   [tr("Écart type"), fmt(sd, 2)], [tr("Taille d'effet (d)"), fmt(delta / sd, 3)]]

        def power_at(n):
            return TTestIndPower().power(effect_size=eff, nobs1=n, alpha=alpha, ratio=k,
                                         alternative="larger" if ni else "two-sided")
    else:
        if not (0 < p1 < 1 and 0 < p2 < 1):
            raise AnalysisError(tr("Les proportions doivent être comprises entre 0 et 1 (exclus)."))
        d = p2 - p1
        if ni:
            num_ = (z_a + z_b) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2) / k)
            den = (d + margin) ** 2
            if d + margin <= 0:
                raise AnalysisError(tr("La différence attendue plus la marge doit être positive."))
            n1 = num_ / den
        else:
            if d == 0:
                raise AnalysisError(tr("Les deux proportions attendues doivent différer."))
            pbar = (p1 + k * p2) / (1 + k)
            n1 = (z_a * math.sqrt(pbar * (1 - pbar) * (1 + 1 / k)) + z_b * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / k)) ** 2 / d ** 2
        params += [[tr("Critère"), tr("Proportion (événement oui/non)")], [tr("Proportion attendue, contrôle"), pct(100 * p1) + _pc()],
                   [tr("Proportion attendue, intervention"), pct(100 * p2) + _pc()]]

        def power_at(n):
            se = math.sqrt(p1 * (1 - p1) / n + p2 * (1 - p2) / (k * n))
            shift = (abs(d) + margin) if ni else abs(d)
            return stats.norm.cdf(shift / se - z_a)
    params += [[tr("Plan"), tr("Non-infériorité (test unilatéral)") if ni else tr("Supériorité (test bilatéral)")]]
    if ni:
        params.append([tr("Marge de non-infériorité"), fmt(margin, 3)])
    params += [["α", fmt(alpha, 3)], [tr("Puissance (1 − β)"), pct(100 * power) + _pc()],
               [tr("Ratio d'allocation (intervention : contrôle)"), f"{fmt(k, 2)} : 1"]]
    n1c = math.ceil(n1)
    n2c = math.ceil(k * n1)
    de = 1 + (max(cluster_size, 1) - 1) * icc
    rows = [[tr("Calcul de base (participants analysés)"), fint(n1c), fint(n2c), fint(n1c + n2c)]]
    n1d, n2d = n1c, n2c
    if cluster_size > 1 and icc > 0:
        n1d, n2d = math.ceil(n1c * de), math.ceil(n2c * de)
        rows.append([trf("× effet de plan {0} (grappes de {1}, CCI = {2})", fmt(de, 2), fint(cluster_size), fmt(icc, 3)),
                     fint(n1d), fint(n2d), fint(n1d + n2d)])
        params.append([tr("Grappes nécessaires (par bras)"), f"{math.ceil(n1d / cluster_size)} / {math.ceil(n2d / cluster_size)}"])
    n1f, n2f = math.ceil(n1d / (1 - dropout)), math.ceil(n2d / (1 - dropout))
    rows.append([trf("÷ (1 − abandons {0} %) : à recruter", pct(100 * dropout)), fint(n1f), fint(n2f), fint(n1f + n2f)])
    r.table(tr("Paramètres"), [tr("Paramètre"), tr("Valeur")], params)
    r.table(tr("Effectifs nécessaires"), [tr("Étape"), tr("Contrôle"), tr("Intervention"), tr("Total")], rows,
            [tr("Calcul par approximation normale (loi t pour les moyennes) ; arrondi à l'entier supérieur.")])
    ns = np.unique(np.linspace(max(4, n1c * 0.3), n1c * 2, 40).astype(int))
    fig, ax = new_fig(6, 3.6)
    ax.plot(ns, [power_at(n) for n in ns], color=PALETTE[0])
    ax.axhline(power, color=PALETTE[3], ls="--", lw=1)
    ax.axvline(n1c, color=PALETTE[1], ls=":", lw=1)
    ax.set_xlabel(tr("Participants analysés dans le bras contrôle"))
    ax.set_ylabel(tr("Puissance"))
    ax.set_ylim(0, 1.02)
    r.image(fig_png(fig), tr("Courbe de puissance"))
    r.interp(trf("Il faut analyser {0} participant(s) dans le bras contrôle et {1} dans le bras intervention ({2} au total) ; "
                 "en tenant compte des abandons, il faut en recruter {3}.", n1c, n2c, n1c + n2c, n1f + n2f))
    if cluster_size > 1 and icc > 0:
        r.interp(trf("Le regroupement en grappes multiplie l'effectif par l'effet de plan 1 + (m − 1) × CCI = {0}.", fmt(de, 2)),
                 "detail")
    r.interp(tr("La taille d'échantillon dépend surtout de l'effet attendu : diviser l'effet par deux multiplie l'effectif "
                "par quatre. Justifiez l'effet visé (plus petit effet cliniquement important, études antérieures) et "
                "décrivez le calcul dans le protocole, comme l'exige CONSORT (item 7a)."), "learn")
    r.interp(trf("Pour détecter une différence de {0} avec une puissance de {1} % (α = {2}{3}), {4} participants par bras "
                 "étaient nécessaires ; avec {5} % d'abandons anticipés, l'objectif de recrutement était de {6} participants.",
                 fmt(delta, 2) if outcome == "mean" else f"{pct(100 * p1)} % → {pct(100 * p2)} %", pct(100 * power),
                 fmt(alpha, 3), tr(", unilatéral") if ni else "", n1c, pct(100 * dropout), n1f + n2f), "apa")
    return r


# ====================================================================== diagramme CONSORT
def _box(ax, x, y, w, h, text, color="#F3F6FA"):
    from matplotlib.patches import FancyBboxPatch
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.01", fc=color, ec="#4A5A6A", lw=1))
    ax.text(x, y, text, ha="center", va="center", fontsize=7.5, wrap=True)


def _arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color="#4A5A6A", lw=1))


def consort(ds, df, arm, outcome, adherence=None, assessed=0, excluded=0, reasons=""):
    vals = _arm_values(ds, df, arm)
    if not outcome:
        raise AnalysisError(tr("Sélectionnez le critère de jugement principal (une valeur manquante = perdu de vue)."))
    r = Result(tr("Essais cliniques – Diagramme CONSORT"))
    r.text(trf("Bras : {0} ; critère principal : {1}{2}.", ds.label(arm), ds.label(outcome),
               trf(" ; adhésion : {0}", ds.label(adherence)) if adherence else ""))
    rows = []
    per = []
    for v in vals:
        sub = df[df[arm].map(vkey) == vkey(v)]
        n = len(sub)
        received = int((num(sub, adherence) == 1).sum()) if adherence else n
        lost = int(sub[outcome].isna().sum())
        per.append((v, n, received, n - received, lost, n - lost))
        rows.append([_lab(ds, arm, v), fint(n), fint(received), fint(n - received), fint(lost), fint(n - lost)])
    rand = sum(p[1] for p in per)
    if assessed and assessed < rand + excluded:
        raise AnalysisError(tr("Le nombre de personnes évaluées doit être au moins égal aux exclus plus les randomisés."))
    r.table(tr("Flux des participants"), [tr("Bras"), tr("Alloués"), tr("Ont reçu l'intervention allouée"),
                                          tr("Ne l'ont pas reçue"), tr("Perdus de vue (critère manquant)"), tr("Analysés")],
            rows, [tr("Analysés : participants dont le critère principal est observé (analyse en cas complets).")])
    fig, ax = new_fig(8, 6.2)
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    k = len(per)
    xs = [(i + 0.5) / k for i in range(k)]
    if assessed:
        _box(ax, 0.5, 0.94, 0.36, 0.07, trf("Évalués pour l'éligibilité (n = {0})", assessed))
        _arrow(ax, 0.5, 0.905, 0.5, 0.835)
        if excluded:
            _box(ax, 0.84, 0.87, 0.28, 0.08, trf("Exclus (n = {0})", excluded) + (f"\n{reasons[:60]}" if reasons else ""),
                 "#FBF3EA")
            _arrow(ax, 0.5, 0.87, 0.70, 0.87)
    _box(ax, 0.5, 0.80, 0.30, 0.06, trf("Randomisés (n = {0})", rand), "#E8F1FB")
    for x, (v, n, rec, notrec, lost, an) in zip(xs, per):
        _arrow(ax, 0.5, 0.77, x, 0.70)
        _box(ax, x, 0.63, 0.9 / k, 0.12, trf("Alloués à {0} (n = {1})", _lab(ds, arm, v), n)
             + (trf("\nOnt reçu l'intervention (n = {0})\nNe l'ont pas reçue (n = {1})", rec, notrec) if adherence else ""))
        _arrow(ax, x, 0.57, x, 0.48)
        _box(ax, x, 0.42, 0.9 / k, 0.10, trf("Perdus de vue (n = {0})", lost))
        _arrow(ax, x, 0.37, x, 0.28)
        _box(ax, x, 0.22, 0.9 / k, 0.10, trf("Analysés (n = {0})", an))
    for y, lab in ((0.63, tr("Allocation")), (0.42, tr("Suivi")), (0.22, tr("Analyse"))):
        ax.text(0.0, y + 0.075, lab, fontsize=8, fontweight="bold", color="#2E6DB4")
    r.image(fig_png(fig), tr("Diagramme de flux CONSORT"))
    total_lost = sum(p[4] for p in per)
    r.interp(trf("{0} participant(s) ont été randomisé(s) ; {1} ont été perdu(s) de vue pour le critère principal ({2} %).",
                 rand, total_lost, pct(100 * total_lost / rand) if rand else "0"))
    losses = [100 * p[4] / p[1] for p in per if p[1]]
    if losses and max(losses) - min(losses) > 10:
        r.interp(tr("Les pertes de vue diffèrent nettement d'un bras à l'autre : elles peuvent biaiser la comparaison. "
                    "Comparez les perdus de vue aux autres et envisagez une imputation multiple."), "warn")
    r.interp(tr("Le diagramme CONSORT montre le parcours de chaque participant, de l'éligibilité à l'analyse. Il permet au "
                "lecteur de juger si les pertes de vue ou les écarts au protocole menacent la validité de l'essai."), "learn")
    return r


# ====================================================================== tableau 1
def _smd_cont(x1, x2):
    s = math.sqrt((np.var(x1, ddof=1) + np.var(x2, ddof=1)) / 2) if len(x1) > 1 and len(x2) > 1 else np.nan
    return (np.mean(x1) - np.mean(x2)) / s if s and not math.isnan(s) else np.nan


def _smd_prop(p1, p2):
    s = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / 2)
    return (p1 - p2) / s if s else 0.0


def table1(ds, df, arm, variables, stat="auto"):
    vals = _arm_values(ds, df, arm)
    if not variables:
        raise AnalysisError(tr("Sélectionnez les caractéristiques initiales à décrire."))
    r = Result(tr("Essais cliniques – Tableau 1 (caractéristiques initiales)"))
    groups = [df[df[arm].map(vkey) == vkey(v)] for v in vals]
    cols = [tr("Caractéristique")] + [f"{_lab(ds, arm, v)} (n = {len(g)})" for v, g in zip(vals, groups)] \
        + [trf("Total (n = {0})", len(df)), tr("Diff. standardisée")]
    rows, flagged = [], []

    def worst(pairs):
        pairs = [p for p in pairs if not (isinstance(p, float) and math.isnan(p))]
        return max(pairs, key=abs) if pairs else np.nan

    for v in variables:
        if v == arm:
            continue
        if _is_categorical(ds, v) or ds.var(v)["measure"] == "ordinal" and len(sorted_values(df[v])) <= 7:
            rows.append([ds.label(v)] + [""] * (len(vals) + 2))
            for lv in sorted_values(df[v]):
                cells, props = [], []
                for g in groups:
                    n_ok = int(g[v].notna().sum())
                    c = int((g[v].map(vkey) == vkey(lv)).sum())
                    props.append(c / n_ok if n_ok else np.nan)
                    cells.append(f"{c} ({pct(100 * c / n_ok) if n_ok else '—'} %)")
                tot_ok = int(df[v].notna().sum())
                ct = int((df[v].map(vkey) == vkey(lv)).sum())
                smd = worst([_smd_prop(props[i], props[j]) for i in range(len(props)) for j in range(i + 1, len(props))])
                rows.append(["    " + ds.value_label(v, lv)] + cells + [f"{ct} ({pct(100 * ct / tot_ok) if tot_ok else '—'} %)",
                                                                       fmt(smd, 2)])
                if abs(smd) > 0.1:
                    flagged.append(f"{ds.label(v)} = {ds.value_label(v, lv)}")
        else:
            need_numeric(ds, [v])
            xs = [num(g, v).dropna().values for g in groups]
            allx = num(df, v).dropna().values
            skewed = stat == "median" or (stat == "auto" and len(allx) > 2 and abs(stats.skew(allx)) > 1)

            def cell(x):
                if len(x) == 0:
                    return "—"
                if skewed:
                    return f"{fmt(np.median(x), 1)} [{_pair(fmt(np.percentile(x, 25), 1), fmt(np.percentile(x, 75), 1))}]"
                return f"{fmt(np.mean(x), 1)} ({fmt(np.std(x, ddof=1), 1)})"
            smd = worst([_smd_cont(xs[i], xs[j]) for i in range(len(xs)) for j in range(i + 1, len(xs))])
            rows.append([ds.label(v) + (tr(", médiane [É.I.Q.]") if skewed else tr(", moyenne (ÉT)"))]
                        + [cell(x) for x in xs] + [cell(allx), fmt(smd, 2)])
            if abs(smd) > 0.1:
                flagged.append(ds.label(v))
        miss = [int(g[v].isna().sum()) for g in groups]
        if sum(miss):
            rows.append(["    " + tr("Manquant")] + [str(m) for m in miss] + [str(sum(miss)), ""])
    notes = [tr("n (%) pour les variables catégorielles ; moyenne (ÉT) ou médiane [écart interquartile] pour les variables "
                "continues (médiane si la distribution est asymétrique)."),
             tr("Diff. standardisée : différence entre bras en écarts types (la plus grande si plus de deux bras) ; "
                "|d| > 0,10 signale un déséquilibre notable."),
             tr("Pas de valeurs p : selon CONSORT, tester l'équilibre initial n'a pas de sens après une randomisation.")]
    r.table(tr("Caractéristiques initiales par bras"), cols, rows, notes)
    if flagged:
        r.interp(trf("Déséquilibre notable (|diff. standardisée| > 0,10) pour : {0}. Si ces variables sont pronostiques, "
                     "ajustez l'analyse principale sur elles (ANCOVA), idéalement comme prévu au protocole.", "; ".join(flagged)))
    else:
        r.interp(tr("Les bras sont comparables au départ : aucune différence standardisée ne dépasse 0,10."))
    r.interp(tr("Le tableau 1 décrit les participants de chaque bras au départ. La randomisation rend les différences dues au "
                "hasard : on juge leur ampleur (différence standardisée), pas leur significativité."), "learn")
    return r


# ====================================================================== critère continu
def _ols_arm(data, formula, arm_terms, conf):
    import statsmodels.formula.api as smf
    fit = smf.ols(formula, data).fit()
    out = {}
    tcrit = stats.t.ppf((1 + conf) / 2, fit.df_resid)
    for key, term in arm_terms.items():
        b, se = fit.params[term], fit.bse[term]
        out[key] = (b, se, b - tcrit * se, b + tcrit * se, fit.pvalues[term], fit.df_resid)
    return out, fit


def outcome_continuous(ds, df, outcome, arm, reference="", baseline=None, covariates=(), population="itt", pp_var=None,
                       missing="cc", conf=95):
    if not outcome:
        raise AnalysisError(tr("Sélectionnez le critère de jugement (variable continue)."))
    need_numeric(ds, [outcome] + ([baseline] if baseline else []))
    vals = _arm_values(ds, df, arm)
    ref = _resolve_arm(ds, arm, reference, vals)
    others = [v for v in vals if vkey(v) != vkey(ref)]
    ordered = [ref] + others
    df, pop_txt = _population(ds, df, population, pp_var)
    df = df[df[arm].notna()]
    covs = [c for c in covariates if c not in (outcome, arm, baseline)]
    adj = ([baseline] if baseline else []) + covs
    a = conf / 100
    r = Result(tr("Essais cliniques – Critère continu"))
    r.text(pop_txt + _semi() + MISSING[missing].lower())
    drows = []
    for v in ordered:
        g = df[df[arm].map(vkey) == vkey(v)]
        x = num(g, outcome).dropna()
        drows.append([_lab(ds, arm, v), fint(len(g)), fint(len(x)), fint(len(g) - len(x)), fmt(x.mean(), 2),
                      fmt(x.std(ddof=1), 2)] + ([fmt(num(g, baseline).mean(), 2)] if baseline else []))
    r.table(tr("Statistiques par bras"), [tr("Bras"), tr("Randomisés"), tr("Observés"), tr("Manquants"), tr("Moyenne"),
                                          tr("Écart type")] + ([trf("Moyenne de « {0} »", ds.label(baseline))] if baseline else []),
            drows)
    names = [outcome, arm] + adj
    safe = _safe(names)
    data = df[names].rename(columns=safe).copy()
    data[safe[outcome]] = num(df, outcome)
    for c in adj:
        if not _is_categorical(ds, c):
            data[safe[c]] = num(df, c)
    data["_arm"] = df[arm].map(vkey)
    refk = vkey(ref)
    arm_term = {vkey(v): f"C(_arm, Treatment(reference='{refk}'))[T.{vkey(v)}]" for v in others}
    cov_terms = "".join(f" + C({safe[c]})" if _is_categorical(ds, c) else f" + {safe[c]}" for c in adj)
    f_unadj = f"{safe[outcome]} ~ C(_arm, Treatment(reference='{refk}'))"
    f_adj = f_unadj + cov_terms
    n_missing = int(data[safe[outcome]].isna().sum())
    use_mi = missing == "mi" and (n_missing > 0 or data[[safe[c] for c in adj]].isna().any().any())
    if missing == "mi" and not use_mi:
        r.interp(tr("Aucune donnée manquante : l'imputation multiple est inutile, l'analyse porte sur toutes les observations."), "warn")
    results = {}
    sd_pooled = num(df, outcome).std(ddof=1)
    for label, formula in ((tr("Non ajustée"), f_unadj),) + (((tr("Ajustée (ANCOVA)"), f_adj),) if adj else ()):
        if use_mi:
            numf = _numeric_frame(ds, df, arm, ordered, [outcome] + adj)
            sets = _impute(numf)
            per_arm = {vkey(v): ([], []) for v in others}
            import statsmodels.api as sm
            for imp in sets:
                X = imp[[c for c in imp.columns if c.startswith("arm")]
                        + ([c for c in imp.columns if c not in (outcome,) and not c.startswith("arm")] if formula == f_adj else [])]
                fit = sm.OLS(imp[outcome], sm.add_constant(X)).fit()
                for i, v in enumerate(others, 1):
                    per_arm[vkey(v)][0].append(fit.params[f"arm{i}"])
                    per_arm[vkey(v)][1].append(fit.bse[f"arm{i}"] ** 2)
            res = {}
            for k, (est, var) in per_arm.items():
                qbar, se, dfr, fmi = _rubin(est, var)
                tcrit = stats.t.ppf((1 + a) / 2, dfr)
                pval = 2 * stats.t.sf(abs(qbar / se), dfr)
                res[k] = (qbar, se, qbar - tcrit * se, qbar + tcrit * se, pval, dfr)
            n_used = len(df)
        else:
            sub = data.dropna(subset=[safe[outcome]] + ([safe[c] for c in adj] if formula == f_adj else []))
            res, fit = _ols_arm(sub, formula, arm_term, a)
            n_used = len(sub)
        results[label] = (res, n_used)
    erows = []
    for label, (res, n_used) in results.items():
        for v in others:
            b, se, lo, hi, p, dfr = res[vkey(v)]
            erows.append([label, f"{_lab(ds, arm, v)} − {_lab(ds, arm, ref)}", fint(n_used), fmt(b, 2), fmt(se, 3),
                          fmt(lo, 2), fmt(hi, 2), fp(p), fmt(b / sd_pooled, 2) if sd_pooled else ""])
    r.table(tr("Effet de l'intervention"), [tr("Analyse"), tr("Comparaison"), "N", tr("Différence"), tr("Erreur std."),
                                            trf("IC {0} % inf.", conf), trf("IC {0} % sup.", conf), "Sig.", "d"],
            erows, [tr("Différence de moyennes estimée par régression linéaire ; l'ANCOVA ajuste sur la mesure initiale et "
                       "les covariables.")] + ([trf("Imputation multiple ({0} jeux, équations chaînées) combinée par les règles "
                                                    "de Rubin.", N_IMPUTATIONS)] if use_mi else []))
    main_label = tr("Ajustée (ANCOVA)") if adj else tr("Non ajustée")
    main_phrase = tr("selon l'analyse ajustée (ANCOVA)") if adj else tr("selon l'analyse non ajustée")
    res, n_used = results[main_label]
    for v in others:
        b, se, lo, hi, p, dfr = res[vkey(v)]
        lv, lr_ = q(_lab(ds, arm, v)), q(_lab(ds, arm, ref))
        if sig(p):
            r.interp(trf("{0} : le bras {1} diffère du bras {2} de {3} points en moyenne {4} (IC {5} % {6}, {7}).",
                         q(ds.label(outcome)), lv, lr_, fmt(b, 2), main_phrase, fmt(conf, 0), _fmt_ci(lo, hi), ap(p)))
        else:
            r.interp(trf("{0} : pas de différence significative entre {1} et {2} (différence {3}, IC {4} % {5}, {6}) ; "
                         "l'intervalle indique les effets compatibles avec les données.", q(ds.label(outcome)), lv, lr_,
                         fmt(b, 2), fmt(conf, 0), _fmt_ci(lo, hi), ap(p)))
        r.interp(trf("Taille d'effet : d = {0} (effet {1}).", fmt(b / sd_pooled, 2), size_d(b / sd_pooled)), "detail")
        r.interp(trf("{0}, le score moyen de {1} différait entre {2} et {3} de {4} points (IC {5} % {6}, {7}).",
                     main_phrase[0].upper() + main_phrase[1:], ds.label(outcome), _lab(ds, arm, v), _lab(ds, arm, ref), fmt(b, 2), fmt(conf, 0),
                     _fmt_ci(lo, hi), ap(p)), "apa")
    if baseline and len(results) == 2:
        u = results[tr("Non ajustée")][0][vkey(others[0])]
        ad = results[tr("Ajustée (ANCOVA)")][0][vkey(others[0])]
        r.interp(trf("L'ajustement sur la mesure initiale réduit l'erreur type de {0} à {1} : l'ANCOVA est plus précise que la "
                     "simple comparaison des moyennes finales.", fmt(u[1], 3), fmt(ad[1], 3)), "detail")
    if n_missing and not use_mi:
        r.interp(trf("{0} participant(s) sans critère observé sont exclus (cas complets). Si les données ne manquent pas "
                     "complètement au hasard, une imputation multiple est préférable en intention de traiter.", n_missing), "warn")
    if population == "pp":
        r.interp(tr("L'analyse per protocole compare des groupes qui ne sont plus randomisés : elle complète, mais ne remplace "
                    "pas, l'analyse en intention de traiter."), "warn")
    r.interp(tr("En intention de traiter, chaque participant est analysé dans le bras où il a été randomisé, qu'il ait suivi "
                "ou non l'intervention : on préserve ainsi les bénéfices de la randomisation. L'ANCOVA sur la mesure initiale "
                "est l'analyse recommandée pour un critère continu mesuré avant et après."), "learn")
    fig, ax = new_fig(5.5, 3.4)
    for i, v in enumerate(ordered):
        x = num(df[df[arm].map(vkey) == vkey(v)], outcome).dropna()
        lo, hi = stats.t.interval(a, len(x) - 1, loc=x.mean(), scale=stats.sem(x)) if len(x) > 1 else (np.nan, np.nan)
        ax.errorbar([i], [x.mean()], yerr=[[x.mean() - lo], [hi - x.mean()]], fmt="o", color=PALETTE[i % 8], capsize=5)
    ax.set_xticks(range(len(ordered)))
    ax.set_xticklabels([_lab(ds, arm, v) for v in ordered])
    ax.set_ylabel(ds.label(outcome))
    ax.set_title(trf("Moyennes et IC {0} %", fmt(conf, 0)))
    r.image(fig_png(fig), tr("Moyenne observée du critère dans chaque bras"))
    return r


# ====================================================================== critère binaire
def _binary(df, outcome, event):
    y = df[outcome].map(vkey)
    out = (y == vkey(event)).astype(float)
    out[df[outcome].isna()] = np.nan
    return out


def _risk_measures(x1, n1, x0, n0, z):
    """Intervention (x1/n1) contre référence (x0/n0) → RD, RR, RC avec IC."""
    p1, p0 = x1 / n1, x0 / n0
    rd = p1 - p0
    rd_lo, rd_hi = _newcombe(x1, n1, x0, n0, z)
    a, b, c, d = x1, n1 - x1, x0, n0 - x0
    if min(a, b, c, d) == 0:
        a, b, c, d = a + .5, b + .5, c + .5, d + .5
    rr_ = (a / (a + b)) / (c / (c + d))
    se_lrr = math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
    or_ = a * d / (b * c)
    se_lor = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return {"rd": (rd, rd_lo, rd_hi), "rr": (rr_, rr_ * math.exp(-z * se_lrr), rr_ * math.exp(z * se_lrr)),
            "or": (or_, or_ * math.exp(-z * se_lor), or_ * math.exp(z * se_lor)), "se_rd": math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0),
            "lrr": (math.log(rr_), se_lrr), "lor": (math.log(or_), se_lor)}


def _nnt_text(rd, lo, hi, harm_if_positive=False):
    """Nombre de sujets à traiter (Altman, 1998). Un événement favorable (guérison) : RD > 0 = bénéfice."""
    if rd == 0:
        return "∞"
    kind = tr("NST (bénéfice)") if (rd > 0) != harm_if_positive else tr("NNN (nuisance)")
    nnt = 1 / abs(rd)
    if lo > 0 or hi < 0:
        a_, b_ = sorted([1 / abs(lo), 1 / abs(hi)])
        return f"{kind} {fmt(nnt, 1)} [{_pair(fmt(a_, 1), fmt(b_, 1))}]"
    return f"{kind} {fmt(nnt, 1)} " + trf("[IC : {0} à ∞ à {1}]", fmt(1 / abs(hi), 1) if hi else "∞", fmt(1 / abs(lo), 1) if lo else "∞")


def outcome_binary(ds, df, outcome, arm, event="1", reference="", favourable=True, covariates=(), population="itt",
                   pp_var=None, missing="cc", conf=95):
    if not outcome:
        raise AnalysisError(tr("Sélectionnez le critère de jugement binaire (événement oui/non)."))
    vals = _arm_values(ds, df, arm)
    ref = _resolve_arm(ds, arm, reference, vals)
    others = [v for v in vals if vkey(v) != vkey(ref)]
    ev = resolve_value(ds, outcome, event)
    df, pop_txt = _population(ds, df, population, pp_var)
    df = df[df[arm].notna()]
    y = _binary(df, outcome, ev)
    if y.dropna().nunique() < 1:
        raise AnalysisError(tr("Le critère ne contient aucune observation."))
    z = stats.norm.ppf(1 - (1 - conf / 100) / 2)
    ev_lab = ds.value_label(outcome, ev)
    r = Result(tr("Essais cliniques – Critère binaire"))
    r.text(pop_txt + _semi() + MISSING[missing].lower() + _semi() + trf("événement : {0} = {1}", ds.label(outcome), ev_lab))
    crows = []
    counts = {}
    for v in [ref] + others:
        mask = df[arm].map(vkey) == vkey(v)
        yy = y[mask].dropna()
        counts[vkey(v)] = (int(yy.sum()), len(yy))
        crows.append([_lab(ds, arm, v), fint(mask.sum()), fint(len(yy)), fint(yy.sum()), pct(100 * yy.mean()) + _pc() if len(yy) else "—"])
    r.table(tr("Événements par bras"), [tr("Bras"), tr("Randomisés"), tr("Observés"), trf("Événements ({0})", ev_lab), tr("Risque")],
            crows)
    n_missing = int(y.isna().sum())
    use_mi = missing == "mi" and n_missing > 0
    if missing == "mi" and not use_mi:
        r.interp(tr("Aucune donnée manquante : l'imputation multiple est inutile, l'analyse porte sur toutes les observations."), "warn")
    rows = []
    x0, n0 = counts[vkey(ref)]
    for i, v in enumerate(others, 1):
        x1, n1 = counts[vkey(v)]
        if n0 == 0 or n1 == 0:
            raise AnalysisError(tr("Chaque bras doit compter des observations du critère."))
        m = _risk_measures(x1, n1, x0, n0, z)
        if use_mi:
            numf = _numeric_frame(ds, df, arm, [ref] + others, covariates)
            numf["_y"] = y.values
            ests = {"rd": ([], []), "lrr": ([], []), "lor": ([], [])}
            for imp in _impute(numf):
                yy = imp["_y"].round().clip(0, 1)
                g1 = yy[imp[f"arm{i}"] == 1]
                g0 = yy[imp[[c for c in imp.columns if c.startswith("arm")]].sum(axis=1) == 0]
                mm = _risk_measures(g1.sum(), len(g1), g0.sum(), len(g0), z)
                ests["rd"][0].append(mm["rd"][0])
                ests["rd"][1].append(mm["se_rd"] ** 2)
                for key in ("lrr", "lor"):
                    ests[key][0].append(mm[key][0])
                    ests[key][1].append(mm[key][1] ** 2)
            pooled = {}
            for key, (est, var) in ests.items():
                qbar, se, dfr, _ = _rubin(est, var)
                tq = stats.t.ppf(1 - (1 - conf / 100) / 2, dfr) if np.isfinite(dfr) else z
                pooled[key] = (qbar, qbar - tq * se, qbar + tq * se, 2 * stats.t.sf(abs(qbar / se), dfr) if se else np.nan)
            m["rd"] = pooled["rd"][:3]
            m["rr"] = tuple(math.exp(x) for x in pooled["lrr"][:3])
            m["or"] = tuple(math.exp(x) for x in pooled["lor"][:3])
            p = pooled["rd"][3]
            test = tr("Rubin (RD)")
        else:
            table = np.array([[x1, n1 - x1], [x0, n0 - x0]])
            expected = stats.contingency.expected_freq(table)
            if expected.min() < 5:
                p = stats.fisher_exact(table)[1]
                test = tr("Fisher exact")
            else:
                p = stats.chi2_contingency(table, correction=False)[1]
                test = "χ²"
        rd, lo, hi = m["rd"]
        comp = f"{_lab(ds, arm, v)} / {_lab(ds, arm, ref)}"
        rows.append([comp, tr("Différence de risques"), pct(100 * rd) + _pc(), _pair(pct(100 * lo), pct(100 * hi)), fp(p), test])
        rows.append(["", tr("Risque relatif"), fmt(m["rr"][0], 2), _pair(fmt(m['rr'][1], 2), fmt(m['rr'][2], 2)), "", ""])
        rows.append(["", tr("Rapport de cotes"), fmt(m["or"][0], 2), _pair(fmt(m['or'][1], 2), fmt(m['or'][2], 2)), "", ""])
        nnt = _nnt_text(rd, lo, hi, harm_if_positive=not favourable)
        rows.append(["", tr("Nombre de sujets à traiter"), nnt, "", "", ""])
        lv, lr_ = q(_lab(ds, arm, v)), q(_lab(ds, arm, ref))
        word = tr("plus") if rd > 0 else tr("moins")
        if sig(p):
            r.interp(trf("{0} : l'événement « {1} » est significativement {2} fréquent dans le bras {3} ({4} %) que dans le bras "
                         "{5} ({6} %) ; différence {7} points, IC {8} % [{9} ; {10}], {11}.", q(ds.label(outcome)), ev_lab, word, lv,
                         pct(100 * x1 / n1), lr_, pct(100 * x0 / n0), pct(100 * rd), fmt(conf, 0), pct(100 * lo), pct(100 * hi), ap(p)))
        else:
            r.interp(trf("{0} : pas de différence significative de la fréquence de « {1} » entre {2} ({3} %) et {4} ({5} %) ; "
                         "différence {6} points, IC {7} % [{8} ; {9}], {10}.", q(ds.label(outcome)), ev_lab, lv, pct(100 * x1 / n1),
                         lr_, pct(100 * x0 / n0), pct(100 * rd), fmt(conf, 0), pct(100 * lo), pct(100 * hi), ap(p)))
        r.interp(trf("Risque relatif {0} (IC {1} % [{2} ; {3}]) ; rapport de cotes {4} ; {5}.", fmt(m["rr"][0], 2), fmt(conf, 0),
                     fmt(m["rr"][1], 2), fmt(m["rr"][2], 2), fmt(m["or"][0], 2), nnt), "detail")
        r.interp(trf("{0} participant(s) sur {1} ({2} %) dans le bras {3} et {4} sur {5} ({6} %) dans le bras {7} ont présenté "
                     "l'événement « {8} » (différence de risques {9} %, IC {10} % [{11} ; {12}] ; RR = {13}).", int(x1), n1,
                     pct(100 * x1 / n1), _lab(ds, arm, v), int(x0), n0, pct(100 * x0 / n0), _lab(ds, arm, ref), ev_lab,
                     pct(100 * rd), fmt(conf, 0), pct(100 * lo), pct(100 * hi), fmt(m["rr"][0], 2)), "apa")
    r.table(tr("Mesures d'effet"), [tr("Comparaison"), tr("Mesure"), tr("Estimation"), trf("IC {0} %", conf), "Sig.", tr("Test")],
            rows, [tr("IC de Newcombe pour la différence de risques ; IC logarithmiques pour le RR et le RC (0,5 ajouté aux "
                      "cases vides)."), tr("NST : nombre de sujets à traiter pour un bénéfice ; NNN : pour une nuisance.")]
            + ([trf("Imputation multiple ({0} jeux) combinée par les règles de Rubin.", N_IMPUTATIONS)] if use_mi else []))
    if covariates and not use_mi:
        import statsmodels.api as sm
        numf = _numeric_frame(ds, df, arm, [ref] + others, covariates)
        numf["_y"] = y.values
        numf = numf.dropna()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = sm.Logit(numf["_y"], sm.add_constant(numf.drop(columns="_y"))).fit(disp=0)
            arows = []
            for i, v in enumerate(others, 1):
                b, se = fit.params[f"arm{i}"], fit.bse[f"arm{i}"]
                arows.append([f"{_lab(ds, arm, v)} / {_lab(ds, arm, ref)}", fmt(math.exp(b), 2),
                              f"{fmt(math.exp(b - z * se), 2)} ; {fmt(math.exp(b + z * se), 2)}", fp(fit.pvalues[f'arm{i}'])])
            r.table(tr("Rapport de cotes ajusté (régression logistique)"), [tr("Comparaison"), tr("RC ajusté"), trf("IC {0} %", conf), "Sig."],
                    arows, [trf("Ajusté sur : {0}.", ", ".join(ds.label(c) for c in covariates)), trf("N = {0}", len(numf))])
        except (np.linalg.LinAlgError, ValueError) as e:
            r.interp(trf("Le modèle logistique ajusté n'a pas convergé ({0}).", e), "warn")
    if n_missing and not use_mi:
        r.interp(trf("{0} participant(s) sans critère observé sont exclus (cas complets).", n_missing), "warn")
    if population == "pp":
        r.interp(tr("L'analyse per protocole compare des groupes qui ne sont plus randomisés : elle complète, mais ne remplace "
                    "pas, l'analyse en intention de traiter."), "warn")
    r.interp(tr("CONSORT recommande de rapporter un effet absolu (différence de risques, nombre de sujets à traiter) et un "
                "effet relatif (risque relatif ou rapport de cotes) avec leurs intervalles de confiance."), "learn")
    fig, ax = new_fig(5.5, 3.4)
    labs = [_lab(ds, arm, v) for v in [ref] + others]
    risks = [100 * counts[vkey(v)][0] / counts[vkey(v)][1] if counts[vkey(v)][1] else 0 for v in [ref] + others]
    ax.bar(labs, risks, color=PALETTE[:len(labs)])
    ax.set_ylabel(trf("% {0}", ev_lab))
    ax.set_title(tr("Risque de l'événement par bras"))
    r.image(fig_png(fig), tr("Proportion de participants présentant l'événement dans chaque bras"))
    return r


# ====================================================================== essai croisé 2×2
def crossover(ds, df, sequence, seq_ab="", period1=None, period2=None, label_a="A", label_b="B"):
    if not (sequence and period1 and period2):
        raise AnalysisError(tr("Indiquez la séquence et les mesures des périodes 1 et 2."))
    need_numeric(ds, [period1, period2])
    seqs = sorted_values(df[sequence])
    if len(seqs) != 2:
        raise AnalysisError(tr("La variable de séquence doit avoir exactement deux valeurs (ex. AB et BA)."))
    ab = _resolve_arm(ds, sequence, seq_ab, seqs)
    ba = [s for s in seqs if vkey(s) != vkey(ab)][0]
    sub = pd.DataFrame({"s": df[sequence].map(vkey), "y1": num(df, period1), "y2": num(df, period2)}).dropna()
    g_ab, g_ba = sub[sub["s"] == vkey(ab)], sub[sub["s"] == vkey(ba)]
    if len(g_ab) < 2 or len(g_ba) < 2:
        raise AnalysisError(tr("Chaque séquence doit compter au moins 2 participants avec les deux mesures."))
    r = Result(tr("Essais cliniques – Essai croisé 2×2"))
    r.table(tr("Moyennes par séquence et par période"),
            [tr("Séquence"), "n", trf("Période 1 ({0})", ds.label(period1)), trf("Période 2 ({0})", ds.label(period2))],
            [[f"{ds.value_label(sequence, ab)} ({label_a}→{label_b})", fint(len(g_ab)), fmt(g_ab.y1.mean(), 2), fmt(g_ab.y2.mean(), 2)],
             [f"{ds.value_label(sequence, ba)} ({label_b}→{label_a})", fint(len(g_ba)), fmt(g_ba.y1.mean(), 2), fmt(g_ba.y2.mean(), 2)]])
    d_ab, d_ba = (g_ab.y1 - g_ab.y2).values, (g_ba.y1 - g_ba.y2).values
    n1, n2 = len(d_ab), len(d_ba)
    sp = math.sqrt(((n1 - 1) * d_ab.var(ddof=1) + (n2 - 1) * d_ba.var(ddof=1)) / (n1 + n2 - 2))
    se = sp * math.sqrt(1 / n1 + 1 / n2) / 2
    dfx = n1 + n2 - 2
    tcrit = stats.t.ppf(0.975, dfx)
    treat = (d_ab.mean() - d_ba.mean()) / 2
    period = (d_ab.mean() + d_ba.mean()) / 2
    t_t, t_p = treat / se, 2 * stats.t.sf(abs(treat / se), dfx)
    p_p = 2 * stats.t.sf(abs(period / se), dfx)
    s_ab, s_ba = (g_ab.y1 + g_ab.y2).values, (g_ba.y1 + g_ba.y2).values
    c_t, c_p = stats.ttest_ind(s_ab, s_ba)
    r.table(tr("Effets estimés (méthode de Hills et Armitage)"),
            [tr("Effet"), tr("Estimation"), tr("Erreur std."), tr("IC 95 % inf."), tr("IC 95 % sup."), "t", tr("ddl"), "Sig."],
            [[trf("Traitement ({0} − {1})", label_a, label_b), fmt(treat, 2), fmt(se, 3), fmt(treat - tcrit * se, 2),
              fmt(treat + tcrit * se, 2), fmt(t_t, 2), fint(dfx), fp(t_p)],
             [tr("Période (1 − 2)"), fmt(period, 2), fmt(se, 3), fmt(period - tcrit * se, 2), fmt(period + tcrit * se, 2),
              fmt(period / se, 2), fint(dfx), fp(p_p)],
             [tr("Report (somme des deux périodes, AB − BA)"), fmt(s_ab.mean() - s_ba.mean(), 2), "", "", "", fmt(c_t, 2),
              fint(dfx), fp(c_p)]],
            [tr("Effet du traitement : moitié de la différence, entre séquences, des écarts période 1 − période 2."),
             tr("Le test de report a peu de puissance : le prévenir par une période de sevrage (washout) suffisante.")])
    if sig(t_p):
        r.interp(trf("Le traitement {0} diffère du traitement {1} de {2} en moyenne (IC 95 % {3}, {4}) : chaque participant "
                     "étant son propre témoin, l'effet est estimé avec précision.", label_a, label_b, fmt(treat, 2),
                     _fmt_ci(treat - tcrit * se, treat + tcrit * se), ap(t_p)))
    else:
        r.interp(trf("Pas de différence significative entre les traitements {0} et {1} (différence {2}, IC 95 % {3}, {4}).",
                     label_a, label_b, fmt(treat, 2), _fmt_ci(treat - tcrit * se, treat + tcrit * se), ap(t_p)))
    if sig(c_p, 0.10):
        r.interp(trf("Le test de report est significatif au seuil de 10 % ({0}) : l'effet de la première période a pu persister. "
                     "N'utilisez alors que la première période (comparaison en groupes parallèles).", ap(c_p)), "warn")
    r.interp(trf("Effet de période : {0} ({1}).", fmt(period, 2), ap(p_p)), "detail")
    r.interp(trf("Dans cet essai croisé 2×2 (n = {0}), la différence moyenne entre {1} et {2} était de {3} (IC 95 % {4}, "
                 "*t*({5}) = {6}, {7}).", n1 + n2, label_a, label_b, fmt(treat, 2), _fmt_ci(treat - tcrit * se, treat + tcrit * se),
                 dfx, fmt(t_t, 2), ap(t_p)), "apa")
    r.interp(tr("Dans un essai croisé, chaque participant reçoit les deux traitements dans un ordre tiré au sort. Il convient "
                "aux maladies chroniques stables et aux traitements à effet réversible."), "learn")
    fig, ax = new_fig(5.5, 3.4)
    for i, (g, lab) in enumerate(((g_ab, f"{label_a}→{label_b}"), (g_ba, f"{label_b}→{label_a}"))):
        for _, row in g.iterrows():
            ax.plot([1, 2], [row.y1, row.y2], color=PALETTE[i], alpha=0.25, lw=0.8)
        ax.plot([1, 2], [g.y1.mean(), g.y2.mean()], color=PALETTE[i], lw=2.5, marker="o", label=lab)
    ax.set_xticks([1, 2])
    ax.set_xticklabels([tr("Période 1"), tr("Période 2")])
    ax.legend(frameon=False)
    r.image(fig_png(fig), tr("Profils individuels et moyens par séquence"))
    return r


# ====================================================================== essai en grappes
def cluster_trial(ds, df, outcome, arm, cluster, reference="", covariates=()):
    import statsmodels.formula.api as smf
    if not (outcome and cluster):
        raise AnalysisError(tr("Indiquez le critère et la variable de grappe (école, cabinet, village…)."))
    need_numeric(ds, [outcome])
    vals = _arm_values(ds, df, arm)
    if len(vals) != 2:
        raise AnalysisError(tr("L'analyse en grappes compare deux bras."))
    ref = _resolve_arm(ds, arm, reference, vals)
    other = [v for v in vals if vkey(v) != vkey(ref)][0]
    covs = [c for c in covariates if c not in (outcome, arm, cluster)]
    names = [outcome, arm, cluster] + covs
    safe = _safe(names)
    data = pd.DataFrame({"y": num(df, outcome), "t": (df[arm].map(vkey) == vkey(other)).astype(float),
                         "g": df[cluster].map(vkey)})
    for c in covs:
        data[safe[c]] = df[c].map(vkey) if _is_categorical(ds, c) else num(df, c)
    data = data[df[arm].notna() & df[cluster].notna()].dropna()
    sizes = data.groupby("g").size()
    k_clusters = data.groupby("t")["g"].nunique()
    if sizes.size < 4 or k_clusters.min() < 2:
        raise AnalysisError(tr("Il faut au moins 2 grappes par bras (et 4 au total)."))
    mixed_arm = data.groupby("g")["t"].nunique().max() > 1
    cov_terms = "".join(f" + C({safe[c]})" if _is_categorical(ds, c) else f" + {safe[c]}" for c in covs)
    r = Result(tr("Essais cliniques – Essai randomisé en grappes"))
    r.text(trf("Critère : {0} ; bras : {1} ; grappe : {2}.", ds.label(outcome), ds.label(arm), ds.label(cluster)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        null = smf.mixedlm("y ~ 1", data, groups=data["g"]).fit(reml=True)
        fit = smf.mixedlm("y ~ t" + cov_terms, data, groups=data["g"]).fit(reml=True)
    var_u, var_e = float(null.cov_re.iloc[0, 0]), float(null.scale)
    icc = var_u / (var_u + var_e) if var_u + var_e > 0 else 0.0
    mbar = sizes.mean()
    cv = sizes.std(ddof=0) / mbar if mbar else 0
    de = 1 + ((cv ** 2 + 1) * mbar - 1) * icc
    b, se, p = fit.params["t"], fit.bse["t"], fit.pvalues["t"]
    naive = smf.ols("y ~ t" + cov_terms, data).fit()
    cm = data.groupby("g").agg(y=("y", "mean"), t=("t", "first"))
    tt, tp = stats.ttest_ind(cm[cm.t == 1].y, cm[cm.t == 0].y)
    dmean = cm[cm.t == 1].y.mean() - cm[cm.t == 0].y.mean()
    r.table(tr("Structure de l'essai"), [tr("Bras"), tr("Grappes"), tr("Participants"), tr("Taille moyenne des grappes"), tr("Moyenne")],
            [[_lab(ds, arm, v), fint(data[data.t == t].g.nunique()), fint((data.t == t).sum()),
              fmt(data[data.t == t].groupby("g").size().mean(), 1), fmt(data[data.t == t].y.mean(), 2)]
             for v, t in ((ref, 0.0), (other, 1.0))])
    r.table(tr("Corrélation intra-grappe"), [tr("Indicateur"), tr("Valeur")],
            [[tr("Variance entre grappes"), fmt(var_u, 3)], [tr("Variance résiduelle"), fmt(var_e, 3)],
             [tr("CCI (corrélation intra-grappe)"), fmt(icc, 3)], [tr("Effet de plan"), fmt(de, 2)],
             [tr("Effectif efficace (participants indépendants équivalents)"), fmt(len(data) / de, 0)]],
            [tr("Effet de plan = 1 + ((CV² + 1) × m − 1) × CCI, m = taille moyenne, CV = coefficient de variation des tailles.")])
    r.table(tr("Effet de l'intervention selon l'analyse"),
            [tr("Analyse"), tr("Différence"), tr("Erreur std."), tr("IC 95 %"), "Sig."],
            [[tr("Modèle mixte (ordonnée aléatoire par grappe) – recommandé"), fmt(b, 2), fmt(se, 3),
              _fmt_ci(b - 1.96 * se, b + 1.96 * se), fp(p)],
             [tr("Analyse des moyennes de grappes (test t)"), fmt(dmean, 2), "", "", fp(tp)],
             [tr("Régression ordinaire ignorant les grappes – incorrecte"), fmt(naive.params["t"], 2), fmt(naive.bse["t"], 3),
              _fmt_ci(naive.params["t"] - 1.96 * naive.bse["t"], naive.params["t"] + 1.96 * naive.bse["t"]), fp(naive.pvalues["t"])]],
            [trf("Différence : {0} − {1}.", _lab(ds, arm, other), _lab(ds, arm, ref))]
            + ([trf("Ajusté sur : {0}.", ", ".join(ds.label(c) for c in covs))] if covs else []))
    r.interp(trf("{0} diffère de {1} de {2} en moyenne selon le modèle mixte (IC 95 % {3}, {4}).", q(_lab(ds, arm, other)),
                 q(_lab(ds, arm, ref)), fmt(b, 2), _fmt_ci(b - 1.96 * se, b + 1.96 * se), ap(p)))
    r.interp(trf("Le CCI vaut {0} : les participants d'une même grappe se ressemblent, ce qui multiplie la variance par {1}. "
                 "Ignorer les grappes donne une erreur type trop petite ({2} au lieu de {3}) et des p faussement faibles.",
                 fmt(icc, 3), fmt(de, 2), fmt(naive.bse["t"], 3), fmt(se, 3)), "detail")
    if mixed_arm:
        r.interp(tr("Certaines grappes contiennent des participants des deux bras : vérifiez la variable de grappe, car dans un "
                    "essai en grappes toute la grappe reçoit le même bras."), "warn")
    if k_clusters.min() < 15:
        r.interp(trf("Peu de grappes par bras ({0}) : les tests du modèle mixte peuvent être trop libéraux ; l'analyse des "
                     "moyennes de grappes est un contrôle prudent.", int(k_clusters.min())), "warn")
    r.interp(trf("Une analyse en modèle mixte tenant compte du regroupement ({0} grappes, CCI = {1}) a montré une différence "
                 "de {2} (IC 95 % {3}, {4}).", sizes.size, fmt(icc, 3), fmt(b, 2), _fmt_ci(b - 1.96 * se, b + 1.96 * se), ap(p)), "apa")
    r.interp(tr("Dans un essai en grappes, on randomise des groupes (écoles, cliniques) et non des personnes, souvent pour "
                "éviter la contamination entre bras. L'analyse doit tenir compte de la corrélation intra-grappe."), "learn")
    return r


# ====================================================================== suivi longitudinal
def longitudinal(ds, df, measures, arm, reference="", time_labels=""):
    import patsy
    import statsmodels.formula.api as smf
    if len(measures) < 2:
        raise AnalysisError(tr("Sélectionnez au moins deux mesures répétées, dans l'ordre chronologique."))
    need_numeric(ds, measures)
    vals = _arm_values(ds, df, arm)
    ref = _resolve_arm(ds, arm, reference, vals)
    others = [v for v in vals if vkey(v) != vkey(ref)]
    labels = [t.strip() for t in str(time_labels).split(";") if t.strip()]
    if len(labels) != len(measures):
        labels = [ds.label(m) for m in measures]
    sub = df[df[arm].notna()]
    long = pd.DataFrame({"id": np.repeat(np.arange(len(sub)), len(measures)),
                         "time": np.tile(np.arange(len(measures)), len(sub)),
                         "arm": np.repeat(sub[arm].map(vkey).values, len(measures)),
                         "y": np.column_stack([num(sub, m).values for m in measures]).ravel()})
    n_obs = int(long.y.notna().sum())
    complete = int(np.all(np.column_stack([num(sub, m).notna().values for m in measures]), axis=1).sum())
    long = long.dropna()
    refk = vkey(ref)
    form = f"y ~ C(time) * C(arm, Treatment(reference='{refk}'))"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = smf.mixedlm(form, long, groups=long["id"]).fit(reml=True)
        full = smf.mixedlm(form, long, groups=long["id"]).fit(reml=False)
        red = smf.mixedlm(f"y ~ C(time) + C(arm, Treatment(reference='{refk}'))", long, groups=long["id"]).fit(reml=False)
    lr = max(2 * (full.llf - red.llf), 0.0)
    dfx = (len(measures) - 1) * len(others)
    p_int = stats.chi2.sf(lr, dfx)
    r = Result(tr("Essais cliniques – Suivi longitudinal (bras × temps)"))
    r.text(trf("Mesures : {0} ; bras : {1}.", ", ".join(f"{lab} = {ds.label(m)}" for lab, m in zip(labels, measures)), ds.label(arm)))
    orow = []
    for v in [ref] + others:
        g = sub[sub[arm].map(vkey) == vkey(v)]
        orow.append([_lab(ds, arm, v)] + [f"{fmt(num(g, m).mean(), 2)} ({fint(num(g, m).notna().sum())})" for m in measures])
    r.table(tr("Moyennes observées (n)"), [tr("Bras")] + labels, orow)
    fe = fit.fe_params
    cov = fit.cov_params().loc[fe.index, fe.index]
    design = patsy.dmatrices(form, long, return_type="dataframe")[1].design_info
    drows, curves = [], {}
    for v in [ref] + others:
        grid = pd.DataFrame({"time": range(len(measures)), "arm": vkey(v), "y": 0.0})
        X = np.asarray(patsy.build_design_matrices([design], grid)[0])
        curves[vkey(v)] = X @ fe.values
    for v in others:
        for t in range(len(measures)):
            g1 = pd.DataFrame({"time": [t], "arm": [vkey(v)], "y": [0.0]})
            g0 = pd.DataFrame({"time": [t], "arm": [refk], "y": [0.0]})
            L = np.asarray(patsy.build_design_matrices([design], g1)[0]) - np.asarray(patsy.build_design_matrices([design], g0)[0])
            L = L[0]
            est = float(L @ fe.values)
            se = float(np.sqrt(L @ cov.values @ L))
            pz = 2 * stats.norm.sf(abs(est / se)) if se else np.nan
            drows.append([f"{_lab(ds, arm, v)} − {_lab(ds, arm, ref)}", labels[t], fmt(est, 2), fmt(se, 3),
                          _fmt_ci(est - 1.96 * se, est + 1.96 * se), fp(pz)])
    r.table(tr("Différence entre bras à chaque temps (modèle mixte)"),
            [tr("Comparaison"), tr("Temps"), tr("Différence"), tr("Erreur std."), tr("IC 95 %"), "Sig."], drows,
            [tr("Modèle linéaire mixte : temps × bras en effets fixes, ordonnée aléatoire par participant (REML)."),
             trf("{0} observations de {1} participants ({2} au suivi complet).", n_obs, len(sub), complete)])
    r.table(tr("Test de l'interaction bras × temps"), [tr("Effet"), tr("Khi-carré (rapport de vraisemblance)"), tr("ddl"), "Sig."],
            [[tr("Bras × temps"), fmt(lr, 3), fint(dfx), fp(p_int)]])
    if sig(p_int):
        r.interp(trf("L'évolution du critère diffère selon le bras (interaction bras × temps, χ²({0}) = {1}, {2}) : regardez à "
                     "quel moment l'écart apparaît dans le tableau des différences.", dfx, fmt(lr, 2), ap(p_int)))
    else:
        r.interp(trf("L'évolution du critère est semblable dans les bras (interaction bras × temps, χ²({0}) = {1}, {2}).",
                     dfx, fmt(lr, 2), ap(p_int)))
    if complete < len(sub):
        r.interp(trf("{0} participant(s) n'ont pas toutes les mesures : le modèle mixte les garde (données manquantes supposées "
                     "au hasard, conditionnellement aux mesures observées), contrairement à l'ANOVA à mesures répétées.",
                     len(sub) - complete), "detail")
    r.interp(trf("Un modèle linéaire mixte a montré une interaction bras × temps {0} (χ²({1}) = {2}, {3}).",
                 tr("significative") if sig(p_int) else tr("non significative"), dfx, fmt(lr, 2), ap(p_int)), "apa")
    r.interp(tr("Avec plusieurs mesures dans le temps, le modèle mixte utilise toutes les observations disponibles et "
                "estime l'effet de l'intervention à chaque temps. La mesure finale ou l'ensemble du suivi doit être choisi "
                "comme critère principal avant l'analyse."), "learn")
    fig, ax = new_fig(6, 3.6)
    for i, v in enumerate([ref] + others):
        ax.plot(range(len(measures)), curves[vkey(v)], marker="o", color=PALETTE[i % 8], label=_lab(ds, arm, v))
    ax.set_xticks(range(len(measures)))
    ax.set_xticklabels(labels, rotation=15)
    ax.legend(frameon=False)
    ax.set_title(tr("Moyennes estimées par le modèle"))
    r.image(fig_png(fig), tr("Évolution du critère dans chaque bras"))
    return r


# ====================================================================== non-infériorité / équivalence
def noninferiority(ds, df, outcome, arm, control="", treatment="", margin=1.0, higher_better=True, kind="ni",
                   outcome_type="mean", event="1", conf=95):
    if not outcome:
        raise AnalysisError(tr("Sélectionnez le critère de jugement."))
    if margin <= 0:
        raise AnalysisError(tr("La marge doit être positive (exprimée dans l'unité du critère, ou en points de % pour une proportion)."))
    vals = _arm_values(ds, df, arm)
    if len(vals) < 2:
        raise AnalysisError(tr("Deux bras sont nécessaires."))
    c = _resolve_arm(ds, arm, control, vals)
    t = _resolve_arm(ds, arm, treatment, [v for v in vals if vkey(v) != vkey(c)])
    gc, gt = df[df[arm].map(vkey) == vkey(c)], df[df[arm].map(vkey) == vkey(t)]
    level = conf / 100 if kind == "ni" else 1 - 2 * (1 - conf / 100) / 2
    z = stats.norm.ppf(1 - (1 - level) / 2)
    r = Result(tr("Essais cliniques – Non-infériorité / équivalence"))
    r.text(trf("Critère : {0} ; contrôle : {1} ; intervention évaluée : {2} ; marge : {3}.", ds.label(outcome), _lab(ds, arm, c),
               _lab(ds, arm, t), fmt(margin, 2)))
    if outcome_type == "mean":
        need_numeric(ds, [outcome])
        xc, xt = num(gc, outcome).dropna(), num(gt, outcome).dropna()
        if len(xc) < 2 or len(xt) < 2:
            raise AnalysisError(tr("Chaque bras doit compter au moins 2 observations."))
        diff = xt.mean() - xc.mean()
        se = math.sqrt(xt.var(ddof=1) / len(xt) + xc.var(ddof=1) / len(xc))
        dfx = se ** 4 / ((xt.var(ddof=1) / len(xt)) ** 2 / (len(xt) - 1) + (xc.var(ddof=1) / len(xc)) ** 2 / (len(xc) - 1))
        crit = stats.t.ppf(1 - (1 - level) / 2, dfx)
        dist = stats.t(dfx)
        unit = ""
        desc = [[_lab(ds, arm, c), fint(len(xc)), fmt(xc.mean(), 2), fmt(xc.std(ddof=1), 2)],
                [_lab(ds, arm, t), fint(len(xt)), fmt(xt.mean(), 2), fmt(xt.std(ddof=1), 2)]]
        head = [tr("Bras"), "n", tr("Moyenne"), tr("Écart type")]
    else:
        ev = resolve_value(ds, outcome, event)
        yc, yt = _binary(gc, outcome, ev).dropna(), _binary(gt, outcome, ev).dropna()
        diff = 100 * (yt.mean() - yc.mean())
        se = 100 * math.sqrt(yt.mean() * (1 - yt.mean()) / len(yt) + yc.mean() * (1 - yc.mean()) / len(yc))
        crit, dist = z, stats.norm
        unit = tr(" points de %")
        desc = [[_lab(ds, arm, c), fint(len(yc)), fint(yc.sum()), pct(100 * yc.mean()) + _pc()],
                [_lab(ds, arm, t), fint(len(yt)), fint(yt.sum()), pct(100 * yt.mean()) + _pc()]]
        head = [tr("Bras"), "n", tr("Événements"), tr("Proportion")]
    lo, hi = diff - crit * se, diff + crit * se
    sign = 1 if higher_better else -1
    if kind == "ni":
        p_one = dist.sf((sign * diff + margin) / se) if se else np.nan
        ok = (lo > -margin) if higher_better else (hi < margin)
        verdict = tr("Non-infériorité démontrée") if ok else tr("Non-infériorité non démontrée")
        b_args = (fmt(100 * level, 0), fmt(lo if higher_better else hi, 2), fmt(-sign * margin, 2), unit)
        bound_txt = (trf("borne inférieure de l'IC {0} % = {1} ; marge = {2}{3}", *b_args) if higher_better else
                     trf("borne supérieure de l'IC {0} % = {1} ; marge = {2}{3}", *b_args))
        sup = (lo > 0) if higher_better else (hi < 0)
    else:
        p_low = dist.sf((diff + margin) / se) if se else np.nan
        p_high = dist.cdf((diff - margin) / se) if se else np.nan
        p_one = max(p_low, p_high)
        ok = lo > -margin and hi < margin
        verdict = tr("Équivalence démontrée") if ok else tr("Équivalence non démontrée")
        bound_txt = trf("IC {0} % [{1} ; {2}] comparé à ± {3}{4}", fmt(100 * level, 0), fmt(lo, 2), fmt(hi, 2), fmt(margin, 2), unit)
        sup = False
    r.table(tr("Description"), head, desc)
    r.table(tr("Comparaison à la marge"), [tr("Différence (intervention − contrôle)"), trf("IC {0} %", fmt(100 * level, 0)),
                                           tr("Marge"), tr("p unilatéral"), tr("Conclusion")],
            [[fmt(diff, 2) + unit, _fmt_ci(lo, hi), (("−" if higher_better else "+") if kind == "ni" else "±") + fmt(margin, 2), fp(p_one), verdict]],
            [tr("Non-infériorité : test unilatéral au seuil de 2,5 %, lu sur l'IC bilatéral à 95 %.") if kind == "ni" else
             tr("Équivalence : deux tests unilatéraux (TOST) au seuil de 5 %, lus sur l'IC à 90 %.")]
            + ([tr("Une valeur plus élevée du critère est meilleure.")] if higher_better else [tr("Une valeur plus faible du critère est meilleure.")]))
    r.interp(trf("{0} : {1}.", verdict, bound_txt))
    if sup:
        r.interp(tr("L'intervalle exclut aussi 0 du côté favorable : la supériorité peut être affirmée (le passage de la "
                    "non-infériorité à la supériorité est permis, pas l'inverse)."), "detail")
    r.interp(tr("Justifiez la marge avant l'essai (perte d'efficacité cliniquement acceptable). En non-infériorité, analysez en "
                "intention de traiter et per protocole : la conclusion doit tenir dans les deux."), "warn")
    r.interp(trf("La différence entre {0} et {1} était de {2}{3} (IC {4} % {5}) ; avec une marge de {6}, {7}.",
                 _lab(ds, arm, t), _lab(ds, arm, c), fmt(diff, 2), unit, fmt(100 * level, 0), _fmt_ci(lo, hi), fmt(margin, 2),
                 verdict.lower()), "apa")
    r.interp(tr("Un essai de non-infériorité cherche à montrer qu'une intervention (souvent moins coûteuse ou mieux tolérée) "
                "n'est pas pire que la référence au-delà d'une marge fixée. Un résultat non significatif d'un essai de "
                "supériorité ne prouve jamais l'équivalence."), "learn")
    fig, ax = new_fig(6, 2.4)
    ax.errorbar([diff], [0], xerr=[[diff - lo], [hi - diff]], fmt="o", color=PALETTE[0], capsize=6)
    ax.axvline(0, color="#888888", lw=1)
    for m in ([-sign * margin] if kind == "ni" else [-margin, margin]):
        ax.axvline(m, color=PALETTE[3], ls="--", lw=1.2)
    ax.set_yticks([])
    ax.set_xlabel(tr("Différence intervention − contrôle") + unit)
    ax.set_title(verdict)
    r.image(fig_png(fig), tr("Intervalle de confiance et marge (pointillés)"))
    return r


# ====================================================================== sous-groupes
def subgroups(ds, df, outcome, arm, subgroup_vars, reference="", outcome_type="mean", event="1"):
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    if not (outcome and subgroup_vars):
        raise AnalysisError(tr("Indiquez le critère et au moins une variable de sous-groupe."))
    vals = _arm_values(ds, df, arm)
    if len(vals) != 2:
        raise AnalysisError(tr("L'analyse en sous-groupes compare deux bras."))
    ref = _resolve_arm(ds, arm, reference, vals)
    other = [v for v in vals if vkey(v) != vkey(ref)][0]
    binary = outcome_type != "mean"
    if binary:
        y = _binary(df, outcome, resolve_value(ds, outcome, event))
    else:
        need_numeric(ds, [outcome])
        y = num(df, outcome)
    t = (df[arm].map(vkey) == vkey(other)).astype(float)
    t[df[arm].isna()] = np.nan

    def effect(mask):
        yy, tt = y[mask], t[mask]
        ok = yy.notna() & tt.notna()
        yy, tt = yy[ok], tt[ok]
        y1, y0 = yy[tt == 1], yy[tt == 0]
        if len(y1) < 2 or len(y0) < 2:
            return None
        if binary:
            d = y1.mean() - y0.mean()
            se = math.sqrt(y1.mean() * (1 - y1.mean()) / len(y1) + y0.mean() * (1 - y0.mean()) / len(y0))
            return 100 * d, 100 * se, len(yy)
        d = y1.mean() - y0.mean()
        return d, math.sqrt(y1.var(ddof=1) / len(y1) + y0.var(ddof=1) / len(y0)), len(yy)

    rows, plot = [], []
    overall = effect(pd.Series(True, index=df.index))
    if overall is None:
        raise AnalysisError(tr("Pas assez d'observations dans chaque bras."))
    plot.append((tr("Ensemble"), overall))
    rows.append([tr("Ensemble"), "", fint(overall[2]), fmt(overall[0], 2), _fmt_ci(overall[0] - 1.96 * overall[1], overall[0] + 1.96 * overall[1]), ""])
    flagged = []
    for sv in subgroup_vars:
        levels = sorted_values(df[sv])
        if len(levels) > 8:
            raise AnalysisError(trf("« {0} » a trop de modalités pour une analyse en sous-groupes (8 au maximum) : recodez-la.", sv))
        data = pd.DataFrame({"y": y, "t": t, "s": df[sv].map(vkey)}).dropna()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                if binary:
                    full = smf.glm("y ~ t * C(s)", data, family=sm.families.Binomial()).fit()
                    red = smf.glm("y ~ t + C(s)", data, family=sm.families.Binomial()).fit()
                    p_int = stats.chi2.sf(max(red.deviance - full.deviance, 0), full.df_model - red.df_model)
                else:
                    full = smf.ols("y ~ t * C(s)", data).fit()
                    red = smf.ols("y ~ t + C(s)", data).fit()
                    p_int = full.compare_f_test(red)[1]
            except (ValueError, np.linalg.LinAlgError):
                p_int = np.nan
        first = True
        for lv in levels:
            e = effect(df[sv].map(vkey) == vkey(lv))
            name = f"{ds.label(sv)} : {ds.value_label(sv, lv)}"
            if e is None:
                rows.append([ds.label(sv) if first else "", ds.value_label(sv, lv), "", tr("trop peu d'observations"), "", ""])
            else:
                rows.append([ds.label(sv) if first else "", ds.value_label(sv, lv), fint(e[2]), fmt(e[0], 2),
                             _fmt_ci(e[0] - 1.96 * e[1], e[0] + 1.96 * e[1]), fp(p_int) if first else ""])
                plot.append((name, e))
            first = False
        if sig(p_int):
            flagged.append((ds.label(sv), p_int))
    unit = tr(" (points de %)") if binary else ""
    r = Result(tr("Essais cliniques – Analyse en sous-groupes"))
    r.table(tr("Effet de l'intervention par sous-groupe"),
            [tr("Variable"), tr("Sous-groupe"), "N", tr("Différence") + unit, tr("IC 95 %"), tr("Sig. de l'interaction")], rows,
            [trf("Différence : {0} − {1}{2}.", _lab(ds, arm, other), _lab(ds, arm, ref), tr(" (différence de risques)") if binary else ""),
             tr("Sig. de l'interaction : la seule à interpréter ; elle teste si l'effet diffère entre sous-groupes.")])
    fig, ax = new_fig(6.4, 0.45 * len(plot) + 1.2)
    ys = list(range(len(plot)))[::-1]
    for yv, (name, (d, se, n)) in zip(ys, plot):
        ax.errorbar([d], [yv], xerr=[[1.96 * se], [1.96 * se]], fmt="s" if name != tr("Ensemble") else "D",
                    color=PALETTE[3] if name == tr("Ensemble") else PALETTE[0], capsize=3, ms=5)
    ax.axvline(0, color="#888888", lw=1)
    ax.axvline(overall[0], color=PALETTE[3], ls=":", lw=1)
    ax.set_yticks(ys)
    ax.set_yticklabels([p[0] for p in plot], fontsize=8)
    ax.set_xlabel(tr("Différence intervention − contrôle") + unit)
    r.image(fig_png(fig), tr("Graphique en forêt (forest plot)"))
    if flagged:
        r.interp(trf("L'effet varie selon : {0}. Considérez cette hétérogénéité comme une hypothèse à confirmer, sauf si le "
                     "sous-groupe était prévu au protocole avec une justification.", "; ".join(f"{n} ({ap(p)})" for n, p in flagged)))
    else:
        r.interp(tr("Aucune interaction significative : rien n'indique que l'effet de l'intervention diffère entre sous-groupes ; "
                    "l'effet global s'applique à tous."))
    r.interp(trf("Avec {0} test(s) d'interaction, au moins un résultat « significatif » peut survenir par hasard : ne concluez "
                 "pas à partir d'un sous-groupe isolé dont l'intervalle exclut 0.", len(subgroup_vars)), "warn")
    r.interp(tr("Une analyse en sous-groupes se lit avec le test d'interaction, pas en comparant les valeurs p de chaque "
                "sous-groupe. Le graphique en forêt montre si les intervalles se recouvrent autour de l'effet global."), "learn")
    return r


# ====================================================================== critère de survie
def survival(ds, df, time, event, arm, event_value="1", reference="", covariates=()):
    from statsmodels.duration.hazard_regression import PHReg
    from statsmodels.duration.survfunc import SurvfuncRight, survdiff
    if not (time and event):
        raise AnalysisError(tr("Indiquez la durée de suivi et la variable d'événement."))
    need_numeric(ds, [time])
    vals = _arm_values(ds, df, arm)
    ref = _resolve_arm(ds, arm, reference, vals)
    others = [v for v in vals if vkey(v) != vkey(ref)]
    ev = resolve_value(ds, event, event_value)
    data = pd.DataFrame({"time": num(df, time), "status": _binary(df, event, ev), "arm": df[arm].map(vkey)})
    for i, v in enumerate(others, 1):
        data[f"arm{i}"] = (data["arm"] == vkey(v)).astype(float)
    covs = [c for c in covariates if c not in (time, event, arm)]
    numc = _numeric_frame(ds, df, arm, [ref] + others, covs).drop(columns=[f"arm{i}" for i in range(1, len(others) + 1)])
    data = pd.concat([data, numc], axis=1)
    data = data[df[arm].notna()].dropna()
    if (data.time < 0).any():
        raise AnalysisError(tr("Les durées de suivi doivent être positives ou nulles."))
    if data.status.sum() < 2:
        raise AnalysisError(tr("Trop peu d'événements pour une analyse de survie."))
    r = Result(tr("Essais cliniques – Analyse de survie"))
    srows = []
    fig, ax = new_fig(6.4, 4)
    for i, v in enumerate([ref] + others):
        g = data[data.arm == vkey(v)]
        sf = SurvfuncRight(g.time.values, g.status.values)
        try:
            med = sf.quantile(0.5)
            mlo, mhi = sf.quantile_ci(0.5)
        except (ValueError, IndexError):
            med, mlo, mhi = np.nan, np.nan, np.nan
        srows.append([_lab(ds, arm, v), fint(len(g)), fint(g.status.sum()), fint(len(g) - g.status.sum()),
                      fmt(med, 1) if med is not None else tr("non atteinte"), _fmt_ci(mlo, mhi, 1)])
        xs = np.concatenate([[0], sf.surv_times])
        ys = np.concatenate([[1], sf.surv_prob])
        ax.step(xs, ys, where="post", color=PALETTE[i % 8], label=_lab(ds, arm, v))
        cens = g[g.status == 0].time.values
        if len(cens):
            ax.plot(cens, np.interp(cens, xs, ys, right=ys[-1]), "|", color=PALETTE[i % 8], ms=6)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel(ds.label(time))
    ax.set_ylabel(tr("Probabilité de rester sans événement"))
    ax.legend(frameon=False)
    r.table(tr("Résumé par bras"), [tr("Bras"), "N", tr("Événements"), tr("Censurés"), tr("Durée médiane"), tr("IC 95 %")], srows,
            [trf("Événement : {0} = {1}. Censuré : suivi terminé sans événement.", ds.label(event), ds.value_label(event, ev))])
    r.image(fig_png(fig), tr("Courbes de Kaplan-Meier (| = censure)"))
    chi, p_lr = survdiff(data.time.values, data.status.values, data.arm.values)
    cols = [f"arm{i}" for i in range(1, len(others) + 1)] + list(numc.columns)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = PHReg(data.time.values, data[cols].values, status=data.status.values, ties="efron")
        fit = model.fit()
    hrows = []
    for j, col in enumerate(cols):
        b, se = fit.params[j], fit.bse[j]
        name = f"{_lab(ds, arm, others[j])} / {_lab(ds, arm, ref)}" if j < len(others) else col.split("__")[0]
        if j >= len(others):
            base = col.split("__")[0]
            name = ds.label(base) + (f" ({col.split('__')[1]})" if "__" in col else "")
        hrows.append([name, fmt(math.exp(b), 2), _fmt_ci(math.exp(b - 1.96 * se), math.exp(b + 1.96 * se)), fp(fit.pvalues[j])])
    r.table(tr("Comparaison des courbes"), [tr("Test"), tr("Khi-carré"), tr("ddl"), "Sig."],
            [[tr("Log-rank"), fmt(chi, 3), fint(len(others)), fp(p_lr)]])
    r.table(tr("Modèle de Cox (rapports de risques instantanés)"), [tr("Terme"), "HR", tr("IC 95 %"), "Sig."], hrows,
            [tr("HR < 1 : l'événement survient moins vite que dans le bras de référence.")])
    ph_p = np.nan
    try:
        sch = fit.schoenfeld_residuals[:, 0]
        ok = ~np.isnan(sch)
        ph_p = stats.pearsonr(stats.rankdata(data.time.values[ok]), sch[ok])[1] if ok.sum() > 3 else np.nan
    except (AttributeError, ValueError, IndexError):
        ph_p = np.nan
    hr, lo, hi = math.exp(fit.params[0]), math.exp(fit.params[0] - 1.96 * fit.bse[0]), math.exp(fit.params[0] + 1.96 * fit.bse[0])
    if sig(p_lr):
        r.interp(trf("Les courbes de survie diffèrent (log-rank χ²({0}) = {1}, {2}) ; HR = {3} (IC 95 % {4}) pour {5} par rapport "
                     "à {6}.", len(others), fmt(chi, 2), ap(p_lr), fmt(hr, 2), _fmt_ci(lo, hi), q(_lab(ds, arm, others[0])),
                     q(_lab(ds, arm, ref))))
    else:
        r.interp(trf("Pas de différence significative entre les courbes (log-rank χ²({0}) = {1}, {2}) ; HR = {3} (IC 95 % {4}).",
                     len(others), fmt(chi, 2), ap(p_lr), fmt(hr, 2), _fmt_ci(lo, hi)))
    if sig(ph_p):
        r.interp(trf("Les résidus de Schoenfeld varient avec le temps ({0}) : l'hypothèse des risques proportionnels est douteuse "
                     "(le HR change au cours du suivi). Décrivez plutôt l'effet par période ou par la survie à des temps fixés.",
                     ap(ph_p)), "warn")
    r.interp(trf("Le délai jusqu'à l'événement différait{0} entre {1} et {2} (log-rank {3} ; HR = {4}, IC 95 % {5}).",
                 "" if sig(p_lr) else tr(" non significativement"), _lab(ds, arm, others[0]), _lab(ds, arm, ref), ap(p_lr),
                 fmt(hr, 2), _fmt_ci(lo, hi)), "apa")
    r.interp(tr("L'analyse de survie tient compte des participants « censurés » (suivi terminé sans événement) : on ne sait "
                "pas quand l'événement serait survenu, seulement qu'il n'avait pas eu lieu. Kaplan-Meier décrit, le log-rank "
                "compare, le modèle de Cox estime le rapport des risques instantanés (HR)."), "learn")
    return r
