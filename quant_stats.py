"""OgmaLab – moteur statistique (phase 1 : procédures statistiques courantes) et rendu des résultats.

Chaque procédure reçoit le Dataset (métadonnées) et un DataFrame « propre » (valeurs manquantes → NaN,
filtre appliqué) et retourne un objet Result : une suite d'éléments (titres, textes, tableaux, figures)
sérialisable en JSON, rendu en HTML (visionneuse, export) ou en Word.
"""
from i18n import tr, trf  # noqa: E402,F401
import base64
import html
import io
import itertools
import math
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from quant_data import parse_number, vkey  # noqa: E402
import i18n
import theme

PALETTE = ["#2E6DB4", "#E07B39", "#3A9E6F", "#C44E52", "#8172B3", "#937860", "#DA8BC3", "#8C8C8C"]


class AnalysisError(Exception):
    """Erreur de paramétrage ou de données affichée telle quelle à l'utilisateur."""


# ====================================================================== formatage
def fmt(x, d=3):
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    try:
        if isinstance(x, (bool, np.bool_)):
            return tr("Oui") if x else tr("Non")
        xf = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(xf):
        return ""
    if math.isinf(xf):
        return "∞" if xf > 0 else "-∞"
    if isinstance(x, (int, np.integer)):
        return f"{int(x)}"
    return f"{xf:.{d}f}".replace(".", i18n.decimal_sep())


def fint(x):
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else str(int(round(float(x))))


def fp(p):
    """p au format APA (« < ,001 », « ,042 »)."""
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return ""
    sep = i18n.decimal_sep()
    if p < 0.001:
        return "< " + sep + "001"
    return f"{p:.3f}".replace("0.", sep).replace("1.000", "1" + sep + "000")


def fr(r):
    """Coefficient sans zéro initial (APA)."""
    if r is None or (isinstance(r, float) and math.isnan(r)):
        return ""
    s = f"{r:.3f}"
    s = s.replace("0.", ".", 1) if s.startswith(("0.", "-0.")) else s
    return s.replace(".", i18n.decimal_sep())


def pct(x):
    return fmt(x, 1)


def stars(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return ""
    return "**" if p < .01 else ("*" if p < .05 else "")


# ====================================================================== résultat
class Result:
    def __init__(self, title):
        self.title = title
        self.items = []
        self.new_columns = []      # [(nom, Series, meta|None)]

    def heading(self, text, level=3):
        self.items.append({"kind": "heading", "text": text, "level": level})

    def text(self, text):
        self.items.append({"kind": "text", "text": text})

    def table(self, title, columns, rows, notes=None):
        self.items.append({"kind": "table", "title": title, "columns": [str(c) for c in columns],
                           "rows": [[c if isinstance(c, str) else fmt(c) for c in r] for r in rows],
                           "notes": notes or []})

    def image(self, png_bytes, caption=""):
        self.items.append({"kind": "image", "png": base64.b64encode(png_bytes).decode("ascii"), "caption": caption})

    def interp(self, text, role="main"):
        """Phrase d'interprétation automatique (non affichée dans la visionneuse, lue par « Interpréter »).

        role : main (ce que montre le résultat), detail, warn (vigilance), learn (pédagogie), apa (rapport).
        Les *astérisques* marquent l'italique (symboles statistiques APA).
        """
        self.items.append({"kind": "interp", "role": role, "text": text})

    def extend(self, other):
        self.items.extend(other.items)
        self.new_columns.extend(other.new_columns)

    def to_dict(self):
        return {"title": self.title, "items": self.items}


def fig_png(fig):
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return buf.getvalue()


def new_fig(w=6.4, h=4.2):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return fig, ax


# ====================================================================== aides à l'interprétation
# Seuils conventionnels (Cohen, 1988 ; Tomczak et Tomczak, 2014 pour ε²). Toutes les phrases sont produites à partir
# des valeurs calculées : aucun nombre n'est saisi à la main.
ALPHA = 0.05


def isnum(x):
    try:
        return x is not None and not math.isnan(float(x))
    except (TypeError, ValueError):
        return False


def ap(p):
    """« *p* = ,042 » / « *p* < ,001 »."""
    if not isnum(p):
        return tr("*p* non calculable")
    return f"*p* {fp(p)}" if p < 0.001 else f"*p* = {fp(p)}"


def sig(p, alpha=ALPHA):
    return isnum(p) and p < alpha


def sig_word(p, fem=False):
    if fem:
        return tr("statistiquement significative") if sig(p) else tr("non significative")
    return tr("statistiquement significatif") if sig(p) else tr("non significatif")


def _size(value, cuts, words):
    if not isnum(value):
        return tr("non calculable")
    a = abs(float(value))
    for cut, word in zip(cuts, words):
        if a < cut:
            return tr(word)
    return tr(words[-1])


def size_d(d):
    return _size(d, (0.2, 0.5, 0.8), (tr("négligeable"), "petit", "moyen", "grand"))


def size_r(r):
    return _size(r, (0.1, 0.3, 0.5), (tr("négligeable"), "faible", tr("modérée"), "forte"))


def size_eta(e):
    return _size(e, (0.01, 0.06, 0.14), (tr("négligeable"), "petit", "moyen", "grand"))


def size_eps2(e):
    return _size(e, (0.01, 0.08, 0.26), (tr("négligeable"), "petit", "moyen", "grand"))


def size_v(v, dfmin):
    k = math.sqrt(max(dfmin, 1))
    return _size(v, (0.1 / k, 0.3 / k, 0.5 / k), (tr("négligeable"), "faible", tr("modérée"), "forte"))


def size_w(w):
    return _size(w, (0.1, 0.3, 0.5), (tr("très faible"), "faible", tr("modéré"), "fort"))


def q(label):
    return trf("« {0} »", label)


LEARN_P = (tr("La valeur *p* est la probabilité d'observer un écart au moins aussi grand si l'hypothèse nulle (aucun effet) était vraie. Sous 0,05, on parle conventionnellement de résultat significatif ; elle ne dit rien de l'importance de l'effet, d'où la taille d'effet."))


# ====================================================================== aides données
def num(df, var):
    return pd.to_numeric(df[var], errors="coerce")


def sorted_values(series):
    vals = [v for v in series.dropna().unique() if not (isinstance(v, str) and v.strip() == "")]
    try:
        return sorted(vals, key=lambda v: float(v))
    except (TypeError, ValueError):
        return sorted(vals, key=lambda v: str(v).casefold())


def resolve_value(ds, var, text):
    """Convertit une saisie (« 1 », « Homme ») en valeur de la variable."""
    t = str(text).strip()
    if t == "":
        raise AnalysisError(trf("Indiquez une valeur pour la variable « {0} ».", var))
    meta = ds.var(var)
    if meta["type"] == "numeric":
        try:
            return parse_number(t)
        except ValueError:
            for k, lab in meta["values"].items():
                if lab.casefold() == t.casefold():
                    return parse_number(k)
            raise AnalysisError(trf("« {0} » n'est ni un nombre ni une étiquette de « {1} ».", t, var))
    return t


def need(variables, n=1, what="variable"):
    if len(variables) < n:
        raise AnalysisError(trf("Sélectionnez au moins {0} {1}{2}.", n, what, 's' if n > 1 else ''))


def need_numeric(ds, variables):
    for v in variables:
        if ds.var(v)["type"] != "numeric":
            raise AnalysisError(trf("La variable « {0} » est de type chaîne : une variable numérique est requise.", v))


def skew_se(n):
    if n < 3:
        return np.nan
    return math.sqrt(6.0 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3)))


def kurt_se(n):
    if n < 4:
        return np.nan
    return 2 * skew_se(n) * math.sqrt((n * n - 1) / ((n - 3) * (n + 5)))


def skewness(x):
    return float(stats.skew(x, bias=False)) if len(x) >= 3 and np.std(x) > 0 else np.nan


def kurtosis(x):
    return float(stats.kurtosis(x, bias=False)) if len(x) >= 4 and np.std(x) > 0 else np.nan


def mean_ci(x, conf=0.95):
    n = len(x)
    if n < 2:
        return np.nan, np.nan
    m, se = np.mean(x), stats.sem(x)
    h = se * stats.t.ppf((1 + conf) / 2, n - 1)
    return m - h, m + h


def pct_weighted(x, q):
    """Centile par moyenne pondérée de (n + 1) × q (définition 6 de Hyndman et Fan)."""
    return float(np.percentile(x, q, method="weibull")) if len(x) else np.nan


def modes(x):
    vc = pd.Series(x).value_counts()
    if vc.empty:
        return np.nan, False
    top = vc[vc == vc.max()].index
    return float(min(top)), len(top) > 1


# ====================================================================== statistiques descriptives
FREQ_STATS = [("mean", tr("Moyenne")), ("se_mean", tr("Erreur std. de la moyenne")), ("median", tr("Médiane")),
              ("mode", tr("Mode")), ("std", tr("Écart type")), ("var", tr("Variance")), ("skew", tr("Asymétrie")),
              ("kurt", tr("Aplatissement")), ("range", tr("Plage")), ("min", tr("Minimum")), ("max", tr("Maximum")),
              ("sum", tr("Somme")), ("quartiles", tr("Quartiles"))]


def _interp_freq(r, ds, v, valid, n_total, n_valid):
    lab = ds.label(v)
    if n_valid == 0:
        r.interp(trf("{0} : aucune réponse valide.", q(lab)), "warn")
        return
    meta = ds.var(v)
    keys = valid.map(vkey)
    counts = keys.value_counts()
    if meta["type"] == "numeric" and meta["measure"] == "scale" and counts.size > 10:
        x = pd.to_numeric(valid, errors="coerce").dropna()
        r.interp(trf("{0} (N = {1}) : moyenne {2}, écart type {3}, médiane {4}, de {5} à {6}.", q(lab), n_valid, fmt(x.mean(), 2), fmt(x.std(ddof=1), 2), fmt(x.median(), 2), fmt(x.min(), 2), fmt(x.max(), 2)))
        r.interp(trf("*M* = {0}, *ÉT* = {1} pour {2}", fmt(x.mean(), 2), fmt(x.std(ddof=1), 2), q(lab)), "apa")
        r.interp(tr("Pour une variable d'échelle qui prend beaucoup de valeurs, « Descriptives » ou un histogramme résument mieux la distribution qu'un long tableau de fréquences."), "learn")
    else:
        first = valid[keys == counts.index[0]].iloc[0]
        share = 100 * counts.iloc[0] / n_valid
        r.interp(trf("{0} : la modalité la plus fréquente est {1} ({2} réponses valides sur {3}, soit {4} %).", q(lab), q(ds.value_label(v, first)), fint(counts.iloc[0]), fint(n_valid), pct(share)))
        if counts.size >= 2:
            last = valid[keys == counts.index[-1]].iloc[0]
            r.interp(trf("La moins fréquente est {0} ({1}, {2} %).", q(ds.value_label(v, last)), fint(counts.iloc[-1]), pct(100 * counts.iloc[-1] / n_valid)), "detail")
        r.interp(trf("Sur {0} répondant·es, {1} ({2} %) ont répondu {3} pour {4}.", fint(n_valid), fint(counts.iloc[0]), pct(share), q(ds.value_label(v, first)), q(lab)), "apa")
        if meta["values"] and meta["measure"] != "scale":
            unlabeled = sorted({k for k in counts.index if k not in meta["values"]})
            if unlabeled:
                r.interp(trf("Valeur(s) sans étiquette dans {0} : {1}. Vérifiez qu'il ne s'agit pas d'une erreur de saisie ou d'une étiquette oubliée (Affichage des variables › Valeurs).", q(lab), ', '.join(unlabeled[:10])), "warn")
    miss = n_total - n_valid
    if miss:
        share = miss / n_total
        r.interp(trf("{0} valeur(s) manquante(s) pour {1} ({2} % de l'échantillon). La colonne « Pourcentage valide » les exclut ; c'est elle que l'on rapporte en général.", fint(miss), q(lab), pct(100 * share)),
                 "warn" if share > 0.05 else "detail")


def frequencies(ds, df, variables, stats_keys=(), percentiles="", chart=tr("Aucun"), show_tables=True):
    need(variables)
    r = Result(tr("Fréquences"))
    numeric_vars = [v for v in variables if ds.var(v)["type"] == "numeric"]
    pcts = []
    for part in str(percentiles or "").replace(",", ";").split(";"):
        part = part.strip()
        if part:
            try:
                pcts.append(float(part))
            except ValueError:
                raise AnalysisError(trf("Centile invalide : {0}", part))
    if (stats_keys or pcts) and numeric_vars:
        rows = [["N", tr("Valide")] + [fint(num(df, v).notna().sum()) for v in numeric_vars],
                ["", tr("Manquant")] + [fint(num(df, v).isna().sum()) for v in numeric_vars]]
        multi_mode = False
        for key, lab in FREQ_STATS:
            if key not in stats_keys:
                continue
            if key == "quartiles":
                for q in (25, 50, 75):
                    rows.append([tr("Centiles"), str(q)] + [fmt(pct_weighted(num(df, v).dropna(), q), 2) for v in numeric_vars])
                continue
            line = [lab, ""]
            for v in numeric_vars:
                x = num(df, v).dropna().values
                if len(x) == 0:
                    line.append("")
                    continue
                val = {"mean": lambda: x.mean(), "se_mean": lambda: stats.sem(x) if len(x) > 1 else np.nan,
                       "median": lambda: np.median(x), "std": lambda: x.std(ddof=1) if len(x) > 1 else np.nan,
                       "var": lambda: x.var(ddof=1) if len(x) > 1 else np.nan, "skew": lambda: skewness(x),
                       "kurt": lambda: kurtosis(x), "range": lambda: x.max() - x.min(), "min": lambda: x.min(),
                       "max": lambda: x.max(), "sum": lambda: x.sum()}
                if key == "mode":
                    mv, multi = modes(x)
                    multi_mode = multi_mode or multi
                    line.append(fmt(mv, 2) + ("ᵃ" if multi else ""))
                else:
                    line.append(fmt(val[key](), 2 if key not in ("skew", "kurt") else 3))
            rows.append(line)
            if key == "skew":
                rows.append([tr("Erreur std. d'asymétrie"), ""] + [fmt(skew_se(num(df, v).notna().sum()), 3)
                                                               for v in numeric_vars])
            if key == "kurt":
                rows.append([tr("Erreur std. d'aplatissement"), ""] + [fmt(kurt_se(num(df, v).notna().sum()), 3)
                                                                  for v in numeric_vars])
        for q in pcts:
            rows.append([tr("Centiles"), fmt(q, 0)] + [fmt(pct_weighted(num(df, v).dropna(), q), 2) for v in numeric_vars])
        notes = [tr("a. Il existe plusieurs modes. La plus petite valeur est affichée.")] if multi_mode else []
        r.table(tr("Statistiques"), ["", ""] + [ds.label(v) for v in numeric_vars], rows, notes)
    for v in variables:
        s = df[v]
        valid = s.dropna()
        if ds.var(v)["type"] == "string":
            valid = valid[valid.astype(str).str.strip() != ""]
        n_total, n_valid = len(s), len(valid)
        _interp_freq(r, ds, v, valid, n_total, n_valid)
        if show_tables:
            counts = valid.map(vkey).value_counts()
            order = sorted_values(valid)
            rows, cum = [], 0.0
            for val in order:
                c = int(counts.get(vkey(val), 0))
                vp = 100 * c / n_valid if n_valid else np.nan
                cum += vp
                rows.append([tr("Valide"), ds.value_label(v, val), fint(c), pct(100 * c / n_total), pct(vp), pct(cum)])
            rows.append(["", tr("Total"), fint(n_valid), pct(100 * n_valid / n_total if n_total else np.nan), "100,0", ""])
            if n_total - n_valid:
                rows.append([tr("Manquant"), tr("Système / utilisateur"), fint(n_total - n_valid),
                             pct(100 * (n_total - n_valid) / n_total), "", ""])
                rows.append([tr("Total"), "", fint(n_total), "100,0", "", ""])
            r.table(ds.label(v), ["", "", tr("Fréquence"), tr("Pourcentage"), tr("Pourcentage valide"), tr("Pourcentage cumulé")],
                    rows)
        if chart != tr("Aucun") and n_valid:
            if chart == tr("Histogramme"):
                if ds.var(v)["type"] == "numeric":
                    r.image(histogram_png(num(df, v).dropna().values, ds.label(v), True), trf("Histogramme – {0}", ds.label(v)))
            else:
                cats = sorted_values(valid)
                counts = [int((valid.map(vkey) == vkey(c)).sum()) for c in cats]
                labels = [ds.value_label(v, c) for c in cats]
                fig, ax = new_fig()
                if chart == tr("Secteurs"):
                    ax.pie(counts, labels=labels, autopct="%1.1f %%", colors=PALETTE[:len(counts)] * 4,
                           startangle=90, counterclock=False)
                    ax.axis("equal")
                else:
                    ax.bar(range(len(counts)), counts, color=PALETTE[0])
                    ax.set_xticks(range(len(counts)), labels, rotation=30 if len(labels) > 5 else 0, ha="right"
                                  if len(labels) > 5 else "center")
                    ax.set_ylabel(tr("Fréquence"))
                ax.set_title(ds.label(v))
                r.image(fig_png(fig), f"{chart} – {ds.label(v)}")
    return r


