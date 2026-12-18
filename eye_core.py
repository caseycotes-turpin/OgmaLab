# -*- coding: utf-8 -*-
"""Moteur d'oculométrie d'OgmaLab (phase 4).

Aucun widget Qt ici. Lecture des fichiers (Tobii, EyeLink .asc, Pupil Labs, CSV générique) vers un format
commun, détection des fixations et saccades (I-VT ou I-DT), mesures par zone d'intérêt (AOI), cartes de
chaleur, parcours oculaires et pupillométrie. Les analyses renvoient des `quant_stats.Result` (avec phrases
d'interprétation) et, au besoin, un tableau `Result.dataset` à envoyer dans l'affichage des données.

Format commun : `Recording(samples, messages, meta)` où `samples` est un DataFrame
[time (ms), x, y (pixels écran, origine en haut à gauche), pupil, trial (texte), condition (texte)].
"""
from i18n import tr, trf  # noqa: E402,F401
import math
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import ndimage, stats  # noqa: E402

from quant_stats import PALETTE, AnalysisError, Result, ap, fig_png, fint, fmt, fp, q, sig  # noqa: E402

FORMATS = [tr("Détection automatique"), tr("Tobii (export TSV/CSV)"), tr("EyeLink (.asc)"), tr("Pupil Labs (CSV)"), tr("CSV générique")]
FILE_FILTER = tr("Données oculométriques (*.asc *.tsv *.csv *.txt)")
DEFAULT_GEOMETRY = {"screen_w": 1920, "screen_h": 1080, "screen_cm": 53.0, "distance_cm": 60.0}


class Recording:
    def __init__(self, samples, messages=None, meta=None):
        self.samples = samples
        self.messages = messages if messages is not None else pd.DataFrame(columns=["time", "text"])
        self.meta = meta or {}

    @property
    def rate(self):
        t = self.samples["time"].to_numpy()
        if len(t) < 3:
            return float("nan")
        return 1000.0 / float(np.median(np.diff(t)))

    def trials(self):
        if "trial" not in self.samples or self.samples["trial"].isna().all():
            return [tr("(enregistrement entier)")]
        return [t for t in pd.unique(self.samples["trial"].dropna())]

    def trial_samples(self, trial):
        if trial == tr("(enregistrement entier)") or "trial" not in self.samples:
            return self.samples
        return self.samples[self.samples["trial"] == trial]

    def condition_of(self, trial):
        if "condition" not in self.samples:
            return ""
        sub = self.trial_samples(trial)["condition"].dropna()
        return str(sub.iloc[0]) if len(sub) else ""


# ====================================================================== lecture
def _find_col(cols, *patterns, exclude=()):
    low = {c: c.lower() for c in cols}
    for pat in patterns:
        for c, lc in low.items():
            if re.search(pat, lc) and not any(re.search(e, lc) for e in exclude):
                return c
    return None


