"""OgmaLab – statistiques avancées (phase 2) : modèle linéaire général (ANOVA factorielle, ANCOVA, mesures répétées,
MANOVA), corrélations partielles, régressions logistiques (binaire, multinomiale, ordinale), fiabilité, analyse
factorielle, modèles mixtes, classifications (k-moyennes, hiérarchique) et analyse discriminante.

Mêmes conventions que quant_stats : chaque procédure reçoit (Dataset, DataFrame propre, options) et retourne un Result
avec tableaux, figures et éléments d'interprétation (« interp ») calculés à partir des valeurs exactes.
"""
from i18n import tr, trf  # noqa: E402,F401
import itertools
import math
import re
import warnings

import numpy as np
import pandas as pd
from scipy import linalg, stats

from quant_data import vkey
from quant_stats import (PALETTE, POSTHOCS, AnalysisError, Result, _size, ap, fig_png, fint, fmt, fp, fr,
                         isnum, need, need_numeric, new_fig, num, pct, posthoc_rows, q, sig, size_eta, size_r,
                         sorted_values)

__all__ = ["POSTHOCS"]

SS_NOTE = tr("Sommes des carrés de type III (comme SPSS) ; codage des facteurs par contrastes de somme.")


# ====================================================================== aides communes
def _meta(label, measure="scale", values=None, decimals=5):
    return {"type": "numeric", "label": label, "decimals": decimals, "measure": measure, "values": values or {},
            "missing": {"discrete": [], "range": None}, "width": 8}


def _cat(series):
    """Valeurs catégorielles → clés texte (NaN pour les manquants)."""
    def key(x):
        if x is None or (isinstance(x, float) and math.isnan(x)) or (isinstance(x, str) and not x.strip()):
            return np.nan
        return vkey(x)
    return series.map(key)


def _levels(df, var, present):
    """Niveaux d'un facteur dans l'ordre des valeurs (numérique puis alphabétique), limités aux niveaux présents."""
    order = [vkey(v) for v in sorted_values(df[var])]
    pres = set(present.dropna().unique())
    return [k for k in order if k in pres]


def _eta_p(ss, sse):
    return ss / (ss + sse) if (ss + sse) > 0 else np.nan


def _sum_coding(levels):
    """Matrice de contrastes de somme (k × (k-1)) : comme SPSS pour les sommes de carrés de type III."""
    k = len(levels)
    m = np.zeros((k, k - 1))
    for i in range(k - 1):
        m[i, i] = 1.0
    m[k - 1, :] = -1.0
    return m


def _factor_design(cats, levels_list):
    """Plan factoriel complet codé en contrastes de somme.

    cats : liste de Series (clés), levels_list : niveaux de chaque facteur.
    Retourne (D, termes) où termes = [(indices des facteurs, slice des colonnes)] ; la colonne 0 est la constante.
    """
    n = len(cats[0]) if cats else 0
    blocks = {}
    for i, (c, lv) in enumerate(zip(cats, levels_list)):
        codes = np.array([lv.index(x) for x in c])
        blocks[(i,)] = _sum_coding(lv)[codes]
    cols = [np.ones((n, 1))]
    terms = []
    pos = 1
    for size in range(1, len(cats) + 1):
        for combo in itertools.combinations(range(len(cats)), size):
            if size == 1:
                b = blocks[combo]
            else:
                b = blocks[(combo[0],)]
                for j in combo[1:]:
                    nb = blocks[(j,)]
                    b = np.einsum("ni,nj->nij", b, nb).reshape(n, -1)
                blocks[combo] = b
            cols.append(b)
            terms.append((combo, slice(pos, pos + b.shape[1])))
            pos += b.shape[1]
    return np.hstack(cols), terms


def _hyp_sscp(D, Y, rows):
    """Matrice SSCP d'hypothèse (type III) pour les coefficients `rows` du modèle multivarié Y = D B + E."""
    XtX_inv = linalg.pinv(D.T @ D)
    B = XtX_inv @ D.T @ Y
    L = np.zeros((len(rows), D.shape[1]))
    for i, rr in enumerate(rows):
        L[i, rr] = 1.0
    LB = L @ B
    mid = linalg.pinv(L @ XtX_inv @ L.T)
    return LB.T @ mid @ LB


def _resid_sscp(D, Y):
    B = linalg.pinv(D.T @ D) @ D.T @ Y
    R = Y - D @ B
    return R.T @ R


def multivariate_tests(H, E, df_h, df_e):
    """Pillai, Wilks, Hotelling-Lawley, Roy avec les approximations F de SPSS. Retourne une liste de dicts."""
    p = H.shape[0]
    try:
        lam = np.real(linalg.eigvals(linalg.solve(E, H)))
    except linalg.LinAlgError:
        lam = np.real(linalg.eigvals(linalg.pinv(E) @ H))
    lam = np.clip(np.sort(lam)[::-1], 0, None)
    s = min(p, df_h)
    lam = lam[:s]
    m = (abs(p - df_h) - 1) / 2
    nn = (df_e - p - 1) / 2
    out = []
    V = float(np.sum(lam / (1 + lam)))
    d1, d2 = s * (2 * m + s + 1), s * (2 * nn + s + 1)
    F = (d2 / d1) * V / (s - V) if s - V > 0 else np.nan
    out.append({"name": tr("Trace de Pillai"), "value": V, "F": F, "df1": d1, "df2": d2, "eta": V / s})
    W = float(np.prod(1 / (1 + lam)))
    t = math.sqrt((p * p * df_h * df_h - 4) / (p * p + df_h * df_h - 5)) if p * p + df_h * df_h - 5 > 0 else 1.0
    w = df_e + df_h - (p + df_h + 1) / 2
    d1 = p * df_h
    d2 = w * t - (p * df_h - 2) / 2
    F = (1 - W ** (1 / t)) / W ** (1 / t) * d2 / d1 if W > 0 else np.nan
    out.append({"name": tr("Lambda de Wilks"), "value": W, "F": F, "df1": d1, "df2": d2, "eta": 1 - W ** (1 / s)})
    T = float(np.sum(lam))
    d1, d2 = s * (2 * m + s + 1), 2 * (s * nn + 1)
    F = d2 * T / (s * s * (2 * m + s + 1)) if s else np.nan
    out.append({"name": tr("Trace de Hotelling"), "value": T, "F": F, "df1": d1, "df2": d2, "eta": (T / s) / (T / s + 1)})
    theta = float(lam[0]) if len(lam) else 0.0
    rr = max(p, df_h)
    d1, d2 = rr, df_e - rr + df_h
    F = theta * d2 / d1 if d1 else np.nan
    out.append({"name": tr("Plus grande racine de Roy"), "value": theta, "F": F, "df1": d1, "df2": d2,
                "eta": theta / (1 + theta)})
    for o in out:
        o["df1"], o["df2"] = float(o["df1"]), float(o["df2"])
        o["p"] = float(stats.f.sf(o["F"], o["df1"], o["df2"])) if isnum(o["F"]) and o["df2"] > 0 else np.nan
    return out


def _mv_rows(effect, tests):
    rows = []
    for i, t in enumerate(tests):
        rows.append([effect if i == 0 else "", t["name"], fmt(t["value"], 3), fmt(t["F"], 3), fmt(t["df1"], 3),
                     fmt(t["df2"], 3), fp(t["p"]), fmt(t["eta"], 3)])
    return rows


MV_COLS = [tr("Effet"), "", tr("Valeur"), "F", tr("ddl de l'hypothèse"), tr("ddl de l'erreur"), tr("Sig."), tr("Êta carré partiel")]


def levene_cells(y, cells):
    """Test de Levene (centré sur la moyenne) entre les cellules d'un plan."""
    groups = [y[cells == c] for c in pd.unique(cells)]
    groups = [g for g in groups if len(g) > 0]
    if len(groups) < 2 or any(len(g) < 2 for g in groups):
        return np.nan, np.nan, np.nan, np.nan
    res = stats.levene(*groups, center="mean")
    n = sum(len(g) for g in groups)
    return float(res.statistic), len(groups) - 1, n - len(groups), float(res.pvalue)


def box_m(Y, groups):
    """Test M de Box d'égalité des matrices de covariance (approximation F). Retourne (M, F, df1, df2, p)."""
    labs = [g for g in pd.unique(groups)]
    p = Y.shape[1]
    mats, ns = [], []
    for g in labs:
        Yg = Y[groups == g]
        if len(Yg) <= p:
            return (np.nan,) * 5
        mats.append(np.cov(Yg, rowvar=False))
        ns.append(len(Yg))
    k, N = len(labs), sum(ns)
    if k < 2:
        return (np.nan,) * 5
    Sp = sum((n - 1) * S for n, S in zip(ns, mats)) / (N - k)
    try:
        M = (N - k) * math.log(linalg.det(Sp)) - sum((n - 1) * math.log(linalg.det(S)) for n, S in zip(ns, mats))
    except ValueError:
        return (np.nan,) * 5
    c1 = (sum(1 / (n - 1) for n in ns) - 1 / (N - k)) * (2 * p * p + 3 * p - 1) / (6 * (p + 1) * (k - 1))
    c2 = (sum(1 / (n - 1) ** 2 for n in ns) - 1 / (N - k) ** 2) * (p - 1) * (p + 2) / (6 * (k - 1))
    df1 = (k - 1) * p * (p + 1) / 2
    if c2 - c1 * c1 > 0:
        df2 = (df1 + 2) / (c2 - c1 * c1)
        F = M * (1 - c1 - df1 / df2) / df1
    else:
        df2 = (df1 + 2) / (c1 * c1 - c2)
        b = df2 / (1 - c1 + 2 / df2)
        F = df2 * M / (df1 * (b - M))
    return M, F, df1, df2, float(stats.f.sf(F, df1, df2))


def _eff_label(ds, names, combo):
    return " × ".join(ds.label(names[i]) for i in combo)


def _significance_phrase(label, f_txt, p, eta, effect_kind=tr("effet principal")):
    if sig(p):
        txt = trf("{0} significatif de {1} ({2}, η²p = {3}, effet {4}).", effect_kind, q(label), f_txt, fr(eta), size_eta(eta))
        return txt[:1].upper() + txt[1:]
    return trf("Pas d'{0} significatif de {1} ({2}, η²p = {3}).", effect_kind, q(label), f_txt, fr(eta))


# ====================================================================== modèle linéaire général univarié
def _glm_fit(data, factors_cols, levels, cov_cols):
    """Ajuste y ~ facteurs (complet, contrastes de somme) + covariables. Retourne un dict de résultats."""
    y = data["_y"].values.astype(float)
    cats = [data[c] for c in factors_cols]
    if cats:
        D, terms = _factor_design(cats, levels)
    else:
        D, terms = np.ones((len(y), 1)), []
    cov_terms = []
    for c in cov_cols:
        D = np.hstack([D, data[[c]].values.astype(float)])
        cov_terms.append(((c,), slice(D.shape[1] - 1, D.shape[1])))
    n, k = D.shape
    rank = np.linalg.matrix_rank(D)
    XtX_inv = linalg.pinv(D.T @ D)
    beta = XtX_inv @ D.T @ y
    fitted = D @ beta
    resid = y - fitted
    sse = float(resid @ resid)
    dfe = n - rank
    mse = sse / dfe if dfe > 0 else np.nan

    def ss_of(sl):
        idx = list(range(sl.start, sl.stop))
        L = np.zeros((len(idx), k))
        for i, j in enumerate(idx):
            L[i, j] = 1
        Lb = L @ beta
        return float(Lb @ linalg.pinv(L @ XtX_inv @ L.T) @ Lb), len(idx)

    rows = []
    for combo, sl in terms:
        ss, d = ss_of(sl)
        rows.append({"combo": combo, "kind": "factor", "ss": ss, "df": d})
    for (c,), sl in cov_terms:
        ss, d = ss_of(sl)
        rows.append({"combo": c, "kind": "cov", "ss": ss, "df": d})
    ss_int, _ = ss_of(slice(0, 1))
    for rrow in rows + [{"ss": ss_int, "df": 1}]:
        rrow["ms"] = rrow["ss"] / rrow["df"]
        rrow["F"] = rrow["ms"] / mse if mse else np.nan
        rrow["p"] = float(stats.f.sf(rrow["F"], rrow["df"], dfe)) if dfe > 0 else np.nan
        rrow["eta"] = _eta_p(rrow["ss"], sse)
    intercept = {"ss": ss_int, "df": 1, "ms": ss_int, "F": ss_int / mse if mse else np.nan}
    intercept["p"] = float(stats.f.sf(intercept["F"], 1, dfe)) if dfe > 0 else np.nan
    intercept["eta"] = _eta_p(ss_int, sse)
    sst = float(((y - y.mean()) ** 2).sum())
    ssm = sst - sse
    dfm = rank - 1
    model = {"ss": ssm, "df": dfm, "ms": ssm / dfm if dfm else np.nan}
    model["F"] = model["ms"] / mse if mse and dfm else np.nan
    model["p"] = float(stats.f.sf(model["F"], dfm, dfe)) if dfm and dfe > 0 else np.nan
    model["eta"] = _eta_p(ssm, sse)
    cov_b = XtX_inv * mse
    return {"D": D, "beta": beta, "cov": cov_b, "terms": terms, "cov_terms": cov_terms, "rows": rows,
            "intercept": intercept, "model": model, "sse": sse, "dfe": dfe, "mse": mse, "sst": sst,
            "ss_total": float((y ** 2).sum()), "n": n, "resid": resid, "fitted": fitted, "r2": ssm / sst if sst else np.nan,
            "adj_r2": 1 - (sse / dfe) / (sst / (n - 1)) if dfe > 0 and sst else np.nan}


def _design_row(levels, combo_values, cov_means, terms_count_cov):
    """Ligne de plan (contrastes de somme) pour une combinaison de niveaux et des covariables à leur moyenne."""
    cats = [pd.Series([v]) for v in combo_values]
    D, _ = _factor_design(cats, levels) if cats else (np.ones((1, 1)), [])
    if terms_count_cov:
        D = np.hstack([D, np.array([cov_means])])
    return D[0]


def _emm(fit, levels, target, cov_means):
    """Moyennes marginales estimées (pondérations égales des autres facteurs, covariables à la moyenne)."""
    nf = len(levels)
    others = [i for i in range(nf) if i not in target]
    res = []
    tcrit = stats.t.ppf(0.975, fit["dfe"]) if fit["dfe"] > 0 else np.nan
    for combo in itertools.product(*[levels[i] for i in target]):
        rows = []
        for oc in itertools.product(*[levels[i] for i in others]) if others else [()]:
            vals = [None] * nf
            for i, v in zip(target, combo):
                vals[i] = v
            for i, v in zip(others, oc):
                vals[i] = v
            rows.append(_design_row(levels, vals, cov_means, len(cov_means)))
        L = np.mean(rows, axis=0)
        est = float(L @ fit["beta"])
        se = float(math.sqrt(max(L @ fit["cov"] @ L, 0)))
        res.append((combo, est, se, est - tcrit * se, est + tcrit * se))
    return res


def glm_univariate(ds, df, dependent, factors=(), covariates=(), descriptives_=True, homogeneity=True,
                   emmeans=True, posthocs=(), profile=True, save=()):
    if not dependent:
        raise AnalysisError(tr("Sélectionnez une variable dépendante."))
    factors, covariates = list(factors), list(covariates)
    if not factors and not covariates:
        raise AnalysisError(tr("Sélectionnez au moins un facteur fixe ou une covariable."))
    if len(factors) > 3:
        raise AnalysisError(tr("Trois facteurs fixes au maximum."))
    need_numeric(ds, [dependent] + covariates)
    title = "ANCOVA" if covariates and factors else (tr("ANOVA factorielle") if len(factors) > 1 else tr("Modèle linéaire général"))
    r = Result(tr("Modèle linéaire général – univarié"))
    data = pd.DataFrame({"_y": num(df, dependent)}, index=df.index)
    fcols, ccols = [], []
    for i, f in enumerate(factors):
        data[f"_f{i}"] = _cat(df[f])
        fcols.append(f"_f{i}")
    for j, c in enumerate(covariates):
        data[f"_c{j}"] = num(df, c)
        ccols.append(f"_c{j}")
    data = data.dropna()
    levels = [_levels(df, f, data[fc]) for f, fc in zip(factors, fcols)]
    for f, lv in zip(factors, levels):
        if len(lv) < 2:
            raise AnalysisError(trf("Le facteur « {0} » doit avoir au moins 2 niveaux avec des données.", ds.label(f)))
    if factors:
        cells = data[fcols].astype(str).agg(" | ".join, axis=1)
        n_cells_expected = int(np.prod([len(lv) for lv in levels]))
        if cells.nunique() < n_cells_expected:
            raise AnalysisError(tr("Certaines combinaisons de niveaux des facteurs n'ont aucune observation : le plan factoriel complet ne peut pas être estimé. Regroupez des modalités ou retirez un facteur."))
    else:
        cells = pd.Series("tous", index=data.index)
    if len(data) <= len(data.columns) + 2:
        raise AnalysisError(tr("Pas assez d'observations complètes pour estimer le modèle."))
    fit = _glm_fit(data, fcols, levels, ccols)
    names = factors
    lab = lambda combo: _eff_label(ds, names, combo)  # noqa: E731
    vlab = lambda i, k: ds.value_label(factors[i], k)  # noqa: E731
    r.heading(trf("{0} : {1}", title, ds.label(dependent)), 2)
    if factors:
        r.table(tr("Facteurs inter-sujets"), [tr("Facteur"), tr("Valeur"), tr("Étiquette"), "N"],
                [[ds.label(f) if j == 0 else "", k, vlab(i, k), fint((data[fcols[i]] == k).sum())]
                 for i, f in enumerate(factors) for j, k in enumerate(levels[i])])
    if descriptives_ and factors:
        rows = []
        for combo in itertools.product(*levels):
            mask = np.ones(len(data), bool)
            for fc, v in zip(fcols, combo):
                mask &= (data[fc] == v).values
            yy = data["_y"].values[mask]
            rows.append([vlab(i, v) for i, v in enumerate(combo)] +
                        [fmt(yy.mean(), 2) if len(yy) else "", fmt(yy.std(ddof=1), 3) if len(yy) > 1 else "",
                         fint(len(yy))])
        yy = data["_y"].values
        rows.append([tr("Total")] + [""] * (len(factors) - 1) + [fmt(yy.mean(), 2), fmt(yy.std(ddof=1), 3), fint(len(yy))])
        r.table(tr("Statistiques descriptives"), [ds.label(f) for f in factors] + [tr("Moyenne"), tr("Écart type"), "N"], rows,
                [trf("Variable dépendante : {0}.", ds.label(dependent))])
    lev = (np.nan,) * 4
    if factors:
        absres = np.abs(fit["resid"]) if covariates else np.abs(
            data["_y"].values - data.groupby(cells)["_y"].transform("mean").values)
        lev = _levene_from_abs(absres, cells.values)
        if homogeneity:
            r.table(tr("Test d'égalité des variances des erreurs de Levene"), ["F", tr("ddl1"), tr("ddl2"), tr("Sig.")],
                    [[fmt(lev[0], 3), fint(lev[1]), fint(lev[2]), fp(lev[3])]],
                    [tr("Teste l'hypothèse nulle selon laquelle la variance des erreurs de la variable dépendante est égale entre les groupes") + (tr(" (résidus du modèle avec covariables).") if covariates else ".")])
    rows = [[tr("Modèle corrigé"), fmt(fit["model"]["ss"], 3), fint(fit["model"]["df"]), fmt(fit["model"]["ms"], 3),
             fmt(fit["model"]["F"], 3), fp(fit["model"]["p"]), fmt(fit["model"]["eta"], 3)],
            [tr("Constante"), fmt(fit["intercept"]["ss"], 3), "1", fmt(fit["intercept"]["ms"], 3),
             fmt(fit["intercept"]["F"], 3), fp(fit["intercept"]["p"]), fmt(fit["intercept"]["eta"], 3)]]
    for rw in fit["rows"]:
        name = ds.label(covariates[ccols.index(rw["combo"])]) if rw["kind"] == "cov" else lab(rw["combo"])
        rw["label"] = name
    order = [rw for rw in fit["rows"] if rw["kind"] == "cov"] + [rw for rw in fit["rows"] if rw["kind"] == "factor"]
    for rw in order:
        rows.append([rw["label"], fmt(rw["ss"], 3), fint(rw["df"]), fmt(rw["ms"], 3), fmt(rw["F"], 3), fp(rw["p"]),
                     fmt(rw["eta"], 3)])
    rows += [[tr("Erreur"), fmt(fit["sse"], 3), fint(fit["dfe"]), fmt(fit["mse"], 3), "", "", ""],
             [tr("Total"), fmt(fit["ss_total"], 3), fint(fit["n"]), "", "", "", ""],
             [tr("Total corrigé"), fmt(fit["sst"], 3), fint(fit["n"] - 1), "", "", "", ""]]
    r.table(tr("Tests des effets inter-sujets"), [tr("Source"), tr("Somme des carrés de type III"), tr("ddl"), tr("Carré moyen"), "F",
                                              tr("Sig."), tr("Êta carré partiel")], rows,
            [trf("Variable dépendante : {0}.", ds.label(dependent)),
             trf("R² = {0} (R² ajusté = {1}).", fmt(fit['r2'], 3), fmt(fit['adj_r2'], 3)), SS_NOTE])
    cov_means = [float(data[c].mean()) for c in ccols]
    emm_res = {}
    if emmeans and factors:
        if covariates:
            r.text(tr("Les moyennes marginales estimées sont ajustées : covariables évaluées à ")
                   + ", ".join(f"{ds.label(c)} = {fmt(m, 2)}" for c, m in zip(covariates, cov_means)) + ".")
        targets = [(i,) for i in range(len(factors))]
        if len(factors) >= 2:
            targets.append((0, 1))
        for tg in targets:
            res = _emm(fit, levels, tg, cov_means)
            emm_res[tg] = res
            r.table(trf("Moyennes marginales estimées – {0}", lab(tg)),
                    [ds.label(factors[i]) for i in tg] + [tr("Moyenne"), tr("Erreur std."), tr("IC 95 % inférieur"),
                                                          tr("IC 95 % supérieur")],
                    [[vlab(i, v) for i, v in zip(tg, combo)] + [fmt(e, 3), fmt(s, 3), fmt(lo, 3), fmt(hi, 3)]
                     for combo, e, s, lo, hi in res])
    ph_results = []
    if posthocs and factors:
        if covariates:
            r.text(tr("Les tests post hoc ne sont pas disponibles avec des covariables (comme dans SPSS) : comparez les moyennes marginales estimées."))
        else:
            for i, f in enumerate(factors):
                if len(levels[i]) < 3:
                    continue
                groups = [data["_y"].values[(data[fcols[i]] == k).values] for k in levels[i]]
                labels = [vlab(i, k) for k in levels[i]]
                for method in posthocs:
                    rows_ph = posthoc_rows(groups, labels, method, fit["mse"], fit["dfe"])
                    ph_results.append((ds.label(f), method, rows_ph))
                    r.table(trf("Comparaisons multiples – {0} – {1}", ds.label(f), method),
                            [f"(I) {ds.label(f)}", f"(J) {ds.label(f)}", tr("Différence moyenne (I-J)"), tr("Erreur std."),
                             tr("Sig."), tr("IC 95 % inférieur"), tr("IC 95 % supérieur")], rows_ph,
                            [trf("Basé sur les moyennes observées ; le terme d'erreur est le carré moyen (erreur) = {0}.", fmt(fit['mse'], 3)), tr("* La différence moyenne est significative au niveau 0,05.")])
    slopes_p = np.nan
    if covariates and factors:
        slopes_p = _slopes_test(data, fcols, levels, ccols, fit)
        r.table(tr("Homogénéité des pentes de régression"), [tr("Test"), "F", tr("Sig.")],
                [[tr("Interactions facteurs × covariables"), fmt(slopes_p[0], 3), fp(slopes_p[1])]],
                [tr("Un résultat significatif indique que l'effet de la covariable diffère selon les groupes : l'ANCOVA classique n'est alors pas appropriée.")])
    if profile and factors:
        _profile_plot(r, ds, dependent, factors, levels, emm_res or {(i,): _emm(fit, levels, (i,), cov_means)
                                                                    for i in range(len(factors))}, fit, cov_means)
    if "pred" in save:
        r.new_columns.append((ds.unique_name("PRE_1"), pd.Series(fit["fitted"], index=data.index),
                              _meta(tr("Valeur prévue (MLG)"))))
    if "resid" in save:
        r.new_columns.append((ds.unique_name("RES_1"), pd.Series(fit["resid"], index=data.index),
                              _meta(tr("Résidu (MLG)"))))
    _interp_glm(r, ds, dependent, factors, covariates, levels, data, fit, lev, emm_res, ph_results, slopes_p)
    return r