def descriptives(ds, df, variables, save_z=False):
    need(variables)
    need_numeric(ds, variables)
    r = Result(tr("Descriptives"))
    rows = []
    for v in variables:
        x = num(df, v).dropna().values
        n = len(x)
        rows.append([ds.label(v), fint(n), fmt(x.min() if n else np.nan, 2), fmt(x.max() if n else np.nan, 2),
                     fmt(x.mean() if n else np.nan, 2), fmt(x.std(ddof=1) if n > 1 else np.nan, 3),
                     fmt(x.var(ddof=1) if n > 1 else np.nan, 3), fmt(skewness(x), 3), fmt(skew_se(n), 3),
                     fmt(kurtosis(x), 3), fmt(kurt_se(n), 3)])
    listwise = int(df[variables].apply(pd.to_numeric, errors="coerce").dropna().shape[0])
    rows.append([tr("N valide (liste)"), fint(listwise)] + [""] * 9)
    apa = []
    for v in variables:
        x = num(df, v).dropna().values
        n, lab = len(x), ds.label(v)
        if n < 2:
            r.interp(trf("{0} : moins de deux valeurs valides, statistiques non calculables.", q(lab)), "warn")
            continue
        m, sd = x.mean(), x.std(ddof=1)
        r.interp(trf("{0} : moyenne {1} (écart type {2}), de {3} à {4}, N = {5}.", q(lab), fmt(m, 2), fmt(sd, 2), fmt(x.min(), 2), fmt(x.max(), 2), n))
        sk, ku = skewness(x), kurtosis(x)
        if isnum(sk) and abs(sk) >= 1:
            side = tr("droite (quelques valeurs élevées)") if sk > 0 else tr("gauche (quelques valeurs faibles)")
            r.interp(trf("{0} est nettement asymétrique vers la {1} (asymétrie = {2}). La médiane décrit mieux le centre ; envisagez un test non paramétrique ou vérifiez avec « Explorer ».", q(lab), side, fmt(sk, 2)), "warn")
        elif isnum(sk) and isnum(skew_se(n)) and abs(sk) / skew_se(n) > 2:
            r.interp(trf("{0} présente une légère asymétrie ({1}), sans gravité pour la plupart des tests.", q(lab), fmt(sk, 2)),
                     "detail")
        if isnum(ku) and abs(ku) >= 2:
            r.interp(trf("{0} a un aplatissement marqué ({1}) : ", q(lab), fmt(ku, 2))
                     + (tr("queues épaisses, valeurs extrêmes possibles.") if ku > 0 else tr("distribution très plate.")),
                     "warn")
        apa.append(trf("{0} (*M* = {1}, *ÉT* = {2})", lab, fmt(m, 2), fmt(sd, 2)))
    if listwise < len(df) and variables:
        r.interp(trf("Seules {0} observations sur {1} ont une valeur pour toutes ces variables (N valide par liste).", listwise, len(df)), "detail")
    if apa:
        r.interp(tr("Statistiques descriptives : ") + " ; ".join(apa) + ".", "apa")
    r.interp(tr("L'écart type mesure la dispersion autour de la moyenne : si la distribution est à peu près normale, environ deux tiers des valeurs se situent à moins d'un écart type de la moyenne."), "learn")
    r.table(tr("Statistiques descriptives"),
            ["", "N", tr("Minimum"), tr("Maximum"), tr("Moyenne"), tr("Écart type"), tr("Variance"), tr("Asymétrie"), tr("Erreur std."),
             tr("Aplatissement"), tr("Erreur std.")], rows)
    if save_z:
        for v in variables:
            s = num(df, v)
            z = (s - s.mean()) / s.std(ddof=1)
            meta = {"type": "numeric", "label": trf("Score Z : {0}", ds.label(v)), "decimals": 5, "measure": "scale",
                    "values": {}, "missing": {"discrete": [], "range": None}, "width": 8}
            r.new_columns.append((ds.unique_name("Z" + v), z, meta))
        r.text(tr("Les scores Z ont été ajoutés au jeu de données (préfixe Z)."))
    return r


def _interp_normality(r, norm_info):
    """norm_info : [(variable, groupe, n, W, p Shapiro, p Lilliefors, asymétrie)]."""
    if not norm_info:
        return
    bad, big_bad, small_bad = [], [], []
    for lab, g, n, w, sw_p, ks_p, sk in norm_info:
        name = q(lab) + (f" ({g})" if g else "")
        p = sw_p if isnum(sw_p) else ks_p
        test = tr("Shapiro-Wilk") if isnum(sw_p) else tr("Kolmogorov-Smirnov (Lilliefors)")
        if not isnum(p):
            r.interp(trf("{0} : normalité non testable (trop peu de valeurs ou variance nulle).", name), "warn")
            continue
        if sig(p):
            bad.append(name)
            (big_bad if n > 100 else small_bad).append(name)
            r.interp(trf("{0} : la distribution s'écarte significativement de la loi normale ({1}, {2}, n = {3}).", name, test, ap(p), n))
        else:
            r.interp(trf("{0} : la distribution est compatible avec la loi normale ({1}, {2}, n = {3}).", name, test, ap(p), n))
    if big_bad:
        r.interp(trf("Avec plus de 100 observations, les tests de normalité détectent des écarts minimes : fiez-vous aussi à l'histogramme et au Q-Q plot. Le test t et l'ANOVA restent robustes avec de grands échantillons ({0}).", ', '.join(big_bad)), "warn")
    if small_bad:
        r.interp(trf("Petit échantillon non normal : préférez un test non paramétrique (Mann-Whitney, Kruskal-Wallis, Wilcoxon) ou une transformation pour {0}.", ', '.join(small_bad)), "warn")
    if not bad:
        r.interp(tr("L'hypothèse de normalité peut être retenue : les tests paramétriques (test t, ANOVA) sont appropriés sur ce point."), "detail")
    shapiro = [(lab, g, n, w, p) for lab, g, n, w, p, _, _ in norm_info if isnum(p)]
    if shapiro:
        r.interp(tr("La normalité a été vérifiée avec le test de Shapiro-Wilk : ")
                 + " ; ".join(f"{lab}{' (' + g + ')' if g else ''}, *W*({n}) = {fmt(w, 2)}, {ap(p)}"
                              for lab, g, n, w, p in shapiro[:6]) + ".", "apa")
    r.interp(tr("Un test de normalité significatif signifie que les données s'écartent de la courbe en cloche. Le Q-Q plot aide à juger l'ampleur de l'écart : des points proches de la diagonale indiquent une distribution proche de la normale."), "learn")


def explore(ds, df, dependents, factor=None, plots=("box", "hist", "qq"), normality=True):
    need(dependents)
    need_numeric(ds, dependents)
    r = Result(tr("Explorer"))
    groups = [(None, df)]
    if factor:
        groups = [(val, df[df[factor].map(vkey) == vkey(val)]) for val in sorted_values(df[factor])]
    # récapitulatif
    rows = []
    for v in dependents:
        for val, sub in groups:
            s = num(sub, v)
            n, nv = len(s), int(s.notna().sum())
            rows.append([ds.label(v), "" if val is None else ds.value_label(factor, val), fint(nv),
                         pct(100 * nv / n if n else np.nan), fint(n - nv), pct(100 * (n - nv) / n if n else np.nan),
                         fint(n)])
    r.table(tr("Récapitulatif du traitement des observations"),
            [tr("Variable"), ds.label(factor) if factor else "", tr("N valide"), tr("% valide"), tr("N manquant"), tr("% manquant"), tr("Total")],
            rows)
    desc_rows, norm_rows, norm_info = [], [], []
    for v in dependents:
        for val, sub in groups:
            x = num(sub, v).dropna().values
            n = len(x)
            g = "" if val is None else ds.value_label(factor, val)
            if n == 0:
                continue
            lo, hi = mean_ci(x)
            q1, q3 = pct_weighted(x, 25), pct_weighted(x, 75)
            items = [(tr("Moyenne"), x.mean(), stats.sem(x) if n > 1 else np.nan),
                     (tr("IC à 95 % – borne inférieure"), lo, None), (tr("IC à 95 % – borne supérieure"), hi, None),
                     (tr("Moyenne tronquée à 5 %"), stats.trim_mean(x, 0.05), None), (tr("Médiane"), np.median(x), None),
                     (tr("Variance"), x.var(ddof=1) if n > 1 else np.nan, None),
                     (tr("Écart type"), x.std(ddof=1) if n > 1 else np.nan, None), (tr("Minimum"), x.min(), None),
                     (tr("Maximum"), x.max(), None), (tr("Plage"), x.max() - x.min(), None),
                     (tr("Plage interquartile"), q3 - q1, None), (tr("Asymétrie"), skewness(x), skew_se(n)),
                     (tr("Aplatissement"), kurtosis(x), kurt_se(n))]
            for i, (lab, val_, se) in enumerate(items):
                desc_rows.append([ds.label(v) if i == 0 else "", g if i == 0 else "", lab, fmt(val_, 3),
                                  "" if se is None else fmt(se, 3)])
            if normality:
                ks = ks_p = sw = sw_p = np.nan
                if n >= 4 and np.std(x) > 0:
                    from statsmodels.stats.diagnostic import lilliefors
                    ks, ks_p = lilliefors(x, dist="norm", pvalmethod="table")
                if 3 <= n <= 5000 and np.std(x) > 0:
                    sw, sw_p = stats.shapiro(x)
                norm_rows.append([ds.label(v), g, fmt(ks, 3), fint(n), fp(ks_p), fmt(sw, 3), fint(n), fp(sw_p)])
                norm_info.append((ds.label(v), g, n, sw, sw_p, ks_p, skewness(x)))
            r.interp(trf("{0}{1} : médiane {2}, moyenne {3} (IC 95 % [{4} ; {5}]), N = {6}.", q(ds.label(v)), ' – ' + g if g else '', fmt(np.median(x), 2), fmt(x.mean(), 2), fmt(lo, 2), fmt(hi, 2), n), "detail")
    r.table(tr("Descriptives"), [tr("Variable"), ds.label(factor) if factor else "", "", tr("Statistique"), tr("Erreur std.")],
            desc_rows)
    if normality and norm_rows:
        r.table(tr("Tests de normalité"),
                [tr("Variable"), ds.label(factor) if factor else "", tr("Kolmogorov-Smirnovᵃ"), tr("ddl"), tr("Sig."),
                 tr("Shapiro-Wilk"), tr("ddl"), tr("Sig.")], norm_rows,
                [tr("a. Correction de signification de Lilliefors.")])
    _interp_normality(r, norm_info)
    for v in dependents:
        if "box" in plots:
            data = [num(sub, v).dropna().values for _, sub in groups]
            labels = ["" if val is None else ds.value_label(factor, val) for val, _ in groups]
            r.image(boxplot_png(data, labels, ds.label(v), ds.label(factor) if factor else ""),
                    trf("Boîte à moustaches – {0}", ds.label(v)))
        for val, sub in groups:
            x = num(sub, v).dropna().values
            suffix = "" if val is None else f" ({ds.label(factor)} = {ds.value_label(factor, val)})"
            if len(x) < 2:
                continue
            if "hist" in plots:
                r.image(histogram_png(x, ds.label(v) + suffix, False), trf("Histogramme – {0}{1}", ds.label(v), suffix))
            if "qq" in plots:
                r.image(qq_png(x, ds.label(v) + suffix), trf("Q-Q normal – {0}{1}", ds.label(v), suffix))
    return r


def _interp_crosstab(r, ds, row_var, col_var, rv, cv, obs, exp, chi, p, df_, n, fisher_p=None):
    a, b = q(ds.label(row_var)), q(ds.label(col_var))
    k = min(len(rv), len(cv))
    cramer = math.sqrt(chi / (n * (k - 1))) if k > 1 and n else np.nan
    if sig(p):
        r.interp(trf("Il existe une association statistiquement significative entre {0} et {1} (χ²({2}) = {3}, {4}) : la répartition de {5} n'est pas la même selon {6}.", a, b, df_, fmt(chi, 2), ap(p), b, a))
    else:
        r.interp(trf("Pas d'association significative entre {0} et {1} (χ²({2}) = {3}, {4}) : les différences entre les pourcentages ne dépassent pas ce que le hasard de l'échantillonnage peut produire.", a, b, df_, fmt(chi, 2), ap(p)))
    r.interp(trf("V de Cramer = {0} : association {1} (seuils de Cohen ajustés au nombre de modalités).", fr(cramer), size_v(cramer, k - 1)), "detail")
    if sig(p):
        rsum, csum = obs.sum(axis=1), obs.sum(axis=0)
        cells = []
        for i in range(len(rv)):
            for j in range(len(cv)):
                den = math.sqrt(exp[i, j] * (1 - rsum[i] / n) * (1 - csum[j] / n))
                if den:
                    z = (obs[i, j] - exp[i, j]) / den
                    if abs(z) >= 1.96:
                        cells.append((abs(z), i, j, z))
        for _, i, j, z in sorted(cells, reverse=True)[:4]:
            more = tr("plus") if z > 0 else tr("moins")
            r.interp(trf("{0} × {1} : {2} fréquent que prévu sous l'indépendance ({3} observés contre {4} attendus ; résidu ajusté = {5}).", q(ds.value_label(row_var, rv[i])), q(ds.value_label(col_var, cv[j])), more, fint(obs[i, j]), fmt(exp[i, j], 1), fmt(z, 1)), "detail")
    small = int((exp < 5).sum())
    if small / exp.size > 0.2 or exp.min() < 1:
        advice = (trf("Rapportez plutôt le test exact de Fisher ({0}).", ap(fisher_p)) if fisher_p is not None
                  else tr("Regroupez des modalités peu fréquentes avant de refaire le test."))
        r.interp(trf("{0} cellule(s) sur {1} ont un effectif théorique inférieur à 5 : l'approximation du khi-carré est peu fiable. {2}", small, exp.size, advice), "warn")
    finding = tr("une association significative") if sig(p) else tr("l'absence d'association significative")
    r.interp(trf("Un test du khi-carré d'indépendance montre {0} entre {1} et {2}, χ²({3}, *N* = {4}) = {5}, {6}, *V* = {7}.", finding, a, b, df_, fint(n), fmt(chi, 2), ap(p), fr(cramer)), "apa")
    r.interp(tr("Le khi-carré compare les effectifs observés à ceux qu'on attendrait si les deux variables étaient indépendantes. Les résidus ajustés au-delà de ±1,96 signalent les cellules qui « font » l'association."),
             "learn")


