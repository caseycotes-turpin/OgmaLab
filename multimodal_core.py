# -*- coding: utf-8 -*-
"""Vue synchronisée d'OgmaLab : courbes allégées de chaque enregistrement (EEG, oculométrie, signaux
physiologiques) sur une échelle de temps commune, alignée sur une vidéo de référence.

Aucun widget Qt ici. Chaque enregistrement donne une « trace » :
{t (s, depuis son début), series [(nom, valeurs, couleur, unité)], dots [(indice de série, t)],
 marks [(t, libellé)], duration (s)}. Le décalage `offset_s` d'un membre est le moment de la référence où
commence cet enregistrement : temps de référence = temps du signal + décalage.
"""
from i18n import tr, trf  # noqa: E402,F401
import csv
import json

import numpy as np

from quant_stats import AnalysisError

KINDS = {"eeg": tr("EEG"), "eye": tr("Oculométrie"), "physio": tr("Signaux physiologiques")}
EEG_COLORS = ["#5E35B1", "#3949AB", "#00897B", "#6D4C41"]
EYE_COLORS = {"x": "#00ACC1", "y": "#7CB342", "pupil": "#8E24AA"}
MAX_POINTS = 6000
META_KEY = "multimodal_sessions"


def _bin_mean(t, v, n):
    """Moyenne par intervalles réguliers : n points au plus (les valeurs manquantes sont ignorées)."""
    t = np.asarray(t, float)
    v = np.asarray(v, float)
    if len(t) <= n:
        return t, v
    edges = np.linspace(t[0], t[-1], n + 1)
    idx = np.clip(np.searchsorted(edges, t, side="right") - 1, 0, n - 1)
    ok = np.isfinite(v)
    sums = np.bincount(idx[ok], weights=v[ok], minlength=n)
    counts = np.bincount(idx[ok], minlength=n)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(counts > 0, sums / np.maximum(counts, 1), np.nan)
    return (edges[:-1] + edges[1:]) / 2, out


def _lists(t, series):
    return [round(float(x), 3) for x in t], [(n, [None if not np.isfinite(x) else round(float(x), 4) for x in v], c, u)
                                             for n, v, c, u in series]


# ====================================================================== EEG
MIDLINE = ("Fz", "Cz", "Pz", "Oz")


