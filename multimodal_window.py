# -*- coding: utf-8 -*-
"""Sous-onglet « 🎛 Vue synchronisée » de l'onglet Biosignaux.

Une vidéo de référence (ou aucune) et ses annotations, puis les courbes des enregistrements EEG, oculométriques et
physiologiques choisis, chacun avec son décalage, sur la même échelle de temps. La lecture, le clic sur une courbe
ou sur la ligne de temps déplacent tout ensemble ; les événements de chaque source sont marqués sur toutes les
courbes. Une session par vidéo de référence, enregistrée dans le projet (métadonnée `multimodal_sessions`).
"""
from i18n import tr, trf  # noqa: E402,F401
import json
import os

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout,
    QHeaderView, QInputDialog, QLabel, QMessageBox, QPushButton, QScrollArea, QSlider, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

import multimodal_core as mm
from eeg_window import EEGFormDialog
from ui_components import CodingTimeline, SignalStrip, VideoDrawView, mmss
from workers import AnalysisWorker
import theme

NO_VIDEO = None


class MultimodalWorkspace(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.help_provider = None
        self.tutor_hook = None
        self.show_tab = None
        self.ref_doc_id = None
        self.members = []                      # dicts : kind, rec_id, name, offset_s, visible
        self.traces = {}                       # member_id -> trace (ou {"error": …})
        self.strips = {}                       # member_id -> (QLabel, SignalStrip)
        self._workers = []
        self._codes = []
        self.position = 0                      # ms (temps de référence)
        self.duration = 0
        self._data_end = 0.0
        self._clock = QElapsedTimer()
        self._clock_start = 0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Vidéo de référence :")))
        self.ref_combo = QComboBox()
        self.ref_combo.setMinimumWidth(180)
        self.ref_combo.currentIndexChanged.connect(self._on_ref_changed)
        bar.addWidget(self.ref_combo)
        self.btn_add = QPushButton(tr("➕ Ajouter un enregistrement…"))
        self.btn_add.clicked.connect(self.add_member_dialog)
        bar.addWidget(self.btn_add)
        b = QPushButton(tr("⏱ Aligner sur un événement…"))
        b.setToolTip(tr("Indiquez à quel moment de la vidéo un événement d'un enregistrement s'est produit : "
                        "le décalage est calculé."))
        b.clicked.connect(self.align_dialog)
        bar.addWidget(b)
        bar.addStretch(1)
        lay.addLayout(bar)
        bar = QHBoxLayout()
        b = QPushButton(tr("📤 Exporter les événements alignés (CSV)"))
        b.clicked.connect(self.export_events)
        bar.addWidget(b)
        self.cross_cb = QCheckBox(tr("Marquer les événements de toutes les sources"))
        self.cross_cb.setChecked(True)
        self.cross_cb.setToolTip(tr("Décochez pour n'afficher sur chaque courbe que ses propres événements."))
        self.cross_cb.toggled.connect(lambda _: self._apply_traces())
        bar.addWidget(self.cross_cb)
        bar.addStretch(1)
        self.busy = QLabel("")
        self.busy.setStyleSheet(f"color:{theme.color('busy')}")
        bar.addWidget(self.busy)
        lay.addLayout(bar)

        vsplit = QSplitter(Qt.Orientation.Vertical)
        top = QSplitter(Qt.Orientation.Horizontal)
        self.video_view = VideoDrawView()
        top.addWidget(self.video_view)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(QLabel(tr("<b>Enregistrements synchronisés</b>")))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr("Type"), tr("Enregistrement"), tr("Début dans la vidéo (s)"),
                                              tr("Afficher")])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 110)
        self.table.setColumnWidth(2, 150)
        self.table.setColumnWidth(3, 70)
        sl.addWidget(self.table, 1)
        b = QPushButton(tr("Retirer de la vue"))
        b.clicked.connect(self.remove_selected)
        sl.addWidget(b)
        self.help_label = QLabel(tr("Le décalage est le moment de la vidéo où commence chaque enregistrement "
                                    "(négatif s'il a commencé avant)."))
        self.help_label.setWordWrap(True)
        self.help_label.setStyleSheet(f"color:{theme.color('muted')}")
        sl.addWidget(self.help_label)
        top.addWidget(side)
        top.setSizes([620, 520])
        vsplit.addWidget(top)

        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        ctrl = QHBoxLayout()
        self.btn_play = QPushButton("▶️")
        self.btn_play.clicked.connect(self.toggle_play)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.sliderMoved.connect(self.seek)
        self.time_label = QLabel("00:00")
        btn_fit = QPushButton(tr("↔ Tout afficher"))
        for x in (self.btn_play, self.slider, self.time_label, btn_fit):
            ctrl.addWidget(x, 1 if x is self.slider else 0)
        bl.addLayout(ctrl)
        self.timeline = CodingTimeline()
        self.timeline.setToolTip(tr("Annotations de la vidéo. Cliquez pour aller à ce moment ; Ctrl + molette : zoom."))
        self.timeline.seekRequested.connect(self.seek)
        self.timeline.codeActivated.connect(self._jump_code)
        btn_fit.clicked.connect(self.timeline.fit)
        bl.addWidget(self.timeline)
        self.strip_box = QWidget()
        self.strip_lay = QVBoxLayout(self.strip_box)
        self.strip_lay.setContentsMargins(0, 0, 0, 0)
        self.strip_lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidget(self.strip_box)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        bl.addWidget(scroll, 1)
        vsplit.addWidget(bottom)
        vsplit.setSizes([330, 520])
        lay.addWidget(vsplit, 1)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video_view.video_item)
        self.player.positionChanged.connect(self._on_player_pos)
        self.player.durationChanged.connect(lambda d: self._update_duration())
        self.player.playbackStateChanged.connect(self._on_state)
        self.timeline.viewChanged.connect(self._sync_view)
        self.refresh_references()

    # ---------------------------------------------------------------- référence et session
    def refresh_references(self, select=None):
        current = self.ref_doc_id if select is None else select
        docs = [d for d in self.db.get_documents() if d["kind"] in ("video", "audio")]
        self.ref_combo.blockSignals(True)
        self.ref_combo.clear()
        self.ref_combo.addItem(tr("(aucune vidéo : signaux seuls)"), NO_VIDEO)
        for d in docs:
            self.ref_combo.addItem(d["name"], d["id"])
        idx = self.ref_combo.findData(current)
        self.ref_combo.setCurrentIndex(max(idx, 0))
        self.ref_combo.blockSignals(False)
        self._on_ref_changed(self.ref_combo.currentIndex())

    def _on_ref_changed(self, idx):
        self.pause()
        self.ref_doc_id = self.ref_combo.itemData(idx) if idx >= 0 else None
        doc = self.db.get_document(self.ref_doc_id) if self.ref_doc_id else None
        if doc is not None and os.path.exists(doc["media_path"] or ""):
            self.player.setSource(QUrl.fromLocalFile(doc["media_path"]))
            self.video_view.setVisible(True)
        else:
            self.player.setSource(QUrl())
            self.video_view.setVisible(doc is not None)
        self._load_codes(doc)
        self.members = [dict(m) for m in mm.load_sessions(self.db).get(mm.session_key(self.ref_doc_id), [])]
        for m in self.members:
            m["name"] = self._rec_name(m["kind"], m["rec_id"])
        self.members = [m for m in self.members if m["name"] is not None]
        self.position = 0
        self._rebuild()

    def _load_codes(self, doc):
        self._codes = list(self.db.get_video_codes(self.ref_doc_id)) if doc is not None else []
        self.timeline.set_codes([], [{"id": c["id"], "name": c["name"], "timestamp": int(c["timestamp"]),
                                      "end_ms": c["end_ms"], "note": c["note"] or ""} for c in self._codes])

    def reload_codes(self):
        """Les codages visibles ont changé (autre personne) : la vidéo et les signaux affichés restent en place."""
        self._load_codes(self.db.get_document(self.ref_doc_id) if self.ref_doc_id else None)
        self._rebuild()

    def _save(self):
        sessions = mm.load_sessions(self.db)
        sessions[mm.session_key(self.ref_doc_id)] = [
            {"kind": m["kind"], "rec_id": m["rec_id"], "offset_s": float(m.get("offset_s", 0.0)),
             "visible": bool(m.get("visible", True))} for m in self.members]
        mm.save_sessions(self.db, sessions)

    def _rec_name(self, kind, rec_id):
        row = {"eeg": self.db.get_eeg_recording, "eye": self.db.get_eye_recording,
               "physio": self.db.get_physio_recording}[kind](rec_id)
        return row["name"] if row is not None else None

    def available_recordings(self):
        out = []
        for kind, rows in (("eeg", self.db.get_eeg_recordings()), ("eye", self.db.get_eye_recordings()),
                           ("physio", self.db.get_physio_recordings())):
            for r in rows:
                if not any(m["kind"] == kind and m["rec_id"] == r["id"] for m in self.members):
                    out.append((kind, r["id"], r["name"]))
        return out

    def add_member_dialog(self):
        avail = self.available_recordings()
        if not avail:
            QMessageBox.information(self, tr("Vue synchronisée"), tr("Aucun autre enregistrement dans le projet : importez-en dans les sous-onglets EEG, Oculométrie ou Signaux physiologiques."))
            return
        labels = [f"{mm.KINDS[k]} – {n}" for k, _, n in avail]
        choice, ok = QInputDialog.getItem(self, tr("Ajouter un enregistrement"), tr("Enregistrement :"), labels, 0, False)
        if ok:
            kind, rec_id, _ = avail[labels.index(choice)]
            self.add_member(kind, rec_id)

    def add_member(self, kind, rec_id, offset_s=None):
        name = self._rec_name(kind, rec_id)
        if name is None:
            return
        if offset_s is None:
            offset_s = 0.0
            if kind == "physio":                 # reprend le décalage déjà réglé dans l'onglet Signaux physiologiques
                row = self.db.get_physio_recording(rec_id)
                try:
                    v = json.loads(row["settings_json"] or "{}").get("video") or {}
                except ValueError:
                    v = {}
                if v.get("doc_id") and v.get("doc_id") == self.ref_doc_id:
                    offset_s = float(v.get("offset_s", 0.0))
        self.members.append({"kind": kind, "rec_id": rec_id, "name": name, "offset_s": float(offset_s),
                             "visible": True})
        self._save()
        self._rebuild()

    def remove_selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.members):
            del self.members[row]
            self._save()
            self._rebuild()

    def set_offset(self, index, offset_s):
        self.members[index]["offset_s"] = float(offset_s)
        self._save()
        self._apply_traces()

    # ---------------------------------------------------------------- construction des courbes
    def _rebuild(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.members))
        for i, m in enumerate(self.members):
            self.table.setItem(i, 0, QTableWidgetItem(mm.KINDS[m["kind"]]))
            self.table.setItem(i, 1, QTableWidgetItem(m["name"]))
            spin = QDoubleSpinBox()
            spin.setRange(-86400.0, 86400.0)
            spin.setDecimals(2)
            spin.setSingleStep(0.1)
            spin.setValue(float(m.get("offset_s", 0.0)))
            spin.valueChanged.connect(lambda v, i=i: self.set_offset(i, v))
            self.table.setCellWidget(i, 2, spin)
            cb = QCheckBox()
            cb.setChecked(bool(m.get("visible", True)))
            cb.toggled.connect(lambda on, i=i: self._set_visible(i, on))
            self.table.setCellWidget(i, 3, cb)
        self.table.blockSignals(False)
        for mid, (lab, strip) in list(self.strips.items()):
            self.strip_lay.removeWidget(lab)
            self.strip_lay.removeWidget(strip)
            lab.hide()
            strip.hide()
            lab.deleteLater()
            strip.deleteLater()
        self.strips = {}
        for m in self.members:
            mid = mm.member_id(m)
            lab = QLabel(f"<b>{mm.KINDS[m['kind']]} – {m['name']}</b>")
            strip = SignalStrip(label_w=CodingTimeline.LABEL_W, follow=True)
            strip.LANE_H = 40
            strip.seekRequested.connect(self.seek)
            self.strip_lay.insertWidget(self.strip_lay.count() - 1, lab)
            self.strip_lay.insertWidget(self.strip_lay.count() - 1, strip)
            self.strips[mid] = (lab, strip)
            if mid not in self.traces:
                self._load_trace(m)
        self._apply_traces()

    def _set_visible(self, index, on):
        self.members[index]["visible"] = bool(on)
        self._save()
        self._apply_traces()

    def _load_trace(self, m):
        kind, rec_id, mid = m["kind"], m["rec_id"], mm.member_id(m)
        if kind == "eeg":
            row = self.db.get_eeg_recording(rec_id)
            path, steps = row["path"], json.loads(row["steps_json"] or "[]")

            def job():
                return mid, mm.eeg_trace(path, steps)
        elif kind == "eye":
            row = self.db.get_eye_recording(rec_id)
            path, fmt_name, st = row["path"], row["format"], json.loads(row["settings_json"] or "{}")

            def job():
                return mid, mm.eye_trace(path, fmt_name, st)
        else:
            row = self.db.get_physio_recording(rec_id)
            path, fmt_name, st = row["path"], row["format"], json.loads(row["settings_json"] or "{}")

            def job():
                return mid, mm.physio_trace(path, fmt_name, st)
        self.traces[mid] = {"loading": True}
        self._start(job, self._trace_done, trf("Lecture : {0}…", m["name"]), lambda msg, mid=mid: self._trace_error(mid, msg))

    def _trace_done(self, res):
        mid, trace = res
        self.traces[mid] = trace
        self._apply_traces()

    def _trace_error(self, mid, msg):
        self.traces[mid] = {"error": msg}
        self._apply_traces()

    def all_events(self):
        ready = {k: v for k, v in self.traces.items() if "marks" in v}
        return mm.aligned_events([m for m in self.members if m.get("visible", True)], ready, self._codes)

    def _apply_traces(self):
        events = self.all_events()
        end = 0.0
        for m in self.members:
            mid = mm.member_id(m)
            if mid not in self.strips:
                continue
            lab, strip = self.strips[mid]
            trace = self.traces.get(mid, {})
            visible = bool(m.get("visible", True))
            lab.setVisible(visible)
            strip.setVisible(visible)
            off = float(m.get("offset_s", 0.0))
            title = f"<b>{mm.KINDS[m['kind']]} – {m['name']}</b>"
            if trace.get("loading"):
                lab.setText(title + " " + tr("(chargement…)"))
                strip.clear()
                continue
            if trace.get("error"):
                lab.setText(title + " ⚠️ " + trace["error"])
                strip.clear()
                continue
            lab.setText(title + " " + trf("(début à {0} s)", f"{off:g}"))
            if visible:
                end = max(end, off + trace["duration"])
            marks = [(t, label) for t, label in trace["marks"]]
            if self.cross_cb.isChecked():          # événements des autres sources, ramenés au temps de ce signal
                marks += [(t - off, label if src != tr("Vidéo") else f"🎬 {label}")
                          for t, _, src, label in events if src != m["name"]]
            strip.set_data(trace["t"], trace["series"], marks, trace["dots"], int(off * 1000),
                           max(self.duration, 1))
        self._data_end = end
        self._update_duration()

    def _update_duration(self):
        d = max(int(self.player.duration()) if self.ref_doc_id else 0, int(self._data_end * 1000), 1)
        if d != self.duration:
            self.duration = d
            self.slider.setRange(0, d)
            self.timeline.set_duration(d)
        for _, strip in self.strips.values():
            strip.duration = d
        self._sync_view(self.timeline.v0, self.timeline.v1)
        self._show_position(self.position)

    def _sync_view(self, v0, v1):
        for _, strip in self.strips.values():
            strip.set_view(v0, v1)

    # ---------------------------------------------------------------- lecture
    def _has_video(self):
        return self.ref_doc_id is not None and not self.player.source().isEmpty()

    def toggle_play(self):
        if self.is_playing():
            self.pause()
        else:
            self.play()

    def is_playing(self):
        if self._has_video():
            return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        return self._timer.isActive()

    def play(self):
        if self._has_video():
            self.player.play()
        else:
            self._clock.start()
            self._clock_start = self.position
            self._timer.start()
            self.btn_play.setText("⏸️")

    def pause(self):
        if self._has_video():
            self.player.pause()
        self._timer.stop()
        self.btn_play.setText("▶️")

    def _tick(self):
        pos = self._clock_start + self._clock.elapsed()
        if pos >= self.duration:
            pos = self.duration
            self.pause()
        self._show_position(pos)

    def _on_state(self, state):
        self.btn_play.setText("⏸️" if state == QMediaPlayer.PlaybackState.PlayingState else "▶️")

    def seek(self, ms):
        ms = int(min(max(ms, 0), max(self.duration, 0)))
        if self._has_video() and ms <= self.player.duration():
            self.player.setPosition(ms)
        if not self._has_video():
            self._clock_start = ms
            self._clock.restart()
        self._show_position(ms)

    def _on_player_pos(self, ms):
        self._show_position(ms)

    def _show_position(self, ms):
        self.position = int(ms)
        if not self.slider.isSliderDown():
            self.slider.setValue(self.position)
        self.time_label.setText(f"{mmss(self.position)} / {mmss(self.duration)}")
        self.timeline.set_position(self.position)
        for _, strip in self.strips.values():
            strip.set_position(self.position)

    def _jump_code(self, code_id):
        c = next((c for c in self._codes if c["id"] == code_id), None)
        if c is not None:
            self.seek(c["timestamp"])

    # ---------------------------------------------------------------- alignement et export
    def align_dialog(self):
        ready = [(i, m) for i, m in enumerate(self.members) if "marks" in self.traces.get(mm.member_id(m), {})
                 and self.traces[mm.member_id(m)]["marks"]]
        if not ready:
            QMessageBox.information(self, tr("Aligner sur un événement"), tr("Ajoutez d'abord un enregistrement qui contient des événements (et attendez la fin du chargement)."))
            return
        names = [f"{mm.KINDS[m['kind']]} – {m['name']}" for _, m in ready]
        choice, ok = QInputDialog.getItem(self, tr("Aligner sur un événement"), tr("Enregistrement à aligner :"), names, 0, False)
        if not ok:
            return
        idx, m = ready[names.index(choice)]
        marks = self.traces[mm.member_id(m)]["marks"]
        labels = [f"{mmss(t * 1000)} ({t:.2f} s) – {lab}" for t, lab in marks]
        dlg = EEGFormDialog(self, tr("Aligner sur un événement"), [
            ("combo", "ev", tr("Événement de l'enregistrement"), labels, labels[0]),
            ("double", "at", tr("Moment de cet événement dans la vidéo (s)"), self.position / 1000.0, -86400.0,
             86400.0, 2),
            ("label", tr("Placez la lecture sur le moment où l'événement se voit ou s'entend dans la vidéo (un "
                         "geste, un bip, l'apparition d'un stimulus) avant d'ouvrir cette boîte : il est proposé "
                         "par défaut."))], self.help_provider, self.tutor_hook)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        v = dlg.values()
        t_ev = marks[labels.index(v["ev"])][0]
        self.align_member(idx, t_ev, v["at"])

    def align_member(self, index, event_t, video_t):
        """Décalage tel que l'événement (temps du signal) tombe au moment donné de la vidéo."""
        self.members[index]["offset_s"] = round(float(video_t) - float(event_t), 3)
        self._save()
        spin = self.table.cellWidget(index, 2)
        if spin is not None:
            spin.blockSignals(True)
            spin.setValue(self.members[index]["offset_s"])
            spin.blockSignals(False)
        self._apply_traces()

    def export_events(self):
        events = self.all_events()
        if not events:
            QMessageBox.information(self, tr("Vue synchronisée"), tr("Aucun événement à exporter."))
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter les événements alignés"),
                                              tr("evenements_alignes.csv"), tr("CSV (*.csv)"))
        if path:
            mm.export_events_csv(path, events)

    # ---------------------------------------------------------------- calculs
    def _start(self, func, on_done, message, on_error):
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
        w.error.connect(on_error)
        w.finished.connect(finish)
        w.start()
        return w

    def wait_idle(self, timeout_ms=600000):
        for w in list(self._workers):
            w.wait(timeout_ms)
        QApplication.processEvents()

    def invalidate(self, kind=None, rec_id=None):
        """Un enregistrement a changé (réglages, prétraitement) : ses courbes seront recalculées."""
        for k in list(self.traces):
            if kind is None or k == f"{kind}:{rec_id}":
                if not self.traces[k].get("loading"):
                    del self.traces[k]
        self._rebuild()

    def stop(self):
        self.pause()
        self.player.stop()