def crosstabs(ds, df, row_var, col_var, cells=("observed",), chi2=True, measures=True, ordinal=False,
              chart=False):
    if not row_var or not col_var:
        raise AnalysisError(tr("Sélectionnez une variable en ligne et une variable en colonne."))
    r = Result(tr("Tableaux croisés"))
    sub = df[[row_var, col_var]].dropna()
    sub = sub[(sub[row_var].map(vkey) != "") & (sub[col_var].map(vkey) != "")]
    if sub.empty:
        raise AnalysisError(tr("Aucune observation valide."))
    rv, cv = sorted_values(sub[row_var]), sorted_values(sub[col_var])
    rk, ck = [vkey(x) for x in rv], [vkey(x) for x in cv]
    obs = np.array([[int(((sub[row_var].map(vkey) == a) & (sub[col_var].map(vkey) == b)).sum()) for b in ck]
                    for a in rk], dtype=float)
    n = obs.sum()
    n_all = len(df)
    r.table(tr("Récapitulatif du traitement des observations"), ["", tr("N valide"), tr("% valide"), tr("N manquant"), tr("% manquant"),
                                                              tr("Total")],
            [[f"{ds.label(row_var)} × {ds.label(col_var)}", fint(n), pct(100 * n / n_all), fint(n_all - n),
              pct(100 * (n_all - n) / n_all), fint(n_all)]])
    rsum, csum = obs.sum(axis=1), obs.sum(axis=0)
    exp = np.outer(rsum, csum) / n
    rows = []
    labels = {"observed": tr("Effectif"), "expected": tr("Effectif théorique"), "row": trf("% dans {0}", ds.label(row_var)),
              "col": trf("% dans {0}", ds.label(col_var)), "total": tr("% du total"), "adjres": tr("Résidus ajustés")}
    for i, a in enumerate(rv):
        first = True
        for key in ["observed", "expected", "row", "col", "total", "adjres"]:
            if key not in cells:
                continue
            line = [ds.value_label(row_var, a) if first else "", labels[key]]
            first = False
            for j in range(len(cv)):
                if key == "observed":
                    line.append(fint(obs[i, j]))
                elif key == "expected":
                    line.append(fmt(exp[i, j], 1))
                elif key == "row":
                    line.append(pct(100 * obs[i, j] / rsum[i]) + " %")
                elif key == "col":
                    line.append(pct(100 * obs[i, j] / csum[j]) + " %")
                elif key == "total":
                    line.append(pct(100 * obs[i, j] / n) + " %")
                else:
                    denom = math.sqrt(exp[i, j] * (1 - rsum[i] / n) * (1 - csum[j] / n))
                    line.append(fmt((obs[i, j] - exp[i, j]) / denom if denom else np.nan, 1))
            line.append({"observed": fint(rsum[i]), "expected": fmt(rsum[i], 1), "row": "100,0 %",
                         "col": pct(100 * rsum[i] / n) + " %", "total": pct(100 * rsum[i] / n) + " %",
                         "adjres": ""}[key])
            rows.append(line)
    tot = [tr("Total"), tr("Effectif")] + [fint(c) for c in csum] + [fint(n)]
    rows.append(tot)
    r.table(trf("{0} × {1} – Tableau croisé", ds.label(row_var), ds.label(col_var)),
            [ds.label(row_var), ""] + [ds.value_label(col_var, c) for c in cv] + [tr("Total")], rows)
    df_ = (len(rv) - 1) * (len(cv) - 1)
    if chi2 and df_ > 0:
        chi, p, _, _ = stats.chi2_contingency(obs, correction=False)
        lr, lr_p, _, _ = stats.chi2_contingency(obs, correction=False, lambda_="log-likelihood")
        trows = [[tr("khi-carré de Pearson"), fmt(chi, 3), fint(df_), fp(p), "", ""]]
        if obs.shape == (2, 2):
            yc, yp, _, _ = stats.chi2_contingency(obs, correction=True)
            trows.append([tr("Correction pour continuitéᵇ"), fmt(yc, 3), "1", fp(yp), "", ""])
        trows.append([tr("Rapport de vraisemblance"), fmt(lr, 3), fint(df_), fp(lr_p), "", ""])
        if obs.shape == (2, 2):
            _, fpv = stats.fisher_exact(obs)
            _, fpv1 = stats.fisher_exact(obs, alternative="less" if obs[0, 0] < exp[0, 0] else "greater")
            trows.append([tr("Test exact de Fisher"), "", "", "", fp(fpv), fp(fpv1)])
        try:
            rscores = np.array([float(x) for x in rv])
            cscores = np.array([float(x) for x in cv])
        except (TypeError, ValueError):
            rscores, cscores = np.arange(len(rv), dtype=float), np.arange(len(cv), dtype=float)
        xs, ys = [], []
        for i in range(len(rv)):
            for j in range(len(cv)):
                xs += [rscores[i]] * int(obs[i, j])
                ys += [cscores[j]] * int(obs[i, j])
        if np.std(xs) > 0 and np.std(ys) > 0:
            rr = np.corrcoef(xs, ys)[0, 1]
            lbl = (n - 1) * rr * rr
            trows.append([tr("Association linéaire par linéaire"), fmt(lbl, 3), "1", fp(stats.chi2.sf(lbl, 1)), "", ""])
        trows.append([tr("N d'observations valides"), fint(n), "", "", "", ""])
        small = int((exp < 5).sum())
        notes = [trf("a. {0} cellules ({1} %) ont un effectif théorique inférieur à 5. L'effectif théorique minimum est {2}.", small, pct(100 * small / exp.size), fmt(exp.min(), 2))]
        if obs.shape == (2, 2):
            notes.append(tr("b. Calculé uniquement pour un tableau 2 × 2."))
        r.table(tr("Tests du khi-carré"), ["", tr("Valeur"), tr("ddl"), tr("Sig. asymptotique (bilatérale)"), tr("Sig. exacte (bilatérale)"),
                                       tr("Sig. exacte (unilatérale)")], trows, notes)
        if measures:
            k = min(len(rv), len(cv))
            phi = math.sqrt(chi / n)
            if obs.shape == (2, 2):
                a, b, c, d = obs.ravel()
                den = math.sqrt(rsum[0] * rsum[1] * csum[0] * csum[1])
                phi = (a * d - b * c) / den if den else np.nan
            v = math.sqrt(chi / (n * (k - 1))) if k > 1 else np.nan
            cc = math.sqrt(chi / (chi + n))
            mrows = [[tr("Nominal par nominal"), tr("Phi"), fmt(phi, 3), fp(p)], ["", tr("V de Cramer"), fmt(v, 3), fp(p)],
                     ["", tr("Coefficient de contingence"), fmt(cc, 3), fp(p)]]
            if ordinal:
                conc = disc = 0.0
                for i in range(len(rv)):
                    for j in range(len(cv)):
                        conc += obs[i, j] * obs[i + 1:, j + 1:].sum()
                        disc += obs[i, j] * obs[i + 1:, :j].sum()
                gamma = (conc - disc) / (conc + disc) if conc + disc else np.nan
                tau, tau_p = stats.kendalltau(xs, ys)
                rho, rho_p = stats.spearmanr(xs, ys)
                mrows += [[tr("Ordinal par ordinal"), tr("Tau-b de Kendall"), fmt(tau, 3), fp(tau_p)],
                          ["", tr("Gamma"), fmt(gamma, 3), ""], ["", tr("Corrélation de Spearman"), fmt(rho, 3), fp(rho_p)]]
            mrows.append([tr("N d'observations valides"), "", fint(n), ""])
            r.table(tr("Mesures symétriques"), ["", "", tr("Valeur"), tr("Sig. approx.")], mrows)
        _interp_crosstab(r, ds, row_var, col_var, rv, cv, obs, exp, chi, p, df_, n,
                         fpv if obs.shape == (2, 2) else None)
    elif df_ == 0:
        r.interp(tr("Une des deux variables n'a qu'une seule modalité valide : aucune association n'est testable."), "warn")
    else:
        r.interp(trf("Le tableau décrit la répartition conjointe de {0} et {1}. Cochez « Khi-carré » pour tester si l'association est statistiquement significative.", q(ds.label(row_var)), q(ds.label(col_var))))
    if chart:
        fig, ax = new_fig(7, 4.4)
        width = 0.8 / len(cv)
        for j, c in enumerate(cv):
            ax.bar(np.arange(len(rv)) + j * width - 0.4 + width / 2, obs[:, j], width,
                   label=ds.value_label(col_var, c), color=PALETTE[j % len(PALETTE)])
        ax.set_xticks(range(len(rv)), [ds.value_label(row_var, a) for a in rv])
        ax.set_xlabel(ds.label(row_var))
        ax.set_ylabel(tr("Effectif"))
        ax.legend(title=ds.label(col_var), frameon=False)
        r.image(fig_png(fig), tr("Diagramme en barres groupées"))
    return r


def means(ds, df, dependents, factor, anova=False):
    need(dependents)
    need_numeric(ds, dependents)
    if not factor:
        raise AnalysisError(tr("Sélectionnez une variable de regroupement."))
    r = Result(tr("Moyennes"))
    for v in dependents:
        sub = df[[v, factor]].copy()
        sub[v] = num(sub, v)
        sub = sub.dropna()
        rows, groups = [], []
        for val in sorted_values(sub[factor]):
            x = sub[sub[factor].map(vkey) == vkey(val)][v].values
            groups.append(x)
            rows.append([ds.value_label(factor, val), fmt(x.mean(), 2), fint(len(x)),
                         fmt(x.std(ddof=1) if len(x) > 1 else np.nan, 3)])
        allx = sub[v].values
        rows.append([tr("Total"), fmt(allx.mean(), 2), fint(len(allx)), fmt(allx.std(ddof=1) if len(allx) > 1 else np.nan, 3)])
        r.table(trf("Rapport – {0}", ds.label(v)), [ds.label(factor), tr("Moyenne"), "N", tr("Écart type")], rows)
        labs = [ds.value_label(factor, val) for val in sorted_values(sub[factor])]
        if groups:
            hi_i = int(np.argmax([g.mean() for g in groups]))
            lo_i = int(np.argmin([g.mean() for g in groups]))
            r.interp(trf("{0} : moyenne la plus élevée pour {1} ({2}), la plus basse pour {3} ({4}) ; moyenne générale {5}.", q(ds.label(v)), q(labs[hi_i]), fmt(groups[hi_i].mean(), 2), q(labs[lo_i]), fmt(groups[lo_i].mean(), 2), fmt(allx.mean(), 2)))
            r.interp(tr("Ces écarts sont descriptifs : un test (ANOVA, test t) dit s'ils dépassent ce que le hasard peut produire."), "learn")
        if anova and len(groups) > 1:
            tab = _anova_table(groups)
            r.interp(trf("Effet de {0} sur {1} : *F*({2}, {3}) = {4}, {5}, η² = {6} (effet {7}).", q(ds.label(factor)), q(ds.label(v)), len(groups) - 1, tab['dfw'], fmt(tab['f'], 2), ap(tab['p']), fr(tab['eta2']), size_eta(tab['eta2'])),
                     "detail")
            r.table(trf("Tableau ANOVA – {0} × {1}", ds.label(v), ds.label(factor)),
                    ["", tr("Somme des carrés"), tr("ddl"), tr("Carré moyen"), "F", tr("Sig.")], tab["rows"])
            r.table(tr("Mesures d'association"), ["", tr("Êta"), tr("Êta carré")],
                    [[f"{ds.label(v)} × {ds.label(factor)}", fmt(math.sqrt(tab["eta2"]), 3), fmt(tab["eta2"], 3)]])
    return r


# ====================================================================== tests t
def cohen_d_ind(x1, x2):
    n1, n2 = len(x1), len(x2)
    sp = math.sqrt(((n1 - 1) * np.var(x1, ddof=1) + (n2 - 1) * np.var(x2, ddof=1)) / (n1 + n2 - 2))
    d = (np.mean(x1) - np.mean(x2)) / sp if sp else np.nan
    g = d * (1 - 3 / (4 * (n1 + n2) - 9))
    return d, g, sp


def ttest_one(ds, df, variables, test_value=0.0, conf=95):
    need(variables)
    need_numeric(ds, variables)
    r = Result(tr("Test t pour échantillon unique"))
    srows, trows, erows = [], [], []
    a = conf / 100
    for v in variables:
        x = num(df, v).dropna().values
        n = len(x)
        if n < 2:
            raise AnalysisError(trf("Pas assez d'observations pour « {0} ».", v))
        se = stats.sem(x)
        srows.append([ds.label(v), fint(n), fmt(x.mean(), 2), fmt(x.std(ddof=1), 3), fmt(se, 3)])
        t, p = stats.ttest_1samp(x, test_value)
        diff = x.mean() - test_value
        h = se * stats.t.ppf((1 + a) / 2, n - 1)
        trows.append([ds.label(v), fmt(t, 3), fint(n - 1), fp(p / 2), fp(p), fmt(diff, 3), fmt(diff - h, 3),
                      fmt(diff + h, 3)])
        d = diff / x.std(ddof=1)
        g = d * (1 - 3 / (4 * (n - 1) - 1))
        erows.append([ds.label(v), tr("d de Cohen"), fmt(x.std(ddof=1), 3), fmt(d, 3)])
        erows.append(["", tr("Correction de Hedges"), "", fmt(g, 3)])
        lab = q(ds.label(v))
        comp = tr("supérieure") if diff > 0 else tr("inférieure")
        if sig(p):
            r.interp(trf("La moyenne de {0} ({1}) est significativement {2} à la valeur de référence {3} (*t*({4}) = {5}, {6}).", lab, fmt(x.mean(), 2), comp, fmt(test_value, 2), n - 1, fmt(t, 2), ap(p)))
        else:
            r.interp(trf("La moyenne de {0} ({1}) ne diffère pas significativement de la valeur de référence {2} (*t*({3}) = {4}, {5}).", lab, fmt(x.mean(), 2), fmt(test_value, 2), n - 1, fmt(t, 2), ap(p)))
        r.interp(trf("Taille d'effet : *d* = {0} (effet {1}) ; IC {2} % de la différence [{3} ; {4}].", fmt(d, 2), size_d(d), fmt(conf, 0), fmt(diff - h, 2), fmt(diff + h, 2)), "detail")
        r.interp(trf("La moyenne de {0} (*M* = {1}, *ÉT* = {2}) {3} de {4}, *t*({5}) = {6}, {7}, *d* = {8}.", ds.label(v), fmt(x.mean(), 2), fmt(x.std(ddof=1), 2), tr("diffère significativement") if sig(p) else tr("ne diffère pas significativement"), fmt(test_value, 2), n - 1, fmt(t, 2), ap(p), fmt(d, 2)), "apa")
        if n < 30:
            r.interp(trf("Petit échantillon (n = {0}) : le test t suppose une distribution à peu près normale (vérifiez avec « Explorer »).", n), "warn")
    r.interp(tr("Le test t pour échantillon unique compare une moyenne à une valeur fixée à l'avance (norme, point milieu d'une échelle, valeur publiée). ") + LEARN_P, "learn")
    r.table(tr("Statistiques sur échantillon unique"), ["", "N", tr("Moyenne"), tr("Écart type"), tr("Moyenne erreur std.")], srows)
    r.table(trf("Test sur échantillon unique (valeur de test = {0})", fmt(test_value, 2)),
            ["", "t", tr("ddl"), tr("Sig. unilatérale"), tr("Sig. bilatérale"), tr("Différence moyenne"),
             trf("IC {0} % inférieur", conf), trf("IC {0} % supérieur", conf)], trows)
    r.table(tr("Tailles d'effet"), ["", "", tr("Standardiseur"), tr("Estimation ponctuelle")], erows)
    return r


def ttest_independent(ds, df, dependents, group, g1, g2, conf=95):
    need(dependents)
    need_numeric(ds, dependents)
    if not group:
        raise AnalysisError(tr("Sélectionnez une variable de regroupement."))
    v1, v2 = resolve_value(ds, group, g1), resolve_value(ds, group, g2)
    r = Result(tr("Test t pour échantillons indépendants"))
    a = conf / 100
    srows, trows, erows = [], [], []
    for v in dependents:
        sub = df[[v, group]].copy()
        sub[v] = num(sub, v)
        sub = sub.dropna()
        x1 = sub[sub[group].map(vkey) == vkey(v1)][v].values
        x2 = sub[sub[group].map(vkey) == vkey(v2)][v].values
        if len(x1) < 2 or len(x2) < 2:
            raise AnalysisError(trf("Chaque groupe doit compter au moins 2 observations (« {0} »).", v))
        for val, x in ((v1, x1), (v2, x2)):
            srows.append([ds.label(v) if val is v1 else "", ds.value_label(group, val), fint(len(x)),
                          fmt(x.mean(), 2), fmt(x.std(ddof=1), 3), fmt(stats.sem(x), 3)])
        lev, lev_p = stats.levene(x1, x2, center="mean")
        diff = x1.mean() - x2.mean()
        n1, n2 = len(x1), len(x2)
        t_eq, p_eq = stats.ttest_ind(x1, x2, equal_var=True)
        _, _, sp = cohen_d_ind(x1, x2)
        se_eq = sp * math.sqrt(1 / n1 + 1 / n2)
        df_eq = n1 + n2 - 2
        t_w, p_w = stats.ttest_ind(x1, x2, equal_var=False)
        v1n, v2n = np.var(x1, ddof=1) / n1, np.var(x2, ddof=1) / n2
        se_w = math.sqrt(v1n + v2n)
        df_w = (v1n + v2n) ** 2 / (v1n ** 2 / (n1 - 1) + v2n ** 2 / (n2 - 1))
        for lab, t, dfx, p, se, show_lev in ((tr("Hypothèse de variances égales"), t_eq, df_eq, p_eq, se_eq, True),
                                             (tr("Hypothèse de variances inégales"), t_w, df_w, p_w, se_w, False)):
            h = se * stats.t.ppf((1 + a) / 2, dfx)
            trows.append([ds.label(v) if show_lev else "", lab, fmt(lev, 3) if show_lev else "",
                          fp(lev_p) if show_lev else "", fmt(t, 3), fmt(dfx, 3) if not show_lev else fint(dfx),
                          fp(p / 2), fp(p), fmt(diff, 3), fmt(se, 3), fmt(diff - h, 3), fmt(diff + h, 3)])
        d, g, sp = cohen_d_ind(x1, x2)
        erows += [[ds.label(v), tr("d de Cohen"), fmt(sp, 3), fmt(d, 3)], ["", tr("g de Hedges"), "", fmt(g, 3)]]
        welch_line = sig(lev_p)
        t_r, df_r, p_r, se_r = (t_w, df_w, p_w, se_w) if welch_line else (t_eq, df_eq, p_eq, se_eq)
        h_r = se_r * stats.t.ppf((1 + a) / 2, df_r)
        la, lb = q(ds.value_label(group, v1)), q(ds.value_label(group, v2))
        lab = q(ds.label(v))
        df_txt = fmt(df_r, 2) if welch_line else fint(df_r)
        r.interp(trf("Levene ({0}) : ", ap(lev_p)) + (
            tr("les variances diffèrent, on lit la ligne « variances inégales » (correction de Welch).") if welch_line
            else tr("les variances peuvent être considérées comme égales, on lit la ligne « variances égales ».")), "detail")
        hi, lo = (la, lb) if diff > 0 else (lb, la)
        if sig(p_r):
            r.interp(trf("{0} : le groupe {1} a une moyenne significativement plus élevée que le groupe {2} ({3} contre {4} ; *t*({5}) = {6}, {7}).", lab, hi, lo, fmt(x1.mean(), 2), fmt(x2.mean(), 2), df_txt, fmt(t_r, 2), ap(p_r)))
        else:
            r.interp(trf("{0} : pas de différence significative entre {1} ({2}) et {3} ({4}) ; *t*({5}) = {6}, {7}.", lab, la, fmt(x1.mean(), 2), lb, fmt(x2.mean(), 2), df_txt, fmt(t_r, 2), ap(p_r)))
        r.interp(trf("Taille d'effet : *d* = {0} (effet {1}) ; différence moyenne {2}, IC {3} % [{4} ; {5}]", fmt(d, 2), size_d(d), fmt(diff, 2), fmt(conf, 0), fmt(diff - h_r, 2), fmt(diff + h_r, 2))
                 + (tr(" : l'intervalle contient 0, ce qui est cohérent avec l'absence d'effet significatif.")
                    if (diff - h_r) <= 0 <= (diff + h_r) else "."), "detail")
        r.interp(trf("Un test t pour échantillons indépendants{0} {1} différence significative de {2} entre {3} (*M* = {4}, *ÉT* = {5}) et {6} (*M* = {7}, *ÉT* = {8}), *t*({9}) = {10}, {11}, *d* = {12}.", tr(" (correction de Welch)") if welch_line else '', tr("montre une") if sig(p_r) else tr("ne montre pas de"), ds.label(v), ds.value_label(group, v1), fmt(x1.mean(), 2), fmt(x1.std(ddof=1), 2), ds.value_label(group, v2), fmt(x2.mean(), 2), fmt(x2.std(ddof=1), 2), df_txt, fmt(t_r, 2), ap(p_r), fmt(d, 2)), "apa")
        if min(n1, n2) < 30:
            r.interp(trf("Petits groupes (n = {0} et {1}) : vérifiez la normalité dans chaque groupe ou utilisez Mann-Whitney.", n1, n2), "warn")
    r.interp(tr("Le test t compare les moyennes de deux groupes indépendants. Le d de Cohen exprime l'écart en écarts types (0,2 petit ; 0,5 moyen ; 0,8 grand). ") + LEARN_P, "learn")
    r.table(tr("Statistiques de groupe"), ["", ds.label(group), "N", tr("Moyenne"), tr("Écart type"), tr("Moyenne erreur std.")], srows)
    r.table(tr("Test des échantillons indépendants"),
            ["", "", tr("Levene F"), tr("Levene Sig."), "t", tr("ddl"), tr("Sig. unilatérale"), tr("Sig. bilatérale"),
             tr("Différence moyenne"), tr("Différence erreur std."), trf("IC {0} % inférieur", conf), trf("IC {0} % supérieur", conf)],
            trows)
    r.table(tr("Tailles d'effet des échantillons indépendants"), ["", "", tr("Standardiseur"), tr("Estimation ponctuelle")], erows,
            [tr("Le standardiseur du d de Cohen est l'écart type groupé.")])
    return r