def sniff_format(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".asc":
        return tr("EyeLink (.asc)")
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        head = fh.read(4000).lower()
    if "** sr research" in head or head.startswith("** convert"):
        return tr("EyeLink (.asc)")
    if "recording timestamp" in head or "gaze point x" in head or "presented stimulus" in head:
        return tr("Tobii (export TSV/CSV)")
    if "norm_pos_x" in head or "gaze x [px]" in head or "gaze_timestamp" in head:
        return tr("Pupil Labs (CSV)")
    return tr("CSV générique")


def load(path, fmt_name=tr("Détection automatique"), geometry=None):
    if not os.path.exists(path):
        raise AnalysisError(trf("Fichier introuvable : {0}. A-t-il été déplacé ou renommé ?", path))
    if fmt_name in (tr("Détection automatique"), "Détection automatique", "Automatic detection"):
        fmt_name = sniff_format(path)
    geometry = {**DEFAULT_GEOMETRY, **(geometry or {})}
    try:
        if fmt_name.startswith("EyeLink"):
            rec = _read_eyelink(path, geometry)
        elif fmt_name.startswith("Tobii"):
            rec = _read_tobii(path, geometry)
        elif fmt_name.startswith("Pupil"):
            rec = _read_pupil_labs(path, geometry)
        else:
            rec = _read_generic(path)
    except AnalysisError:
        raise
    except Exception as e:
        raise AnalysisError(trf("Lecture impossible ({0}) : {1}", fmt_name, e)) from e
    s = rec.samples
    if s.empty:
        raise AnalysisError(tr("Aucun échantillon de regard n'a été trouvé dans ce fichier."))
    s = s.sort_values("time").reset_index(drop=True)
    for c in ("x", "y", "pupil"):
        if c not in s:
            s[c] = np.nan
        s[c] = pd.to_numeric(s[c], errors="coerce")
    for c in ("trial", "condition"):
        if c in s:
            s[c] = s[c].where(s[c].notna(), None).map(lambda v: None if v is None or str(v).strip() in ("", "nan")
                                                       else str(v).strip())
    rec.samples = s
    rec.meta.setdefault("format", fmt_name)
    return rec


def _read_table(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        first = fh.readline()
    sep = "\t" if first.count("\t") > first.count(",") and first.count("\t") > first.count(";") else (
        ";" if first.count(";") > first.count(",") else ",")
    return pd.read_csv(path, sep=sep, encoding="utf-8-sig", low_memory=False)


def _read_generic(path):
    df = _read_table(path)
    cols = list(df.columns)
    tc = _find_col(cols, r"^time", r"timestamp", r"^t$", r"temps")
    xc = _find_col(cols, r"^x$", r"gaze.?x", r"^x[_ ]", r"pos.?x", exclude=(r"norm",))
    yc = _find_col(cols, r"^y$", r"gaze.?y", r"^y[_ ]", r"pos.?y", exclude=(r"norm",))
    if tc is None or xc is None or yc is None:
        raise AnalysisError(trf("Colonnes introuvables. Un CSV générique doit contenir au moins les colonnes « time » (ms), « x » et « y » (pixels), et peut contenir « pupil », « trial » et « condition ». Colonnes trouvées : {0}.", ', '.join(map(str, cols))))
    pc = _find_col(cols, r"pupil", r"pupille")
    trc = _find_col(cols, r"^trial", r"essai", r"stimulus", r"^stim")
    cc = _find_col(cols, r"^condition", r"^cond")
    t = pd.to_numeric(df[tc], errors="coerce")
    unit = re.search(r"\[(.*?)\]|\((.*?)\)", tc)
    unit = (unit.group(1) or unit.group(2)).lower() if unit else ""
    t = _to_ms(t, unit)
    out = pd.DataFrame({"time": t, "x": df[xc], "y": df[yc]})
    out["pupil"] = df[pc] if pc else np.nan
    if trc:
        out["trial"] = df[trc].astype(object)
    if cc:
        out["condition"] = df[cc].astype(object)
    return Recording(out.dropna(subset=["time"]), meta={"source_columns": [tc, xc, yc, pc, trc, cc]})


def _to_ms(t, unit=""):
    unit = unit.replace("μ", "µ")
    if unit in ("µs", "us", "microsecondes"):
        return t / 1000.0
    if unit in ("ns",):
        return t / 1e6
    if unit in ("s", "sec", "secondes"):
        return t * 1000.0
    if unit in ("ms",):
        return t
    d = float(np.nanmedian(np.diff(t.dropna().to_numpy()))) if t.notna().sum() > 2 else 1.0
    if d < 0.05:            # secondes
        return t * 1000.0
    if d > 200:             # microsecondes
        return t / 1000.0
    return t


def _read_tobii(path, geometry):
    df = _read_table(path)
    cols = list(df.columns)
    tc = _find_col(cols, r"recording timestamp", r"^timestamp", r"eyetracker timestamp")
    xc = _find_col(cols, r"gaze point x", r"gazepointx", exclude=(r"mcs", r"norm"))
    yc = _find_col(cols, r"gaze point y", r"gazepointy", exclude=(r"mcs", r"norm"))
    if tc is None or xc is None or yc is None:
        raise AnalysisError(tr("Export Tobii non reconnu : il faut les colonnes « Recording timestamp », « Gaze point X » et « Gaze point Y » (exportez les données brutes depuis Tobii Pro Lab)."))
    unit = re.search(r"\[(.*?)\]", tc)
    t = _to_ms(pd.to_numeric(df[tc], errors="coerce"), unit.group(1).lower() if unit else "")
    out = pd.DataFrame({"time": t, "x": pd.to_numeric(df[xc], errors="coerce"),
                        "y": pd.to_numeric(df[yc], errors="coerce")})
    pl = _find_col(cols, r"pupil diameter left", r"pupilleft")
    pr = _find_col(cols, r"pupil diameter right", r"pupilright")
    pupils = [pd.to_numeric(df[c].astype(str).str.replace(",", "."), errors="coerce") for c in (pl, pr) if c]
    out["pupil"] = pd.concat(pupils, axis=1).mean(axis=1) if pupils else np.nan
    sc = _find_col(cols, r"presented stimulus name", r"mediename", r"media name", r"stimulus")
    if sc:
        out["trial"] = df[sc].astype(object)
    msgs = pd.DataFrame(columns=["time", "text"])
    ec = _find_col(cols, r"^event$")
    if ec:
        m = df[ec].notna()
        msgs = pd.DataFrame({"time": t[m], "text": df.loc[m, ec].astype(str)})
    ws = _find_col(cols, r"recording resolution width")
    hs = _find_col(cols, r"recording resolution height")
    meta = {}
    if ws and hs:
        meta = {"screen_w": float(pd.to_numeric(df[ws], errors="coerce").dropna().iloc[0]),
                "screen_h": float(pd.to_numeric(df[hs], errors="coerce").dropna().iloc[0])}
    out = out[out["time"].notna()]
    return Recording(out, msgs, meta)


def _read_pupil_labs(path, geometry):
    df = _read_table(path)
    cols = list(df.columns)
    if "gaze x [px]" in [c.lower() for c in cols]:            # Pupil Cloud / Neon
        tc = _find_col(cols, r"timestamp \[ns\]")
        xc, yc = _find_col(cols, r"gaze x \[px\]"), _find_col(cols, r"gaze y \[px\]")
        out = pd.DataFrame({"time": pd.to_numeric(df[tc], errors="coerce") / 1e6, "x": df[xc], "y": df[yc]})
        bc = _find_col(cols, r"blink id")
        if bc:
            out.loc[df[bc].notna(), ["x", "y"]] = np.nan
        out["pupil"] = np.nan
        sib = os.path.join(os.path.dirname(path), "3d_eye_states.csv")
        if os.path.exists(sib):
            ps = pd.read_csv(sib)
            pc = _find_col(list(ps.columns), r"pupil diameter left", r"pupil diameter")
            pt = _find_col(list(ps.columns), r"timestamp \[ns\]")
            if pc and pt:
                out["pupil"] = np.interp(out["time"], pd.to_numeric(ps[pt]) / 1e6, pd.to_numeric(ps[pc]))
        return Recording(out, meta={"screen_w": geometry["screen_w"], "screen_h": geometry["screen_h"]})
    tc = _find_col(cols, r"gaze_timestamp", r"^timestamp")
    xc, yc = _find_col(cols, r"norm_pos_x"), _find_col(cols, r"norm_pos_y")
    if tc is None or xc is None or yc is None:
        raise AnalysisError(tr("Export Pupil Labs non reconnu : utilisez « gaze_positions.csv » (Pupil Player) ou « gaze.csv » (Pupil Cloud)."))
    w, h = geometry["screen_w"], geometry["screen_h"]
    out = pd.DataFrame({"time": pd.to_numeric(df[tc], errors="coerce") * 1000.0,
                        "x": pd.to_numeric(df[xc], errors="coerce") * w,
                        "y": (1 - pd.to_numeric(df[yc], errors="coerce")) * h})
    cf = _find_col(cols, r"^confidence")
    if cf:
        out.loc[pd.to_numeric(df[cf], errors="coerce") < 0.6, ["x", "y"]] = np.nan
    out["pupil"] = np.nan
    sib = os.path.join(os.path.dirname(path), "pupil_positions.csv")
    if os.path.exists(sib):
        ps = pd.read_csv(sib)
        if {"pupil_timestamp", "diameter"} <= set(ps.columns):
            ps = ps.sort_values("pupil_timestamp")
            out["pupil"] = np.interp(out["time"], ps["pupil_timestamp"] * 1000.0, ps["diameter"])
    return Recording(out, meta={"screen_w": w, "screen_h": h})


def _read_eyelink(path, geometry):
    times, xs, ys, ps, trials = [], [], [], [], []
    msgs = []
    trial = None
    meta = {}
    num = re.compile(r"^\d")
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if num.match(line):
                parts = line.split()
                if len(parts) < 4:
                    continue
                try:
                    times.append(float(parts[0]))
                except ValueError:
                    continue
                xs.append(_f(parts[1]))
                ys.append(_f(parts[2]))
                ps.append(_f(parts[3]))
                trials.append(trial)
            elif line.startswith("MSG"):
                parts = line.split(None, 2)
                if len(parts) < 3:
                    continue
                try:
                    t = float(parts[1])
                except ValueError:
                    continue
                text = parts[2].strip()
                msgs.append((t, text))
                if "TRIALID" in text:
                    trial = text.split("TRIALID", 1)[1].strip() or f"essai {len(set(trials)) + 1}"
                elif "TRIAL_RESULT" in text or "TRIAL OK" in text:
                    trial = None
                m = re.search(r"DISPLAY_COORDS\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", text)
                if m:
                    meta = {"screen_w": float(m.group(3)) - float(m.group(1)) + 1,
                            "screen_h": float(m.group(4)) - float(m.group(2)) + 1}
    if not times:
        raise AnalysisError(tr("Aucun échantillon dans ce fichier .asc : convertissez l'EDF avec les échantillons (edf2asc sans l'option -e)."))
    out = pd.DataFrame({"time": times, "x": xs, "y": ys, "pupil": ps, "trial": trials})
    out.loc[out["pupil"] <= 0, "pupil"] = np.nan
    conds = {}
    for t, text in msgs:
        m = re.search(r"!V TRIAL_VAR\s+condition\s+(\S+)", text, re.I)
        if m:
            trial_id = out.loc[(out["time"] - t).abs().idxmin(), "trial"]
            conds[trial_id] = m.group(1)
    if conds:
        out["condition"] = out["trial"].map(conds)
    return Recording(out, pd.DataFrame(msgs, columns=["time", "text"]), meta)


def _f(v):
    try:
        return float(v)
    except ValueError:
        return np.nan


# ====================================================================== géométrie et nettoyage
def px_per_degree(geom):
    g = {**DEFAULT_GEOMETRY, **(geom or {})}
    cm_per_px = g["screen_cm"] / g["screen_w"]
    deg_per_cm = math.degrees(2 * math.atan(0.5 / g["distance_cm"]))
    return 1.0 / (cm_per_px * deg_per_cm)


def clean(samples, geom, max_gap_ms=75.0):
    """Marque hors écran comme manquant et interpole les trous courts (< max_gap_ms) ; renvoie (df, blinks)."""
    g = {**DEFAULT_GEOMETRY, **(geom or {})}
    s = samples.copy()
    off = (s["x"] < -50) | (s["y"] < -50) | (s["x"] > g["screen_w"] + 50) | (s["y"] > g["screen_h"] + 50)
    s.loc[off, ["x", "y"]] = np.nan
    miss = s["x"].isna() | s["y"].isna()
    blinks = []
    if miss.any() and len(s) > 2:
        period = float(np.median(np.diff(s["time"].to_numpy(float))))
        grp = (miss != miss.shift()).cumsum()
        for _, idx in s[miss].groupby(grp[miss]).groups.items():
            dur = s.loc[idx[-1], "time"] - s.loc[idx[0], "time"] + period
            if 75 <= dur <= 500:
                blinks.append((float(s.loc[idx[0], "time"]), float(dur)))
        gap_ok = _short_gaps(miss, s["time"], max_gap_ms)
        for c in ("x", "y"):
            s[c] = s[c].where(~gap_ok, s[c].interpolate(limit_area="inside"))
    return s, blinks


def _short_gaps(miss, times, max_gap):
    out = pd.Series(False, index=miss.index)
    if not miss.any():
        return out
    grp = (miss != miss.shift()).cumsum()
    for _, idx in miss[miss].groupby(grp[miss]).groups.items():
        i0, i1 = idx[0], idx[-1]
        prev = times.get(i0 - 1, np.nan)
        nxt = times.get(i1 + 1, np.nan)
        if np.isfinite(prev) and np.isfinite(nxt) and nxt - prev <= max_gap:
            out.loc[idx] = True
    return out


# ====================================================================== fixations et saccades
def detect_fixations(samples, geom, method="I-VT", vel_threshold=30.0, disp_threshold=1.0, min_dur=60.0,
                     merge_ms=75.0, merge_deg=0.5):
    """Renvoie (fixations, saccades) : DataFrames avec temps (ms), position (px), durée, amplitude (°)."""
    ppd = px_per_degree(geom)
    s = samples.reset_index(drop=True)
    t, x, y = s["time"].to_numpy(float), s["x"].to_numpy(float), s["y"].to_numpy(float)
    n = len(t)
    if n < 5:
        return _empty_fix(), _empty_sacc()
    if method == "I-VT":
        dt = np.gradient(t) / 1000.0
        dx, dy = np.gradient(x), np.gradient(y)
        vel = np.hypot(dx, dy) / ppd / np.where(dt > 0, dt, np.nan)
        vel = pd.Series(vel).rolling(3, center=True, min_periods=1).median().to_numpy()
        is_fix = (vel < vel_threshold) & np.isfinite(x) & np.isfinite(y)
        segs = _runs(is_fix)
    else:
        segs = _idt(t, x, y, disp_threshold * ppd, min_dur)
        vel = None
    fix = []
    for i0, i1 in segs:
        dur = t[i1] - t[i0]
        if dur < (min_dur if method == "I-VT" else 0):
            continue
        fix.append([t[i0], t[i1], dur, np.nanmean(x[i0:i1 + 1]), np.nanmean(y[i0:i1 + 1]), i0, i1])
    # fusion des fixations proches
    merged = []
    for f in fix:
        if merged:
            p = merged[-1]
            if f[0] - p[1] <= merge_ms and math.hypot(f[3] - p[3], f[4] - p[4]) / ppd <= merge_deg:
                tot = p[2] + f[2]
                p[3] = (p[3] * p[2] + f[3] * f[2]) / tot
                p[4] = (p[4] * p[2] + f[4] * f[2]) / tot
                p[1], p[2], p[6] = f[1], f[1] - p[0], f[6]
                continue
        merged.append(list(f))
    fixations = pd.DataFrame(merged, columns=["start", "end", "duration", "x", "y", "i0", "i1"])
    sac = []
    for a, b in zip(merged[:-1], merged[1:]):
        gap = b[0] - a[1]
        if gap <= 0 or gap > 150:
            continue
        seg = slice(int(a[6]), int(b[5]) + 1)
        amp = math.hypot(b[3] - a[3], b[4] - a[4]) / ppd
        pv = float(np.nanmax(vel[seg])) if vel is not None and len(vel[seg]) else np.nan
        sac.append([a[1], b[0], gap, a[3], a[4], b[3], b[4], amp, pv])
    saccades = pd.DataFrame(sac, columns=["start", "end", "duration", "x0", "y0", "x1", "y1", "amplitude", "peak_vel"])
    return fixations, saccades


def _empty_fix():
    return pd.DataFrame(columns=["start", "end", "duration", "x", "y", "i0", "i1"])


def _empty_sacc():
    return pd.DataFrame(columns=["start", "end", "duration", "x0", "y0", "x1", "y1", "amplitude", "peak_vel"])


def _runs(mask):
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def _idt(t, x, y, disp_px, min_dur):
    segs, i, n = [], 0, len(t)
    while i < n:
        j = i
        while j < n and t[j] - t[i] < min_dur:
            j += 1
        if j >= n:
            break
        wx, wy = x[i:j + 1], y[i:j + 1]
        if np.isnan(wx).any() or (np.nanmax(wx) - np.nanmin(wx)) + (np.nanmax(wy) - np.nanmin(wy)) > disp_px:
            i += 1
            continue
        while j + 1 < n and np.isfinite(x[j + 1]):
            wx, wy = x[i:j + 2], y[i:j + 2]
            if (wx.max() - wx.min()) + (wy.max() - wy.min()) > disp_px:
                break
            j += 1
        segs.append((i, j))
        i = j + 1
    return segs


# ====================================================================== AOI
def in_aoi(x, y, aoi):
    if aoi.get("shape") == "ellipse":
        cx, cy = aoi["x"] + aoi["w"] / 2, aoi["y"] + aoi["h"] / 2
        return ((x - cx) / (aoi["w"] / 2)) ** 2 + ((y - cy) / (aoi["h"] / 2)) ** 2 <= 1
    return (x >= aoi["x"]) & (x <= aoi["x"] + aoi["w"]) & (y >= aoi["y"]) & (y <= aoi["y"] + aoi["h"])


def trial_fixations(rec, trial, settings):
    geom = {**DEFAULT_GEOMETRY, **rec.meta, **(settings.get("geometry") or {})}
    det = settings.get("detection") or {}
    sub = rec.trial_samples(trial)
    sub, blinks = clean(sub, geom)
    fx, sc = detect_fixations(sub, geom, det.get("method", "I-VT"), det.get("velocity", 30.0),
                              det.get("dispersion", 1.0), det.get("min_dur", 60.0))
    t0 = float(sub["time"].iloc[0]) if len(sub) else 0.0
    return fx, sc, blinks, t0, sub


def stimulus_for(settings, trial, condition=""):
    """Image et zones d'intérêt d'un essai : réglages de l'essai, sinon de sa condition, sinon communs (« * »)."""
    stim = settings.get("stimuli") or {}
    chain = [stim.get(trial) or {}, stim.get(condition) or {} if condition else {}, stim.get("*") or {}]
    image = next((c["image"] for c in chain if c.get("image")), None)
    aois = next((c["aois"] for c in chain if c.get("aois")), [])
    return {"image": image, "aois": aois}


def stimulus_key(settings, trial, condition=""):
    """Clé des réglages où enregistrer les zones dessinées pour cet essai."""
    stim = settings.get("stimuli") or {}
    for key in (trial, condition, "*"):
        if key and (stim.get(key) or {}).get("aois"):
            return key
    return "*"


# ====================================================================== analyses
def summary(rec, name, settings):
    geom = {**DEFAULT_GEOMETRY, **rec.meta, **(settings.get("geometry") or {})}
    r = Result(tr("Oculométrie – Fixations et saccades"))
    r.heading(name)
    s = rec.samples
    dur = (s["time"].iloc[-1] - s["time"].iloc[0]) / 1000.0
    loss = float((s["x"].isna() | s["y"].isna()).mean() * 100)
    det = settings.get("detection") or {}
    method = det.get("method", "I-VT")
    r.table(tr("Enregistrement"), ["", tr("Valeur")], [
        [tr("Format"), rec.meta.get("format", "")],
        [tr("Fréquence d'échantillonnage"), trf("{0} Hz", fmt(rec.rate, 0))],
        [tr("Durée"), f"{fmt(dur, 1)} s"],
        [tr("Essais / stimuli"), fint(len(rec.trials()))],
        [tr("Données perdues (regard non détecté)"), f"{fmt(loss, 1)} %"],
        [tr("Écran"), trf("{0} × {1} px, {2} cm de large, à {3} cm ({4} px par degré)", int(geom['screen_w']), int(geom['screen_h']), fmt(geom['screen_cm'], 1), fmt(geom['distance_cm'], 0), fmt(px_per_degree(geom), 1))],
        [tr("Détection"), f"{method} " + (trf("(seuil de vitesse {0} °/s", fmt(det.get('velocity', 30.0), 0))
                                       if method == "I-VT" else trf("(dispersion {0} °", fmt(det.get('dispersion', 1.0), 2)))
         + trf(", durée minimale {0} ms)", fmt(det.get('min_dur', 60.0), 0))]])
    rows, data_rows = [], []
    all_fix, all_sac, all_blinks = [], [], 0
    for trial_id in rec.trials():
        fx, sc, blinks, t0, sub = trial_fixations(rec, trial_id, settings)
        all_fix.append(fx)
        all_sac.append(sc)
        all_blinks += len(blinks)
        tdur = (sub["time"].iloc[-1] - sub["time"].iloc[0]) / 1000.0 if len(sub) else np.nan
        rows.append([trial_id, rec.condition_of(trial_id), fint(len(fx)), fmt(fx["duration"].mean(), 0) if len(fx) else "",
                     fint(len(sc)), fmt(sc["amplitude"].mean(), 2) if len(sc) else "", fint(len(blinks)),
                     fmt(tdur, 1)])
        data_rows.append({"enregistrement": name, "essai": trial_id, "condition": rec.condition_of(trial_id),
                          "n_fixations": len(fx), "duree_fix_moy": float(fx["duration"].mean()) if len(fx) else np.nan,
                          "n_saccades": len(sc),
                          "amplitude_sacc_moy": float(sc["amplitude"].mean()) if len(sc) else np.nan,
                          "clignements": len(blinks)})
    r.table(tr("Par essai"), [tr("Essai"), tr("Condition"), tr("Fixations"), tr("Durée moy. (ms)"), tr("Saccades"), tr("Amplitude moy. (°)"),
                          tr("Clignements"), tr("Durée (s)")], rows)
    fx = pd.concat(all_fix) if all_fix else _empty_fix()
    sc = pd.concat(all_sac) if all_sac else _empty_sacc()
    if len(fx):
        fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.2))
        axes[0].hist(fx["duration"], bins=30, color=PALETTE[0])
        axes[0].set_xlabel(tr("Durée des fixations (ms)"))
        axes[0].set_ylabel(tr("Nombre"))
        if len(sc):
            axes[1].scatter(sc["amplitude"], sc["peak_vel"], s=8, color=PALETTE[1], alpha=0.6)
            axes[1].set_xlabel(tr("Amplitude de la saccade (°)"))
            axes[1].set_ylabel(tr("Vitesse maximale (°/s)"))
            axes[1].set_title(tr("Séquence principale"), fontsize=10)
        for ax in axes:
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
        r.image(fig_png(fig), tr("Distribution des durées de fixation et séquence principale des saccades"))
    r.dataset = (trf("Fixations – {0}", name), pd.DataFrame(data_rows), {
        "n_fixations": tr("Nombre de fixations"), "duree_fix_moy": tr("Durée moyenne des fixations (ms)"),
        "n_saccades": tr("Nombre de saccades"), "amplitude_sacc_moy": tr("Amplitude moyenne des saccades (°)"),
        "clignements": tr("Nombre de clignements"), "essai": tr("Essai / stimulus"), "condition": tr("Condition"),
        "enregistrement": tr("Enregistrement")})
    # interprétation
    r.interp(trf("{0} fixations et {1} saccades détectées sur {2} essai(s) ({3}). ", len(fx), len(sc), len(rec.trials()), method)
             + (trf("Durée moyenne des fixations : {0} ms (médiane {1} ms).", fmt(fx['duration'].mean(), 0), fmt(fx['duration'].median(), 0)) if len(fx) else ""))
    if len(fx):
        med = fx["duration"].median()
        if med < 150 or med > 400:
            r.interp(trf("Durée médiane des fixations inhabituelle ({0} ms ; en lecture ou exploration d'images, on observe surtout 180 à 330 ms) : vérifiez la géométrie de l'écran et le seuil de détection.", fmt(med, 0)), "warn")
    if loss > 20:
        r.interp(trf("{0} % des échantillons sont perdus : la qualité de l'enregistrement est faible (calibration, lunettes, mouvements de tête). Envisagez d'exclure les essais les plus touchés.", fmt(loss, 0)),
                 "warn")
    elif loss > 0:
        r.interp(trf("Perte de données : {0} % (clignements et regards hors écran), ce qui est acceptable sous 20 %.", fmt(loss, 1)), "detail")
    if len(sc) > 10:
        rr = stats.spearmanr(sc["amplitude"], sc["peak_vel"], nan_policy="omit")[0]
        r.interp(trf("Séquence principale : la vitesse maximale des saccades augmente avec leur amplitude (ρ = {0}), comme attendu pour des saccades réelles.", fmt(rr, 2)), "detail")
    if rec.rate and rec.rate < 120 and method == "I-VT":
        r.interp(trf("Fréquence d'échantillonnage basse ({0} Hz) : l'algorithme I-DT (dispersion) est souvent plus fiable que I-VT pour détecter les fixations.", fmt(rec.rate, 0)), "warn")
    r.interp(trf("Les fixations ont été identifiées avec l'algorithme {0} ", method)
             + (trf("(seuil de vitesse de {0} °/s", fmt(det.get('velocity', 30.0), 0)) if method == "I-VT" else
                trf("(dispersion maximale de {0} °", fmt(det.get('dispersion', 1.0), 2)))
             + trf(", durée minimale de {0} ms). Les données perdues représentaient {1} % des échantillons.", fmt(det.get('min_dur', 60.0), 0), fmt(loss, 1)), "apa")
    r.interp(tr("Les yeux alternent des fixations (arrêts de 200 à 300 ms où l'information est extraite) et des saccades (sauts rapides pendant lesquels la vision est quasi suspendue). Les algorithmes les séparent selon la vitesse (I-VT) ou la dispersion (I-DT) du regard ; leurs seuils dépendent de la distance à l'écran, qu'il faut donc renseigner."), "learn")
    return r


