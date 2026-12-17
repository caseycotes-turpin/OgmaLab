"""OgmaLab – modèle de données quantitatives (équivalent « Affichage des données / des variables » de SPSS).

Aucune requête SQL ici : la persistance passe par DatabaseManager (sérialisation JSON fournie par Dataset).
Contient aussi les transformations (calculer, recoder, rangs, filtre, tri) et l'import / export de fichiers.
"""
from i18n import tr, trf  # noqa: E402,F401
import json
import math
import os
import re

import numpy as np
import pandas as pd

MEASURES = {"scale": tr("Échelle"), "ordinal": tr("Ordinale"), "nominal": tr("Nominale")}
TYPES = {"numeric": tr("Numérique"), "string": tr("Chaîne")}
NAME_RE = re.compile(r"^[A-Za-zÀ-ÿ_][A-Za-zÀ-ÿ0-9_.]*$")


# ====================================================================== utilitaires
def vkey(value):
    """Clé texte normalisée d'une valeur (pour les étiquettes de valeurs)."""
    if value is None:
        return ""
    if isinstance(value, (float, np.floating)):
        if math.isnan(value):
            return ""
        if float(value).is_integer():
            return str(int(value))
        return repr(float(value))
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    return str(value)


def parse_number(text):
    """Convertit un texte en nombre (virgule décimale acceptée) ; lève ValueError sinon."""
    t = str(text).strip().replace(" ", "").replace(" ", "")
    if t.count(",") == 1 and "." not in t:
        t = t.replace(",", ".")
    return float(t)


def default_var(name, vtype="numeric"):
    return {"name": name, "type": vtype, "decimals": 2 if vtype == "numeric" else 0, "label": "",
            "values": {}, "missing": {"discrete": [], "range": None},
            "measure": "scale" if vtype == "numeric" else "nominal", "width": 8}


def values_to_text(values: dict) -> str:
    return "; ".join(f"{k}={v}" for k, v in values.items())


def text_to_values(text: str) -> dict:
    out = {}
    for part in re.split(r"[;\n]", text or ""):
        if "=" in part:
            k, v = part.split("=", 1)
            k = k.strip()
            try:
                k = vkey(parse_number(k))
            except ValueError:
                k = str(k)       # étiquette d'une valeur texte (ex. « M=Masculin ») : la clé reste la chaîne
            if k:
                out[k] = v.strip()
    return out


def missing_to_text(missing: dict) -> str:
    parts = [vkey(v) for v in missing.get("discrete", [])]
    rng = missing.get("range")
    if rng:
        parts.append(trf("{0} THRU {1}", vkey(rng[0]), vkey(rng[1])))
    return "; ".join(parts)


def text_to_missing(text: str, vtype: str) -> dict:
    discrete, rng = [], None
    for part in re.split(r"[;\n]", text or ""):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(.+?)\s+(?:THRU|À|A)\s+(.+)$", part, re.I)
        if m and vtype == "numeric":
            lo = -math.inf if m.group(1).strip().upper() in ("LO", "LOWEST", "MIN") else parse_number(m.group(1))
            hi = math.inf if m.group(2).strip().upper() in ("HI", "HIGHEST", "MAX") else parse_number(m.group(2))
            rng = [lo, hi]
        elif vtype == "numeric":
            discrete.append(parse_number(part))
        else:
            discrete.append(part)
    return {"discrete": discrete, "range": rng}


def _json_safe(v):
    if v is None:
        return None
    if isinstance(v, (float, np.floating)):
        f = float(v)
        if math.isnan(f):
            return None
        if math.isinf(f):
            return "inf" if f > 0 else "-inf"
        return f
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (pd.Timestamp,)):
        return v.isoformat()
    return v


