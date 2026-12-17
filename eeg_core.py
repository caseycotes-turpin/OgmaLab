# -*- coding: utf-8 -*-
"""Moteur EEG d'OgmaLab (phase 3), fondé sur MNE-Python.

Aucun widget Qt ici : lecture des fichiers, chaîne de prétraitement rejouable (liste d'étapes JSON),
analyses (ERP, puissance par bande, temps-fréquence, ICA) qui renvoient des `quant_stats.Result`
affichés dans la visionneuse de résultats, avec leurs phrases d'interprétation et, au besoin,
un tableau de données à envoyer dans l'affichage des données (`Result.dataset`).
"""
from i18n import tr, trf  # noqa: E402,F401
import logging
import math
import os
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from quant_stats import (PALETTE, AnalysisError, Result, ap, fig_png, fint, fmt, fp, new_fig, q, sig,  # noqa: E402
                         size_d)

EXTENSIONS = {".edf": "EDF / EDF+", ".bdf": "BDF (BioSemi)", ".vhdr": tr("BrainVision"), ".set": "EEGLAB",
              ".fif": "FIF (MNE / Neuromag)", ".gdf": "GDF", ".cnt": tr("Neuroscan CNT")}
FILE_FILTER = (tr("Enregistrements EEG (") + " ".join(f"*{e}" for e in EXTENSIONS) + ")")
BANDS = [(tr("Delta"), 1.0, 4.0), (tr("Thêta"), 4.0, 8.0), (tr("Alpha"), 8.0, 13.0), (tr("Bêta"), 13.0, 30.0), (tr("Gamma"), 30.0, 45.0)]
UV = 1e6


def _mne():
    import mne
    mne.set_log_level("ERROR")
    return mne


# ====================================================================== lecture
def load_raw(path):
    """Lit un enregistrement (préchargé) et pose un montage standard 10-20 quand les noms le permettent."""
    mne = _mne()
    ext = os.path.splitext(path)[1].lower()
    if ext not in EXTENSIONS:
        raise AnalysisError(trf("Format non pris en charge : {0}. Formats acceptés : ", ext or tr("(sans extension)"))
                            + ", ".join(f"{v} ({k})" for k, v in EXTENSIONS.items()) + ".")
    if not os.path.exists(path):
        raise AnalysisError(trf("Fichier introuvable : {0}. A-t-il été déplacé ou renommé ?", path))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            raw = mne.io.read_raw(path, preload=True, verbose="ERROR")
        except Exception as e:
            raise AnalysisError(trf("Lecture impossible : {0}", e)) from e
    _guess_types(raw)
    if raw.get_montage() is None:
        try:
            montage = mne.channels.make_standard_montage("standard_1020")
            names = {n.lower() for n in montage.ch_names}
            if any(ch.lower() in names for ch in raw.ch_names):
                raw.set_montage(montage, match_case=False, on_missing="ignore")
        except (ValueError, RuntimeError) as exc:
            # Sans positions, les cartes topographiques et l'interpolation sont indisponibles ; le reste fonctionne.
            logging.getLogger("ogmalab").warning("Montage 10-20 non appliqué : %s", exc)
    return raw


def _guess_types(raw):
    mapping = {}
    for ch, kind in zip(raw.ch_names, raw.get_channel_types()):
        low = ch.lower()
        if kind == "eeg" and ("eog" in low or low in ("veog", "heog")):
            mapping[ch] = "eog"
        elif kind == "eeg" and ("ecg" in low or "ekg" in low):
            mapping[ch] = "ecg"
        elif kind == "eeg" and low in ("status", "trigger", "sti 014", "stim"):
            mapping[ch] = "stim"
    if mapping:
        raw.set_channel_types(mapping, on_unit_change="ignore")


def eeg_picks(raw, include_bads=False):
    mne = _mne()
    return mne.pick_types(raw.info, eeg=True, exclude=[] if include_bads else "bads")


def has_positions(raw):
    picks = eeg_picks(raw)
    if not len(picks):
        return False
    pos = np.array([raw.info["chs"][i]["loc"][:3] for i in picks])
    return bool(np.isfinite(pos).all() and (np.abs(pos).sum(axis=1) > 0).sum() >= 4)


# ====================================================================== chaîne de prétraitement
STEP_LABELS = {"filter": tr("Filtre"), "notch": tr("Filtre coupe-bande"), "reref": tr("Re-référencement"), "bads": tr("Canaux défectueux"),
               "resample": tr("Rééchantillonnage"), "ica": tr("Correction ICA"), "interpolate": tr("Interpolation des canaux défectueux")}


def describe_step(step):
    op = step["op"]
    if op == "filter":
        lo, hi = step.get("l_freq"), step.get("h_freq")
        if lo and hi:
            return trf("Filtre passe-bande {0} – {1} Hz", fmt(lo, 2), fmt(hi, 2))
        return trf("Filtre passe-haut {0} Hz", fmt(lo, 2)) if lo else trf("Filtre passe-bas {0} Hz", fmt(hi, 2))
    if op == "notch":
        return trf("Filtre coupe-bande {0} Hz (et harmoniques)", fmt(step['freq'], 0))
    if op == "reref":
        ref = step["ref"]
        return tr("Référence moyenne") if ref == "average" else tr("Référence : ") + ", ".join(ref)
    if op == "bads":
        return tr("Canaux défectueux : ") + (", ".join(step["chs"]) or tr("aucun"))
    if op == "interpolate":
        return tr("Interpolation des canaux défectueux")
    if op == "resample":
        return trf("Rééchantillonnage à {0} Hz", fmt(step['sfreq'], 0))
    if op == "ica":
        return tr("ICA : composantes retirées ") + (", ".join(f"ICA{c:03d}" for c in step["exclude"]) or tr("aucune"))
    return op