def aoi_metrics(rec, name, settings, trials=None):
    trials = trials or rec.trials()
    rows, data_rows, any_aoi = [], [], False
    per_aoi = {}
    for trial_id in trials:
        aois = stimulus_for(settings, trial_id, rec.condition_of(trial_id)).get("aois") or []
        if not aois:
            continue
        any_aoi = True
        fx, _, _, t0, sub = trial_fixations(rec, trial_id, settings)
        tdur = float(sub["time"].iloc[-1] - t0) if len(sub) else np.nan
        for a in aois:
            inside = in_aoi(fx["x"].to_numpy(float), fx["y"].to_numpy(float), a) if len(fx) else np.array([], bool)
            hits = fx[inside]
            ttff = float(hits["start"].iloc[0] - t0) if len(hits) else np.nan
            ffd = float(hits["duration"].iloc[0]) if len(hits) else np.nan
            dwell = float(hits["duration"].sum())
            visits = int(((inside.astype(int)[1:] - inside.astype(int)[:-1]) == 1).sum() + (inside[:1].sum()
                                                                                                if len(inside) else 0))
            row = {"enregistrement": name, "essai": trial_id, "condition": rec.condition_of(trial_id), "aoi": a["name"],
                   "regardee": int(len(hits) > 0), "ttff": ttff, "duree_premiere_fix": ffd, "temps_total": dwell,
                   "pct_temps": 100 * dwell / tdur if tdur else np.nan, "n_fixations": int(len(hits)),
                   "visites": visits, "revisites": max(0, visits - 1)}
            data_rows.append(row)
            per_aoi.setdefault(a["name"], []).append(row)
            rows.append([trial_id, rec.condition_of(trial_id), a["name"], tr("oui") if len(hits) else tr("non"), fmt(ttff, 0),
                         fmt(ffd, 0), fmt(dwell, 0), fmt(row["pct_temps"], 1), fint(len(hits)),
                         fint(row["revisites"])])
    if not any_aoi:
        raise AnalysisError(tr("Aucune zone d'intérêt n'est définie : dessinez-en sur l'image du stimulus (Biosignaux › Oculométrie, mode « Dessiner une zone »)."))
    r = Result(tr("Oculométrie – Zones d'intérêt (AOI)"))
    r.heading(name)
    r.table(tr("Mesures par essai et par zone"), [tr("Essai"), tr("Condition"), tr("Zone"), tr("Regardée"), tr("TTFF (ms)"),
                                               tr("1re fixation (ms)"), tr("Temps total (ms)"), tr("% du temps"), tr("Fixations"),
                                               tr("Revisites")], rows,
            [tr("TTFF : délai avant la première fixation dans la zone (depuis le début de l'essai). Temps total : somme des durées de fixation dans la zone (dwell time).")])
    df = pd.DataFrame(data_rows)
    summ = df.groupby("aoi").agg(pct=("regardee", "mean"), ttff=("ttff", "mean"), dwell=("temps_total", "mean"),
                                 share=("pct_temps", "mean"), nfix=("n_fixations", "mean"), n=("essai", "count"))
    summ = summ.reindex([a for a in per_aoi])
    r.table(tr("Résumé par zone (moyenne des essais)"),
            [tr("Zone"), tr("Essais"), tr("% des essais où elle est regardée"), tr("TTFF moyen (ms)"), tr("Temps total moyen (ms)"),
             tr("% du temps"), tr("Fixations")],
            [[k, fint(v.n), fmt(100 * v.pct, 1), fmt(v.ttff, 0), fmt(v.dwell, 0), fmt(v.share, 1), fmt(v.nfix, 1)]
             for k, v in summ.iterrows()], [tr("Le TTFF moyen ne porte que sur les essais où la zone a été regardée.")])
    conds = [c for c in pd.unique(df["condition"]) if c]
    cond_test = []
    if len(conds) == 2:
        rows_c = []
        for a, sub in df.groupby("aoi", sort=False):
            xa = sub.loc[sub["condition"] == conds[0], "temps_total"]
            xb = sub.loc[sub["condition"] == conds[1], "temps_total"]
            if len(xa) > 1 and len(xb) > 1:
                t, p = stats.ttest_ind(xa, xb, equal_var=False)
                rows_c.append([a, fmt(xa.mean(), 0), fmt(xb.mean(), 0), fmt(t, 3), fp(p)])
                cond_test.append((a, xa.mean(), xb.mean(), t, p))
        if rows_c:
            r.table(trf("Temps total par condition ({0} vs {1})", conds[0], conds[1]),
                    [tr("Zone"), trf("{0} (ms)", conds[0]), trf("{0} (ms)", conds[1]), tr("t de Welch"), tr("Sig.")], rows_c,
                    [tr("Comparaison des essais d'un participant ; pour un groupe, envoyez les mesures dans l'affichage des données (une ligne par participant, essai et zone) puis agrégez-les par participant.")])
    fig, ax = plt.subplots(figsize=(6.4, 0.5 * len(summ) + 1.4))
    ax.barh(list(summ.index)[::-1], list(summ["share"].fillna(0))[::-1], color=PALETTE[0])
    ax.set_xlabel(tr("% du temps de l'essai passé à fixer la zone"))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    r.image(fig_png(fig), tr("Part du temps de fixation par zone"))
    r.dataset = (trf("AOI – {0}", name), df, {
        "aoi": tr("Zone d'intérêt"), "regardee": tr("Zone regardée (0/1)"), "ttff": tr("Délai avant 1re fixation (ms)"),
        "duree_premiere_fix": tr("Durée de la 1re fixation (ms)"), "temps_total": tr("Temps total de fixation (ms)"),
        "pct_temps": tr("% du temps de l'essai"), "n_fixations": tr("Nombre de fixations"), "visites": tr("Nombre de visites"),
        "revisites": tr("Nombre de revisites"), "essai": tr("Essai / stimulus"), "condition": tr("Condition"),
        "enregistrement": tr("Enregistrement")})
    # interprétation
    best = summ["share"].idxmax()
    first = summ["ttff"].idxmin() if summ["ttff"].notna().any() else None
    r.interp(trf("La zone {0} retient le plus le regard ({1} % du temps des essais, {2} ms en moyenne).", q(best), fmt(summ.loc[best, 'share'], 1), fmt(summ.loc[best, 'dwell'], 0)))
    if first is not None:
        r.interp(trf("La zone {0} est regardée la première (TTFF moyen {1} ms) : elle capte l'attention initiale.", q(first), fmt(summ.loc[first, 'ttff'], 0)))
    never = [k for k, v in summ.iterrows() if v.pct < 0.5]
    if never:
        r.interp(tr("Zone(s) ignorée(s) dans plus de la moitié des essais : ") + ", ".join(q(k) for k in never) + ".",
                 "detail")
    for a, ma, mb, t, p in cond_test:
        if sig(p):
            r.interp(trf("Pour {0}, le temps de fixation diffère selon la condition : {1} = {2} ms, {3} = {4} ms (*t* = {5}, {6}).", q(a), conds[0], fmt(ma, 0), conds[1], fmt(mb, 0), fmt(t, 2), ap(p)))
    if cond_test:
        r.interp(tr("Ces tests comparent les essais d'un seul participant : ils décrivent ce participant et ne permettent pas de généraliser."), "warn")
    small = [a["name"] for trial_id in trials for a in (stimulus_for(settings, trial_id, rec.condition_of(trial_id)).get("aois") or [])
             if min(a["w"], a["h"]) < 1.5 * px_per_degree({**DEFAULT_GEOMETRY, **rec.meta,
                                                               **(settings.get("geometry") or {})})]
    if small:
        r.interp(tr("Zone(s) plus petite(s) que 1,5° d'angle visuel : ") + ", ".join(sorted(set(small))) + tr(". La précision des oculomètres (0,5 à 1°) rend ces mesures fragiles ; ajoutez une marge autour."), "warn")
    r.interp(trf("Des zones d'intérêt ont été définies sur les stimuli ({0}). Pour chaque zone, nous avons calculé le délai avant la première fixation (TTFF), le temps total de fixation et le nombre de fixations. La zone {1} a reçu la plus grande part du temps de fixation ({2} %).", ', '.join(summ.index), best, fmt(summ.loc[best, 'share'], 1)), "apa")
    r.interp(tr("Une zone d'intérêt (AOI) délimite une partie du stimulus (visage, texte, prix). Le TTFF renseigne sur la capture de l'attention, le temps total sur l'intérêt ou la difficulté de traitement, les revisites sur le besoin de revenir à l'information. Définissez les zones avant de regarder les données."), "learn")
    return r


