# -*- coding: utf-8 -*-
"""Moteur des signaux physiologiques d'OgmaLab : activité électrodermale (EDA), cœur (ECG, PPG) et respiration.

Aucun widget Qt ici. Lecture des fichiers (CSV/TSV, Empatica E4, Shimmer, export texte BIOPAC, BrainVision/EDF/BDF
via MNE) vers un format commun, traitement avec NeuroKit2 (MIT, hors ligne) et analyses qui renvoient des
`quant_stats.Result` (tableaux, figures, phrases d'interprétation) et, au besoin, un tableau `Result.dataset` à
envoyer dans l'affichage des données.

Format commun : `PhysioRecording(channels, events, meta)` où `channels` = {nom: Channel(valeurs, fréquence)} (les
canaux peuvent avoir des fréquences différentes, comme sur l'Empatica E4) et `events` un DataFrame
[onset (s), duration (s), label]. Le temps 0 est le début de l'enregistrement.
"""
from i18n import tr, trf  # noqa: E402,F401
import glob
import io
import math
import os
import re
import warnings
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from quant_stats import PALETTE, AnalysisError, Result, fig_png, fint, fmt  # noqa: E402

AUTO = tr("Détection automatique")
F_CSV, F_E4, F_SHIMMER, F_BIOPAC, F_MNE = (tr("CSV / TSV (une colonne par signal)"), tr("Empatica E4 (dossier ou .zip)"),
                                           tr("Shimmer (export CSV Consensys)"), tr("BIOPAC (export texte AcqKnowledge)"),
                                           tr("BrainVision / EDF / BDF (MNE)"))
FORMATS = [AUTO, F_CSV, F_E4, F_SHIMMER, F_BIOPAC, F_MNE]
FILE_FILTER = tr("Signaux physiologiques (*.csv *.tsv *.txt *.zip *.vhdr *.edf *.bdf *.fif)")
SIGNAL_TYPES = {"eda": tr("Activité électrodermale (EDA, conductance de la peau)"),
                "ecg": tr("Électrocardiogramme (ECG)"),
                "ppg": tr("Photopléthysmographie (PPG / BVP, pouls au poignet ou au doigt)"),
                "rsp": tr("Respiration (ceinture thoracique)")}
NONE = tr("(aucun)")
EDA_RANGE = (0.05, 60.0)       # µS : en dehors, électrode décollée ou mauvaise unité
HR_RANGE = (35.0, 200.0)
SCR_MIN = 0.01                 # µS : seuil d'amplitude courant pour compter une réponse (Boucsein, 2012 : 0,01 à 0,05)


def _nk():
    try:
        import neurokit2 as nk
    except ImportError as e:
        raise AnalysisError(tr("Les signaux physiologiques demandent NeuroKit2 : pip install neurokit2")) from e
    return nk


class Channel:
    def __init__(self, values, rate, unit=""):
        self.values = np.asarray(values, dtype=float)
        self.rate = float(rate)
        self.unit = unit

    @property
    def duration(self):
        return len(self.values) / self.rate if self.rate else 0.0

    def times(self):
        return np.arange(len(self.values)) / self.rate


class PhysioRecording:
    def __init__(self, channels, events=None, meta=None):
        self.channels = channels
        self.events = events if events is not None else pd.DataFrame(columns=["onset", "duration", "label"])
        self.meta = meta or {}

    @property
    def duration(self):
        return max((c.duration for c in self.channels.values()), default=0.0)


# ====================================================================== lecture
def guess_type(name, mne_type=""):
    n = name.lower().replace(" ", "_")
    if mne_type == "ecg" or re.search(r"ecg|ekg|cardio", n):
        return "ecg"
    if mne_type == "resp" or re.search(r"resp|rsp|breath|souffle|thorax|belt", n):
        return "rsp"
    if re.search(r"ppg|bvp|pleth|pulse|pouls", n):
        return "ppg"
    if mne_type == "gsr" or re.search(r"eda|gsr|skin_?cond|conductance|electroderm|scl|scr|galv", n):
        return "eda"
    return ""


def sniff_format(path):
    low = path.lower()
    if low.endswith((".vhdr", ".edf", ".bdf", ".fif")):
        return F_MNE
    if low.endswith(".zip") or os.path.isdir(path):
        return F_E4
    base = os.path.basename(low)
    if base in ("eda.csv", "bvp.csv", "hr.csv", "temp.csv", "tags.csv", "ibi.csv", "acc.csv"):
        return F_E4
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        head = [fh.readline() for _ in range(6)]
    text = "".join(head)
    if text.lower().startswith("sep=") or "shimmer" in text.lower():
        return F_SHIMMER
    if re.search(r"msec/sample|sec/sample", text):
        return F_BIOPAC
    return F_CSV


def load(path, fmt_name=AUTO, rate=None):
    if not os.path.exists(path):
        raise AnalysisError(trf("Fichier introuvable : {0}. A-t-il été déplacé ou renommé ?", path))
    if fmt_name in (AUTO, "Détection automatique", "Automatic detection"):
        fmt_name = sniff_format(path)
    try:
        if fmt_name == F_E4:
            rec = _read_e4(path)
        elif fmt_name == F_SHIMMER:
            rec = _read_shimmer(path)
        elif fmt_name == F_BIOPAC:
            rec = _read_biopac(path)
        elif fmt_name == F_MNE:
            rec = _read_mne(path)
        else:
            rec = _read_csv(path, rate)
    except AnalysisError:
        raise
    except Exception as e:
        raise AnalysisError(trf("Lecture impossible ({0}) : {1}", fmt_name, e)) from e
    if not rec.channels:
        raise AnalysisError(tr("Aucun signal numérique n'a été trouvé dans ce fichier."))
    rec.meta.setdefault("format", fmt_name)
    ev = rec.events
    rec.events = (ev.sort_values("onset").reset_index(drop=True) if len(ev)
                  else pd.DataFrame(columns=["onset", "duration", "label"]))
    return rec


def _sep(line):
    counts = {s: line.count(s) for s in ("\t", ";", ",")}
    return max(counts, key=counts.get) if max(counts.values()) else ","


TIME_NAMES = re.compile(r"^(time|times|temps|t|timestamp|time_?s|time_?ms|sec|seconds|secondes|ms|msec|"
                        r"time \(s\)|time \(ms\)|horodatage)$", re.I)
EVENT_NAMES = re.compile(r"^(event|events|evenement|événement|marker|markers|marqueur|trigger|stim|stimulus|label|"
                         r"condition|tag|annotation)s?$", re.I)


def _time_to_seconds(name, values):
    v = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    first = np.nanmin(v) if np.isfinite(v).any() else 0.0
    if first > 1e12:                                   # horodatage Unix en ms
        return (v - first) / 1000.0
    if first > 1e9:                                    # horodatage Unix en s
        return v - first
    if re.search(r"ms|msec", name, re.I):
        return (v - first) / 1000.0
    return v - first


def _rate_from_times(t):
    """Fréquence d'après la colonne de temps (durée totale / nombre d'intervalles, arrondie si proche d'un entier)."""
    t = np.asarray(t, float)
    t = t[np.isfinite(t)]
    if len(t) < 3 or t[-1] <= t[0] or np.nanmedian(np.diff(t)) <= 0:
        raise AnalysisError(tr("La colonne de temps n'est pas croissante."))
    fs = (len(t) - 1) / (t[-1] - t[0])
    return float(round(fs)) if abs(fs - round(fs)) < 0.01 * fs else fs