# ====================================================================== jeu de données
class Dataset:
    """Un tableau de données + les métadonnées de variables + les réglages (filtre, fichier scindé)."""

    def __init__(self, df=None, variables=None, settings=None, name=tr("Jeu de données"), ds_id=None):
        self.id = ds_id
        self.name = name
        self.df = df if df is not None else pd.DataFrame()
        self.variables = variables if variables is not None else []
        self.settings = settings or {"filter": None, "split": []}
        self._sync_columns()

    # ---------------------------------------------------------------- cohérence
    def _sync_columns(self):
        names = [v["name"] for v in self.variables]
        for c in self.df.columns:
            if c not in names:
                vtype = "numeric" if pd.api.types.is_numeric_dtype(self.df[c]) else "string"
                self.variables.append(default_var(c, vtype))
        self.variables = [v for v in self.variables if v["name"] in self.df.columns]
        self.df = self.df[[v["name"] for v in self.variables]]
        for v in self.variables:
            self._coerce(v)

    def _coerce(self, var):
        col = var["name"]
        if var["type"] == "numeric":
            self.df[col] = pd.to_numeric(self.df[col], errors="coerce").astype(float)
        else:
            s = self.df[col].astype(object)
            self.df[col] = s.where(s.notna(), "").map(lambda x: x if isinstance(x, str) else vkey(x)).astype(object)

    # ---------------------------------------------------------------- accès
    def var(self, name):
        for v in self.variables:
            if v["name"] == name:
                return v
        raise KeyError(name)

    def names(self):
        return [v["name"] for v in self.variables]

    def label(self, name):
        v = self.var(name)
        return v["label"] or v["name"]

    def value_label(self, name, value):
        v = self.var(name)
        k = vkey(value)
        return v["values"].get(k, k)

    @property
    def n_rows(self):
        return len(self.df)

    # ---------------------------------------------------------------- sérialisation
    def to_json(self):
        data = [[_json_safe(x) for x in row] for row in self.df.astype(object).values.tolist()]
        payload = {"columns": list(self.df.columns), "data": data}
        variables = []
        for v in self.variables:
            vv = dict(v)
            miss = dict(v["missing"])
            if miss.get("range"):
                miss["range"] = [_json_safe(x) for x in miss["range"]]
            miss["discrete"] = [_json_safe(x) for x in miss.get("discrete", [])]
            vv["missing"] = miss
            variables.append(vv)
        return json.dumps(payload), json.dumps(variables), json.dumps(self.settings)

    @classmethod
    def from_json(cls, data_json, variables_json, settings_json, name, ds_id):
        payload = json.loads(data_json or '{"columns": [], "data": []}')
        df = pd.DataFrame(payload["data"], columns=payload["columns"])
        variables = json.loads(variables_json or "[]")
        for v in variables:
            rng = v.get("missing", {}).get("range")
            if rng:
                v["missing"]["range"] = [float(x) if not isinstance(x, str) else (math.inf if x == "inf" else -math.inf)
                                         for x in rng]
            v.setdefault("width", 8)
        settings = json.loads(settings_json or "{}")
        settings.setdefault("filter", None)
        settings.setdefault("split", [])
        return cls(df, variables, settings, name, ds_id)

    # ---------------------------------------------------------------- édition
    def unique_name(self, base):
        base = re.sub(r"[^A-Za-zÀ-ÿ0-9_.]", "_", base) or "VAR"
        if not NAME_RE.match(base):
            base = "V_" + base
        name, n = base, 1
        existing = set(self.names())
        while name in existing:
            n += 1
            name = f"{base}_{n}"
        return name

    def add_variable(self, name=None, vtype="numeric", position=None, values=None, meta=None):
        name = name or self.unique_name("VAR00001" if not self.variables else f"VAR{len(self.variables) + 1:05d}")
        var = meta if meta is not None else default_var(name, vtype)
        var["name"] = name
        if values is None:
            values = [np.nan if vtype == "numeric" else ""] * len(self.df)
        pos = len(self.variables) if position is None else position
        self.df.insert(pos, name, list(values) if not isinstance(values, pd.Series) else values.reindex(self.df.index))
        self.variables.insert(pos, var)
        self._coerce(var)
        return var

    def set_column(self, name, series, meta=None):
        """Crée ou remplace une variable à partir d'une série alignée sur l'index."""
        series = series.reindex(self.df.index)
        if name in self.df.columns:
            if meta:
                self.variables[self.names().index(name)] = meta | {"name": name}
            self.df[name] = series
            self._coerce(self.var(name))
        else:
            vtype = (meta or {}).get("type") or ("numeric" if pd.api.types.is_numeric_dtype(series) else "string")
            m = meta or default_var(name, vtype)
            m = dict(m)
            m["name"] = name
            self.add_variable(name, vtype, values=series, meta=m)

    def delete_variables(self, names):
        self.df = self.df.drop(columns=list(names))
        self.variables = [v for v in self.variables if v["name"] not in names]
        if self.settings.get("filter") in names:
            self.settings["filter"] = None
        self.settings["split"] = [s for s in self.settings.get("split", []) if s not in names]

    def rename_variable(self, old, new):
        if new == old:
            return
        if not NAME_RE.match(new):
            raise ValueError(tr("Nom invalide : commencez par une lettre, sans espace ni caractère spécial."))
        if new in self.names():
            raise ValueError(trf("La variable « {0} » existe déjà.", new))
        self.df = self.df.rename(columns={old: new})
        self.var(old)["name"] = new
        if self.settings.get("filter") == old:
            self.settings["filter"] = new
        self.settings["split"] = [new if s == old else s for s in self.settings.get("split", [])]

    def change_type(self, name, vtype):
        var = self.var(name)
        if var["type"] == vtype:
            return 0
        before = self.df[name].replace("", np.nan).notna().sum()
        var["type"] = vtype
        if vtype == "string":
            var["measure"] = "nominal"
            self.df[name] = self.df[name].map(lambda x: vkey(x) if not (isinstance(x, float) and math.isnan(x)) else "")
        else:
            self.df[name] = self.df[name].map(lambda x: _try_number(x))
        self._coerce(var)
        after = self.df[name].replace("", np.nan).notna().sum()
        return int(before - after)

    def insert_rows(self, position, count=1):
        blank = {v["name"]: (np.nan if v["type"] == "numeric" else "") for v in self.variables}
        top = self.df.iloc[:position]
        bottom = self.df.iloc[position:]
        new = pd.DataFrame([blank] * count, columns=self.df.columns)
        self.df = pd.concat([top, new, bottom], ignore_index=True)
        for v in self.variables:
            self._coerce(v)

    def delete_rows(self, rows):
        self.df = self.df.drop(index=self.df.index[list(rows)]).reset_index(drop=True)

    def set_value(self, row, name, text):
        """Écrit une cellule depuis la saisie utilisateur. Lève ValueError si non numérique."""
        var = self.var(name)
        if var["type"] == "numeric":
            t = str(text).strip()
            if t in ("", "."):
                val = np.nan
            else:
                try:
                    val = parse_number(t)
                except ValueError:
                    # saisie d'une étiquette de valeur
                    rev = {lab.casefold(): k for k, lab in var["values"].items()}
                    if t.casefold() in rev:
                        val = float(rev[t.casefold()])
                    else:
                        raise ValueError(trf("« {0} » n'est pas un nombre (variable numérique « {1} »).", text, name))
        else:
            val = str(text)
        if row >= len(self.df):
            self.insert_rows(len(self.df), row - len(self.df) + 1)
        self.df.iat[row, self.df.columns.get_loc(name)] = val

    def sort(self, keys, ascending):
        self.df = self.df.sort_values(by=keys, ascending=ascending, kind="mergesort").reset_index(drop=True)

    # ---------------------------------------------------------------- analyse
    def is_missing_mask(self, name):
        var = self.var(name)
        s = self.df[name]
        if var["type"] == "numeric":
            mask = s.isna()
            disc = var["missing"].get("discrete", [])
            if disc:
                mask |= s.isin(disc)
            rng = var["missing"].get("range")
            if rng:
                mask |= (s >= rng[0]) & (s <= rng[1])
            return mask
        mask = s.isna() | (s.astype(str).str.strip() == "")
        disc = var["missing"].get("discrete", [])
        if disc:
            mask |= s.isin([str(d) for d in disc])
        return mask

    def filter_mask(self):
        f = self.settings.get("filter")
        if f and f in self.df.columns:
            return self.df[f].fillna(0) != 0
        return pd.Series(True, index=self.df.index)

    def clean_frame(self, apply_filter=True):
        """Copie où les valeurs manquantes utilisateur deviennent NaN et (option) le filtre est appliqué."""
        out = self.df.copy()
        for v in self.variables:
            mask = self.is_missing_mask(v["name"])
            if v["type"] == "numeric":
                out[v["name"]] = out[v["name"]].where(~mask, np.nan)
            else:
                out[v["name"]] = out[v["name"]].where(~mask, np.nan)
        if apply_filter:
            out = out[self.filter_mask()]
        return out