def _stimulus_image(stim, geom):
    path = stim.get("image")
    if path and os.path.exists(path):
        try:
            return plt.imread(path)
        except (OSError, ValueError, SyntaxError):
            return None
    return None


def _draw_background(ax, stim, geom, aois=True):
    w, h = geom["screen_w"], geom["screen_h"]
    img = _stimulus_image(stim, geom)
    if img is not None:
        ax.imshow(img, extent=[0, w, h, 0])
    else:
        ax.add_patch(plt.Rectangle((0, 0), w, h, color="#F2F2F2"))
    if aois:
        for k, a in enumerate(stim.get("aois") or []):
            if a.get("shape") == "ellipse":
                from matplotlib.patches import Ellipse
                patch = Ellipse((a["x"] + a["w"] / 2, a["y"] + a["h"] / 2), a["w"], a["h"], fill=False,
                                ec=PALETTE[k % len(PALETTE)], lw=1.5)
            else:
                patch = plt.Rectangle((a["x"], a["y"]), a["w"], a["h"], fill=False, ec=PALETTE[k % len(PALETTE)], lw=1.5)
            ax.add_patch(patch)
            ax.text(a["x"] + 4, a["y"] + 20, a["name"], color=PALETTE[k % len(PALETTE)], fontsize=8,
                    bbox={"fc": "white", "alpha": 0.7, "ec": "none", "pad": 1})
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.set_xticks([])
    ax.set_yticks([])