def _levene_from_abs(absres, cells):
    groups = [absres[cells == c] for c in pd.unique(cells)]
    if len(groups) < 2 or any(len(g) < 2 for g in groups):
        return np.nan, np.nan, np.nan, np.nan
    res = stats.f_oneway(*groups)
    n = sum(len(g) for g in groups)
    return float(res.statistic), len(groups) - 1, n - len(groups), float(res.pvalue)


def _slopes_test(data, fcols, levels, ccols, fit):
    """F de comparaison entre le modèle ANCOVA et le modèle avec interactions facteurs × covariables."""
    D = fit["D"]
    extra = []
    for _, sl in fit["terms"]:
        for c in ccols:
            extra.append(D[:, sl] * data[[c]].values)
    D2 = np.hstack([D] + extra)
    y = data["_y"].values
    beta2 = linalg.lstsq(D2, y)[0]
    sse2 = float(((y - D2 @ beta2) ** 2).sum())
    df_extra = np.linalg.matrix_rank(D2) - np.linalg.matrix_rank(D)
    dfe2 = len(y) - np.linalg.matrix_rank(D2)
    if df_extra <= 0 or dfe2 <= 0:
        return (np.nan, np.nan)
    F = ((fit["sse"] - sse2) / df_extra) / (sse2 / dfe2)
    return (F, float(stats.f.sf(F, df_extra, dfe2)))


def _profile_plot(r, ds, dependent, factors, levels, emm_res, fit, cov_means):
    fig, ax = new_fig()
    if len(factors) == 1 or (0, 1) not in emm_res:
        res = emm_res[(0,)]
        xs = range(len(res))
        ax.errorbar(xs, [e for _, e, *_ in res], yerr=[e - lo for _, e, _, lo, _ in res], marker="o", capsize=4,
                    color=PALETTE[0])
        ax.set_xticks(list(xs), [ds.value_label(factors[0], c[0]) for c, *_ in res])
    else:
        res = emm_res[(0, 1)]
        for j, b in enumerate(levels[1]):
            pts = [(c[0], e, e - lo) for c, e, _, lo, _ in res if c[1] == b]
            xs = [levels[0].index(a) + (j - (len(levels[1]) - 1) / 2) * 0.05 for a, _, _ in pts]
            ax.errorbar(xs, [e for _, e, _ in pts], yerr=[h for _, _, h in pts], marker="o", capsize=3,
                        color=PALETTE[j % len(PALETTE)], label=ds.value_label(factors[1], b))
        ax.set_xticks(range(len(levels[0])), [ds.value_label(factors[0], a) for a in levels[0]])
        ax.legend(title=ds.label(factors[1]), frameon=False)
    ax.set_xlabel(ds.label(factors[0]))
    ax.set_ylabel(trf("Moyenne marginale estimée\n{0}", ds.label(dependent)))
    r.image(fig_png(fig), tr("Tracé de profil (moyennes marginales estimées, IC 95 %)"))


def _interp_glm(r, ds, dependent, factors, covariates, levels, data, fit, lev, emm_res, ph_results, slopes_p):
    dv = q(ds.label(dependent))
    dfe = fit["dfe"]
    f_txt = lambda rw: f"*F*({fint(rw['df'])}, {fint(dfe)}) = {fmt(rw['F'], 2)}, {ap(rw['p'])}"  # noqa: E731
    m = fit["model"]
    r.interp(trf("Le modèle complet explique {0} % de la variance de {1} (R² = {2}, R² ajusté = {3} ; {4}).", pct(100 * fit['r2']), dv, fr(fit['r2']), fr(fit['adj_r2']), f_txt(m)), "detail")
    inter_sig = []
    apa = []
    for rw in fit["rows"]:
        if rw["kind"] == "factor" and len(rw["combo"]) > 1:
            if sig(rw["p"]):
                inter_sig.append(rw)
                r.interp(trf("Interaction significative {0} ({1}, η²p = {2}, effet {3}) : l'effet d'un facteur sur {4} dépend du niveau de l'autre.", rw['label'], f_txt(rw), fr(rw['eta']), size_eta(rw['eta']), dv))
            else:
                r.interp(trf("Pas d'interaction significative {0} ({1}, η²p = {2}) : les effets des facteurs peuvent être lus séparément.", rw['label'], f_txt(rw), fr(rw['eta'])), "detail")
        elif rw["kind"] == "factor":
            r.interp(_significance_phrase(rw["label"], f_txt(rw), rw["p"], rw["eta"]))
        else:
            j = [f"_c{i}" for i in range(len(covariates))].index(rw["combo"])
            b = fit["beta"][fit["cov_terms"][j][1].start]
            if sig(rw["p"]):
                r.interp(trf("La covariable {0} est liée significativement à {1} ({2}, η²p = {3}) : une unité de plus correspond à {4} point(s) de {5}, à facteurs constants.", q(rw['label']), dv, f_txt(rw), fr(rw['eta']), fmt(b, 2), dv))
            else:
                r.interp(trf("La covariable {0} n'est pas liée significativement à {1} ({2}).", q(rw['label']), dv, f_txt(rw)),
                         "detail")
        apa.append(f"{rw['label']}, {f_txt(rw)}, η²p = {fr(rw['eta'])}")
    for (tg, res) in emm_res.items():
        if len(tg) == 1:
            best = max(res, key=lambda t: t[1])
            worst = min(res, key=lambda t: t[1])
            adj = tr("ajustée ") if covariates else ""
            r.interp(trf("{0} : moyenne {1}la plus élevée pour {2} ({3}), la plus basse pour {4} ({5}).", q(ds.label(factors[tg[0]])), adj, q(ds.value_label(factors[tg[0]], best[0][0])), fmt(best[1], 2), q(ds.value_label(factors[tg[0]], worst[0][0])), fmt(worst[1], 2)), "detail")
    if inter_sig and (0, 1) in emm_res:
        res = emm_res[(0, 1)]
        parts = []
        for b in levels[1]:
            sub = [(c[0], e) for c, e, *_ in res if c[1] == b]
            hi = max(sub, key=lambda t: t[1])
            lo = min(sub, key=lambda t: t[1])
            parts.append(trf("pour {0}, de {1} ({2}) à {3} ({4})", q(ds.value_label(factors[1], b)), fmt(lo[1], 2), ds.value_label(factors[0], lo[0]), fmt(hi[1], 2), ds.value_label(factors[0], hi[0])))
        r.interp(tr("Lecture de l'interaction (moyennes estimées de ") + ds.label(factors[0]) + tr(" selon ") +
                 ds.label(factors[1]) + ") : " + " ; ".join(parts) + tr(". Regardez le tracé de profil : des lignes non parallèles traduisent l'interaction."))
        r.interp(tr("Avec une interaction significative, les effets principaux sont des moyennes d'effets qui varient : interprétez d'abord l'interaction (effets simples), puis les effets principaux avec prudence."),
                 "warn")
    for fac, method, rows in ph_results:
        sigs, seen = [], set()
        for row in rows:
            key = frozenset((row[0], row[1]))
            if key in seen:
                continue
            seen.add(key)
            if row[2].endswith("*"):
                sigs.append(trf("{0} et {1} (*p* {2})", q(row[0]), q(row[1]), row[4] if row[4].startswith('<') else '= ' + row[4]))
        r.interp(trf("Post hoc {0} pour {1} : ", method, q(fac)) + (tr("différences significatives entre ") + " ; ".join(sigs)
                                                           if sigs else tr("aucune paire ne diffère significativement")) + ".",
                 "detail")
    if isnum(lev[3]):
        if sig(lev[3]):
            r.interp(trf("Le test de Levene est significatif ({0}) : les variances diffèrent entre les cellules. Avec des effectifs proches, le F reste assez robuste ; sinon, envisagez une transformation ou des erreurs robustes, et utilisez Games-Howell en post hoc.", ap(lev[3])), "warn")
        else:
            r.interp(trf("Levene non significatif ({0}) : l'homogénéité des variances est acceptable.", ap(lev[3])), "detail")
    if isinstance(slopes_p, tuple) and isnum(slopes_p[1]):
        if sig(slopes_p[1]):
            r.interp(trf("Les pentes de régression ne sont pas homogènes (*F* = {0}, {1}) : la covariable n'a pas le même effet dans tous les groupes. L'ANCOVA classique est discutable ; modélisez l'interaction facteur × covariable.", fmt(slopes_p[0], 2), ap(slopes_p[1])), "warn")
        else:
            r.interp(trf("Homogénéité des pentes respectée ({0}) : condition de l'ANCOVA satisfaite.", ap(slopes_p[1])),
                     "detail")
    counts = data.groupby([f"_f{i}" for i in range(len(factors))]).size() if factors else pd.Series([len(data)])
    if factors and counts.min() < 5:
        r.interp(trf("Certaines cellules comptent moins de 5 observations (minimum {0}) : estimations fragiles et puissance faible.", int(counts.min())), "warn")
    if factors and counts.max() > 1.5 * counts.min():
        r.interp(tr("Plan déséquilibré (effectifs différents selon les cellules) : les sommes de carrés de type III et les moyennes marginales estimées (non pondérées) sont la lecture recommandée."), "detail")
    kind = (tr("Une analyse de covariance (ANCOVA)") if covariates and factors else
            (tr("Une ANOVA factorielle") if len(factors) > 1 else tr("Une analyse de variance")))
    r.interp(trf("{0} a été réalisée sur {1}", kind, ds.label(dependent))
             + (trf(" avec {0} comme covariable(s)", ', '.join(ds.label(c) for c in covariates)) if covariates else "")
             + tr(". Résultats : ") + " ; ".join(apa) + ".", "apa")
    r.interp(tr("Dans un plan factoriel, chaque effet principal est testé en tenant compte des autres facteurs ; l'interaction indique si l'effet d'un facteur change selon l'autre. η²p (êta carré partiel) est la part de variance expliquée par l'effet une fois les autres effets retirés (repères : 0,01 petit ; 0,06 moyen ; 0,14 grand).") + (tr(" En ANCOVA, les moyennes « ajustées » sont celles qu'auraient les groupes s'ils avaient tous la même valeur moyenne de la covariable.") if covariates else ""), "learn")


# ====================================================================== mesures répétées (et plan mixte)
def _orth_contrasts(k):
    """Contrastes orthonormés (k × (k-1)), polynomiaux comme les contrastes par défaut de SPSS."""
    x = np.arange(k, dtype=float)
    V = np.vander(x - x.mean(), k, increasing=True)
    Q, _ = np.linalg.qr(V)
    C = Q[:, 1:]
    for j in range(C.shape[1]):
        if C[-1, j] < 0:
            C[:, j] = -C[:, j]
    return C


def _sphericity(S, n_err, k):
    """Mauchly (W, χ², ddl, p) et epsilons de Greenhouse-Geisser et borne inférieure."""
    p = k - 1
    tr = np.trace(S)
    gg = tr ** 2 / (p * np.trace(S @ S)) if p > 0 else 1.0
    lb = 1 / p if p > 0 else 1.0
    if p < 2:
        return {"W": 1.0, "chi2": np.nan, "df": 0, "p": np.nan, "gg": 1.0, "lb": 1.0}
    det = linalg.det(S)
    W = det / (tr / p) ** p if tr > 0 else np.nan
    dfm = p * (p + 1) / 2 - 1
    chi2 = -(n_err - (2 * p * p + p + 2) / (6 * p)) * math.log(W) if W and W > 0 else np.nan
    pv = float(stats.chi2.sf(chi2, dfm)) if isnum(chi2) else np.nan
    return {"W": W, "chi2": chi2, "df": dfm, "p": pv, "gg": gg, "lb": lb}


def repeated_anova(ds, df, levels_vars, factor_name="temps", between=None, descriptives_=True, pairwise=True,
                   simple_effects=False, profile=True):
    levels_vars = list(levels_vars)
    if len(levels_vars) < 2:
        raise AnalysisError(tr("Sélectionnez au moins deux variables : une par niveau du facteur intra-sujets (par exemple stress_pre et stress_post)."))
    need_numeric(ds, levels_vars)
    factor_name = (factor_name or "temps").strip() or "temps"
    r = Result(tr("ANOVA à mesures répétées"))
    data = pd.DataFrame({v: num(df, v) for v in levels_vars}, index=df.index)
    if between:
        data["_g"] = _cat(df[between])
    data = data.dropna()
    k = len(levels_vars)
    if between:
        glev = _levels(df, between, data["_g"])
        if len(glev) < 2:
            raise AnalysisError(tr("Le facteur inter-sujets doit avoir au moins 2 groupes avec des données complètes."))
        G = data["_g"].values
        D, terms = _factor_design([data["_g"]], [glev])
    else:
        glev, G = [], None
        D, terms = np.ones((len(data), 1)), []
    n, g = len(data), max(len(glev), 1)
    if n - g < k:
        raise AnalysisError(tr("Pas assez d'observations complètes pour ce nombre de mesures."))
    Y = data[levels_vars].values.astype(float)
    C = _orth_contrasts(k)
    Z = Y @ C
    E = _resid_sscp(D, Z)
    dfe_b = n - np.linalg.matrix_rank(D)
    effects = [(factor_name, _hyp_sscp(D, Z, [0]), k - 1, 1)]
    if between:
        rows_g = list(range(terms[0][1].start, terms[0][1].stop))
        effects.append((f"{factor_name} × {ds.label(between)}", _hyp_sscp(D, Z, rows_g), (k - 1) * (g - 1), g - 1))
    lv_labels = [ds.label(v) for v in levels_vars]
    r.heading(trf("Facteur intra-sujets « {0} » ({1} niveaux)", factor_name, k), 2)
    r.table(tr("Facteurs intra-sujets"), [factor_name, tr("Variable dépendante")],
            [[str(i + 1), f"{lv_labels[i]} [{v}]"] for i, v in enumerate(levels_vars)])
    if between:
        r.table(tr("Facteurs inter-sujets"), ["", tr("Valeur"), tr("Étiquette"), "N"],
                [[ds.label(between) if j == 0 else "", kk, ds.value_label(between, kk), fint((G == kk).sum())]
                 for j, kk in enumerate(glev)])
    if descriptives_:
        rows = []
        for i, v in enumerate(levels_vars):
            if between:
                for kk in glev:
                    x = Y[G == kk, i]
                    rows.append([lv_labels[i], ds.value_label(between, kk), fmt(x.mean(), 2), fmt(x.std(ddof=1), 3),
                                 fint(len(x))])
                rows.append([lv_labels[i], tr("Total"), fmt(Y[:, i].mean(), 2), fmt(Y[:, i].std(ddof=1), 3), fint(n)])
            else:
                rows.append([lv_labels[i], fmt(Y[:, i].mean(), 2), fmt(Y[:, i].std(ddof=1), 3), fint(n)])
        r.table(tr("Statistiques descriptives"),
                [""] + ([ds.label(between)] if between else []) + [tr("Moyenne"), tr("Écart type"), "N"], rows)
    sph = _sphericity(E / dfe_b, dfe_b, k)
    if k > 2:
        hf = (n * (k - 1) * sph["gg"] - 2) / ((k - 1) * (n - g - (k - 1) * sph["gg"]))
        sph["hf"] = min(1.0, hf)
    else:
        sph["hf"] = 1.0
    mv_rows, mv = [], {}
    for name, H, _, dfh_mv in effects:
        tests = multivariate_tests(H, E, dfh_mv, dfe_b)
        mv[name] = tests
        mv_rows += _mv_rows(name, tests)
    r.table(tr("Tests multivariés"), MV_COLS, mv_rows, [tr("Approche multivariée : ne suppose pas la sphéricité.")])
    if k > 2:
        r.table(tr("Test de sphéricité de Mauchly"),
                [tr("Effet intra-sujets"), tr("W de Mauchly"), tr("Khi-carré approx."), tr("ddl"), tr("Sig."), tr("Greenhouse-Geisser"),
                 tr("Huynh-Feldt"), tr("Borne inférieure")],
                [[factor_name, fmt(sph["W"], 3), fmt(sph["chi2"], 3), fint(sph["df"]), fp(sph["p"]), fmt(sph["gg"], 3),
                  fmt(sph["hf"], 3), fmt(sph["lb"], 3)]],
                [tr("Teste l'hypothèse nulle selon laquelle la matrice de covariance des variables transformées orthonormées est proportionnelle à une matrice identité."),
                 tr("Les epsilons servent à corriger les degrés de liberté des tests univariés.")])
    sse_w = float(np.trace(E))
    dfe_w = (k - 1) * dfe_b
    rows, uni = [], {}
    corrections = [(tr("Sphéricité supposée"), 1.0)]
    if k > 2:
        corrections += [(tr("Greenhouse-Geisser"), sph["gg"]), (tr("Huynh-Feldt"), sph["hf"]), (tr("Borne inférieure"), sph["lb"])]
    for name, H, dfh, _ in effects:
        ss = float(np.trace(H))
        uni[name] = {}
        for i, (cname, eps) in enumerate(corrections):
            d1, d2 = dfh * eps, dfe_w * eps
            F = (ss / dfh) / (sse_w / dfe_w)
            pv = float(stats.f.sf(F, d1, d2))
            uni[name][cname] = {"F": F, "df1": d1, "df2": d2, "p": pv, "eta": _eta_p(ss, sse_w)}
            rows.append([name if i == 0 else "", cname, fmt(ss, 3), fmt(d1, 3), fmt(ss / d1, 3), fmt(F, 3), fp(pv),
                         fmt(_eta_p(ss, sse_w), 3)])
    for i, (cname, eps) in enumerate(corrections):
        rows.append([trf("Erreur ({0})", factor_name) if i == 0 else "", cname, fmt(sse_w, 3), fmt(dfe_w * eps, 3),
                     fmt(sse_w / (dfe_w * eps), 3), "", "", ""])
    r.table(tr("Tests des effets intra-sujets"), [tr("Source"), "", tr("Somme des carrés de type III"), tr("ddl"), tr("Carré moyen"), "F",
                                              tr("Sig."), tr("Êta carré partiel")], rows)
    ysum = (Y.sum(axis=1) / math.sqrt(k))[:, None]
    Eb = float(_resid_sscp(D, ysum)[0, 0])
    mse_b = Eb / dfe_b
    ss_i = float(_hyp_sscp(D, ysum, [0])[0, 0])
    b_rows = [[tr("Constante"), fmt(ss_i, 3), "1", fmt(ss_i, 3), fmt(ss_i / mse_b, 3),
               fp(stats.f.sf(ss_i / mse_b, 1, dfe_b)), fmt(_eta_p(ss_i, Eb), 3)]]
    between_res = None
    if between:
        ss_g = float(_hyp_sscp(D, ysum, rows_g)[0, 0])
        Fg = (ss_g / (g - 1)) / mse_b
        pg_ = float(stats.f.sf(Fg, g - 1, dfe_b))
        between_res = {"F": Fg, "df1": g - 1, "df2": dfe_b, "p": pg_, "eta": _eta_p(ss_g, Eb)}
        b_rows.append([ds.label(between), fmt(ss_g, 3), fint(g - 1), fmt(ss_g / (g - 1), 3), fmt(Fg, 3), fp(pg_),
                       fmt(_eta_p(ss_g, Eb), 3)])
    b_rows.append([tr("Erreur"), fmt(Eb, 3), fint(dfe_b), fmt(mse_b, 3), "", "", ""])
    r.table(tr("Tests des effets inter-sujets"), [tr("Source"), tr("Somme des carrés de type III"), tr("ddl"), tr("Carré moyen"), "F",
                                              tr("Sig."), tr("Êta carré partiel")], b_rows, [SS_NOTE])
    lev_bad, box = [], None
    if between:
        lev_rows = []
        for i in range(k):
            res = levene_cells(Y[:, i], G)
            lev_rows.append([lv_labels[i], fmt(res[0], 3), fint(res[1]), fint(res[2]), fp(res[3])])
            if sig(res[3]):
                lev_bad.append(lv_labels[i])
        r.table(tr("Test d'égalité des variances des erreurs de Levene"), ["", "F", tr("ddl1"), tr("ddl2"), tr("Sig.")], lev_rows)
        box = box_m(Y, G)
        if isnum(box[0]):
            r.table(tr("Test M de Box d'égalité des matrices de covariance"), [tr("M de Box"), "F", tr("ddl1"), tr("ddl2"), tr("Sig.")],
                    [[fmt(box[0], 3), fmt(box[1], 3), fint(box[2]), fmt(box[3], 3), fp(box[4])]],
                    [tr("Sensible aux grands échantillons : on retient souvent un seuil de ,001.")])
    pair_res = []
    if pairwise:
        m_pairs = k * (k - 1) // 2
        rows = []
        tcrit = stats.t.ppf(1 - 0.05 / (2 * m_pairs), dfe_b)
        c00 = linalg.pinv(D.T @ D)[0, 0]
        for a, b in itertools.permutations(range(k), 2):
            dvec = Y[:, a] - Y[:, b]
            beta = linalg.lstsq(D, dvec)[0]
            res_ = dvec - D @ beta
            se = math.sqrt(float(res_ @ res_) / dfe_b * c00)
            t = beta[0] / se if se else np.nan
            pv = min(1.0, float(2 * stats.t.sf(abs(t), dfe_b)) * m_pairs)
            rows.append([lv_labels[a], lv_labels[b], fmt(beta[0], 3) + ("*" if pv < .05 else ""), fmt(se, 3), fp(pv),
                         fmt(beta[0] - tcrit * se, 3), fmt(beta[0] + tcrit * se, 3)])
            if a < b:
                pair_res.append((lv_labels[a], lv_labels[b], beta[0], pv))
        r.table(trf("Comparaisons par paires – {0}", factor_name),
                [f"(I) {factor_name}", f"(J) {factor_name}", tr("Différence moyenne (I-J)"), tr("Erreur std."), tr("Sig.ᵃ"),
                 tr("IC 95 % inférieurᵃ"), tr("IC 95 % supérieurᵃ")], rows,
                [tr("Basé sur les moyennes marginales estimées."), tr("* La différence moyenne est significative au niveau 0,05."),
                 tr("a. Ajustement des comparaisons multiples : Bonferroni.")])
    simple = []
    if between and simple_effects:
        rows = []
        m_pairs = k * (k - 1) // 2
        for kk in glev:
            Yg = Y[G == kk]
            for a, b in itertools.combinations(range(k), 2):
                dvec = Yg[:, a] - Yg[:, b]
                if len(dvec) < 2:
                    continue
                t, pv = stats.ttest_1samp(dvec, 0)
                pv = min(1.0, float(pv) * m_pairs)
                simple.append((ds.value_label(between, kk), lv_labels[a], lv_labels[b], dvec.mean(), pv))
                rows.append([ds.value_label(between, kk), lv_labels[a], lv_labels[b], fmt(dvec.mean(), 3),
                             fmt(t, 3), fint(len(dvec) - 1), fp(pv)])
        r.table(trf("Effets simples de « {0} » dans chaque groupe", factor_name),
                [ds.label(between), "(I)", "(J)", tr("Différence moyenne (I-J)"), "t", tr("ddl"), tr("Sig. (Bonferroni)")], rows)
    if profile:
        fig, ax = new_fig()
        xs = np.arange(k)
        if between:
            for j, kk in enumerate(glev):
                Yg = Y[G == kk]
                se = Yg.std(axis=0, ddof=1) / math.sqrt(len(Yg))
                ax.errorbar(xs + (j - (g - 1) / 2) * 0.04, Yg.mean(axis=0), yerr=1.96 * se, marker="o", capsize=3,
                            color=PALETTE[j % len(PALETTE)], label=ds.value_label(between, kk))
            ax.legend(title=ds.label(between), frameon=False)
        else:
            se = Y.std(axis=0, ddof=1) / math.sqrt(n)
            ax.errorbar(xs, Y.mean(axis=0), yerr=1.96 * se, marker="o", capsize=4, color=PALETTE[0])
        ax.set_xticks(xs, [str(v) for v in levels_vars])
        ax.set_xlabel(factor_name)
        ax.set_ylabel(tr("Moyenne (IC 95 %)"))
        r.image(fig_png(fig), trf("Tracé de profil – {0}", factor_name))
    _interp_rm(r, ds, factor_name, lv_labels, between, n, k, glev, sph, uni, mv, between_res, pair_res, box,
               lev_bad, simple, Y, G)
    return r