def ttest_paired(ds, df, first, second, conf=95):
    if not first or len(first) != len(second):
        raise AnalysisError(tr("Formez des paires : autant de variables dans « Variable 1 » que dans « Variable 2 »."))
    need_numeric(ds, list(first) + list(second))
    r = Result(tr("Test t pour échantillons appariés"))
    a = conf / 100
    srows, crows, trows, erows = [], [], [], []
    for i, (v1, v2) in enumerate(zip(first, second), 1):
        sub = pd.DataFrame({"a": num(df, v1), "b": num(df, v2)}).dropna()
        n = len(sub)
        if n < 2:
            raise AnalysisError(trf("Pas assez de paires complètes pour {0} – {1}.", v1, v2))
        for v, x in ((v1, sub["a"].values), (v2, sub["b"].values)):
            srows.append([trf("Paire {0}", i) if v == v1 else "", ds.label(v), fmt(x.mean(), 2), fint(n), fmt(x.std(ddof=1), 3),
                          fmt(stats.sem(x), 3)])
        rr, rp = stats.pearsonr(sub["a"], sub["b"]) if n > 2 else (np.nan, np.nan)
        crows.append([trf("Paire {0}", i), f"{ds.label(v1)} & {ds.label(v2)}", fint(n), fmt(rr, 3), fp(rp / 2 if n > 2 else np.nan),
                      fp(rp)])
        d = (sub["a"] - sub["b"]).values
        se = stats.sem(d)
        h = se * stats.t.ppf((1 + a) / 2, n - 1)
        t, p = stats.ttest_rel(sub["a"], sub["b"])
        trows.append([trf("Paire {0}", i), f"{ds.label(v1)} – {ds.label(v2)}", fmt(d.mean(), 3), fmt(d.std(ddof=1), 3),
                      fmt(se, 3), fmt(d.mean() - h, 3), fmt(d.mean() + h, 3), fmt(t, 3), fint(n - 1), fp(p / 2), fp(p)])
        dz = d.mean() / d.std(ddof=1) if d.std(ddof=1) else np.nan
        erows += [[trf("Paire {0}", i), tr("d de Cohen (dz)"), fmt(d.std(ddof=1), 3), fmt(dz, 3)],
                  ["", tr("Correction de Hedges"), "", fmt(dz * (1 - 3 / (4 * (n - 1) - 1)), 3)]]
        ma, mb = sub["a"].mean(), sub["b"].mean()
        la, lb = q(ds.label(v1)), q(ds.label(v2))
        if sig(p):
            hi, lo = (la, lb) if ma > mb else (lb, la)
            r.interp(trf("Paire {0} : la moyenne de {1} est significativement plus élevée que celle de {2} ({3} contre {4} ; *t*({5}) = {6}, {7}).", i, hi, lo, fmt(ma, 2), fmt(mb, 2), n - 1, fmt(t, 2), ap(p)))
        else:
            r.interp(trf("Paire {0} : pas de différence significative entre {1} ({2}) et {3} ({4}) ; *t*({5}) = {6}, {7}.", i, la, fmt(ma, 2), lb, fmt(mb, 2), n - 1, fmt(t, 2), ap(p)))
        r.interp(trf("Paire {0} : *d*z = {1} (effet {2}) ; différence moyenne {3}, IC {4} % [{5} ; {6}] ; corrélation entre les deux mesures *r* = {7}.", i, fmt(dz, 2), size_d(dz), fmt(d.mean(), 2), fmt(conf, 0), fmt(d.mean() - h, 2), fmt(d.mean() + h, 2), fr(rr)), "detail")
        r.interp(trf("Un test t pour échantillons appariés {0} différence significative entre {1} (*M* = {2}, *ÉT* = {3}) et {4} (*M* = {5}, *ÉT* = {6}), *t*({7}) = {8}, {9}, *d*z = {10}.", tr("montre une") if sig(p) else tr("ne montre pas de"), ds.label(v1), fmt(ma, 2), fmt(sub['a'].std(), 2), ds.label(v2), fmt(mb, 2), fmt(sub['b'].std(), 2), n - 1, fmt(t, 2), ap(p), fmt(dz, 2)), "apa")
        if n < 30:
            r.interp(trf("Paire {0} : petit échantillon (n = {1}) : la distribution des différences doit être à peu près normale, sinon utilisez Wilcoxon.", i, n), "warn")
    r.interp(tr("Le test t apparié compare deux mesures prises sur les mêmes personnes (avant / après, deux conditions). Il travaille sur les différences individuelles, ce qui retire la variabilité entre personnes. ") + LEARN_P,
             "learn")
    r.table(tr("Statistiques des échantillons appariés"), ["", "", tr("Moyenne"), "N", tr("Écart type"), tr("Moyenne erreur std.")], srows)
    r.table(tr("Corrélations des échantillons appariés"), ["", "", "N", tr("Corrélation"), tr("Sig. unilatérale"), tr("Sig. bilatérale")],
            crows)
    r.table(tr("Test des échantillons appariés"),
            ["", "", tr("Moyenne"), tr("Écart type"), tr("Moyenne erreur std."), trf("IC {0} % inférieur", conf), trf("IC {0} % supérieur", conf),
             "t", tr("ddl"), tr("Sig. unilatérale"), tr("Sig. bilatérale")], trows)
    r.table(tr("Tailles d'effet des échantillons appariés"), ["", "", tr("Standardiseur"), tr("Estimation ponctuelle")], erows)
    return r


# ====================================================================== ANOVA à 1 facteur
def _anova_table(groups):
    allx = np.concatenate(groups)
    gm = allx.mean()
    k, n = len(groups), len(allx)
    ssb = sum(len(g) * (g.mean() - gm) ** 2 for g in groups)
    ssw = sum(((g - g.mean()) ** 2).sum() for g in groups)
    sst = ssb + ssw
    dfb, dfw = k - 1, n - k
    msb, msw = ssb / dfb, (ssw / dfw if dfw > 0 else np.nan)
    f = msb / msw if msw else np.nan
    p = stats.f.sf(f, dfb, dfw) if dfw > 0 else np.nan
    rows = [[tr("Inter-groupes"), fmt(ssb, 3), fint(dfb), fmt(msb, 3), fmt(f, 3), fp(p)],
            [tr("Intra-groupes"), fmt(ssw, 3), fint(dfw), fmt(msw, 3), "", ""],
            [tr("Total"), fmt(sst, 3), fint(n - 1), "", "", ""]]
    omega2 = (ssb - dfb * msw) / (sst + msw) if msw == msw else np.nan
    return {"rows": rows, "eta2": ssb / sst if sst else np.nan, "omega2": omega2, "msw": msw, "dfw": dfw,
            "f": f, "p": p, "ssb": ssb, "sst": sst}


def welch_anova(groups):
    k = len(groups)
    n = np.array([len(g) for g in groups], float)
    m = np.array([g.mean() for g in groups])
    v = np.array([g.var(ddof=1) for g in groups])
    w = n / v
    sw = w.sum()
    mw = (w * m).sum() / sw
    a = (w * (m - mw) ** 2).sum() / (k - 1)
    tmp = (((1 - w / sw) ** 2) / (n - 1)).sum()
    b = 1 + 2 * (k - 2) / (k * k - 1) * tmp
    f = a / b
    df2 = (k * k - 1) / (3 * tmp)
    return f, k - 1, df2, stats.f.sf(f, k - 1, df2)


def brown_forsythe(groups):
    k = len(groups)
    n = np.array([len(g) for g in groups], float)
    N = n.sum()
    m = np.array([g.mean() for g in groups])
    v = np.array([g.var(ddof=1) for g in groups])
    gm = (n * m).sum() / N
    ssb = (n * (m - gm) ** 2).sum()
    den = ((1 - n / N) * v).sum()
    f = ssb / den
    c = (1 - n / N) * v / den
    df2 = 1 / ((c ** 2) / (n - 1)).sum()
    return f, k - 1, df2, stats.f.sf(f, k - 1, df2)


POSTHOCS = [tr("Tukey"), tr("Bonferroni"), "Šidák", tr("Scheffé"), "LSD", tr("Games-Howell")]


def posthoc_rows(groups, labels, method, msw, dfw, conf=0.95):
    k = len(groups)
    m = len(list(itertools.combinations(range(k), 2)))
    rows = []
    tk = None
    if method == tr("Tukey"):
        tk = stats.tukey_hsd(*groups)
        ci = tk.confidence_interval(conf)
    for i in range(k):
        for j in range(k):
            if i == j:
                continue
            gi, gj = groups[i], groups[j]
            ni, nj = len(gi), len(gj)
            diff = gi.mean() - gj.mean()
            if method == tr("Games-Howell"):
                vi, vj = gi.var(ddof=1) / ni, gj.var(ddof=1) / nj
                se = math.sqrt(vi + vj)
                dfx = (vi + vj) ** 2 / (vi ** 2 / (ni - 1) + vj ** 2 / (nj - 1))
                q = abs(diff) / se * math.sqrt(2)
                p = float(stats.studentized_range.sf(q, k, dfx))
                qc = float(stats.studentized_range.ppf(conf, k, dfx)) / math.sqrt(2)
                lo, hi = diff - qc * se, diff + qc * se
            else:
                se = math.sqrt(msw * (1 / ni + 1 / nj))
                if method == tr("Tukey"):
                    p = float(tk.pvalue[i, j])
                    lo, hi = float(ci.low[i, j]), float(ci.high[i, j])
                elif method == tr("Scheffé"):
                    fstat = diff ** 2 / (se ** 2 * (k - 1))
                    p = float(stats.f.sf(fstat, k - 1, dfw))
                    crit = math.sqrt((k - 1) * stats.f.ppf(conf, k - 1, dfw))
                    lo, hi = diff - crit * se, diff + crit * se
                else:
                    t = diff / se
                    p_raw = 2 * stats.t.sf(abs(t), dfw)
                    if method == "LSD":
                        p, alpha = p_raw, 1 - conf
                    elif method == tr("Bonferroni"):
                        p, alpha = min(1.0, p_raw * m), (1 - conf) / m
                    else:
                        p, alpha = 1 - (1 - p_raw) ** m, 1 - conf ** (1 / m)
                    crit = stats.t.ppf(1 - alpha / 2, dfw)
                    lo, hi = diff - crit * se, diff + crit * se
            rows.append([labels[i], labels[j], fmt(diff, 3) + ("*" if p < 1 - conf else ""), fmt(se, 3), fp(p),
                         fmt(lo, 3), fmt(hi, 3)])
    return rows


def _interp_anova(r, ds, v, factor, labels, groups, tab, lev_p, welch_res, ph_results):
    dv, fa = q(ds.label(v)), q(ds.label(factor))
    k, n = len(groups), sum(len(g) for g in groups)
    means = [g.mean() for g in groups]
    hi_i, lo_i = int(np.argmax(means)), int(np.argmin(means))
    unequal = sig(lev_p)
    use_welch = unequal and welch_res is not None
    if use_welch:
        f, d1, d2, p = welch_res
        stat_txt = trf("*F* de Welch({0}, {1}) = {2}, {3}", fint(d1), fmt(d2, 2), fmt(f, 2), ap(p))
    else:
        p = tab["p"]
        stat_txt = f"*F*({k - 1}, {tab['dfw']}) = {fmt(tab['f'], 2)}, {ap(p)}"
    if sig(p):
        r.interp(trf("{0} varie significativement selon {1} ({2}) : au moins un groupe diffère des autres. Moyenne la plus élevée : {3} ({4}) ; la plus basse : {5} ({6}).", dv, fa, stat_txt, q(labels[hi_i]), fmt(means[hi_i], 2), q(labels[lo_i]), fmt(means[lo_i], 2)))
    else:
        r.interp(trf("Pas de différence significative de {0} entre les groupes de {1} ({2}).", dv, fa, stat_txt))
    r.interp(trf("Taille d'effet : η² = {0} (effet {1}) ; {2} explique environ {3} % de la variance de {4}. ω² = {5} (estimation moins biaisée).", fr(tab['eta2']), size_eta(tab['eta2']), fa, pct(100 * tab['eta2']), dv, fr(tab['omega2'])),
             "detail")
    if isnum(lev_p):
        if unequal and welch_res is None:
            r.interp(trf("Le test de Levene est significatif ({0}) : les variances ne sont pas homogènes. Relancez l'ANOVA en cochant « Welch » et utilisez le post hoc Games-Howell.", ap(lev_p)), "warn")
        elif unequal:
            r.interp(trf("Levene significatif ({0}) : la lecture s'appuie sur l'ANOVA de Welch.", ap(lev_p)), "detail")
        else:
            r.interp(trf("Levene non significatif ({0}) : l'hypothèse d'homogénéité des variances est acceptable, le F classique peut être lu.", ap(lev_p)), "detail")
    if any(len(g) < 2 for g in groups):
        r.interp(tr("Un groupe compte moins de 2 observations : les résultats sont fragiles."), "warn")
    pairs_done = False
    for method, rows in ph_results:
        if unequal and method != tr("Games-Howell") and any(m == tr("Games-Howell") for m, _ in ph_results):
            continue
        seen, sigs = set(), []
        for row in rows:
            key = frozenset((row[0], row[1]))
            if key in seen:
                continue
            seen.add(key)
            if row[2].endswith("*"):
                sigs.append(trf("{0} et {1} (différence = {2}, *p* {3})", q(row[0]), q(row[1]), row[2].rstrip('*'), row[4] if row[4].startswith('<') else '= ' + row[4]))
        if sigs:
            r.interp(trf("Post hoc {0} : différences significatives entre ", method) + " ; ".join(sigs) + ".")
        else:
            r.interp(trf("Post hoc {0} : aucune paire de groupes ne diffère significativement", method)
                     + (tr(" malgré un F significatif (effet diffus ou puissance insuffisante).") if sig(p) else "."))
        if unequal and method != tr("Games-Howell"):
            r.interp(trf("Avec des variances inégales, {0} est moins approprié que Games-Howell.", method), "warn")
        pairs_done = True
        break
    if sig(p) and not pairs_done and k > 2:
        r.interp(tr("Pour savoir quels groupes diffèrent, relancez l'ANOVA avec un test post hoc (Tukey, ou Games-Howell si les variances sont inégales)."), "warn")
    desc = ", ".join(trf("{0} (*M* = {1}, *ÉT* = {2})", lab, fmt(g.mean(), 2), fmt(g.std(ddof=1), 2))
                     for lab, g in zip(labels, groups) if len(g) > 1)
    r.interp(trf("Une ANOVA à un facteur{0} {1} de {2} sur {3}, {4}, η² = {5}. Moyennes : {6}.", tr(" avec correction de Welch") if use_welch else '', tr("montre un effet significatif") if sig(p) else tr("ne montre pas d’effet significatif"), ds.label(factor), ds.label(v), stat_txt, fr(tab['eta2']), desc), "apa")
    r.interp(tr("L'ANOVA compare la variance entre les groupes à la variance à l'intérieur des groupes (rapport F). Un F significatif dit seulement qu'il existe une différence quelque part ; les tests post hoc disent où, en contrôlant le risque d'erreur dû aux comparaisons multiples. Repères pour η² : 0,01 petit ; 0,06 moyen ; 0,14 grand."), "learn")
    if n < 10 * k:
        r.interp(trf("Effectif modeste ({0} observations pour {1} groupes) : puissance limitée pour détecter des effets petits.", n, k), "warn")