def heatmap(rec, name, settings, trials=None, sigma_deg=1.5):
    trials = trials or rec.trials()
    geom = {**DEFAULT_GEOMETRY, **rec.meta, **(settings.get("geometry") or {})}
    w, h = int(geom["screen_w"]), int(geom["screen_h"])
    groups = {}
    for trial_id in trials:
        key = stimulus_for(settings, trial_id, rec.condition_of(trial_id)).get("image") or tr("(sans image)")
        groups.setdefault(key, []).append(trial_id)
    r = Result(tr("Oculométrie – Carte de chaleur"))
    r.heading(name)
    scale = 0.25
    for key, trs in groups.items():
        grid = np.zeros((int(h * scale) + 1, int(w * scale) + 1))
        nfix = 0
        for trial_id in trs:
            fx, _, _, _, _ = trial_fixations(rec, trial_id, settings)
            for _, f in fx.iterrows():
                xi, yi = int(f["x"] * scale), int(f["y"] * scale)
                if 0 <= xi < grid.shape[1] and 0 <= yi < grid.shape[0]:
                    grid[yi, xi] += f["duration"]
                    nfix += 1
        grid = ndimage.gaussian_filter(grid, sigma_deg * px_per_degree(geom) * scale)
        stim = stimulus_for(settings, trs[0], rec.condition_of(trs[0]))
        fig, ax = plt.subplots(figsize=(7.2, 7.2 * h / w))
        _draw_background(ax, stim, geom)
        if grid.max() > 0:
            g = grid / grid.max()
            masked = np.ma.masked_less(g, 0.05)
            ax.imshow(masked, extent=[0, w, h, 0], cmap="jet", alpha=0.55, vmin=0, vmax=1)
        title = os.path.basename(key) if key != tr("(sans image)") else tr("écran")
        r.image(fig_png(fig), trf("Carte de chaleur ({0}) : {1} essai(s), {2} fixations pondérées par leur durée", title, len(trs), nfix))
        if grid.max() > 0:
            yi, xi = np.unravel_index(np.argmax(grid), grid.shape)
            hot = [a["name"] for a in stim.get("aois") or [] if in_aoi(xi / scale, yi / scale, a)]
            r.interp(trf("Sur {0}, le regard se concentre surtout autour de ({1}, {2}) px", q(title), int(xi / scale), int(yi / scale))
                     + (trf(", dans la zone {0}.", q(hot[0])) if hot else "."))
    r.interp(tr("La carte de chaleur est une représentation descriptive : elle agrège les fixations (pondérées par leur durée) et masque l'ordre du regard et les différences entre essais. Elle ne remplace pas les mesures par zone d'intérêt pour comparer des conditions."), "warn")
    r.interp(trf("Les cartes de chaleur ont été calculées à partir des fixations pondérées par leur durée, lissées par un noyau gaussien de {0}° d'angle visuel.", fmt(sigma_deg, 1)), "apa")
    r.interp(tr("Les zones chaudes (rouges) sont celles où le regard s'est attardé le plus longtemps. Utile pour explorer et illustrer ; pour tester une hypothèse, utilisez les mesures par AOI."), "learn")
    return r


