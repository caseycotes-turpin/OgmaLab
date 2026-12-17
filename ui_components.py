"""OgmaLab – composants graphiques personnalisés."""
from i18n import tr, trf  # noqa: E402,F401
import json
import logging

from PySide6.QtCore import QPointF, QSizeF, Qt, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGraphicsPathItem,
    QGraphicsScene, QGraphicsView, QHBoxLayout, QLineEdit, QMenu, QPushButton, QTextBrowser,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

ROLE_KIND = Qt.UserRole          # "docs_root" | "themes_root" | "doc" | "theme"
ROLE_VALUE = Qt.UserRole + 1     # doc_id (int) ou chemin du thème (str)
ROLE_MEDIA = Qt.UserRole + 2     # bool : document multimédia ?


def mmss(ms: int) -> str:
    s = max(0, int(ms)) // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


# ====================================================================== Explorateur de projet
class ProjectTreeWidget(QTreeWidget):
    themeMoved = Signal(str, str)          # old_path, new_path
    documentSelected = Signal(int)
    themeActivated = Signal(str)           # double-clic sur un thème
    verbatimRequested = Signal(int)
    deleteRequested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self.itemClicked.connect(self._on_click)
        self.itemDoubleClicked.connect(self._on_double_click)

    # ---------------------------------------------------------------- construction
    def populate(self, documents, themes, video_themes):
        self.clear()
        docs_root = QTreeWidgetItem([tr("📁 Documents")])
        docs_root.setData(0, ROLE_KIND, "docs_root")
        docs_root.setFlags(Qt.ItemIsEnabled)
        themes_root = QTreeWidgetItem([tr("🔖 Thèmes")])
        themes_root.setData(0, ROLE_KIND, "themes_root")
        themes_root.setFlags(Qt.ItemIsEnabled | Qt.ItemIsDropEnabled)
        self.addTopLevelItem(docs_root)
        self.addTopLevelItem(themes_root)

        for d in documents:
            content = d["content"] or ""
            is_media = content.startswith(("VIDEO_FILE:", "AUDIO_FILE:"))
            icon = "🎬" if content.startswith("VIDEO_FILE:") else "🎵" if content.startswith("AUDIO_FILE:") else "📄"
            it = QTreeWidgetItem(docs_root, [f"{icon} {d['name']}"])
            it.setData(0, ROLE_KIND, "doc")
            it.setData(0, ROLE_VALUE, d["id"])
            it.setData(0, ROLE_MEDIA, is_media)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)

        nodes = {}
        for path in sorted(themes, key=str.casefold):
            parent, cur = themes_root, ""
            for part in path.split("/"):
                cur = f"{cur}/{part}" if cur else part
                if cur not in nodes:
                    node = QTreeWidgetItem(parent, [part])
                    node.setData(0, ROLE_KIND, "theme")
                    node.setData(0, ROLE_VALUE, cur)
                    node.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable |
                                  Qt.ItemIsDragEnabled | Qt.ItemIsDropEnabled)
                    nodes[cur] = node
                parent = nodes[cur]
        for path in video_themes:
            if path in nodes:
                nodes[path].setText(0, path.split("/")[-1] + " ▶️")
        self.expandAll()

    # ---------------------------------------------------------------- événements
    def _on_click(self, item, _col):
        if item.data(0, ROLE_KIND) == "doc":
            self.documentSelected.emit(item.data(0, ROLE_VALUE))

    def _on_double_click(self, item, _col):
        if item.data(0, ROLE_KIND) == "theme":
            self.themeActivated.emit(item.data(0, ROLE_VALUE))

    def _context_menu(self, pos):
        item = self.itemAt(pos)
        if not item or item.data(0, ROLE_KIND) != "doc":
            return
        doc_id = item.data(0, ROLE_VALUE)
        menu = QMenu(self)
        if item.data(0, ROLE_MEDIA):
            menu.addAction(tr("📝 Générer Verbatim"), lambda: self.verbatimRequested.emit(doc_id))
        menu.addAction("🗑️ Supprimer", lambda: self.deleteRequested.emit(doc_id))
        menu.exec(self.viewport().mapToGlobal(pos))

    def dropEvent(self, event):
        """Nesting : on n'accepte pas le déplacement Qt, on émet themeMoved et la base fait foi."""
        selected = self.selectedItems()
        target = self.itemAt(event.position().toPoint())
        event.ignore()
        if not selected or target is None or selected[0].data(0, ROLE_KIND) != "theme":
            return
        old = selected[0].data(0, ROLE_VALUE)
        kind = target.data(0, ROLE_KIND)
        if kind == "theme":
            base = target.data(0, ROLE_VALUE)
        elif kind == "themes_root":
            base = ""
        else:
            return
        if base == old or base.startswith(old + "/"):
            return  # on ne peut pas déposer un thème dans lui-même / ses descendants
        leaf = old.split("/")[-1]
        new = f"{base}/{leaf}" if base else leaf
        if new != old:
            self.themeMoved.emit(old, new)