def oneway_anova(ds, df, dependents, factor, descriptives_=True, homogeneity=True, welch=False, bf=False,
                 posthocs=(), means_plot=False):
    need(dependents)
    need_numeric(ds, dependents)
    if not factor:
        raise AnalysisError(tr("Sélectionnez un facteur."))
    r = Result(tr("ANOVA à 1 facteur"))
    for v in dependents:
        sub = df[[v, factor]].copy()
        sub[v] = num(sub, v)
        sub = sub.dropna()
        vals = [val for val in sorted_values(sub[factor])]
        groups = [sub[sub[factor].map(vkey) == vkey(val)][v].values for val in vals]
        keep = [i for i, g in enumerate(groups) if len(g) > 0]
        vals, groups = [vals[i] for i in keep], [groups[i] for i in keep]
        labels = [ds.value_label(factor, val) for val in vals]
        if len(groups) < 2:
            raise AnalysisError(trf("Le facteur doit avoir au moins 2 groupes non vides (« {0} »).", v))
        r.heading(ds.label(v))
        if descriptives_:
            rows = []
            for lab, g in zip(labels + [tr("Total")], groups + [np.concatenate(groups)]):
                lo, hi = mean_ci(g)
                rows.append([lab, fint(len(g)), fmt(g.mean(), 2), fmt(g.std(ddof=1) if len(g) > 1 else np.nan, 3),
                             fmt(stats.sem(g) if len(g) > 1 else np.nan, 3), fmt(lo, 3), fmt(hi, 3), fmt(g.min(), 2),
                             fmt(g.max(), 2)])
            r.table(tr("Descriptives"), ["", "N", tr("Moyenne"), tr("Écart type"), tr("Erreur std."), tr("IC 95 % inférieur"),
                                     tr("IC 95 % supérieur"), tr("Minimum"), tr("Maximum")], rows)
        lev_p = float(stats.levene(*groups, center="mean").pvalue) if all(len(g) > 1 for g in groups) else np.nan
        if homogeneity:
            l1 = stats.levene(*groups, center="mean")
            l2 = stats.levene(*groups, center="median")
            k, n = len(groups), sum(len(g) for g in groups)
            r.table(tr("Test d'homogénéité des variances"), ["", tr("Statistique de Levene"), tr("ddl1"), tr("ddl2"), tr("Sig.")],
                    [[tr("Basé sur la moyenne"), fmt(l1.statistic, 3), fint(k - 1), fint(n - k), fp(l1.pvalue)],
                     [tr("Basé sur la médiane"), fmt(l2.statistic, 3), fint(k - 1), fint(n - k), fp(l2.pvalue)]])
        tab = _anova_table(groups)
        r.table(tr("ANOVA"), ["", tr("Somme des carrés"), tr("ddl"), tr("Carré moyen"), "F", tr("Sig.")], tab["rows"])
        r.table(tr("Tailles d'effet de l'ANOVA"), ["", tr("Estimation ponctuelle")],
                [[tr("Êta carré"), fmt(tab["eta2"], 3)], [tr("Oméga carré (effet fixe)"), fmt(tab["omega2"], 3)]])
        welch_res = None
        if (welch or bf) and all(len(g) > 1 and g.var(ddof=1) > 0 for g in groups):
            rows = []
            if welch:
                f, d1, d2, p = welch_anova(groups)
                welch_res = (f, d1, d2, p)
                rows.append([tr("Welch"), fmt(f, 3), fint(d1), fmt(d2, 3), fp(p)])
            if bf:
                f, d1, d2, p = brown_forsythe(groups)
                rows.append([tr("Brown-Forsythe"), fmt(f, 3), fint(d1), fmt(d2, 3), fp(p)])
            r.table(tr("Tests robustes d'égalité des moyennes"), ["", tr("Statistiqueᵃ"), tr("ddl1"), tr("ddl2"), tr("Sig.")], rows,
                    [tr("a. F distribué asymptotiquement.")])
        ph_results = []
        for method in posthocs:
            rows = posthoc_rows(groups, labels, method, tab["msw"], tab["dfw"])
            ph_results.append((method, rows))
            r.table(trf("Comparaisons multiples – {0}", method),
                    [f"(I) {ds.label(factor)}", f"(J) {ds.label(factor)}", tr("Différence moyenne (I-J)"), tr("Erreur std."),
                     tr("Sig."), tr("IC 95 % inférieur"), tr("IC 95 % supérieur")], rows,
                    [tr("* La différence moyenne est significative au niveau 0,05.")])
        _interp_anova(r, ds, v, factor, labels, groups, tab, lev_p, welch_res, ph_results)
        if means_plot:
            fig, ax = new_fig()
            ax.plot(range(len(groups)), [g.mean() for g in groups], marker="o", color=PALETTE[0])
            ax.set_xticks(range(len(groups)), labels)
            ax.set_xlabel(ds.label(factor))
            ax.set_ylabel(trf("Moyenne de {0}", ds.label(v)))
            r.image(fig_png(fig), trf("Diagramme des moyennes – {0}", ds.label(v)))
    return r


# ====================================================================== corrélations
def correlations(ds, df, variables, methods=("pearson",), two_tailed=True, flag=True):
    need(variables, 2)
    need_numeric(ds, variables)
    r = Result(tr("Corrélations"))
    names = {"pearson": tr("Corrélation de Pearson"), "spearman": tr("Rho de Spearman"), "kendall": tr("Tau-b de Kendall")}
    for meth in methods:
        rows = []
        for a in variables:
            line_r, line_p, line_n = [ds.label(a), names[meth]], ["", trf("Sig. ({0})", tr("bilatérale") if two_tailed else tr("unilatérale"))], ["", "N"]
            for b in variables:
                sub = pd.DataFrame({"a": num(df, a), "b": num(df, b)}).dropna()
                n = len(sub)
                if a == b:
                    line_r.append("1")
                    line_p.append("")
                elif n < 3 or sub["a"].std() == 0 or sub["b"].std() == 0:
                    line_r.append("ᵇ")
                    line_p.append("")
                else:
                    if meth == "pearson":
                        rv, p = stats.pearsonr(sub["a"], sub["b"])
                    elif meth == "spearman":
                        rv, p = stats.spearmanr(sub["a"], sub["b"])
                    else:
                        rv, p = stats.kendalltau(sub["a"], sub["b"])
                    p = p if two_tailed else p / 2
                    line_r.append(fmt(rv, 3) + (stars(p) if flag else ""))
                    line_p.append(fp(p))
                line_n.append(fint(n))
            rows += [line_r, line_p, line_n]
        notes = []
        if flag:
            notes = [tr("** La corrélation est significative au niveau 0,01."), tr("* La corrélation est significative au niveau 0,05.")]
        r.table(trf("Corrélations – {0}", names[meth]), ["", ""] + [ds.label(v) for v in variables], rows, notes)
        _interp_corr(r, ds, df, variables, meth, names[meth], two_tailed)
    r.interp(tr("Une corrélation mesure l'intensité d'une relation (−1 à +1) ; elle ne prouve pas que l'une des variables cause l'autre. Repères de Cohen : 0,10 faible ; 0,30 modérée ; 0,50 forte. Pearson suppose une relation linéaire entre variables d'échelle ; Spearman et Kendall conviennent aux rangs, aux échelles ordinales et aux relations monotones non linéaires."), "learn")
    return r


def _interp_corr(r, ds, df, variables, meth, name, two_tailed):
    sym = {"pearson": "*r*", "spearman": "*r*s", "kendall": "τ"}[meth]
    pairs = []
    for a, b in itertools.combinations(variables, 2):
        sub = pd.DataFrame({"a": num(df, a), "b": num(df, b)}).dropna()
        if len(sub) < 3 or sub["a"].std() == 0 or sub["b"].std() == 0:
            continue
        fn = {"pearson": stats.pearsonr, "spearman": stats.spearmanr, "kendall": stats.kendalltau}[meth]
        rv, p = fn(sub["a"], sub["b"])
        p = p if two_tailed else p / 2
        pairs.append((abs(rv), a, b, float(rv), float(p), len(sub)))
    pairs.sort(reverse=True)
    shown = pairs[:10]
    for _, a, b, rv, p, n in shown:
        sens = tr("positive (quand l'une augmente, l'autre tend à augmenter)") if rv > 0 else \
            tr("négative (quand l'une augmente, l'autre tend à diminuer)")
        if sig(p):
            r.interp(trf("{0} et {1} : corrélation {2} et {3}, {4}({5}) = {6}, {7}.", q(ds.label(a)), q(ds.label(b)), size_r(rv), sens, sym, n - 2, fr(rv), ap(p)))
        else:
            r.interp(trf("{0} et {1} : pas de corrélation significative ({2}({3}) = {4}, {5}).", q(ds.label(a)), q(ds.label(b)), sym, n - 2, fr(rv), ap(p)), "detail")
        r.interp(trf("{0} entre {1} et {2} : {3}({4}) = {5}, {6}.", name, ds.label(a), ds.label(b), sym, n - 2, fr(rv), ap(p)), "apa")
    if len(pairs) > len(shown):
        r.interp(trf("{0} autre(s) paire(s) non commentée(s) (les plus faibles).", len(pairs) - len(shown)), "detail")
    if len(pairs) >= 6:
        r.interp(trf("{0} corrélations testées : avec autant de tests, quelques résultats significatifs peuvent apparaître par hasard. Envisagez une correction (Bonferroni : α / nombre de tests).", len(pairs)), "warn")


# ====================================================================== régression linéaire
def _fit(y, X):
    import statsmodels.api as sm
    return sm.OLS(y, sm.add_constant(X, has_constant="add")).fit()


def _stepwise(y, X, method, pin, pout):
    cols = list(X.columns)
    included = list(cols) if method == tr("Descendante") else []
    steps = []
    for _ in range(200):
        changed = False
        if method in (tr("Ascendante"), tr("Pas à pas")):
            best, best_p = None, 1.0
            for c in [c for c in cols if c not in included]:
                p = _fit(y, X[included + [c]]).pvalues[c]
                if p < best_p:
                    best, best_p = c, p
            if best is not None and best_p <= pin:
                included.append(best)
                steps.append((tr("Introduite"), best, best_p))
                changed = True
        if method in (tr("Descendante"), tr("Pas à pas")) and included:
            pv = _fit(y, X[included]).pvalues.drop("const")
            worst = pv.idxmax()
            if pv[worst] >= pout:
                included.remove(worst)
                steps.append((tr("Éliminée"), worst, pv[worst]))
                changed = True
        if not changed:
            break
    return included, steps


def _interp_regression(r, ds, dependent, X, y, model, vif, dw, infl, method):
    n, k = len(y), X.shape[1]
    dv = q(ds.label(dependent))
    r2, adj = model.rsquared, model.rsquared_adj
    f_txt = f"*F*({k}, {n - k - 1}) = {fmt(model.fvalue, 2)}, {ap(model.f_pvalue)}"
    if sig(model.f_pvalue):
        r.interp(trf("Le modèle prédit significativement {0} ({1}) et explique {2} % de sa variance (R² = {3} ; R² ajusté = {4}).", dv, f_txt, pct(100 * r2), fr(r2), fr(adj)))
    else:
        r.interp(trf("Le modèle ne prédit pas significativement {0} ({1} ; R² = {2}).", dv, f_txt, fr(r2)))
    f2 = r2 / (1 - r2) if r2 < 1 else np.nan
    r.interp(trf("Taille d'effet globale : f² = {0} (", fmt(f2, 2))
             + _size(f2, (0.02, 0.15, 0.35), (tr("négligeable"), "petite", "moyenne", "grande")) + ").", "detail")
    sd_y = y.std(ddof=1)
    apa_pred = []
    for c in X.columns:
        b, p = model.params[c], model.pvalues[c]
        beta = b * X[c].std(ddof=1) / sd_y
        sens = tr("augmente") if b > 0 else tr("diminue")
        if sig(p):
            r.interp(trf("{0} est un prédicteur significatif : à autres variables constantes, quand il augmente d'une unité, {1} {2} en moyenne de {3} (β = {4}, *t* = {5}, {6}).", q(ds.label(c)), dv, sens, fmt(abs(b), 2), fr(beta), fmt(model.tvalues[c], 2), ap(p)))
        else:
            r.interp(trf("{0} n'apporte pas de contribution significative une fois les autres prédicteurs pris en compte (β = {1}, {2}).", q(ds.label(c)), fr(beta), ap(p)), "detail")
        apa_pred.append(f"{ds.label(c)} (β = {fr(beta)}, *t* = {fmt(model.tvalues[c], 2)}, {ap(p)})")
    if k > 1:
        sig_betas = [(abs(model.params[c] * X[c].std(ddof=1) / sd_y), c) for c in X.columns if sig(model.pvalues[c])]
        if len(sig_betas) > 1:
            best = max(sig_betas)[1]
            r.interp(trf("Parmi les prédicteurs significatifs, {0} a le poids standardisé (β) le plus élevé.", q(ds.label(best))), "detail")
    high_vif = [c for c, val in vif.items() if isnum(val) and val >= 5]
    if high_vif:
        r.interp(tr("Colinéarité : VIF ≥ 5 pour ") + ", ".join(q(ds.label(c)) for c in high_vif) + tr(". Ces prédicteurs sont fortement liés entre eux ; leurs coefficients sont instables. Envisagez d'en retirer un ou de les combiner."), "warn")
    if isnum(dw) and not 1.5 <= dw <= 2.5:
        r.interp(trf("Durbin-Watson = {0} (hors de 1,5 – 2,5) : les résidus semblent autocorrélés ; vérifiez l'indépendance des observations (ordre de saisie, mesures répétées).", fmt(dw, 2)), "warn")
    cooks = infl.cooks_distance[0]
    n_infl = int((cooks > 4 / n).sum())
    if n_infl:
        r.interp(trf("{0} observation(s) influente(s) (distance de Cook > 4/n = {1}). Examinez-les (cochez « Enregistrer › Distance de Cook ») avant de conclure.", n_infl, fmt(4 / n, 3)), "warn" if n_infl > 0.05 * n else
                 "detail")
    if n < 10 * k + 10:
        r.interp(trf("Effectif réduit ({0} observations pour {1} prédicteur(s)) : la règle usuelle demande au moins 10 à 20 observations par prédicteur.", n, k), "warn")
    if method != tr("Entrée"):
        r.interp(trf("Méthode « {0} » : la sélection automatique capitalise sur le hasard de l'échantillon. Justifiez les prédicteurs par la théorie et validez le modèle sur d'autres données.", method), "warn")
    r.interp(trf("Une régression linéaire {0} a été réalisée pour prédire {1}. Le modèle {2} significatif, {3}, R² = {4}, R² ajusté = {5}. Prédicteurs : ", tr("multiple") if k > 1 else tr("simple"), ds.label(dependent), tr("est") if sig(model.f_pvalue) else tr("n’est pas"), f_txt, fr(r2), fr(adj)) + " ; ".join(apa_pred) + ".", "apa")
    r.interp(tr("B se lit dans l'unité des variables (changement de la VD pour +1 unité du prédicteur) ; β, standardisé, permet de comparer les prédicteurs entre eux. Vérifiez la linéarité, la normalité et l'homogénéité des résidus avec les graphiques (histogramme, P-P, ZRESID × ZPRED)."), "learn")


def linear_regression(ds, df, dependent, independents, method=tr("Entrée"), pin=0.05, pout=0.10, ci=True,
                      collinearity=True, durbin=True, desc=False, plots=(), save=()):
    if not dependent or not independents:
        raise AnalysisError(tr("Sélectionnez une variable dépendante et au moins une variable indépendante."))
    need_numeric(ds, [dependent] + list(independents))
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    from statsmodels.stats.stattools import durbin_watson
    r = Result(tr("Régression linéaire"))
    data = pd.DataFrame({c: num(df, c) for c in [dependent] + list(independents)}).dropna()
    if len(data) < len(independents) + 2:
        raise AnalysisError(tr("Pas assez d'observations complètes pour estimer le modèle."))
    y, X = data[dependent], data[list(independents)]
    if desc:
        r.table(tr("Statistiques descriptives"), ["", tr("Moyenne"), tr("Écart type"), "N"],
                [[ds.label(c), fmt(data[c].mean(), 3), fmt(data[c].std(), 3), fint(len(data))] for c in data.columns])
        cm = data.corr()
        r.table(tr("Corrélations (Pearson)"), [""] + [ds.label(c) for c in data.columns],
                [[ds.label(a)] + [fmt(cm.loc[a, b], 3) for b in data.columns] for a in data.columns])
    if method != tr("Entrée"):
        chosen, steps = _stepwise(y, X, method, pin, pout)
        r.table(tr("Variables introduites / éliminées"), [tr("Étape"), tr("Action"), tr("Variable"), tr("Sig.")],
                [[str(i + 1), a, ds.label(v), fp(p)] for i, (a, v, p) in enumerate(steps)],
                [trf("Méthode : {0} (critère : probabilité de F pour introduire ≤ {1}, pour éliminer ≥ {2}).", method, fmt(pin, 3), fmt(pout, 3))])
        if not chosen:
            r.text(tr("Aucune variable ne satisfait le critère d'introduction : aucun modèle n'a été estimé."))
            r.interp(tr("Aucun prédicteur n'améliore significativement la prédiction : aucun modèle n'a été retenu."))
            return r
        X = X[chosen]
    model = _fit(y, X)
    n, k = len(y), X.shape[1]
    rr = math.sqrt(max(model.rsquared, 0))
    summ = [["1", fmt(rr, 3), fmt(model.rsquared, 3), fmt(model.rsquared_adj, 3), fmt(math.sqrt(model.mse_resid), 4)]]
    cols = [tr("Modèle"), "R", "R²", tr("R² ajusté"), tr("Erreur std. de l'estimation")]
    if durbin:
        summ[0].append(fmt(durbin_watson(model.resid), 3))
        cols.append(tr("Durbin-Watson"))
    r.table(tr("Récapitulatif du modèle"), cols, summ,
            [trf("Prédicteurs : (Constante), {0}.", ', '.join(ds.label(c) for c in X.columns)),
             trf("Variable dépendante : {0}.", ds.label(dependent))])
    ssr, sse = model.ess, model.ssr
    r.table(tr("ANOVA"), [tr("Modèle"), tr("Somme des carrés"), tr("ddl"), tr("Carré moyen"), "F", tr("Sig.")],
            [[tr("Régression"), fmt(ssr, 3), fint(k), fmt(ssr / k, 3), fmt(model.fvalue, 3), fp(model.f_pvalue)],
             [tr("Résidus"), fmt(sse, 3), fint(n - k - 1), fmt(sse / (n - k - 1), 3), "", ""],
             [tr("Total"), fmt(ssr + sse, 3), fint(n - 1), "", "", ""]])
    cint = model.conf_int(0.05)
    sd_y = y.std(ddof=1)
    vif = {}
    if collinearity and k > 1:
        import statsmodels.api as sm
        design = sm.add_constant(X, has_constant="add").values
        for i, c in enumerate(X.columns, start=1):
            vif[c] = variance_inflation_factor(design, i)
    head = [tr("Modèle"), "B", tr("Erreur std."), tr("Bêta"), "t", tr("Sig.")]
    if ci:
        head += [tr("IC 95 % inférieur"), tr("IC 95 % supérieur")]
    if collinearity:
        head += [tr("Tolérance"), "VIF"]
    rows = []
    for c in ["const"] + list(X.columns):
        line = [tr("(Constante)") if c == "const" else ds.label(c), fmt(model.params[c], 3), fmt(model.bse[c], 3),
                "" if c == "const" else fmt(model.params[c] * X[c].std(ddof=1) / sd_y, 3), fmt(model.tvalues[c], 3),
                fp(model.pvalues[c])]
        if ci:
            line += [fmt(cint.loc[c, 0], 3), fmt(cint.loc[c, 1], 3)]
        if collinearity:
            if c == "const":
                line += ["", ""]
            else:
                vv = vif.get(c, 1.0)
                line += [fmt(1 / vv, 3), fmt(vv, 3)]
        rows.append(line)
    r.table(tr("Coefficients"), head, rows, [trf("Variable dépendante : {0}.", ds.label(dependent))])
    infl = model.get_influence()
    _interp_regression(r, ds, dependent, X, y, model, vif, durbin_watson(model.resid), infl, method)
    zres = model.resid / math.sqrt(model.mse_resid)
    if "hist" in plots:
        r.image(histogram_png(zres.values, tr("Résidus standardisés"), True), tr("Histogramme des résidus standardisés"))
    if "pp" in plots:
        fig, ax = new_fig(5, 5)
        sres = np.sort(zres.values)
        emp = (np.arange(1, len(sres) + 1) - 0.5) / len(sres)
        ax.plot(stats.norm.cdf(sres), emp, "o", ms=3, color=PALETTE[0])
        ax.plot([0, 1], [0, 1], color="#555", lw=1)
        ax.set_xlabel(tr("Probabilité cumulée observée"))
        ax.set_ylabel(tr("Probabilité cumulée théorique"))
        ax.set_title(tr("Graphique P-P normal des résidus standardisés"))
        r.image(fig_png(fig), tr("P-P normal des résidus"))
    if "scatter" in plots:
        fig, ax = new_fig()
        zpred = (model.fittedvalues - model.fittedvalues.mean()) / model.fittedvalues.std(ddof=1)
        ax.scatter(zpred, zres, s=12, color=PALETTE[0])
        ax.axhline(0, color="#555", lw=1)
        ax.set_xlabel(tr("Valeur prévue standardisée"))
        ax.set_ylabel(tr("Résidu standardisé"))
        r.image(fig_png(fig), tr("Résidus standardisés × valeurs prévues standardisées"))
    meta = lambda lab: {"type": "numeric", "label": lab, "decimals": 5, "measure": "scale", "values": {},  # noqa: E731
                        "missing": {"discrete": [], "range": None}, "width": 8}
    if "pred" in save:
        r.new_columns.append((ds.unique_name("PRE_1"), model.fittedvalues, meta(tr("Valeur prévue non standardisée"))))
    if "resid" in save:
        r.new_columns.append((ds.unique_name("RES_1"), model.resid, meta(tr("Résidu non standardisé"))))
    if "zresid" in save:
        r.new_columns.append((ds.unique_name("ZRE_1"), zres, meta(tr("Résidu standardisé"))))
    if "cook" in save:
        r.new_columns.append((ds.unique_name("COO_1"), pd.Series(infl.cooks_distance[0], index=y.index),
                              meta(tr("Distance de Cook"))))
    if save:
        r.text(tr("Les variables demandées ont été ajoutées au jeu de données."))
    return r