def _interp_rm(r, ds, fname, lv_labels, between, n, k, glev, sph, uni, mv, between_res, pair_res, box, lev_bad,
               simple, Y, G):
    use = tr("Sphéricité supposée")
    if k > 2 and sig(sph["p"]):
        use = tr("Greenhouse-Geisser") if sph["gg"] < 0.75 else tr("Huynh-Feldt")
        r.interp(trf("Le test de Mauchly est significatif (*W* = {0}, {1}) : la sphéricité n'est pas respectée. La lecture utilise la correction de {2} (ε = {3}).", fmt(sph['W'], 3), ap(sph['p']), use, fmt(sph['gg'] if use == 'Greenhouse-Geisser' else sph['hf'], 3)), "warn")
    elif k > 2:
        r.interp(trf("Mauchly non significatif ({0}) : la sphéricité est acceptable (ε de Greenhouse-Geisser = {1}).", ap(sph['p']), fmt(sph['gg'], 3)), "detail")
    else:
        r.interp(tr("Avec deux mesures seulement, la sphéricité est toujours respectée : aucune correction n'est nécessaire."), "detail")
    dec = 0 if use == tr("Sphéricité supposée") else 2

    def ftxt(d):
        return f"*F*({fmt(d['df1'], dec)}, {fmt(d['df2'], dec)}) = {fmt(d['F'], 2)}, {ap(d['p'])}"
    t = uni[fname][use]
    means = ", ".join(f"{lab} (*M* = {fmt(Y[:, i].mean(), 2)})" for i, lab in enumerate(lv_labels))
    if sig(t["p"]):
        r.interp(trf("Les moyennes changent significativement entre les mesures ({0}, η²p = {1}, effet {2}). Moyennes : {3}.", ftxt(t), fr(t['eta']), size_eta(t['eta']), means))
    else:
        r.interp(trf("Pas de changement significatif entre les mesures ({0}, η²p = {1}). Moyennes : {2}.", ftxt(t), fr(t['eta']), means))
    apa = [trf("effet de {0}, {1}, η²p = {2}", fname, ftxt(t), fr(t['eta']))]
    if pair_res:
        sigs = [trf("{0} et {1} (différence = {2}, {3})", a, b, fmt(d, 2), ap(p)) for a, b, d, p in pair_res if sig(p)]
        r.interp(tr("Comparaisons par paires (Bonferroni) : ") + (tr("différences significatives entre ") + " ; ".join(sigs)
                                                               if sigs else tr("aucune paire ne diffère significativement"))
                 + ".", "detail")
    if between:
        name_i = f"{fname} × {ds.label(between)}"
        ti = uni[name_i][use]
        if sig(ti["p"]):
            parts = []
            for kk in glev:
                Yg = Y[G == kk]
                parts.append(trf("{0} : de {1} à {2}", ds.value_label(between, kk), fmt(Yg[:, 0].mean(), 2), fmt(Yg[:, -1].mean(), 2)))
            r.interp(trf("Interaction significative {0} ({1}, η²p = {2}) : l'évolution diffère selon les groupes (", name_i, ftxt(ti), fr(ti['eta'])) + " ; ".join(parts) + tr("). C'est en général le résultat central d'un plan avant/après avec groupe contrôle."))
            r.interp(tr("Avec une interaction, décrivez les effets simples (évolution dans chaque groupe) plutôt que l'effet principal seul") + ("." if simple else tr(" : cochez « Effets simples » pour les tester.")),
                     "warn")
        else:
            r.interp(trf("Pas d'interaction {0} ({1}, η²p = {2}) : l'évolution est comparable dans tous les groupes.", name_i, ftxt(ti), fr(ti['eta'])))
        apa.append(trf("interaction {0}, {1}, η²p = {2}", name_i, ftxt(ti), fr(ti['eta'])))
        b = between_res
        txt = f"*F*({fint(b['df1'])}, {fint(b['df2'])}) = {fmt(b['F'], 2)}, {ap(b['p'])}"
        r.interp((tr("Effet principal significatif") if sig(b["p"]) else tr("Pas d'effet principal significatif"))
                 + trf(" de {0}, toutes mesures confondues ({1}, η²p = {2}).", q(ds.label(between)), txt, fr(b['eta'])), "detail")
        apa.append(trf("effet de {0}, {1}, η²p = {2}", ds.label(between), txt, fr(b['eta'])))
        for grp, a, bb, d, p in simple:
            if sig(p):
                r.interp(trf("Effet simple dans le groupe {0} : {1} vs {2}, différence = {3} ({4}, Bonferroni).", q(grp), a, bb, fmt(d, 2), ap(p)), "detail")
        if box is not None and isnum(box[4]) and box[4] < 0.001:
            r.interp(trf("Le test M de Box est significatif au seuil de ,001 ({0}) : les matrices de covariance diffèrent entre les groupes ; préférez la trace de Pillai (tests multivariés), plus robuste.", ap(box[4])), "warn")
        if lev_bad:
            r.interp(tr("Levene significatif pour : ") + ", ".join(lev_bad) + tr(" (variances inégales entre groupes)."), "warn")
    pil = mv[fname][0]
    r.interp(trf("Approche multivariée (sans hypothèse de sphéricité) : trace de Pillai = {0}, *F*({1}, {2}) = {3}, {4}.", fmt(pil['value'], 3), fmt(pil['df1'], 0), fmt(pil['df2'], 0), fmt(pil['F'], 2), ap(pil['p'])), "detail")
    if n < 20:
        r.interp(trf("Petit échantillon ({0} participant·es avec toutes les mesures) : vérifiez la normalité des différences ; le test de Friedman est une alternative.", n), "warn")
    corr_txt = "" if use == tr("Sphéricité supposée") else trf(" avec correction de {0}", use)
    r.interp(trf("Une ANOVA à mesures répétées{0}{1} a été réalisée : ", tr(" mixte") if between else '', corr_txt)
             + " ; ".join(apa) + ".", "apa")
    r.interp(tr("L'ANOVA à mesures répétées compare plusieurs mesures des mêmes personnes : les différences entre individus sont retirées de l'erreur, ce qui augmente la puissance. Sa condition propre est la sphéricité (variances des différences égales entre toutes les paires de mesures), vérifiée par Mauchly et corrigée par Greenhouse-Geisser ou Huynh-Feldt. Les participant·es avec une mesure manquante sont exclu·es ; un modèle mixte les conserve."), "learn")


# ====================================================================== MANOVA
def manova(ds, df, dependents, factors, descriptives_=True, homogeneity=True):
    dependents, factors = list(dependents), list(factors)
    need(dependents, 2, tr("variable dépendante"))
    need_numeric(ds, dependents)
    if not factors:
        raise AnalysisError(tr("Sélectionnez au moins un facteur fixe."))
    if len(factors) > 2:
        raise AnalysisError(tr("Deux facteurs fixes au maximum."))
    r = Result(tr("MANOVA (modèle linéaire général multivarié)"))
    data = pd.DataFrame({v: num(df, v) for v in dependents}, index=df.index)
    fcols = []
    for i, f in enumerate(factors):
        data[f"_f{i}"] = _cat(df[f])
        fcols.append(f"_f{i}")
    data = data.dropna()
    levels = [_levels(df, f, data[fc]) for f, fc in zip(factors, fcols)]
    for f, lv in zip(factors, levels):
        if len(lv) < 2:
            raise AnalysisError(trf("Le facteur « {0} » doit avoir au moins 2 niveaux avec des données.", ds.label(f)))
    cells = data[fcols].astype(str).agg(" | ".join, axis=1)
    if cells.nunique() < int(np.prod([len(lv) for lv in levels])):
        raise AnalysisError(tr("Certaines combinaisons de niveaux n'ont aucune observation : plan incomplet."))
    D, terms = _factor_design([data[c] for c in fcols], levels)
    Y = data[dependents].values.astype(float)
    n, p = Y.shape
    dfe = n - np.linalg.matrix_rank(D)
    if dfe < p:
        raise AnalysisError(tr("Pas assez d'observations pour le nombre de variables dépendantes."))
    E = _resid_sscp(D, Y)
    if descriptives_:
        rows = []
        for v in dependents:
            for combo in itertools.product(*levels):
                mask = np.ones(n, bool)
                for fc, val in zip(fcols, combo):
                    mask &= (data[fc] == val).values
                x = data[v].values[mask]
                rows.append([ds.label(v)] + [ds.value_label(f, val) for f, val in zip(factors, combo)] +
                            [fmt(x.mean(), 2), fmt(x.std(ddof=1), 3), fint(len(x))])
        r.table(tr("Statistiques descriptives"), [tr("Variable")] + [ds.label(f) for f in factors] +
                [tr("Moyenne"), tr("Écart type"), "N"], rows)
    box = box_m(Y, cells.values)
    if homogeneity and isnum(box[0]):
        r.table(tr("Test M de Box d'égalité des matrices de covariance"), [tr("M de Box"), "F", tr("ddl1"), tr("ddl2"), tr("Sig.")],
                [[fmt(box[0], 3), fmt(box[1], 3), fint(box[2]), fmt(box[3], 3), fp(box[4])]],
                [tr("On retient souvent un seuil de ,001 pour ce test très sensible.")])
    mv_rows, mv = [], {}
    mv_rows += _mv_rows(tr("Constante"), multivariate_tests(_hyp_sscp(D, Y, [0]), E, 1, dfe))
    for combo, sl in terms:
        H = _hyp_sscp(D, Y, list(range(sl.start, sl.stop)))
        tests = multivariate_tests(H, E, sl.stop - sl.start, dfe)
        name = _eff_label(ds, factors, combo)
        mv[name] = tests
        mv_rows += _mv_rows(name, tests)
    r.table(tr("Tests multivariés"), MV_COLS, mv_rows, [SS_NOTE])
    if homogeneity:
        lev_rows = []
        for v in dependents:
            res = levene_cells(data[v].values, cells.values)
            lev_rows.append([ds.label(v), fmt(res[0], 3), fint(res[1]), fint(res[2]), fp(res[3])])
        r.table(tr("Test d'égalité des variances des erreurs de Levene"), ["", "F", tr("ddl1"), tr("ddl2"), tr("Sig.")], lev_rows)
    uni_rows, uni = [], {}
    for v in dependents:
        d = data[[v] + fcols].rename(columns={v: "_y"})
        fit = _glm_fit(d, fcols, levels, [])
        for rw in fit["rows"]:
            name = _eff_label(ds, factors, rw["combo"])
            uni.setdefault(name, []).append((ds.label(v), rw))
            uni_rows.append([name, ds.label(v), fmt(rw["ss"], 3), fint(rw["df"]), fmt(rw["ms"], 3), fmt(rw["F"], 3),
                             fp(rw["p"]), fmt(rw["eta"], 3)])
    r.table(tr("Tests des effets inter-sujets (analyses univariées de suivi)"),
            [tr("Source"), tr("Variable dépendante"), tr("Somme des carrés de type III"), tr("ddl"), tr("Carré moyen"), "F", tr("Sig."),
             tr("Êta carré partiel")], uni_rows,
            [trf("Avec {0} variables, un seuil corrigé de Bonferroni serait α = {1}.", len(dependents), fmt(0.05 / len(dependents), 4))])
    _interp_manova(r, ds, dependents, mv, uni, box, cells)
    return r


def _interp_manova(r, ds, dependents, mv, uni, box, cells):
    use_pillai = isnum(box[4]) and box[4] < 0.001
    apa = []
    alpha_b = 0.05 / len(dependents)
    for name, tests in mv.items():
        t = tests[0] if use_pillai else tests[1]
        stat = trf("trace de Pillai = {0}", fmt(t['value'], 3)) if use_pillai else trf("Λ de Wilks = {0}", fmt(t['value'], 3))
        txt = (f"{stat}, *F*({fmt(t['df1'], 0)}, {fmt(t['df2'], 0)}) = {fmt(t['F'], 2)}, {ap(t['p'])}, "
               f"η²p = {fr(t['eta'])}")
        if sig(t["p"]):
            r.interp(trf("Effet multivarié significatif de {0} sur l'ensemble des variables dépendantes ({1}).", q(name), txt))
            follow = [f"{dv} ({ap(rw['p'])}, η²p = {fr(rw['eta'])})" for dv, rw in uni.get(name, [])
                      if rw["p"] < alpha_b]
            r.interp(trf("Analyses univariées de suivi pour {0} (seuil de Bonferroni {1}) : ", q(name), fmt(alpha_b, 4))
                     + (tr("effet sur ") + " ; ".join(follow) if follow else tr("aucune variable prise seule n'atteint le seuil corrigé ; l'effet tient à la combinaison des variables")) + ".", "detail")
        else:
            r.interp(trf("Pas d'effet multivarié significatif de {0} ({1}) : les tests univariés de suivi ne doivent pas être interprétés pour cet effet.", q(name), txt))
        apa.append(trf("{0} : {1}", name, txt))
    if use_pillai:
        r.interp(trf("Le test M de Box est significatif ({0}) : les matrices de covariance diffèrent ; la lecture utilise la trace de Pillai, la plus robuste.", ap(box[4])), "warn")
    elif isnum(box[4]):
        r.interp(trf("Test M de Box non significatif au seuil de ,001 ({0}) : le Λ de Wilks peut être lu.", ap(box[4])),
                 "detail")
    if cells.value_counts().min() <= len(dependents):
        r.interp(tr("Certaines cellules ont moins d'observations que de variables dépendantes : la MANOVA est peu fiable."),
                 "warn")
    r.interp(tr("Une MANOVA a été réalisée sur ") + ", ".join(ds.label(v) for v in dependents) + ". " + " ; ".join(apa)
             + ".", "apa")
    r.interp(tr("La MANOVA teste l'effet des facteurs sur une combinaison de plusieurs variables dépendantes liées, en contrôlant le risque d'erreur de type I. Si l'effet multivarié est significatif, on examine les ANOVA de suivi (avec correction) ou une analyse discriminante pour savoir quelles variables portent l'effet. Les variables dépendantes devraient être modérément corrélées (ni indépendantes, ni redondantes)."),
             "learn")


# ====================================================================== corrélations partielles
def _stars(p):
    if not isnum(p):
        return ""
    return "**" if p < .01 else ("*" if p < .05 else "")


def partial_correlations(ds, df, variables, controls, two_tailed=True, zero_order=False):
    variables, controls = list(variables), list(controls)
    need(variables, 2)
    if not controls:
        raise AnalysisError(tr("Sélectionnez au moins une variable de contrôle."))
    if set(variables) & set(controls):
        raise AnalysisError(tr("Une variable ne peut pas être à la fois analysée et contrôlée."))
    need_numeric(ds, variables + controls)
    r = Result(tr("Corrélations partielles"))
    data = pd.DataFrame({c: num(df, c) for c in variables + controls}, index=df.index).dropna()
    n, kc = len(data), len(controls)
    dfree = n - 2 - kc
    if dfree < 1:
        raise AnalysisError(tr("Pas assez d'observations complètes."))
    Xc = np.column_stack([np.ones(n), data[controls].values])
    res = {}
    for v in variables:
        y = data[v].values
        res[v] = y - Xc @ linalg.lstsq(Xc, y)[0]
    if zero_order:
        allv = variables + controls
        cm = data[allv].corr()
        r.table(tr("Corrélations d'ordre zéro (sans contrôle)"), [""] + [ds.label(c) for c in allv],
                [[ds.label(a)] + [fmt(cm.loc[a, b], 3) for b in allv] for a in allv], [f"N = {n}."])
    rows, pairs = [], []
    side = tr("bilatérale") if two_tailed else tr("unilatérale")
    for a in variables:
        line_r, line_p, line_d = [ds.label(a), tr("Corrélation")], ["", trf("Sig. ({0})", side)], ["", tr("ddl")]
        for b in variables:
            if a == b:
                line_r.append("1,000")
                line_p.append("")
                line_d.append("0")
                continue
            rr = float(np.corrcoef(res[a], res[b])[0, 1])
            t = rr * math.sqrt(dfree / max(1 - rr * rr, 1e-15))
            pv = min(1.0, float(stats.t.sf(abs(t), dfree)) * (2 if two_tailed else 1))
            line_r.append(fmt(rr, 3) + _stars(pv))
            line_p.append(fp(pv))
            line_d.append(fint(dfree))
            if variables.index(a) < variables.index(b):
                pairs.append((a, b, rr, pv, float(data[[a, b]].corr().iloc[0, 1])))
        rows += [line_r, line_p, line_d]
    r.table(tr("Corrélations partielles"), ["", ""] + [ds.label(v) for v in variables], rows,
            [tr("Variables de contrôle : ") + ", ".join(ds.label(c) for c in controls) + ".", "* p < ,05 ; ** p < ,01."])
    ctrl = ", ".join(q(ds.label(c)) for c in controls)
    for a, b, rr, pv, r0 in sorted(pairs, key=lambda t: -abs(t[2]))[:10]:
        txt = f"*r*({fint(dfree)}) = {fr(rr)}, {ap(pv)}"
        if abs(r0) - abs(rr) > 0.1:
            change = trf(" La corrélation simple était {0} : une part de la relation passe par {1}.", fr(r0), ctrl)
        elif abs(rr) - abs(r0) > 0.1:
            change = trf(" Elle est plus forte qu'en corrélation simple ({0}) : effet de suppression.", fr(r0))
        else:
            change = trf(" Proche de la corrélation simple ({0}) : {1} explique peu cette relation.", fr(r0), ctrl)
        if sig(pv):
            r.interp(trf("En contrôlant {0}, {1} et {2} restent liés ({3}, relation {4} {5}).{6}", ctrl, q(ds.label(a)), q(ds.label(b)), txt, size_r(rr), tr("positive") if rr > 0 else tr("négative"), change))
        else:
            r.interp(trf("En contrôlant {0}, pas de lien significatif entre {1} et {2} ({3}).{4}", ctrl, q(ds.label(a)), q(ds.label(b)), txt, change))
        r.interp(trf("En contrôlant {0}, la corrélation partielle entre {1} et {2} était {3}.", ', '.join(ds.label(c) for c in controls), ds.label(a), ds.label(b), txt), "apa")
    if len(pairs) > 3:
        r.interp(trf("{0} corrélations testées : le risque de faux positif augmente avec le nombre de tests.", len(pairs)),
                 "warn")
    r.interp(tr("La corrélation partielle mesure le lien entre deux variables une fois retiré ce que chacune partage avec les variables de contrôle. La comparer à la corrélation simple (cochez « Corrélations d'ordre zéro ») montre combien la relation dépend des variables contrôlées. Elle ne prouve pas la causalité."),
             "learn")
    return r


