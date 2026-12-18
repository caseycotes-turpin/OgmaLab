# -*- coding: utf-8 -*-
"""Onglet « 💓 Signaux physiologiques » d'OgmaLab.

Enregistrements du projet (CSV, Empatica E4, Shimmer, BIOPAC, BrainVision/EDF via MNE) : courbes traitées
(conductance de la peau avec ses réponses, fréquence cardiaque, respiration), événements (marqueurs du fichier,
événements importés, annotations d'une vidéo liée) et analyses. Les résultats s'affichent dans « Résultats »
(onglet Données quantitatives) et les mesures peuvent être envoyées dans l'affichage des données. Une vidéo du
projet peut être liée avec un décalage : les courbes s'affichent alors sous sa ligne de temps de codage.
Calculs dans `workers.AnalysisWorker` (NeuroKit2).
"""
from i18n import tr, trf  # noqa: E402,F401
import datetime
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QMenuBar, QMessageBox, QPushButton, QComboBox, QSplitter, QVBoxLayout, QWidget,
)

import physio_core as pc
from eeg_window import EEGFormDialog
from quant_stats import AnalysisError, fmt
from ui_components import SignalStrip, mmss
from workers import AnalysisWorker
import theme

SERIES_COLORS = {"eda": "#1E88E5", "tonic": "#90CAF9", "hr": "#E53935", "rsp": "#43A047"}


def trace_series(trace):
    """(nom, valeurs, couleur, unité) pour SignalStrip, et les points des réponses électrodermales."""
    series, dots = [], []
    if trace.get("eda"):
        series.append((tr("Conductance (EDA)"), trace["eda"], SERIES_COLORS["eda"], "µS"))
        dots = [(0, t) for t in trace.get("scr", [])]
        series.append((tr("Niveau tonique (SCL)"), trace["tonic"], SERIES_COLORS["tonic"], "µS"))
    if trace.get("hr"):
        series.append((trf("Fréquence cardiaque ({0})", trace.get("hr_source", "")), trace["hr"], SERIES_COLORS["hr"],
                       "bpm"))
    if trace.get("rsp"):
        series.append((tr("Respiration"), trace["rsp"], SERIES_COLORS["rsp"], ""))
    return series, dots