# ====================================================================== tests non paramétriques
def _ranks_ties(x):
    _, counts = np.unique(x, return_counts=True)
    return ((counts ** 3) - counts).sum()


def np_chisquare(ds, df, variables, expected=""):
    need(variables)
    r = Result(tr("Test du khi-carré (ajustement)"))
    trows = []
    for v in variables:
        s = df[v].dropna()
        s = s[s.map(vkey) != ""]
        cats = sorted_values(s)
        obs = np.array([(s.map(vkey) == vkey(c)).sum() for c in cats], float)
        n = obs.sum()
        if expected.strip():
            props = np.array([parse_number(p) for p in expected.replace(",", ";").split(";") if p.strip()], float)
            if len(props) != len(cats):
                raise AnalysisError(trf("« {0} » a {1} catégories : indiquez autant de valeurs attendues.", v, len(cats)))
            exp = n * props / props.sum()
        else:
            exp = np.full(len(cats), n / len(cats))
        chi, p = stats.chisquare(obs, exp)
        rows = [[ds.value_label(v, c), fint(o), fmt(e, 1), fmt(o - e, 1)] for c, o, e in zip(cats, obs, exp)]
        rows.append([tr("Total"), fint(n), "", ""])
        r.table(ds.label(v), ["", tr("N observé"), tr("N théorique"), tr("Résidus")], rows)
        trows.append([ds.label(v), fmt(chi, 3), fint(len(cats) - 1), fp(p)])
        ref = tr("la répartition attendue") if expected.strip() else tr("une répartition égale entre les catégories")
        if sig(p):
            i_over, i_under = int(np.argmax(obs - exp)), int(np.argmin(obs - exp))
            r.interp(trf("{0} : la répartition observée s'écarte significativement de {1} (χ²({2}) = {3}, {4}). {5} est sur-représentée ({6} contre {7} attendus), {8} sous-représentée ({9} contre {10}).", q(ds.label(v)), ref, len(cats) - 1, fmt(chi, 2), ap(p), q(ds.value_label(v, cats[i_over])), fint(obs[i_over]), fmt(exp[i_over], 1), q(ds.value_label(v, cats[i_under])), fint(obs[i_under]), fmt(exp[i_under], 1)))
        else:
            r.interp(trf("{0} : la répartition observée est compatible avec {1} (χ²({2}) = {3}, {4}).", q(ds.label(v)), ref, len(cats) - 1, fmt(chi, 2), ap(p)))
        if (exp < 5).any():
            r.interp(tr("Au moins une catégorie a un effectif attendu inférieur à 5 : le test est peu fiable ; regroupez des catégories."), "warn")
        r.interp(trf("Un test du khi-carré d'ajustement {0} à {1} pour {2}, χ²({3}, *N* = {4}) = {5}, {6}.", tr("montre un écart significatif") if sig(p) else tr("ne montre pas d’écart significatif"), ref, ds.label(v), len(cats) - 1, fint(n), fmt(chi, 2), ap(p)), "apa")
    r.table(tr("Statistiques de test"), ["", tr("Khi-carré"), tr("ddl"), tr("Sig. asymptotique")], trows)
    return r


def np_binomial(ds, df, variables, test_prop=0.5, cut=""):
    need(variables)
    r = Result(tr("Test binomial"))
    rows = []
    for v in variables:
        s = df[v].dropna()
        s = s[s.map(vkey) != ""]
        if cut.strip():
            c = parse_number(cut)
            x = pd.to_numeric(s, errors="coerce").dropna()
            g1, g2 = x <= c, x > c
            labs = (f"<= {fmt(c, 2)}", f"> {fmt(c, 2)}")
        else:
            cats = sorted_values(s)
            if len(cats) != 2:
                raise AnalysisError(trf("« {0} » n'est pas dichotomique : indiquez un point de coupure.", v))
            g1, g2 = s.map(vkey) == vkey(cats[0]), s.map(vkey) == vkey(cats[1])
            labs = (ds.value_label(v, cats[0]), ds.value_label(v, cats[1]))
        k, n = int(g1.sum()), int(g1.sum() + g2.sum())
        res = stats.binomtest(k, n, test_prop)
        if sig(res.pvalue):
            r.interp(trf("{0} : la proportion de {1} ({2}) diffère significativement de la proportion de test {3} (test binomial exact, {4}, N = {5}).", q(ds.label(v)), q(labs[0]), fmt(k / n, 2), fmt(test_prop, 2), ap(res.pvalue), n))
        else:
            r.interp(trf("{0} : la proportion de {1} ({2}) est compatible avec {3} ({4}, N = {5}).", q(ds.label(v)), q(labs[0]), fmt(k / n, 2), fmt(test_prop, 2), ap(res.pvalue), n))
        ci = res.proportion_ci(0.95)
        r.interp(trf("IC 95 % de la proportion : [{0} ; {1}].", fmt(ci.low, 2), fmt(ci.high, 2)), "detail")
        r.interp(trf("Un test binomial exact indique que la proportion de {0} ({1}, {2}/{3}) {4} significativement de {5}, {6}.", labs[0], fmt(k / n, 2), k, n, tr("diffère") if sig(res.pvalue) else tr("ne diffère pas"), fmt(test_prop, 2), ap(res.pvalue)), "apa")
        rows += [[ds.label(v), tr("Groupe 1"), labs[0], fint(k), fmt(k / n, 2), fmt(test_prop, 2), fp(res.pvalue)],
                 ["", tr("Groupe 2"), labs[1], fint(n - k), fmt((n - k) / n, 2), "", ""],
                 ["", tr("Total"), "", fint(n), "1,00", "", ""]]
    r.table(tr("Test binomial"), ["", "", tr("Catégorie"), "N", tr("Prop. observée"), tr("Prop. de test"), tr("Sig. exacte (bilatérale)")],
            rows)
    return r


def np_ks_one(ds, df, variables):
    need(variables)
    need_numeric(ds, variables)
    from statsmodels.stats.diagnostic import lilliefors
    r = Result(tr("Test de Kolmogorov-Smirnov à un échantillon"))
    rows = []
    for v in variables:
        x = num(df, v).dropna().values
        if len(x) < 4:
            raise AnalysisError(trf("Pas assez d'observations pour « {0} ».", v))
        m, s = x.mean(), x.std(ddof=1)
        ks = stats.kstest(x, stats.norm(loc=m, scale=s).cdf)
        lil, lil_p = lilliefors(x, dist="norm", pvalmethod="table")
        rows.append([ds.label(v), fint(len(x)), fmt(m, 3), fmt(s, 3), fmt(ks.statistic, 3), fp(ks.pvalue), fp(lil_p)])
        if sig(lil_p):
            r.interp(trf("{0} : la distribution s'écarte significativement de la loi normale (Lilliefors, {1}, n = {2}).", q(ds.label(v)), ap(lil_p), len(x)))
        else:
            r.interp(trf("{0} : la distribution est compatible avec la loi normale (Lilliefors, {1}, n = {2}).", q(ds.label(v)), ap(lil_p), len(x)))
        r.interp(trf("Test de Kolmogorov-Smirnov avec correction de Lilliefors pour {0} : *D*({1}) = {2}, {3}.", ds.label(v), len(x), fmt(ks.statistic, 2), ap(lil_p)), "apa")
    r.interp(tr("Les paramètres de la loi normale sont estimés à partir des données : lisez la colonne Lilliefors (la signification asymptotique est trop optimiste). Pour n < 50, Shapiro-Wilk (menu Explorer) est plus puissant ; pour de grands n, regardez aussi le Q-Q plot."), "learn")
    r.table(tr("Test de Kolmogorov-Smirnov (loi normale)"),
            ["", "N", tr("Moyenne"), tr("Écart type"), tr("Statistique de test"), tr("Sig. asymptotique"), tr("Sig. (Lilliefors)ᵃ")],
            rows, [tr("a. Paramètres estimés à partir des données : la correction de Lilliefors est recommandée.")])
    return r


def mann_whitney(ds, df, dependents, group, g1, g2):
    need(dependents)
    need_numeric(ds, dependents)
    v1, v2 = resolve_value(ds, group, g1), resolve_value(ds, group, g2)
    r = Result(tr("Test U de Mann-Whitney"))
    rrows, trows = [], []
    for v in dependents:
        sub = pd.DataFrame({"y": num(df, v), "g": df[group]}).dropna()
        x1 = sub[sub["g"].map(vkey) == vkey(v1)]["y"].values
        x2 = sub[sub["g"].map(vkey) == vkey(v2)]["y"].values
        n1, n2 = len(x1), len(x2)
        if not n1 or not n2:
            raise AnalysisError(trf("Un des deux groupes est vide pour « {0} ».", v))
        allx = np.concatenate([x1, x2])
        rk = stats.rankdata(allx)
        r1, r2 = rk[:n1].sum(), rk[n1:].sum()
        u1 = r1 - n1 * (n1 + 1) / 2
        u = min(u1, n1 * n2 - u1)
        N = n1 + n2
        var = n1 * n2 / 12 * ((N + 1) - _ranks_ties(allx) / (N * (N - 1)))
        z = (u - n1 * n2 / 2) / math.sqrt(var) if var > 0 else np.nan
        p = 2 * stats.norm.sf(abs(z)) if var > 0 else np.nan
        rrows += [[ds.label(v), ds.value_label(group, v1), fint(n1), fmt(r1 / n1, 2), fmt(r1, 2)],
                  ["", ds.value_label(group, v2), fint(n2), fmt(r2 / n2, 2), fmt(r2, 2)],
                  ["", tr("Total"), fint(N), "", ""]]
        exact = ""
        if N <= 40 and _ranks_ties(allx) == 0:
            exact = fp(stats.mannwhitneyu(x1, x2, method="exact").pvalue)
        w = (r1 if n1 < n2 else r2) if n1 != n2 else min(r1, r2)
        trows.append([ds.label(v), fmt(u, 3), fmt(w, 3), fmt(z, 3), fp(p),
                      exact, fmt(abs(z) / math.sqrt(N), 3)])
        reff = abs(z) / math.sqrt(N) if isnum(z) else np.nan
        la, lb = q(ds.value_label(group, v1)), q(ds.value_label(group, v2))
        hi, lo = (la, lb) if r1 / n1 > r2 / n2 else (lb, la)
        med = trf("médianes {0} ({1}) et {2} ({3})", fmt(np.median(x1), 2), la, fmt(np.median(x2), 2), lb)
        if sig(p):
            r.interp(trf("{0} : les valeurs du groupe {1} sont significativement plus élevées que celles du groupe {2} (*U* = {3}, *z* = {4}, {5} ; {6}).", q(ds.label(v)), hi, lo, fmt(u, 1), fmt(z, 2), ap(p), med))
        else:
            r.interp(trf("{0} : pas de différence significative entre {1} et {2} (*U* = {3}, *z* = {4}, {5} ; {6}).", q(ds.label(v)), la, lb, fmt(u, 1), fmt(z, 2), ap(p), med))
        r.interp(trf("Taille d'effet *r* = {0} ({1}).", fr(reff), size_r(reff)) + (
            trf(" Échantillon réduit : la signification exacte ({0}) est préférable.", exact) if exact else ""), "detail")
        r.interp(trf("Un test U de Mann-Whitney {0} différence significative de {1} entre {2} (*Mdn* = {3}) et {4} (*Mdn* = {5}), *U* = {6}, *z* = {7}, {8}, *r* = {9}.", tr("indique une") if sig(p) else tr("n’indique pas de"), ds.label(v), ds.value_label(group, v1), fmt(np.median(x1), 2), ds.value_label(group, v2), fmt(np.median(x2), 2), fmt(u, 1), fmt(z, 2), ap(p), fr(reff)), "apa")
    r.table(tr("Rangs"), ["", ds.label(group), "N", tr("Rang moyen"), tr("Somme des rangs")], rrows)
    r.table(tr("Statistiques de test"), ["", tr("U de Mann-Whitney"), tr("W de Wilcoxon"), "Z", tr("Sig. asymptotique (bilatérale)"),
                                     tr("Sig. exacte (bilatérale)"), tr("r (taille d'effet)")], trows,
            ["r = |Z| / √N."])
    r.interp(tr("Mann-Whitney compare deux groupes indépendants à partir des rangs plutôt que des valeurs : il convient aux variables ordinales et aux distributions non normales. On rapporte les médianes plutôt que les moyennes. Repères pour r : 0,1 faible ; 0,3 modéré ; 0,5 fort."), "learn")
    return r


