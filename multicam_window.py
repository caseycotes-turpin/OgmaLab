"""OgmaLab – lecture synchronisée de 2 à 4 caméras.

Un groupe réunit plusieurs vidéos du projet ; la première est la référence (son, annotations). Chaque autre caméra a
un décalage offset_ms : temps de cette caméra quand la référence est à 0 (calculé par le son ou réglé à la main).
Une seule horloge (celle de la référence) pilote toutes les caméras ; une petite boucle corrige la dérive.
"""
from i18n import tr, trf  # noqa: E402,F401
import os

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressDialog, QPushButton, QSlider, QSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ui_components import AnnotationDialog, VideoDrawView, mmss
from workers import SyncWorker

DRIFT_MS = 120          # écart toléré avant de recaler une caméra secondaire
MAX_CAMERAS = 4


class NewGroupDialog(QDialog):
    """Choix du nom et des vidéos (2 à 4) d'un groupe ; la première cochée est la référence."""

    def __init__(self, videos, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Nouveau groupe multi-caméras"))
        lay = QVBoxLayout(self)
        self.name = QLineEdit(tr("Séance"))
        lay.addWidget(QLabel(tr("Nom du groupe :")))
        lay.addWidget(self.name)
        lay.addWidget(QLabel(tr("Vidéos (2 à 4) ; la première cochée sert de référence (son, annotations) :")))
        self.list = QListWidget()
        for d in videos:
            item = QListWidgetItem(d["name"])
            item.setData(Qt.UserRole, d["id"])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.list.addItem(item)
        lay.addWidget(self.list)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self._validate)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def chosen(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.Checked]

    def _validate(self):
        n = len(self.chosen())
        if not 2 <= n <= MAX_CAMERAS:
            QMessageBox.information(self, self.windowTitle(), tr("Cochez de 2 à 4 vidéos."))
            return
        if not self.name.text().strip():
            return
        self.accept()