def apply_step(raw, step, work_dir=None):
    mne = _mne()
    op = step["op"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if op == "filter":
            lo, hi = step.get("l_freq"), step.get("h_freq")
            nyq = raw.info["sfreq"] / 2
            if hi and hi >= nyq:
                raise AnalysisError(trf("La fréquence haute ({0} Hz) doit être inférieure à la moitié de la fréquence d'échantillonnage ({1} Hz).", fmt(hi, 1), fmt(nyq, 1)))
            if lo and hi and lo >= hi:
                raise AnalysisError(tr("La fréquence basse doit être inférieure à la fréquence haute."))
            raw.filter(lo or None, hi or None, picks="data", verbose="ERROR")
        elif op == "notch":
            f0 = float(step["freq"])
            freqs = np.arange(f0, raw.info["sfreq"] / 2, f0)
            if not len(freqs):
                raise AnalysisError(tr("Fréquence du coupe-bande trop élevée pour cet enregistrement."))
            raw.notch_filter(freqs, picks="data", verbose="ERROR")
        elif op == "reref":
            ref = step["ref"]
            if ref != "average":
                missing = [c for c in ref if c not in raw.ch_names]
                if missing:
                    raise AnalysisError(tr("Électrode(s) de référence absente(s) : ") + ", ".join(missing))
            raw.set_eeg_reference("average" if ref == "average" else list(ref), projection=False, verbose="ERROR")
        elif op == "bads":
            raw.info["bads"] = [c for c in step["chs"] if c in raw.ch_names]
        elif op == "interpolate":
            if raw.info["bads"]:
                if not has_positions(raw):
                    raise AnalysisError(tr("L'interpolation exige les positions des électrodes (montage 10-20)."))
                raw.interpolate_bads(reset_bads=True, verbose="ERROR")
        elif op == "resample":
            raw.resample(float(step["sfreq"]), verbose="ERROR")
        elif op == "ica":
            path = step.get("file")
            if not path or not os.path.exists(path):
                raise AnalysisError(tr("Le fichier de la décomposition ICA est introuvable : relancez l'ICA."))
            ica = mne.preprocessing.read_ica(path, verbose="ERROR")
            ica.exclude = list(step["exclude"])
            ica.apply(raw, verbose="ERROR")
        else:
            raise AnalysisError(trf("Étape inconnue : {0}", op))
    return raw


def apply_pipeline(raw, steps, work_dir=None):
    for step in steps:
        apply_step(raw, step, work_dir)
    return raw


def load_processed(path, steps):
    return apply_pipeline(load_raw(path), steps)


# ====================================================================== événements
def get_events(raw):
    """(events, event_id) depuis un canal de déclenchement ou, à défaut, les annotations."""
    mne = _mne()
    stim = mne.pick_types(raw.info, stim=True)
    events, event_id = np.empty((0, 3), int), {}
    if len(stim):
        try:
            events = mne.find_events(raw, stim_channel=raw.ch_names[stim[0]], shortest_event=1, verbose="ERROR")
            event_id = {str(v): int(v) for v in sorted(set(events[:, 2]))}
        except ValueError:
            events = np.empty((0, 3), int)
    if not len(events) and len(raw.annotations):
        skip = ("bad", "edge", "boundary")
        descs = sorted({d for d in raw.annotations.description if not d.lower().startswith(skip)})
        if descs:
            events, event_id = mne.events_from_annotations(raw, event_id={d: i + 1 for i, d in enumerate(descs)},
                                                           verbose="ERROR")
    return events, event_id


def event_counts(raw):
    events, event_id = get_events(raw)
    return {name: int((events[:, 2] == code).sum()) for name, code in event_id.items()}


# ====================================================================== informations
def summary(raw, name, steps=()):
    r = Result(tr("EEG – Informations sur l'enregistrement"))
    r.heading(name)
    types = pd.Series(raw.get_channel_types()).value_counts()
    dur = raw.n_times / raw.info["sfreq"]
    rows = [[tr("Fichier"), os.path.basename(raw.filenames[0]) if raw.filenames and raw.filenames[0] else name],
            [tr("Fréquence d'échantillonnage"), f"{fmt(raw.info['sfreq'], 1)} Hz"],
            [tr("Durée"), f"{int(dur // 60)} min {fmt(dur % 60, 1)} s"],
            [tr("Canaux"), ", ".join(f"{n} {t.upper()}" for t, n in types.items())],
            [tr("Canaux défectueux"), ", ".join(raw.info["bads"]) or tr("aucun")],
            [tr("Positions des électrodes"), tr("oui (montage 10-20)") if has_positions(raw) else tr("non")],
            [tr("Filtre matériel"), trf("{0} – {1} Hz", fmt(raw.info['highpass'], 2), fmt(raw.info['lowpass'], 1))]]
    r.table(tr("Enregistrement"), ["", tr("Valeur")], rows)
    counts = event_counts(raw)
    if counts:
        r.table(tr("Événements"), [tr("Événement"), "N"], [[k, fint(v)] for k, v in counts.items()])
    r.table(tr("Prétraitement appliqué"), [tr("Étape"), tr("Opération")],
            [[str(i + 1), describe_step(s)] for i, s in enumerate(steps)] or [["–", tr("aucun (signal brut)")]])
    picks = eeg_picks(raw)
    if len(picks):
        data = raw.get_data(picks=picks) * UV
        sd = data.std(axis=1)
        flat = [raw.ch_names[p] for p, s in zip(picks, sd) if s < 0.5]
        med = np.median(sd)
        noisy = [raw.ch_names[p] for p, s in zip(picks, sd) if s > 2.5 * med and s > 5]
        r.interp(trf("Enregistrement de {0} électrodes EEG à {1} Hz pendant {2} min", len(picks), fmt(raw.info['sfreq'], 0), fmt(dur / 60, 1)) + (trf(", avec {0} événements (", sum(counts.values()))
                                               + ", ".join(trf("{0} : {1}", k, v) for k, v in counts.items()) + ")."
                                               if counts else tr(", sans événement repéré.")))
        if flat:
            r.interp(tr("Canal(aux) presque plat(s) : ") + ", ".join(flat) + tr(". Vérifiez le contact de l'électrode et marquez-le comme défectueux."), "warn")
        if noisy:
            r.interp(tr("Canal(aux) beaucoup plus bruité(s) que les autres : ") + ", ".join(noisy) + tr(". Regardez le signal et, si besoin, marquez-le(s) comme défectueux puis interpolez."), "warn")
        if not steps:
            r.interp(tr("Aucun prétraitement : en général on applique au minimum un filtre passe-bande (par ex. 0,1 – 40 Hz pour les ERP, 1 – 45 Hz pour l'analyse fréquentielle) et une re-référence."), "warn")
        if not has_positions(raw):
            r.interp(tr("Les électrodes n'ont pas de position : les cartes topographiques et l'interpolation ne seront pas disponibles (noms non conformes au système 10-20)."), "warn")
    r.interp(tr("Le prétraitement EEG enlève ce qui n'est pas cérébral : dérives lentes et bruit électrique (filtres), électrodes défectueuses (marquage, interpolation), clignements et mouvements oculaires (ICA). Chaque étape est enregistrée et rejouée dans l'ordre à partir du fichier d'origine, qui n'est jamais modifié."),
             "learn")
    return r


# ====================================================================== tracés communs
def _topomap(ax, values, info, vlim=None, cmap="RdBu_r", names=False):
    mne = _mne()
    im, _ = mne.viz.plot_topomap(values, info, axes=ax, show=False, cmap=cmap, vlim=vlim or (None, None),
                                 contours=4, sensors=True, names=info.ch_names if names else None)
    return im


def _eeg_info(raw_or_epochs, picks):
    mne = _mne()
    return mne.pick_info(raw_or_epochs.info, picks)


# ====================================================================== ERP
def erp(raw, name, conditions, tmin=-0.2, tmax=0.8, baseline=True, reject_uv=100.0, channels=(), window=(0.25, 0.5),
        topo=True, steps=()):
    mne = _mne()
    events, event_id = get_events(raw)
    if not event_id:
        raise AnalysisError(tr("Aucun événement dans cet enregistrement : les ERP exigent des marqueurs (canal de déclenchement ou annotations)."))
    conditions = [c for c in conditions if c in event_id] or list(event_id)
    if tmin >= tmax:
        raise AnalysisError(tr("Le début de l'époque doit précéder la fin."))
    picks = eeg_picks(raw)
    if not len(picks):
        raise AnalysisError(tr("Aucune électrode EEG utilisable."))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ep = mne.Epochs(raw, events, {c: event_id[c] for c in conditions}, tmin=tmin, tmax=tmax,
                        baseline=(None, 0) if baseline and tmin < 0 else None, picks=picks,
                        reject={"eeg": reject_uv / UV} if reject_uv else None, preload=True, verbose="ERROR")
    r = Result(tr("EEG – Potentiels évoqués (ERP)"))
    r.heading(name)
    total = {c: int((events[:, 2] == event_id[c]).sum()) for c in conditions}
    kept = {c: len(ep[c]) for c in conditions}
    r.table(tr("Époques"), [tr("Condition"), tr("Essais"), tr("Conservés"), tr("Rejetés"), tr("% rejetés")],
            [[c, fint(total[c]), fint(kept[c]), fint(total[c] - kept[c]),
              fmt(100 * (total[c] - kept[c]) / total[c] if total[c] else np.nan, 1)] for c in conditions],
            [trf("Époques de {0} à {1} ms", fmt(tmin * 1000, 0), fmt(tmax * 1000, 0)) +
             (tr(", correction de ligne de base sur la période pré-stimulus") if baseline and tmin < 0 else "") +
             (trf(", rejet si amplitude crête à crête > {0} µV.", fmt(reject_uv, 0)) if reject_uv else ".")])
    if min(kept.values()) == 0:
        raise AnalysisError(tr("Toutes les époques d'une condition ont été rejetées : augmentez le seuil de rejet ou nettoyez le signal (filtre, ICA)."))
    chans = [c for c in channels if c in ep.ch_names] or [ep.ch_names[int(np.argmax(
        np.abs(ep.average().data).max(axis=1)))]]
    ev = {c: ep[c].average() for c in conditions}
    times = ep.times
    w0, w1 = window
    wmask = (times >= w0) & (times <= w1)
    if not wmask.any():
        raise AnalysisError(tr("La fenêtre de mesure est hors de l'époque."))
    rows, peaks = [], {}
    for ch in chans:
        ci = ep.ch_names.index(ch)
        for c in conditions:
            y = ev[c].data[ci] * UV
            seg = y[wmask]
            k = int(np.argmax(np.abs(seg)))
            lat = times[wmask][k]
            peaks[(ch, c)] = (seg[k], lat, seg.mean())
            rows.append([ch, c, fmt(seg.mean(), 2), fmt(seg[k], 2), fmt(lat * 1000, 0)])
    r.table(trf("Mesures dans la fenêtre {0} – {1} ms", fmt(w0 * 1000, 0), fmt(w1 * 1000, 0)),
            [tr("Électrode"), tr("Condition"), tr("Amplitude moyenne (µV)"), tr("Pic (µV)"), tr("Latence du pic (ms)")], rows,
            [tr("Le pic est la valeur d'amplitude absolue maximale dans la fenêtre.")])
    fig, axes = plt.subplots(len(chans), 1, figsize=(6.8, 2.6 * len(chans)), squeeze=False)
    for i, ch in enumerate(chans):
        ax = axes[i, 0]
        ci = ep.ch_names.index(ch)
        for j, c in enumerate(conditions):
            data = ep[c].get_data()[:, ci, :] * UV
            m = data.mean(axis=0)
            se = data.std(axis=0, ddof=1) / math.sqrt(len(data)) if len(data) > 1 else np.zeros_like(m)
            ax.plot(times * 1000, m, color=PALETTE[j % len(PALETTE)], label=f"{c} (n = {len(data)})")
            ax.fill_between(times * 1000, m - 1.96 * se, m + 1.96 * se, color=PALETTE[j % len(PALETTE)], alpha=0.15)
        ax.axvline(0, color="black", lw=0.8)
        ax.axhline(0, color="black", lw=0.5)
        ax.axvspan(w0 * 1000, w1 * 1000, color="#999999", alpha=0.12)
        ax.set_title(ch, fontsize=10)
        ax.set_ylabel("µV")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=False, fontsize=8)
    axes[-1, 0].set_xlabel(tr("Temps (ms)"))
    r.image(fig_png(fig), tr("Potentiels évoqués moyens (bande = IC à 95 %, zone grise = fenêtre de mesure)"))
    can_topo = topo and has_positions(raw)
    if can_topo:
        info = ep.info
        fig, axes = plt.subplots(1, len(conditions), figsize=(2.6 * len(conditions) + 0.8, 2.8), squeeze=False)
        vals = [ev[c].data[:, wmask].mean(axis=1) * UV for c in conditions]
        lim = max(np.abs(v).max() for v in vals)
        for j, c in enumerate(conditions):
            im = _topomap(axes[0, j], vals[j], info, (-lim, lim))
            axes[0, j].set_title(c, fontsize=10)
        fig.colorbar(im, ax=axes[0, :].tolist(), shrink=0.7, label="µV")
        buf = fig_png_no_tight(fig)
        r.image(buf, trf("Cartes topographiques de l'amplitude moyenne {0} – {1} ms", fmt(w0 * 1000, 0), fmt(w1 * 1000, 0)))
    test, others = None, []
    if len(conditions) >= 2:
        a, b = conditions[0], conditions[1]
        trows, tests = [], []
        for chn in chans:
            ci = ep.ch_names.index(chn)
            xa = ep[a].get_data()[:, ci, wmask].mean(axis=1) * UV
            xb = ep[b].get_data()[:, ci, wmask].mean(axis=1) * UV
            if len(xa) < 2 or len(xb) < 2:
                continue
            t, p = stats.ttest_ind(xa, xb, equal_var=False)
            sp = math.sqrt(((len(xa) - 1) * xa.var(ddof=1) + (len(xb) - 1) * xb.var(ddof=1)) / (len(xa) + len(xb) - 2))
            d = (xa.mean() - xb.mean()) / sp if sp else np.nan
            va, vb = xa.var(ddof=1) / len(xa), xb.var(ddof=1) / len(xb)
            df_w = (va + vb) ** 2 / (va ** 2 / (len(xa) - 1) + vb ** 2 / (len(xb) - 1))
            tests.append((a, b, chn, xa.mean(), xb.mean(), t, df_w, p, d))
            trows.append([chn, f"{a} – {b}", fmt(xa.mean(), 2), fmt(xb.mean(), 2), fmt(t, 3), fmt(df_w, 1), fp(p),
                          fmt(d, 2)])
        if tests:
            r.table(tr("Comparaison essai par essai"),
                    [tr("Électrode"), tr("Contraste"), tr("Moyenne 1 (µV)"), tr("Moyenne 2 (µV)"), tr("t de Welch"), tr("ddl"), tr("Sig."),
                     tr("d de Cohen")], trows,
                    [tr("Test sur les amplitudes moyennes de chaque essai, chez ce participant. Pour un groupe de participants, envoyez les moyennes de chacun dans l'affichage des données et utilisez un test apparié ou une ANOVA à mesures répétées.")])
            k = int(np.argmax([abs(x[5]) for x in tests]))
            test, others = tests[k], tests[:k] + tests[k + 1:]
            chans = [test[2]] + [c for c in chans if c != test[2]]
    # tableau essai par essai pour l'affichage des données
    rec = []
    for c in conditions:
        data = ep[c].get_data()[:, :, wmask].mean(axis=2) * UV
        for k in range(len(data)):
            row = {"enregistrement": name, "condition": c, "essai": k + 1}
            for ch in chans:
                row[f"amp_{_safe(ch)}"] = float(data[k, ep.ch_names.index(ch)])
            rec.append(row)
    r.dataset = (trf("ERP – {0}", name), pd.DataFrame(rec),
                 {f"amp_{_safe(ch)}": trf("Amplitude moyenne {0} {1}-{2} ms (µV)", ch, fmt(w0 * 1000, 0), fmt(w1 * 1000, 0))
                  for ch in chans} | {"condition": tr("Condition"), "essai": tr("Numéro d'essai"),
                                      "enregistrement": tr("Enregistrement")})
    _interp_erp(r, conditions, total, kept, chans, peaks, window, test, can_topo, reject_uv, steps, others)
    return r