def kruskal_wallis(ds, df, dependents, group, dunn=True):
    need(dependents)
    need_numeric(ds, dependents)
    if not group:
        raise AnalysisError(tr("Sélectionnez une variable de regroupement."))
    r = Result(tr("Test H de Kruskal-Wallis"))
    rrows, trows = [], []
    for v in dependents:
        sub = pd.DataFrame({"y": num(df, v), "g": df[group]}).dropna()
        vals = sorted_values(sub["g"])
        groups = [sub[sub["g"].map(vkey) == vkey(val)]["y"].values for val in vals]
        if len(groups) < 2:
            raise AnalysisError(tr("Il faut au moins 2 groupes."))
        allx = np.concatenate(groups)
        rk = stats.rankdata(allx)
        N = len(allx)
        idx, mean_ranks = 0, []
        for val, g in zip(vals, groups):
            mr = rk[idx: idx + len(g)].mean()
            mean_ranks.append(mr)
            idx += len(g)
            rrows.append([ds.label(v) if val is vals[0] else "", ds.value_label(group, val), fint(len(g)), fmt(mr, 2)])
        rrows.append(["", tr("Total"), fint(N), ""])
        h, p = stats.kruskal(*groups)
        eps2 = h / ((N * N - 1) / (N + 1))
        trows.append([ds.label(v), fmt(h, 3), fint(len(groups) - 1), fp(p), fmt(eps2, 3)])
        glabs = [ds.value_label(group, val) for val in vals]
        top = int(np.argmax(mean_ranks))
        meds = ", ".join(f"{lab} (*Mdn* = {fmt(np.median(g), 2)})" for lab, g in zip(glabs, groups))
        if sig(p):
            r.interp(trf("{0} diffère significativement selon {1} (*H*({2}) = {3}, {4}) ; rang moyen le plus élevé : {5}.", q(ds.label(v)), q(ds.label(group)), len(groups) - 1, fmt(h, 2), ap(p), q(glabs[top])))
        else:
            r.interp(trf("Pas de différence significative de {0} entre les groupes de {1} (*H*({2}) = {3}, {4}).", q(ds.label(v)), q(ds.label(group)), len(groups) - 1, fmt(h, 2), ap(p)))
        r.interp(trf("Taille d'effet ε² = {0} ({1}).", fmt(eps2, 2), size_eps2(eps2)), "detail")
        if dunn and sig(p):
            ties_ = _ranks_ties(allx)
            m_ = len(groups) * (len(groups) - 1) / 2
            found = []
            for i, j in itertools.combinations(range(len(groups)), 2):
                se_ = math.sqrt((N * (N + 1) / 12 - ties_ / (12 * (N - 1))) * (1 / len(groups[i]) + 1 / len(groups[j])))
                pr_ = min(1.0, 2 * stats.norm.sf(abs((mean_ranks[i] - mean_ranks[j]) / se_)) * m_)
                if sig(pr_):
                    found.append(trf("{0} et {1} ({2} ajusté)", q(glabs[i]), q(glabs[j]), ap(pr_)))
            r.interp(tr("Comparaisons de Dunn (Bonferroni) : ") + (tr("différences significatives entre ") + " ; ".join(found)
                                                               if found else tr("aucune paire ne diffère après correction"))
                     + ".")
        elif sig(p) and len(groups) > 2:
            r.interp(tr("Cochez « Comparaisons par paires (Dunn) » pour savoir quels groupes diffèrent."), "warn")
        r.interp(trf("Un test de Kruskal-Wallis {0} différence significative de {1} selon {2}, *H*({3}) = {4}, {5}, ε² = {6}. Médianes : {7}.", tr("montre une") if sig(p) else tr("ne montre pas de"), ds.label(v), ds.label(group), len(groups) - 1, fmt(h, 2), ap(p), fmt(eps2, 2), meds), "apa")
        if dunn:
            ties = _ranks_ties(allx)
            k = len(groups)
            m = k * (k - 1) / 2
            prow = []
            for i, j in itertools.combinations(range(k), 2):
                ni, nj = len(groups[i]), len(groups[j])
                se = math.sqrt((N * (N + 1) / 12 - ties / (12 * (N - 1))) * (1 / ni + 1 / nj))
                z = (mean_ranks[i] - mean_ranks[j]) / se
                pr = 2 * stats.norm.sf(abs(z))
                prow.append([f"{ds.value_label(group, vals[i])} – {ds.value_label(group, vals[j])}",
                             fmt(mean_ranks[i] - mean_ranks[j], 3), fmt(se, 3), fmt(z, 3), fp(pr), fp(min(1, pr * m))])
            r.table(trf("Comparaisons par paires (Dunn) – {0}", ds.label(v)),
                    [tr("Échantillon 1 – Échantillon 2"), tr("Statistique de test"), tr("Erreur std."), tr("Statistique de test std."),
                     tr("Sig."), tr("Sig. ajustée (Bonferroni)")], prow)
    r.table(tr("Rangs"), ["", ds.label(group), "N", tr("Rang moyen")], rrows)
    r.table(tr("Statistiques de test"), ["", tr("H de Kruskal-Wallis"), tr("ddl"), tr("Sig. asymptotique"), tr("ε² (taille d'effet)")], trows)
    r.interp(tr("Kruskal-Wallis est l'équivalent non paramétrique de l'ANOVA à un facteur : il compare les rangs de trois groupes indépendants ou plus. Comme l'ANOVA, un résultat significatif appelle des comparaisons par paires corrigées (Dunn)."), "learn")
    return r


def wilcoxon_signed(ds, df, first, second):
    if not first or len(first) != len(second):
        raise AnalysisError(tr("Formez des paires : autant de variables dans « Variable 1 » que dans « Variable 2 »."))
    need_numeric(ds, list(first) + list(second))
    r = Result(tr("Test des rangs signés de Wilcoxon"))
    rrows, trows = [], []
    for v1, v2 in zip(first, second):
        sub = pd.DataFrame({"a": num(df, v1), "b": num(df, v2)}).dropna()
        d = (sub["b"] - sub["a"]).values
        nz = d[d != 0]
        ties = int((d == 0).sum())
        n = len(nz)
        if n == 0:
            raise AnalysisError(trf("Toutes les différences sont nulles ({0} – {1}).", v1, v2))
        rk = stats.rankdata(np.abs(nz))
        tp, tn = rk[nz > 0].sum(), rk[nz < 0].sum()
        npos, nneg = int((nz > 0).sum()), int((nz < 0).sum())
        label = f"{ds.label(v2)} – {ds.label(v1)}"
        rrows += [[label, tr("Rangs négatifs"), fint(nneg), fmt(tn / nneg if nneg else np.nan, 2), fmt(tn, 2)],
                  ["", tr("Rangs positifs"), fint(npos), fmt(tp / npos if npos else np.nan, 2), fmt(tp, 2)],
                  ["", tr("Ex aequo"), fint(ties), "", ""], ["", tr("Total"), fint(len(d)), "", ""]]
        mean = n * (n + 1) / 4
        var = n * (n + 1) * (2 * n + 1) / 24 - _ranks_ties(np.abs(nz)) / 48
        t = min(tp, tn)
        z = (t - mean) / math.sqrt(var) if var > 0 else np.nan
        z = -abs(z)
        p = 2 * stats.norm.sf(abs(z))
        trows.append([label, fmt(z, 3), fp(p), fmt(abs(z) / math.sqrt(len(d)), 3)])
        reff = abs(z) / math.sqrt(len(d)) if isnum(z) else np.nan
        la, lb = q(ds.label(v1)), q(ds.label(v2))
        meds = trf("médianes {0} ({1}) et {2} ({3})", fmt(sub['a'].median(), 2), la, fmt(sub['b'].median(), 2), lb)
        if sig(p):
            sens = trf("{0} est plus élevé que {1}", lb, la) if tp > tn else trf("{0} est plus faible que {1}", lb, la)
            r.interp(trf("Différence significative : pour la majorité des personnes, {0} ({1} hausses, {2} baisses, {3} ex aequo ; *z* = {4}, {5} ; {6}).", sens, npos, nneg, ties, fmt(z, 2), ap(p), meds))
        else:
            r.interp(trf("Pas de différence significative entre {0} et {1} ({2} hausses, {3} baisses ; *z* = {4}, {5} ; {6}).", la, lb, npos, nneg, fmt(z, 2), ap(p), meds))
        r.interp(trf("Taille d'effet *r* = {0} ({1}).", fr(reff), size_r(reff)), "detail")
        r.interp(trf("Un test des rangs signés de Wilcoxon {0} différence significative entre {1} (*Mdn* = {2}) et {3} (*Mdn* = {4}), *z* = {5}, {6}, *r* = {7}.", tr("indique une") if sig(p) else tr("n’indique pas de"), ds.label(v1), fmt(sub['a'].median(), 2), ds.label(v2), fmt(sub['b'].median(), 2), fmt(z, 2), ap(p), fr(reff)), "apa")
    r.table(tr("Rangs"), ["", "", "N", tr("Rang moyen"), tr("Somme des rangs")], rrows)
    r.table(tr("Statistiques de test"), ["", "Z", tr("Sig. asymptotique (bilatérale)"), tr("r (taille d'effet)")], trows,
            [tr("Basé sur les rangs ; r = |Z| / √N.")])
    r.interp(tr("Wilcoxon compare deux mesures appariées (mêmes personnes) à partir du rang des différences : c'est l'alternative au test t apparié quand les différences ne sont pas normales ou que la mesure est ordinale."), "learn")
    return r


def sign_test(ds, df, first, second):
    if not first or len(first) != len(second):
        raise AnalysisError(tr("Formez des paires : autant de variables dans « Variable 1 » que dans « Variable 2 »."))
    need_numeric(ds, list(first) + list(second))
    r = Result(tr("Test des signes"))
    rows = []
    for v1, v2 in zip(first, second):
        sub = pd.DataFrame({"a": num(df, v1), "b": num(df, v2)}).dropna()
        d = (sub["b"] - sub["a"]).values
        npos, nneg, ties = int((d > 0).sum()), int((d < 0).sum()), int((d == 0).sum())
        n = npos + nneg
        p = stats.binomtest(min(npos, nneg), n, 0.5).pvalue if n else np.nan
        rows.append([f"{ds.label(v2)} – {ds.label(v1)}", fint(nneg), fint(npos), fint(ties), fp(p)])
        la, lb = q(ds.label(v1)), q(ds.label(v2))
        if sig(p):
            sens = tr("hausses") if npos > nneg else tr("baisses")
            r.interp(trf("De {0} à {1}, les {2} sont significativement plus nombreuses ({3} hausses, {4} baisses, {5} ex aequo ; test des signes, {6}).", la, lb, sens, npos, nneg, ties, ap(p)))
        else:
            r.interp(trf("De {0} à {1}, hausses ({2}) et baisses ({3}) s'équilibrent statistiquement ({4}).", la, lb, npos, nneg, ap(p)))
        r.interp(trf("Test des signes entre {0} et {1} : {2} différences positives, {3} négatives, {4} ex aequo, {5}.", ds.label(v1), ds.label(v2), npos, nneg, ties, ap(p)), "apa")
    r.interp(tr("Le test des signes ne tient compte que du sens des changements, pas de leur ampleur : il est moins puissant que Wilcoxon mais n'exige presque aucune hypothèse."), "learn")
    r.table(tr("Test des signes"), ["", tr("Différences négatives"), tr("Différences positives"), tr("Ex aequo"), tr("Sig. exacte (bilatérale)")],
            rows)
    return r


def mcnemar_test(ds, df, first, second):
    if not first or len(first) != len(second):
        raise AnalysisError(tr("Formez des paires : autant de variables dans « Variable 1 » que dans « Variable 2 »."))
    from statsmodels.stats.contingency_tables import mcnemar
    r = Result(tr("Test de McNemar"))
    rows = []
    for v1, v2 in zip(first, second):
        sub = df[[v1, v2]].dropna()
        cats = sorted_values(pd.concat([sub[v1], sub[v2]]))
        if len(cats) != 2:
            raise AnalysisError(trf("{0} et {1} doivent être dichotomiques (mêmes deux valeurs).", v1, v2))
        a = [[int(((sub[v1].map(vkey) == vkey(x)) & (sub[v2].map(vkey) == vkey(y))).sum()) for y in cats] for x in cats]
        res = mcnemar(a, exact=(a[0][1] + a[1][0]) < 25)
        rows.append([f"{ds.label(v1)} & {ds.label(v2)}", fint(len(sub)), fint(a[0][1]), fint(a[1][0]), fp(res.pvalue)])
        c0, c1 = q(ds.value_label(v1, cats[0])), q(ds.value_label(v1, cats[1]))
        if sig(res.pvalue):
            r.interp(trf("Entre {0} et {1}, les changements ne sont pas symétriques : {2} personnes passent de {3} à {4} contre {5} dans l'autre sens (McNemar, {6}).", q(ds.label(v1)), q(ds.label(v2)), a[0][1], c0, c1, a[1][0], ap(res.pvalue)))
        else:
            r.interp(trf("Entre {0} et {1}, les changements ({2} de {3} à {4}, {5} en sens inverse) ne diffèrent pas significativement ({6}).", q(ds.label(v1)), q(ds.label(v2)), a[0][1], c0, c1, a[1][0], ap(res.pvalue)))
        r.interp(trf("Un test de McNemar {0} changement significatif entre {1} et {2} (N = {3}), {4}.", tr("indique un") if sig(res.pvalue) else tr("n’indique pas de"), ds.label(v1), ds.label(v2), len(sub), ap(res.pvalue)), "apa")
    r.interp(tr("McNemar compare deux mesures dichotomiques sur les mêmes personnes (oui/non avant et après) : seules les personnes qui changent de réponse comptent."), "learn")
    r.table(tr("Test de McNemar"), ["", "N", tr("Changements 1→2"), tr("Changements 2→1"), tr("Sig.")], rows,
            [tr("Test binomial exact si moins de 25 changements, sinon khi-carré avec correction de continuité.")])
    return r


def friedman(ds, df, variables):
    need(variables, 3)
    need_numeric(ds, variables)
    r = Result(tr("Test de Friedman"))
    data = pd.DataFrame({v: num(df, v) for v in variables}).dropna()
    n, k = data.shape
    if n < 2:
        raise AnalysisError(tr("Pas assez d'observations complètes."))
    ranks = data.rank(axis=1)
    r.table(tr("Rangs"), ["", tr("Rang moyen")], [[ds.label(v), fmt(ranks[v].mean(), 2)] for v in variables])
    chi, p = stats.friedmanchisquare(*[data[v].values for v in variables])
    w = chi / (n * (k - 1))
    r.table(tr("Statistiques de test"), ["", tr("Valeur")],
            [["N", fint(n)], [tr("Khi-carré"), fmt(chi, 3)], [tr("ddl"), fint(k - 1)], [tr("Sig. asymptotique"), fp(p)],
             [tr("W de Kendall (taille d'effet)"), fmt(w, 3)]])
    mr = ranks.mean()
    top, bottom = mr.idxmax(), mr.idxmin()
    if sig(p):
        r.interp(trf("Les {0} mesures diffèrent significativement (χ²({1}) = {2}, {3}) ; rang moyen le plus élevé : {4}, le plus bas : {5}.", k, k - 1, fmt(chi, 2), ap(p), q(ds.label(top)), q(ds.label(bottom))))
        r.interp(tr("Pour localiser les différences, comparez les paires de mesures avec Wilcoxon et une correction de Bonferroni."), "warn")
    else:
        r.interp(trf("Pas de différence significative entre les {0} mesures (χ²({1}) = {2}, {3}).", k, k - 1, fmt(chi, 2), ap(p)))
    r.interp(trf("W de Kendall = {0} : effet {1}.", fmt(w, 2), size_w(w)), "detail")
    r.interp(trf("Un test de Friedman {0} différence significative entre {1}, χ²({2}, *N* = {3}) = {4}, {5}, *W* = {6}.", tr("montre une") if sig(p) else tr("ne montre pas de"), ', '.join(ds.label(v) for v in variables), k - 1, n, fmt(chi, 2), ap(p), fmt(w, 2)), "apa")
    r.interp(tr("Friedman est l'alternative non paramétrique à l'ANOVA à mesures répétées : il compare trois mesures ou plus prises sur les mêmes personnes, à partir des rangs."), "learn")
    return r


def cochran_q(ds, df, variables):
    need(variables, 3)
    r = Result(tr("Test Q de Cochran"))
    data = df[variables].dropna()
    cats = sorted_values(pd.concat([data[v] for v in variables]))
    if len(cats) != 2:
        raise AnalysisError(tr("Les variables doivent être dichotomiques (deux mêmes valeurs)."))
    succ = vkey(cats[1])
    b = np.array([[1 if vkey(x) == succ else 0 for x in data[v]] for v in variables]).T
    n, k = b.shape
    cj, ri = b.sum(axis=0), b.sum(axis=1)
    big = cj.sum()
    den = k * big - (ri ** 2).sum()
    q = (k - 1) * (k * (cj ** 2).sum() - big ** 2) / den if den else np.nan
    p = stats.chi2.sf(q, k - 1) if den else np.nan
    r.table(tr("Fréquences"), ["", ds.value_label(variables[0], cats[0]), ds.value_label(variables[0], cats[1])],
            [[ds.label(v), fint(n - cj[i]), fint(cj[i])] for i, v in enumerate(variables)])
    r.table(tr("Statistiques de test"), ["", tr("Valeur")],
            [["N", fint(n)], [tr("Q de Cochran"), fmt(q, 3)], [tr("ddl"), fint(k - 1)], [tr("Sig. asymptotique"), fp(p)]])
    props = ", ".join(f"{ds.label(v)} {pct(100 * cj[i] / n)} %" for i, v in enumerate(variables))
    succ_lab = ds.value_label(variables[0], cats[1])
    if sig(p):
        r.interp(trf("La proportion de « {0} » diffère significativement entre les {1} mesures (*Q*({2}) = {3}, {4}) : {5}.", succ_lab, k, k - 1, fmt(q, 2), ap(p), props))
    else:
        r.interp(trf("La proportion de « {0} » ne diffère pas significativement entre les {1} mesures (*Q*({2}) = {3}, {4}) : {5}.", succ_lab, k, k - 1, fmt(q, 2), ap(p), props))
    r.interp(trf("Un test Q de Cochran {0} différence significative de la proportion de {1}, *Q*({2}) = {3}, {4}, *N* = {5}.", tr("montre une") if sig(p) else tr("ne montre pas de"), succ_lab, k - 1, fmt(q, 2), ap(p), n), "apa")
    r.interp(tr("Le Q de Cochran généralise McNemar à trois mesures dichotomiques ou plus prises sur les mêmes personnes."),
             "learn")
    return r


# ====================================================================== graphiques
def histogram_png(x, label, normal=True):
    fig, ax = new_fig()
    x = np.asarray(x, float)
    ax.hist(x, bins="auto", color=PALETTE[0], edgecolor="white")
    if normal and len(x) > 1 and x.std(ddof=1) > 0:
        counts, edges = np.histogram(x, bins="auto")
        width = edges[1] - edges[0]
        xs = np.linspace(x.min(), x.max(), 200)
        ax.plot(xs, stats.norm.pdf(xs, x.mean(), x.std(ddof=1)) * len(x) * width, color=PALETTE[1], lw=2)
    ax.set_xlabel(label)
    ax.set_ylabel(tr("Fréquence"))
    if len(x):
        ax.set_title(trf("Moyenne = {0} ; Écart type = {1} ; N = {2}", fmt(x.mean(), 2), fmt(x.std(ddof=1) if len(x) > 1 else np.nan, 2), len(x)), fontsize=9)
    return fig_png(fig)


def boxplot_png(data, labels, ylabel, xlabel=""):
    fig, ax = new_fig()
    data = [d for d in data]
    ax.boxplot(data, tick_labels=[l or "" for l in labels], patch_artist=True,
               boxprops={"facecolor": "#cfe0f3", "edgecolor": PALETTE[0]}, medianprops={"color": PALETTE[1]},
               flierprops={"marker": "o", "markersize": 4})
    ax.set_ylabel(ylabel)
    if xlabel:
        ax.set_xlabel(xlabel)
    return fig_png(fig)