# ====================================================================== Synthèse d'un thème
class ThemeSummaryDialog(QDialog):
    mediaRequested = Signal(int, int, int)   # doc_id, timestamp, note_id

    def __init__(self, theme, excerpts, parent=None):
        super().__init__(parent)
        self.setWindowTitle(trf("Synthèse du thème : {0}", theme))
        self.resize(720, 560)
        lay = QVBoxLayout(self)
        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.anchorClicked.connect(self._on_anchor)
        lay.addWidget(self.browser)

        import html as _h
        parts = [f"<h2>🔖 {_h.escape(theme)}</h2>"]
        parts.append(trf("<h3>Citations textuelles ({0})</h3>", len(excerpts['text'])))
        for r in excerpts["text"]:
            seg = _h.escape((r["segment"] or "").replace("\u2029", "\n")).replace("\n", "<br>")
            parts.append(trf("<p><b>{0}</b> <i>({1})</i><br>« {2} »</p><hr>", _h.escape(r['doc_name']), _h.escape(r['name']), seg))
        parts.append(trf("<h3>Extraits multimédias ({0})</h3>", len(excerpts['media'])))
        for r in excerpts["media"]:
            link = f"media:{r['doc_id']}:{r['timestamp']}:{r['id']}"
            parts.append(
                trf("<p>▶️ <a href=\"{0}\">{1} @ {2}</a> <i>({3})</i><br>{4}</p>", link, _h.escape(r['doc_name']), mmss(r['timestamp']), _h.escape(r['name']), _h.escape(r['note'] or '')))
        self.browser.setHtml("".join(parts))

        row = QHBoxLayout()
        row.addStretch()
        btn_copy = QPushButton(tr("📋 Copier tout"))
        btn_copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.browser.toPlainText()))
        btn_close = QPushButton(tr("Fermer"))
        btn_close.clicked.connect(self.accept)
        row.addWidget(btn_copy)
        row.addWidget(btn_close)
        lay.addLayout(row)

    def _on_anchor(self, url: QUrl):
        s = url.toString()
        if s.startswith("media:"):
            try:
                _, doc_id, ts, note_id = s.split(":")
                self.mediaRequested.emit(int(doc_id), int(ts), int(note_id))
            except ValueError:
                return
            self.accept()


# ====================================================================== Dialogue d'annotation
class AnnotationDialog(QDialog):
    def __init__(self, themes, parent=None, title=tr("Annotation")):
        super().__init__(parent)
        self.setWindowTitle(title)
        form = QFormLayout(self)
        self.theme = QComboBox()
        self.theme.setEditable(True)
        self.theme.addItems(themes)
        self.theme.setCurrentText("")
        self.note = QLineEdit()
        form.addRow(tr("Thème :"), self.theme)
        form.addRow(tr("Note :"), self.note)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self._validate)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def _validate(self):
        if self.theme.currentText().strip().strip("/"):
            self.accept()

    def values(self):
        return self.theme.currentText().strip().strip("/"), self.note.text().strip()