def _try_number(x):
    try:
        return parse_number(x)
    except (ValueError, TypeError):
        return np.nan


# ====================================================================== transformations
SPSS_FUNCS_HELP = (tr("Fonctions : MEAN(a,b,…), SUM(…), SD(…), MIN(…), MAX(…), NVALID(…), LN(x), LG10(x), EXP(x), SQRT(x), ABS(x), RND(x), TRUNC(x), IF(condition, si_vrai, si_faux), MISSING(x). Opérateurs : + - * / ** ; comparaisons == != < > <= >= ; & (et), | (ou), ~ (non). Pour un nom de variable non standard : col(\"nom\")."))


def _rowwise(func):
    def inner(*args):
        frame = pd.concat([pd.Series(a) if not np.isscalar(a) else pd.Series([a]) for a in args], axis=1)
        return func(frame)
    return inner


def _num(x):
    return pd.to_numeric(x, errors="coerce") if isinstance(x, pd.Series) else x


def evaluate_expression(ds: Dataset, expression: str):
    """Évalue une expression de type « Calculer la variable » ; retourne une Series alignée."""
    frame = ds.clean_frame(apply_filter=False)
    ns = {c: frame[c] for c in frame.columns if NAME_RE.match(c) and "." not in c}
    ns.update({
        "col": lambda n: frame[n],
        "MEAN": _rowwise(lambda f: f.apply(pd.to_numeric, errors="coerce").mean(axis=1)),
        "SUM": _rowwise(lambda f: f.apply(pd.to_numeric, errors="coerce").sum(axis=1, min_count=1)),
        "SD": _rowwise(lambda f: f.apply(pd.to_numeric, errors="coerce").std(axis=1)),
        "MIN": _rowwise(lambda f: f.apply(pd.to_numeric, errors="coerce").min(axis=1)),
        "MAX": _rowwise(lambda f: f.apply(pd.to_numeric, errors="coerce").max(axis=1)),
        "NVALID": _rowwise(lambda f: f.notna().sum(axis=1).astype(float)),
        "LN": lambda x: np.log(_num(x)), "LG10": lambda x: np.log10(_num(x)), "EXP": lambda x: np.exp(_num(x)),
        "SQRT": lambda x: np.sqrt(_num(x)), "ABS": lambda x: np.abs(_num(x)),
        "RND": lambda x, d=0: np.round(_num(x), int(d)), "TRUNC": lambda x: np.trunc(_num(x)),
        "IF": lambda c, a, b: pd.Series(
            np.where(pd.Series(c, index=frame.index).fillna(False).astype(bool), a, b), index=frame.index),
        "MISSING": lambda x: x.isna() if isinstance(x, pd.Series) else pd.isna(x),
        "np": np,
    })
    expr = re.sub(r"\bAND\b", "&", expression, flags=re.I)
    expr = re.sub(r"\bOR\b", "|", expr, flags=re.I)
    expr = re.sub(r"\bNOT\b", "~", expr, flags=re.I)
    expr = re.sub(r"(?<![<>!=])=(?!=)", "==", expr)
    try:
        result = eval(compile(expr, "<expression>", "eval"), {"__builtins__": {}}, ns)  # noqa: S307
    except Exception as e:
        raise ValueError(trf("Expression invalide : {0}", e)) from e
    if np.isscalar(result):
        result = pd.Series(result, index=frame.index)
    result = pd.Series(result, index=frame.index)
    if result.dtype == bool:
        result = result.astype(float)
    return result