# ====================================================================== régressions logistiques : aides
def _predictor_frame(ds, df, predictors, categorical, ref_last=True):
    """Construit la matrice des prédicteurs (indicatrices pour les variables catégorielles).

    Retourne (X, termes, codages) : X a des colonnes lisibles, termes = {variable: [colonnes]},
    codages = [(variable, niveau, étiquette, est_référence)].
    """
    categorical = set(categorical)
    for v in predictors:
        if ds.var(v)["type"] != "numeric":
            categorical.add(v)
    cols, terms, coding = {}, {}, []
    for v in predictors:
        if v in categorical:
            keys = _cat(df[v])
            lev = _levels(df, v, keys)
            if len(lev) < 2:
                raise AnalysisError(trf("La variable catégorielle « {0} » n'a qu'une modalité avec des données.", ds.label(v)))
            ref = lev[-1] if ref_last else lev[0]
            terms[v] = []
            for k in lev:
                coding.append((v, k, ds.value_label(v, k), k == ref))
                if k == ref:
                    continue
                name = f"{ds.label(v)} ({ds.value_label(v, k)})"
                cols[name] = np.where(keys.isna(), np.nan, (keys == k).astype(float))
                terms[v].append(name)
        else:
            name = ds.label(v)
            cols[name] = num(df, v).values
            terms[v] = [name]
    X = pd.DataFrame(cols, index=df.index)
    return X, terms, coding


def _coding_table(r, ds, coding):
    if not coding:
        return
    rows = []
    for v, k, lab, is_ref in coding:
        rows.append([ds.label(v), lab, tr("référence") if is_ref else tr("indicatrice")])
    r.table(tr("Codage des variables catégorielles"), [tr("Variable"), tr("Modalité"), tr("Codage")], rows,
            [tr("Chaque modalité non de référence reçoit une indicatrice (0/1) ; ses coefficients se lisent par rapport à la modalité de référence.")])


def _fit_logit(y, X):
    import statsmodels.api as sm
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            res = sm.Logit(y, sm.add_constant(X, has_constant="add")).fit(disp=0, method="newton", maxiter=200)
        except Exception as e:  # séparation parfaite, matrice singulière
            raise AnalysisError(tr("Le modèle logistique ne peut pas être estimé : ") + _logit_error(e)) from e
    return res


def _logit_error(e):
    txt = str(e)
    if "separation" in txt.lower():
        return (tr("séparation complète (un prédicteur prédit parfaitement le résultat). Retirez ce prédicteur ou regroupez des modalités."))
    if "singular" in txt.lower():
        return tr("prédicteurs redondants (colinéarité parfaite). Retirez une des variables liées.")
    return txt


def _ll_null_binary(y):
    p = y.mean()
    if p in (0, 1):
        return 0.0
    return float(len(y) * (p * math.log(p) + (1 - p) * math.log(1 - p)))


def _ll_null_multi(codes):
    counts = pd.Series(codes).value_counts().values.astype(float)
    n = counts.sum()
    return float((counts * np.log(counts / n)).sum())


def _pseudo_r2(ll0, ll1, n):
    cs = 1 - math.exp(2 * (ll0 - ll1) / n)
    mx = 1 - math.exp(2 * ll0 / n)
    return cs, cs / mx if mx > 0 else np.nan, 1 - ll1 / ll0 if ll0 else np.nan