def fig_png_no_tight(fig):
    import io
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def _safe(name):
    out = "".join(ch if ch.isalnum() else "_" for ch in name)
    return out if out[:1].isalpha() else "c" + out


def _interp_erp(r, conditions, total, kept, chans, peaks, window, test, can_topo, reject_uv, steps, others=()):
    w0, w1 = window
    for c in conditions:
        rej = total[c] - kept[c]
        if total[c] and rej / total[c] > 0.25:
            r.interp(trf("{0} : {1} essais rejetés sur {2} ({3} %). Plus d'un quart des essais perdus : nettoyez le signal (ICA pour les clignements) ou relevez le seuil de rejet.", q(c), rej, total[c], fmt(100 * rej / total[c], 0)),
                     "warn")
        if kept[c] < 30:
            r.interp(trf("{0} : seulement {1} essais conservés ; un ERP fiable demande souvent 30 essais ou plus (selon la composante).", q(c), kept[c]), "warn")
    ch = chans[0]
    for c in conditions:
        pk, lat, mean = peaks[(ch, c)]
        r.interp(trf("À {0}, condition {1} : amplitude moyenne de {2} µV entre {3} et {4} ms, pic de {5} µV à {6} ms.", ch, q(c), fmt(mean, 2), fmt(w0 * 1000, 0), fmt(w1 * 1000, 0), fmt(pk, 2), fmt(lat * 1000, 0)), "detail")
    for a, b, chn, ma, mb, t, dfw, p, d in others:
        r.interp(trf("À {0} : {1} = {2} µV, {3} = {4} µV (*t*({5}) = {6}, {7}).", chn, q(a), fmt(ma, 2), q(b), fmt(mb, 2),
                     fmt(dfw, 1), fmt(t, 2), ap(p)), "detail")
    if test:
        a, b, chn, ma, mb, t, dfw, p, d = test
        if sig(p):
            hi, lo, mh, ml = (a, b, ma, mb) if ma > mb else (b, a, mb, ma)
            r.interp(trf("À {0}, l'amplitude moyenne est plus positive pour {1} ({2} µV) que pour {3} ({4} µV) : *t*({5}) = {6}, {7}, *d* = {8} (effet {9}).", chn, q(hi), fmt(mh, 2), q(lo), fmt(ml, 2), fmt(dfw, 1), fmt(t, 2), ap(p), fmt(abs(d), 2), size_d(d)))
        else:
            r.interp(trf("Pas de différence significative entre {0} et {1} à {2} dans cette fenêtre (*t*({3}) = {4}, {5}).", q(a), q(b), chn, fmt(dfw, 1), fmt(t, 2), ap(p)))
        if sig(p) and 0.25 <= w0 and w1 <= 0.7 and chn.lower() in ("pz", "cpz", "cz", "p3", "p4", "poz"):
            r.interp(tr("Une positivité plus grande entre 250 et 700 ms sur les électrodes centro-pariétales pour les stimuli rares ou cibles est la signature classique de la P300 (P3b)."), "detail")
        r.interp(tr("Ce test compare les essais d'un seul participant : il ne permet pas de généraliser à une population. Pour un groupe, envoyez les amplitudes moyennes de chaque participant dans l'affichage des données."), "warn")
    if not any(s["op"] == "filter" for s in steps):
        r.interp(tr("Signal non filtré : les dérives lentes et le bruit de haute fréquence déforment les ERP (filtre 0,1 – 30 ou 40 Hz conseillé)."), "warn")
    if not can_topo:
        r.interp(tr("Pas de carte topographique (positions des électrodes inconnues)."), "detail")
    apa = (trf("Les époques ({0}) ont été moyennées avec correction de ligne de base", ', '.join(trf("{0} : {1} essais conservés sur {2}", c, kept[c], total[c]) for c in conditions)) + (trf(" après rejet des essais dépassant {0} µV", fmt(reject_uv, 0))
                                                             if reject_uv else "") +
           trf(". L'amplitude moyenne a été mesurée entre {0} et {1} ms à {2}", fmt(w0 * 1000, 0), fmt(w1 * 1000, 0), ch))
    if test:
        a, b, chn, ma, mb, t, dfw, p, d = test
        apa += (trf(" ; elle différait entre {0} (*M* = {1} µV) et {2} (*M* = {3} µV), *t*({4}) = {5}, {6}, *d* = {7}.", a, fmt(ma, 2), b, fmt(mb, 2), fmt(dfw, 1), fmt(t, 2), ap(p), fmt(d, 2)) if sig(p) else
                trf(" ; elle ne différait pas significativement entre {0} et {1}, *t*({2}) = {3}, {4}.", a, b, fmt(dfw, 1), fmt(t, 2), ap(p)))
    else:
        apa += "."
    r.interp(apa, "apa")
    r.interp(tr("Un potentiel évoqué (ERP) est la moyenne de nombreux essais alignés sur un événement : l'activité non liée à l'événement s'annule et il reste la réponse cérébrale (P1, N1, P300, N400…). On décrit une composante par son amplitude (en µV, de préférence moyenne sur une fenêtre choisie à l'avance) et sa latence, à une électrode ou une région d'intérêt."), "learn")