# ====================================================================== Vue vidéo + dessin
class VideoDrawView(QGraphicsView):
    """QGraphicsView contenant la vidéo ; dessin à main levée par-dessus.

    Les tracés sont stockés en coordonnées NORMALISÉES (0..1) pour rester corrects après
    redimensionnement. N'utilise jamais fitInView() (bug du « timbre-poste » Qt6/Windows) :
    la taille est calculée mathématiquement dans resize_video().
    """
    drawingFinished = Signal(list)   # liste de points [[x, y], ...] normalisés

    def __init__(self, parent=None):
        super().__init__(parent)
        self.gscene = QGraphicsScene(self)
        self.setScene(self.gscene)
        self.video_item = QGraphicsVideoItem()
        self.gscene.addItem(self.video_item)
        self.setBackgroundBrush(QBrush(Qt.black))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setRenderHint(QPainter.Antialiasing)
        self.setMinimumHeight(260)

        self.drawing_enabled = False
        self.pen_color = QColor("#FF1744")
        self._strokes = []          # [(hex, [[x, y], ...])]
        self._stroke_items = []
        self._current = None        # points en cours
        self._temp_item = None

        self.video_item.nativeSizeChanged.connect(lambda *_: self.resize_video())

    # ---------------------------------------------------------------- taille (calcul direct)
    def resize_video(self):
        native = self.video_item.nativeSize()
        view = self.viewport().size()
        if native.width() <= 0 or native.height() <= 0 or view.width() <= 0 or view.height() <= 0:
            return
        ratio = min(view.width() / native.width(), view.height() / native.height())
        new_w, new_h = native.width() * ratio, native.height() * ratio
        self.video_item.setSize(QSizeF(new_w, new_h))
        self.video_item.setPos(0, 0)
        self.gscene.setSceneRect(0, 0, new_w, new_h)
        self._render_strokes()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_video()

    # ---------------------------------------------------------------- dessin
    def set_drawing_enabled(self, on: bool):
        self.drawing_enabled = on
        self.viewport().setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)

    def set_pen_color(self, color: QColor):
        self.pen_color = QColor(color)

    def _rect(self):
        return self.gscene.sceneRect()

    def _to_path(self, points):
        r = self._rect()
        path = QPainterPath()
        if not points:
            return path
        path.moveTo(points[0][0] * r.width(), points[0][1] * r.height())
        for x, y in points[1:]:
            path.lineTo(x * r.width(), y * r.height())
        return path

    def _add_item(self, color, points):
        item = QGraphicsPathItem(self._to_path(points))
        pen = QPen(QColor(color), 3)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        item.setPen(pen)
        item.setZValue(10)
        self.gscene.addItem(item)
        return item

    def _render_strokes(self):
        for it in self._stroke_items:
            self.gscene.removeItem(it)
        self._stroke_items = [self._add_item(c, pts) for c, pts in self._strokes]

    def clear_drawings(self):
        self._strokes = []
        self._render_strokes()

    def load_drawing(self, drawing_json):
        """Remplace les dessins affichés par ceux du JSON {"color": "#hex", "paths": [[[x,y],...]]}."""
        self._strokes = []
        if drawing_json:
            try:
                data = json.loads(drawing_json)
                color = data.get("color", "#FF1744")
                for pts in data.get("paths", []):
                    if len(pts) >= 2:
                        self._strokes.append((color, pts))
            except (ValueError, AttributeError, TypeError) as exc:
                self._strokes = []           # dessin corrompu : on affiche la vidéo sans tracé
                logging.getLogger("ogmalab").warning("Dessin d'annotation illisible : %s", exc)
        self._render_strokes()

    def _norm(self, p: QPointF):
        r = self._rect()
        x = min(max(p.x() / r.width(), 0.0), 1.0)
        y = min(max(p.y() / r.height(), 0.0), 1.0)
        return [round(x, 5), round(y, 5)]

    def mousePressEvent(self, e):
        if self.drawing_enabled and e.button() == Qt.LeftButton and not self._rect().isEmpty():
            self._current = [self._norm(self.mapToScene(e.position().toPoint()))]
            self._temp_item = self._add_item(self.pen_color.name(), self._current)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._current is not None:
            self._current.append(self._norm(self.mapToScene(e.position().toPoint())))
            self._temp_item.setPath(self._to_path(self._current))
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._current is not None:
            points, self._current = self._current, None
            if self._temp_item is not None:
                self.gscene.removeItem(self._temp_item)
                self._temp_item = None
            e.accept()
            if len(points) >= 2:
                self._strokes.append((self.pen_color.name(), points))
                self._render_strokes()
                self.drawingFinished.emit(points)   # -> boîte de dialogue d'annotation
            return
        super().mouseReleaseEvent(e)