class MultiCamDialog(QDialog):
    def __init__(self, db, main_window):
        super().__init__(main_window)
        self.db, self.main = db, main_window
        self.setWindowTitle(tr("Multi-caméras synchronisées"))
        self.resize(1200, 820)
        self.group_id = None
        self.members = []                # lignes de get_media_group_members
        self.players, self.views, self.labels = [], [], []
        self.audio = QAudioOutput(self)
        self.worker = None

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("Groupe :")))
        self.group_combo = QComboBox()
        self.group_combo.currentIndexChanged.connect(self._on_group)
        top.addWidget(self.group_combo, 1)
        b_new = QPushButton(tr("➕ Nouveau groupe…"))
        b_new.clicked.connect(self.new_group)
        b_del = QPushButton(tr("🗑️ Supprimer le groupe"))
        b_del.clicked.connect(self.delete_group)
        b_ren = QPushButton(tr("✏️ Renommer"))
        b_ren.clicked.connect(self.rename_group)
        top.addWidget(b_new)
        top.addWidget(b_ren)
        top.addWidget(b_del)
        lay.addLayout(top)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.grid_host, 1)

        ctrl = QHBoxLayout()
        self.btn_play = QPushButton("▶️")
        self.btn_play.clicked.connect(self.toggle_play)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.sliderMoved.connect(self.seek)
        self.time_label = QLabel("00:00")
        self.btn_note = QPushButton(tr("🔖 Annoter ce moment"))
        self.btn_note.setToolTip(tr("L'annotation est rattachée à la vidéo de référence, au temps de référence"))
        self.btn_note.clicked.connect(self.annotate)
        b_open = QPushButton(tr("🎬 Ouvrir la référence ici"))
        b_open.setToolTip(tr("Ouvre la vidéo de référence dans l'onglet Multimédia, au même moment"))
        b_open.clicked.connect(self.open_reference)
        for w in (self.btn_play, self.slider, self.time_label, self.btn_note, b_open):
            ctrl.addWidget(w, 1 if w is self.slider else 0)
        lay.addLayout(ctrl)

        lay.addWidget(QLabel(tr("<b>Décalages</b> (temps de chaque caméra quand la référence est à 0, en ms) :")))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr("Caméra"), tr("Décalage (ms)"), tr("Fiabilité")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 150)
        self.table.setColumnWidth(2, 220)
        self.table.setMaximumHeight(150)
        lay.addWidget(self.table)
        row = QHBoxLayout()
        b_align = QPushButton(tr("🔊 Aligner par le son"))
        b_align.setToolTip(tr("Compare le son des caméras pour trouver leurs décalages (quelques secondes de calcul)"))
        b_align.clicked.connect(self.align_by_sound)
        b_save = QPushButton(tr("💾 Enregistrer les décalages"))
        b_save.clicked.connect(self.save_offsets)
        self.follow_box = QCheckBox(tr("Recaler les caméras pendant la lecture"))
        self.follow_box.setChecked(True)
        row.addWidget(b_align)
        row.addWidget(b_save)
        row.addStretch(1)
        row.addWidget(self.follow_box)
        lay.addLayout(row)

        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self._correct_drift)
        self.timer.start()
        self.refresh_groups()

    # ------------------------------------------------------------------ groupes
    def refresh_groups(self, select_id=None):
        self.group_combo.blockSignals(True)
        self.group_combo.clear()
        for g in self.db.get_media_groups():
            self.group_combo.addItem(trf("{0} ({1} caméras)", g["name"], g["n"]), g["id"])
        self.group_combo.blockSignals(False)
        if self.group_combo.count():
            idx = self.group_combo.findData(select_id) if select_id is not None else 0
            self.group_combo.setCurrentIndex(max(idx, 0))
            self._on_group()
        else:
            self._load_members([])

    def _on_group(self):
        self.group_id = self.group_combo.currentData()
        self._load_members(list(self.db.get_media_group_members(self.group_id)) if self.group_id is not None else [])

    def new_group(self):
        videos = [d for d in self.db.get_documents() if d["kind"] == "video"]
        if len(videos) < 2:
            QMessageBox.information(self, self.windowTitle(), tr("Importez au moins deux vidéos dans le projet."))
            return
        dlg = NewGroupDialog(videos, self)
        if dlg.exec() != QDialog.Accepted:
            return
        gid = self.db.save_media_group(dlg.name.text().strip(), [(d, 0, None) for d in dlg.chosen()])
        self.refresh_groups(gid)
        if QMessageBox.question(self, self.windowTitle(),
                                tr("Aligner maintenant les caméras par le son ?")) == QMessageBox.StandardButton.Yes:
            self.align_by_sound()

    def delete_group(self):
        if self.group_id is None:
            return
        if QMessageBox.question(self, self.windowTitle(),
                                trf("Supprimer le groupe « {0} » ? Les vidéos restent dans le projet.",
                                    self.group_combo.currentText())) != QMessageBox.StandardButton.Yes:
            return
        self._load_members([])
        self.db.delete_media_group(self.group_id)
        self.refresh_groups()

    # ------------------------------------------------------------------ lecteurs
    def _clear_players(self):
        for p in self.players:
            p.stop()
            p.setSource(QUrl())
            p.deleteLater()
        for w in self.views + self.labels:
            self.grid.removeWidget(w)
            w.deleteLater()
        self.players, self.views, self.labels = [], [], []

    def _load_members(self, members):
        self._clear_players()
        self.members = members
        self.table.setRowCount(len(members))
        cols = 2 if len(members) > 1 else 1
        for i, m in enumerate(members):
            label = QLabel(("🎙️ " if i == 0 else "🎥 ") + m["name"])
            view = VideoDrawView()             # taille calculée à la main (piège du « timbre-poste » Qt6)
            view.setMinimumSize(240, 160)
            player = QMediaPlayer(self)
            player.setVideoOutput(view.video_item)
            if i == 0:
                player.setAudioOutput(self.audio)
                player.positionChanged.connect(self._on_position)
                player.durationChanged.connect(lambda d: self.slider.setRange(0, d))
                player.playbackStateChanged.connect(
                    lambda s: self.btn_play.setText("⏸️" if s == QMediaPlayer.PlaybackState.PlayingState else "▶️"))
            if m["media_path"] and os.path.exists(m["media_path"]):
                player.setSource(QUrl.fromLocalFile(m["media_path"]))
            else:
                label.setText(label.text() + "  " + tr("(fichier introuvable)"))
            r, c = divmod(i, cols)
            self.grid.addWidget(label, 2 * r, c)
            self.grid.addWidget(view, 2 * r + 1, c)
            self.players.append(player)
            self.views.append(view)
            self.labels.append(label)
            self.table.setItem(i, 0, QTableWidgetItem(m["name"] + (tr(" (référence)") if i == 0 else "")))
            spin = QSpinBox()
            spin.setRange(-36_000_000, 36_000_000)
            spin.setSingleStep(40)
            spin.setSuffix(" ms")
            spin.setValue(0 if i == 0 else int(m["offset_ms"]))
            spin.setEnabled(i != 0)
            spin.valueChanged.connect(lambda *_: self.seek(self.players[0].position() if self.players else 0))
            self.table.setCellWidget(i, 1, spin)
            self.table.setItem(i, 2, QTableWidgetItem(self._confidence_text(m["confidence"], i)))

    @staticmethod
    def _confidence_text(conf, i):
        if i == 0:
            return "—"
        if conf is None:
            return tr("réglé à la main")
        return trf("{0:.1f} ({1})", conf, tr("bonne") if conf >= 1.5 else tr("douteuse : vérifiez à l'œil"))

    def offsets(self):
        return [0] + [self.table.cellWidget(i, 1).value() for i in range(1, self.table.rowCount())]

    # ------------------------------------------------------------------ horloge commune
    def _targets(self, ref_ms):
        return [ref_ms + off for off in self.offsets()]

    def _apply(self, ref_ms, force=False):
        playing = self.players and self.players[0].playbackState() == QMediaPlayer.PlaybackState.PlayingState
        for p, t in list(zip(self.players, self._targets(ref_ms)))[1:]:
            dur = p.duration()
            if t < 0 or (dur and t > dur):
                if p.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                    p.pause()
                p.setPosition(0 if t < 0 else dur)
                continue
            if force or abs(p.position() - t) > DRIFT_MS:
                p.setPosition(int(t))
            if playing and p.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                p.play()
            elif not playing and p.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                p.pause()

    def _correct_drift(self):
        if self.players and self.follow_box.isChecked():
            self._apply(self.players[0].position())

    def _on_position(self, pos):
        if not self.slider.isSliderDown():
            self.slider.setValue(pos)
        self.time_label.setText(mmss(pos))

    def toggle_play(self):
        if not self.players:
            return
        ref = self.players[0]
        if ref.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            for p in self.players:
                p.pause()
        else:
            ref.play()
            self._apply(ref.position(), force=True)

    def seek(self, ref_ms):
        if not self.players:
            return
        self.players[0].setPosition(int(ref_ms))
        self._apply(int(ref_ms), force=True)
        self._on_position(int(ref_ms))

    # ------------------------------------------------------------------ alignement par le son
    def align_by_sound(self):
        if len(self.members) < 2:
            return
        paths = [m["media_path"] for m in self.members]
        missing = [p for p in paths if not p or not os.path.exists(p)]
        if missing:
            QMessageBox.warning(self, self.windowTitle(), trf("Fichier introuvable :\n{0}", missing[0]))
            return
        prog = QProgressDialog(tr("Lecture du son des caméras…"), tr("Patienter"), 0, len(paths), self)
        prog.setWindowModality(Qt.WindowModal)
        prog.setCancelButton(None)
        prog.setMinimumDuration(0)
        self.worker = SyncWorker(paths)
        self.worker.progress.connect(lambda i, n: prog.setValue(i))
        self.worker.done.connect(lambda res: (prog.close(), self._apply_alignment(res)))
        self.worker.error.connect(lambda e: (prog.close(), QMessageBox.warning(self, self.windowTitle(), e)))
        self.main.start_worker(self.worker)

    def _apply_alignment(self, results):
        for i, (off, conf) in enumerate(results):
            if i == 0:
                continue
            spin = self.table.cellWidget(i, 1)
            spin.blockSignals(True)
            spin.setValue(int(off))
            spin.blockSignals(False)
            self.table.item(i, 2).setText(self._confidence_text(conf, i))
        self.save_offsets(results)
        self.seek(self.players[0].position() if self.players else 0)
        doubtful = [self.members[i]["name"] for i, (_, c) in enumerate(results) if i and c < 1.5]
        if doubtful:
            QMessageBox.information(self, self.windowTitle(),
                                    trf("Alignement peu net pour : {0}. Vérifiez à l'œil (un clap, une porte qui "
                                        "claque) et corrigez le décalage si besoin.", ", ".join(doubtful)))

    def save_offsets(self, results=None):
        if self.group_id is None:
            return
        offs = self.offsets()
        confs = [None] * len(offs)
        if isinstance(results, list):
            confs = [c for _, c in results]
        else:
            for i, m in enumerate(self.members):
                confs[i] = m["confidence"] if i and offs[i] == m["offset_ms"] else None
        name = self.db.get_media_groups()
        name = next((g["name"] for g in name if g["id"] == self.group_id), tr("Séance"))
        self.db.save_media_group(name, [(m["doc_id"], offs[i], confs[i]) for i, m in enumerate(self.members)],
                                 self.group_id)
        self.members = list(self.db.get_media_group_members(self.group_id))
        self.main.statusBar().showMessage(tr("Décalages enregistrés."), 5000)

    # ------------------------------------------------------------------ annotation
    def annotate(self):
        if not self.members:
            return
        ref = self.members[0]
        t = self.players[0].position()
        for p in self.players:
            p.pause()
        dlg = AnnotationDialog(self.db.get_theme_names(), self, tr("Annotation à ") + mmss(t))
        if dlg.exec() != AnnotationDialog.Accepted:
            return
        theme, note = dlg.values()
        self.db.add_video_code(ref["doc_id"], theme, note, t)
        self.main.refresh_tree()
        self.main.refresh_theme_combos()
        if self.main.current_doc_id == ref["doc_id"]:
            self.main.refresh_media_notes()
        self.main.statusBar().showMessage(trf("Annotation ajoutée à « {0} » ({1}).", ref["name"], mmss(t)), 6000)

    def open_reference(self):
        if not self.members:
            return
        t = self.players[0].position()
        for p in self.players:
            p.pause()
        self.main.open_media_time(self.members[0]["doc_id"], t)

    def closeEvent(self, e):
        self.timer.stop()
        self._clear_players()
        super().closeEvent(e)

    def rename_group(self):
        if self.group_id is None:
            return
        name, ok = QInputDialog.getText(self, self.windowTitle(), tr("Nom du groupe :"))
        if ok and name.strip():
            self.db.save_media_group(name.strip(), [(m["doc_id"], m["offset_ms"], m["confidence"])
                                                    for m in self.members], self.group_id)
            self.refresh_groups(self.group_id)
