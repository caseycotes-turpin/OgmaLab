"""OgmaLab – fenêtre de floutage des visages : repérer, relire image par image, enregistrer une nouvelle vidéo."""
import os
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QSlider, QSplitter, QVBoxLayout, QWidget,
)

import face_blur as fb
from i18n import tr, trf
from workers import CancellableWorker


def clock(i, fps):
    s = i / fps
    return f"{int(s) // 60:02d}:{s % 60:04.1f}"


class FrameView(QWidget):
    """Image courante et zones, dimensionnées par calcul direct ; glisser = nouvelle zone, clic = choisir une zone."""
    boxDrawn = Signal(tuple)
    zoneClicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 280)
        self.setMouseTracking(True)
        self.image, self.zones = None, []         # zones : [(numéro, boîte, active, choisie)]
        self._start = self._end = None

    def _area(self):
        if self.image is None:
            return QRectF(self.rect())
        ratio = min(self.width() / self.image.width(), self.height() / self.image.height())
        w, h = self.image.width() * ratio, self.image.height() * ratio
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def show_frame(self, frame, zones):
        h, w = frame.shape[:2]
        self.image = QImage(frame.tobytes(), w, h, w * 3, QImage.Format.Format_BGR888).copy()
        self.zones = zones
        self.update()

    def _norm(self, pos):
        a = self._area()
        return min(max((pos.x() - a.x()) / a.width(), 0), 1), min(max((pos.y() - a.y()) / a.height(), 0), 1)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("black"))
        if self.image is None:
            return
        a = self._area()
        p.drawImage(a, self.image)
        for number, (x, y, w, h), on, chosen in self.zones:
            pen = QPen(QColor("#FFEB3B" if chosen else "#00E5FF" if on else "#FF5252"), 3 if chosen else 2)
            if not on:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            r = QRectF(a.x() + x * a.width(), a.y() + y * a.height(), w * a.width(), h * a.height())
            p.drawRect(r)
            p.drawText(QPointF(r.x() + 3, r.y() - 4), str(number + 1))
        if self._start and self._end:
            p.setPen(QPen(QColor("#FFEB3B"), 2, Qt.PenStyle.DashLine))
            (x0, y0), (x1, y1) = self._start, self._end
            p.drawRect(QRectF(a.x() + x0 * a.width(), a.y() + y0 * a.height(), (x1 - x0) * a.width(),
                              (y1 - y0) * a.height()).normalized())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.image is not None:
            self._start = self._end = self._norm(event.position())

    def mouseMoveEvent(self, event):
        if self._start:
            self._end = self._norm(event.position())
            self.update()

    def mouseReleaseEvent(self, event):
        if not self._start or event.button() != Qt.MouseButton.LeftButton:
            return
        (x0, y0), (x1, y1) = self._start, self._norm(event.position())
        self._start = self._end = None
        self.update()
        x, y, w, h = min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)
        if w > 0.012 and h > 0.012:
            self.boxDrawn.emit((x, y, w, h))
            return
        for number, (bx, by, bw, bh), _on, _chosen in self.zones:
            if bx <= x0 <= bx + bw and by <= y0 <= by + bh:
                self.zoneClicked.emit(number)
                return