def scanpath(rec, name, settings, trial):
    geom = {**DEFAULT_GEOMETRY, **rec.meta, **(settings.get("geometry") or {})}
    fx, sc, _, t0, _ = trial_fixations(rec, trial, settings)
    stim = stimulus_for(settings, trial, rec.condition_of(trial))
    r = Result(tr("Oculométrie – Parcours oculaire"))
    r.heading(f"{name} – {trial}")
    fig, ax = plt.subplots(figsize=(7.2, 7.2 * geom["screen_h"] / geom["screen_w"]))
    _draw_background(ax, stim, geom)
    if len(fx):
        ax.plot(fx["x"], fx["y"], "-", color="#FFD34E", lw=1.2, alpha=0.9)
        size = 20 + fx["duration"].clip(upper=800) * 0.9
        ax.scatter(fx["x"], fx["y"], s=size, color="#E07B39", alpha=0.6, edgecolor="black", lw=0.5)
        for k, (_, f) in enumerate(fx.iterrows()):
            ax.text(f["x"], f["y"], str(k + 1), fontsize=7, ha="center", va="center")
    r.image(fig_png(fig), tr("Parcours : fixations numérotées dans l'ordre (taille proportionnelle à la durée)"))
    aois = stim.get("aois") or []
    seq = []
    for _, f in fx.iterrows():
        hit = next((a["name"] for a in aois if in_aoi(f["x"], f["y"], a)), None)
        if hit and (not seq or seq[-1] != hit):
            seq.append(hit)
    rows = [[str(k + 1), fmt(f["start"] - t0, 0), fmt(f["duration"], 0), fmt(f["x"], 0), fmt(f["y"], 0),
             next((a["name"] for a in aois if in_aoi(f["x"], f["y"], a)), "")] for k, (_, f) in enumerate(fx.iterrows())]
    r.table(tr("Fixations dans l'ordre"), ["N°", tr("Début (ms)"), tr("Durée (ms)"), tr("x (px)"), tr("y (px)"), tr("Zone")], rows)
    r.interp(trf("{0} fixations dans cet essai", len(fx)) + (trf(" ; ordre de visite des zones : {0}.", ' → '.join(seq)) if seq
                                                       else "."))
    if len(sc):
        r.interp(trf("Amplitude moyenne des saccades : {0}° ; des saccades longues traduisent une exploration globale, des saccades courtes un examen détaillé.", fmt(sc['amplitude'].mean(), 1)), "detail")
    r.interp(tr("Le parcours oculaire montre l'ordre des fixations. Il illustre une stratégie d'exploration (par ex. visage → texte → produit) ; pour comparer des participants, on code la séquence des zones visitées."),
             "learn")
    r.dataset = (trf("Parcours – {0} – {1}", name, trial), pd.DataFrame(
        [{"essai": trial, "ordre": k + 1, "debut": float(f["start"] - t0), "duree": float(f["duration"]),
          "x": float(f["x"]), "y": float(f["y"]),
          "aoi": next((a["name"] for a in aois if in_aoi(f["x"], f["y"], a)), "")} for k, (_, f) in
         enumerate(fx.iterrows())]), {"ordre": tr("Ordre de la fixation"), "debut": tr("Début (ms)"), "duree": tr("Durée (ms)"),
                                      "aoi": tr("Zone d'intérêt"), "essai": tr("Essai / stimulus")})
    return r