class PhysioWorkspace(QWidget):
    def __init__(self, db, quant_workspace, parent=None):
        super().__init__(parent)
        self.db = db
        self.quant = quant_workspace
        self.help_provider = None
        self.tutor_hook = None
        self.show_tab = None
        self.open_media = None                 # (doc_id, ms) -> ouvre la vidéo à ce moment (fenêtre principale)
        self.rec_row = None
        self.rec = None
        self.trace = None
        self._last_trace = None
        self.settings = {}
        self._workers = []
        self._trace_cache = {}                 # (id, réglages) -> courbes, pour la ligne de temps vidéo
        self.last_dataset = None
        self.analysis_count = 0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.menubar = QMenuBar()
        lay.addWidget(self.menubar)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Enregistrement :")))
        self.rec_combo = QComboBox()
        self.rec_combo.setMinimumWidth(280)
        self.rec_combo.currentIndexChanged.connect(self._on_rec_changed)
        bar.addWidget(self.rec_combo)
        b = QPushButton(tr("📥 Importer…"))
        b.clicked.connect(self.import_recording)
        bar.addWidget(b)
        self.info = QLabel("")
        self.info.setStyleSheet(f"color:{theme.color('accent')}")
        bar.addWidget(self.info, 1)
        lay.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.view = SignalStrip(label_w=170)
        self.view.seekRequested.connect(self.view.set_position)
        self.view.seekRequested.connect(self._show_time)
        ll.addWidget(self.view, 1)
        ctrl = QHBoxLayout()
        b = QPushButton(tr("↔ Tout afficher"))
        b.setToolTip(tr("Revenir à la vue complète (Ctrl + molette pour zoomer)"))
        b.clicked.connect(self.view.fit)
        ctrl.addWidget(b)
        self.cursor_label = QLabel("")
        ctrl.addWidget(self.cursor_label)
        ctrl.addStretch(1)
        self.video_label = QLabel("")
        ctrl.addWidget(self.video_label)
        self.video_btn = QPushButton(tr("🎬 Voir ce moment dans la vidéo"))
        self.video_btn.clicked.connect(self.show_in_video)
        ctrl.addWidget(self.video_btn)
        ll.addLayout(ctrl)
        self.notes = QLabel("")
        self.notes.setWordWrap(True)
        self.notes.setStyleSheet(f"color:{theme.color('busy')}")
        ll.addWidget(self.notes)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QLabel(tr("<b>Événements</b> (double-clic : y aller)")))
        self.events_list = QListWidget()
        self.events_list.itemDoubleClicked.connect(self._jump_event)
        rl.addWidget(self.events_list, 1)
        self.busy = QLabel("")
        self.busy.setStyleSheet(f"color:{theme.color('busy')}")
        self.busy.setWordWrap(True)
        rl.addWidget(self.busy)
        split.addWidget(right)
        split.setSizes([1000, 260])
        lay.addWidget(split, 1)
        self._build_menus()
        self.refresh_recordings()

    # ---------------------------------------------------------------- menus
    def _act(self, menu, text, slot):
        a = QAction(text, self)
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _build_menus(self):
        m = self.menubar.addMenu(tr("Fichier physio"))
        self._act(m, tr("Importer un enregistrement (CSV, Empatica, Shimmer, BIOPAC, BrainVision/EDF)…"),
                  self.import_recording)
        self._act(m, tr("Renommer l'enregistrement…"), self.rename_recording)
        self._act(m, tr("Localiser le fichier d'origine…"), self.relocate_recording)
        self._act(m, tr("Retirer l'enregistrement du projet"), self.delete_recording)
        m = self.menubar.addMenu(tr("Réglages"))
        self._act(m, tr("Signaux et détection…"), self.dlg_signals)
        self._act(m, tr("Importer des événements (CSV)…"), self.import_events)
        self._act(m, tr("Ajouter un événement au curseur…"), self.add_event_at_cursor)
        self._act(m, tr("Effacer les événements ajoutés"), self.clear_events)
        self._act(m, tr("Lier à une vidéo du projet…"), self.dlg_video)
        m = self.menubar.addMenu(tr("Analyse physiologique"))
        self._act(m, tr("Vue d'ensemble et qualité du signal"), self.do_overview)
        self._act(m, tr("Réponses aux événements…"), self.dlg_events)
        self._act(m, tr("Mesures par période…"), self.dlg_periods)
        self._act(m, tr("Variabilité cardiaque (VFC)…"), self.dlg_hrv)
        m.addSeparator()
        self.send_action = self._act(m, tr("Envoyer les dernières mesures vers l'affichage des données"),
                                     self.send_last_dataset)
        self.send_action.setEnabled(False)

    # ---------------------------------------------------------------- enregistrements
    def refresh_recordings(self, select_id=None):
        rows = self.db.get_physio_recordings()
        self.rec_combo.blockSignals(True)
        self.rec_combo.clear()
        for r in rows:
            self.rec_combo.addItem(r["name"], r["id"])
        self.rec_combo.blockSignals(False)
        if not rows:
            self.rec_row = self.rec = self.trace = self._last_trace = None
            self.settings = {}
            self.events_list.clear()
            self.view.clear()
            self.notes.setText("")
            self._update_video_label()
            self.info.setText(tr("Aucun enregistrement : Fichier physio › Importer…"))
            return
        idx = self.rec_combo.findData(select_id) if select_id is not None else 0
        self.rec_combo.setCurrentIndex(max(idx, 0))
        self._on_rec_changed(self.rec_combo.currentIndex())

    def import_recording(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Importer un enregistrement physiologique"), "",
                                              pc.FILE_FILTER + tr(";;Tous les fichiers (*)"))
        if not path:
            return
        dlg = EEGFormDialog(self, tr("Importer un enregistrement physiologique"), [
            ("combo", "fmt", tr("Format"), pc.FORMATS, pc.FORMATS[0]),
            ("double", "rate", tr("Fréquence d'échantillonnage (Hz), si le fichier n'a pas de colonne de temps"),
             0.0, 0.0, 100000.0, 1),
            ("label", tr("Empatica E4 : choisissez le .zip téléchargé ou un des fichiers du dossier (EDA.csv…). "
                         "BIOPAC : exportez d'abord en texte depuis AcqKnowledge (Fichier › Enregistrer sous › .txt). "
                         "Les canaux sont reconnus d'après leur nom ; vérifiez-les ensuite dans Réglages › Signaux."))],
            self.help_provider, self.tutor_hook)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        v = dlg.values()
        fmt_name = pc.sniff_format(path) if v["fmt"] == pc.FORMATS[0] else v["fmt"]
        self.add_recording(path, fmt_name, {"rate": v["rate"] or None, "auto": True})

    def add_recording(self, path, fmt_name, settings, name=None):
        name = name or os.path.splitext(os.path.basename(path))[0]
        rec_id = self.db.add_physio_recording(name, os.path.abspath(path), fmt_name, json.dumps(settings),
                                              datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
        self.refresh_recordings(rec_id)
        return rec_id

    def rename_recording(self):
        if self.rec_row is None:
            return
        name, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nouveau nom :"), text=self.rec_row["name"])
        if ok and name.strip():
            self.db.rename_physio_recording(self.rec_row["id"], name.strip())
            self.refresh_recordings(self.rec_row["id"])

    def relocate_recording(self):
        if self.rec_row is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Localiser le fichier"), os.path.dirname(self.rec_row["path"]),
                                              pc.FILE_FILTER)
        if path:
            self.db.update_physio_path(self.rec_row["id"], os.path.abspath(path))
            self.refresh_recordings(self.rec_row["id"])

    def delete_recording(self):
        if self.rec_row is None:
            return
        if QMessageBox.question(self, tr("Retirer"), trf("Retirer « {0} » du projet ?\nLe fichier d'origine n'est pas supprimé.", self.rec_row['name'])) != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_physio_recording(self.rec_row["id"])
        self.refresh_recordings()

    def _on_rec_changed(self, idx):
        if idx < 0:
            return
        self.rec_row = self.db.get_physio_recording(self.rec_combo.itemData(idx))
        if self.rec_row is None:
            return
        try:
            self.settings = json.loads(self.rec_row["settings_json"] or "{}")
        except ValueError:
            self.settings = {}
        self.rec = self.trace = self._last_trace = None
        self.view.clear()
        self.events_list.clear()
        self.notes.setText("")
        self._update_video_label()
        self.info.setText(tr("Chargement…"))
        rec_id, path, fmt_name, settings = self.rec_row["id"], self.rec_row["path"], self.rec_row["format"], \
            dict(self.settings)

        def job():
            rec = pc.load(path, fmt_name, settings.get("rate"))
            st = settings
            if st.get("auto") or not st.get("channels"):
                st = {**pc.default_settings(rec), **{k: v for k, v in st.items() if k not in ("auto", "channels")}}
            try:
                trace = pc.trace_for_timeline(rec, st)
            except AnalysisError as e:
                trace = {"error": str(e)}
            return rec_id, rec, st, trace
        self._start(job, self._loaded, tr("Lecture et traitement du signal…"))

    def _loaded(self, res):
        rec_id, rec, settings, trace = res
        if self.rec_row is None or rec_id != self.rec_row["id"]:
            return
        if settings != self.settings:
            self.settings = settings
            self._save_settings()
        self.rec = rec
        self._set_trace(trace)
        ch = ", ".join(f"{n} ({c.rate:g} Hz)" for n, c in rec.channels.items())
        self.info.setText(trf("{0} · {1} · {2:.1f} min", rec.meta.get("format", ""), ch, rec.duration / 60))

    def _refresh_events(self):
        """Événements modifiés (ajout, import, vidéo liée) : met à jour la liste et les repères."""
        self._set_trace(self._last_trace or {"error": ""})

    def _set_trace(self, trace):
        self._last_trace = trace
        self.trace = None if trace.get("error") is not None else trace
        events = self.events()
        self.events_list.clear()
        for e in events.itertuples(index=False):
            dur = f" ({fmt(e.duration, 1)} s)" if e.duration else ""
            it = QListWidgetItem(f"{mmss(e.onset * 1000)}  {e.label}{dur}")
            it.setData(Qt.ItemDataRole.UserRole, float(e.onset))
            self.events_list.addItem(it)
        if self.trace is None:
            self.view.clear()
            self.notes.setText("⚠️ " + trace["error"] if trace["error"] else "")
            return
        series, dots = trace_series(trace)
        self.view.set_data(trace["t"], series, [(e.onset, e.label) for e in events.itertuples(index=False)], dots)
        self.notes.setText("\n".join("⚠️ " + n for n in trace.get("notes", [])))
        key = (self.rec_row["id"], json.dumps(self.settings, sort_keys=True))
        self._trace_cache[key] = trace

    # ---------------------------------------------------------------- calculs
    def _start(self, func, on_done, message, on_error=None):
        self.busy.setText("⏳ " + message)
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        w = AnalysisWorker(func, self)
        self._workers.append(w)

        def finish():
            QApplication.restoreOverrideCursor()
            if w in self._workers:
                self._workers.remove(w)
            w.deleteLater()
            if not self._workers:
                self.busy.setText("")
        w.done.connect(on_done)
        w.error.connect(on_error or self._error)
        w.finished.connect(finish)
        w.start()
        return w

    def _error(self, msg):
        if self.rec is None:
            self.info.setText(tr("Lecture impossible."))
        QMessageBox.warning(self, tr("Signaux physiologiques"), msg)

    def wait_idle(self, timeout_ms=600000):
        for w in list(self._workers):
            w.wait(timeout_ms)
        QApplication.processEvents()

    def _save_settings(self):
        if self.rec_row is not None:
            self.db.update_physio_settings(self.rec_row["id"], json.dumps(self.settings))

    def _reprocess(self):
        """Réglages modifiés : enregistre et recalcule les courbes."""
        self._save_settings()
        if self.rec is None:
            return
        rec, settings, rec_id = self.rec, json.loads(json.dumps(self.settings)), self.rec_row["id"]

        def job():
            try:
                trace = pc.trace_for_timeline(rec, settings)
            except AnalysisError as e:
                trace = {"error": str(e)}
            return rec_id, trace

        def done(res):
            if self.rec_row is not None and res[0] == self.rec_row["id"]:
                self._set_trace(res[1])
        self._start(job, done, tr("Traitement du signal…"))

    # ---------------------------------------------------------------- événements et vidéo
    def _video_events(self):
        v = self.settings.get("video") or {}
        if not v.get("doc_id") or self.db.get_document(v["doc_id"]) is None:
            return []
        return pc.video_events(self.db.get_video_codes(v["doc_id"]), float(v.get("offset_s", 0.0)))

    def events(self):
        if self.rec is None:
            return pc.all_events(pc.PhysioRecording({}), {})
        return pc.all_events(self.rec, self.settings, self._video_events())

    def _jump_event(self, item):
        t = item.data(Qt.ItemDataRole.UserRole)
        ms = int(t * 1000)
        span = self.view.v1 - self.view.v0
        if span >= self.view.duration:
            span = 30000
        self.view.set_view(max(ms - span // 4, 0), max(ms - span // 4, 0) + span)
        self.view.set_position(ms)
        self._show_time(ms)

    def _show_time(self, ms):
        self.cursor_label.setText(trf("Curseur : {0} ({1:.2f} s)", mmss(ms), ms / 1000))

    def _update_video_label(self):
        v = (self.settings or {}).get("video") or {}
        doc = self.db.get_document(v["doc_id"]) if v.get("doc_id") else None
        if doc is None:
            self.video_label.setText(tr("Aucune vidéo liée"))
            self.video_btn.setEnabled(False)
        else:
            self.video_label.setText(trf("🎬 {0} (début du signal à {1} s)", doc["name"],
                                         f"{float(v.get('offset_s', 0.0)):g}"))
            self.video_btn.setEnabled(True)

    def show_in_video(self):
        v = self.settings.get("video") or {}
        if not v.get("doc_id") or self.open_media is None:
            return
        pos = max(self.view.position, 0)
        self.open_media(v["doc_id"], int(pos + float(v.get("offset_s", 0.0)) * 1000))

    def import_events(self):
        if not self._need_rec():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Importer des événements"), "",
                                              tr("Événements (*.csv *.tsv *.txt)"))
        if not path:
            return
        try:
            rows = pc.read_events_file(path)
        except (AnalysisError, ValueError, OSError) as e:
            QMessageBox.warning(self, tr("Événements"), str(e))
            return
        self.settings.setdefault("extra_events", []).extend(rows)
        self._save_settings()
        self._refresh_events()
        QMessageBox.information(self, tr("Événements"), trf("{0} événement(s) ajouté(s).", len(rows)))

    def add_event_at_cursor(self):
        if not self._need_rec():
            return
        t = max(self.view.position, 0) / 1000.0
        label, ok = QInputDialog.getText(self, tr("Ajouter un événement"),
                                         trf("Libellé de l'événement à {0} :", mmss(t * 1000)))
        if ok and label.strip():
            self.add_event(t, label.strip())

    def add_event(self, onset, label, duration=0.0):
        self.settings.setdefault("extra_events", []).append({"onset": float(onset), "duration": float(duration),
                                                              "label": label})
        self._save_settings()
        self._refresh_events()

    def clear_events(self):
        if not self._need_rec() or not self.settings.get("extra_events"):
            return
        if QMessageBox.question(self, tr("Événements"), trf("Effacer les {0} événement(s) ajouté(s) ? Les marqueurs du fichier sont conservés.", len(self.settings["extra_events"]))) != QMessageBox.StandardButton.Yes:
            return
        self.settings["extra_events"] = []
        self._save_settings()
        self._refresh_events()

    def media_docs(self):
        return [d for d in self.db.get_documents() if d["kind"] in ("video", "audio")]

    def dlg_video(self):
        if not self._need_rec():
            return
        docs = self.media_docs()
        names = [tr("(aucune)")] + [d["name"] for d in docs]
        v = self.settings.get("video") or {}
        current = next((d["name"] for d in docs if d["id"] == v.get("doc_id")), names[0])
        vals = self._form(tr("Lier à une vidéo du projet"), [
            ("combo", "doc", tr("Vidéo ou enregistrement audio"), names, current),
            ("double", "off", tr("Moment de la vidéo où commence le signal (s)"), float(v.get("offset_s", 0.0)),
             -36000.0, 36000.0, 2),
            ("label", tr("Exemple : si l'enregistrement physiologique a démarré 12,5 s après le début de la vidéo, "
                         "indiquez 12,5 (une valeur négative s'il a démarré avant). Astuce : faites un geste visible "
                         "(taper sur le capteur) au début de la séance pour retrouver ce décalage. Les annotations de "
                         "la vidéo deviennent des événements (préfixe 🎬) et les courbes s'affichent sous sa ligne de "
                         "temps."))])
        if vals is None:
            return
        doc = next((d for d in docs if d["name"] == vals["doc"]), None)
        self.link_video(doc["id"] if doc else None, vals["off"])

    def link_video(self, doc_id, offset_s=0.0):
        self.settings["video"] = {"doc_id": doc_id, "offset_s": float(offset_s)} if doc_id else None
        self._save_settings()
        self._update_video_label()
        self._refresh_events()

    def request_media_trace(self, doc_id, callback):
        """Courbes du premier enregistrement lié à ce média : callback(trace, offset_ms, nom) ou callback(None…)."""
        for row in self.db.get_physio_recordings():
            try:
                st = json.loads(row["settings_json"] or "{}")
            except ValueError:
                continue
            v = st.get("video") or {}
            if v.get("doc_id") != doc_id:
                continue
            offset_ms = int(float(v.get("offset_s", 0.0)) * 1000)
            key = (row["id"], json.dumps(st, sort_keys=True))
            if key in self._trace_cache:
                callback(self._trace_cache[key], offset_ms, row["name"])
                return
            path, fmt_name = row["path"], row["format"]

            def job(path=path, fmt_name=fmt_name, st=st):
                rec = pc.load(path, fmt_name, st.get("rate"))
                full = {**pc.default_settings(rec), **st} if not st.get("channels") else st
                return pc.trace_for_timeline(rec, full)

            def done(trace, key=key, offset_ms=offset_ms, name=row["name"]):
                self._trace_cache[key] = trace
                callback(trace, offset_ms, name)
            self._start(job, done, tr("Courbes physiologiques de la vidéo…"),
                        lambda msg: callback(None, 0, msg))
            return
        callback(None, 0, "")

    # ---------------------------------------------------------------- réglages
    def _need_rec(self):
        if self.rec is None:
            QMessageBox.information(self, tr("Signaux physiologiques"), tr("Importez ou choisissez d'abord un enregistrement (et attendez la fin du chargement)."))
            return False
        return True

    def _form(self, title, fields, intro=""):
        if not self._need_rec():
            return None
        dlg = EEGFormDialog(self, title, fields, self.help_provider, self.tutor_hook, intro)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return dlg.values()

    def dlg_signals(self):
        if not self._need_rec():
            return
        names = [pc.NONE] + list(self.rec.channels)
        ch = self.settings.get("channels") or {}
        fields = [("combo", k, label, names, ch.get(k) or pc.NONE) for k, label in pc.SIGNAL_TYPES.items()]
        fields += [("combo", "unit", tr("Unité du signal EDA"), ["µS", "kΩ"], self.settings.get("eda_unit", "µS")),
                   ("double", "smin", tr("Amplitude minimale d'une réponse électrodermale (µS)"),
                    float(self.settings.get("scr_min", pc.SCR_MIN)), 0.005, 1.0, 3),
                   ("label", tr("Si l'ECG et le PPG sont tous deux choisis, la fréquence cardiaque vient de l'ECG "
                                "(plus précis). Le seuil courant des réponses électrodermales est de 0,01 à 0,05 µS."))]
        v = self._form(tr("Signaux et détection"), fields)
        if v is None:
            return
        self.settings["channels"] = {k: (None if v[k] == pc.NONE else v[k]) for k in pc.SIGNAL_TYPES}
        self.settings["eda_unit"] = v["unit"]
        self.settings["scr_min"] = v["smin"]
        self.settings.pop("auto", None)
        self._reprocess()

    # ---------------------------------------------------------------- analyses
    def _publish(self, result, context):
        self.analysis_count += 1
        self.quant.add_result(result, context)
        if self.show_tab:
            self.show_tab(self.quant)
        ds = getattr(result, "dataset", None)
        if ds is not None:
            self.last_dataset = ds
            self.send_action.setEnabled(True)

    def _run(self, func, message, send=False):
        if not self._need_rec():
            return
        rec, settings, vev = self.rec, json.loads(json.dumps(self.settings)), self._video_events()
        ctx = trf("Signaux physiologiques : {0}", self.rec_row['name'])

        def job():
            return func(rec, settings, vev), ctx, send
        self._start(job, self._done, message)

    def _done(self, res):
        r, ctx, send = res
        self._publish(r, ctx)
        if send and getattr(r, "dataset", None) is not None:
            self.send_last_dataset()

    def do_overview(self):
        if not self._need_rec():
            return
        name = self.rec_row["name"]
        self._run(lambda rec, st, vev: pc.overview(rec, name, st, vev), tr("Vue d'ensemble…"))

    def _labels(self):
        return pc.event_labels(self.events())

    def dlg_events(self):
        if not self._need_rec():
            return
        labels = self._labels()
        if not labels:
            QMessageBox.information(self, tr("Réponses aux événements"), tr("Aucun événement : importez-en (Réglages › Importer des événements), ajoutez-en au curseur ou liez une vidéo annotée."))
            return
        v = self._form(tr("Réponses aux événements"), [
            ("list", "labels", tr("Événements à analyser (un libellé = une condition)"), labels, labels),
            ("double", "pre", tr("Ligne de base avant l'événement (s)"), 1.0, 0.0, 30.0, 1),
            ("double", "post", tr("Durée analysée après l'événement (s)"), 6.0, 1.0, 120.0, 1),
            ("double", "w0", tr("Fenêtre de latence des SCR : début (s)"), 1.0, 0.0, 10.0, 1),
            ("double", "w1", tr("Fenêtre de latence des SCR : fin (s)"), 4.0, 0.5, 20.0, 1),
            ("check", "send", tr("Envoyer les mesures (une ligne par événement) dans l'affichage des données"), True)],
            tr("Pour chaque événement : y a-t-il une réponse électrodermale qui commence dans la fenêtre de latence, "
               "et de combien la fréquence cardiaque et la respiration changent-elles ?"))
        if v is None:
            return
        if not v["labels"]:
            QMessageBox.information(self, tr("Réponses aux événements"), tr("Choisissez au moins un événement."))
            return
        if v["w1"] <= v["w0"]:
            QMessageBox.information(self, tr("Réponses aux événements"), tr("La fin de la fenêtre doit suivre son début."))
            return
        name = self.rec_row["name"]
        self._run(lambda rec, st, vev: pc.event_related(rec, name, st, v["labels"], vev, v["pre"], v["post"],
                                                        (v["w0"], v["w1"])),
                  tr("Réponses aux événements…"), v["send"])

    def _period_modes(self):
        return [tr("Entre un marqueur et le suivant (phases : repos, tâche…)"),
                tr("Événements avec une durée (intervalles annotés sur la vidéo…)"),
                tr("Fenêtres de durée fixe sur tout l'enregistrement")]

    def dlg_periods(self):
        if not self._need_rec():
            return
        modes = self._period_modes()
        labels = self._labels()
        v = self._form(tr("Mesures par période"), [
            ("combo", "mode", tr("Découpage"), modes, modes[0] if labels else modes[2]),
            ("list", "labels", tr("Marqueurs à utiliser (aucun choisi = tous)"), labels, ()),
            ("double", "win", tr("Durée des fenêtres fixes (s)"), 60.0, 10.0, 3600.0, 0),
            ("check", "send", tr("Envoyer les mesures (une ligne par période) dans l'affichage des données"), True)],
            tr("Niveau tonique, réponses par minute, fréquence cardiaque, VFC et respiration pour chaque période."))
        if v is None:
            return
        mode = {modes[0]: "segments", modes[1]: "durations"}.get(v["mode"], "fixed")
        name = self.rec_row["name"]
        self._run(lambda rec, st, vev: pc.interval_related(rec, name, st, mode, v["labels"], v["win"], vev),
                  tr("Mesures par période…"), v["send"])

    def dlg_hrv(self):
        if not self._need_rec():
            return
        end = round(self.rec.duration, 1)
        v = self._form(tr("Variabilité cardiaque (VFC)"), [
            ("double", "a", tr("Début de la période (s)"), 0.0, 0.0, end, 1),
            ("double", "b", tr("Fin de la période (s)"), end, 1.0, end, 1),
            ("label", tr("La norme est de 5 minutes au repos. Comparez toujours des périodes de même durée."))])
        if v is None:
            return
        if v["b"] <= v["a"]:
            QMessageBox.information(self, tr("Variabilité cardiaque (VFC)"), tr("La fin doit suivre le début."))
            return
        name = self.rec_row["name"]
        self._run(lambda rec, st, vev: pc.hrv(rec, name, st, v["a"], v["b"]), tr("Variabilité cardiaque…"))

    def send_last_dataset(self):
        if self.last_dataset is None:
            QMessageBox.information(self, tr("Signaux physiologiques"), tr("Lancez d'abord une analyse qui produit des mesures."))
            return
        name, frame, labels = self.last_dataset
        try:
            self.quant.add_frame_dataset(name, frame, labels)
        except (ValueError, AnalysisError) as e:
            QMessageBox.warning(self, tr("Signaux physiologiques"), str(e))
            return
        if self.show_tab:
            self.show_tab(self.quant)