def _read_csv(path, rate=None):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        first = fh.readline()
    df = pd.read_csv(path, sep=_sep(first), encoding="utf-8-sig", engine="python")
    df.columns = [str(c).strip() for c in df.columns]
    time_col = next((c for c in df.columns if TIME_NAMES.match(c)), None)
    event_cols = [c for c in df.columns if EVENT_NAMES.match(c)]
    if time_col is not None:
        t = _time_to_seconds(time_col, df[time_col])
        fs = _rate_from_times(t)
    elif rate:
        fs = float(rate)
        t = np.arange(len(df)) / fs
    else:
        raise AnalysisError(tr("Aucune colonne de temps (time, temps, timestamp…) : indiquez la fréquence "
                               "d'échantillonnage à l'importation."))
    channels = {}
    for c in df.columns:
        if c == time_col or c in event_cols:
            continue
        vals = pd.to_numeric(df[c], errors="coerce")
        if vals.notna().mean() < 0.5:
            continue
        channels[c] = Channel(vals.interpolate(limit_direction="both").to_numpy(), fs)
    rows = []
    for c in event_cols:
        col = df[c]
        prev = None
        for i, val in enumerate(col):
            s = "" if pd.isna(val) else str(val).strip()
            if s in ("", "0", "0.0", "nan"):
                prev = None
                continue
            if s != prev:                              # un marqueur qui dure plusieurs lignes = un seul événement
                rows.append({"onset": float(t[i]), "duration": 0.0, "label": s})
            prev = s
    return PhysioRecording(channels, pd.DataFrame(rows, columns=["onset", "duration", "label"]),
                           {"format": F_CSV, "rate": round(fs, 3)})


def _e4_files(path):
    """{nom en minuscules: contenu texte} pour un dossier Empatica E4, un .zip ou un des fichiers du dossier."""
    out = {}
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith(".csv"):
                    out[os.path.basename(n).lower()] = z.read(n).decode("utf-8", errors="replace")
        return out
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    for f in glob.glob(os.path.join(folder, "*.csv")):
        with open(f, encoding="utf-8", errors="replace") as fh:
            out[os.path.basename(f).lower()] = fh.read()
    return out


def _read_e4(path):
    files = _e4_files(path)
    channels, starts = {}, {}
    names = {"eda.csv": "EDA", "bvp.csv": "BVP", "temp.csv": "TEMP"}
    for fname, ch in names.items():
        if fname not in files:
            continue
        lines = [ln.strip() for ln in files[fname].splitlines() if ln.strip()]
        if len(lines) < 3:
            continue
        start, fs = float(lines[0].split(",")[0]), float(lines[1].split(",")[0])
        vals = pd.to_numeric(pd.Series([ln.split(",")[0] for ln in lines[2:]]), errors="coerce")
        channels[ch] = Channel(vals.interpolate(limit_direction="both").to_numpy(), fs,
                               {"EDA": "µS", "TEMP": "°C"}.get(ch, ""))
        starts[ch] = start
    if not channels:
        raise AnalysisError(tr("Dossier Empatica E4 incomplet : EDA.csv ou BVP.csv introuvable."))
    t0 = min(starts.values())
    rows = []
    if "tags.csv" in files:
        for i, ln in enumerate(x.strip() for x in files["tags.csv"].splitlines() if x.strip()):
            try:
                rows.append({"onset": float(ln.split(",")[0]) - t0, "duration": 0.0, "label": trf("tag {0}", i + 1)})
            except ValueError:
                continue
    # les canaux qui ont démarré plus tard sont décalés par des valeurs manquantes complétées
    for ch, c in channels.items():
        lag = int(round((starts[ch] - t0) * c.rate))
        if lag > 0:
            c.values = np.concatenate([np.full(lag, c.values[0]), c.values])
    return PhysioRecording(channels, pd.DataFrame(rows, columns=["onset", "duration", "label"]),
                           {"format": F_E4, "start_unix": t0})