def pupil(rec, name, settings, baseline_ms=200.0, window=(500.0, 3000.0)):
    s = rec.samples
    if s["pupil"].notna().sum() < 10:
        raise AnalysisError(tr("Ce fichier ne contient pas de mesure de la pupille."))
    r = Result(tr("Oculométrie – Pupillométrie"))
    r.heading(name)
    curves, data_rows = {}, []
    grid = np.arange(-baseline_ms, window[1] + 1, 20.0)
    for trial_id in rec.trials():
        geom = {**DEFAULT_GEOMETRY, **rec.meta}
        sub, blinks = clean(rec.trial_samples(trial_id), geom)
        if sub["pupil"].notna().sum() < 10:
            continue
        t = sub["time"].to_numpy(float) - float(sub["time"].iloc[0])
        pu = sub["pupil"].interpolate(limit_area="inside").to_numpy(float)
        base = np.nanmean(pu[t < baseline_ms]) if (t < baseline_ms).any() else np.nan
        tt = t - baseline_ms
        corr = pu - base
        m = (tt >= window[0]) & (tt <= window[1])
        cond = rec.condition_of(trial_id) or tr("(toutes)")
        y = np.interp(grid, tt, corr, left=np.nan, right=np.nan)
        curves.setdefault(cond, []).append(y)
        data_rows.append({"enregistrement": name, "essai": trial_id, "condition": rec.condition_of(trial_id),
                          "pupille_base": float(base), "dilatation_moy": float(np.nanmean(corr[m])) if m.any() else np.nan,
                          "dilatation_max": float(np.nanmax(corr[m])) if m.any() else np.nan,
                          "latence_max": float(tt[m][int(np.nanargmax(corr[m]))]) if m.any() and np.isfinite(corr[m]).any()
                          else np.nan, "clignements": len(blinks)})
    if not data_rows:
        raise AnalysisError(tr("Pas assez de mesures de pupille valides."))
    df = pd.DataFrame(data_rows)
    unit = "mm" if df["pupille_base"].median() < 15 else tr("unités de l'oculomètre")
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    for k, (cond, ys) in enumerate(curves.items()):
        arr = np.array(ys)
        mu = np.nanmean(arr, axis=0)
        se = np.nanstd(arr, axis=0, ddof=1) / np.sqrt(np.sum(np.isfinite(arr), axis=0).clip(min=1)) if len(arr) > 1 \
            else np.zeros_like(mu)
        ax.plot(grid, mu, color=PALETTE[k % len(PALETTE)], label=f"{cond} (n = {len(arr)})")
        ax.fill_between(grid, mu - 1.96 * se, mu + 1.96 * se, color=PALETTE[k % len(PALETTE)], alpha=0.15)
    ax.axvspan(window[0], window[1], color="#999999", alpha=0.1)
    ax.axhline(0, color="black", lw=0.5)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel(tr("Temps depuis la fin de la ligne de base (ms)"))
    ax.set_ylabel(trf("Variation de la pupille ({0})", unit))
    ax.legend(frameon=False, fontsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    r.image(fig_png(fig), tr("Réponse pupillaire moyenne (corrigée par la ligne de base, bande = IC à 95 %)"))
    g = df.groupby(df["condition"].replace("", tr("(toutes)")))
    r.table(tr("Dilatation par condition"), [tr("Condition"), tr("Essais"), trf("Pupille de base ({0})", unit),
                                         trf("Dilatation moyenne ({0})", unit), trf("Dilatation maximale ({0})", unit),
                                         tr("Latence du maximum (ms)")],
            [[c, fint(len(v)), fmt(v["pupille_base"].mean(), 3), fmt(v["dilatation_moy"].mean(), 3),
              fmt(v["dilatation_max"].mean(), 3), fmt(v["latence_max"].mean(), 0)] for c, v in g],
            [trf("Correction soustractive par la moyenne des {0} premières ms de chaque essai ; fenêtre de mesure {1} – {2} ms ; clignements interpolés.", fmt(baseline_ms, 0), fmt(window[0], 0), fmt(window[1], 0))])
    conds = [c for c in pd.unique(df["condition"]) if c]
    test = None
    if len(conds) == 2:
        xa = df.loc[df["condition"] == conds[0], "dilatation_moy"].dropna()
        xb = df.loc[df["condition"] == conds[1], "dilatation_moy"].dropna()
        if len(xa) > 1 and len(xb) > 1:
            t, p = stats.ttest_ind(xa, xb, equal_var=False)
            test = (conds[0], conds[1], xa.mean(), xb.mean(), t, p)
            r.table(tr("Comparaison des conditions"), [tr("Contraste"), tr("Moyenne 1"), tr("Moyenne 2"), tr("t de Welch"), tr("Sig.")],
                    [[f"{conds[0]} – {conds[1]}", fmt(xa.mean(), 3), fmt(xb.mean(), 3), fmt(t, 3), fp(p)]])
    r.dataset = (trf("Pupille – {0}", name), df, {
        "pupille_base": trf("Pupille de base ({0})", unit), "dilatation_moy": trf("Dilatation moyenne ({0})", unit),
        "dilatation_max": trf("Dilatation maximale ({0})", unit), "latence_max": tr("Latence du maximum (ms)"),
        "clignements": tr("Nombre de clignements"), "essai": tr("Essai / stimulus"), "condition": tr("Condition"),
        "enregistrement": tr("Enregistrement")})
    overall = df["dilatation_moy"].mean()
    r.interp(trf("En moyenne, la pupille {0} de {1} {2} entre {3} et {4} ms par rapport à la ligne de base.", tr("se dilate") if overall > 0 else tr("se contracte"), fmt(abs(overall), 3), unit, fmt(window[0], 0), fmt(window[1], 0)))
    if test:
        a, b, ma, mb, t, p = test
        if sig(p):
            hi = a if ma > mb else b
            r.interp(trf("La dilatation est plus forte pour {0} ({1} = {2}, {3} = {4} {5} ; *t* = {6}, {7}) : signe d'un effort cognitif ou d'un éveil plus important.", q(hi), conds[0], fmt(ma, 3), conds[1], fmt(mb, 3), unit, fmt(t, 2), ap(p)))
        else:
            r.interp(trf("Pas de différence significative de dilatation entre {0} et {1} (*t* = {2}, {3}).", q(a), q(b), fmt(t, 2), ap(p)))
        r.interp(tr("Test sur les essais d'un seul participant ; pour un groupe, analysez les moyennes par participant."),
                 "warn")
    r.interp(tr("La pupille réagit d'abord à la lumière : comparez seulement des stimuli de luminance et de contraste équivalents, sinon les différences peuvent être purement visuelles."), "warn")
    r.interp(trf("Le diamètre pupillaire a été corrigé par une ligne de base soustractive ({0} ms), les clignements interpolés, et la dilatation moyenne mesurée entre {1} et {2} ms", fmt(baseline_ms, 0), fmt(window[0], 0), fmt(window[1], 0)) + (trf(" ; elle {0} entre {1} (*M* = {2}) et {3} (*M* = {4}), *t* = {5}, {6}.", tr("différait") if sig(test[5]) else tr("ne différait pas"), test[0], fmt(test[2], 3), test[1], fmt(test[3], 3), fmt(test[4], 2), ap(test[5])) if test else "."), "apa")
    r.interp(tr("La pupillométrie mesure les variations du diamètre de la pupille, liées à la lumière mais aussi à l'effort mental, à l'éveil émotionnel et à la surprise (réponse en 0,5 à 2 s). On compare toujours une variation par rapport à une ligne de base, jamais des tailles absolues entre personnes."), "learn")
    return r


# ====================================================================== données d'entraînement
PRACTICE_AOIS = {
    "Visage": {"x": 180, "y": 220, "w": 420, "h": 520},
    "Slogan": {"x": 760, "y": 160, "w": 980, "h": 230},
    "Produit": {"x": 1040, "y": 470, "w": 520, "h": 420},
    "Prix": {"x": 1580, "y": 820, "w": 300, "h": 180},
}


def make_practice_stimuli(folder):
    """Deux publicités fictives (1920 × 1080) : le visage regarde le produit, ou regarde le spectateur."""
    paths = {}
    for cond, look in (("regard_produit", 1), ("regard_direct", 0)):
        fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1920)
        ax.set_ylim(1080, 0)
        ax.axis("off")
        ax.add_patch(plt.Rectangle((0, 0), 1920, 1080, color="#F7F3EA"))
        cx, cy = 390, 470
        ax.add_patch(plt.Circle((cx, cy), 190, color="#E8B89A"))
        ax.add_patch(plt.Rectangle((cx - 210, cy + 170), 420, 100, color="#5B7DB1"))
        off = 22 if look else 0
        for ex in (cx - 70, cx + 70):
            ax.add_patch(plt.Circle((ex, cy - 40), 26, color="white"))
            ax.add_patch(plt.Circle((ex + off, cy - 40 + (8 if look else 0)), 12, color="#3B2B20"))
        ax.plot([cx - 60, cx, cx + 60], [cy + 80, cy + 100, cy + 80], color="#9C4F3C", lw=4)
        ax.text(1250, 270, tr("Dormez mieux,\nvivez mieux."), fontsize=48, ha="center", va="center", color="#2E3A4F",
                fontweight="bold")
        ax.add_patch(plt.Rectangle((1130, 520), 300, 330, color="#3A9E6F", ec="#22603F", lw=4))
        ax.text(1280, 690, tr("ZÉNO\ntisane"), fontsize=34, ha="center", va="center", color="white", fontweight="bold")
        ax.add_patch(plt.Rectangle((1600, 840), 260, 140, color="#C44E52"))
        ax.text(1730, 910, tr("4,90 €"), fontsize=38, ha="center", va="center", color="white", fontweight="bold")
        p = os.path.join(folder, f"OgmaLab_pub_{tr(cond)}.png")
        fig.savefig(p, dpi=100)
        plt.close(fig)
        paths[tr(cond)] = p
    return paths