def parse_recode_rules(text: str):
    """Règles « ancienne = nouvelle », une par ligne. Ex : 1 THRU 3 = 1 ; LOWEST THRU 0 = 0 ; MISSING = 9 ; ELSE = COPY."""
    rules = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(trf("Règle sans « = » : {0}", line))
        old, new = [p.strip() for p in line.rsplit("=", 1)]
        up = old.upper()
        if up == "ELSE":
            spec = ("else",)
        elif up in ("MISSING", "SYSMIS"):
            spec = ("missing",)
        else:
            m = re.match(r"^(.+?)\s+THRU\s+(.+)$", old, re.I)
            if m:
                lo, hi = m.group(1).strip(), m.group(2).strip()
                lo = -math.inf if lo.upper() in ("LO", "LOWEST") else parse_number(lo)
                hi = math.inf if hi.upper() in ("HI", "HIGHEST") else parse_number(hi)
                spec = ("range", lo, hi)
            else:
                try:
                    spec = ("value", parse_number(old))
                except ValueError:
                    spec = ("value", old.strip('"\''))
        nu = new.upper()
        if nu == "COPY":
            target = ("copy",)
        elif nu == "SYSMIS":
            target = ("sysmis",)
        else:
            try:
                target = ("value", parse_number(new))
            except ValueError:
                target = ("value", new.strip('"\''))
        rules.append((spec, target))
    if not rules:
        raise ValueError(tr("Aucune règle de recodage."))
    return rules