class FaceBlurWindow(QDialog):
    def __init__(self, path, start_worker, parent=None):
        super().__init__(parent)
        import cv2
        self._cv2 = cv2
        self.path, self._start_worker = path, start_worker
        self.worker, self.info, self.zones, self.frame = None, None, [], 0
        self._cap, self._next, self._raw, self._closed, self._filling = None, -1, None, False, False
        self.tmp = tempfile.TemporaryDirectory(prefix="ogmalab_", ignore_cleanup_errors=True)
        self.proxy = os.path.join(self.tmp.name, "travail.mp4")
        self.setWindowTitle(trf("Flouter les visages – {0}", os.path.basename(path)))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1160, 720)
        lay = QVBoxLayout(self)
        intro = QLabel(tr(
            "OgmaLab crée une <b>nouvelle vidéo</b> ; l'original n'est pas modifié. Le repérage peut <b>oublier un "
            "visage</b> (profil, faible lumière, visage petit ou caché) : regardez toute la vidéo avant de l'enregistrer. "
            "Pour ajouter une zone, tracez un cadre sur l'image."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        row = QHBoxLayout()
        self.status = QLabel()
        self.bar = QProgressBar()
        self.b_stop = self._button(tr("Arrêter"), self._cancel)
        row.addWidget(self.status)
        row.addWidget(self.bar, 1)
        row.addWidget(self.b_stop)
        lay.addLayout(row)

        split = QSplitter(Qt.Orientation.Horizontal)
        lay.addWidget(split, 1)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.view = FrameView()
        self.view.boxDrawn.connect(self._on_box)
        self.view.zoneClicked.connect(lambda i: self.list.setCurrentRow(i))
        ll.addWidget(self.view, 1)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.valueChanged.connect(self.show_frame)
        ll.addWidget(self.slider)
        row = QHBoxLayout()
        self.b_play = self._button("▶", self._toggle_play)
        self.b_prev = self._button("◀ 1", lambda: self.slider.setValue(self.frame - 1))
        self.b_next = self._button("1 ▶", lambda: self.slider.setValue(self.frame + 1))
        self.b_prev.setToolTip(tr("Image précédente"))
        self.b_next.setToolTip(tr("Image suivante"))
        self.speed = QComboBox()
        for s in (0.5, 1, 2, 4):
            self.speed.addItem(f"× {s:g}", s)
        self.speed.setCurrentIndex(1)
        self.speed.currentIndexChanged.connect(self._set_interval)
        self.time = QLabel()
        self.c_blur = QCheckBox(tr("Afficher le résultat flouté"))
        self.c_blur.setChecked(True)
        self.c_blur.toggled.connect(lambda *_: self._paint())
        for w in (self.b_play, self.b_prev, self.b_next, self.speed, self.time):
            row.addWidget(w)
        row.addStretch(1)
        row.addWidget(self.c_blur)
        ll.addLayout(row)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QLabel(tr("Zones floutées (décochez pour laisser visible) :")))
        self.list = QListWidget()
        self.list.itemChanged.connect(self._on_check)
        self.list.currentRowChanged.connect(self._on_row)
        rl.addWidget(self.list, 1)
        self.b_remove = self._button(tr("Retirer la zone ajoutée"), self._remove_zone)
        rl.addWidget(self.b_remove)
        split.addWidget(right)
        split.setSizes([820, 320])

        row = QHBoxLayout()
        self.c_audio = QCheckBox(tr("Garder le son (⚠ une voix peut identifier quelqu'un ; elle n'est pas modifiée)"))
        self.b_save = self._button(tr("Enregistrer la vidéo floutée…"), self.save)
        row.addWidget(self.c_audio, 1)
        row.addWidget(self.b_save)
        row.addWidget(self._button(tr("Fermer"), self.close))
        lay.addLayout(row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._ready(False)

    @staticmethod
    def _button(text, slot):
        b = QPushButton(text)
        b.setAutoDefault(False)
        b.clicked.connect(lambda *_: slot())
        return b

    def _ready(self, on):
        for w in (self.view, self.slider, self.b_play, self.b_prev, self.b_next, self.c_blur, self.list, self.b_save,
                  self.b_remove, self.c_audio):
            w.setEnabled(on)
        self.c_audio.setEnabled(on and bool(self.info and self.info["audio"]))
        self.bar.setVisible(not on)
        self.b_stop.setVisible(not on)

    # ---------------------------------------------------------------- calculs en arrière-plan
    def _run(self, text, func, done):
        self.timer.stop()
        self.b_play.setText("▶")
        self.status.setText(text)
        self.bar.setMaximum(0)
        self._ready(False)
        w = self.worker = CancellableWorker(func)
        w.progress.connect(lambda i, n: (self.bar.setMaximum(n), self.bar.setValue(i)))
        w.done.connect(lambda result: self._finished(lambda: done(result)))
        w.error.connect(lambda e: self._finished(lambda: self._failed(e)))
        w.cancelled.connect(lambda: self._finished(self._stopped))
        self._start_worker(w)

    def _finished(self, action):
        self.worker = None
        if self._closed:
            return
        self._ready(self.info is not None)
        action()

    def _failed(self, message):
        self._describe()
        QMessageBox.warning(self, self.windowTitle(), message)
        if self.info is None:
            self.reject()

    def _stopped(self):
        if self.info is None:
            self.reject()
        else:
            self._describe()

    def _cancel(self):
        if self.worker is not None:
            self.worker.cancel()

    def detect(self):
        path, proxy = self.path, self.proxy
        self._run(tr("Repérage des visages…"), lambda progress, stop: fb.detect(path, proxy, progress, stop), self._detected)

    def _detected(self, result):
        self.info, self.zones = result
        self._cap = self._cv2.VideoCapture(self.proxy)
        self.slider.setRange(0, self.info["frames"] - 1)
        self._ready(True)
        self._set_interval()
        self._fill()
        self.show_frame(0)

    def _describe(self):
        if self.info is None:
            self.status.setText("")
            return
        self.status.setText(trf("{0} zone(s), dont {1} floutée(s).", len(self.zones), sum(z.on for z in self.zones))
                            if self.zones else tr("Aucun visage repéré. Regardez la vidéo et ajoutez les zones à la main."))

    # ---------------------------------------------------------------- lecture
    def _set_interval(self, *_):
        if self.info:
            self.timer.setInterval(max(int(1000 / self.info["fps"] / self.speed.currentData()), 1))

    def _toggle_play(self):
        if self.timer.isActive():
            self.timer.stop()
        else:
            if self.frame >= self.info["frames"] - 1:
                self.slider.setValue(0)
            self.timer.start()
        self.b_play.setText("⏸" if self.timer.isActive() else "▶")

    def _tick(self):
        if self.frame >= self.info["frames"] - 1:
            self._toggle_play()
        else:
            self.slider.setValue(self.frame + 1)

    def show_frame(self, i):
        if self._cap is None:
            return
        if i != self._next:
            self._cap.set(self._cv2.CAP_PROP_POS_FRAMES, i)
        ok, frame = self._cap.read()
        self._next = i + 1 if ok else -1
        self.frame = i
        if ok:
            self._raw = frame
        self.time.setText(f"{clock(i, self.info['fps'])} / {clock(self.info['frames'] - 1, self.info['fps'])}")
        self._paint()

    def _paint(self):
        if self._raw is None:
            return
        boxes = fb.active_boxes(self.zones, self.frame) if self.c_blur.isChecked() else []
        shown = [(n, tuple(z.box(self.frame)), z.on, n == self.list.currentRow()) for n, z in enumerate(self.zones)
                 if z.box(self.frame) is not None]
        self.view.show_frame(fb.blur(self._raw, boxes) if boxes else self._raw, shown)

    # ---------------------------------------------------------------- zones
    def _fill(self, row=-1):
        self._filling = True
        self.list.clear()
        for n, z in enumerate(self.zones):
            text = trf("Zone {0} ajoutée", n + 1) if z.manual else trf("Visage {0}", n + 1)
            fps = self.info["fps"]
            item = QListWidgetItem(f"{text} : {clock(z.first, fps)} – {clock(z.last, fps)}")
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if z.on else Qt.CheckState.Unchecked)
            self.list.addItem(item)
        self.list.setCurrentRow(row)
        self._filling = False
        self._after_zones()

    def _after_zones(self):
        n = self.list.currentRow()
        self.b_remove.setEnabled(0 <= n < len(self.zones) and self.zones[n].manual)
        self._describe()
        self._paint()

    def _on_check(self, item):
        if not self._filling:
            self.zones[self.list.row(item)].on = item.checkState() == Qt.CheckState.Checked
            self._after_zones()

    def _on_row(self, n):
        if self._filling:
            return
        if 0 <= n < len(self.zones) and self.zones[n].box(self.frame) is None:
            self.slider.setValue(self.zones[n].first)
        self._after_zones()

    def _remove_zone(self):
        n = self.list.currentRow()
        if 0 <= n < len(self.zones) and self.zones[n].manual:
            del self.zones[n]
            self._fill()

    def _on_box(self, box):
        if self.timer.isActive():
            self._toggle_play()
        fps, first, end = self.info["fps"], self.frame, self.info["frames"] - 1
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Ajouter une zone à flouter"))
        form = QFormLayout(dlg)
        start_s, end_s = QDoubleSpinBox(), QDoubleSpinBox()
        for spin, value in ((start_s, first / fps), (end_s, min(first / fps + 5, end / fps))):
            spin.setDecimals(2)
            spin.setRange(0, end / fps)
            spin.setSuffix(" s")
            spin.setValue(value)
        how = QComboBox()
        how.addItem(tr("Suivre le mouvement"), "follow")
        how.addItem(tr("Zone fixe"), "fixed")
        form.addRow(tr("Du temps :"), start_s)
        form.addRow(tr("Jusqu'à :"), end_s)
        form.addRow(tr("Zone :"), how)
        note = QLabel(tr("Avec le suivi, vérifiez ensuite que la zone reste sur le visage jusqu'à la fin."))
        note.setWordWrap(True)
        form.addRow(note)
        box_btn = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box_btn.accepted.connect(dlg.accept)
        box_btn.rejected.connect(dlg.reject)
        form.addRow(box_btn)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            a, b = int(round(start_s.value() * fps)), int(round(end_s.value() * fps))
            self.add_zone(box, min(a, end), min(max(b, a), end), how.currentData() == "follow")

    def add_zone(self, box, first, last, follow):
        """Le cadre est tracé sur l'image courante : avant elle, la zone reste fixe ; après, elle suit."""
        here = min(max(self.frame, first), last)
        if not follow or last - here < 2:
            self._add(fb.Zone(first, [box] * (last - first + 1), manual=True))
            return
        proxy, info = self.proxy, self.info

        def work(progress, stop):
            zone = fb.follow(proxy, info, here, last, box, progress, stop)
            if stop():
                raise fb.Cancelled()
            return fb.Zone(first, [box] * (here - first) + [tuple(b) for b in zone.boxes], manual=True)
        self._run(tr("Suivi de la zone…"), work, self._add)

    def _add(self, zone):
        self.zones.append(zone)
        self._fill(len(self.zones) - 1)

    # ---------------------------------------------------------------- enregistrement
    def save(self):
        title = tr("Enregistrer la vidéo floutée")
        if QMessageBox.question(self, title, tr(
                "Avez-vous regardé toute la vidéo ? Un seul visage oublié suffit à identifier quelqu'un.")) \
                != QMessageBox.StandardButton.Yes:
            return
        base = os.path.splitext(self.path)[0]
        out, _ = QFileDialog.getSaveFileName(self, title, base + tr("_floutee") + ".mp4", tr("Vidéo MP4 (*.mp4)"))
        if not out:
            return
        if not out.lower().endswith(".mp4"):
            out += ".mp4"
            if os.path.exists(out) and QMessageBox.question(self, title, trf(
                    "{0} existe déjà. Le remplacer ?", os.path.basename(out))) != QMessageBox.StandardButton.Yes:
                return
        path, info, zones, audio = self.path, self.info, list(self.zones), self.c_audio.isChecked()

        def work(progress, stop):
            fb.render(path, out, info, zones, audio, progress, stop)
            return out
        self._run(tr("Enregistrement de la vidéo floutée…"), work, self._saved)

    def _saved(self, out):
        self._describe()
        QMessageBox.information(self, tr("Enregistrer la vidéo floutée"), trf(
            "Vidéo enregistrée :\n{0}\n\nPour l'utiliser dans une copie anonymisée, ouvrez la vidéo dans cette copie et "
            "indiquez ce fichier : les annotations gardent le même minutage.", out))

    def done(self, result):
        self._closed = True
        self.timer.stop()
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait(5000)
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self.tmp.cleanup()                        # la vidéo de travail montre les visages : jamais conservée
        super().done(result)