def qq_png(x, label):
    fig, ax = new_fig(5, 5)
    (osm, osr), (slope, intercept, _) = stats.probplot(x, dist="norm")
    ax.plot(osr, osm, "o", ms=3, color=PALETTE[0])
    m, s = np.mean(x), np.std(x, ddof=1)
    xs = np.array([min(osr), max(osr)])
    ax.plot(xs, (xs - m) / s if s else xs, color="#555", lw=1)
    ax.set_xlabel(tr("Valeur observée"))
    ax.set_ylabel(tr("Valeur normale théorique"))
    ax.set_title(trf("Q-Q normal – {0}", label), fontsize=10)
    return fig_png(fig)


def chart(ds, df, kind, x=None, y=None, group=None, normal=True, fit=True, stat=tr("Effectif")):
    r = Result(tr("Graphique"))
    if kind == tr("Histogramme"):
        if not x:
            raise AnalysisError(tr("Sélectionnez une variable."))
        need_numeric(ds, [x])
        r.image(histogram_png(num(df, x).dropna().values, ds.label(x), normal), trf("Histogramme – {0}", ds.label(x)))
    elif kind == tr("Boîte à moustaches"):
        if not y:
            raise AnalysisError(tr("Sélectionnez la variable (axe Y)."))
        need_numeric(ds, [y])
        if group:
            vals = sorted_values(df[group])
            data = [num(df[df[group].map(vkey) == vkey(v)], y).dropna().values for v in vals]
            labels = [ds.value_label(group, v) for v in vals]
        else:
            data, labels = [num(df, y).dropna().values], [""]
        r.image(boxplot_png(data, labels, ds.label(y), ds.label(group) if group else ""), tr("Boîte à moustaches"))
    elif kind == tr("Nuage de points"):
        if not x or not y:
            raise AnalysisError(tr("Sélectionnez les variables X et Y."))
        need_numeric(ds, [x, y])
        fig, ax = new_fig()
        sub = pd.DataFrame({"x": num(df, x), "y": num(df, y), "g": df[group] if group else 0}).dropna()
        if group:
            for i, val in enumerate(sorted_values(sub["g"])):
                part = sub[sub["g"].map(vkey) == vkey(val)]
                ax.scatter(part["x"], part["y"], s=14, color=PALETTE[i % len(PALETTE)], label=ds.value_label(group, val))
            ax.legend(title=ds.label(group), frameon=False)
        else:
            ax.scatter(sub["x"], sub["y"], s=14, color=PALETTE[0])
        if fit and len(sub) > 2:
            slope, inter, rv, _, _ = stats.linregress(sub["x"], sub["y"])
            xs = np.array([sub["x"].min(), sub["x"].max()])
            ax.plot(xs, inter + slope * xs, color="#333", lw=1.2)
            ax.set_title(trf("R² linéaire = {0}", fmt(rv * rv, 3)), fontsize=9)
        ax.set_xlabel(ds.label(x))
        ax.set_ylabel(ds.label(y))
        r.image(fig_png(fig), tr("Nuage de points"))
    elif kind in (tr("Barres"), tr("Lignes"), tr("Barres d'erreur"), tr("Secteurs")):
        if not x:
            raise AnalysisError(tr("Sélectionnez la variable de catégories (axe X)."))
        cats = sorted_values(df[x])
        labels = [ds.value_label(x, c) for c in cats]
        fig, ax = new_fig()
        if stat == tr("Effectif") or not y or kind == tr("Secteurs"):
            vals = [int((df[x].map(vkey) == vkey(c)).sum()) for c in cats]
            err = None
            ylab = tr("Effectif")
        else:
            need_numeric(ds, [y])
            parts = [num(df[df[x].map(vkey) == vkey(c)], y).dropna().values for c in cats]
            vals = [p.mean() if len(p) else np.nan for p in parts]
            err = [(p.mean() - mean_ci(p)[0]) if len(p) > 1 else 0 for p in parts]
            ylab = trf("Moyenne de {0}", ds.label(y))
        if kind == tr("Secteurs"):
            ax.pie(vals, labels=labels, autopct="%1.1f %%", colors=PALETTE * 3, startangle=90, counterclock=False)
            ax.axis("equal")
        elif kind == tr("Lignes"):
            ax.plot(range(len(vals)), vals, marker="o", color=PALETTE[0])
        elif kind == tr("Barres d'erreur"):
            if err is None:
                raise AnalysisError(tr("Le graphique à barres d'erreur requiert une variable Y (moyenne)."))
            ax.errorbar(range(len(vals)), vals, yerr=err, fmt="o", capsize=5, color=PALETTE[0])
            ylab += " (IC 95 %)"
        else:
            ax.bar(range(len(vals)), vals, color=PALETTE[0], yerr=err, capsize=4 if err else 0)
        if kind != tr("Secteurs"):
            ax.set_xticks(range(len(vals)), labels)
            ax.set_xlabel(ds.label(x))
            ax.set_ylabel(ylab)
        r.image(fig_png(fig), kind)
    else:
        raise AnalysisError(trf("Type de graphique inconnu : {0}", kind))
    _interp_chart(r, ds, df, kind, x, y, group)
    return r


CHART_READING = {
    tr("Histogramme"): tr("Regardez la forme : un sommet central et des côtés symétriques évoquent une distribution normale ; une longue traîne d'un côté signale une asymétrie ; plusieurs sommets, des sous-groupes."),
    tr("Boîte à moustaches"): tr("La ligne centrale est la médiane, la boîte contient la moitié centrale des valeurs (Q1 à Q3). Les points isolés au-delà des moustaches (1,5 × l'écart interquartile) sont des valeurs atypiques à examiner, pas à supprimer automatiquement."),
    tr("Nuage de points"): tr("Cherchez une tendance (montante, descendante, courbe), sa dispersion et les points isolés qui pourraient tirer la droite d'ajustement."),
    tr("Barres"): tr("Comparez les hauteurs ; vérifiez que l'axe vertical commence à 0, sinon les différences paraissent exagérées."),
    tr("Lignes"): tr("Les lignes conviennent à une variable ordonnée (temps, niveaux) : regardez le sens et la pente."),
    tr("Secteurs"): tr("Les secteurs ne sont lisibles qu'avec peu de catégories (≤ 5) ; au-delà, préférez des barres."),
    tr("Barres d'erreur"): tr("Chaque point est une moyenne avec son intervalle de confiance à 95 %. Des intervalles qui se chevauchent beaucoup suggèrent une différence non significative, mais seul un test le confirme."),
}


def _interp_chart(r, ds, df, kind, x, y, group):
    if kind == tr("Nuage de points") and x and y:
        sub = pd.DataFrame({"x": num(df, x), "y": num(df, y)}).dropna()
        if len(sub) > 2 and sub["x"].std() > 0 and sub["y"].std() > 0:
            rv, p = stats.pearsonr(sub["x"], sub["y"])
            sens = tr("montante") if rv > 0 else tr("descendante")
            r.interp(trf("Tendance {0} entre {1} et {2} : R² linéaire = {3} (*r* = {4}, relation {5}, {6}).", sens, q(ds.label(x)), q(ds.label(y)), fmt(rv * rv, 2), fr(rv), size_r(rv), ap(p)))
    elif kind == tr("Histogramme") and x:
        xs = num(df, x).dropna().values
        if len(xs) > 2:
            sk = skewness(xs)
            shape = (tr("à peu près symétrique") if not isnum(sk) or abs(sk) < 0.5 else
                     (tr("étirée vers la droite") if sk > 0 else tr("étirée vers la gauche")))
            r.interp(trf("Distribution de {0} {1} (asymétrie = {2}, N = {3}).", q(ds.label(x)), shape, fmt(sk, 2), len(xs)))
    elif kind == tr("Boîte à moustaches") and y:
        parts = ([(ds.value_label(group, v), num(df[df[group].map(vkey) == vkey(v)], y).dropna().values)
                  for v in sorted_values(df[group])] if group else [("", num(df, y).dropna().values)])
        for lab, xs in parts:
            if len(xs) < 4:
                continue
            q1, q3 = np.percentile(xs, [25, 75])
            iqr = q3 - q1
            out = int(((xs < q1 - 1.5 * iqr) | (xs > q3 + 1.5 * iqr)).sum())
            r.interp(trf("{0}{1} : médiane {2}, écart interquartile {3}, {4} valeur(s) atypique(s).", q(ds.label(y)), ' – ' + lab if lab else '', fmt(np.median(xs), 2), fmt(iqr, 2), out), "main" if not group else "detail")
    r.interp(CHART_READING.get(kind, ""), "learn")
    r.interp(tr("Un graphique décrit ; il ne teste rien. Confirmez une impression visuelle par l'analyse appropriée."),
             "learn")


# ====================================================================== rendu
CSS = theme.results_css(for_export=True)   # feuille claire (export) ; la visionneuse utilise theme.results_css()


def _is_num(s):
    t = s.replace(",", ".").replace(" ", "").replace("%", "").replace("*", "").replace("<", "").replace("ᵃ", "")
    try:
        float(t)
        return True
    except ValueError:
        return False


def render_items_html(entry, img_src, links=False):
    """entry : dict {title, items, created?}. img_src(index, b64) -> valeur de l'attribut src.

    links : ajoute sous le résultat les liens « Interpréter » / « Demander au tuteur » (visionneuse uniquement).
    """
    out = [f'<a name="out{entry.get("id", "")}"></a><h2>{html.escape(entry["title"])}</h2>']
    if entry.get("created"):
        out.append(trf("<div class=\"meta\">{0}{1}</div>", html.escape(entry["created"]), " – " + html.escape(entry["context"]) if entry.get("context") else ""))
    for i, it in enumerate(entry["items"]):
        if it["kind"] == "heading":
            out.append(f"<h3>{html.escape(it['text'])}</h3>")
        elif it["kind"] == "text":
            out.append(f"<p>{html.escape(it['text'])}</p>")
        elif it["kind"] == "table":
            out.append(trf("<p class=\"ttl\">{0}</p>", html.escape(it["title"])))
            out.append(tr("<table class=\"st\" cellspacing=\"0\" cellpadding=\"3\" border=\"1\">"))
            out.append(tr("<tr>") + "".join(f"<th>{html.escape(c)}</th>" for c in it["columns"]) + tr("</tr>"))
            for row in it["rows"]:
                cells = []
                for j, c in enumerate(row):
                    cls = ' class="num" align="right"' if j > 0 and _is_num(c) else ""
                    cells.append(trf("<td{0}>{1}</td>", cls, html.escape(c)))
                out.append(tr("<tr>") + "".join(cells) + tr("</tr>"))
            out.append(tr("</table>"))
            for n in it.get("notes", []):
                out.append(trf("<div class=\"note\">{0}</div>", html.escape(n)))
        elif it["kind"] == "image":
            out.append(trf("<p><img src=\"{0}\" width=\"560\"></p>", img_src(i, it["png"])))
            if it.get("caption"):
                out.append(trf("<div class=\"note\">{0}</div>", html.escape(it["caption"])))
    if links and entry.get("id") is not None:
        out.append(trf("<p class=\"links\"><a href=\"interp:{0}\">🔎 Interpréter ce résultat</a> &nbsp;·&nbsp; <a href=\"tutor:{1}\">🎓 Demander au tuteur</a></p>", entry["id"], entry["id"]))
    return "\n".join(out)


INTERP_ROLES = [("main", tr("Ce que montre le résultat")), ("detail", tr("Détails")), ("warn", tr("⚠ Points de vigilance")),
                ("apa", tr("✍ Rapporter (style APA)")), ("learn", tr("💡 Pour comprendre"))]


def has_interpretation(entry):
    return any(it["kind"] == "interp" for it in entry.get("items", []))


def _plain(text):
    return text.replace("*", "")


def _sections(entry):
    """[(titre de section, {rôle: [phrases]})] : une section par groupe de scission (titre 2) et par variable (titre 3)."""
    sections, split_t, var_t, roles = [], "", "", {}
    title = ""
    for it in entry.get("items", []):
        if it["kind"] == "heading":
            if any(roles.values()):
                sections.append((title, roles))
                roles = {}
            if it.get("level", 3) <= 2:
                split_t, var_t = it["text"], ""
            else:
                var_t = it["text"]
            title = " – ".join(t for t in (split_t, var_t) if t)
        elif it["kind"] == "interp" and it["text"]:
            bucket = roles.setdefault(it.get("role", "main"), [])
            if it["text"] not in bucket:
                bucket.append(it["text"])
    if any(roles.values()):
        sections.append((title, roles))
    return sections


def interpretation_html(entry, level="Intermédiaire"):
    """Interprétation en HTML (dialogue « Interpréter ce résultat »). Au niveau Avancé, la pédagogie est masquée."""
    def fmt_line(t):
        return re.sub(r"\*(.+?)\*", r"<i>\1</i>", html.escape(t))
    out = [f"<h2>🔎 {html.escape(entry['title'])}</h2>"]
    if entry.get("context"):
        out.append(trf("<p style='color:{0}'>{1}</p>", theme.color('faint'), html.escape(entry['context'])))
    sections = _sections(entry)
    if not sections:
        out.append(tr("<p>Ce résultat a été produit avant l'ajout de l'interprétation automatique : relancez l'analyse pour l'obtenir.</p>"))
        return "".join(out)
    learn_seen = set()
    for title, roles in sections:
        if title:
            out.append(f"<h3>{html.escape(title)}</h3>")
        for role, label in INTERP_ROLES:
            lines = roles.get(role, [])
            if role == "learn":
                if level == "Avancé":
                    continue
                lines = [t for t in lines if t not in learn_seen]
                learn_seen.update(lines)
            if not lines:
                continue
            color = theme.interp_color(role)
            out.append(trf("<p style='margin-bottom:2px'><b style='color:{0}'>{1}</b></p><ul style='margin-top:0'>", color, label))
            for t in lines:
                style = " style='font-family:Georgia, serif'" if role == "apa" else ""
                out.append(trf("<li{0}>{1}</li>", style, fmt_line(t)))
            out.append(tr("</ul>"))
    out.append(trf("<p style='color:{0}; font-size:8.5pt'>Interprétation produite par des règles à partir des valeurs calculées (seuils de Cohen et usages APA). Elle ne remplace pas votre jugement : vérifiez le plan d'étude, les conditions d'application et le sens théorique des résultats.</p>", theme.color("faint")))
    return "".join(out)


def interpretation_apa(entry):
    return "\n".join(_plain(t) for _, roles in _sections(entry) for t in roles.get("apa", []))


def interpretation_text(entry):
    lines = []
    for title, roles in _sections(entry):
        if title:
            lines.append(f"[{title}]")
        for role, label in INTERP_ROLES:
            if role != "learn":
                lines += [trf("{0} : {1}", label, _plain(t)) for t in roles.get(role, [])]
    return "\n".join(lines)


def entry_to_text(entry, limit=6000):
    """Résultat en texte brut (tableaux tabulés) pour le contexte du tuteur."""
    lines = [trf("RÉSULTAT : {0}", entry['title']) + (f" ({entry['context']})" if entry.get("context") else "")]
    interp = interpretation_text(entry)
    if interp:
        lines.append(tr("LECTURE AUTOMATIQUE (valeurs exactes calculées par OgmaLab) :"))
        lines.append(interp[: limit // 2])
    for it in entry["items"]:
        if it["kind"] in ("heading", "text"):
            lines.append(it["text"])
        elif it["kind"] == "table":
            lines.append(trf("[Tableau] {0}", it['title']))
            lines.append(" | ".join(it["columns"]))
            lines += [" | ".join(r) for r in it["rows"]]
            lines += it.get("notes", [])
        elif it["kind"] == "image":
            lines.append(trf("[Graphique] {0}", it.get('caption', '')))
    return "\n".join(lines)[:limit]


def export_html(entries, path):
    body = "\n<hr>\n".join(render_items_html(e, lambda i, b64: f"data:image/png;base64,{b64}") for e in entries)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"<!DOCTYPE html><html lang='{i18n.lang()}'><head><meta charset='utf-8'><title>{tr('Résultats OgmaLab')}</title>"
                 f"<style>{theme.results_css(for_export=True)}</style></head><body><h1>Résultats OgmaLab</h1>{body}</body></html>")


def export_docx(entries, path):
    from docx import Document
    from docx.shared import Pt, Cm
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)
    doc.add_heading(tr("Résultats OgmaLab"), 0)
    for e in entries:
        doc.add_heading(e["title"], 1)
        if e.get("created"):
            doc.add_paragraph(e["created"] + (" – " + e["context"] if e.get("context") else ""))
        for it in e["items"]:
            if it["kind"] == "heading":
                doc.add_heading(it["text"], 2)
            elif it["kind"] == "text":
                doc.add_paragraph(it["text"])
            elif it["kind"] == "table":
                p = doc.add_paragraph()
                p.add_run(it["title"]).bold = True
                t = doc.add_table(rows=1, cols=len(it["columns"]))
                t.style = tr("Table Grid")
                for j, c in enumerate(it["columns"]):
                    t.rows[0].cells[j].text = c
                    for run in t.rows[0].cells[j].paragraphs[0].runs:
                        run.bold = True
                for row in it["rows"]:
                    cells = t.add_row().cells
                    for j, c in enumerate(row[:len(it["columns"])]):
                        cells[j].text = c
                for n in it.get("notes", []):
                    q = doc.add_paragraph(n)
                    q.runs[0].italic = True
            elif it["kind"] == "image":
                doc.add_picture(io.BytesIO(base64.b64decode(it["png"])), width=Cm(15))
                if it.get("caption"):
                    doc.add_paragraph(it["caption"]).runs[0].italic = True
    doc.save(path)