def _read_shimmer(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        lines = fh.read().splitlines()
    i = 0
    first = lines[0].strip().strip('"') if lines else ""
    if first.lower().startswith("sep="):
        sep = first[4:5] or "\t"
        i = 1
    else:
        sep = _sep(lines[0])
    names = [x.strip().strip('"') for x in lines[i].split(sep)]
    kinds = [x.strip().strip('"') for x in lines[i + 1].split(sep)] if len(lines) > i + 1 else []
    units = [x.strip().strip('"') for x in lines[i + 2].split(sep)] if len(lines) > i + 2 else []
    has_meta = bool(kinds) and all(k.upper() in ("CAL", "RAW", "UNCAL", "") for k in kinds)
    data_start = i + 3 if has_meta else i + 1
    body = "\n".join(lines[data_start:])
    df = pd.read_csv(io.StringIO(body), sep=sep, header=None, engine="python")
    df = df.iloc[:, :len(names)]
    df.columns = names[:df.shape[1]]
    keep = [k for k, n in enumerate(names[:df.shape[1]]) if not has_meta or kinds[k].upper() != "RAW"]
    tcol = next((names[k] for k in keep if "timestamp" in names[k].lower()), None)
    if tcol is None:
        raise AnalysisError(tr("Colonne Timestamp introuvable dans l'export Shimmer."))
    tunit = units[names.index(tcol)] if has_meta and len(units) > names.index(tcol) else "ms"
    t = pd.to_numeric(df[tcol], errors="coerce").to_numpy(dtype=float)
    t = (t - np.nanmin(t)) / (1000.0 if "ms" in tunit.lower() or not tunit else 1.0)
    fs = _rate_from_times(t)
    channels = {}
    for k in keep:
        n = names[k]
        if n == tcol:
            continue
        vals = pd.to_numeric(df[n], errors="coerce")
        if vals.notna().mean() < 0.5:
            continue
        unit = units[k] if has_meta and len(units) > k else ""
        v = vals.interpolate(limit_direction="both").to_numpy()
        short = re.sub(r"^Shimmer_[0-9A-Fa-f]+_", "", n)
        if "resistance" in n.lower() and "ohm" in unit.lower():     # kΩ -> µS
            v = 1000.0 / np.where(v > 0, v, np.nan)
            v = pd.Series(v).interpolate(limit_direction="both").to_numpy()
            short, unit = short.replace("Resistance", "Conductance"), "µS"
        channels[short] = Channel(v, fs, unit)
    return PhysioRecording(channels, None, {"format": F_SHIMMER, "rate": round(fs, 3)})


def _read_biopac(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        lines = fh.read().splitlines()
    interval, n_ch, idx = None, None, 0
    for idx, ln in enumerate(lines[:40]):
        m = re.search(r"([\d.]+)\s*(m?sec)/sample", ln)
        if m:
            interval = float(m.group(1)) / (1000.0 if m.group(2) == "msec" else 1.0)
        m = re.match(r"\s*(\d+)\s+channels", ln)
        if m:
            n_ch = int(m.group(1))
            break
    if interval is None or n_ch is None:
        raise AnalysisError(tr("En-tête BIOPAC non reconnu (« … msec/sample » et « … channels » attendus)."))
    names, units, k = [], [], idx + 1
    while len(names) < n_ch and k + 1 < len(lines):
        names.append(lines[k].strip())
        units.append(lines[k + 1].strip())
        k += 2
    rows = []
    for ln in lines[k:]:
        parts = re.split(r"[\t,; ]+", ln.strip())
        try:
            rows.append([float(p) for p in parts if p != ""])
        except ValueError:
            continue
    if not rows:
        raise AnalysisError(tr("Aucune ligne de données dans l'export BIOPAC."))
    arr = np.array([r[-n_ch:] for r in rows if len(r) >= n_ch], dtype=float)
    fs = 1.0 / interval
    channels = {names[j] or trf("Canal {0}", j + 1): Channel(arr[:, j], fs, units[j]) for j in range(n_ch)}
    return PhysioRecording(channels, None, {"format": F_BIOPAC, "rate": round(fs, 3)})


def _read_mne(path):
    import mne
    raw = mne.io.read_raw(path, preload=True, verbose="ERROR")
    fs = raw.info["sfreq"]
    types = dict(zip(raw.ch_names, raw.get_channel_types()))
    orig = getattr(raw, "_orig_units", {}) or {}
    channels = {}
    for ch in raw.ch_names:
        if types[ch] in ("stim",):
            continue
        v = raw.get_data(picks=[ch])[0]
        unit = orig.get(ch, "")
        if types[ch] in ("ecg", "eeg", "emg", "eog") or unit in ("V", "µV", "uV", "mV"):
            v = v * 1e3
            unit = "mV"
        elif (types[ch] == "gsr" or "S" in unit) and np.nanmax(np.abs(v)) < 1e-3:   # siemens -> µS
            v = v * 1e6
            unit = "µS"
        channels[ch] = Channel(v, fs, unit)
    rows = [{"onset": float(a["onset"]), "duration": float(a["duration"]), "label": str(a["description"])}
            for a in raw.annotations]
    return PhysioRecording(channels, pd.DataFrame(rows, columns=["onset", "duration", "label"]),
                           {"format": F_MNE, "mne_types": types, "rate": fs})


def default_settings(rec):
    """Choix automatique des canaux par leur nom (modifiable dans Réglages › Signaux)."""
    types = rec.meta.get("mne_types", {})
    chosen = {}
    for name in rec.channels:
        t = guess_type(name, types.get(name, ""))
        if t and t not in chosen:
            chosen[t] = name
    return {"channels": {k: chosen.get(k) for k in SIGNAL_TYPES}, "eda_unit": "µS", "scr_min": SCR_MIN,
            "extra_events": [], "video": None}


# ====================================================================== traitement
class Processed:
    """Signaux traités avec NeuroKit2 (sur la fenêtre de l'enregistrement)."""

    def __init__(self):
        self.eda = self.hr = self.rsp = None
        self.notes = []


def _resample(values, rate, target):
    nk = _nk()
    if abs(rate - target) < 1e-6:
        return np.asarray(values, float), rate
    out = nk.signal_resample(np.asarray(values, float), sampling_rate=int(round(rate)), desired_sampling_rate=int(target))
    return np.asarray(out, float), float(target)


def _series(rec, settings, kind):
    name = (settings.get("channels") or {}).get(kind)
    if not name or name not in rec.channels:
        return None
    return rec.channels[name]


def process(rec, settings):
    """Traite les signaux choisis. Si une autre partie d'OgmaLab est en train de charger PyTorch (transcription
    Whisper), SciPy peut tomber sur ce module à moitié importé : on attend alors un peu et on recommence."""
    import time
    for attempt in range(6):
        try:
            return _process(rec, settings)
        except (AttributeError, ImportError) as e:
            if "torch" not in str(e) or attempt == 5:
                raise
            time.sleep(2.0)


def _process(rec, settings):
    nk = _nk()
    p = Processed()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ch = _series(rec, settings, "eda")
        if ch is not None:
            v = ch.values.copy()
            if settings.get("eda_unit") == "kΩ":
                v = 1000.0 / np.where(v > 0, v, np.nan)
                v = pd.Series(v).interpolate(limit_direction="both").to_numpy()
            rate = ch.rate
            if rate < 10:
                v, rate = _resample(v, rate, 16)
            elif rate > 64:
                v, rate = _resample(v, rate, 32)
            # décomposition par filtre passe-haut (0,05 Hz) puis détection de tous les pics ; le seuil d'amplitude
            # absolu (0,01 µS par défaut) est appliqué ensuite (le seuil relatif de NeuroKit masquerait les petites
            # réponses dès qu'une grande réponse existe)
            clean = np.asarray(nk.eda_clean(v, sampling_rate=int(rate)), float)
            ph = nk.eda_phasic(clean, sampling_rate=int(rate), method="highpass")
            phasic = ph["EDA_Phasic"].to_numpy()
            _, info = nk.eda_peaks(phasic, sampling_rate=int(rate), method="neurokit", amplitude_min=0.0)
            sig = {"EDA_Clean": pd.Series(clean), "EDA_Tonic": ph["EDA_Tonic"], "EDA_Phasic": ph["EDA_Phasic"]}
            t = np.arange(len(clean)) / rate
            onsets = np.asarray(info.get("SCR_Onsets", []), dtype=float)
            peaks = np.asarray(info.get("SCR_Peaks", []), dtype=float)
            amps = np.asarray(info.get("SCR_Amplitude", []), dtype=float)
            rise = np.asarray(info.get("SCR_RiseTime", np.full(len(peaks), np.nan)), dtype=float)
            rec_t = np.asarray(info.get("SCR_RecoveryTime", np.full(len(peaks), np.nan)), dtype=float)
            scr = pd.DataFrame({"onset": onsets / rate, "peak": peaks / rate, "amplitude": amps, "rise": rise,
                                "recovery": rec_t})
            scr = scr[np.isfinite(scr["peak"]) & np.isfinite(scr["amplitude"])].reset_index(drop=True)
            scr["onset"] = scr["onset"].fillna(scr["peak"] - scr["rise"].fillna(1.0))
            p.eda = {"t": t, "rate": rate, "raw": v, "clean": sig["EDA_Clean"].to_numpy(),
                     "tonic": sig["EDA_Tonic"].to_numpy(), "phasic": sig["EDA_Phasic"].to_numpy(), "scr": scr}
            lo, hi = np.nanpercentile(v, [1, 99])
            if hi < EDA_RANGE[0]:
                p.notes.append(tr("EDA très faible (< 0,05 µS) : électrode décollée, peau très sèche ou mauvaise unité."))
            if lo > EDA_RANGE[1]:
                p.notes.append(tr("EDA très élevée (> 60 µS) : le signal est peut-être en kΩ (résistance) et non en µS. "
                                  "Changez l'unité dans Réglages › Signaux."))
            flat = float(np.mean(np.abs(np.diff(v)) < 1e-6) * 100)
            if flat > 50:
                p.notes.append(trf("Le signal EDA est plat sur {0:.0f} % de l'enregistrement : vérifiez le capteur.",
                                   flat))
        src = None
        for kind in ("ecg", "ppg"):
            ch = _series(rec, settings, kind)
            if ch is None:
                continue
            rate = ch.rate
            v = ch.values
            if kind == "ecg":
                if rate > 500:
                    v, rate = _resample(v, rate, 500)
                clean = nk.ecg_clean(v, sampling_rate=int(rate))
                _, info = nk.ecg_peaks(clean, sampling_rate=int(rate), correct_artifacts=True)
                peaks = np.asarray(info["ECG_R_Peaks"], dtype=int)
            else:
                if rate > 200:
                    v, rate = _resample(v, rate, 128)
                clean = nk.ppg_clean(v, sampling_rate=int(rate))
                info = nk.ppg_findpeaks(clean, sampling_rate=int(rate))
                peaks = np.asarray(info["PPG_Peaks"], dtype=int)
            if len(peaks) < 3:
                p.notes.append(trf("Trop peu de battements détectés sur le signal {0}.", kind.upper()))
                continue
            beats = peaks / rate
            ibi = np.diff(beats)
            grid = np.arange(0, len(v) / rate, 0.25)
            bpm_beats = 60.0 / ibi
            bpm = np.interp(grid, beats[1:], bpm_beats, left=bpm_beats[0], right=bpm_beats[-1])
            p.hr = {"t": grid, "bpm": bpm, "beats": beats, "peaks": peaks, "rate": rate, "source": kind.upper(),
                    "clean": np.asarray(clean, float)}
            out = float(np.mean((bpm_beats < HR_RANGE[0]) | (bpm_beats > HR_RANGE[1])) * 100)
            if out > 5:
                p.notes.append(trf("{0:.0f} % des battements donnent une fréquence hors de 35–200 bpm : signal "
                                   "{1} bruité, à vérifier.", out, kind.upper()))
            src = kind
            break
        if src is None and (_series(rec, settings, "ecg") or _series(rec, settings, "ppg")):
            p.notes.append(tr("Fréquence cardiaque non calculée."))
        ch = _series(rec, settings, "rsp")
        if ch is not None:
            v, rate = ch.values, ch.rate
            if rate > 100:
                v, rate = _resample(v, rate, 50)
            elif rate < 10:
                v, rate = _resample(v, rate, 25)
            clean = np.asarray(nk.rsp_clean(v, sampling_rate=int(rate)), float)
            _, info = nk.rsp_peaks(clean, sampling_rate=int(rate))
            bpm = nk.rsp_rate(clean, troughs=info, sampling_rate=int(rate))
            amp = nk.rsp_amplitude(clean, info)
            p.rsp = {"t": np.arange(len(clean)) / rate, "rate": rate, "clean": clean,
                     "bpm": np.asarray(bpm, float), "amplitude": np.asarray(amp, float)}
    if p.eda is None and p.hr is None and p.rsp is None:
        raise AnalysisError(tr("Aucun signal EDA, cardiaque ou respiratoire n'est choisi : Réglages › Signaux…"))
    return p


# ====================================================================== événements
def all_events(rec, settings, video_events=()):
    """Événements du fichier + événements ajoutés (CSV) + annotations de la vidéo liée."""
    rows = [dict(r) for r in rec.events.to_dict("records")]
    rows += [dict(e) for e in settings.get("extra_events") or []]
    rows += [dict(e) for e in video_events]
    df = pd.DataFrame(rows, columns=["onset", "duration", "label"])
    if len(df):
        df["onset"] = pd.to_numeric(df["onset"], errors="coerce")
        df["duration"] = pd.to_numeric(df["duration"], errors="coerce").fillna(0.0)
        df["label"] = df["label"].astype(str)
        df = df.dropna(subset=["onset"]).sort_values("onset").reset_index(drop=True)
    return df


def read_events_file(path):
    """CSV d'événements : colonnes onset (s) [ou time/temps], label [ou event/condition], duration facultative."""
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        first = fh.readline()
    df = pd.read_csv(path, sep=_sep(first), encoding="utf-8-sig", engine="python")
    cols = {c.lower().strip(): c for c in df.columns}
    on = next((cols[c] for c in ("onset", "time", "temps", "debut", "début", "start", "t") if c in cols), None)
    lab = next((cols[c] for c in ("label", "event", "evenement", "événement", "condition", "marker", "type")
                if c in cols), None)
    if on is None or lab is None:
        raise AnalysisError(tr("Colonnes attendues : onset (en secondes) et label ; duration est facultative."))
    dur = next((cols[c] for c in ("duration", "duree", "durée", "dur") if c in cols), None)
    out = []
    for _, r in df.iterrows():
        try:
            out.append({"onset": float(r[on]), "duration": float(r[dur]) if dur and pd.notna(r[dur]) else 0.0,
                        "label": str(r[lab]).strip()})
        except (TypeError, ValueError):
            continue
    return out


def event_labels(events):
    return sorted(pd.unique(events["label"])) if len(events) else []


# ====================================================================== aides
def _window_mean(t, y, a, b):
    m = (t >= a) & (t < b)
    return float(np.nanmean(y[m])) if m.any() else np.nan


def _hrv_time(beats):
    ibi = np.diff(beats) * 1000.0
    ibi = ibi[(ibi > 300) & (ibi < 1800)]
    if len(ibi) < 10:
        return {}
    d = np.diff(ibi)
    return {"MeanNN": float(np.mean(ibi)), "SDNN": float(np.std(ibi, ddof=1)), "RMSSD": float(np.sqrt(np.mean(d ** 2))),
            "pNN50": float(np.mean(np.abs(d) > 50) * 100)}


def _stack_figure(p, events=None, title=""):
    rows = [k for k in ("eda", "hr", "rsp") if getattr(p, k) is not None]
    fig, axes = plt.subplots(len(rows), 1, figsize=(8.6, 2.0 * len(rows) + 0.4), sharex=True, squeeze=False)
    axes = axes[:, 0]
    for ax, k in zip(axes, rows):
        if k == "eda":
            e = p.eda
            ax.plot(e["t"], e["clean"], color=PALETTE[0], lw=0.8, label=tr("EDA"))
            ax.plot(e["t"], e["tonic"], color=PALETTE[1], lw=1.2, label=tr("niveau tonique (SCL)"))
            if len(e["scr"]):
                pk = e["scr"]["peak"].to_numpy()
                ax.plot(pk, np.interp(pk, e["t"], e["clean"]), "v", color=PALETTE[3], ms=4, label=tr("réponses (SCR)"))
            ax.set_ylabel(tr("EDA (µS)"))
            ax.legend(loc="upper right", fontsize=7, frameon=False)
        elif k == "hr":
            ax.plot(p.hr["t"], p.hr["bpm"], color=PALETTE[2], lw=0.9)
            ax.set_ylabel(trf("FC (bpm, {0})", p.hr["source"]))
        else:
            ax.plot(p.rsp["t"], p.rsp["bpm"], color=PALETTE[4 % len(PALETTE)], lw=0.9)
            ax.set_ylabel(tr("Resp. (cycles/min)"))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        if events is not None and len(events):
            for _, ev in events.iterrows():
                ax.axvline(ev["onset"], color="0.6", lw=0.5, ls=":")
    axes[-1].set_xlabel(tr("Temps (s)"))
    if title:
        axes[0].set_title(title, fontsize=9)
    return fig_png(fig)


def _quality_table(r, rec, settings, p):
    rows = []
    chosen = settings.get("channels") or {}
    for kind, label in SIGNAL_TYPES.items():
        name = chosen.get(kind)
        if not name or name not in rec.channels:
            continue
        c = rec.channels[name]
        miss = float(np.mean(~np.isfinite(c.values)) * 100)
        rows.append([label, name, trf("{0} Hz", fmt(c.rate, 1)), f"{fmt(c.duration / 60, 1)} min", c.unit or "",
                     f"{fmt(miss, 1)} %"])
    r.table(tr("Signaux analysés"), [tr("Type"), tr("Canal"), tr("Fréquence"), tr("Durée"), tr("Unité"),
                                     tr("Valeurs manquantes")], rows)
    for n in p.notes:
        r.interp(n, "warn")
        r.text("⚠️ " + n)


# ====================================================================== analyses
def overview(rec, name, settings, video_events=()):
    p = process(rec, settings)
    events = all_events(rec, settings, video_events)
    r = Result(tr("Signaux physiologiques – Vue d'ensemble"))
    r.heading(name)
    _quality_table(r, rec, settings, p)
    rows = []
    if p.eda is not None:
        e = p.eda
        minutes = e["t"][-1] / 60 if len(e["t"]) else np.nan
        smin = float(settings.get("scr_min", SCR_MIN))
        scr = e["scr"][e["scr"]["amplitude"] >= smin]
        scl = float(np.nanmean(e["tonic"]))
        rows += [[tr("Niveau tonique moyen (SCL)"), f"{fmt(scl, 2)} µS"],
                 [tr("Écart type du niveau tonique"), f"{fmt(float(np.nanstd(e['tonic'])), 2)} µS"],
                 [trf("Réponses phasiques (SCR ≥ {0} µS)", fmt(smin, 2)), fint(len(scr))],
                 [tr("Réponses par minute"), fmt(len(scr) / minutes if minutes else np.nan, 2)],
                 [tr("Amplitude moyenne des SCR"), f"{fmt(float(scr['amplitude'].mean()) if len(scr) else np.nan, 3)} µS"]]
        r.interp(trf("Le niveau tonique moyen (SCL) est de {0} µS et {1} réponses électrodermales (SCR) ont été "
                     "détectées, soit {2} par minute.", fmt(scl, 2), len(scr),
                     fmt(len(scr) / minutes if minutes else np.nan, 1)))
        r.interp(tr("Le niveau tonique (SCL) varie lentement et reflète l'éveil général ; les réponses phasiques "
                    "(SCR) sont de brèves montées, 1 à 4 s après un événement ou spontanées, liées à l'activation du "
                    "système nerveux sympathique (éveil, émotion, effort, surprise). L'EDA ne dit pas si l'émotion est "
                    "positive ou négative."), "learn")
    if p.hr is not None:
        h = _hrv_time(p.hr["beats"])
        rows += [[trf("Fréquence cardiaque moyenne ({0})", p.hr["source"]), f"{fmt(float(np.mean(p.hr['bpm'])), 1)} bpm"],
                 [tr("Fréquence cardiaque min – max"),
                  f"{fmt(float(np.min(p.hr['bpm'])), 0)} – {fmt(float(np.max(p.hr['bpm'])), 0)} bpm"]]
        if h:
            rows += [[tr("VFC : RMSSD"), f"{fmt(h['RMSSD'], 1)} ms"], [tr("VFC : SDNN"), f"{fmt(h['SDNN'], 1)} ms"],
                     [tr("VFC : pNN50"), f"{fmt(h['pNN50'], 1)} %"]]
        r.interp(trf("La fréquence cardiaque moyenne est de {0} bpm.", fmt(float(np.mean(p.hr["bpm"])), 0)))
        if p.hr["source"] == "PPG":
            r.interp(tr("Le pouls PPG d'un bracelet est sensible aux mouvements : la variabilité cardiaque (VFC) qui "
                        "en est tirée est moins fiable qu'avec un ECG."), "warn")
    if p.rsp is not None:
        rows += [[tr("Fréquence respiratoire moyenne"), trf("{0} cycles/min", fmt(float(np.nanmean(p.rsp["bpm"])), 1))]]
    r.table(tr("Mesures sur tout l'enregistrement"), ["", tr("Valeur")], rows)
    r.table(tr("Événements"), [tr("Libellé"), tr("Nombre")],
            [[lab, fint(int((events["label"] == lab).sum()))] for lab in event_labels(events)] or
            [[tr("(aucun événement)"), "0"]])
    r.image(_stack_figure(p, events), tr("Signaux traités ; les pointillés marquent les événements."))
    r.interp(tr("Regardez d'abord la figure : un signal plat, des sauts brusques ou des valeurs aberrantes signalent un "
                "problème de capteur à corriger avant toute interprétation."), "detail")
    return r


def event_related(rec, name, settings, labels, video_events=(), pre=1.0, post=6.0, scr_window=(1.0, 4.0),
                  min_amp=None):
    """Réponses aux événements : SCR dans la fenêtre de latence, variation de FC et de respiration."""
    if post <= 0 or scr_window[1] <= scr_window[0]:
        raise AnalysisError(tr("Fenêtres invalides : la fin doit suivre le début."))
    min_amp = float(settings.get("scr_min", SCR_MIN)) if min_amp is None else float(min_amp)
    p = process(rec, settings)
    events = all_events(rec, settings, video_events)
    if labels:
        events = events[events["label"].isin(labels)]
    if not len(events):
        raise AnalysisError(tr("Aucun événement à analyser : choisissez au moins un libellé (ou ajoutez des "
                               "événements : Réglages › Événements…)."))
    r = Result(tr("Signaux physiologiques – Réponses aux événements"))
    r.heading(name)
    data = []
    for i, ev in enumerate(events.itertuples(index=False), 1):
        t0 = float(ev.onset)
        row = {tr("enregistrement"): name, tr("evenement"): i, tr("condition"): ev.label, tr("debut_s"): round(t0, 3)}
        if p.eda is not None:
            e = p.eda
            scr = e["scr"]
            cand = scr[(scr["onset"] >= t0 + scr_window[0]) & (scr["onset"] <= t0 + scr_window[1]) &
                       (scr["amplitude"] >= min_amp)]
            if len(cand):
                best = cand.loc[cand["amplitude"].idxmax()]
                amp, lat, rise = float(best["amplitude"]), float(best["onset"] - t0), float(best["rise"])
            else:
                amp, lat, rise = 0.0, np.nan, np.nan
            row.update({tr("scr"): int(amp > 0), tr("scr_amplitude"): amp, tr("scr_latence_s"): lat,
                        tr("scr_montee_s"): rise,
                        tr("scl_base"): _window_mean(e["t"], e["tonic"], t0 - pre, t0),
                        tr("phasique_moy"): _window_mean(e["t"], e["phasic"], t0, t0 + post)})
        if p.hr is not None:
            base = _window_mean(p.hr["t"], p.hr["bpm"], t0 - pre, t0)
            m = (p.hr["t"] >= t0) & (p.hr["t"] < t0 + post)
            seg = p.hr["bpm"][m]
            row.update({tr("fc_base"): base,
                        tr("fc_variation"): float(np.mean(seg) - base) if len(seg) else np.nan,
                        tr("fc_decel_max"): float(np.min(seg) - base) if len(seg) else np.nan,
                        tr("fc_accel_max"): float(np.max(seg) - base) if len(seg) else np.nan})
        if p.rsp is not None:
            base = _window_mean(p.rsp["t"], p.rsp["bpm"], t0 - pre, t0)
            row.update({tr("resp_variation"): _window_mean(p.rsp["t"], p.rsp["bpm"], t0, t0 + post) - base})
        data.append(row)
    frame = pd.DataFrame(data)
    cond = tr("condition")
    summary = []
    for lab, g in frame.groupby(cond, sort=True):
        line = [lab, fint(len(g))]
        if p.eda is not None:
            line += [f"{fmt(g[tr('scr')].mean() * 100, 0)} %", fmt(g[tr("scr_amplitude")].mean(), 3),
                     fmt(g.loc[g[tr("scr")] == 1, tr("scr_amplitude")].mean(), 3)]
        if p.hr is not None:
            line += [fmt(g[tr("fc_variation")].mean(), 2)]
        if p.rsp is not None:
            line += [fmt(g[tr("resp_variation")].mean(), 2)]
        summary.append(line)
    cols = [tr("Condition"), tr("N")]
    if p.eda is not None:
        cols += [tr("% avec SCR"), tr("Magnitude SCR (µS)"), tr("Amplitude SCR (µS)")]
    if p.hr is not None:
        cols += [tr("Variation FC (bpm)")]
    if p.rsp is not None:
        cols += [tr("Variation resp. (c/min)")]
    r.table(tr("Moyennes par condition"), cols, summary,
            [trf("SCR : réponse débutant {0} à {1} s après l'événement, d'au moins {2} µS. La magnitude compte 0 "
                 "quand il n'y a pas de réponse ; l'amplitude ne moyenne que les essais avec réponse.",
                 fmt(scr_window[0], 1), fmt(scr_window[1], 1), fmt(min_amp, 2)),
             trf("FC et respiration : moyenne sur 0 à {0} s moins la ligne de base ({1} s avant l'événement).",
                 fmt(post, 1), fmt(pre, 1))])
    # figure : réponse moyenne par condition
    panels = [k for k in ("eda", "hr") if getattr(p, k) is not None]
    if panels:
        fig, axes = plt.subplots(1, len(panels), figsize=(4.3 * len(panels), 3.0), squeeze=False)
        grid = np.arange(-pre, post, 0.1)
        for ax, k in zip(axes[0], panels):
            for j, (lab, g) in enumerate(events.groupby("label", sort=True)):
                curves = []
                for t0 in g["onset"]:
                    if k == "eda":
                        y = np.interp(t0 + grid, p.eda["t"], p.eda["phasic"])
                        y = y - np.mean(y[grid < 0]) if (grid < 0).any() else y
                    else:
                        y = np.interp(t0 + grid, p.hr["t"], p.hr["bpm"])
                        y = y - np.mean(y[grid < 0]) if (grid < 0).any() else y
                    curves.append(y)
                ax.plot(grid, np.mean(curves, axis=0), color=PALETTE[j % len(PALETTE)], label=f"{lab} (n={len(g)})")
            ax.axvline(0, color="0.5", lw=0.8)
            if k == "eda":
                ax.axvspan(scr_window[0], scr_window[1], color="0.9", zorder=0)
            ax.set_xlabel(tr("Temps depuis l'événement (s)"))
            ax.set_ylabel(tr("EDA phasique (µS)") if k == "eda" else tr("Variation FC (bpm)"))
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.legend(fontsize=7, frameon=False)
        r.image(fig_png(fig), tr("Réponse moyenne par condition (zone grise : fenêtre de latence des SCR)."))
    labs = list(frame[cond].unique())
    if p.eda is not None and len(labs) >= 2:
        means = frame.groupby(cond)[tr("scr_amplitude")].mean().sort_values(ascending=False)
        r.interp(trf("La magnitude moyenne des réponses électrodermales est la plus forte pour « {0} » ({1} µS) et la "
                     "plus faible pour « {2} » ({3} µS).", means.index[0], fmt(means.iloc[0], 3), means.index[-1],
                     fmt(means.iloc[-1], 3)))
    if p.hr is not None and len(labs) >= 1:
        hr = frame.groupby(cond)[tr("fc_variation")].mean()
        r.interp(trf("Variation moyenne de la fréquence cardiaque après l'événement : {0}.",
                     "; ".join(f"{k} {fmt(v, 1)} bpm" for k, v in hr.items())))
        r.interp(tr("Une baisse brève de la fréquence cardiaque (décélération) accompagne souvent l'orientation de "
                    "l'attention ; une hausse accompagne l'effort ou la menace."), "learn")
    r.interp(tr("Ces moyennes décrivent les essais d'une seule personne. Pour comparer des conditions, envoyez les "
                "mesures dans l'affichage des données : calculez une moyenne par participant et par condition, puis "
                "utilisez un test t apparié ou une ANOVA à mesures répétées. Les réponses sont souvent asymétriques : "
                "une transformation log(1 + x) de l'amplitude est courante."), "warn")
    r.interp(tr("Pour rapporter : indiquez l'appareil, la fréquence d'échantillonnage, la méthode de décomposition "
                "tonique/phasique (NeuroKit2), la fenêtre de latence et le seuil d'amplitude des SCR."), "apa")
    labels_map = {tr("scr"): tr("Réponse électrodermale présente (1 = oui)"),
                  tr("scr_amplitude"): tr("Magnitude de la SCR (µS, 0 si aucune)"),
                  tr("scr_latence_s"): tr("Latence de la SCR (s)"), tr("scr_montee_s"): tr("Temps de montée de la SCR (s)"),
                  tr("scl_base"): tr("Niveau tonique avant l'événement (µS)"),
                  tr("phasique_moy"): tr("EDA phasique moyenne après l'événement (µS)"),
                  tr("fc_base"): tr("FC avant l'événement (bpm)"), tr("fc_variation"): tr("Variation de FC (bpm)"),
                  tr("fc_decel_max"): tr("Décélération maximale (bpm)"), tr("fc_accel_max"): tr("Accélération maximale (bpm)"),
                  tr("resp_variation"): tr("Variation de la fréquence respiratoire (cycles/min)")}
    r.dataset = (trf("Réponses aux événements – {0}", name), frame, labels_map)
    return r


def interval_related(rec, name, settings, mode, labels=(), window_s=60.0, video_events=()):
    """Mesures par période : segments entre marqueurs, événements avec durée, ou fenêtres de durée fixe."""
    p = process(rec, settings)
    events = all_events(rec, settings, video_events)
    end = rec.duration
    periods = []
    if mode == "segments":
        ev = events[events["label"].isin(labels)] if labels else events
        ev = ev.reset_index(drop=True)
        for i, e in ev.iterrows():
            stop = float(ev.loc[i + 1, "onset"]) if i + 1 < len(ev) else end
            periods.append((e["label"], float(e["onset"]), stop))
    elif mode == "durations":
        ev = events[(events["duration"] > 0) & (events["label"].isin(labels) if labels else True)]
        periods = [(e["label"], float(e["onset"]), float(e["onset"] + e["duration"])) for _, e in ev.iterrows()]
    else:
        n = int(math.ceil(end / window_s))
        periods = [(trf("fenêtre {0}", i + 1), i * window_s, min((i + 1) * window_s, end)) for i in range(n)]
    periods = [x for x in periods if x[2] - x[1] >= 2]
    if not periods:
        raise AnalysisError(tr("Aucune période d'au moins 2 s : choisissez d'autres marqueurs ou une autre durée."))
    r = Result(tr("Signaux physiologiques – Mesures par période"))
    r.heading(name)
    data = []
    for i, (lab, a, b) in enumerate(periods, 1):
        row = {tr("enregistrement"): name, tr("periode"): i, tr("condition"): lab, tr("debut_s"): round(a, 2),
               tr("duree_s"): round(b - a, 2)}
        if p.eda is not None:
            e = p.eda
            scr = e["scr"][(e["scr"]["peak"] >= a) & (e["scr"]["peak"] < b) &
                           (e["scr"]["amplitude"] >= float(settings.get("scr_min", SCR_MIN)))]
            row.update({tr("scl_moy"): _window_mean(e["t"], e["tonic"], a, b),
                        tr("scr_par_min"): len(scr) / ((b - a) / 60), tr("scr_amplitude_moy"):
                        float(scr["amplitude"].mean()) if len(scr) else 0.0})
        if p.hr is not None:
            beats = p.hr["beats"]
            h = _hrv_time(beats[(beats >= a) & (beats < b)])
            row.update({tr("fc_moy"): _window_mean(p.hr["t"], p.hr["bpm"], a, b),
                        tr("rmssd_ms"): h.get("RMSSD", np.nan), tr("sdnn_ms"): h.get("SDNN", np.nan)})
        if p.rsp is not None:
            row.update({tr("resp_moy"): _window_mean(p.rsp["t"], p.rsp["bpm"], a, b)})
        data.append(row)
    frame = pd.DataFrame(data)
    show = [c for c in frame.columns if c not in (tr("enregistrement"),)]
    r.table(tr("Mesures par période"), show, [[x if isinstance(x, str) else fmt(x, 2) for x in row]
                                              for row in frame[show].itertuples(index=False)])
    cond = tr("condition")
    if frame[cond].nunique() < len(frame):
        agg = frame.groupby(cond, sort=False).mean(numeric_only=True)
        keep = [c for c in agg.columns if c not in (tr("periode"), tr("debut_s"))]
        r.table(tr("Moyennes par condition"), [tr("Condition")] + keep,
                [[k] + [fmt(v, 2) for v in agg.loc[k, keep]] for k in agg.index])
    if p.eda is not None and len(frame) >= 2:
        hi = frame.loc[frame[tr("scl_moy")].idxmax()]
        lo = frame.loc[frame[tr("scl_moy")].idxmin()]
        r.interp(trf("Le niveau tonique est le plus élevé pendant « {0} » ({1} µS) et le plus bas pendant « {2} » "
                     "({3} µS).", hi[cond], fmt(hi[tr("scl_moy")], 2), lo[cond], fmt(lo[tr("scl_moy")], 2)))
    if p.hr is not None and len(frame) >= 2:
        hi = frame.loc[frame[tr("fc_moy")].idxmax()]
        r.interp(trf("La fréquence cardiaque moyenne est la plus haute pendant « {0} » ({1} bpm).", hi[cond],
                     fmt(hi[tr("fc_moy")], 0)))
        r.interp(tr("Le RMSSD (variabilité d'un battement à l'autre) baisse en général avec le stress ou l'effort "
                    "mental ; il demande au moins une minute de signal propre par période."), "learn")
    r.interp(tr("Le niveau tonique dérive lentement au cours d'une séance (température, hydratation de la peau) : "
                "comparez des périodes proches dans le temps ou contrebalancez leur ordre entre participants."), "warn")
    labels_map = {tr("scl_moy"): tr("Niveau tonique moyen (µS)"), tr("scr_par_min"): tr("SCR par minute"),
                  tr("scr_amplitude_moy"): tr("Amplitude moyenne des SCR (µS)"), tr("fc_moy"): tr("FC moyenne (bpm)"),
                  tr("rmssd_ms"): tr("RMSSD (ms)"), tr("sdnn_ms"): tr("SDNN (ms)"),
                  tr("resp_moy"): tr("Fréquence respiratoire moyenne (cycles/min)"), tr("duree_s"): tr("Durée (s)")}
    r.dataset = (trf("Mesures par période – {0}", name), frame, labels_map)
    return r


def hrv(rec, name, settings, start=0.0, stop=None):
    """Variabilité de la fréquence cardiaque (domaines temporel, fréquentiel et non linéaire)."""
    nk = _nk()
    p = process(rec, settings)
    if p.hr is None:
        raise AnalysisError(tr("Aucun signal cardiaque (ECG ou PPG) : Réglages › Signaux…"))
    stop = rec.duration if not stop else stop
    peaks = p.hr["peaks"][(p.hr["beats"] >= start) & (p.hr["beats"] < stop)]
    dur = (stop - start)
    if len(peaks) < 30:
        raise AnalysisError(tr("Moins de 30 battements dans la période : la VFC ne peut pas être calculée."))
    rate = int(p.hr["rate"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        t = nk.hrv_time(peaks, sampling_rate=rate)
        f = nk.hrv_frequency(peaks, sampling_rate=rate) if dur >= 120 else None
        nl = nk.hrv_nonlinear(peaks, sampling_rate=rate, show=False)
    r = Result(tr("Signaux physiologiques – Variabilité cardiaque (VFC)"))
    r.heading(name)
    get = lambda df, k: float(df[k].iloc[0]) if df is not None and k in df and np.isfinite(df[k].iloc[0]) else np.nan  # noqa: E731
    rows = [[tr("Durée analysée"), f"{fmt(dur / 60, 1)} min"], [tr("Battements"), fint(len(peaks))],
            [tr("Source"), p.hr["source"]],
            [tr("Intervalle moyen (MeanNN)"), f"{fmt(get(t, 'HRV_MeanNN'), 0)} ms"],
            [tr("SDNN (variabilité globale)"), f"{fmt(get(t, 'HRV_SDNN'), 1)} ms"],
            [tr("RMSSD (variabilité battement à battement)"), f"{fmt(get(t, 'HRV_RMSSD'), 1)} ms"],
            [tr("pNN50"), f"{fmt(get(t, 'HRV_pNN50'), 1)} %"],
            [tr("SD1 / SD2 (Poincaré)"), f"{fmt(get(nl, 'HRV_SD1'), 1)} / {fmt(get(nl, 'HRV_SD2'), 1)} ms"]]
    if f is not None:
        rows += [[tr("Puissance LF (0,04–0,15 Hz)"), f"{fmt(get(f, 'HRV_LF') * 1e6, 0)} ms²"],
                 [tr("Puissance HF (0,15–0,4 Hz)"), f"{fmt(get(f, 'HRV_HF') * 1e6, 0)} ms²"],
                 [tr("Rapport LF/HF"), fmt(get(f, "HRV_LFHF"), 2)]]
    r.table(tr("Indices de VFC"), ["", tr("Valeur")], rows)
    beats = p.hr["beats"][(p.hr["beats"] >= start) & (p.hr["beats"] < stop)]
    ibi = np.diff(beats) * 1000
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.0))
    axes[0].plot(beats[1:], ibi, color=PALETTE[2], lw=0.8)
    axes[0].set_xlabel(tr("Temps (s)"))
    axes[0].set_ylabel(tr("Intervalle RR (ms)"))
    axes[1].scatter(ibi[:-1], ibi[1:], s=6, alpha=0.5, color=PALETTE[0])
    axes[1].set_xlabel(tr("RRₙ (ms)"))
    axes[1].set_ylabel(tr("RRₙ₊₁ (ms)"))
    for ax in axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    r.image(fig_png(fig), tr("Tachogramme (gauche) et graphique de Poincaré (droite)."))
    r.interp(trf("Le RMSSD vaut {0} ms et le SDNN {1} ms sur {2} minutes.", fmt(get(t, "HRV_RMSSD"), 1),
                 fmt(get(t, "HRV_SDNN"), 1), fmt(dur / 60, 1)))
    r.interp(tr("Le RMSSD et la puissance HF reflètent surtout l'activité parasympathique (vagale) ; ils baissent "
                "avec le stress, l'effort mental ou la fatigue. Le rapport LF/HF n'est pas une mesure fiable de "
                "« l'équilibre sympathique-parasympathique »."), "learn")
    if dur < 120:
        r.interp(tr("Moins de 2 minutes : les indices fréquentiels ne sont pas calculés ; 5 minutes sont la norme pour "
                    "comparer des participants."), "warn")
    elif dur < 300:
        r.interp(tr("Moins de 5 minutes : comparez seulement des périodes de même durée."), "warn")
    if p.hr["source"] == "PPG":
        r.interp(tr("VFC tirée d'un pouls PPG : vérifiez l'absence de mouvements ; un ECG est préférable."), "warn")
    r.interp(tr("Pour rapporter : durée des périodes, source (ECG/PPG), correction des artefacts et indices choisis "
                "à l'avance (Task Force, 1996 ; Laborde et al., 2017)."), "apa")
    return r


# ====================================================================== tracé pour la ligne de temps vidéo
def trace_for_timeline(rec, settings, max_points=6000):
    """Courbes allégées pour l'affichage (onglet et ligne de temps vidéo) : listes JSON, temps en secondes.

    {t, eda, tonic, scr (temps des réponses), hr, hr_source, rsp, notes}."""
    p = process(rec, settings)
    end = rec.duration
    n = int(min(max_points, max(end * 8, 2)))
    grid = np.linspace(0, end, n)
    out = {"t": [round(float(x), 3) for x in grid], "notes": list(p.notes)}
    if p.eda is not None:
        out["eda"] = [round(float(x), 4) for x in np.interp(grid, p.eda["t"], p.eda["clean"])]
        out["tonic"] = [round(float(x), 4) for x in np.interp(grid, p.eda["t"], p.eda["tonic"])]
        keep = p.eda["scr"]["amplitude"] >= float(settings.get("scr_min", SCR_MIN))
        out["scr"] = [round(float(x), 2) for x in p.eda["scr"]["peak"][keep]]
    if p.hr is not None:
        out["hr"] = [round(float(x), 2) for x in np.interp(grid, p.hr["t"], p.hr["bpm"])]
        out["hr_source"] = p.hr["source"]
    if p.rsp is not None:
        out["rsp"] = [round(float(x), 4) for x in np.interp(grid, p.rsp["t"], p.rsp["clean"])]
    return out


def video_events(codes, offset_s):
    """Annotations d'une vidéo (lignes video_codes : name, timestamp, end_ms en ms) -> événements en temps du signal.

    offset_s : moment de la vidéo (s) où commence l'enregistrement physiologique."""
    out = []
    for c in codes:
        start = c["timestamp"] / 1000.0 - offset_s
        dur = ((c["end_ms"] - c["timestamp"]) / 1000.0) if c["end_ms"] is not None else 0.0
        out.append({"onset": round(start, 3), "duration": round(dur, 3), "label": trf("🎬 {0}", c["name"])})
    return out


# ====================================================================== enregistrement d'entraînement
def make_practice_recording(path, seed=2031):
    """Séance fictive de 6 minutes : repos (2 min), tâche avec images neutres et stressantes, récupération.

    EDA 32 Hz, ECG 256 Hz (rééchantillonné dans le fichier à 128 Hz), respiration 32 Hz ; une colonne event.
    Les images « stressante » déclenchent de plus grandes réponses électrodermales et une accélération cardiaque.
    """
    nk = _nk()
    rng = np.random.default_rng(seed)
    fs = 128
    dur = 360
    n = dur * fs
    t = np.arange(n) / fs
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # fréquence cardiaque instantanée : repos 70, tâche 80, récupération 73, + réponses aux images
        hr = np.where(t < 120, 70.0, np.where(t < 300, 80.0, 73.0))
        onsets, labels = [], []
        times = np.linspace(130, 285, 20)
        cond = [tr("neutre"), tr("stressante")] * 10
        rng.shuffle(cond)
        for t0, c in zip(times, cond):
            onsets.append(float(round(t0 + rng.uniform(-1.5, 1.5), 2)))
            labels.append(c)
        for t0, c in zip(onsets, labels):
            gain = 9.0 if c == tr("stressante") else 2.0
            m = (t >= t0) & (t < t0 + 8)
            hr[m] += gain * np.sin(np.pi * (t[m] - t0) / 8)
        # ECG : battements générés à partir de la fréquence instantanée
        ecg = np.zeros(n)
        template = nk.ecg_simulate(duration=1, sampling_rate=fs, heart_rate=60, random_state=1)[:int(0.6 * fs)]
        beat_t, k = 0.3, 0
        while beat_t < dur - 1:
            i = int(beat_t * fs)
            seg = template[:min(len(template), n - i)]
            ecg[i:i + len(seg)] += seg
            beat_t += 60.0 / hr[i] * (1 + rng.normal(0, 0.02))
            k += 1
        ecg += rng.normal(0, 0.02, n)
        # EDA : niveau tonique + SCR (plus grandes pour les images stressantes) + réponses spontanées
        tonic = np.where(t < 120, 4.0, np.where(t < 300, 5.2, 4.6)) + 0.002 * t
        tonic = pd.Series(tonic).rolling(fs * 20, min_periods=1, center=True).mean().to_numpy()
        eda = tonic.copy()

        def scr(at, amp):
            tt = t - at
            m = tt > 0
            eda[m] += amp * (1 - np.exp(-tt[m] / 0.75)) * np.exp(-tt[m] / 4.0) * 1.6
        for t0, c in zip(onsets, labels):
            if c == tr("stressante"):
                scr(t0 + rng.uniform(1.6, 2.6), rng.uniform(0.35, 0.7))
            elif rng.random() < 0.4:
                scr(t0 + rng.uniform(1.8, 3.0), rng.uniform(0.04, 0.12))
        for at in rng.uniform(5, dur - 5, 12):
            scr(at, rng.uniform(0.03, 0.1))
        eda += rng.normal(0, 0.004, n)
        rsp = nk.rsp_simulate(duration=dur, sampling_rate=fs, respiratory_rate=14, random_state=seed)[:n]
    event = np.array([""] * n, dtype=object)
    for at, lab in ((0.0, tr("repos")), (120.0, tr("tâche")), (300.0, tr("récupération"))):
        event[int(at * fs)] = lab
    for t0, c in zip(onsets, labels):
        event[int(t0 * fs)] = c
    df = pd.DataFrame({"time": np.round(t, 6), "EDA": np.round(eda, 4), "ECG": np.round(ecg, 4),
                       "RESP": np.round(rsp, 4), "event": event})
    df.to_csv(path, index=False)
    return path


def practice_settings():
    return {"channels": {"eda": "EDA", "ecg": "ECG", "ppg": None, "rsp": "RESP"}, "eda_unit": "µS",
            "scr_min": SCR_MIN, "extra_events": [], "video": None}