def recode(ds: Dataset, source: str, rules, numeric_output=True):
    s = ds.clean_frame(apply_filter=False)[source]
    out = pd.Series(np.nan if numeric_output else "", index=s.index, dtype=object)
    done = pd.Series(False, index=s.index)
    for spec, target in rules:
        if spec[0] == "else":
            mask = ~done
        elif spec[0] == "missing":
            mask = s.isna() & ~done
        elif spec[0] == "range":
            num = pd.to_numeric(s, errors="coerce")
            mask = (num >= spec[1]) & (num <= spec[2]) & ~done
        else:
            if isinstance(spec[1], float):
                mask = (pd.to_numeric(s, errors="coerce") == spec[1]) & ~done
            else:
                mask = (s.astype(str) == spec[1]) & ~done
        if target[0] == "copy":
            out[mask] = s[mask]
        elif target[0] == "sysmis":
            out[mask] = np.nan
        else:
            out[mask] = target[1]
        done |= mask
    if numeric_output:
        return pd.to_numeric(out, errors="coerce")
    return out.map(lambda x: "" if (isinstance(x, float) and math.isnan(x)) else (vkey(x) if not isinstance(x, str) else x))


def automatic_recode(ds: Dataset, source: str):
    """Chaîne → codes 1..k (ordre alphabétique) avec étiquettes de valeurs."""
    s = ds.clean_frame(apply_filter=False)[source]
    cats = sorted({vkey(x) for x in s.dropna() if vkey(x) != ""}, key=str.casefold)
    mapping = {c: i + 1 for i, c in enumerate(cats)}
    codes = s.map(lambda x: mapping.get(vkey(x), np.nan) if not pd.isna(x) else np.nan).astype(float)
    labels = {str(i): ds.value_label(source, c) if ds.var(source)["type"] == "numeric" else c
              for c, i in mapping.items()}
    return codes, labels


def rank_cases(ds: Dataset, source: str, method="average", ascending=True):
    s = pd.to_numeric(ds.clean_frame(apply_filter=False)[source], errors="coerce")
    return s.rank(method=method, ascending=ascending)


def zscores(ds: Dataset, source: str):
    s = pd.to_numeric(ds.clean_frame()[source], errors="coerce")
    z = (s - s.mean()) / s.std(ddof=1)
    return z.reindex(ds.df.index)


def wide_to_long(ds: Dataset, repeated, new_name="score", index_name="temps", id_var=None, keep=()):
    """Restructure « large → long » : une ligne par mesure répétée (pour les modèles mixtes).

    repeated : variables mesurées à plusieurs reprises, dans l'ordre ; id_var : identifiant des sujets (créé s'il est
    absent) ; keep : variables constantes pour un sujet (sexe, groupe…) recopiées sur chaque ligne.
    """
    repeated, keep = list(repeated), [k for k in keep if k not in repeated and k != id_var]
    if len(repeated) < 2:
        raise ValueError(tr("Sélectionnez au moins deux variables mesurées à plusieurs reprises."))
    for name in (new_name, index_name):
        if not NAME_RE.match(name):
            raise ValueError(trf("« {0} » n'est pas un nom de variable valide.", name))
    if new_name == index_name:
        raise ValueError(tr("La variable des valeurs et la variable d'index doivent avoir des noms différents."))
    src = ds.df
    ids = src[id_var] if id_var else pd.Series(np.arange(1, len(src) + 1, dtype=float), index=src.index)
    id_name = id_var or "id_sujet"
    rows = []
    for i in src.index:
        for j, v in enumerate(repeated):
            rec = {id_name: ids[i], index_name: float(j + 1), new_name: src.at[i, v]}
            for k in keep:
                rec[k] = src.at[i, k]
            rows.append(rec)
    out = pd.DataFrame(rows, columns=[id_name, index_name, new_name] + keep)
    variables = []
    if id_var:
        variables.append(dict(ds.var(id_var)))
    else:
        variables.append(default_var(id_name) | {"label": tr("Identifiant du sujet"), "decimals": 0, "measure": "nominal"})
    variables.append(default_var(index_name) | {
        "label": trf("Mesure ({0})", ', '.join(repeated)), "decimals": 0, "measure": "ordinal",
        "values": {str(j + 1): (ds.var(v)["label"] or v) for j, v in enumerate(repeated)}})
    first = ds.var(repeated[0])
    variables.append(default_var(new_name, first["type"]) | {
        "label": new_name, "decimals": first.get("decimals", 2), "measure": first["measure"],
        "values": dict(first["values"]), "missing": dict(first["missing"])})
    for k in keep:
        variables.append(dict(ds.var(k)))
    return Dataset(out, variables, name=trf("{0} (format long)", ds.name))