def make_practice_recording(path, seed=2029):
    """Enregistrement fictif au format CSV générique : 16 essais de 5 s à 120 Hz, deux conditions.

    Quand le visage regarde le produit, le regard suit la direction du regard (plus de temps sur le produit et le
    slogan) ; quand il regarde le spectateur, le visage retient davantage. La pupille se dilate un peu plus en
    regard direct (éveil). Quelques clignements et pertes de signal.
    """
    rng = np.random.default_rng(seed)
    rate, dur = 120.0, 5000.0
    centers = {k: (v["x"] + v["w"] / 2, v["y"] + v["h"] / 2, v["w"], v["h"]) for k, v in PRACTICE_AOIS.items()}
    rows = []
    t_abs = 0.0
    trials = [("regard_produit" if i % 2 == 0 else "regard_direct") for i in range(16)]
    rng.shuffle(trials)
    for k, cond in enumerate(trials):
        name = f"pub_{k + 1:02d}"
        if cond == "regard_produit":
            weights = {"Visage": 0.25, "Slogan": 0.25, "Produit": 0.35, "Prix": 0.15}
        else:
            weights = {"Visage": 0.50, "Slogan": 0.25, "Produit": 0.17, "Prix": 0.08}
        seq_t = 0.0
        x, y = 960.0 + rng.normal(0, 20), 540.0 + rng.normal(0, 20)
        samples_t = np.arange(0, dur, 1000.0 / rate)
        gx = np.full(len(samples_t), np.nan)
        gy = np.full(len(samples_t), np.nan)
        first = "Visage" if rng.random() < 0.7 else "Slogan"
        while seq_t < dur:
            fdur = float(np.clip(rng.gamma(6, 42), 90, 900))
            if seq_t == 0.0:
                fdur = 200.0
                target = None
            else:
                target = first if first else rng.choice(list(weights), p=list(weights.values()))
                first = None
            if target:
                cxx, cyy, ww, hh = centers[target]
                nx, ny = cxx + rng.normal(0, ww / 5), cyy + rng.normal(0, hh / 5)
                sdur = 20 + 2.2 * math.hypot(nx - x, ny - y) / px_per_degree(DEFAULT_GEOMETRY)
                m = (samples_t >= seq_t) & (samples_t < seq_t + sdur)
                frac = (samples_t[m] - seq_t) / sdur
                frac = 0.5 - 0.5 * np.cos(np.pi * frac)
                gx[m], gy[m] = x + (nx - x) * frac, y + (ny - y) * frac
                seq_t += sdur
                x, y = nx, ny
            m = (samples_t >= seq_t) & (samples_t < seq_t + fdur)
            gx[m] = x + rng.normal(0, 4, m.sum())
            gy[m] = y + rng.normal(0, 4, m.sum())
            seq_t += fdur
        tt = samples_t / 1000.0
        dil = rng.normal(0.16, 0.03) if cond == "regard_direct" else rng.normal(0.06, 0.03)
        resp = dil * (tt / 0.9) * np.exp(1 - tt / 0.9)
        pup = 3.6 + rng.normal(0, 0.15) + resp + np.cumsum(rng.normal(0, 0.0007, len(tt)))
        for _ in range(rng.integers(0, 3)):
            b0 = rng.uniform(500, dur - 400)
            m = (samples_t >= b0) & (samples_t < b0 + rng.uniform(100, 250))
            gx[m] = gy[m] = pup[m] = np.nan
        for i in range(len(samples_t)):
            rows.append((round(t_abs + samples_t[i], 3), gx[i], gy[i], pup[i], name, tr(cond)))
        t_abs += dur + 1000.0
    df = pd.DataFrame(rows, columns=["time", "x", "y", "pupil", "trial", "condition"])
    df.round({"x": 1, "y": 1, "pupil": 4}).to_csv(path, index=False)
    return path


def practice_settings(stimuli, include_price=False):
    """Réglages du projet d'entraînement : une image par condition, zones communes (sans « Prix », à dessiner)."""
    aois = [{"name": tr(k), "shape": "rect", **v} for k, v in PRACTICE_AOIS.items() if include_price or k != "Prix"]
    return {"geometry": dict(DEFAULT_GEOMETRY), "detection": {"method": "I-VT", "velocity": 30.0, "min_dur": 60.0},
            "stimuli": {"*": {"aois": aois}, **{cond: {"image": p} for cond, p in stimuli.items()}}}