def hosmer_lemeshow(y, p, groups=10):
    order = np.argsort(p, kind="mergesort")
    ys, ps = y[order], p[order]
    n = len(y)
    uniq, idx_start, counts = np.unique(ps, return_index=True, return_counts=True)
    cum_before = np.concatenate([[0], np.cumsum(counts)[:-1]])
    gid_unique = np.minimum((cum_before + counts / 2) // (n / groups), groups - 1).astype(int)
    gid = np.repeat(gid_unique, counts)
    chi2, rows, used = 0.0, [], 0
    for gidx in np.unique(gid):
        m = gid == gidx
        ng = m.sum()
        o1, e1 = ys[m].sum(), ps[m].sum()
        o0, e0 = ng - o1, ng - e1
        rows.append((ng, o0, e0, o1, e1))
        if e1 > 0 and e0 > 0:
            chi2 += (o1 - e1) ** 2 / e1 + (o0 - e0) ** 2 / e0
        used += 1
    df_ = used - 2
    return chi2, df_, float(stats.chi2.sf(chi2, df_)) if df_ > 0 else np.nan, rows


def _wald_rows(res, names, ci=True, conf=0.95):
    z = stats.norm.ppf(0.5 + conf / 2)
    rows = []
    for c in names:
        b, se = float(res.params[c]), float(res.bse[c])
        w = (b / se) ** 2 if se else np.nan
        pv = float(stats.chi2.sf(w, 1)) if isnum(w) else np.nan
        line = [tr("Constante") if c == "const" else c, fmt(b, 3), fmt(se, 3), fmt(w, 3), "1", fp(pv), fmt(math.exp(b), 3)
                if b < 700 else "∞"]
        if ci:
            line += ["", ""] if c == "const" else [fmt(math.exp(b - z * se), 3), fmt(math.exp(b + z * se), 3)]
        rows.append(line)
    return rows


def _term_wald(res, cols):
    """Test de Wald global d'une variable catégorielle (plusieurs indicatrices)."""
    names = list(res.params.index)
    R = np.zeros((len(cols), len(names)))
    for i, c in enumerate(cols):
        R[i, names.index(c)] = 1
    b = R @ res.params.values
    V = R @ res.cov_params().values @ R.T
    w = float(b @ linalg.pinv(V) @ b)
    return w, len(cols), float(stats.chi2.sf(w, len(cols)))


def _or_phrase(b, lab, outcome):
    orr = math.exp(b)
    if orr >= 1:
        change = trf("multiplie la cote de {0} par {1} (+{2} %)", outcome, fmt(orr, 2), pct(100 * (orr - 1)))
    else:
        change = trf("multiplie la cote de {0} par {1} (−{2} %)", outcome, fmt(orr, 2), pct(100 * (1 - orr)))
    return trf("{0} : chaque unité de plus {1}", lab, change)


# ====================================================================== régression logistique binaire
def logistic_binary(ds, df, dependent, predictors, categorical=(), method=tr("Entrée"), pin=0.05, pout=0.10, cut=0.5,
                    ci=True, hosmer=True, ref_last=True, save=()):
    predictors = list(predictors)
    if not dependent or not predictors:
        raise AnalysisError(tr("Sélectionnez une variable dépendante (binaire) et au moins une covariable."))
    if dependent in predictors:
        raise AnalysisError(tr("La variable dépendante ne peut pas être aussi une covariable."))
    need_numeric(ds, [p for p in predictors if p not in categorical and ds.var(p)["type"] == "numeric"])
    r = Result(tr("Régression logistique binaire"))
    yk = _cat(df[dependent])
    X, terms, coding = _predictor_frame(ds, df, predictors, categorical, ref_last)
    data = X.copy()
    data["_y"] = yk
    n_total = len(data)
    data = data.dropna()
    lev = _levels(df, dependent, data["_y"])
    if len(lev) != 2:
        raise AnalysisError(trf("La variable dépendante doit avoir exactement 2 modalités (elle en a {0} parmi les observations complètes). Pour plus de modalités, utilisez la régression multinomiale.", len(lev)))
    y = (data["_y"] == lev[1]).astype(float).values
    X = data.drop(columns="_y")
    n = len(y)
    if n < len(X.columns) + 3:
        raise AnalysisError(tr("Pas assez d'observations complètes."))
    event = ds.value_label(dependent, lev[1])
    r.table(tr("Récapitulatif du traitement des observations"), [tr("Observations"), "N", tr("Pourcentage")],
            [[tr("Incluses dans l'analyse"), fint(n), pct(100 * n / n_total)],
             [tr("Manquantes"), fint(n_total - n), pct(100 * (n_total - n) / n_total)], [tr("Total"), fint(n_total), "100,0"]])
    r.table(tr("Codage de la variable dépendante"), [tr("Valeur d'origine"), tr("Valeur interne")],
            [[ds.value_label(dependent, lev[0]), "0"], [event, "1"]],
            [trf("Le modèle prédit la probabilité de « {0} ».", event)])
    _coding_table(r, ds, coding)
    ll0 = _ll_null_binary(y)
    base_pct = 100 * max(y.mean(), 1 - y.mean())
    r.table(tr("Bloc 0 : modèle avec la constante seule"), ["", tr("Valeur")],
            [[tr("-2 log-vraisemblance"), fmt(-2 * ll0, 3)], [tr("Pourcentage correct (prédire toujours la modalité la plus fréquente)"), pct(base_pct)]])
    chosen = list(terms)
    if method != tr("Entrée"):
        chosen, steps = _logit_forward(y, X, terms, pin, pout)
        r.table(tr("Sélection pas à pas (rapport de vraisemblance)"), [tr("Étape"), tr("Action"), tr("Variable"), tr("Sig.")],
                [[str(i + 1), a, ds.label(v), fp(p)] for i, (a, v, p) in enumerate(steps)],
                [trf("Méthode ascendante RV : introduction si p ≤ {0}, élimination si p ≥ {1}.", fmt(pin, 3), fmt(pout, 3))])
        if not chosen:
            r.text(tr("Aucune variable ne satisfait le critère d'introduction."))
            r.interp(tr("Aucun prédicteur n'améliore significativement le modèle : seule la constante est retenue."))
            return r
    cols = [c for v in chosen for c in terms[v]]
    res = _fit_logit(y, X[cols])
    ll1 = float(res.llf)
    chi2 = 2 * (ll1 - ll0)
    dfm = len(cols)
    pm = float(stats.chi2.sf(chi2, dfm))
    r.table(tr("Tests omnibus des coefficients du modèle"), ["", tr("Khi-carré"), tr("ddl"), tr("Sig.")],
            [[tr("Modèle"), fmt(chi2, 3), fint(dfm), fp(pm)]])
    cs, nk, mcf = _pseudo_r2(ll0, ll1, n)
    r.table(tr("Récapitulatif des modèles"), [tr("-2 log-vraisemblance"), tr("R² de Cox et Snell"), tr("R² de Nagelkerke")],
            [[fmt(-2 * ll1, 3), fmt(cs, 3), fmt(nk, 3)]],
            [] if res.mle_retvals.get("converged", True) else [tr("L'estimation n'a pas convergé : résultats douteux.")])
    phat = res.predict()
    hl = (np.nan,) * 4
    if hosmer:
        hl = hosmer_lemeshow(y, phat)
        r.table(tr("Test de Hosmer-Lemeshow"), [tr("Khi-carré"), tr("ddl"), tr("Sig.")], [[fmt(hl[0], 3), fint(hl[1]), fp(hl[2])]],
                [tr("Un résultat non significatif indique un bon ajustement aux données.")])
    pred = (phat >= cut).astype(float)
    tab = [[int(((y == a) & (pred == b)).sum()) for b in (0, 1)] for a in (0, 1)]
    pc = [100 * tab[a][a] / max(sum(tab[a]), 1) for a in (0, 1)]
    overall = 100 * (tab[0][0] + tab[1][1]) / n
    r.table(tr("Tableau de classement"), [tr("Observé"), trf("Prévu : {0}", ds.value_label(dependent, lev[0])), trf("Prévu : {0}", event),
                                      tr("Pourcentage correct")],
            [[ds.value_label(dependent, lev[0]), fint(tab[0][0]), fint(tab[0][1]), pct(pc[0])],
             [event, fint(tab[1][0]), fint(tab[1][1]), pct(pc[1])], [tr("Pourcentage global"), "", "", pct(overall)]],
            [trf("La valeur de césure est {0}.", fmt(cut, 3))])
    rows = []
    head = ["", "B", tr("E.S."), tr("Wald"), tr("ddl"), tr("Sig."), tr("Exp(B)")] + ([tr("IC 95 % Exp(B) inférieur"),
                                                                   tr("IC 95 % Exp(B) supérieur")] if ci else [])
    for v in chosen:
        if len(terms[v]) > 1:
            w, d, pv = _term_wald(res, terms[v])
            rows.append([ds.label(v), "", "", fmt(w, 3), fint(d), fp(pv), ""] + (["", ""] if ci else []))
        rows += _wald_rows(res, terms[v], ci)
    rows += _wald_rows(res, ["const"], ci)
    r.table(tr("Variables de l'équation"), head, rows, [trf("Variable dépendante : {0} (1 = {1}).", ds.label(dependent), event)])
    if "prob" in save:
        r.new_columns.append((ds.unique_name("PRE_1"), pd.Series(phat, index=data.index),
                              _meta(trf("Probabilité prévue de « {0} »", event))))
    if "group" in save:
        vals = np.where(pred == 1, lev[1], lev[0])
        r.new_columns.append((ds.unique_name("PGR_1"), pd.Series(pd.to_numeric(vals, errors="coerce"), index=data.index),
                              _meta(tr("Groupe prévu"), "nominal", dict(ds.var(dependent)["values"]), 0)))
    _interp_logit(r, ds, dependent, event, chosen, terms, res, chi2, dfm, pm, n, nk, hl, overall, base_pct, y, method)
    return r


def _logit_forward(y, X, terms, pin, pout):
    included, steps = [], []
    current = _ll_null_binary(y)
    for _ in range(100):
        changed = False
        best, best_p, best_ll = None, 1.0, None
        for v in [t for t in terms if t not in included]:
            cols = [c for t in included + [v] for c in terms[t]]
            ll = float(_fit_logit(y, X[cols]).llf)
            p = float(stats.chi2.sf(2 * (ll - current), len(terms[v])))
            if p < best_p:
                best, best_p, best_ll = v, p, ll
        if best is not None and best_p <= pin:
            included.append(best)
            steps.append((tr("Introduite"), best, best_p))
            current = best_ll
            changed = True
        if len(included) > 1:
            worst, worst_p, worst_ll = None, 0.0, None
            for v in included:
                rest = [t for t in included if t != v]
                cols = [c for t in rest for c in terms[t]]
                ll = float(_fit_logit(y, X[cols]).llf)
                p = float(stats.chi2.sf(2 * (current - ll), len(terms[v])))
                if p > worst_p:
                    worst, worst_p, worst_ll = v, p, ll
            if worst is not None and worst_p >= pout:
                included.remove(worst)
                steps.append((tr("Éliminée"), worst, worst_p))
                current = worst_ll
                changed = True
        if not changed:
            break
    return included, steps


def _interp_logit(r, ds, dependent, event, chosen, terms, res, chi2, dfm, pm, n, nk, hl, overall, base_pct, y, method):
    out = q(event)
    txt = f"χ²({dfm}, *N* = {n}) = {fmt(chi2, 2)}, {ap(pm)}"
    if sig(pm):
        r.interp(trf("Le modèle prédit significativement mieux {0} que la constante seule ({1}) ; R² de Nagelkerke = {2}.", out, txt, fr(nk)))
    else:
        r.interp(trf("Le modèle ne prédit pas significativement mieux {0} que la constante seule ({1}).", out, txt))
    r.interp(trf("Il classe correctement {0} % des observations, contre {1} % en prédisant toujours la modalité la plus fréquente.", pct(overall), pct(base_pct)) + (tr(" Le gain de classement est faible : regardez surtout les rapports de cotes.") if overall - base_pct < 5 else ""), "detail")
    apa = []
    z = stats.norm.ppf(0.975)
    for v in chosen:
        for c in terms[v]:
            b, se, pv = float(res.params[c]), float(res.bse[c]), float(res.pvalues[c])
            lo, hi = math.exp(b - z * se), math.exp(b + z * se)
            ortxt = f"RC = {fmt(math.exp(b), 2)}, IC 95 % [{fmt(lo, 2)} ; {fmt(hi, 2)}], {ap(pv)}"
            if c != ds.label(v) or ds.var(v)["type"] != "numeric":
                phrase = (trf("{0}, par rapport à la modalité de référence : la cote de {1} est multipliée par {2}", q(c), out, fmt(math.exp(b), 2)))
            else:
                phrase = _or_phrase(b, q(c), out)
            if sig(pv):
                r.interp(f"{phrase} ({ortxt}).")
            else:
                r.interp(trf("{0} n'est pas lié significativement à {1} une fois les autres prédicteurs pris en compte ({2}).", q(c), out, ortxt), "detail")
            apa.append(f"{c} ({ortxt})")
    if isnum(hl[2]):
        if sig(hl[2]):
            r.interp(trf("Le test de Hosmer-Lemeshow est significatif ({0}) : les probabilités prévues s'écartent des fréquences observées dans certains groupes ; le modèle s'ajuste mal (terme non linéaire ou interaction manquante ?).", ap(hl[2])), "warn")
        else:
            r.interp(trf("Hosmer-Lemeshow non significatif ({0}) : ajustement satisfaisant.", ap(hl[2])), "detail")
    events = min(y.sum(), len(y) - y.sum())
    if events / max(dfm, 1) < 10:
        r.interp(trf("Seulement {0} observations dans la catégorie la plus rare pour {1} paramètre(s) : la règle usuelle demande au moins 10 événements par prédicteur ; estimations instables.", int(events), dfm), "warn")
    big = [c for c in res.params.index if c != "const" and float(res.bse[c]) > 10]
    if big:
        r.interp(tr("Erreurs standard très élevées pour ") + ", ".join(q(c) for c in big) + tr(" : signe de quasi-séparation ou de modalité rare."), "warn")
    if method != tr("Entrée"):
        r.interp(tr("La sélection automatique des prédicteurs capitalise sur le hasard de l'échantillon : justifiez le modèle par la théorie."), "warn")
    r.interp(trf("Une régression logistique binaire a été réalisée pour prédire la modalité « {0} » de {1}. Le modèle était {2}, {3}, R² de Nagelkerke = {4}, et classait correctement {5} % des observations. Prédicteurs : ", event, ds.label(dependent), tr("significatif") if sig(pm) else tr("non significatif"), txt, fr(nk), pct(overall)) + " ; ".join(apa) + ".", "apa")
    r.interp(tr("La régression logistique modélise la probabilité d'un événement. Exp(B), le rapport de cotes (RC), dit par combien la cote (probabilité / (1 − probabilité)) est multipliée quand le prédicteur augmente d'une unité : RC > 1 augmente la probabilité, RC < 1 la diminue, et un IC qui contient 1 signale un effet non significatif. Les R² sont des « pseudo-R² », à ne pas lire comme une part de variance."), "learn")


# ====================================================================== régression logistique multinomiale
def logistic_multinomial(ds, df, dependent, predictors, categorical=(), reference=tr("Dernière"), ci=True,
                         classification=True):
    import statsmodels.api as sm
    predictors = list(predictors)
    if not dependent or not predictors:
        raise AnalysisError(tr("Sélectionnez une variable dépendante (catégorielle) et au moins un prédicteur."))
    r = Result(tr("Régression logistique multinomiale"))
    yk = _cat(df[dependent])
    X, terms, coding = _predictor_frame(ds, df, predictors, categorical)
    data = X.copy()
    data["_y"] = yk
    data = data.dropna()
    lev = _levels(df, dependent, data["_y"])
    if len(lev) < 2:
        raise AnalysisError(tr("La variable dépendante doit avoir au moins 2 modalités."))
    ref = lev[-1] if reference == tr("Dernière") else lev[0]
    others = [k for k in lev if k != ref]
    code = {ref: 0, **{k: i + 1 for i, k in enumerate(others)}}
    y = data["_y"].map(code).values.astype(int)
    X = data.drop(columns="_y")
    n = len(y)
    J = len(lev)

    def fit(cols):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                return sm.MNLogit(y, sm.add_constant(X[cols], has_constant="add")).fit(method="newton", maxiter=300,
                                                                                       disp=0)
            except Exception as e:
                raise AnalysisError(tr("Le modèle multinomial ne peut pas être estimé : ") + _logit_error(e)) from e
    cols = list(X.columns)
    res = fit(cols)
    ll0, ll1 = _ll_null_multi(y), float(res.llf)
    k = len(cols)
    chi2 = 2 * (ll1 - ll0)
    dfm = k * (J - 1)
    pm = float(stats.chi2.sf(chi2, dfm))
    counts = pd.Series(data["_y"]).value_counts()
    r.table(tr("Récapitulatif du traitement des observations"), [ds.label(dependent), "N", tr("Pourcentage marginal")],
            [[ds.value_label(dependent, kk) + (tr(" (référence)") if kk == ref else ""), fint(counts.get(kk, 0)),
              pct(100 * counts.get(kk, 0) / n)] for kk in lev] + [[tr("Total"), fint(n), "100,0"]])
    _coding_table(r, ds, coding)
    r.table(tr("Informations sur l'ajustement du modèle"), [tr("Modèle"), tr("-2 log-vraisemblance"), tr("Khi-carré"), tr("ddl"), tr("Sig.")],
            [[tr("Constante seule"), fmt(-2 * ll0, 3), "", "", ""], [tr("Final"), fmt(-2 * ll1, 3), fmt(chi2, 3), fint(dfm),
                                                                fp(pm)]])
    cs, nk, mcf = _pseudo_r2(ll0, ll1, n)
    r.table(tr("Pseudo-R²"), [tr("Cox et Snell"), tr("Nagelkerke"), tr("McFadden")], [[fmt(cs, 3), fmt(nk, 3), fmt(mcf, 3)]])
    lr_rows, lr = [], {}
    for v, tc in terms.items():
        rest = [c for c in cols if c not in tc]
        llr = float(fit(rest).llf) if rest else ll0
        c2 = 2 * (ll1 - llr)
        d = len(tc) * (J - 1)
        pv = float(stats.chi2.sf(c2, d))
        lr[v] = (c2, d, pv)
        lr_rows.append([ds.label(v), fmt(-2 * llr, 3), fmt(c2, 3), fint(d), fp(pv)])
    r.table(tr("Tests du rapport de vraisemblance"), [tr("Effet"), tr("-2 log-vraisemblance du modèle réduit"), tr("Khi-carré"), tr("ddl"),
                                                 tr("Sig.")], lr_rows,
            [tr("Le khi-carré compare le modèle final au modèle sans l'effet.")])
    z = stats.norm.ppf(0.975)
    rows = []
    params, bse = res.params, res.bse
    names = ["const"] + cols
    for j, kk in enumerate(others):
        for i, c in enumerate(names):
            b, se = float(params.iloc[i, j]), float(bse.iloc[i, j])
            w = (b / se) ** 2 if se else np.nan
            pv = float(stats.chi2.sf(w, 1)) if isnum(w) else np.nan
            line = [ds.value_label(dependent, kk) if i == 0 else "", tr("Constante") if c == "const" else c, fmt(b, 3),
                    fmt(se, 3), fmt(w, 3), "1", fp(pv)]
            line += ["", "", ""] if c == "const" else [fmt(math.exp(b), 3), fmt(math.exp(b - z * se), 3),
                                                     fmt(math.exp(b + z * se), 3)]
            rows.append(line)
    r.table(tr("Estimations des paramètres"), [ds.label(dependent) + "ᵃ", "", "B", tr("Erreur std."), tr("Wald"), tr("ddl"), tr("Sig."),
                                           tr("Exp(B)"), tr("IC 95 % inférieur"), tr("IC 95 % supérieur")], rows,
            [trf("a. La modalité de référence est : {0}.", ds.value_label(dependent, ref))])
    overall = np.nan
    if classification:
        pred = np.asarray(res.predict()).argmax(axis=1)
        order = [code[kk] for kk in lev]
        crow = []
        for kk in lev:
            a = code[kk]
            m = y == a
            line = [ds.value_label(dependent, kk)] + [fint(((pred == code[bb]) & m).sum()) for bb in lev]
            line.append(pct(100 * ((pred == a) & m).sum() / max(m.sum(), 1)))
            crow.append(line)
        overall = 100 * (pred == y).mean()
        crow.append([tr("Pourcentage global")] + [pct(100 * (pred == o).mean()) for o in order] + [pct(overall)])
        r.table(tr("Classement"), [tr("Observé")] + [trf("Prévu : {0}", ds.value_label(dependent, kk)) for kk in lev] +
                [tr("Pourcentage correct")], crow)
    _interp_mnlogit(r, ds, dependent, ref, others, terms, lr, res, cols, chi2, dfm, pm, n, nk, mcf, overall, counts, k)
    return r


def _interp_mnlogit(r, ds, dependent, ref, others, terms, lr, res, cols, chi2, dfm, pm, n, nk, mcf, overall, counts, k):
    reflab = q(ds.value_label(dependent, ref))
    txt = f"χ²({dfm}, *N* = {n}) = {fmt(chi2, 2)}, {ap(pm)}"
    if sig(pm):
        r.interp(trf("Le modèle améliore significativement la prédiction de {0} ({1} ; R² de Nagelkerke = {2}, McFadden = {3}).", q(ds.label(dependent)), txt, fr(nk), fr(mcf)))
    else:
        r.interp(trf("Le modèle n'améliore pas significativement la prédiction de {0} ({1}).", q(ds.label(dependent)), txt))
    if isnum(overall):
        r.interp(trf("Classement correct : {0} % (modalité la plus fréquente : {1} %).", pct(overall), pct(100 * counts.max() / n)), "detail")
    apa = []
    for v, (c2, d, pv) in lr.items():
        lt = f"χ²({d}) = {fmt(c2, 2)}, {ap(pv)}"
        apa.append(f"{ds.label(v)} ({lt})")
        if not sig(pv):
            r.interp(trf("{0} n'apporte pas de contribution significative ({1}).", q(ds.label(v)), lt), "detail")
            continue
        parts = []
        for j, kk in enumerate(others):
            for c in terms[v]:
                i = ["const"] + cols
                b = float(res.params.iloc[i.index(c), j])
                p = float(res.pvalues.iloc[i.index(c), j])
                if sig(p):
                    parts.append(trf("{0} plutôt que {1} : RC = {2} pour {3} ({4})", q(ds.value_label(dependent, kk)), reflab, fmt(math.exp(b), 2), q(c), ap(p)))
        r.interp(trf("{0} contribue significativement ({1})", q(ds.label(v)), lt)
                 + (" : " + " ; ".join(parts) if parts else tr(" sans comparaison isolée significative")) + ".")
    small = [kk for kk in counts.index if counts[kk] < 10 * max(k, 1)]
    if small:
        r.interp(tr("Peu d'observations dans certaines modalités (") + ", ".join(q(ds.value_label(dependent, kk))
                                                                            for kk in small) +
                 tr(") au regard du nombre de prédicteurs : estimations instables."), "warn")
    r.interp(trf("Une régression logistique multinomiale ({0} comme référence) a été réalisée. Le modèle était {1}, {2}, R² de Nagelkerke = {3}. Tests du rapport de vraisemblance : ", ds.value_label(dependent, ref), tr("significatif") if sig(pm) else tr("non significatif"), txt, fr(nk)) + " ; ".join(apa) + ".", "apa")
    r.interp(tr("La régression multinomiale compare chaque modalité de la variable dépendante à une modalité de référence : il y a un jeu de coefficients par comparaison. Les tests du rapport de vraisemblance disent si un prédicteur compte globalement ; Exp(B) se lit comme un rapport de cotes « cette modalité plutôt que la référence »."), "learn")


# ====================================================================== régression ordinale
def _cum_prob(distr):
    return stats.norm.cdf if distr == "probit" else (lambda x: 1 / (1 + np.exp(-x)))


def _general_ordinal_ll(y, X, J, distr, start_theta, start_beta):
    """Modèle cumulatif à pentes différentes par seuil (pour le test des droites parallèles)."""
    from scipy.optimize import minimize
    F = _cum_prob(distr)
    k = X.shape[1]

    def nll(par):
        th = par[:J - 1]
        B = par[J - 1:].reshape(J - 1, k)
        cum = F(th[None, :] - X @ B.T)
        P = np.column_stack([cum[:, :1], np.diff(cum, axis=1), 1 - cum[:, -1:]])
        pr = P[np.arange(len(y)), y]
        return -np.sum(np.log(np.clip(pr, 1e-12, None)))
    x0 = np.concatenate([start_theta, np.tile(start_beta, J - 1)])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = minimize(nll, x0, method="BFGS", options={"maxiter": 5000})
    return -float(res.fun)


def ordinal_regression(ds, df, dependent, predictors, categorical=(), link=tr("Logit"), parallel=True, ci=True):
    from statsmodels.miscmodels.ordinal_model import OrderedModel
    predictors = list(predictors)
    if not dependent or not predictors:
        raise AnalysisError(tr("Sélectionnez une variable dépendante ordinale et au moins un prédicteur."))
    distr = "probit" if link == tr("Probit") else "logit"
    r = Result(tr("Régression ordinale"))
    yk = _cat(df[dependent])
    X, terms, coding = _predictor_frame(ds, df, predictors, categorical)
    data = X.copy()
    data["_y"] = yk
    data = data.dropna()
    lev = _levels(df, dependent, data["_y"])
    J = len(lev)
    if J < 3:
        raise AnalysisError(tr("La variable dépendante doit avoir au moins 3 modalités ordonnées (sinon, régression logistique binaire)."))
    y = data["_y"].map({kk: i for i, kk in enumerate(lev)}).values.astype(int)
    X = data.drop(columns="_y")
    n, k = X.shape
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            mod = OrderedModel(y, X.values, distr=distr)
            res = mod.fit(method="bfgs", disp=0, maxiter=5000)
        except Exception as e:
            raise AnalysisError(tr("Le modèle ordinal ne peut pas être estimé : ") + _logit_error(e)) from e
    params = np.asarray(res.params)
    cov = np.asarray(res.cov_params())
    beta, a = params[:k], params[k:]
    theta = np.concatenate([[a[0]], a[0] + np.cumsum(np.exp(a[1:]))])
    Jac = np.zeros((J - 1, J - 1))
    for j in range(J - 1):
        Jac[j, 0] = 1
        for i in range(1, j + 1):
            Jac[j, i] = math.exp(a[i])
    cov_t = Jac @ cov[k:, k:] @ Jac.T
    se_b = np.sqrt(np.diag(cov[:k, :k]))
    se_t = np.sqrt(np.diag(cov_t))
    ll1 = float(res.llf)
    ll0 = _ll_null_multi(y)
    chi2 = 2 * (ll1 - ll0)
    pm = float(stats.chi2.sf(chi2, k))
    counts = pd.Series(y).value_counts()
    r.table(tr("Récapitulatif du traitement des observations"), [ds.label(dependent), "N", tr("Pourcentage marginal")],
            [[ds.value_label(dependent, kk), fint(counts.get(i, 0)), pct(100 * counts.get(i, 0) / n)]
             for i, kk in enumerate(lev)] + [[tr("Total"), fint(n), "100,0"]])
    _coding_table(r, ds, coding)
    r.table(tr("Informations sur l'ajustement du modèle"), [tr("Modèle"), tr("-2 log-vraisemblance"), tr("Khi-carré"), tr("ddl"), tr("Sig.")],
            [[tr("Constante seule"), fmt(-2 * ll0, 3), "", "", ""], [tr("Final"), fmt(-2 * ll1, 3), fmt(chi2, 3), fint(k),
                                                                fp(pm)]],
            [trf("Fonction de lien : {0}.", link)])
    cs, nk, mcf = _pseudo_r2(ll0, ll1, n)
    r.table(tr("Pseudo-R²"), [tr("Cox et Snell"), tr("Nagelkerke"), tr("McFadden")], [[fmt(cs, 3), fmt(nk, 3), fmt(mcf, 3)]])
    z = stats.norm.ppf(0.975)
    rows = []
    for j in range(J - 1):
        w = (theta[j] / se_t[j]) ** 2
        rows.append([tr("Seuil"), f"[{ds.label(dependent)} = {ds.value_label(dependent, lev[j])}]", fmt(theta[j], 3),
                     fmt(se_t[j], 3), fmt(w, 3), "1", fp(stats.chi2.sf(w, 1)), fmt(theta[j] - z * se_t[j], 3),
                     fmt(theta[j] + z * se_t[j], 3)])
    pvals = {}
    for i, c in enumerate(X.columns):
        w = (beta[i] / se_b[i]) ** 2
        pvals[c] = float(stats.chi2.sf(w, 1))
        rows.append([tr("Position") if i == 0 else "", c, fmt(beta[i], 3), fmt(se_b[i], 3), fmt(w, 3), "1", fp(pvals[c]),
                     fmt(beta[i] - z * se_b[i], 3), fmt(beta[i] + z * se_b[i], 3)])
    r.table(tr("Estimations des paramètres"), ["", "", tr("Estimation"), tr("Erreur std."), tr("Wald"), tr("ddl"), tr("Sig."),
                                           tr("IC 95 % inférieur"), tr("IC 95 % supérieur")], rows,
            [trf("Fonction de lien : {0}. Modèle : {1}(P(Y ≤ j)) = seuil_j − Σ β·x.", link, link.lower())])
    par = (np.nan, np.nan, np.nan)
    if parallel:
        llg = max(_general_ordinal_ll(y, X.values.astype(float), J, distr, theta, beta), ll1)
        c2 = 2 * (llg - ll1)
        d = k * (J - 2)
        par = (c2, d, float(stats.chi2.sf(c2, d)))
        r.table(tr("Test des droites parallèles"), [tr("Modèle"), tr("-2 log-vraisemblance"), tr("Khi-carré"), tr("ddl"), tr("Sig.")],
                [[tr("Hypothèse nulle"), fmt(-2 * ll1, 3), "", "", ""],
                 [tr("Général"), fmt(-2 * llg, 3), fmt(c2, 3), fint(d), fp(par[2])]],
                [tr("L'hypothèse nulle est que les paramètres de position (coefficients de pente) sont identiques pour toutes les catégories de réponse.")])
    dummies = {c for v in {x[0] for x in coding} for c in terms[v]}
    _interp_ordinal(r, ds, dependent, lev, X.columns, beta, se_b, pvals, chi2, k, pm, n, nk, par, distr, counts, dummies)
    return r


def _interp_ordinal(r, ds, dependent, lev, cols, beta, se_b, pvals, chi2, k, pm, n, nk, par, distr, counts, dummies):
    txt = f"χ²({k}, *N* = {n}) = {fmt(chi2, 2)}, {ap(pm)}"
    dv = q(ds.label(dependent))
    if sig(pm):
        r.interp(trf("Le modèle prédit significativement {0} ({1} ; R² de Nagelkerke = {2}).", dv, txt, fr(nk)))
    else:
        r.interp(trf("Le modèle ne prédit pas significativement {0} ({1}).", dv, txt))
    apa = []
    z = stats.norm.ppf(0.975)
    for i, c in enumerate(cols):
        b, p = beta[i], pvals[c]
        sens = tr("plus élevées") if b > 0 else tr("plus basses")
        ortxt = ""
        if distr == "logit":
            ortxt = (f"RC = {fmt(math.exp(b), 2)}, IC 95 % [{fmt(math.exp(b - z * se_b[i]), 2)} ; "
                     f"{fmt(math.exp(b + z * se_b[i]), 2)}]")
        who = (trf("{0} (par rapport à la modalité de référence) va avec", q(c)) if c in dummies else
               trf("{0} : des valeurs plus grandes vont avec", q(c)))
        unit = tr("par rapport à la référence") if c in dummies else tr("par unité")
        if sig(p):
            r.interp(trf("{0} des modalités {1} de {2} (β = {3}, {4}", who, sens, dv, fmt(b, 2), ap(p))
                     + (f" ; {ortxt}" if ortxt else "") + ")."
                     + (trf(" La cote d'être dans une modalité supérieure est multipliée par {0} {1}.", fmt(math.exp(b), 2), unit)
                        if distr == "logit" else ""))
        else:
            r.interp(trf("{0} n'est pas lié significativement à {1} (β = {2}, {3}).", q(c), dv, fmt(b, 2), ap(p)), "detail")
        apa.append(trf("{0} (β = {1}, *ES* = {2}, {3}", c, fmt(b, 2), fmt(se_b[i], 2), ap(p)) + (f", {ortxt}" if ortxt else "") + ")")
    if isnum(par[2]):
        if sig(par[2]):
            r.interp(trf("Le test des droites parallèles est significatif (χ²({0}) = {1}, {2}) : l'effet des prédicteurs n'est pas le même à tous les seuils. L'hypothèse des cotes proportionnelles est discutable ; envisagez une régression multinomiale.", fint(par[1]), fmt(par[0], 2), ap(par[2])), "warn")
        else:
            r.interp(trf("Test des droites parallèles non significatif ({0}) : l'hypothèse des cotes proportionnelles est acceptable.", ap(par[2])), "detail")
    rare = [lev[i] for i in counts.index if counts[i] < 5]
    if rare:
        r.interp(tr("Modalité(s) très peu représentée(s) : ") + ", ".join(q(ds.value_label(dependent, x)) for x in rare) +
                 tr(". Envisagez de les regrouper avec une modalité voisine."), "warn")
    r.interp(trf("Une régression ordinale (lien {0}) a été réalisée pour prédire {1}. Le modèle était {2}, {3}, R² de Nagelkerke = {4}. ", distr, ds.label(dependent), tr("significatif") if sig(pm) else tr("non significatif"), txt, fr(nk))
             + " ; ".join(apa) + ".", "apa")
    r.interp(tr("La régression ordinale convient à une variable dépendante ordonnée (échelle de Likert, niveau de gravité). Elle estime un seuil entre chaque paire de modalités voisines et un seul coefficient par prédicteur : c'est l'hypothèse des cotes proportionnelles, vérifiée par le test des droites parallèles. Un coefficient positif signifie des réponses plus élevées."), "learn")


# ====================================================================== fiabilité
def size_alpha(a):
    return _size(a, (0.5, 0.6, 0.7, 0.8, 0.9), ("inacceptable", "faible", "discutable", "acceptable", "bonne",
                                                  "excellente"))


def cronbach_alpha(X):
    k = X.shape[1]
    var_items = X.var(axis=0, ddof=1).sum()
    var_tot = X.sum(axis=1).var(ddof=1)
    return k / (k - 1) * (1 - var_items / var_tot) if var_tot > 0 else np.nan


def reliability(ds, df, items, model=tr("Alpha"), item_stats=True, if_deleted=True, inter_item=False, omega=True):
    items = list(items)
    need(items, 2, "item")
    need_numeric(ds, items)
    r = Result(tr("Analyse de fiabilité"))
    data = pd.DataFrame({v: num(df, v) for v in items}, index=df.index)
    n_total = len(data)
    data = data.dropna()
    n, k = data.shape
    if n < 3:
        raise AnalysisError(tr("Pas assez d'observations complètes (suppression par liste)."))
    X = data.values.astype(float)
    r.table(tr("Récapitulatif du traitement des observations"), [tr("Observations"), "N", "%"],
            [[tr("Valides"), fint(n), pct(100 * n / n_total)], [tr("Exclues (suppression par liste)"), fint(n_total - n),
                                                            pct(100 * (n_total - n) / n_total)],
             [tr("Total"), fint(n_total), "100,0"]])
    alpha = cronbach_alpha(X)
    C = np.corrcoef(X, rowvar=False)
    mean_r = C[np.triu_indices(k, 1)].mean()
    alpha_std = k * mean_r / (1 + (k - 1) * mean_r)
    om = np.nan
    if omega and k >= 3:
        try:
            lam = _ml_loadings(C, 1)[:, 0]
            lam = lam if lam.sum() >= 0 else -lam
            om = lam.sum() ** 2 / (lam.sum() ** 2 + (1 - lam ** 2).sum())
        except (ValueError, linalg.LinAlgError):
            om = np.nan
    rows = [[fmt(alpha, 3), fmt(alpha_std, 3), fint(k)]]
    head = [tr("Alpha de Cronbach"), tr("Alpha basé sur les items standardisés"), tr("Nombre d'éléments")]
    if isnum(om):
        rows[0].insert(2, fmt(om, 3))
        head.insert(2, tr("Oméga de McDonald"))
    r.table(tr("Statistiques de fiabilité"), head, rows)
    half = None
    if model == tr("Deux moitiés"):
        h = k // 2 + k % 2
        a1, a2 = X[:, :h], X[:, h:]
        s1, s2 = a1.sum(1), a2.sum(1)
        rr = float(np.corrcoef(s1, s2)[0, 1])
        sb = 2 * rr / (1 + rr)
        k1, k2 = a1.shape[1], a2.shape[1]
        sb_unequal = (-(rr * rr) * (k1 + k2) ** 2 / (k1 * k2) + math.sqrt(
            (rr ** 4) * (k1 + k2) ** 4 / (k1 * k2) ** 2 + 4 * rr * rr * (1 - rr * rr) * (k1 + k2) ** 2 / (k1 * k2))) \
            / (2 * (1 - rr * rr)) if k1 != k2 else sb
        guttman = 2 * (1 - (s1.var(ddof=1) + s2.var(ddof=1)) / (s1 + s2).var(ddof=1))
        half = (rr, sb, guttman)
        r.table(tr("Fiabilité par la méthode des deux moitiés"),
                ["", tr("Valeur")],
                [[tr("Alpha – partie 1"), fmt(cronbach_alpha(a1) if k1 > 1 else np.nan, 3)],
                 [tr("Alpha – partie 2"), fmt(cronbach_alpha(a2) if k2 > 1 else np.nan, 3)],
                 [tr("Corrélation entre les formes"), fmt(rr, 3)],
                 [tr("Spearman-Brown, longueur égale"), fmt(sb, 3)],
                 [tr("Spearman-Brown, longueur inégale"), fmt(sb_unequal, 3)],
                 [tr("Coefficient de Guttman (deux moitiés)"), fmt(guttman, 3)]],
                [trf("Partie 1 : {0}.", ', '.join(ds.label(v) for v in items[:h])),
                 trf("Partie 2 : {0}.", ', '.join(ds.label(v) for v in items[h:]))])
    if item_stats:
        r.table(tr("Statistiques des éléments"), ["", tr("Moyenne"), tr("Écart type"), "N"],
                [[ds.label(v), fmt(X[:, i].mean(), 3), fmt(X[:, i].std(ddof=1), 3), fint(n)]
                 for i, v in enumerate(items)])
    if inter_item:
        r.table(tr("Matrice de corrélation inter-éléments"), [""] + [ds.label(v) for v in items],
                [[ds.label(a)] + [fmt(C[i, j], 3) for j in range(k)] for i, a in enumerate(items)])
    total = X.sum(axis=1)
    citc, a_del, smc = [], [], []
    Cinv = linalg.pinv(C)
    for i in range(k):
        rest = np.delete(X, i, axis=1)
        citc.append(float(np.corrcoef(X[:, i], rest.sum(axis=1))[0, 1]))
        a_del.append(cronbach_alpha(rest) if rest.shape[1] > 1 else np.nan)
        smc.append(1 - 1 / Cinv[i, i])
    if if_deleted:
        r.table(tr("Statistiques de total des éléments"),
                ["", tr("Moyenne de l'échelle si l'élément est supprimé"), tr("Variance de l'échelle si l'élément est supprimé"),
                 tr("Corrélation élément-total corrigée"), tr("Corrélation multiple au carré"),
                 tr("Alpha de Cronbach si l'élément est supprimé")],
                [[ds.label(v), fmt((total - X[:, i]).mean(), 3), fmt((total - X[:, i]).var(ddof=1), 3), fmt(citc[i], 3),
                  fmt(smc[i], 3), fmt(a_del[i], 3)] for i, v in enumerate(items)])
    r.table(tr("Statistiques de l'échelle"), [tr("Moyenne"), tr("Variance"), tr("Écart type"), tr("Nombre d'éléments")],
            [[fmt(total.mean(), 3), fmt(total.var(ddof=1), 3), fmt(total.std(ddof=1), 3), fint(k)]])
    _interp_reliability(r, ds, items, alpha, alpha_std, om, mean_r, citc, a_del, n, k, half)
    return r


def _interp_reliability(r, ds, items, alpha, alpha_std, om, mean_r, citc, a_del, n, k, half):
    r.interp(trf("Cohérence interne {0} : α de Cronbach = {1} pour {2} items (*N* = {3}).", size_alpha(alpha), fr(alpha), k, n))
    if isnum(om):
        r.interp(trf("Oméga de McDonald = {0} : il ne suppose pas que tous les items mesurent le construit avec la même force et est souvent préféré à α.", fr(om)), "detail")
    r.interp(trf("Corrélation moyenne entre items : {0} (idéalement entre ,15 et ,50).", fr(mean_r))
             + (tr(" Les items sont peut-être redondants.") if mean_r > 0.5 else "")
             + (tr(" Les items mesurent peut-être des choses différentes.") if mean_r < 0.15 else ""), "detail")
    neg = [ds.label(items[i]) for i in range(k) if citc[i] < 0]
    if neg:
        r.interp(tr("Corrélation élément-total négative pour ") + ", ".join(q(x) for x in neg) + tr(" : cet item est probablement formulé à l'envers. Inversez-le (Transformer › Recoder, par ex. 1 = 5, 2 = 4…) avant de calculer α."), "warn")
    weak = [ds.label(items[i]) for i in range(k) if 0 <= citc[i] < 0.3]
    if weak:
        r.interp(tr("Items peu liés au reste de l'échelle (corrélation élément-total corrigée < ,30) : ")
                 + ", ".join(q(x) for x in weak) + ".", "warn")
    better = [(a_del[i] - alpha, ds.label(items[i]), a_del[i]) for i in range(k) if isnum(a_del[i]) and
              a_del[i] - alpha > 0.01]
    if better:
        d, lab, a = max(better)
        r.interp(trf("Supprimer {0} ferait passer α à {1}. Ne retirez un item que si son contenu le justifie aussi : une échelle validée se garde telle quelle.", q(lab), fr(a)), "detail")
    if alpha > 0.95:
        r.interp(tr("α très élevé (> ,95) : les items sont peut-être trop semblables (redondance) plutôt que complémentaires."), "warn")
    if k < 4:
        r.interp(tr("Avec moins de 4 items, α tend à être faible même pour une bonne échelle ; la corrélation moyenne inter-items est alors plus informative."), "warn")
    if half:
        r.interp(trf("Deux moitiés : Spearman-Brown = {0}, Guttman = {1}.", fr(half[1]), fr(half[2])), "detail")
    r.interp(trf("La cohérence interne de l'échelle était {0} (α de Cronbach = {1}", size_alpha(alpha), fr(alpha))
             + (trf(", ω de McDonald = {0}", fr(om)) if isnum(om) else "") + trf(", {0} items).", k), "apa")
    r.interp(tr("L'alpha de Cronbach indique dans quelle mesure les items varient ensemble, donc semblent mesurer le même construit. Repères usuels : ≥ ,70 acceptable ; ≥ ,80 bon ; ≥ ,90 excellent. Il augmente avec le nombre d'items et suppose une échelle unidimensionnelle : vérifiez la structure avec une analyse factorielle."),
             "learn")


# ====================================================================== analyse factorielle
EXTRACTIONS = [tr("Composantes principales"), tr("Factorisation en axes principaux"), tr("Maximum de vraisemblance")]
ROTATIONS = [tr("Aucune"), tr("Varimax"), tr("Quartimax"), tr("Equamax"), tr("Promax"), tr("Oblimin directe")]


def _paf(R, m, max_iter=100, tol=1e-4):
    h2 = 1 - 1 / np.diag(linalg.pinv(R))
    it = 0
    for it in range(1, max_iter + 1):
        Rr = R.copy()
        np.fill_diagonal(Rr, h2)
        vals, vecs = linalg.eigh(Rr)
        idx = np.argsort(vals)[::-1][:m]
        L = vecs[:, idx] * np.sqrt(np.clip(vals[idx], 0, None))
        new = (L ** 2).sum(axis=1)
        if np.max(np.abs(new - h2)) < tol:
            h2 = new
            break
        h2 = new
    return L, it


def _ml_loadings(R, m):
    """Analyse factorielle par maximum de vraisemblance (méthode de Jöreskog : optimisation des unicités)."""
    from scipy.optimize import minimize
    p = R.shape[0]

    def parts(psi):
        s = 1 / np.sqrt(psi)
        vals, vecs = linalg.eigh(R * np.outer(s, s))
        order = np.argsort(vals)[::-1]
        return vals[order], vecs[:, order]

    def obj(psi):
        vals = parts(psi)[0][m:]
        return -float(np.sum(np.log(vals) - vals)) - (p - m)
    start = np.clip(1 - 0.5 * m / p, 0.005, 1) / np.diag(linalg.pinv(R))
    res = minimize(obj, np.clip(start, 0.005, 1), method="L-BFGS-B", bounds=[(0.005, 1)] * p)
    psi = res.x
    vals, vecs = parts(psi)
    return np.sqrt(psi)[:, None] * vecs[:, :m] * np.sqrt(np.clip(vals[:m] - 1, 0, None))


def _ml_fit_test(R, L, n):
    p, m = L.shape
    Psi = np.diag(np.clip(1 - (L ** 2).sum(axis=1), 0.005, None))
    S = L @ L.T + Psi
    stat = (n - 1 - (2 * p + 5) / 6 - 2 * m / 3) * (math.log(linalg.det(S)) - math.log(linalg.det(R))
                                                     + np.trace(R @ linalg.inv(S)) - p)
    dfree = ((p - m) ** 2 - (p + m)) / 2
    return stat, dfree, float(stats.chi2.sf(stat, dfree)) if dfree > 0 else np.nan


def _rotate(L, rotation):
    from factor_analyzer.rotator import Rotator
    method = {tr("Varimax"): "varimax", tr("Quartimax"): "quartimax", tr("Equamax"): "equamax", tr("Promax"): "promax",
              tr("Oblimin directe"): "oblimin"}[rotation]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        P = Rotator(method=method).fit_transform(L)
    oblique = rotation in (tr("Promax"), tr("Oblimin directe"))
    phi = None
    if oblique:
        T = linalg.lstsq(L, P)[0]
        phi = linalg.inv(T.T @ T)
        d = np.sqrt(np.diag(phi))
        phi = phi / np.outer(d, d)
        P = P * d
    return P, phi


def parallel_analysis(n, p, n_iter=100, seed=12345):
    rng = np.random.default_rng(seed)
    eig = np.empty((n_iter, p))
    for i in range(n_iter):
        Z = rng.standard_normal((n, p))
        eig[i] = np.sort(linalg.eigvalsh(np.corrcoef(Z, rowvar=False)))[::-1]
    return np.percentile(eig, 95, axis=0)


def factor_analysis(ds, df, variables, extraction=tr("Composantes principales"), rotation=tr("Varimax"), criterion=tr("Valeurs propres > 1"), n_factors=2, kmo=True, scree=True, parallel=True, suppress=0.30, sort=True,
                    save_scores=False):
    variables = list(variables)
    need(variables, 3)
    need_numeric(ds, variables)
    r = Result(tr("Analyse factorielle"))
    data = pd.DataFrame({v: num(df, v) for v in variables}, index=df.index).dropna()
    n, p = data.shape
    if n < p + 2:
        raise AnalysisError(tr("Pas assez d'observations complètes pour ce nombre de variables."))
    X = data.values.astype(float)
    R = np.corrcoef(X, rowvar=False)
    if np.any(np.isnan(R)):
        raise AnalysisError(tr("Une variable est constante : la matrice de corrélation ne peut pas être calculée."))
    labels = [ds.label(v) for v in variables]
    detR = linalg.det(R)
    kmo_total, bart = np.nan, (np.nan, np.nan, np.nan)
    if kmo:
        from factor_analyzer.factor_analyzer import calculate_bartlett_sphericity, calculate_kmo
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            kmo_var, kmo_total = calculate_kmo(data)
            chi2, pv = calculate_bartlett_sphericity(data)
        bart = (chi2, p * (p - 1) / 2, pv)
        r.table(tr("Indice KMO et test de Bartlett"), ["", "", tr("Valeur")],
                [[tr("Indice de Kaiser-Meyer-Olkin pour la qualité de l'échantillonnage"), "", fmt(kmo_total, 3)],
                 [tr("Test de sphéricité de Bartlett"), tr("Khi-carré approx."), fmt(chi2, 3)], ["", tr("ddl"), fint(bart[1])],
                 ["", tr("Signification"), fp(pv)]], [trf("Déterminant de la matrice de corrélation : {0}.", fmt(detR, 6))])
        r.table(tr("KMO par variable (diagonale de la matrice anti-image)"), [tr("Variable"), tr("KMO")],
                [[lab, fmt(kmo_var[i], 3)] for i, lab in enumerate(labels)])
    eig = np.sort(linalg.eigvalsh(R))[::-1]
    pa = parallel_analysis(n, p) if parallel else None
    if criterion in (tr("Nombre de facteurs fixé"), "Nombre de facteurs fixé"):
        m = int(max(1, min(n_factors, p - 1)))
    else:
        m = int(max(1, (eig > 1).sum()))
    if extraction == tr("Composantes principales"):
        vals, vecs = linalg.eigh(R)
        idx = np.argsort(vals)[::-1][:m]
        L = vecs[:, idx] * np.sqrt(vals[idx])
        init_comm = np.ones(p)
        iters = None
    elif extraction == tr("Factorisation en axes principaux"):
        L, iters = _paf(R, m)
        init_comm = 1 - 1 / np.diag(linalg.pinv(R))
    else:
        L = _ml_loadings(R, m)
        init_comm = 1 - 1 / np.diag(linalg.pinv(R))
        iters = None
    for j in range(L.shape[1]):
        if L[:, j].sum() < 0:
            L[:, j] = -L[:, j]
    comm = (L ** 2).sum(axis=1)
    r.table(tr("Qualité de représentation"), ["", tr("Initiale"), tr("Extraction")],
            [[lab, fmt(init_comm[i], 3), fmt(comm[i], 3)] for i, lab in enumerate(labels)],
            [trf("Méthode d'extraction : {0}.", extraction)])
    ss_ext = (L ** 2).sum(axis=0)
    P, phi = (L, None) if rotation == tr("Aucune") or m == 1 else _rotate(L, rotation)
    for j in range(P.shape[1]):
        if P[:, j].sum() < 0:
            P[:, j] = -P[:, j]
            if phi is not None:
                phi[j, :] *= -1
                phi[:, j] *= -1
    S = P @ phi if phi is not None else P
    rot_ss = (S ** 2).sum(axis=0) if phi is not None else (P ** 2).sum(axis=0)
    rows = []
    cum1 = cum2 = cum3 = 0.0
    for i in range(p):
        cum1 += 100 * eig[i] / p
        line = [str(i + 1), fmt(eig[i], 3), fmt(100 * eig[i] / p, 3), fmt(cum1, 3)]
        if i < m:
            cum2 += 100 * ss_ext[i] / p
            line += [fmt(ss_ext[i], 3), fmt(100 * ss_ext[i] / p, 3), fmt(cum2, 3)]
            if rotation != tr("Aucune") and m > 1:
                if phi is None:
                    cum3 += 100 * rot_ss[i] / p
                    line += [fmt(rot_ss[i], 3), fmt(100 * rot_ss[i] / p, 3), fmt(cum3, 3)]
                else:
                    line += [fmt(rot_ss[i], 3)]
        rows.append(line)
    head = [tr("Facteur"), tr("Valeurs propres initiales : total"), tr("% de la variance"), tr("% cumulé"),
            tr("Extraction : total"), tr("% de la variance"), tr("% cumulé")]
    if rotation != tr("Aucune") and m > 1:
        head += ([tr("Rotation : total"), tr("% de la variance"), tr("% cumulé")] if phi is None else [tr("Rotation : totalᵃ")])
    notes = [trf("Méthode d'extraction : {0}.", extraction)]
    if phi is not None:
        notes.append(tr("a. Facteurs corrélés : les sommes des carrés ne peuvent pas être additionnées pour obtenir la variance totale."))
    width = max(len(x) for x in rows)
    r.table(tr("Variance totale expliquée"), head, [x + [""] * (width - len(x)) for x in rows], notes)
    if pa is not None:
        r.table(tr("Analyse parallèle (Horn)"), [tr("Facteur"), tr("Valeur propre observée"), tr("95ᵉ centile aléatoire"), tr("À retenir")],
                [[str(i + 1), fmt(eig[i], 3), fmt(pa[i], 3), tr("Oui") if eig[i] > pa[i] else tr("Non")]
                 for i in range(min(p, 10))],
                [tr("100 jeux de données aléatoires de même taille ; on retient les facteurs dont la valeur propre dépasse celle du hasard.")])
    if scree:
        fig, ax = new_fig()
        ax.plot(range(1, p + 1), eig, marker="o", color=PALETTE[0], label=tr("Observées"))
        if pa is not None:
            ax.plot(range(1, p + 1), pa, ls="--", color=PALETTE[1], label=tr("Hasard (95ᵉ centile)"))
        ax.axhline(1, color="#999", lw=0.8)
        ax.set_xlabel(tr("Numéro du facteur"))
        ax.set_ylabel(tr("Valeur propre"))
        ax.set_xticks(range(1, p + 1))
        ax.legend(frameon=False)
        r.image(fig_png(fig), tr("Graphique des valeurs propres (éboulis)"))

    def loading_table(title, M, note):
        order = list(range(p))
        if sort and M.shape[1] > 0:
            prim = np.argmax(np.abs(M), axis=1)
            order = sorted(order, key=lambda i: (prim[i], -abs(M[i, prim[i]])))
        rows_ = [[labels[i]] + [fmt(M[i, j], 3) if abs(M[i, j]) >= suppress else "" for j in range(M.shape[1])]
                 for i in order]
        r.table(title, [""] + [str(j + 1) for j in range(M.shape[1])], rows_,
                [note, trf("Coefficients inférieurs à {0} masqués.", fmt(suppress, 2))] if suppress > 0 else [note])
    word = tr("composantes") if extraction == tr("Composantes principales") else tr("facteurs")
    loading_table(trf("Matrice des {0} (non rotée)", word), L, f"{m} {word} extrait(e)s." +
                  (trf(" Convergence en {0} itérations.", iters) if iters else ""))
    if rotation != tr("Aucune") and m > 1:
        if phi is None:
            loading_table(trf("Matrice des {0} après rotation", word), P, trf("Rotation : {0} avec normalisation de Kaiser.", rotation))
        else:
            loading_table(tr("Matrice des types (pattern)"), P, trf("Rotation : {0} avec normalisation de Kaiser.", rotation))
            loading_table(tr("Matrice des structures"), S, tr("Corrélations entre variables et facteurs."))
            r.table(trf("Matrice de corrélation des {0}", word), [""] + [str(j + 1) for j in range(m)],
                    [[str(i + 1)] + [fmt(phi[i, j], 3) for j in range(m)] for i in range(m)])
    fit_test = None
    if extraction == tr("Maximum de vraisemblance"):
        fit_test = _ml_fit_test(R, L, n)
        r.table(tr("Test d'adéquation"), [tr("Khi-carré"), tr("ddl"), tr("Sig.")],
                [[fmt(fit_test[0], 3), fint(fit_test[1]), fp(fit_test[2])]])
    if save_scores:
        Z = (X - X.mean(axis=0)) / X.std(axis=0, ddof=1)
        W = linalg.pinv(R) @ S
        scores = Z @ W
        for j in range(m):
            r.new_columns.append((ds.unique_name(f"FAC{j + 1}_1"), pd.Series(scores[:, j], index=data.index),
                                  _meta(trf("Score factoriel {0} (régression)", j + 1))))
        r.text(tr("Les scores factoriels (méthode de régression) ont été ajoutés au jeu de données."))
    _interp_fa(r, labels, eig, pa, m, P, phi, comm, kmo_total, bart, n, p, extraction, rotation, criterion, fit_test,
               suppress, ss_ext)
    return r


def _interp_fa(r, labels, eig, pa, m, P, phi, comm, kmo_total, bart, n, p, extraction, rotation, criterion, fit_test,
               suppress, ss_ext):
    if isnum(kmo_total):
        qual = _size(kmo_total, (0.5, 0.6, 0.7, 0.8, 0.9), ("inacceptable", tr("médiocre"), "moyen", "bon", tr("très bon"),
                                                            "excellent"))
        r.interp(trf("Adéquation des données : KMO = {0} ({1}) ; test de Bartlett χ²({2}) = {3}, {4}.", fr(kmo_total), qual, fint(bart[1]), fmt(bart[0], 2), ap(bart[2])) + ("" if sig(bart[2]) else tr(" Les variables sont trop peu corrélées pour une analyse factorielle.")), "detail")
        if kmo_total < 0.6:
            r.interp(trf("KMO faible ({0}) : la structure factorielle sera peu nette. Retirez les variables dont le KMO individuel est le plus bas.", fr(kmo_total)), "warn")
    var_pct = 100 * ss_ext.sum() / p
    kaiser = int((eig > 1).sum())
    r.interp(trf("{0} facteur(s) retenu(s) ({1}), expliquant {2} % de la variance totale.", m, tr("critère de Kaiser : valeurs propres > 1") if criterion not in (tr("Nombre de facteurs fixé"), "Nombre de facteurs fixé") else tr("nombre fixé"), pct(var_pct)))
    if pa is not None:
        n_pa = int(np.argmax(eig <= pa)) if np.any(eig <= pa) else p
        if n_pa != m:
            r.interp(trf("L'analyse parallèle suggère {0} facteur(s) (Kaiser : {1}). L'analyse parallèle est plus fiable que la règle des valeurs propres > 1 ; envisagez de relancer avec {2} facteur(s) (« Nombre de facteurs fixé »).", n_pa, kaiser, n_pa), "warn")
        else:
            r.interp(trf("L'analyse parallèle confirme {0} facteur(s).", n_pa), "detail")
    for j in range(P.shape[1]):
        strong = [(abs(P[i, j]), labels[i], P[i, j]) for i in range(p)
                  if abs(P[i, j]) >= max(suppress, 0.3) and np.argmax(np.abs(P[i])) == j]
        strong.sort(reverse=True)
        if strong:
            r.interp(trf("Facteur {0} : ", j + 1) + ", ".join(f"{q(lab)} ({fmt(v, 2)})" for _, lab, v in strong) + tr(". Nommez-le d'après ce que ces items ont en commun."))
    cross = [labels[i] for i in range(p) if (np.abs(P[i]) >= 0.4).sum() > 1]
    if cross:
        r.interp(tr("Saturations croisées (≥ ,40 sur plusieurs facteurs) : ") + ", ".join(q(x) for x in cross) +
                 tr(". Ces items sont ambigus."), "warn")
    weak = [labels[i] for i in range(p) if np.max(np.abs(P[i])) < 0.4]
    if weak:
        r.interp(tr("Items peu saturés (< ,40 sur tous les facteurs) : ") + ", ".join(q(x) for x in weak) + ".", "warn")
    lowc = [labels[i] for i in range(p) if comm[i] < 0.3]
    if lowc:
        r.interp(tr("Faible qualité de représentation (communauté < ,30) : ") + ", ".join(q(x) for x in lowc) + ".",
                 "detail")
    if phi is not None and m > 1:
        off = np.abs(phi[np.triu_indices(m, 1)])
        r.interp(trf("Corrélations entre facteurs jusqu'à {0}", fr(off.max()))
                 + (tr(" : faibles, une rotation orthogonale (Varimax) donnerait une solution proche.") if off.max() < 0.32
                    else tr(" : les facteurs sont liés, la rotation oblique est justifiée.")), "detail")
    elif rotation in (tr("Varimax"), tr("Quartimax"), tr("Equamax")) and m > 1:
        r.interp(tr("Rotation orthogonale : elle suppose des facteurs non corrélés. En sciences humaines, les facteurs sont souvent liés ; comparez avec une rotation oblique (Oblimin ou Promax)."), "detail")
    if fit_test and isnum(fit_test[2]):
        r.interp(trf("Test d'adéquation du maximum de vraisemblance : χ²({0}) = {1}, {2}", fint(fit_test[1]), fmt(fit_test[0], 2), ap(fit_test[2])) + (tr(" (sensible à la taille d'échantillon).") if sig(fit_test[2]) else "."),
                 "detail")
    if n < 100 or n < 5 * p:
        r.interp(trf("Échantillon réduit ({0} observations pour {1} variables) : visez au moins 100 à 200 observations et 5 à 10 par variable.", n, p), "warn")
    r.interp(trf("Une analyse factorielle exploratoire ({0}, rotation {1}) a été conduite sur {2} items (*N* = {3})", extraction.lower(), rotation.lower(), p, n) + (trf(" ; KMO = {0}, Bartlett χ²({1}) = {2}, {3}", fr(kmo_total), fint(bart[1]), fmt(bart[0], 2), ap(bart[2])) if isnum(kmo_total) else "") +
             trf(". {0} facteur(s) ont été retenus, expliquant {1} % de la variance.", m, pct(var_pct)), "apa")
    r.interp(tr("L'analyse factorielle regroupe des items qui varient ensemble en quelques dimensions sous-jacentes. L'analyse en composantes principales résume toute la variance ; la factorisation en axes principaux et le maximum de vraisemblance ne modélisent que la variance commune (analyse factorielle au sens strict). La rotation rend la solution plus lisible sans changer la variance expliquée. Une structure obtenue de façon exploratoire se confirme sur un autre échantillon (analyse factorielle confirmatoire)."), "learn")


# ====================================================================== modèles linéaires mixtes
def _mixed_fit(data, formula, re_formula, reml):
    import statsmodels.formula.api as smf
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model = smf.mixedlm(formula, data, groups=data["_s"], re_formula=re_formula)
        try:
            res = model.fit(reml=reml, method=["lbfgs", "powell"])
        except Exception as e:
            raise AnalysisError(trf("Le modèle mixte ne peut pas être estimé : {0}", e)) from e
    conv = bool(getattr(res, "converged", True)) and not any("converge" in str(w.message).lower() for w in caught)
    boundary = any("boundary" in str(w.message).lower() or "singular" in str(w.message).lower() for w in caught)
    return res, conv, boundary


def mixed_model(ds, df, dependent, subject, factors=(), covariates=(), random_slope=None, method="REML",
                interaction=True, ci=True):
    factors, covariates = list(factors), list(covariates)
    if not dependent or not subject:
        raise AnalysisError(tr("Sélectionnez une variable dépendante et la variable qui identifie les sujets (groupes)."))
    if not factors and not covariates:
        raise AnalysisError(tr("Sélectionnez au moins un facteur ou une covariable (effets fixes)."))
    need_numeric(ds, [dependent] + covariates)
    if random_slope and random_slope not in covariates:
        raise AnalysisError(tr("La pente aléatoire doit porter sur une des covariables."))
    r = Result(tr("Modèle linéaire mixte"))
    data = pd.DataFrame({"_y": num(df, dependent), "_s": _cat(df[subject])}, index=df.index)
    for i, f in enumerate(factors):
        data[f"_f{i}"] = _cat(df[f])
    for j, c in enumerate(covariates):
        data[f"_c{j}"] = num(df, c)
    data = data.dropna()
    n_groups = data["_s"].nunique()
    if n_groups < 3:
        raise AnalysisError(tr("Il faut au moins 3 sujets (groupes) pour estimer un effet aléatoire."))
    levels = [_levels(df, f, data[f"_f{i}"]) for i, f in enumerate(factors)]
    for i, lv in enumerate(levels):
        if len(lv) < 2:
            raise AnalysisError(trf("Le facteur « {0} » doit avoir au moins 2 niveaux.", ds.label(factors[i])))
        data[f"_f{i}"] = pd.Categorical(data[f"_f{i}"], categories=lv)
    reml = method == "REML"
    ftermsS = [f"C(_f{i}, Sum)" for i in range(len(factors))]
    ftermsT = [f"C(_f{i}, Treatment(reference={levels[i][-1]!r}))" for i in range(len(factors))]
    joinf = " * " if interaction else " + "
    cterms = [f"_c{j}" for j in range(len(covariates))]
    rhsS = " + ".join(([joinf.join(ftermsS)] if ftermsS else []) + cterms)
    rhsT = " + ".join(([joinf.join(ftermsT)] if ftermsT else []) + cterms)
    re_formula = "1" if not random_slope else f"1 + _c{covariates.index(random_slope)}"
    resS, conv, boundary = _mixed_fit(data, "_y ~ " + rhsS, re_formula, reml)
    resT, _, _ = _mixed_fit(data, "_y ~ " + rhsT, re_formula, reml)
    N = len(data)
    k_fe = resT.k_fe
    k_re = 2 if random_slope else 1
    n_cov = k_re * (k_re + 1) // 2 + 1
    ll = float(resT.llf)
    q_par = n_cov if reml else n_cov + k_fe
    aic = -2 * ll + 2 * q_par
    bic = -2 * ll + q_par * math.log(N - k_fe if reml else N)
    per = data.groupby("_s").size()

    def nice(name):
        parts = []
        for part in name.split(":"):
            m = re.match(r"C\(_f(\d+),.*\)(?:\[[TS]\.(.+)\])?$", part)
            mc = re.match(r"_c(\d+)$", part)
            if part == "Intercept":
                parts.append(tr("Constante"))
            elif m:
                f = factors[int(m.group(1))]
                parts.append(ds.label(f) + (f" = {ds.value_label(f, m.group(2))}" if m.group(2) else ""))
            elif mc:
                parts.append(ds.label(covariates[int(mc.group(1))]))
            else:
                parts.append(part)
        return " × ".join(parts)
    r.table(tr("Dimension du modèle"), ["", tr("Valeur")],
            [[tr("Observations utilisées"), fint(N)], [trf("Sujets ({0})", ds.label(subject)), fint(n_groups)],
             [tr("Observations par sujet (min – max)"), f"{int(per.min())} – {int(per.max())}"],
             [tr("Paramètres des effets fixes"), fint(k_fe)], [tr("Paramètres de covariance"), fint(n_cov)],
             [tr("Effets aléatoires"), tr("Constante") + (trf(" + pente de {0}", ds.label(random_slope)) if random_slope else "")],
             [tr("Estimation"), tr("Maximum de vraisemblance restreint (REML)") if reml else tr("Maximum de vraisemblance (ML)")]])
    r.table(tr("Critères d'information"), [tr("Critère"), tr("Valeur")],
            [[tr("-2 log-vraisemblance") + (tr(" restreinte") if reml else ""), fmt(-2 * ll, 3)],
             [tr("Critère d'information d'Akaike (AIC)"), fmt(aic, 3)], [tr("Critère bayésien de Schwarz (BIC)"), fmt(bic, 3)]],
            [tr("Les critères d'information se comparent entre modèles estimés sur les mêmes données (plus petit = meilleur)") + (tr("; avec REML, seulement entre modèles ayant les mêmes effets fixes.") if reml else ".")])
    # tests de type III (Wald) à partir du codage en somme
    names = list(resS.fe_params.index)
    covS = resS.cov_params().iloc[:k_fe, :k_fe].values
    terms = {}
    for nm in names:
        if nm == "Intercept":
            continue
        base = ":".join(part.split("[")[0] for part in nm.split(":"))
        terms.setdefault(base, []).append(names.index(nm))
    t_rows, tests = [], {}
    for base, idx in terms.items():
        b = resS.fe_params.values[idx]
        V = covS[np.ix_(idx, idx)]
        w = float(b @ linalg.pinv(V) @ b)
        d = len(idx)
        pv = float(stats.chi2.sf(w, d))
        tests[nice(base)] = (w, d, pv)
        t_rows.append([nice(base), fint(d), fmt(w, 3), fmt(w / d, 3), fp(pv)])
    r.table(tr("Tests de type III des effets fixes"), [tr("Source"), tr("ddl"), tr("Khi-carré de Wald"), tr("F (= χ²/ddl)"), tr("Sig.")], t_rows,
            [trf("Variable dépendante : {0}.", ds.label(dependent)), tr("Tests de Wald (asymptotiques) ; SPSS utilise un F avec ddl de Satterthwaite, très proche quand le nombre de sujets est suffisant.")])
    z = stats.norm.ppf(0.975)
    est_rows, fixed = [], []
    covT = resT.cov_params().iloc[:k_fe, :k_fe].values
    for i, nm in enumerate(resT.fe_params.index):
        b, se = float(resT.fe_params.iloc[i]), math.sqrt(covT[i, i])
        zz = b / se if se else np.nan
        pv = float(2 * stats.norm.sf(abs(zz))) if isnum(zz) else np.nan
        fixed.append((nice(nm), b, se, pv))
        est_rows.append([nice(nm), fmt(b, 3), fmt(se, 3), fmt(zz, 3), fp(pv)] +
                        ([fmt(b - z * se, 3), fmt(b + z * se, 3)] if ci else []))
    r.table(tr("Estimations des effets fixes"), [tr("Paramètre"), tr("Estimation"), tr("Erreur std."), "z", tr("Sig.")] +
            ([tr("IC 95 % inférieur"), tr("IC 95 % supérieur")] if ci else []), est_rows,
            [tr("Les modalités de référence des facteurs sont les dernières : ")
             + ", ".join(f"{ds.label(f)} = {ds.value_label(f, levels[i][-1])}" for i, f in enumerate(factors)) + "."
             if factors else trf("Variable dépendante : {0}.", ds.label(dependent))])
    cov_re = np.asarray(resT.cov_re)
    resid_var = float(resT.scale)
    cv_rows = [[tr("Résidu"), "", fmt(resid_var, 3)], [trf("Constante [sujet = {0}]", ds.label(subject)), tr("Variance"),
                                                   fmt(cov_re[0, 0], 3)]]
    if random_slope:
        cv_rows.append([trf("Pente de {0} [sujet]", ds.label(random_slope)), tr("Variance"), fmt(cov_re[1, 1], 3)])
        cv_rows.append([tr("Constante – pente"), tr("Covariance"), fmt(cov_re[0, 1], 3)])
    icc = cov_re[0, 0] / (cov_re[0, 0] + resid_var) if (cov_re[0, 0] + resid_var) > 0 else np.nan
    r.table(tr("Estimations des paramètres de covariance"), [tr("Paramètre"), "", tr("Estimation")], cv_rows,
            [trf("Corrélation intraclasse (constante) : CCI = {0}", fmt(icc, 3)) + (tr(" (calculée à la moyenne de la covariable de pente).") if random_slope else ".")])
    lr = (np.nan, np.nan)
    try:
        import statsmodels.formula.api as smf
        ols = smf.ols("_y ~ " + rhsT, data).fit()
        ll_ols = _ols_reml_ll(ols) if reml else float(ols.llf)
        stat = max(0.0, 2 * (ll - ll_ols))
        dfx = n_cov - 1
        lr = (stat, 0.5 * float(stats.chi2.sf(stat, dfx)) if dfx == 1 else float(stats.chi2.sf(stat, dfx)))
        r.table(tr("Test des effets aléatoires (rapport de vraisemblance)"), [tr("Comparaison"), tr("Khi-carré"), tr("ddl"), tr("Sig.")],
                [[tr("Modèle mixte vs régression ordinaire (sans effet aléatoire)"), fmt(stat, 3), fint(dfx), fp(lr[1])]],
                [tr("p divisé par deux pour une variance testée à la frontière (0).") if dfx == 1 else
                 tr("Test conservateur (variances testées à la frontière).")])
    except Exception as exc:         # modèle sans effet aléatoire non estimable : le reste du modèle reste valide
        lr = (np.nan, np.nan)
        r.interp(trf("Le test des effets aléatoires n'a pas pu être calculé ({0}).", exc), "warn")
    _interp_mixed(r, ds, dependent, subject, factors, covariates, random_slope, tests, fixed, icc, lr, conv, boundary,
                  n_groups, N, per, reml)
    return r


def _ols_reml_ll(ols):
    """Log-vraisemblance restreinte d'un modèle linéaire ordinaire (pour comparer avec un modèle mixte REML)."""
    X = ols.model.exog
    n, p = X.shape
    sse = float(ols.ssr)
    s2 = sse / (n - p)
    _, logdet = np.linalg.slogdet(X.T @ X)
    return float(-0.5 * ((n - p) * math.log(2 * math.pi * s2) + logdet + (n - p)))


def _interp_mixed(r, ds, dependent, subject, factors, covariates, random_slope, tests, fixed, icc, lr, conv, boundary,
                  n_groups, N, per, reml):
    dv = q(ds.label(dependent))
    apa = []
    for name, (w, d, p) in tests.items():
        txt = f"χ²({d}) = {fmt(w, 2)}, {ap(p)}"
        apa.append(f"{name}, {txt}")
        if sig(p):
            r.interp(trf("Effet fixe significatif de {0} sur {1} ({2}).", q(name), dv, txt))
        else:
            r.interp(trf("Pas d'effet fixe significatif de {0} ({1}).", q(name), txt), "detail")
    for name, b, se, p in fixed:
        if name == tr("Constante") or not sig(p):
            continue
        r.interp(trf("{0} : estimation = {1} (*ES* = {2}, {3})", q(name), fmt(b, 2), fmt(se, 2), ap(p))
                 + (tr(" ; par rapport à la modalité de référence.") if "=" in name else tr(" par unité.")), "detail")
    if isnum(icc):
        r.interp(trf("Corrélation intraclasse = {0} : {1} % de la variance non expliquée par les effets fixes se situe entre les sujets ({2}). ", fr(icc), pct(100 * icc), ds.label(subject))
                 + (tr("Les mesures d'un même sujet se ressemblent nettement : le modèle mixte est justifié.") if icc > 0.1
                    else tr("Les mesures d'un même sujet se ressemblent peu.")))
    if isnum(lr[1]):
        r.interp(trf("Le modèle avec effet(s) aléatoire(s) s'ajuste {0} qu'une régression ordinaire (χ² = {1}, {2}).", tr("significativement mieux") if sig(lr[1]) else tr("pas mieux"), fmt(lr[0], 2), ap(lr[1])), "detail")
    if not conv:
        r.interp(tr("L'algorithme d'estimation n'a pas convergé correctement : simplifiez la structure aléatoire (retirez la pente aléatoire) ou vérifiez l'échelle des covariables."), "warn")
    if boundary:
        r.interp(tr("Une variance aléatoire est estimée à la frontière (proche de 0) : cet effet aléatoire n'est probablement pas nécessaire."), "warn")
    if n_groups < 20:
        r.interp(trf("Seulement {0} sujets : les variances aléatoires sont estimées avec peu de précision (visez 20 à 30 sujets ou plus).", n_groups), "warn")
    if per.min() < per.max():
        r.interp(trf("Nombre de mesures variable selon les sujets ({0} à {1}) : le modèle mixte utilise toutes les mesures disponibles, contrairement à l'ANOVA à mesures répétées.", int(per.min()), int(per.max())), "detail")
    r.interp(trf("Un modèle linéaire mixte ({0}) avec une constante aléatoire par {1}", 'REML' if reml else 'ML', ds.label(subject)) + (trf(" et une pente aléatoire de {0}", ds.label(random_slope)) if random_slope else "")
             + trf(" a été estimé sur {0} observations de {1} sujets. Effets fixes : ", N, n_groups) + " ; ".join(apa)
             + (trf(". CCI = {0}.", fr(icc)) if isnum(icc) else "."), "apa")
    r.interp(tr("Un modèle mixte combine des effets fixes (les variables dont on veut estimer l'effet) et des effets aléatoires (les différences entre sujets, considérés comme tirés d'une population). Il convient aux mesures répétées et aux données emboîtées (élèves dans des classes), tolère des mesures manquantes et exige des données au format long : une ligne par mesure (Données › Restructurer)."), "learn")


# ====================================================================== classification : k-moyennes
def _zdata(data, standardize):
    X = data.values.astype(float)
    if standardize:
        sd = X.std(axis=0, ddof=1)
        sd[sd == 0] = 1
        return (X - X.mean(axis=0)) / sd
    return X


def _profile_words(zc, labels):
    hi = [labels[j] for j in np.argsort(-zc) if zc[j] >= 0.5]
    lo = [labels[j] for j in np.argsort(zc) if zc[j] <= -0.5]
    parts = []
    if hi:
        parts.append(tr("élevé(e)s pour ") + ", ".join(q(x) for x in hi))
    if lo:
        parts.append(tr("bas(ses) pour ") + ", ".join(q(x) for x in lo))
    return " ; ".join(parts) if parts else tr("proche de la moyenne sur toutes les variables")


def size_sil(s):
    return _size(s, (0.25, 0.5, 0.7), (tr("faible (structure peu nette)"), "moyenne", "bonne", "forte"))


def kmeans_cluster(ds, df, variables, k=3, standardize=True, anova=True, compare=False, save=()):
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    variables = list(variables)
    need(variables, 1)
    need_numeric(ds, variables)
    k = int(k)
    r = Result(tr("Classification en k-moyennes"))
    data = pd.DataFrame({v: num(df, v) for v in variables}, index=df.index).dropna()
    n = len(data)
    if n <= k:
        raise AnalysisError(tr("Il faut plus d'observations complètes que de classes."))
    Z = _zdata(data, standardize)
    km = KMeans(n_clusters=k, n_init=50, random_state=1).fit(Z)
    lab = km.labels_
    order = np.argsort([-(lab == j).sum() for j in range(k)])
    remap = {old: new for new, old in enumerate(order)}
    lab = np.array([remap[x] for x in lab])
    centers_z = km.cluster_centers_[order]
    labels = [ds.label(v) for v in variables]
    X = data.values.astype(float)
    zall = (X - X.mean(axis=0)) / np.where(X.std(axis=0, ddof=1) == 0, 1, X.std(axis=0, ddof=1))
    centers = np.array([X[lab == j].mean(axis=0) for j in range(k)])
    zc = np.array([zall[lab == j].mean(axis=0) for j in range(k)])
    r.table(tr("Centres de classes finaux"), [""] + [trf("Classe {0}", j + 1) for j in range(k)],
            [[labels[i]] + [fmt(centers[j, i], 3) for j in range(k)] for i in range(len(variables))],
            [tr("Moyennes dans les unités d'origine.") + (tr(" La classification a été faite sur les scores Z.") if standardize
                                                      else "")])
    if standardize:
        r.table(tr("Centres de classes (scores Z)"), [""] + [trf("Classe {0}", j + 1) for j in range(k)],
                [[labels[i]] + [fmt(zc[j, i], 2) for j in range(k)] for i in range(len(variables))],
                [tr("Écarts à la moyenne de l'échantillon en écarts types : lecture du profil de chaque classe.")])
    D = np.sqrt(((centers_z[:, None, :] - centers_z[None, :, :]) ** 2).sum(-1))
    r.table(tr("Distances entre les centres de classes finaux"), [tr("Classe")] + [str(j + 1) for j in range(k)],
            [[str(i + 1)] + ["" if i == j else fmt(D[i, j], 3) for j in range(k)] for i in range(k)])
    if anova and k > 1:
        rows = []
        for i, v in enumerate(variables):
            groups = [X[lab == j, i] for j in range(k)]
            ssb = sum(len(g) * (g.mean() - X[:, i].mean()) ** 2 for g in groups)
            ssw = sum(((g - g.mean()) ** 2).sum() for g in groups)
            F = (ssb / (k - 1)) / (ssw / (n - k)) if ssw > 0 else np.nan
            rows.append([labels[i], fmt(ssb / (k - 1), 3), fint(k - 1), fmt(ssw / (n - k), 3), fint(n - k), fmt(F, 3),
                         fp(stats.f.sf(F, k - 1, n - k)) if isnum(F) else ""])
        r.table(tr("ANOVA"), ["", tr("Carré moyen (classes)"), tr("ddl"), tr("Carré moyen (erreur)"), tr("ddl"), "F", tr("Sig.")], rows,
                [tr("Les tests F sont seulement descriptifs : les classes ont été construites pour maximiser les différences ; les valeurs p ne peuvent pas être interprétées comme des tests d'hypothèse.")])
    counts = [int((lab == j).sum()) for j in range(k)]
    r.table(tr("Nombre d'observations dans chaque classe"), [tr("Classe"), "N", "%"],
            [[str(j + 1), fint(c), pct(100 * c / n)] for j, c in enumerate(counts)] + [[tr("Total"), fint(n), "100,0"]])
    sil = float(silhouette_score(Z, lab)) if 1 < k < n else np.nan
    r.text(trf("Coefficient de silhouette moyen : {0} (de -1 à 1 ; plus il est élevé, plus les classes sont nettes).", fmt(sil, 3)))
    best_k = None
    if compare:
        rows, sils, inert = [], [], []
        ks = list(range(2, min(9, n)))
        for kk in ks:
            m_ = KMeans(n_clusters=kk, n_init=20, random_state=1).fit(Z)
            s_ = float(silhouette_score(Z, m_.labels_))
            sils.append(s_)
            inert.append(float(m_.inertia_))
            rows.append([str(kk), fmt(m_.inertia_, 2), fmt(s_, 3)])
        best_k = ks[int(np.argmax(sils))]
        r.table(tr("Comparaison du nombre de classes"), ["k", tr("Somme des carrés intra-classes"), tr("Silhouette moyenne")], rows,
                [trf("Silhouette maximale pour k = {0}.", best_k)])
        fig, ax = new_fig()
        ax.plot(ks, inert, marker="o", color=PALETTE[0])
        ax.set_xlabel(tr("Nombre de classes (k)"))
        ax.set_ylabel(tr("Somme des carrés intra-classes"))
        ax2 = ax.twinx()
        ax2.plot(ks, sils, marker="s", color=PALETTE[1])
        ax2.set_ylabel(tr("Silhouette moyenne"), color=PALETTE[1])
        r.image(fig_png(fig), tr("Méthode du coude et silhouette"))
    if len(variables) >= 2:
        fig, ax = new_fig()
        i1, i2 = 0, 1
        for j in range(k):
            ax.scatter(X[lab == j, i1], X[lab == j, i2], s=14, color=PALETTE[j % len(PALETTE)], label=trf("Classe {0}", j + 1))
        ax.scatter(centers[:, i1], centers[:, i2], marker="X", s=120, color="black")
        ax.set_xlabel(labels[i1])
        ax.set_ylabel(labels[i2])
        ax.legend(frameon=False)
        r.image(fig_png(fig), trf("Classes selon {0} et {1}", labels[i1], labels[i2]))
    if "member" in save:
        r.new_columns.append((ds.unique_name("QCL_1"), pd.Series(lab + 1, index=data.index, dtype=float),
                              _meta(tr("Classe (k-moyennes)"), "nominal", {str(j + 1): trf("Classe {0}", j + 1) for j in range(k)},
                                    0)))
    if "dist" in save:
        dist = np.sqrt(((Z - km.cluster_centers_[order][lab]) ** 2).sum(axis=1))
        r.new_columns.append((ds.unique_name("QCL_2"), pd.Series(dist, index=data.index),
                              _meta(tr("Distance au centre de la classe"))))
    r.interp(trf("{0} classes obtenues sur {1} observations : ", k, n) + ", ".join(f"classe {j + 1} = {c} ({pct(100 * c / n)} %)"
                                                                        for j, c in enumerate(counts)) + ".")
    for j in range(k):
        r.interp(trf("Classe {0} : valeurs {1}.", j + 1, _profile_words(zc[j], labels)))
    if isnum(sil):
        r.interp(trf("Silhouette moyenne = {0} : séparation {1}.", fmt(sil, 2), size_sil(sil)), "detail" if sil >= 0.25 else "warn")
    if best_k and best_k != k:
        r.interp(trf("La silhouette est maximale pour k = {0} : comparez cette solution, en gardant celle qui a le plus de sens théorique.", best_k), "warn")
    small = [j + 1 for j, c in enumerate(counts) if c < max(5, 0.05 * n)]
    if small:
        r.interp(tr("Classe(s) de très petite taille : ") + ", ".join(str(x) for x in small) + tr(" (valeurs atypiques ?)."),
                 "warn")
    if not standardize and len(variables) > 1:
        r.interp(tr("Variables non standardisées : celles qui ont la plus grande dispersion dominent le calcul des distances."), "warn")
    r.interp(trf("Une classification en k-moyennes (k = {0}{1}) sur ", k, tr(", variables standardisées") if standardize else '')
             + ", ".join(labels) + trf(" a produit {0} classes de ", k) + ", ".join(str(c) for c in counts)
             + trf(" observations (silhouette moyenne = {0}).", fmt(sil, 2)), "apa")
    r.interp(tr("Les k-moyennes répartissent les observations en k classes en minimisant les distances au centre de chaque classe. Le nombre de classes est choisi par l'analyste (coude, silhouette, sens théorique) ; le résultat dépend des variables retenues et de leur standardisation. Décrivez chaque classe par son profil et validez-la avec d'autres variables."), "learn")
    return r


# ====================================================================== classification hiérarchique
CLUSTER_METHODS = {tr("Ward"): "ward", tr("Liaison moyenne (inter-groupes)"): "average",
                   tr("Liaison complète (voisin le plus éloigné)"): "complete",
                   tr("Liaison simple (plus proche voisin)"): "single", tr("Centroïde"): "centroid"}
CLUSTER_METRICS = {tr("Euclidienne au carré"): "sqeuclidean", tr("Euclidienne"): "euclidean", tr("Manhattan (city-block)"): "cityblock"}


def hierarchical_cluster(ds, df, variables, method=tr("Ward"), metric=tr("Euclidienne au carré"), standardize=True, k_min=2,
                         k_max=5, dendro=True, schedule=True, save_k=0, label_var=None):
    from scipy.cluster.hierarchy import dendrogram, fcluster, linkage
    from scipy.spatial.distance import pdist
    variables = list(variables)
    need(variables, 1)
    need_numeric(ds, variables)
    r = Result(tr("Classification hiérarchique"))
    data = pd.DataFrame({v: num(df, v) for v in variables}, index=df.index).dropna()
    n = len(data)
    if n < 3:
        raise AnalysisError(tr("Il faut au moins 3 observations complètes."))
    if n > 3000:
        raise AnalysisError(tr("Plus de 3 000 observations : utilisez plutôt les k-moyennes (la classification hiérarchique devient trop lente et illisible)."))
    Z = _zdata(data, standardize)
    meth = CLUSTER_METHODS[method]
    if meth in ("ward", "centroid"):
        Lk = linkage(Z, method=meth, metric="euclidean")
        coef = np.cumsum(Lk[:, 2] ** 2 / 2) if meth == "ward" else Lk[:, 2] ** 2
        coef_name = (tr("Coefficient (somme des carrés intra-classes cumulée)") if meth == "ward"
                     else tr("Coefficient (distance euclidienne au carré entre centroïdes)"))
    else:
        Lk = linkage(pdist(Z, CLUSTER_METRICS[metric]), method=meth)
        coef = Lk[:, 2]
        coef_name = trf("Coefficient ({0})", metric.lower())
    case_ids = list(range(1, n + 1))
    if label_var:
        names_ = df.loc[data.index, label_var].map(lambda x: vkey(x) if not (isinstance(x, float) and math.isnan(x))
                                                   else "").tolist()
    else:
        names_ = [str(i) for i in case_ids]
    rep = {i: i + 1 for i in range(n)}
    last_stage = {}
    rows = []
    for t in range(n - 1):
        a, b = int(Lk[t, 0]), int(Lk[t, 1])
        ra, rb = rep[a], rep[b]
        lo_, hi_ = min(ra, rb), max(ra, rb)
        sa = last_stage.get(lo_, 0)
        sb = last_stage.get(hi_, 0)
        rep[n + t] = lo_
        rows.append([str(t + 1), str(lo_), str(hi_), fmt(coef[t], 3), str(sa), str(sb), ""])
        last_stage[lo_] = t + 1
        last_stage.pop(hi_, None)
    for t, row in enumerate(rows):
        c = int(row[1])
        nxt = next((u + 1 for u in range(t + 1, n - 1) if int(rows[u][1]) == c or int(rows[u][2]) == c), 0)
        row[6] = str(nxt)
    if schedule:
        shown = rows if n <= 40 else rows[-25:]
        r.table(tr("Chaîne des agrégations"), [tr("Étape"), tr("Classe 1"), tr("Classe 2"), coef_name, tr("Étape où la classe 1 apparaît"),
                                           tr("Étape où la classe 2 apparaît"), tr("Étape suivante")], shown,
                ([] if n <= 40 else [trf("Seules les 25 dernières étapes sur {0} sont affichées.", n - 1)]) +
                [tr("Les classes sont désignées par le numéro de leur premier élément.")])
    k_min, k_max = int(max(2, k_min)), int(min(max(k_min, k_max), n - 1))
    member = {kk: fcluster(Lk, kk, criterion="maxclust") for kk in range(k_min, k_max + 1)}
    rows = []
    for kk, m_ in member.items():
        counts = pd.Series(m_).value_counts().sort_index()
        rows.append([trf("{0} classes", kk)] + [", ".join(f"{i}: {c}" for i, c in counts.items())])
    r.table(tr("Effectifs des classes selon la solution"), [tr("Solution"), tr("Classe : N")], rows)
    if n <= 60 and k_max - k_min <= 4:
        r.table(tr("Appartenance aux classes"), [tr("Observation")] + [trf("{0} classes", kk) for kk in member],
                [[names_[i]] + [str(member[kk][i]) for kk in member] for i in range(n)])
    tail = min(10, n - 1)
    jumps = np.diff(coef[-(tail + 1):]) if n - 1 > tail else np.diff(coef)
    sugg = None
    if len(jumps):
        idx = int(np.argmax(jumps))
        t_cost = (len(coef) - len(jumps) - 1) + idx + 1
        sugg = max(2, min(n - t_cost, n - 1))
    if dendro:
        fig, ax = new_fig(7.5, 4.6)
        kwargs = {"truncate_mode": "lastp", "p": 30, "show_contracted": True} if n > 40 else {"labels": names_}
        dendrogram(Lk, ax=ax, color_threshold=None, above_threshold_color=PALETTE[0], **kwargs)
        ax.set_ylabel(tr("Distance d'agrégation"))
        ax.set_xlabel(tr("Observations") + (tr(" (branches regroupées ; effectifs entre parenthèses)") if n > 40 else ""))
        r.image(fig_png(fig), trf("Dendrogramme ({0})", method))
    labels = [ds.label(v) for v in variables]
    show_k = save_k if save_k else (sugg or k_min)
    m_show = fcluster(Lk, show_k, criterion="maxclust")
    X = data.values.astype(float)
    zall = (X - X.mean(axis=0)) / np.where(X.std(axis=0, ddof=1) == 0, 1, X.std(axis=0, ddof=1))
    prof = []
    for c in sorted(set(m_show)):
        prof.append([str(c), fint((m_show == c).sum())] + [fmt(X[m_show == c, i].mean(), 2) for i in range(len(labels))])
    r.table(trf("Profil des classes (solution à {0} classes)", show_k), [tr("Classe"), "N"] + labels, prof, [tr("Moyennes.")])
    if save_k:
        r.new_columns.append((ds.unique_name(f"CLU{save_k}_1"), pd.Series(member.get(save_k, fcluster(
            Lk, save_k, criterion="maxclust")).astype(float), index=data.index),
            _meta(trf("Classe ({0}, {1} classes)", method, save_k), "nominal", {str(j): trf("Classe {0}", j) for j in range(1, save_k + 1)},
                  0)))
    if sugg:
        r.interp(trf("Le plus grand saut du coefficient d'agrégation dans les dernières étapes suggère environ {0} classes : au-delà, on réunit des classes très différentes.", sugg))
    for c in sorted(set(m_show)):
        zc = zall[m_show == c].mean(axis=0)
        r.interp(trf("Solution à {0} classes – classe {1} ({2} obs.) : valeurs {3}.", show_k, c, int((m_show == c).sum()), _profile_words(zc, labels)), "detail")
    if meth == "single":
        r.interp(tr("La liaison simple produit souvent un « effet de chaîne » (une grande classe absorbant les autres) ; Ward ou la liaison moyenne donnent des classes plus équilibrées."), "warn")
    if not standardize and len(variables) > 1:
        r.interp(tr("Variables non standardisées : les variables les plus dispersées dominent les distances."), "warn")
    counts = pd.Series(m_show).value_counts()
    if counts.min() < max(3, 0.05 * n):
        r.interp(tr("Une classe très petite apparaît : il s'agit peut-être d'observations atypiques."), "warn")
    r.interp(trf("Une classification hiérarchique ascendante (méthode {0}", method)
             + ("" if meth in ("ward", "centroid") else trf(", distance {0}", metric.lower()))
             + trf("{0}) a été réalisée sur {1} observations à partir de ", tr(", variables standardisées") if standardize else '', n)
             + ", ".join(labels) + trf(". La solution à {0} classes a été retenue.", show_k), "apa")
    r.interp(tr("La classification hiérarchique part de chaque observation isolée et fusionne pas à pas les classes les plus proches ; le dendrogramme montre ces fusions. On coupe l'arbre là où les fusions deviennent coûteuses (grand saut du coefficient). Ward est le choix le plus courant avec des variables continues ; la solution peut ensuite servir de point de départ aux k-moyennes."), "learn")
    return r


# ====================================================================== analyse discriminante
def discriminant(ds, df, group, predictors, priors=tr("Égales"), box=True, loo=True, fisher=False, save=()):
    predictors = list(predictors)
    if not group or not predictors:
        raise AnalysisError(tr("Sélectionnez une variable de regroupement et au moins une variable indépendante."))
    need_numeric(ds, predictors)
    r = Result(tr("Analyse discriminante"))
    data = pd.DataFrame({v: num(df, v) for v in predictors}, index=df.index)
    data["_g"] = _cat(df[group])
    data = data.dropna()
    glev = _levels(df, group, data["_g"])
    if len(glev) < 2:
        raise AnalysisError(tr("La variable de regroupement doit avoir au moins 2 groupes."))
    G = data["_g"].values
    X = data[predictors].values.astype(float)
    n, p = X.shape
    g = len(glev)
    ns = np.array([(G == k).sum() for k in glev])
    if (ns < 2).any():
        raise AnalysisError(tr("Chaque groupe doit compter au moins 2 observations."))
    if n - g < p:
        raise AnalysisError(tr("Pas assez d'observations pour le nombre de variables."))
    labels = [ds.label(v) for v in predictors]
    glab = [ds.value_label(group, k) for k in glev]
    means = np.array([X[G == k].mean(axis=0) for k in glev])
    gm = X.mean(axis=0)
    W = sum(((X[G == k] - means[i]).T @ (X[G == k] - means[i])) for i, k in enumerate(glev))
    T = (X - gm).T @ (X - gm)
    B = T - W
    rows = []
    for i, k in enumerate(glev):
        for j, v in enumerate(labels):
            rows.append([glab[i] if j == 0 else "", v, fmt(means[i, j], 3), fmt(X[G == k, j].std(ddof=1), 3),
                         fint(ns[i])])
    for j, v in enumerate(labels):
        rows.append([tr("Total") if j == 0 else "", v, fmt(gm[j], 3), fmt(X[:, j].std(ddof=1), 3), fint(n)])
    r.table(tr("Statistiques de groupe"), [ds.label(group), "", tr("Moyenne"), tr("Écart type"), tr("N valide")], rows)
    eq_rows, uni = [], []
    for j, v in enumerate(labels):
        lam = W[j, j] / T[j, j] if T[j, j] > 0 else np.nan
        F = ((T[j, j] - W[j, j]) / (g - 1)) / (W[j, j] / (n - g)) if W[j, j] > 0 else np.nan
        pv = float(stats.f.sf(F, g - 1, n - g)) if isnum(F) else np.nan
        uni.append((v, lam, F, pv))
        eq_rows.append([v, fmt(lam, 3), fmt(F, 3), fint(g - 1), fint(n - g), fp(pv)])
    r.table(tr("Tests d'égalité des moyennes des groupes"), ["", tr("Lambda de Wilks"), "F", tr("ddl1"), tr("ddl2"), tr("Sig.")], eq_rows)
    bm = box_m(X, G) if box else (np.nan,) * 5
    if box and isnum(bm[0]):
        r.table(tr("Test M de Box"), [tr("M de Box"), tr("F approx."), tr("ddl1"), tr("ddl2"), tr("Sig.")],
                [[fmt(bm[0], 3), fmt(bm[1], 3), fint(bm[2]), fmt(bm[3], 3), fp(bm[4])]],
                [tr("Teste l'égalité des matrices de covariance des groupes.")])
    try:
        vals, vecs = linalg.eigh(B, W)
    except linalg.LinAlgError as e:
        raise AnalysisError(tr("La matrice intra-groupes est singulière : des variables sont redondantes ou constantes dans un groupe.")) from e
    order = np.argsort(vals)[::-1]
    nf = min(g - 1, p)
    lam = np.clip(vals[order][:nf], 0, None)
    V = vecs[:, order][:, :nf]
    raw = V * math.sqrt(n - g)
    const = -gm @ raw
    scores = X @ raw + const
    for j in range(nf):
        if means[0] @ raw[:, j] + const[j] > 0:
            raw[:, j], const[j], scores[:, j] = -raw[:, j], -const[j], -scores[:, j]
    tot = lam.sum()
    r.table(tr("Valeurs propres"), [tr("Fonction"), tr("Valeur propre"), tr("% de la variance"), tr("% cumulé"), tr("Corrélation canonique")],
            [[str(j + 1), fmt(lam[j], 3), fmt(100 * lam[j] / tot, 1), fmt(100 * lam[:j + 1].sum() / tot, 1),
              fmt(math.sqrt(lam[j] / (1 + lam[j])), 3)] for j in range(nf)])
    wl_rows, wl = [], []
    for j in range(nf):
        L = float(np.prod(1 / (1 + lam[j:])))
        chi2 = -(n - 1 - (p + g) / 2) * math.log(L)
        d = (p - j) * (g - j - 1)
        pv = float(stats.chi2.sf(chi2, d))
        wl.append((L, chi2, d, pv))
        wl_rows.append([f"{j + 1}" + (trf(" à {0}", nf) if j < nf - 1 else ""), fmt(L, 3), fmt(chi2, 3), fint(d), fp(pv)])
    r.table(tr("Lambda de Wilks"), [tr("Test de la ou des fonctions"), tr("Lambda de Wilks"), tr("Khi-carré"), tr("ddl"), tr("Sig.")], wl_rows)
    std = raw * np.sqrt(np.diag(W) / (n - g))[:, None]
    r.table(tr("Coefficients des fonctions discriminantes canoniques standardisées"), [""] + [str(j + 1) for j in range(nf)],
            [[labels[i]] + [fmt(std[i, j], 3) for j in range(nf)] for i in range(p)])
    Sw = W / (n - g)
    struct = (Sw @ raw) / np.sqrt(np.diag(Sw))[:, None]
    ordr = sorted(range(p), key=lambda i: (int(np.argmax(np.abs(struct[i]))), -np.max(np.abs(struct[i]))))
    r.table(tr("Matrice de structure"), [""] + [str(j + 1) for j in range(nf)],
            [[labels[i]] + [fmt(struct[i, j], 3) for j in range(nf)] for i in ordr],
            [tr("Corrélations intra-groupes combinées entre les variables et les fonctions discriminantes, classées par taille de corrélation dans chaque fonction.")])
    r.table(tr("Coefficients des fonctions discriminantes canoniques (non standardisés)"),
            [""] + [str(j + 1) for j in range(nf)],
            [[labels[i]] + [fmt(raw[i, j], 3) for j in range(nf)] for i in range(p)] +
            [[tr("(Constante)")] + [fmt(const[j], 3) for j in range(nf)]])
    cent = np.array([scores[G == k].mean(axis=0) for k in glev])
    r.table(tr("Fonctions aux barycentres des groupes"), [ds.label(group)] + [str(j + 1) for j in range(nf)],
            [[glab[i]] + [fmt(cent[i, j], 3) for j in range(nf)] for i in range(g)])
    pri = np.full(g, 1 / g) if priors == tr("Égales") else ns / n
    r.table(tr("Probabilités a priori des groupes"), [ds.label(group), tr("A priori"), "N"],
            [[glab[i], fmt(pri[i], 3), fint(ns[i])] for i in range(g)])
    Swi = linalg.pinv(Sw)
    coefs = means @ Swi
    consts = -0.5 * np.einsum("ij,ij->i", coefs, means) + np.log(pri)
    if fisher:
        r.table(tr("Coefficients des fonctions de classement (Fisher)"), [""] + glab,
                [[labels[i]] + [fmt(coefs[k, i], 3) for k in range(g)] for i in range(p)] +
                [[tr("(Constante)")] + [fmt(consts[k], 3) for k in range(g)]], [tr("Fonctions discriminantes linéaires de Fisher.")])
    pred = np.argmax(X @ coefs.T + consts, axis=1)
    gi = np.array([glev.index(x) for x in G])

    def ctable(pr):
        rows_ = []
        for i in range(g):
            m = gi == i
            rows_.append([glab[i]] + [fint(((pr == j) & m).sum()) for j in range(g)] + [fint(m.sum())])
        for i in range(g):
            m = gi == i
            rows_.append([f"{glab[i]} (%)"] + [pct(100 * ((pr == j) & m).sum() / m.sum()) for j in range(g)] + ["100,0"])
        return rows_
    acc = 100 * (pred == gi).mean()
    notes = [trf("{0} % des observations d'origine classées correctement.", pct(acc))]
    rows = ctable(pred)
    acc_cv = np.nan
    if loo:
        pred_cv = np.empty(n, int)
        for i in range(n):
            m = np.ones(n, bool)
            m[i] = False
            Xm, Gm = X[m], gi[m]
            mu = np.array([Xm[Gm == k].mean(axis=0) for k in range(g)])
            Wm = sum(((Xm[Gm == k] - mu[k]).T @ (Xm[Gm == k] - mu[k])) for k in range(g)) / (n - 1 - g)
            Wi = linalg.pinv(Wm)
            c_ = mu @ Wi
            k_ = -0.5 * np.einsum("ij,ij->i", c_, mu) + np.log(pri)
            pred_cv[i] = int(np.argmax(c_ @ X[i] + k_))
        acc_cv = 100 * (pred_cv == gi).mean()
        notes.append(trf("{0} % des observations validées-croisées (une à une, « leave-one-out ») classées correctement.", pct(acc_cv)))
        rows += [[""] * (g + 2)] + [[(tr("Validé-croisé : ") if i == 0 else "") + x[0]] + x[1:]
                                     for i, x in enumerate(ctable(pred_cv))]
    r.table(tr("Résultats du classement"), [tr("Groupe d'origine")] + [trf("Prévu : {0}", x) for x in glab] + [tr("Total")], rows, notes)
    if nf >= 2:
        fig, ax = new_fig()
        for i, k in enumerate(glev):
            ax.scatter(scores[G == k, 0], scores[G == k, 1], s=12, color=PALETTE[i % len(PALETTE)], label=glab[i],
                       alpha=0.7)
            ax.scatter(cent[i, 0], cent[i, 1], marker="X", s=120, color=PALETTE[i % len(PALETTE)], edgecolor="black")
        ax.set_xlabel(tr("Fonction 1"))
        ax.set_ylabel(tr("Fonction 2"))
        ax.legend(frameon=False)
        r.image(fig_png(fig), tr("Fonctions discriminantes canoniques (croix = barycentres)"))
    if "group" in save:
        r.new_columns.append((ds.unique_name("Dis_1"), pd.Series(pd.to_numeric(pd.Series([glev[x] for x in pred]),
                                                                              errors="coerce").values, index=data.index),
                              _meta(tr("Groupe prévu (analyse discriminante)"), "nominal",
                                    dict(ds.var(group)["values"]), 0)))
    if "scores" in save:
        for j in range(nf):
            r.new_columns.append((ds.unique_name(trf("Dis{0}_1", j + 1)), pd.Series(scores[:, j], index=data.index),
                                  _meta(trf("Score discriminant, fonction {0}", j + 1))))
    _interp_disc(r, ds, group, labels, glab, uni, lam, wl, struct, cent, acc, acc_cv, ns, pri, bm, nf, n, p, g)
    return r


def _interp_disc(r, ds, group, labels, glab, uni, lam, wl, struct, cent, acc, acc_cv, ns, pri, bm, nf, n, p, g):
    L, chi2, d, pv = wl[0]
    cc = math.sqrt(lam[0] / (1 + lam[0]))
    txt = trf("Λ de Wilks = {0}, χ²({1}) = {2}, {3}", fmt(L, 3), d, fmt(chi2, 2), ap(pv))
    if sig(pv):
        r.interp(trf("Les variables distinguent significativement les groupes de {0} ({1}). La première fonction a une corrélation canonique de {2} ({3} % de la variance discriminante).", q(ds.label(group)), txt, fr(cc), pct(100 * lam[0] / lam.sum())))
    else:
        r.interp(trf("Les variables ne distinguent pas significativement les groupes ({0}).", txt))
    for j in range(nf):
        if j > 0 and not sig(wl[j][3]):
            r.interp(trf("La fonction {0} n'est pas significative ({1}) : seule(s) la ou les première(s) fonction(s) sont à interpréter.", j + 1, ap(wl[j][3])), "detail")
            break
        strong = [(abs(struct[i, j]), labels[i], struct[i, j]) for i in range(p) if abs(struct[i, j]) >= 0.3
                  and int(np.argmax(np.abs(struct[i]))) == j]
        strong.sort(reverse=True)
        hi = int(np.argmax(cent[:, j]))
        lo = int(np.argmin(cent[:, j]))
        if strong:
            r.interp(trf("Fonction {0} : surtout définie par ", j + 1) + ", ".join(f"{q(lab)} ({fmt(v, 2)})" for _, lab, v in
                                                                           strong)
                     + trf(" ; elle oppose {0} (barycentre {1}) à {2} ({3}).", q(glab[hi]), fmt(cent[hi, j], 2), q(glab[lo]), fmt(cent[lo, j], 2)))
    sig_uni = [f"{v} (Λ = {fmt(lam_, 3)}, {ap(p_)})" for v, lam_, F, p_ in uni if sig(p_)]
    if sig_uni:
        r.interp(tr("Prises une à une, les variables qui diffèrent entre groupes : ") + " ; ".join(sig_uni) + ".", "detail")
    prop_chance = float(((ns / n) ** 2).sum()) * 100
    r.interp(trf("Classement correct : {0} %", pct(acc)) + (trf(" (validation croisée : {0} %)", pct(acc_cv)) if isnum(acc_cv) else "")
             + trf(". Le hasard (critère de chance proportionnelle) donnerait {0} % ; on considère souvent qu'un modèle utile dépasse {1} %.", pct(prop_chance), pct(1.25 * prop_chance)))
    if isnum(acc_cv) and acc - acc_cv > 10:
        r.interp(tr("Le classement chute nettement en validation croisée : le modèle est trop ajusté à cet échantillon."),
                 "warn")
    if isnum(bm[4]) and bm[4] < 0.001:
        r.interp(trf("Le test M de Box est significatif ({0}) : les matrices de covariance diffèrent entre les groupes. L'analyse reste assez robuste avec des groupes de tailles proches ; sinon, envisagez une régression logistique.", ap(bm[4])), "warn")
    if ns.min() < 5 * p:
        r.interp(trf("Le plus petit groupe ({0} obs.) est petit au regard des {1} variables (visez au moins 5 observations par variable dans chaque groupe).", int(ns.min()), p), "warn")
    r.interp(trf("Une analyse discriminante a été menée pour distinguer les groupes de {0} à partir de ", ds.label(group))
             + ", ".join(labels) + trf(". La première fonction était {0}, {1}, corrélation canonique = {2}. Le modèle classait correctement {3} % des observations", tr("significative") if sig(pv) else tr("non significative"), txt, fr(cc), pct(acc))
             + (trf(" ({0} % en validation croisée).", pct(acc_cv)) if isnum(acc_cv) else "."), "apa")
    r.interp(tr("L'analyse discriminante cherche les combinaisons de variables qui séparent le mieux des groupes connus. La matrice de structure (corrélations variables-fonction) sert à nommer les fonctions ; les barycentres montrent quels groupes chaque fonction sépare. Elle suppose des variables à peu près normales et des matrices de covariance homogènes ; la régression logistique demande moins de conditions."), "learn")