# ====================================================================== puissance spectrale
def band_power(raw, name, fmin=1.0, fmax=45.0, bands=None, relative=True, channels=(), by_condition=False,
               tmin=0.0, tmax=1.0, steps=()):
    bands = bands or BANDS
    picks = eeg_picks(raw)
    if not len(picks):
        raise AnalysisError(tr("Aucune électrode EEG utilisable."))
    if fmax >= raw.info["sfreq"] / 2:
        fmax = raw.info["sfreq"] / 2 - 1
    bands = [(b, lo, min(hi, fmax)) for b, lo, hi in bands if lo < fmax]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        spec = raw.compute_psd(method="welch", fmin=fmin, fmax=fmax, picks=picks, n_fft=int(raw.info["sfreq"] * 2),
                               verbose="ERROR")
    psd, freqs = spec.get_data(return_freqs=True)
    names = [raw.ch_names[p] for p in picks]
    r = Result(tr("EEG – Puissance par bande de fréquences"))
    r.heading(name)
    df_ = np.diff(freqs).mean()
    total = psd.sum(axis=1) * df_
    bp = {}
    for b, lo, hi in bands:
        m = (freqs >= lo) & (freqs < hi)
        bp[b] = psd[:, m].sum(axis=1) * df_
    unit = "%" if relative else "µV²"
    val = {b: (100 * bp[b] / total if relative else bp[b] * UV ** 2) for b in bp}
    rows = [[ch] + [fmt(val[b][i], 2) for b in bp] for i, ch in enumerate(names)]
    r.table(trf("Puissance par bande ({0})", tr("relative, % de la puissance totale") if relative else tr("absolue, µV²")),
            [tr("Électrode")] + [trf("{0} ({1}–{2} Hz)", b, fmt(lo, 0), fmt(hi, 0)) for b, lo, hi in bands], rows,
            [trf("Méthode de Welch, fenêtres de 2 s, {0} – {1} Hz.", fmt(fmin, 0), fmt(fmax, 0))])
    fig, ax = new_fig(6.8, 4.0)
    db = 10 * np.log10(psd * UV ** 2)
    for i in range(len(names)):
        ax.plot(freqs, db[i], color="#AAAAAA", lw=0.6)
    ax.plot(freqs, db.mean(axis=0), color=PALETTE[0], lw=2, label=tr("Moyenne des électrodes"))
    for j, (b, lo, hi) in enumerate(bands):
        ax.axvspan(lo, hi, color=PALETTE[j % len(PALETTE)], alpha=0.07)
        ax.text((lo + hi) / 2, ax.get_ylim()[1], b, ha="center", va="top", fontsize=8)
    ax.set_xlabel(tr("Fréquence (Hz)"))
    ax.set_ylabel(tr("Densité spectrale (dB µV²/Hz)"))
    ax.legend(frameon=False)
    r.image(fig_png(fig), tr("Spectre de puissance (gris : chaque électrode)"))
    if has_positions(raw):
        info = _eeg_info(raw, picks)
        fig, axes = plt.subplots(1, len(bands), figsize=(2.3 * len(bands) + 0.5, 2.7), squeeze=False)
        for j, (b, lo, hi) in enumerate(bands):
            im = _topomap(axes[0, j], val[b], info, cmap="viridis")
            axes[0, j].set_title(b, fontsize=10)
            fig.colorbar(im, ax=axes[0, j], shrink=0.6, label=unit)
        r.image(fig_png_no_tight(fig), tr("Cartes topographiques de la puissance par bande"))
    peak_alpha = None
    am = (freqs >= 7) & (freqs <= 14)
    if am.any():
        post = [i for i, ch in enumerate(names) if ch.upper().startswith(("O", "P"))] or list(range(len(names)))
        spec_post = psd[post][:, am].mean(axis=0)
        peak_alpha = float(freqs[am][int(np.argmax(spec_post))])
    cond_rows, cond_test = [], None
    data_rows = [{"enregistrement": name, "electrode": ch} | {f"{_safe(b).lower()}": float(val[b][i]) for b in bp}
                 for i, ch in enumerate(names)]
    dataset_name = trf("Puissance spectrale – {0}", name)
    if by_condition:
        cond_rows, cond_test, data_rows = _band_by_condition(raw, name, picks, names, bands, relative, channels, tmin,
                                                             tmax, fmin, fmax)
        if cond_rows:
            r.table(trf("Puissance par condition ({0})", ', '.join(c for c in channels if c in names) or tr("toutes électrodes")),
                    [tr("Condition"), tr("Essais")] + [b for b, _, _ in bands], cond_rows,
                    [trf("Puissance calculée sur chaque essai de {0} à {1} s après l'événement (périodogramme multi-fenêtres), puis moyennée.", fmt(tmin, 2), fmt(tmax, 2))])
            dataset_name = trf("Puissance par essai – {0}", name)
    r.dataset = (dataset_name, pd.DataFrame(data_rows),
                 {f"{_safe(b).lower()}": trf("Puissance {0} ({1})", b, unit) for b, _, _ in bands} |
                 {"electrode": tr("Électrode"), "enregistrement": tr("Enregistrement"), "condition": tr("Condition"),
                  "essai": tr("Numéro d'essai")})
    _interp_band(r, names, bands, val, relative, peak_alpha, cond_test, steps)
    return r