def eeg_trace(path, steps, max_points=MAX_POINTS):
    import eeg_core
    raw = eeg_core.load_processed(path, steps)
    picks = eeg_core.eeg_picks(raw)
    if not len(picks):
        raise AnalysisError(tr("Aucun canal EEG dans cet enregistrement."))
    names = [raw.ch_names[i] for i in picks]
    chosen = [n for n in MIDLINE if n in names][:3] or names[:3]
    data = raw.get_data(picks=picks) * 1e6                     # µV
    t = raw.times
    n = int(min(max_points, max(len(t) // 2, 2)))
    series = []
    gfp = np.std(data, axis=0)
    tt, g = _bin_mean(t, gfp, n)
    series.append((tr("EEG : puissance globale (GFP)"), g, EEG_COLORS[0], "µV"))
    for k, name in enumerate(chosen):
        _, v = _bin_mean(t, data[names.index(name)], n)
        series.append((trf("EEG : {0}", name), v, EEG_COLORS[(k + 1) % len(EEG_COLORS)], "µV"))
    events, event_id = eeg_core.get_events(raw)
    names_by_code = {code: name for name, code in event_id.items()}
    first = raw.first_samp
    marks = [((int(s) - first) / raw.info["sfreq"], trf("EEG {0}", names_by_code.get(int(c), str(int(c)))))
             for s, _, c in events]
    t_list, s_list = _lists(tt, series)
    return {"t": t_list, "series": s_list, "dots": [], "marks": marks, "duration": float(t[-1]) if len(t) else 0.0}


# ====================================================================== oculométrie
def eye_trace(path, fmt_name, settings, max_points=MAX_POINTS):
    import eye_core
    rec = eye_core.load(path, fmt_name, (settings or {}).get("geometry"))
    s = rec.samples
    t = (s["time"].to_numpy(float) - float(s["time"].iloc[0])) / 1000.0
    n = int(min(max_points, max(len(t) // 2, 2)))
    series = []
    tt = t
    for key, label, unit in (("x", tr("Regard : x"), "px"), ("y", tr("Regard : y"), "px"),
                             ("pupil", tr("Pupille"), "")):
        v = s[key].to_numpy(float)
        if not np.isfinite(v).any():
            continue
        tt, b = _bin_mean(t, v, n)
        series.append((label, b, EYE_COLORS[key], unit))
    marks = []
    if "trial" in s and s["trial"].notna().any():
        prev = None
        for ti, trial, cond in zip(t, s["trial"], s["condition"] if "condition" in s else [None] * len(s)):
            if trial is not None and trial != prev:
                marks.append((float(ti), trf("Oculo {0}", f"{trial} ({cond})" if cond else trial)))
            prev = trial
    t_list, s_list = _lists(tt, series)
    return {"t": t_list, "series": s_list, "dots": [], "marks": marks, "duration": float(t[-1]) if len(t) else 0.0}


# ====================================================================== signaux physiologiques
PHYSIO_COLORS = {"eda": "#1E88E5", "tonic": "#90CAF9", "hr": "#E53935", "rsp": "#43A047"}


def physio_trace(path, fmt_name, settings):
    import physio_core as pc
    st = dict(settings or {})
    rec = pc.load(path, fmt_name, st.get("rate"))
    if st.get("auto") or not st.get("channels"):
        st = {**pc.default_settings(rec), **{k: v for k, v in st.items() if k not in ("auto", "channels")}}
    tr_ = pc.trace_for_timeline(rec, st)
    series, dots = [], []
    if tr_.get("eda"):
        series.append((tr("Conductance (EDA)"), tr_["eda"], PHYSIO_COLORS["eda"], "µS"))
        dots = [(0, x) for x in tr_.get("scr", [])]
    if tr_.get("hr"):
        series.append((trf("Fréquence cardiaque ({0})", tr_.get("hr_source", "")), tr_["hr"], PHYSIO_COLORS["hr"],
                       "bpm"))
    if tr_.get("rsp"):
        series.append((tr("Respiration"), tr_["rsp"], PHYSIO_COLORS["rsp"], ""))
    ev = pc.all_events(rec, st)
    marks = [(float(e.onset), trf("Physio {0}", e.label)) for e in ev.itertuples(index=False)]
    return {"t": tr_["t"], "series": series, "dots": dots, "marks": marks, "duration": rec.duration}


# ====================================================================== sessions et événements alignés
def load_sessions(db):
    try:
        data = json.loads(db.get_metadata(META_KEY) or "{}")
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def save_sessions(db, sessions):
    db.set_metadata(META_KEY, json.dumps(sessions))


def session_key(doc_id):
    return str(doc_id) if doc_id else "0"


def aligned_events(members, traces, video_codes=()):
    """Tous les événements en temps de référence (s) : [(t, durée, source, libellé)], triés."""
    out = []
    for c in video_codes:
        dur = (c["end_ms"] - c["timestamp"]) / 1000.0 if c["end_ms"] is not None else 0.0
        out.append((c["timestamp"] / 1000.0, dur, tr("Vidéo"), c["name"]))
    for m in members:
        trace = traces.get(member_id(m))
        if not trace:
            continue
        for t, lab in trace["marks"]:
            out.append((float(t) + float(m.get("offset_s", 0.0)), 0.0, m.get("name", KINDS.get(m["kind"], "")), lab))
    return sorted(out, key=lambda e: e[0])


def member_id(m):
    return f"{m['kind']}:{m['rec_id']}"


def export_events_csv(path, events):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow([tr("temps_s"), tr("duree_s"), tr("source"), tr("evenement")])
        for t, d, src, lab in events:
            wr.writerow([f"{t:.3f}", f"{d:.3f}", src, lab])