# ====================================================================== import / export
def import_file(path: str) -> Dataset:
    ext = os.path.splitext(path)[1].lower()
    name = os.path.splitext(os.path.basename(path))[0]
    if ext == ".sav" or ext == ".zsav" or ext == ".por":
        import pyreadstat
        reader = pyreadstat.read_por if ext == ".por" else pyreadstat.read_sav
        df, meta = reader(path, user_missing=True)
        variables = []
        for col in df.columns:
            is_num = pd.api.types.is_numeric_dtype(df[col])
            v = default_var(col, "numeric" if is_num else "string")
            v["label"] = (meta.column_names_to_labels or {}).get(col) or ""
            v["values"] = {vkey(k): str(lab) for k, lab in (meta.variable_value_labels or {}).get(col, {}).items()}
            ms = (meta.variable_measure or {}).get(col)
            if ms in MEASURES:
                v["measure"] = ms
            fmt = (meta.original_variable_types or {}).get(col, "")
            m = re.search(r"\.(\d+)$", fmt)
            if m and is_num:
                v["decimals"] = int(m.group(1))
            miss = {"discrete": [], "range": None}
            for r in (meta.missing_ranges or {}).get(col, []):
                if r["lo"] == r["hi"]:
                    miss["discrete"].append(r["lo"])
                else:
                    miss["range"] = [r["lo"], r["hi"]]
            v["missing"] = miss
            variables.append(v)
        return Dataset(df, variables, None, name)
    if ext in (".xlsx", ".xlsm", ".xls"):
        df = pd.read_excel(path)
    elif ext in (".csv", ".txt", ".tsv", ".dat"):
        with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
            head = fh.read(4096)
        sep = "\t" if head.count("\t") > head.count(";") and head.count("\t") > head.count(",") else (
            ";" if head.count(";") > head.count(",") else ",")
        decimal = "," if sep == ";" else "."
        df = pd.read_csv(path, sep=sep, decimal=decimal, encoding="utf-8-sig")
    else:
        raise ValueError(trf("Format non pris en charge : {0}", ext))
    df.columns = [str(c) for c in df.columns]
    ds = Dataset(pd.DataFrame(index=range(len(df))), [], None, name)
    for c in df.columns:
        new = ds.unique_name(c.strip())
        s = df[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            s = s.dt.strftime("%Y-%m-%d")
        vtype = "numeric" if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s) else "string"
        if pd.api.types.is_bool_dtype(s):
            s, vtype = s.astype(float), "numeric"
        var = default_var(new, vtype)
        if new != c:
            var["label"] = c
        if vtype == "numeric":
            nonnull = s.dropna()
            if len(nonnull) and (nonnull == nonnull.round()).all():
                var["decimals"] = 0
                if nonnull.nunique() <= 7:
                    var["measure"] = "nominal" if nonnull.nunique() <= 2 else "ordinal"
        ds.add_variable(new, vtype, values=s.reset_index(drop=True), meta=var)
    return ds


def export_file(ds: Dataset, path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".sav":
        import pyreadstat
        df = ds.df.copy()
        labels = [v["label"] or None for v in ds.variables]
        value_labels, measures, missing = {}, {}, {}
        for v in ds.variables:
            if v["values"]:
                conv = {}
                for k, lab in v["values"].items():
                    if v["type"] == "numeric":
                        try:
                            conv[parse_number(k)] = lab
                        except ValueError:
                            continue
                    else:
                        conv[k] = lab
                value_labels[v["name"]] = conv
            measures[v["name"]] = v["measure"]
            if v["type"] == "numeric":
                ranges = [{"lo": d, "hi": d} for d in v["missing"].get("discrete", [])[:3]]
                rng = v["missing"].get("range")
                if rng and all(math.isfinite(x) for x in rng):
                    ranges = ranges[:1] + [{"lo": rng[0], "hi": rng[1]}]
                if ranges:
                    missing[v["name"]] = ranges
        pyreadstat.write_sav(df, path, column_labels=labels, variable_value_labels=value_labels,
                             variable_measure=measures, missing_ranges=missing)
    elif ext == ".xlsx":
        ds.df.to_excel(path, index=False)
    else:
        sep = ";" if ext == ".csv" else "\t"
        ds.df.to_csv(path, index=False, sep=sep, decimal="," if sep == ";" else ".", encoding="utf-8-sig")