def _band_by_condition(raw, name, picks, names, bands, relative, channels, tmin, tmax, fmin, fmax):
    mne = _mne()
    events, event_id = get_events(raw)
    if not event_id:
        raise AnalysisError(tr("Aucun événement : la puissance par condition exige des marqueurs."))
    sel = [names.index(c) for c in channels if c in names] or list(range(len(names)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ep = mne.Epochs(raw, events, event_id, tmin=tmin, tmax=tmax, baseline=None, picks=picks, preload=True,
                        verbose="ERROR")
        sp = ep.compute_psd(method="multitaper", fmin=fmin, fmax=fmax, verbose="ERROR")
    psd, freqs = sp.get_data(return_freqs=True)   # essais × canaux × fréquences
    df_ = np.diff(freqs).mean() if len(freqs) > 1 else 1.0
    tot = psd.sum(axis=2) * df_
    codes = ep.events[:, 2]
    inv = {v: k for k, v in ep.event_id.items()}
    per = {}
    for b, lo, hi in bands:
        m = (freqs >= lo) & (freqs < hi)
        p = psd[:, :, m].sum(axis=2) * df_
        per[b] = (100 * p / tot if relative else p * UV ** 2)[:, sel].mean(axis=1)
    rows, data_rows = [], []
    conds = list(ep.event_id)
    for c in conds:
        m = codes == ep.event_id[c]
        rows.append([c, fint(m.sum())] + [fmt(per[b][m].mean(), 2) for b, _, _ in bands])
    for k in range(len(codes)):
        data_rows.append({"enregistrement": name, "condition": inv[codes[k]], "essai": k + 1} |
                         {f"{_safe(b).lower()}": float(per[b][k]) for b, _, _ in bands})
    test = None
    if len(conds) >= 2 and tr("Alpha") in per:
        a, b2 = conds[0], conds[1]
        xa, xb = per[tr("Alpha")][codes == ep.event_id[a]], per[tr("Alpha")][codes == ep.event_id[b2]]
        if len(xa) > 1 and len(xb) > 1:
            t, p = stats.ttest_ind(xa, xb, equal_var=False)
            test = (a, b2, xa.mean(), xb.mean(), t, p)
    return rows, test, data_rows


def _interp_band(r, names, bands, val, relative, peak_alpha, cond_test, steps):
    unit = " %" if relative else " µV²"
    mean = {b: float(np.mean(val[b])) for b, _, _ in bands}
    top = max(mean, key=mean.get)
    r.interp(trf("Sur l'ensemble des électrodes, la bande la plus puissante est {0} ({1}{2}", q(top), fmt(mean[top], 1), unit)
             + (tr(" de la puissance totale") if relative else "") + ").")
    if tr("Alpha") in val:
        a = val[tr("Alpha")]
        imax = int(np.argmax(a))
        post = [i for i, ch in enumerate(names) if ch.upper().startswith(("O", "P"))]
        ant = [i for i, ch in enumerate(names) if ch.upper().startswith(("F", "AF", "FP"))]
        txt = trf("L'alpha est maximal à {0} ({1}{2})", names[imax], fmt(a[imax], 1), unit)
        if post and ant and np.mean(a[post]) > 1.2 * np.mean(a[ant]):
            txt += tr(" ; il domine sur les régions postérieures, ce qui est typique d'un état de repos éveillé, surtout les yeux fermés")
        r.interp(txt + ".")
    if peak_alpha:
        r.interp(trf("Fréquence du pic alpha (électrodes postérieures) : {0} Hz (valeurs habituelles chez l'adulte : 8 à 12 Hz).", fmt(peak_alpha, 1)), "detail")
    if cond_test:
        a, b, ma, mb, t, p = cond_test
        r.interp(trf("Puissance alpha : {0} = {1}{2}, {3} = {4}{5} ({6} entre essais, *t* de Welch = {7}, {8}).", q(a), fmt(ma, 2), unit, q(b), fmt(mb, 2), unit, tr("différence significative") if sig(p) else tr("pas de différence significative"), fmt(t, 2), ap(p)))
    if tr("Gamma") in mean and mean[tr("Gamma")] > mean.get(tr("Bêta"), 0):
        r.interp(tr("Puissance gamma supérieure au bêta : probable contamination musculaire (mâchoire, front) ou bruit électrique ; vérifiez le signal avant d'interpréter le gamma."), "warn")
    if not any(s["op"] in ("filter", "notch") for s in steps):
        r.interp(tr("Signal non filtré : un pic à 50 ou 60 Hz (secteur) ou des dérives lentes peuvent fausser la puissance relative."), "warn")
    r.interp(trf("La puissance spectrale a été estimée par la méthode de Welch (fenêtres de 2 s) sur {0} électrodes ; la puissance {1} a été calculée pour les bandes ", len(names), tr("relative") if relative else tr("absolue"))
             + ", ".join(f"{b} ({fmt(lo, 0)}–{fmt(hi, 0)} Hz)" for b, lo, hi in bands) + ".", "apa")
    r.interp(tr("Le spectre décompose le signal en fréquences. On résume par bandes : delta (sommeil profond), thêta (mémoire, somnolence), alpha (repos, yeux fermés, inhibition), bêta (activité, motricité), gamma (traitement local, souvent contaminé par les muscles). La puissance relative (% du total) réduit les différences individuelles d'amplitude."), "learn")


# ====================================================================== temps-fréquence
def time_frequency(raw, name, conditions, channel, fmin=4.0, fmax=30.0, tmin=-0.5, tmax=1.0, baseline_mode=tr("Log-ratio"),
                   steps=()):
    mne = _mne()
    events, event_id = get_events(raw)
    if not event_id:
        raise AnalysisError(tr("Aucun événement : l'analyse temps-fréquence exige des marqueurs."))
    conditions = [c for c in conditions if c in event_id] or list(event_id)[:2]
    if channel not in raw.ch_names:
        raise AnalysisError(tr("Choisissez une électrode."))
    if fmax >= raw.info["sfreq"] / 2:
        raise AnalysisError(tr("La fréquence maximale dépasse la moitié de la fréquence d'échantillonnage."))
    pad = 0.5
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ep = mne.Epochs(raw, events, {c: event_id[c] for c in conditions}, tmin=tmin - pad, tmax=tmax + pad,
                        baseline=None, picks=[channel], preload=True, verbose="ERROR")
    freqs = np.arange(fmin, fmax + 0.5, 1.0)
    n_cycles = np.clip(freqs / 2.0, 3, None)
    mode = {tr("Log-ratio"): "logratio", tr("Pourcentage"): "percent", tr("Score Z"): "zscore", tr("Aucune"): None}[baseline_mode]
    r = Result(tr("EEG – Temps-fréquence"))
    r.heading(f"{name} – {channel}")
    fig, axes = plt.subplots(1, len(conditions), figsize=(3.4 * len(conditions) + 0.6, 3.4), squeeze=False)
    summ = {}
    tfrs = {}
    for j, c in enumerate(conditions):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tfr = ep[c].compute_tfr(method="morlet", freqs=freqs, n_cycles=n_cycles, return_itc=False, average=True,
                                    verbose="ERROR")
            tfr.crop(tmin, tmax)
            if mode and tmin < 0:
                tfr.apply_baseline((tmin, 0), mode=mode, verbose="ERROR")
        tfrs[c] = tfr
        d = tfr.data[0]
        if not mode:
            d = 10 * np.log10(d * UV ** 2)
        summ[c] = d
    lim = max(np.nanmax(np.abs(d)) for d in summ.values())
    for j, c in enumerate(conditions):
        d, times = summ[c], tfrs[c].times
        ax = axes[0, j]
        im = ax.imshow(d, aspect="auto", origin="lower", extent=[times[0] * 1000, times[-1] * 1000, freqs[0], freqs[-1]],
                       cmap="RdBu_r" if mode else "viridis", vmin=-lim if mode else None, vmax=lim if mode else None)
        ax.axvline(0, color="black", lw=0.8)
        ax.set_title(f"{c} (n = {len(ep[c])})", fontsize=10)
        ax.set_xlabel(tr("Temps (ms)"))
        if j == 0:
            ax.set_ylabel(tr("Fréquence (Hz)"))
    unit = {"logratio": tr("log10(puissance / ligne de base)"), "percent": tr("% de changement"), "zscore": "score Z",
            None: "dB"}[mode]
    fig.colorbar(im, ax=axes[0, :].tolist(), shrink=0.8, label=unit)
    r.image(fig_png_no_tight(fig), trf("Puissance temps-fréquence à {0} (ondelettes de Morlet)", channel))
    rows = []
    post_mask = tfrs[conditions[0]].times > 0
    for c in conditions:
        d = summ[c]
        for b, lo, hi in BANDS:
            fm = (freqs >= lo) & (freqs < hi)
            if fm.any() and post_mask.any():
                rows.append([c, b, fmt(d[fm][:, post_mask].mean(), 3)])
    r.table(tr("Changement moyen après l'événement"), [tr("Condition"), tr("Bande"), trf("Valeur moyenne ({0})", unit)], rows,
            [tr("Moyenne sur toute la période après 0 ms.")])
    _interp_tfr(r, conditions, summ, freqs, tfrs, channel, mode, unit, fmin, fmax)
    return r


def _interp_tfr(r, conditions, summ, freqs, tfrs, channel, mode, unit, fmin, fmax):
    if mode:
        for c in conditions:
            d = summ[c]
            times = tfrs[c].times
            post = times > 0
            if not post.any():
                continue
            sub = d[:, post]
            i_min = np.unravel_index(np.argmin(sub), sub.shape)
            i_max = np.unravel_index(np.argmax(sub), sub.shape)
            r.interp(trf("{0} à {1} : diminution maximale à {2} Hz vers {3} ms ({4}), augmentation maximale à {5} Hz vers {6} ms ({7}).", q(c), channel, fmt(freqs[i_min[0]], 0), fmt(times[post][i_min[1]] * 1000, 0), fmt(sub[i_min], 2), fmt(freqs[i_max[0]], 0), fmt(times[post][i_max[1]] * 1000, 0), fmt(sub[i_max], 2)))
        r.interp(tr("Une diminution (bleu) est une désynchronisation liée à l'événement (ERD), fréquente en alpha et bêta lors de l'attention ou du mouvement ; une augmentation (rouge) est une synchronisation (ERS)."),
                 "detail")
    else:
        r.interp(tr("Sans correction de ligne de base, la carte montre surtout le spectre de fond (forte puissance aux basses fréquences) : choisissez « Log-ratio » pour voir les changements liés à l'événement."), "warn")
    if fmin < 4:
        r.interp(tr("Aux fréquences très basses, les ondelettes sont longues : la résolution temporelle est faible et les bords de l'époque sont moins fiables."), "warn")
    r.interp(trf("Une analyse temps-fréquence par ondelettes de Morlet ({0}–{1} Hz, nombre de cycles = f/2) a été réalisée à {2}", fmt(fmin, 0), fmt(fmax, 0), channel) + (trf(", exprimée en {0} par rapport à la ligne de base pré-stimulus.", unit) if mode else "."), "apa")
    r.interp(tr("L'analyse temps-fréquence montre comment la puissance de chaque fréquence évolue autour d'un événement. Contrairement à l'ERP, elle capte aussi l'activité induite, non alignée en phase d'un essai à l'autre."),
             "learn")


# ====================================================================== ICA
def fit_ica(raw, name, n_components=15, eog_channels=(), method=tr("FastICA"), seed=97, out_path=None):
    """Décompose le signal (copie filtrée à 1 Hz) et propose les composantes oculaires à retirer."""
    mne = _mne()
    picks = eeg_picks(raw)
    if len(picks) < 4:
        raise AnalysisError(tr("L'ICA exige au moins 4 électrodes EEG."))
    rank = len(picks) - (1 if raw.info.get("custom_ref_applied") else 0)
    n_components = int(min(n_components, rank, len(picks)))
    tmp = raw.copy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if tmp.info["highpass"] < 1.0:
            tmp.filter(1.0, None, picks="data", verbose="ERROR")
        meth = {tr("FastICA"): "fastica", tr("Infomax"): "infomax"}[method]
        ica = mne.preprocessing.ICA(n_components=n_components, method=meth, random_state=seed, max_iter="auto",
                                    verbose="ERROR")
        ica.fit(tmp, picks=picks, verbose="ERROR")
    eogs = [c for c in eog_channels if c in raw.ch_names]
    if not eogs:
        eogs = [raw.ch_names[i] for i in mne.pick_types(raw.info, eog=True)]
    proxy = False
    if not eogs:
        eogs = [c for c in raw.ch_names if c.lower() in ("fp1", "fp2", "fpz", "af7", "af8")][:2]
        proxy = True
    scores_map, suggested = {}, []
    if eogs:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                idx, scores = ica.find_bads_eog(tmp, ch_name=eogs, threshold=3.0, verbose="ERROR")
            except (RuntimeError, ValueError):
                idx, scores = [], []
        suggested = sorted(int(i) for i in idx)
        sc = np.atleast_2d(np.asarray(scores))
        if sc.size:
            best = np.abs(sc).max(axis=0)
            scores_map = {i: float(best[i]) for i in range(len(best))}
    if out_path:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        ica.save(out_path, overwrite=True, verbose="ERROR")
    src = ica.get_sources(tmp).get_data()
    r = Result(tr("EEG – Analyse en composantes indépendantes (ICA)"))
    r.heading(name)
    rows = []
    for i in range(ica.n_components_):
        rows.append([trf("ICA{0:03d}", i), fmt(scores_map.get(i, np.nan), 3), tr("oui") if i in suggested else ""])
    r.table(tr("Composantes"), [tr("Composante"), tr("Corrélation max. avec l'EOG"), tr("Retrait proposé")], rows,
            [trf("{0} composantes ({1}, graine {2}), estimées sur une copie filtrée à 1 Hz ; ", ica.n_components_, method, seed)
             + (trf("détection oculaire par corrélation avec {0}", ', '.join(eogs)) + (tr(" (électrodes frontales utilisées faute de canal EOG)") if proxy else "")
                + "." if eogs else tr("aucun canal EOG ni électrode frontale : pas de détection automatique."))])
    if has_positions(raw):
        comps = ica.get_components()
        n = comps.shape[1]
        cols = 5
        rows_n = math.ceil(n / cols)
        fig, axes = plt.subplots(rows_n, cols, figsize=(2.0 * cols, 2.1 * rows_n), squeeze=False)
        info = _eeg_info(raw, picks)
        for i in range(rows_n * cols):
            ax = axes[i // cols, i % cols]
            if i < n:
                _topomap(ax, comps[:, i], info)
                ax.set_title(f"ICA{i:03d}" + (" ✕" if i in suggested else ""), fontsize=9,
                             color=PALETTE[3] if i in suggested else "black")
            else:
                ax.axis("off")
        r.image(fig_png_no_tight(fig), tr("Topographies des composantes (✕ = retrait proposé)"))
    fig, ax = new_fig(7.0, 0.35 * min(ica.n_components_, 15) + 1.2)
    sf = raw.info["sfreq"]
    seg = int(min(src.shape[1], sf * 10))
    t = np.arange(seg) / sf
    for i in range(min(ica.n_components_, 15)):
        y = src[i, :seg]
        y = y / (np.abs(y).max() or 1) * 0.45
        ax.plot(t, y - i, lw=0.6, color=PALETTE[3] if i in suggested else "#333333")
    ax.set_yticks([-i for i in range(min(ica.n_components_, 15))])
    ax.set_yticklabels([f"ICA{i:03d}" for i in range(min(ica.n_components_, 15))], fontsize=7)
    ax.set_xlabel(tr("Temps (s), 10 premières secondes"))
    r.image(fig_png(fig), tr("Décours temporel des composantes"))
    r.ica = {"file": out_path, "suggested": suggested, "n": int(ica.n_components_)}
    if suggested:
        r.interp(tr("Composante(s) proposée(s) au retrait : ") + ", ".join(f"ICA{i:03d}" for i in suggested)
                 + trf(" (forte corrélation avec {0}) : elles ressemblent aux clignements ou aux mouvements des yeux. Leur topographie doit être frontale et leur décours fait de pics brefs et amples.", ', '.join(eogs)))
    else:
        r.interp(tr("Aucune composante oculaire nette n'a été détectée automatiquement. Examinez les topographies : une composante oculaire est concentrée à l'avant de la tête (Fp1, Fp2)."))
    if proxy:
        r.interp(tr("Pas de canal EOG : la détection utilise les électrodes frontales, moins spécifiques. Vérifiez à l'œil chaque composante proposée."), "warn")
    if raw.n_times / sf < 60:
        r.interp(tr("Moins d'une minute de signal : l'ICA est peu fiable (il faut beaucoup plus de points que de composantes au carré)."), "warn")
    r.interp(trf("Une analyse en composantes indépendantes ({0}, {1} composantes) a été réalisée sur le signal filtré à 1 Hz ; {2} composante(s) liée(s) aux artefacts oculaires ont été identifiées par corrélation avec l'EOG et retirées du signal.", method, ica.n_components_, len(suggested)), "apa")
    r.interp(tr("L'ICA sépare le signal en sources statistiquement indépendantes. Les artefacts (clignements, mouvements des yeux, battements cardiaques) forment des composantes distinctes que l'on retire avant de reconstruire le signal, ce qui évite de jeter les essais contaminés. Ne retirez que les composantes clairement artéfactuelles."), "learn")
    return r


# ====================================================================== fenêtre de signal (visionneuse)
def window_data(raw, start, duration, picks=None):
    """Données (µV) d'une fenêtre de temps pour la visionneuse : (temps, données, noms)."""
    sf = raw.info["sfreq"]
    i0 = int(max(0, start) * sf)
    i1 = int(min(raw.n_times, i0 + duration * sf))
    if picks is None:
        mne = _mne()
        picks = mne.pick_types(raw.info, eeg=True, eog=True, ecg=True, emg=True, misc=True, exclude=[])
    data = raw.get_data(picks=picks, start=i0, stop=max(i1, i0 + 1)) * UV
    times = np.arange(i0, i0 + data.shape[1]) / sf
    return times, data, [raw.ch_names[p] for p in picks]


def events_in(raw, start, duration):
    events, event_id = get_events(raw)
    inv = {v: k for k, v in event_id.items()}
    sf = raw.info["sfreq"]
    t = (events[:, 0] - raw.first_samp) / sf if len(events) else np.array([])
    m = (t >= start) & (t <= start + duration)
    return [(float(tt), inv.get(int(c), str(c))) for tt, c in zip(t[m], events[m, 2])]


# ====================================================================== enregistrement d'entraînement
def make_practice_recording(path, seed=2028):
    """Enregistrement fictif (oddball visuel) : 32 électrodes 10-20 + EOG, 250 Hz, 4 min.

    Standards (80 %) et cibles (20 %) toutes les 1,2 s environ ; P300 pariétale pour les cibles ; alpha postérieur
    plus fort dans les blocs « yeux fermés » ; clignements visibles sur Fp1/Fp2/EOG ; bruit secteur 50 Hz ;
    l'électrode T8 est volontairement bruitée.
    """
    mne = _mne()
    rng = np.random.default_rng(seed)
    montage = mne.channels.make_standard_montage("standard_1020")
    names = ["Fp1", "Fp2", "F7", "F3", "Fz", "F4", "F8", "FC5", "FC1", "FC2", "FC6", "T7", "C3", "Cz", "C4", "T8",
             "CP5", "CP1", "CP2", "CP6", "P7", "P3", "Pz", "P4", "P8", "PO3", "PO4", "O1", "Oz", "O2", "FT9", "FT10"]
    sf, dur = 250.0, 240.0
    n = int(sf * dur)
    t = np.arange(n) / sf
    pos = montage.get_positions()["ch_pos"]
    xyz = np.array([pos[c] for c in names])
    post = np.clip((-xyz[:, 1] - 0.00) / 0.1, 0, 1)       # 1 à l'arrière de la tête
    front = np.clip((xyz[:, 1] - 0.03) / 0.06, 0, 1)
    # bruit rose
    white = rng.normal(size=(len(names), n))
    f = np.fft.rfftfreq(n, 1 / sf)
    shape = 1 / np.maximum(f, 0.5) ** 0.9
    pink = np.fft.irfft(np.fft.rfft(white, axis=1) * shape, n=n, axis=1)
    pink = pink / pink.std(axis=1, keepdims=True) * 5e-6
    common = np.fft.irfft(np.fft.rfft(rng.normal(size=n)) * shape, n=n)
    common = common / common.std() * 5e-6
    data = pink + common
    # alpha : blocs yeux fermés de 30 s (30-60, 120-150, 210-240)
    closed = ((t >= 30) & (t < 60)) | ((t >= 120) & (t < 150)) | ((t >= 210) & (t < 240))
    alpha_env = np.where(closed, 1.0, 0.35)
    alpha = np.sin(2 * np.pi * 10.2 * t + rng.uniform(0, 2 * np.pi)) * alpha_env
    alpha_mod = 1 + 0.3 * np.sin(2 * np.pi * 0.3 * t)
    data += np.outer(0.5e-6 + 9e-6 * post, alpha * alpha_mod)
    # événements oddball dans les blocs yeux ouverts
    onsets, codes = [], []
    tt = 1.0
    while tt < dur - 1.5:
        if not closed[int(tt * sf)] and not closed[min(n - 1, int((tt + 1.0) * sf))]:
            onsets.append(tt)
            codes.append(2 if rng.random() < 0.2 else 1)
        tt += rng.uniform(1.0, 1.4)
    onsets, codes = np.array(onsets), np.array(codes)
    kern_t = np.arange(0, 0.8, 1 / sf)
    p1 = 2.5e-6 * np.exp(-((kern_t - 0.10) / 0.025) ** 2)
    n1 = -3.5e-6 * np.exp(-((kern_t - 0.17) / 0.03) ** 2)
    p3 = 14e-6 * np.exp(-((kern_t - 0.36) / 0.09) ** 2)
    occ = np.clip(post, 0.2, 1)
    par = np.exp(-((xyz[:, 0] / 0.035) ** 2 + ((xyz[:, 1] + 0.08) / 0.035) ** 2))
    for on, c in zip(onsets, codes):
        i0 = int(on * sf)
        seg = slice(i0, i0 + len(kern_t))
        jitter = rng.normal(1, 0.25)
        data[:, seg] += np.outer(occ, (p1 + n1) * jitter)
        if c == 2:
            data[:, seg] += np.outer(0.05 + par, p3 * rng.normal(1, 0.3))
        else:
            data[:, seg] += np.outer(0.05 + par, 0.15 * p3 * rng.normal(1, 0.3))
    # clignements
    eog = rng.normal(0, 3e-6, n)
    blink_t = np.arange(0, 0.4, 1 / sf)
    blink = 150e-6 * np.exp(-((blink_t - 0.2) / 0.06) ** 2)
    for bt in np.sort(rng.uniform(1, dur - 1, 70)):
        i0 = int(bt * sf)
        seg = slice(i0, i0 + len(blink_t))
        eog[seg] += blink
        data[:, seg] += np.outer(0.05 + 0.95 * front ** 1.5, blink * 0.8)
    # secteur et électrode bruitée
    data += 4e-6 * np.sin(2 * np.pi * 50 * t)
    data[names.index("T8")] += rng.normal(0, 45e-6, n)
    # dérive lente
    data += np.outer(rng.uniform(-1, 1, len(names)), 6e-6 * np.sin(2 * np.pi * 0.02 * t))
    info = mne.create_info(names + ["EOG"], sf, ["eeg"] * len(names) + ["eog"])
    raw = mne.io.RawArray(np.vstack([data, eog]), info, verbose="ERROR")
    raw.set_montage(montage, on_missing="ignore")
    desc = [tr("standard") if c == 1 else tr("cible") for c in codes]
    ann = mne.Annotations(onsets, [0.0] * len(onsets), desc)
    for start in (30, 120, 210):
        ann.append(start, 30.0, tr("yeux_fermes"))
    raw.set_annotations(ann)
    raw.save(path, overwrite=True, verbose="ERROR")
    return path
