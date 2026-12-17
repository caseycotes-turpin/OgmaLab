# -*- coding: utf-8 -*-
"""Onglet « 👁 Oculométrie » d'OgmaLab (phase 4).

Enregistrements oculométriques du projet (Tobii, EyeLink .asc, Pupil Labs, CSV), image du stimulus avec les
zones d'intérêt (dessinées à la souris) et les fixations de l'essai courant, réglages (géométrie de l'écran,
détection) et analyses. Les résultats s'affichent dans « Résultats » (onglet Données quantitatives) et les
mesures peuvent être envoyées dans l'affichage des données. Calculs dans `workers.AnalysisWorker`.
"""
from i18n import tr, trf  # noqa: E402,F401
import datetime
import json
import os

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QGraphicsEllipseItem, QGraphicsLineItem,
    QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout, QInputDialog, QLabel,
    QListWidget, QListWidgetItem, QMenuBar, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget,
)

import eye_core as ey
from eeg_window import EEGFormDialog
from quant_stats import PALETTE, AnalysisError
from workers import AnalysisWorker
import theme


class StimulusView(QGraphicsView):
    """Image du stimulus (coordonnées écran), zones d'intérêt et fixations ; glisser = dessiner une zone."""
    aoiDrawn = Signal(QRectF, bool)      # rectangle (px écran), ellipse ?

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(self.renderHints().__class__.Antialiasing, True)
        self.setBackgroundBrush(QBrush(QColor(theme.color("scene_bg"))))
        self.draw_mode = False
        self.ellipse = False
        self._start = None
        self._rubber = None
        self.screen = (1920.0, 1080.0)

    def show_stimulus(self, screen, image, aois, fixations=None, show_fix=True):
        sc = self.scene()
        sc.clear()
        self._rubber = None
        w, h = screen
        self.screen = (w, h)
        sc.setSceneRect(0, 0, w, h)
        sc.addRect(0, 0, w, h, QPen(QColor("#999999")), QBrush(QColor("white")))
        if image and os.path.exists(image):
            pm = QPixmap(image)
            if not pm.isNull():
                item = sc.addPixmap(pm.scaled(int(w), int(h), Qt.AspectRatioMode.IgnoreAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation))
                item.setPos(0, 0)
        else:
            t = sc.addSimpleText(tr("Pas d'image de stimulus : Réglages › Image du stimulus…"))
            t.setPos(40, 40)
            f = QFont()
            f.setPointSize(28)
            t.setFont(f)
        for k, a in enumerate(aois):
            col = QColor(PALETTE[k % len(PALETTE)])
            pen = QPen(col, 4)
            fill = QColor(col)
            fill.setAlpha(30)
            rect = QRectF(a["x"], a["y"], a["w"], a["h"])
            item = QGraphicsEllipseItem(rect) if a.get("shape") == "ellipse" else QGraphicsRectItem(rect)
            item.setPen(pen)
            item.setBrush(QBrush(fill))
            sc.addItem(item)
            lab = QGraphicsSimpleTextItem(a["name"])
            f = QFont()
            f.setPointSize(22)
            f.setBold(True)
            lab.setFont(f)
            lab.setBrush(QBrush(col))
            lab.setPos(a["x"] + 6, a["y"] + 4)
            sc.addItem(lab)
        if fixations is not None and show_fix and len(fixations):
            prev = None
            for k, (_, f) in enumerate(fixations.iterrows()):
                if prev is not None:
                    line = QGraphicsLineItem(prev[0], prev[1], f["x"], f["y"])
                    line.setPen(QPen(QColor(255, 200, 40, 200), 3))
                    sc.addItem(line)
                r = 8 + min(f["duration"], 800) / 18
                e = QGraphicsEllipseItem(f["x"] - r, f["y"] - r, 2 * r, 2 * r)
                e.setPen(QPen(QColor("black"), 1.5))
                e.setBrush(QBrush(QColor(224, 123, 57, 150)))
                sc.addItem(e)
                n = QGraphicsSimpleTextItem(str(k + 1))
                ft = QFont()
                ft.setPointSize(14)
                n.setFont(ft)
                n.setPos(f["x"] - 8, f["y"] - 12)
                sc.addItem(n)
                prev = (f["x"], f["y"])
        self.fitInView(sc.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def mousePressEvent(self, ev):
        if self.draw_mode and ev.button() == Qt.MouseButton.LeftButton:
            self._start = self.mapToScene(ev.position().toPoint())
            self._rubber = self.scene().addRect(QRectF(self._start, self._start), QPen(QColor("#C44E52"), 3,
                                                                                       Qt.PenStyle.DashLine))
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._start is not None and self._rubber is not None:
            self._rubber.setRect(QRectF(self._start, self.mapToScene(ev.position().toPoint())).normalized())
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._start is not None and self._rubber is not None:
            rect = self._rubber.rect()
            self._start = None
            if rect.width() > 10 and rect.height() > 10:
                self.aoiDrawn.emit(rect.intersected(QRectF(0, 0, *self.screen)), self.ellipse)
            else:
                self.scene().removeItem(self._rubber)
            self._rubber = None
            return
        super().mouseReleaseEvent(ev)


class EyeWorkspace(QWidget):
    def __init__(self, db, quant_workspace, parent=None):
        super().__init__(parent)
        self.db = db
        self.quant = quant_workspace
        self.help_provider = None
        self.tutor_hook = None
        self.show_tab = None
        self.rec_row = None
        self.rec = None
        self.settings = {}
        self._workers = []
        self.last_dataset = None
        self.memory = {}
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
        bar.addWidget(QLabel(tr("Essai :")))
        self.trial_combo = QComboBox()
        self.trial_combo.setMinimumWidth(200)
        self.trial_combo.currentIndexChanged.connect(self._refresh_view)
        bar.addWidget(self.trial_combo)
        self.info = QLabel("")
        self.info.setStyleSheet(f"color:{theme.color('accent')}")
        bar.addWidget(self.info, 1)
        lay.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ctrl = QHBoxLayout()
        self.draw_btn = QPushButton(tr("✏️ Dessiner une zone"))
        self.draw_btn.setCheckable(True)
        self.draw_btn.toggled.connect(self._toggle_draw)
        ctrl.addWidget(self.draw_btn)
        self.shape_combo = QComboBox()
        self.shape_combo.addItems([tr("Rectangle"), tr("Ellipse")])
        ctrl.addWidget(self.shape_combo)
        self.fix_cb = QCheckBox(tr("Afficher les fixations de l'essai"))
        self.fix_cb.setChecked(True)
        self.fix_cb.toggled.connect(self._refresh_view)
        ctrl.addWidget(self.fix_cb)
        ctrl.addStretch(1)
        ll.addLayout(ctrl)
        self.view = StimulusView()
        self.view.aoiDrawn.connect(self._aoi_drawn)
        ll.addWidget(self.view, 1)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QLabel(tr("<b>Zones d'intérêt</b> de ce stimulus")))
        self.aoi_list = QListWidget()
        rl.addWidget(self.aoi_list, 1)
        h = QHBoxLayout()
        b = QPushButton(tr("Renommer"))
        b.clicked.connect(self.rename_aoi)
        h.addWidget(b)
        b = QPushButton(tr("Supprimer"))
        b.clicked.connect(self.delete_aoi)
        h.addWidget(b)
        rl.addLayout(h)
        self.scope_combo = QComboBox()
        self.scope_combo.addItems([tr("Zones communes à tous les essais"), tr("Zones propres à la condition de l'essai"),
                                   tr("Zones propres à cet essai")])
        rl.addWidget(QLabel(tr("Les nouvelles zones s'appliquent à :")))
        rl.addWidget(self.scope_combo)
        self.busy = QLabel("")
        self.busy.setStyleSheet(f"color:{theme.color('busy')}")
        self.busy.setWordWrap(True)
        rl.addWidget(self.busy)
        split.addWidget(right)
        split.setSizes([950, 300])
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
        m = self.menubar.addMenu(tr("Fichier oculométrie"))
        self._act(m, tr("Importer un enregistrement (Tobii, EyeLink .asc, Pupil Labs, CSV)…"), self.import_recording)
        self._act(m, tr("Renommer l'enregistrement…"), self.rename_recording)
        self._act(m, tr("Localiser le fichier d'origine…"), self.relocate_recording)
        self._act(m, tr("Retirer l'enregistrement du projet"), self.delete_recording)
        m = self.menubar.addMenu(tr("Réglages"))
        self._act(m, tr("Géométrie de l'écran…"), self.dlg_geometry)
        self._act(m, tr("Détection des fixations…"), self.dlg_detection)
        self._act(m, tr("Image du stimulus…"), self.dlg_image)
        m = self.menubar.addMenu(tr("Analyse oculométrique"))
        self._act(m, tr("Fixations et saccades"), self.do_summary)
        self._act(m, tr("Zones d'intérêt (AOI)…"), self.dlg_aoi)
        self._act(m, tr("Carte de chaleur…"), self.dlg_heatmap)
        self._act(m, tr("Parcours oculaire de l'essai affiché"), self.do_scanpath)
        self._act(m, tr("Pupillométrie…"), self.dlg_pupil)
        m.addSeparator()
        self.send_action = self._act(m, tr("Envoyer les dernières mesures vers l'affichage des données"),
                                     self.send_last_dataset)
        self.send_action.setEnabled(False)

    # ---------------------------------------------------------------- enregistrements
    def refresh_recordings(self, select_id=None):
        rows = self.db.get_eye_recordings()
        self.rec_combo.blockSignals(True)
        self.rec_combo.clear()
        for r in rows:
            self.rec_combo.addItem(r["name"], r["id"])
        self.rec_combo.blockSignals(False)
        if not rows:
            self.rec_row = self.rec = None
            self.trial_combo.clear()
            self.aoi_list.clear()
            self.info.setText(tr("Aucun enregistrement : Fichier oculométrie › Importer…"))
            self.view.show_stimulus((1920, 1080), None, [])
            return
        idx = self.rec_combo.findData(select_id) if select_id is not None else 0
        self.rec_combo.setCurrentIndex(max(idx, 0))
        self._on_rec_changed(self.rec_combo.currentIndex())

    def import_recording(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Importer un enregistrement oculométrique"), "",
                                              ey.FILE_FILTER + tr(";;Tous les fichiers (*)"))
        if not path:
            return
        dlg = EEGFormDialog(self, tr("Importer un enregistrement oculométrique"), [
            ("combo", "fmt", tr("Format"), ey.FORMATS, ey.FORMATS[0]),
            ("int", "sw", tr("Largeur de l'écran (px)"), 1920, 320, 10000),
            ("int", "sh", tr("Hauteur de l'écran (px)"), 1080, 240, 10000),
            ("double", "cm", tr("Largeur visible de l'écran (cm)"), 53.0, 5.0, 500.0, 1),
            ("double", "dist", tr("Distance œil-écran (cm)"), 60.0, 10.0, 500.0, 0),
            ("label", tr("La géométrie sert à convertir les pixels en degrés d'angle visuel (détection des fixations). Elle reste modifiable dans Réglages."))], self.help_provider, self.tutor_hook)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        v = dlg.values()
        fmt_name = ey.sniff_format(path) if v["fmt"] == ey.FORMATS[0] else v["fmt"]
        settings = {"geometry": {"screen_w": v["sw"], "screen_h": v["sh"], "screen_cm": v["cm"],
                                 "distance_cm": v["dist"]}, "detection": {"method": "I-VT", "velocity": 30.0,
                                                                         "min_dur": 60.0}, "stimuli": {}}
        self.add_recording(path, fmt_name, settings)

    def add_recording(self, path, fmt_name, settings, name=None):
        name = name or os.path.splitext(os.path.basename(path))[0]
        rec_id = self.db.add_eye_recording(name, os.path.abspath(path), fmt_name, json.dumps(settings),
                                           datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
        self.refresh_recordings(rec_id)
        return rec_id

    def rename_recording(self):
        if self.rec_row is None:
            return
        name, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nouveau nom :"), text=self.rec_row["name"])
        if ok and name.strip():
            self.db.rename_eye_recording(self.rec_row["id"], name.strip())
            self.refresh_recordings(self.rec_row["id"])

    def relocate_recording(self):
        if self.rec_row is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Localiser le fichier"), os.path.dirname(self.rec_row["path"]),
                                              ey.FILE_FILTER)
        if path:
            self.db.update_eye_path(self.rec_row["id"], os.path.abspath(path))
            self.refresh_recordings(self.rec_row["id"])

    def delete_recording(self):
        if self.rec_row is None:
            return
        if QMessageBox.question(self, tr("Retirer"), trf("Retirer « {0} » du projet ?\nLe fichier d'origine n'est pas supprimé.", self.rec_row['name'])) != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_eye_recording(self.rec_row["id"])
        self.refresh_recordings()

    def _on_rec_changed(self, idx):
        if idx < 0:
            return
        self.rec_row = self.db.get_eye_recording(self.rec_combo.itemData(idx))
        if self.rec_row is None:
            return
        try:
            self.settings = json.loads(self.rec_row["settings_json"] or "{}")
        except ValueError:
            self.settings = {}
        self.rec = None
        self.trial_combo.clear()
        self.info.setText(tr("Chargement…"))
        rec_id, path, fmt_name, geom = self.rec_row["id"], self.rec_row["path"], self.rec_row["format"], \
            self.settings.get("geometry")
        self._start(lambda: (rec_id, ey.load(path, fmt_name, geom)), self._loaded, tr("Lecture du fichier…"))

    def _loaded(self, res):
        rec_id, rec = res
        if self.rec_row is None or rec_id != self.rec_row["id"]:
            return
        self.rec = rec
        g = self.settings.setdefault("geometry", dict(ey.DEFAULT_GEOMETRY))
        for k in ("screen_w", "screen_h"):
            if k in rec.meta and not g.get("_set"):
                g[k] = rec.meta[k]
        self.trial_combo.blockSignals(True)
        self.trial_combo.clear()
        for t in rec.trials():
            cond = rec.condition_of(t)
            self.trial_combo.addItem(f"{t} ({cond})" if cond else t, t)
        self.trial_combo.blockSignals(False)
        loss = float((rec.samples["x"].isna() | rec.samples["y"].isna()).mean() * 100)
        dur = (rec.samples["time"].iloc[-1] - rec.samples["time"].iloc[0]) / 1000
        self.info.setText(trf("{0} · {1:.0f} Hz · {2:.0f} s · {3} essai(s) · {4:.1f} % de données perdues", rec.meta.get('format', ''), rec.rate, dur, len(rec.trials()), loss))
        self._refresh_view()

    # ---------------------------------------------------------------- calculs
    def _start(self, func, on_done, message):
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
        w.error.connect(self._error)
        w.finished.connect(finish)
        w.start()
        return w

    def _error(self, msg):
        if self.rec is None:
            self.info.setText(tr("Lecture impossible."))
        QMessageBox.warning(self, tr("Oculométrie"), msg)

    def wait_idle(self, timeout_ms=600000):
        for w in list(self._workers):
            w.wait(timeout_ms)
        QApplication.processEvents()

    def _save_settings(self):
        if self.rec_row is not None:
            self.db.update_eye_settings(self.rec_row["id"], json.dumps(self.settings))

    # ---------------------------------------------------------------- vue du stimulus
    def current_trial(self):
        return self.trial_combo.currentData()

    def _geom(self):
        return {**ey.DEFAULT_GEOMETRY, **(self.rec.meta if self.rec else {}), **(self.settings.get("geometry") or {})}

    def _refresh_view(self):
        if self.rec is None:
            return
        trial_id = self.current_trial()
        if trial_id is None:
            return
        cond = self.rec.condition_of(trial_id)
        stim = ey.stimulus_for(self.settings, trial_id, cond)
        g = self._geom()
        fx = None
        if self.fix_cb.isChecked():
            try:
                fx = ey.trial_fixations(self.rec, trial_id, self.settings)[0]
            except (AnalysisError, ValueError, KeyError):
                fx = None
        self.view.show_stimulus((g["screen_w"], g["screen_h"]), stim.get("image"), stim.get("aois") or [], fx)
        self.aoi_list.clear()
        key = ey.stimulus_key(self.settings, trial_id, cond)
        for a in stim.get("aois") or []:
            it = QListWidgetItem(trf("{0}  ({1}, {2} × {3} px)", a['name'], 'ellipse' if a.get('shape') == 'ellipse' else 'rectangle', int(a['w']), int(a['h'])))
            it.setData(Qt.ItemDataRole.UserRole, a["name"])
            self.aoi_list.addItem(it)
        self.aoi_list.setToolTip(trf("Zones enregistrées sous : {0}", tr("tous les essais") if key == '*' else key))

    def _toggle_draw(self, on):
        self.view.draw_mode = on
        self.view.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)

    def _scope_key(self):
        trial_id = self.current_trial()
        idx = self.scope_combo.currentIndex()
        if idx == 2 and trial_id:
            return trial_id
        if idx == 1 and trial_id and self.rec.condition_of(trial_id):
            return self.rec.condition_of(trial_id)
        return "*"

    def add_aoi(self, name, x, y, w, h, shape="rect", key=None):
        if self.rec is None:
            return
        key = key or self._scope_key()
        stim = self.settings.setdefault("stimuli", {}).setdefault(key, {})
        current = ey.stimulus_for(self.settings, self.current_trial(), self.rec.condition_of(self.current_trial()))
        aois = stim.setdefault("aois", [dict(a) for a in current["aois"]] if not stim.get("aois") else [])
        aois[:] = [a for a in aois if a["name"] != name] + [{"name": name, "shape": shape, "x": float(x),
                                                              "y": float(y), "w": float(w), "h": float(h)}]
        self._save_settings()
        self._refresh_view()

    def _aoi_drawn(self, rect, ellipse):
        name, ok = QInputDialog.getText(self, tr("Nouvelle zone d'intérêt"), tr("Nom de la zone :"))
        if ok and name.strip():
            self.add_aoi(name.strip(), rect.x(), rect.y(), rect.width(), rect.height(),
                         "ellipse" if self.shape_combo.currentText() == tr("Ellipse") else "rect")
        else:
            self._refresh_view()

    def _aoi_store(self):
        trial_id = self.current_trial()
        key = ey.stimulus_key(self.settings, trial_id, self.rec.condition_of(trial_id))
        return self.settings.setdefault("stimuli", {}).setdefault(key, {}).setdefault("aois", [])

    def rename_aoi(self):
        it = self.aoi_list.currentItem()
        if it is None or self.rec is None:
            return
        old = it.data(Qt.ItemDataRole.UserRole)
        name, ok = QInputDialog.getText(self, tr("Renommer la zone"), tr("Nouveau nom :"), text=old)
        if ok and name.strip():
            for a in self._aoi_store():
                if a["name"] == old:
                    a["name"] = name.strip()
            self._save_settings()
            self._refresh_view()

    def delete_aoi(self):
        it = self.aoi_list.currentItem()
        if it is None or self.rec is None:
            return
        name = it.data(Qt.ItemDataRole.UserRole)
        store = self._aoi_store()
        store[:] = [a for a in store if a["name"] != name]
        self._save_settings()
        self._refresh_view()

    # ---------------------------------------------------------------- réglages
    def _need_rec(self):
        if self.rec is None:
            QMessageBox.information(self, tr("Oculométrie"), tr("Importez ou choisissez d'abord un enregistrement (et attendez la fin du chargement)."))
            return False
        return True

    def _form(self, title, fields, intro=""):
        if not self._need_rec():
            return None
        dlg = EEGFormDialog(self, title, fields, self.help_provider, self.tutor_hook, intro)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return dlg.values()

    def dlg_geometry(self):
        g = self._geom()
        v = self._form(tr("Géométrie de l'écran"), [
            ("int", "sw", tr("Largeur de l'écran (px)"), int(g["screen_w"]), 320, 10000),
            ("int", "sh", tr("Hauteur de l'écran (px)"), int(g["screen_h"]), 240, 10000),
            ("double", "cm", tr("Largeur visible de l'écran (cm)"), float(g["screen_cm"]), 5.0, 500.0, 1),
            ("double", "dist", tr("Distance œil-écran (cm)"), float(g["distance_cm"]), 10.0, 500.0, 0)])
        if v:
            self.settings["geometry"] = {"screen_w": v["sw"], "screen_h": v["sh"], "screen_cm": v["cm"],
                                         "distance_cm": v["dist"], "_set": True}
            self._save_settings()
            self._refresh_view()

    def dlg_detection(self):
        d = self.settings.get("detection") or {}
        v = self._form(tr("Détection des fixations"), [
            ("combo", "method", tr("Algorithme"), ["I-VT", "I-DT"], d.get("method", "I-VT")),
            ("double", "vel", tr("Seuil de vitesse I-VT (°/s)"), float(d.get("velocity", 30.0)), 5.0, 300.0, 0),
            ("double", "disp", tr("Dispersion maximale I-DT (°)"), float(d.get("dispersion", 1.0)), 0.1, 5.0, 2),
            ("double", "min", tr("Durée minimale d'une fixation (ms)"), float(d.get("min_dur", 60.0)), 20.0, 500.0, 0)])
        if v:
            self.settings["detection"] = {"method": v["method"], "velocity": v["vel"], "dispersion": v["disp"],
                                          "min_dur": v["min"]}
            self._save_settings()
            self._refresh_view()

    def dlg_image(self):
        if not self._need_rec():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Image du stimulus"), "", tr("Images (*.png *.jpg *.jpeg *.bmp)"))
        if not path:
            return
        trial_id = self.current_trial()
        cond = self.rec.condition_of(trial_id)
        choices = [tr("Tous les essais")] + ([trf("Les essais de la condition « {0} »", cond)] if cond else []) + \
            [trf("Cet essai seulement ({0})", trial_id)]
        choice, ok = QInputDialog.getItem(self, tr("Image du stimulus"), tr("Utiliser cette image pour :"), choices, 0, False)
        if not ok:
            return
        key = "*" if choice == choices[0] else (cond if cond and choice == choices[1] else trial_id)
        self.settings.setdefault("stimuli", {}).setdefault(key, {})["image"] = os.path.abspath(path)
        self._save_settings()
        self._refresh_view()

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
        rec, settings = self.rec, json.loads(json.dumps(self.settings))
        ctx = trf("Oculométrie : {0}", self.rec_row['name'])

        def job():
            return func(rec, settings), ctx, send
        self._start(job, self._done, message)

    def _done(self, res):
        r, ctx, send = res
        self._publish(r, ctx)
        if send and getattr(r, "dataset", None) is not None:
            self.send_last_dataset()

    def do_summary(self):
        if self.rec_row is None:
            return self._need_rec()
        name = self.rec_row["name"]
        self._run(lambda rec, st: ey.summary(rec, name, st), tr("Détection des fixations…"))

    def dlg_aoi(self):
        v = self._form(tr("Zones d'intérêt (AOI)"), [
            ("check", "send", tr("Envoyer les mesures (une ligne par essai et par zone) dans l'affichage des données"),
             False)])
        if v is None:
            return
        name = self.rec_row["name"]
        self._run(lambda rec, st: ey.aoi_metrics(rec, name, st), tr("Calcul des mesures par zone…"), v["send"])

    def dlg_heatmap(self):
        v = self._form(tr("Carte de chaleur"), [("double", "sigma", tr("Lissage (degrés d'angle visuel)"), 1.5, 0.3, 5.0, 1)])
        if v is None:
            return
        name = self.rec_row["name"]
        self._run(lambda rec, st: ey.heatmap(rec, name, st, None, v["sigma"]), tr("Calcul de la carte de chaleur…"))

    def do_scanpath(self):
        if not self._need_rec():
            return
        name, trial_id = self.rec_row["name"], self.current_trial()
        self._run(lambda rec, st: ey.scanpath(rec, name, st, trial_id), tr("Tracé du parcours…"))

    def dlg_pupil(self):
        v = self._form(tr("Pupillométrie"), [
            ("double", "base", tr("Ligne de base : début de l'essai (ms)"), 200.0, 50.0, 2000.0, 0),
            ("double", "w0", tr("Fenêtre de mesure : début (ms)"), 500.0, 0.0, 20000.0, 0),
            ("double", "w1", tr("Fenêtre de mesure : fin (ms)"), 3000.0, 100.0, 60000.0, 0),
            ("check", "send", tr("Envoyer les mesures par essai dans l'affichage des données"), False)])
        if v is None:
            return
        if v["w1"] <= v["w0"]:
            QMessageBox.information(self, tr("Pupillométrie"), tr("La fin de la fenêtre doit suivre son début."))
            return
        name = self.rec_row["name"]
        self._run(lambda rec, st: ey.pupil(rec, name, st, v["base"], (v["w0"], v["w1"])), tr("Pupillométrie…"), v["send"])

    def send_last_dataset(self):
        if self.last_dataset is None:
            QMessageBox.information(self, tr("Oculométrie"), tr("Lancez d'abord une analyse qui produit des mesures."))
            return
        name, frame, labels = self.last_dataset
        try:
            self.quant.add_frame_dataset(name, frame, labels)
        except (ValueError, AnalysisError) as e:
            QMessageBox.warning(self, tr("Oculométrie"), str(e))
            return
        if self.show_tab:
            self.show_tab(self.quant)
