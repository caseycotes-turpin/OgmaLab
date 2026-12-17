# -*- coding: utf-8 -*-
"""Onglet « 🧠 EEG » d'OgmaLab (phase 3).

Liste des enregistrements du projet, visionneuse de signal, chaîne de prétraitement rejouable (les fichiers
d'origine ne sont jamais modifiés) et analyses (ERP, puissance par bande, temps-fréquence, ICA). Les résultats
s'affichent dans la visionneuse « Résultats » de l'onglet « Données quantitatives » ; les mesures peuvent être
envoyées dans l'affichage des données pour les analyser statistiquement.
Les calculs longs passent par `workers.EEGWorker` (références conservées dans `self._workers`).
"""
from i18n import tr, trf  # noqa: E402,F401
import datetime
import json
import os

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenuBar, QMessageBox,
    QPushButton, QScrollBar, QSpinBox, QSplitter, QVBoxLayout, QWidget,
)

import eeg_core as ec
from quant_stats import AnalysisError
from workers import EEGWorker
import theme


# ====================================================================== visionneuse de signal
class EEGSignalView(QWidget):
    """Tracé empilé des canaux sur une fenêtre de temps ; clic sur un nom = canal défectueux oui/non."""
    channelClicked = Signal(str)

    LEFT = 64

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(260)
        self.times = np.array([])
        self.data = np.zeros((0, 0))
        self.names = []
        self.bads = set()
        self.events = []
        self.scale_uv = 50.0
        self.first = 0             # premier canal affiché
        self.n_visible = 20
        self.setMouseTracking(True)
        self.empty_text = tr("Importez ou choisissez un enregistrement EEG.")

    def set_window(self, times, data, names, bads, events):
        self.times, self.data, self.names = times, data, names
        self.bads, self.events = set(bads), events
        self.first = min(self.first, max(0, len(names) - 1))
        self.update()

    def clear(self, text=None):
        self.times, self.data, self.names, self.events = np.array([]), np.zeros((0, 0)), [], []
        if text:
            self.empty_text = text
        self.update()

    def wheelEvent(self, ev):
        if not self.names:
            return
        step = -1 if ev.angleDelta().y() > 0 else 1
        self.first = int(np.clip(self.first + step, 0, max(0, len(self.names) - self.n_visible)))
        self.update()

    def mousePressEvent(self, ev):
        if ev.position().x() > self.LEFT or not self.names:
            return
        idx = self._row_at(ev.position().y())
        if idx is not None:
            self.channelClicked.emit(self.names[idx])

    def _rows(self):
        return list(range(self.first, min(len(self.names), self.first + self.n_visible)))

    def _row_at(self, y):
        rows = self._rows()
        if not rows:
            return None
        h = (self.height() - 24) / len(rows)
        k = int(y // h)
        return rows[k] if 0 <= k < len(rows) else None

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.color("view_bg")))
        if not self.names or self.data.size == 0:
            p.setPen(QColor(theme.color("faint")))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.empty_text)
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        rows = self._rows()
        w, h_total = self.width() - self.LEFT - 6, self.height() - 24
        h = h_total / len(rows)
        t0, t1 = float(self.times[0]), float(self.times[-1]) if len(self.times) > 1 else float(self.times[0]) + 1
        span = max(t1 - t0, 1e-6)
        font = QFont(self.font())
        font.setPointSize(8)
        p.setFont(font)
        # graduations de temps
        p.setPen(QPen(QColor(theme.color("grid"))))
        step = 1.0 if span <= 12 else (2.0 if span <= 25 else 5.0)
        tick = np.ceil(t0 / step) * step
        while tick <= t1:
            x = self.LEFT + (tick - t0) / span * w
            p.drawLine(QPointF(x, 0), QPointF(x, h_total))
            p.setPen(QColor(theme.color("faint")))
            p.drawText(QRectF(x - 30, h_total + 2, 60, 18), Qt.AlignmentFlag.AlignCenter, f"{tick:.0f} s")
            p.setPen(QPen(QColor(theme.color("grid"))))
            tick += step
        # événements
        for tt, label in self.events:
            x = self.LEFT + (tt - t0) / span * w
            p.setPen(QPen(QColor(theme.color("accent")), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x, 0), QPointF(x, h_total))
            p.drawText(QPointF(x + 2, 10), label)
        xs = self.LEFT + (self.times - t0) / span * w
        stride = max(1, int(len(xs) / (w * 2))) if w > 0 else 1
        xs = xs[::stride]
        for k, idx in enumerate(rows):
            yc = h * (k + 0.5)
            bad = self.names[idx] in self.bads
            p.setPen(QColor(theme.color("bad")) if bad else QColor(theme.color("text")))
            p.drawText(QRectF(2, yc - 8, self.LEFT - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       self.names[idx])
            y = self.data[idx][::stride]
            y = y - np.median(y)
            ys = yc - y / self.scale_uv * (h / 2)
            ys = np.clip(ys, yc - h, yc + h)
            path = QPainterPath(QPointF(xs[0], ys[0]))
            for xx, yy in zip(xs[1:], ys[1:]):
                path.lineTo(QPointF(xx, yy))
            p.setPen(QPen(QColor(theme.color("bad")) if bad else QColor(theme.color("trace")), 0.8))
            p.drawPath(path)
        p.setPen(QColor(theme.color("faint")))
        p.drawText(QRectF(2, h_total + 2, self.LEFT, 18), Qt.AlignmentFlag.AlignLeft,
                   f"±{self.scale_uv:.0f} µV")
        p.end()


# ====================================================================== formulaire générique
class EEGFormDialog(QDialog):
    """Petit formulaire : champs ("double"|"int"|"combo"|"check"|"line"|"list"|"label", clé, libellé, …)."""

    def __init__(self, parent, title, fields, help_provider=None, tutor_hook=None, intro=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.title_ = title
        self.widgets = {}
        lay = QVBoxLayout(self)
        if intro:
            lab = QLabel(intro)
            lab.setWordWrap(True)
            lab.setStyleSheet(f"color:{theme.color('muted')}")
            lay.addWidget(lab)
        form = QFormLayout()
        for f in fields:
            kind = f[0]
            if kind == "label":
                lab = QLabel(f[1])
                lab.setWordWrap(True)
                lab.setStyleSheet(f"color:{theme.color('muted')}")
                form.addRow(lab)
                continue
            key, label = f[1], f[2]
            if kind == "double":
                w = QDoubleSpinBox()
                w.setRange(f[4], f[5])
                w.setDecimals(f[6] if len(f) > 6 else 2)
                w.setValue(f[3])
            elif kind == "int":
                w = QSpinBox()
                w.setRange(f[4], f[5])
                w.setValue(f[3])
            elif kind == "combo":
                w = QComboBox()
                w.addItems(f[3])
                if len(f) > 4 and f[4] in f[3]:
                    w.setCurrentText(f[4])
            elif kind == "check":
                w = QCheckBox(label)
                w.setChecked(f[3])
                form.addRow(w)
                self.widgets[key] = (kind, w)
                continue
            elif kind == "line":
                w = QLineEdit(f[3])
            elif kind == "list":
                w = QListWidget()
                w.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
                w.setMaximumHeight(150)
                for item in f[3]:
                    it = QListWidgetItem(item)
                    w.addItem(it)
                    it.setSelected(item in (f[4] if len(f) > 4 else ()))
            else:
                raise ValueError(kind)
            form.addRow(label, w)
            self.widgets[key] = (kind, w)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        if help_provider is not None and help_provider.has(title):
            b = bb.addButton("❓ Quand l'utiliser ?", QDialogButtonBox.ButtonRole.HelpRole)
            b.clicked.connect(lambda: help_provider.show(self, title))
        if tutor_hook is not None:
            b = bb.addButton(tr("🎓 Demander au tuteur"), QDialogButtonBox.ButtonRole.HelpRole)
            b.clicked.connect(lambda: tutor_hook(self, trf("Boîte « {0} »", title), self.describe(),
                                                 trf("À quoi sert « {0} » en EEG et quels réglages choisir ?", title)))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self):
        out = {}
        for key, (kind, w) in self.widgets.items():
            if kind in ("double", "int"):
                out[key] = w.value()
            elif kind == "combo":
                out[key] = w.currentText()
            elif kind == "check":
                out[key] = w.isChecked()
            elif kind == "line":
                out[key] = w.text()
            elif kind == "list":
                out[key] = [w.item(i).text() for i in range(w.count()) if w.item(i).isSelected()]
        return out

    def describe(self):
        return trf("Boîte EEG : {0}\n", self.title_) + "\n".join(trf("{0} : {1}", k, v) for k, v in self.values().items())


# ====================================================================== espace de travail EEG
class EEGWorkspace(QWidget):
    def __init__(self, db, quant_workspace, parent=None):
        super().__init__(parent)
        self.db = db
        self.quant = quant_workspace
        self.help_provider = None
        self.tutor_hook = None
        self.show_tab = None              # fn(widget) : affiche un onglet de la fenêtre principale
        self.rec = None                   # ligne eeg_recordings courante
        self.steps = []
        self.raw_orig = None
        self.raw_proc = None
        self._proc_key = None
        self._workers = []
        self.last_dataset = None
        self.memory = {}
        self.analysis_count = 0           # vérifications du tutoriel

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.menubar = QMenuBar()
        lay.addWidget(self.menubar)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Enregistrement :")))
        self.rec_combo = QComboBox()
        self.rec_combo.setMinimumWidth(300)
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
        ctrl = QHBoxLayout()
        self.processed_cb = QCheckBox(tr("Signal prétraité"))
        self.processed_cb.setChecked(True)
        self.processed_cb.toggled.connect(self._refresh_view)
        ctrl.addWidget(self.processed_cb)
        ctrl.addWidget(QLabel(tr("Fenêtre :")))
        self.win_combo = QComboBox()
        self.win_combo.addItems(["5 s", "10 s", "20 s", "30 s", "60 s"])
        self.win_combo.setCurrentText("10 s")
        self.win_combo.currentIndexChanged.connect(self._on_window_len)
        ctrl.addWidget(self.win_combo)
        ctrl.addWidget(QLabel(tr("Échelle :")))
        self.scale_combo = QComboBox()
        self.scale_combo.addItems(["10 µV", "20 µV", "50 µV", "100 µV", "200 µV", "500 µV"])
        self.scale_combo.setCurrentText("50 µV")
        self.scale_combo.currentIndexChanged.connect(self._on_scale)
        ctrl.addWidget(self.scale_combo)
        ctrl.addWidget(QLabel(tr("Canaux affichés :")))
        self.nvis = QSpinBox()
        self.nvis.setRange(4, 128)
        self.nvis.setValue(20)
        self.nvis.valueChanged.connect(self._on_nvis)
        ctrl.addWidget(self.nvis)
        ctrl.addStretch(1)
        ll.addLayout(ctrl)
        self.view = EEGSignalView()
        self.view.channelClicked.connect(self.toggle_bad)
        ll.addWidget(self.view, 1)
        self.scroll = QScrollBar(Qt.Orientation.Horizontal)
        self.scroll.valueChanged.connect(self._refresh_view)
        ll.addWidget(self.scroll)
        hint = QLabel(tr("Molette : faire défiler les canaux. Clic sur le nom d'un canal : le marquer défectueux (rouge) ou le rétablir."))
        hint.setStyleSheet(f"color:{theme.color('faint')}")
        ll.addWidget(hint)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QLabel(tr("<b>Chaîne de prétraitement</b> (rejouée dans l'ordre)")))
        self.steps_list = QListWidget()
        rl.addWidget(self.steps_list, 1)
        h = QHBoxLayout()
        b = QPushButton(tr("↶ Retirer la dernière étape"))
        b.clicked.connect(self.undo_step)
        h.addWidget(b)
        b = QPushButton(tr("Tout réinitialiser"))
        b.clicked.connect(self.reset_steps)
        h.addWidget(b)
        rl.addLayout(h)
        self.busy = QLabel("")
        self.busy.setStyleSheet(f"color:{theme.color('busy')}")
        self.busy.setWordWrap(True)
        rl.addWidget(self.busy)
        split.addWidget(right)
        split.setSizes([900, 320])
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
        m = self.menubar.addMenu(tr("Fichier EEG"))
        self._act(m, tr("Importer un enregistrement (EDF, BDF, BrainVision, EEGLAB, FIF)…"), self.import_recording)
        self._act(m, tr("Renommer l'enregistrement…"), self.rename_recording)
        self._act(m, tr("Localiser le fichier d'origine…"), self.relocate_recording)
        self._act(m, tr("Retirer l'enregistrement du projet"), self.delete_recording)
        m = self.menubar.addMenu(tr("Prétraitement"))
        self._act(m, tr("Filtrer (passe-bande)…"), self.dlg_filter)
        self._act(m, tr("Filtre coupe-bande (secteur)…"), self.dlg_notch)
        self._act(m, tr("Canaux défectueux…"), self.dlg_bads)
        self._act(m, tr("Interpoler les canaux défectueux"), self.do_interpolate)
        self._act(m, tr("Re-référencer…"), self.dlg_reref)
        self._act(m, tr("Rééchantillonner…"), self.dlg_resample)
        m.addSeparator()
        self._act(m, tr("Analyse en composantes indépendantes (ICA)…"), self.dlg_ica)
        m = self.menubar.addMenu(tr("Analyse EEG"))
        self._act(m, tr("Informations sur l'enregistrement"), self.do_summary)
        self._act(m, tr("Potentiels évoqués (ERP)…"), self.dlg_erp)
        self._act(m, tr("Puissance par bande de fréquences…"), self.dlg_band)
        self._act(m, tr("Temps-fréquence…"), self.dlg_tfr)
        m.addSeparator()
        self.send_action = self._act(m, tr("Envoyer les dernières mesures vers l'affichage des données"),
                                     self.send_last_dataset)
        self.send_action.setEnabled(False)

    # ---------------------------------------------------------------- enregistrements
    def eeg_dir(self):
        base = os.path.splitext(os.path.abspath(self.db.path))[0]
        return base + "_eeg"

    def refresh_recordings(self, select_id=None):
        rows = self.db.get_eeg_recordings()
        self.rec_combo.blockSignals(True)
        self.rec_combo.clear()
        for r in rows:
            self.rec_combo.addItem(r["name"], r["id"])
        self.rec_combo.blockSignals(False)
        if not rows:
            self.rec = None
            self.steps = []
            self.raw_orig = self.raw_proc = None
            self.steps_list.clear()
            self.info.setText("")
            self.view.clear(tr("Aucun enregistrement : Fichier EEG › Importer… (EDF, BDF, BrainVision, EEGLAB, FIF)."))
            return
        idx = self.rec_combo.findData(select_id) if select_id is not None else 0
        self.rec_combo.setCurrentIndex(max(idx, 0))
        self._on_rec_changed(self.rec_combo.currentIndex())

    def import_recording(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Importer un enregistrement EEG"), "",
                                              ec.FILE_FILTER + tr(";;Tous les fichiers (*)"))
        if not path:
            return
        self.add_recording(path)

    def add_recording(self, path, name=None):
        name = name or os.path.splitext(os.path.basename(path))[0]
        rec_id = self.db.add_eeg_recording(name, os.path.abspath(path),
                                           datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
        self.refresh_recordings(rec_id)
        return rec_id

    def rename_recording(self):
        if self.rec is None:
            return
        name, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nouveau nom :"), text=self.rec["name"])
        if ok and name.strip():
            self.db.rename_eeg_recording(self.rec["id"], name.strip())
            self.refresh_recordings(self.rec["id"])

    def relocate_recording(self):
        if self.rec is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Localiser le fichier"), os.path.dirname(self.rec["path"]),
                                              ec.FILE_FILTER)
        if path:
            self.db.update_eeg_path(self.rec["id"], os.path.abspath(path))
            self.refresh_recordings(self.rec["id"])

    def delete_recording(self):
        if self.rec is None:
            return
        if QMessageBox.question(self, tr("Retirer"), trf("Retirer « {0} » du projet ?\nLe fichier EEG d'origine n'est pas supprimé.", self.rec['name'])) != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_eeg_recording(self.rec["id"])
        self.refresh_recordings()

    def _on_rec_changed(self, idx):
        if idx < 0:
            return
        self.rec = self.db.get_eeg_recording(self.rec_combo.itemData(idx))
        if self.rec is None:
            return
        try:
            self.steps = json.loads(self.rec["steps_json"] or "[]")
        except ValueError:
            self.steps = []
        self.raw_orig = self.raw_proc = None
        self._proc_key = None
        self._show_steps()
        self.view.clear(tr("Chargement de l'enregistrement…"))
        rec_id, path, steps = self.rec["id"], self.rec["path"], list(self.steps)

        def job():
            raw = ec.load_raw(path)
            proc = ec.apply_pipeline(raw.copy(), steps)
            return rec_id, raw, proc, json.dumps(steps)
        self._start(job, self._loaded, tr("Chargement et prétraitement…"))

    def _loaded(self, res):
        rec_id, raw, proc, key = res
        if self.rec is None or rec_id != self.rec["id"]:
            return
        self.raw_orig, self.raw_proc, self._proc_key = raw, proc, key
        dur = raw.n_times / raw.info["sfreq"]
        self.info.setText(trf("{0} électrodes EEG · {1:.0f} Hz · {2} min {3:.0f} s · ", len(ec.eeg_picks(raw, True)), raw.info['sfreq'], int(dur // 60), dur % 60)
                          + (", ".join(trf("{0} : {1}", k, v) for k, v in ec.event_counts(raw).items()) or tr("aucun événement")))
        self._update_scroll()
        self._refresh_view()

    # ---------------------------------------------------------------- calculs en arrière-plan
    def _start(self, func, on_done, message):
        self.busy.setText("⏳ " + message)
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        w = EEGWorker(func, self)
        self._workers.append(w)

        def finish():
            QApplication.restoreOverrideCursor()
            if w in self._workers:
                self._workers.remove(w)
            w.deleteLater()
            if not self._workers:
                self.busy.setText("")
        w.done.connect(on_done)
        w.error.connect(self._error)
        w.finished.connect(finish)
        w.start()
        return w

    def _error(self, msg):
        if self.raw_orig is None:
            self.view.clear(tr("Le signal n'a pas pu être chargé : ") + msg)
        QMessageBox.warning(self, tr("EEG"), msg)

    def wait_idle(self, timeout_ms=600000):
        """Attend la fin des calculs en cours (tests automatiques)."""
        for w in list(self._workers):
            w.wait(timeout_ms)
        QApplication.processEvents()

    # ---------------------------------------------------------------- visionneuse
    def _current_raw(self):
        return self.raw_proc if self.processed_cb.isChecked() and self.raw_proc is not None else self.raw_orig

    def _window_len(self):
        return float(self.win_combo.currentText().split()[0])

    def _update_scroll(self):
        raw = self.raw_orig
        if raw is None:
            return
        dur = raw.n_times / raw.info["sfreq"]
        self.scroll.blockSignals(True)
        self.scroll.setRange(0, max(0, int(dur - self._window_len())))
        self.scroll.setPageStep(int(self._window_len()))
        self.scroll.blockSignals(False)

    def _on_window_len(self):
        self._update_scroll()
        self._refresh_view()

    def _on_scale(self):
        self.view.scale_uv = float(self.scale_combo.currentText().split()[0])
        self.view.update()

    def _on_nvis(self, n):
        self.view.n_visible = n
        self.view.update()

    def _refresh_view(self):
        raw = self._current_raw()
        if raw is None:
            return
        start = float(self.scroll.value())
        times, data, names = ec.window_data(raw, start, self._window_len())
        self.view.set_window(times, data, names, self._current_bads(), ec.events_in(raw, start, self._window_len()))

    # ---------------------------------------------------------------- chaîne de prétraitement
    def _show_steps(self):
        self.steps_list.clear()
        if not self.steps:
            self.steps_list.addItem(tr("(signal brut)"))
        for i, s in enumerate(self.steps):
            self.steps_list.addItem(f"{i + 1}. {ec.describe_step(s)}")

    def _current_bads(self):
        bads = []
        for s in self.steps:
            if s["op"] == "bads":
                bads = list(s["chs"])
            elif s["op"] == "interpolate":
                bads = []
        return bads

    def _set_steps(self, steps):
        if self.rec is None:
            return
        self.steps = steps
        self.db.update_eeg_steps(self.rec["id"], json.dumps(steps))
        self._show_steps()
        if self.raw_orig is None:
            return
        raw, rec_id, key = self.raw_orig, self.rec["id"], json.dumps(steps)

        def job():
            return rec_id, ec.apply_pipeline(raw.copy(), steps), key
        self._start(job, self._processed, tr("Application du prétraitement…"))

    def _processed(self, res):
        rec_id, proc, key = res
        if self.rec is None or rec_id != self.rec["id"] or key != json.dumps(self.steps):
            return
        self.raw_proc, self._proc_key = proc, key
        self._refresh_view()

    def add_step(self, step):
        if self.rec is None:
            QMessageBox.information(self, tr("EEG"), tr("Importez d'abord un enregistrement."))
            return
        steps = list(self.steps)
        if step["op"] == "bads" and steps and steps[-1]["op"] == "bads":
            steps[-1] = step
        else:
            steps.append(step)
        self._set_steps(steps)

    def undo_step(self):
        if self.steps:
            self._set_steps(self.steps[:-1])

    def reset_steps(self):
        if self.steps and QMessageBox.question(self, tr("Réinitialiser"), tr("Retirer toutes les étapes de prétraitement ?")
                                               ) == QMessageBox.StandardButton.Yes:
            self._set_steps([])

    def toggle_bad(self, name):
        if self.raw_orig is None or name not in self.raw_orig.ch_names:
            return
        if self.raw_orig.get_channel_types([name])[0] != "eeg":
            return
        bads = set(self._current_bads())
        bads.symmetric_difference_update({name})
        self.add_step({"op": "bads", "chs": sorted(bads)})

    def _form(self, title, fields, intro=""):
        if self.rec is None or self.raw_orig is None:
            QMessageBox.information(self, tr("EEG"), tr("Importez ou choisissez d'abord un enregistrement (et attendez la fin du chargement)."))
            return None
        mem = self.memory.get(title, {})
        filled = []
        for f in fields:
            if f[0] not in ("label",) and f[1] in mem:
                f = list(f)
                if f[0] == "combo":
                    if mem[f[1]] in f[3]:
                        f = f[:4] + [mem[f[1]]] + f[5:]
                elif f[0] == "list":
                    f = f[:4] + [[x for x in mem[f[1]] if x in f[3]]]
                else:
                    f[3] = mem[f[1]]
                f = tuple(f)
            filled.append(f)
        dlg = EEGFormDialog(self, title, filled, self.help_provider, self.tutor_hook, intro)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        v = dlg.values()
        self.memory[title] = v
        return v

    def dlg_filter(self):
        v = self._form(tr("Filtrer le signal EEG"), [
            ("double", "lo", tr("Fréquence basse (Hz, 0 = aucune)"), 0.1, 0.0, 100.0, 2),
            ("double", "hi", tr("Fréquence haute (Hz, 0 = aucune)"), 40.0, 0.0, 500.0, 1),
            ("label", tr("Repères : 0,1 – 30/40 Hz pour les ERP ; 1 – 45 Hz pour l'analyse fréquentielle et l'ICA."))])
        if v:
            if not v["lo"] and not v["hi"]:
                return
            self.add_step({"op": "filter", "l_freq": v["lo"] or None, "h_freq": v["hi"] or None})

    def dlg_notch(self):
        v = self._form(tr("Filtre coupe-bande"), [("combo", "f", tr("Fréquence du secteur"), ["50 Hz (Europe, Afrique, Asie)",
                                                                                     tr("60 Hz (Amériques)")])])
        if v:
            self.add_step({"op": "notch", "freq": 50.0 if v["f"].startswith("50") else 60.0})

    def dlg_bads(self):
        if self.raw_orig is None:
            return self._form(tr("Canaux défectueux"), [])
        chans = [self.raw_orig.ch_names[i] for i in ec.eeg_picks(self.raw_orig, True)]
        self.memory.pop(tr("Canaux défectueux"), None)
        v = self._form(tr("Canaux défectueux"), [("list", "chs", tr("Canaux à exclure"), chans, self._current_bads())],
                       tr("Sélectionnez les électrodes au signal plat ou très bruité. Elles seront exclues des analyses ou interpolées (Prétraitement › Interpoler)."))
        if v is not None:
            self.add_step({"op": "bads", "chs": v["chs"]})

    def do_interpolate(self):
        if self.raw_orig is None:
            return
        if not self._current_bads():
            QMessageBox.information(self, tr("Interpoler"), tr("Aucun canal défectueux à interpoler."))
            return
        self.add_step({"op": "interpolate"})

    def dlg_reref(self):
        if self.raw_orig is None:
            return self._form(tr("Re-référencer"), [])
        chans = [self.raw_orig.ch_names[i] for i in ec.eeg_picks(self.raw_orig, True)]
        v = self._form(tr("Re-référencer"), [("combo", "mode", tr("Nouvelle référence"),
                                          [tr("Moyenne de toutes les électrodes"), tr("Électrode(s) choisie(s)")]),
                                         ("list", "chs", tr("Électrode(s) (si choisie(s))"), chans)],
                       tr("La référence moyenne est le choix le plus courant avec beaucoup d'électrodes ; les mastoïdes (TP9/TP10, M1/M2) sont classiques pour certains ERP."))
        if v:
            if v["mode"] == tr("Moyenne de toutes les électrodes"):
                self.add_step({"op": "reref", "ref": "average"})
            elif v["chs"]:
                self.add_step({"op": "reref", "ref": v["chs"]})
            else:
                QMessageBox.information(self, tr("Re-référencer"), tr("Choisissez au moins une électrode."))

    def dlg_resample(self):
        if self.raw_orig is None:
            return self._form(tr("Rééchantillonner"), [])
        sf = self.raw_orig.info["sfreq"]
        v = self._form(tr("Rééchantillonner"), [("double", "sf", tr("Nouvelle fréquence (Hz)"), min(250.0, sf), 50.0, sf, 0)])
        if v and v["sf"] < sf:
            self.add_step({"op": "resample", "sfreq": v["sf"]})

    def dlg_ica(self):
        if self.raw_orig is None:
            return self._form(tr("Analyse en composantes indépendantes"), [])
        others = [c for c, t in zip(self.raw_orig.ch_names, self.raw_orig.get_channel_types()) if t in ("eog", "eeg")]
        default_eog = [c for c, t in zip(self.raw_orig.ch_names, self.raw_orig.get_channel_types()) if t == "eog"]
        v = self._form(tr("Analyse en composantes indépendantes"), [
            ("int", "n", tr("Nombre de composantes"), 15, 2, 128),
            ("combo", "method", tr("Algorithme"), [tr("FastICA"), tr("Infomax")]),
            ("list", "eog", tr("Canaux de référence oculaire (EOG ou Fp1/Fp2)"), others, default_eog),
            ("label", tr("Le calcul peut prendre une minute. Les composantes oculaires sont proposées au retrait ; vous confirmez ensuite lesquelles retirer."))])
        if not v:
            return
        raw = self.raw_proc if self.raw_proc is not None else self.raw_orig
        os.makedirs(self.eeg_dir(), exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        path = os.path.join(self.eeg_dir(), f"rec{self.rec['id']}_{stamp}-ica.fif")
        name, ctx = self.rec["name"], self._context()

        def job():
            return ec.fit_ica(raw, name, v["n"], v["eog"], v["method"], out_path=path), ctx
        self._start(job, self._ica_done, tr("Décomposition ICA en cours…"))

    def _ica_done(self, res):
        r, ctx = res
        self._publish(r, ctx)
        info = r.ica
        labels = [f"ICA{i:03d}" for i in range(info["n"])]
        dlg = EEGFormDialog(self, tr("Composantes à retirer"), [
            ("list", "ex", tr("Composantes à retirer"), labels, [labels[i] for i in info["suggested"]]),
            ("label", tr("Vérifiez les topographies et les décours dans « Résultats » : ne retirez que les composantes clairement artéfactuelles (clignements : topographie frontale, pics brefs)."))],
            self.help_provider, None)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            ex = [labels.index(x) for x in dlg.values()["ex"]]
            self.add_step({"op": "ica", "file": info["file"], "exclude": ex})

    # ---------------------------------------------------------------- analyses
    def _context(self):
        return trf("EEG : {0} ; prétraitement : ", self.rec['name']) + (
            " → ".join(ec.describe_step(s) for s in self.steps) or tr("aucun"))

    def _publish(self, result, context):
        self.analysis_count += 1
        self.quant.add_result(result, context)
        if self.show_tab:
            self.show_tab(self.quant)
        ds = getattr(result, "dataset", None)
        if ds is not None:
            self.last_dataset = ds
            self.send_action.setEnabled(True)

    def _run_analysis(self, func, message, send=False):
        if self.raw_proc is None:
            QMessageBox.information(self, tr("EEG"), tr("Le signal est encore en cours de chargement."))
            return
        raw, ctx = self.raw_proc, self._context()

        def job():
            return func(raw), ctx, send
        self._start(job, self._analysis_done, message)

    def _analysis_done(self, res):
        r, ctx, send = res
        self._publish(r, ctx)
        if send and getattr(r, "dataset", None) is not None:
            self.send_last_dataset()

    def do_summary(self):
        if self.rec is None or self.raw_proc is None:
            QMessageBox.information(self, tr("EEG"), tr("Importez ou choisissez d'abord un enregistrement."))
            return
        name, steps = self.rec["name"], list(self.steps)
        self._run_analysis(lambda raw: ec.summary(raw, name, steps), tr("Calcul des informations…"))

    def _conditions(self):
        _, event_id = ec.get_events(self.raw_proc if self.raw_proc is not None else self.raw_orig)
        return list(event_id)

    def _default_conditions(self, conds):
        """Les deux conditions les plus fréquentes, dans l'ordre de la liste (choix par défaut des boîtes ERP)."""
        events, event_id = ec.get_events(self.raw_proc if self.raw_proc is not None else self.raw_orig)
        counts = {name: int((events[:, 2] == code).sum()) for name, code in event_id.items()} if len(events) else {}
        top = sorted(conds, key=lambda c: -counts.get(c, 0))[:2]
        return [c for c in conds if c in top]

    def _eeg_channels(self):
        raw = self.raw_proc if self.raw_proc is not None else self.raw_orig
        return [raw.ch_names[i] for i in ec.eeg_picks(raw)]

    def dlg_erp(self):
        if self.raw_proc is None:
            return self._form(tr("Potentiels évoqués (ERP)"), [])
        conds = self._conditions()
        if not conds:
            QMessageBox.information(self, tr("ERP"), tr("Cet enregistrement ne contient aucun événement (marqueur)."))
            return
        chans = self._eeg_channels()
        v = self._form(tr("Potentiels évoqués (ERP)"), [
            ("list", "conds", tr("Conditions (événements)"), conds, self._default_conditions(conds)),
            ("list", "chs", tr("Électrodes à tracer"), chans, [c for c in ("Pz", "Cz", "Fz") if c in chans][:2]),
            ("double", "tmin", tr("Début de l'époque (s)"), -0.2, -2.0, 0.0, 2),
            ("double", "tmax", tr("Fin de l'époque (s)"), 0.8, 0.05, 5.0, 2),
            ("check", "base", tr("Correction de ligne de base (période avant 0)"), True),
            ("double", "rej", tr("Rejet si amplitude crête à crête > (µV, 0 = aucun)"), 100.0, 0.0, 2000.0, 0),
            ("double", "w0", tr("Fenêtre de mesure : début (s)"), 0.25, -2.0, 5.0, 3),
            ("double", "w1", tr("Fenêtre de mesure : fin (s)"), 0.5, -2.0, 5.0, 3),
            ("check", "send", tr("Envoyer les amplitudes essai par essai dans l'affichage des données"), False)])
        if not v:
            return
        if not v["conds"]:
            QMessageBox.information(self, tr("ERP"), tr("Choisissez au moins une condition."))
            return
        name, steps = self.rec["name"], list(self.steps)
        self._run_analysis(lambda raw: ec.erp(raw, name, v["conds"], v["tmin"], v["tmax"], v["base"], v["rej"],
                                              v["chs"], (v["w0"], v["w1"]), True, steps),
                           tr("Calcul des potentiels évoqués…"), v["send"])

    def dlg_band(self):
        if self.raw_proc is None:
            return self._form(tr("Puissance par bande de fréquences"), [])
        conds = self._conditions()
        v = self._form(tr("Puissance par bande de fréquences"), [
            ("double", "fmin", tr("Fréquence minimale (Hz)"), 1.0, 0.1, 100.0, 1),
            ("double", "fmax", tr("Fréquence maximale (Hz)"), 45.0, 2.0, 250.0, 1),
            ("combo", "mode", tr("Puissance"), [tr("Relative (% du total)"), tr("Absolue (µV²)")]),
            ("check", "cond", tr("Par condition (époques après chaque événement)"), False),
            ("list", "chs", tr("Électrodes (par condition)"), self._eeg_channels(), []),
            ("double", "tmin", tr("Époque : début (s)"), 0.0, -5.0, 10.0, 2),
            ("double", "tmax", tr("Époque : fin (s)"), 1.0, 0.1, 30.0, 2),
            ("check", "send", tr("Envoyer les puissances dans l'affichage des données"), False)])
        if not v:
            return
        if v["cond"] and not conds:
            QMessageBox.information(self, tr("Puissance"), tr("Aucun événement : décochez « Par condition »."))
            return
        name, steps = self.rec["name"], list(self.steps)
        self._run_analysis(lambda raw: ec.band_power(raw, name, v["fmin"], v["fmax"], None, v["mode"].startswith("Rel"),
                                                     v["chs"], v["cond"], v["tmin"], v["tmax"], steps),
                           tr("Calcul du spectre…"), v["send"])

    def dlg_tfr(self):
        if self.raw_proc is None:
            return self._form(tr("Temps-fréquence"), [])
        conds = self._conditions()
        if not conds:
            QMessageBox.information(self, tr("Temps-fréquence"), tr("Cet enregistrement ne contient aucun événement."))
            return
        chans = self._eeg_channels()
        v = self._form(tr("Temps-fréquence"), [
            ("list", "conds", tr("Conditions"), conds, self._default_conditions(conds)),
            ("combo", "ch", tr("Électrode"), chans, "Pz" if "Pz" in chans else chans[0]),
            ("double", "fmin", tr("Fréquence minimale (Hz)"), 4.0, 1.0, 100.0, 1),
            ("double", "fmax", tr("Fréquence maximale (Hz)"), 30.0, 2.0, 200.0, 1),
            ("double", "tmin", tr("Début (s)"), -0.5, -3.0, 0.0, 2),
            ("double", "tmax", tr("Fin (s)"), 1.0, 0.1, 5.0, 2),
            ("combo", "base", tr("Correction de ligne de base"), [tr("Log-ratio"), tr("Pourcentage"), tr("Score Z"), tr("Aucune")])])
        if not v:
            return
        name, steps = self.rec["name"], list(self.steps)
        self._run_analysis(lambda raw: ec.time_frequency(raw, name, v["conds"], v["ch"], v["fmin"], v["fmax"],
                                                         v["tmin"], v["tmax"], v["base"], steps),
                           tr("Calcul temps-fréquence…"))

    def send_last_dataset(self):
        if self.last_dataset is None:
            QMessageBox.information(self, tr("EEG"), tr("Lancez d'abord une analyse qui produit des mesures (ERP, puissance)."))
            return
        name, frame, labels = self.last_dataset
        try:
            self.quant.add_frame_dataset(name, frame, labels)
        except (ValueError, AnalysisError) as e:
            QMessageBox.warning(self, tr("EEG"), str(e))
            return
        if self.show_tab:
            self.show_tab(self.quant)
