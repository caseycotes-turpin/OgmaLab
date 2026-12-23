"""OgmaLab – composants graphiques personnalisés."""
from i18n import tr, trf  # noqa: E402,F401
import html as _html
import json
import logging
import re
import unicodedata

import theme

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, QSizeF, Qt, QUrl, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QGuiApplication, QIcon, QPainter, QPixmap, QPainterPath, QPen, QTextCursor,
                           QTextFormat)
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGraphicsPathItem,
    QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QPushButton, QSizePolicy, QStackedWidget, QTabWidget, QTextBrowser, QTextEdit, QToolButton, QToolTip,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

ROLE_KIND = Qt.UserRole          # "docs_root" | "themes_root" | "doc" | "theme"
ROLE_VALUE = Qt.UserRole + 1     # doc_id (int) ou chemin du thème (str)
ROLE_MEDIA = Qt.UserRole + 2     # bool : document multimédia ?


# Couleurs proposées pour les thèmes (assez claires une fois éclaircies pour garder le texte lisible)
THEME_PALETTE = ["#1E88E5", "#E53935", "#43A047", "#FB8C00", "#8E24AA", "#00ACC1", "#D81B60", "#7CB342",
                 "#FDD835", "#5E35B1", "#6D4C41", "#546E7A"]


def theme_color_of(colors, path):
    """Couleur d'un thème : la sienne, sinon celle du plus proche parent qui en a une ; None sinon."""
    parts = (path or "").split("/")
    for i in range(len(parts), 0, -1):
        c = colors.get("/".join(parts[:i]))
        if c:
            return c
    return None


def highlight_color(hex_colors):
    """Fond de surlignage pour une ou plusieurs couleurs de thèmes : moyenne des couleurs, mélangée au fond de
    l'éditeur pour que le texte reste lisible (clair ou sombre)."""
    cols = [QColor(c) for c in hex_colors]
    r = sum(c.red() for c in cols) / len(cols)
    g = sum(c.green() for c in cols) / len(cols)
    b = sum(c.blue() for c in cols) / len(cols)
    bg = QColor(theme.color("view_bg"))
    k = 0.45 if not theme.is_dark() else 0.55
    return QColor(int(bg.red() + (r - bg.red()) * k), int(bg.green() + (g - bg.green()) * k),
                  int(bg.blue() + (b - bg.blue()) * k))


def color_swatch(hex_color, size=12):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(hex_color))
    p.setPen(QPen(QColor(hex_color).darker(140), 1))
    p.drawRoundedRect(QRectF(0.5, 0.5, size - 1, size - 1), 3, 3)
    p.end()
    return QIcon(pm)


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
    colorRequested = Signal(str)           # choisir la couleur d'un thème
    colorCleared = Signal(str)             # retirer la couleur d'un thème
    autoColorRequested = Signal()          # colorer automatiquement les thèmes
    forgetRequested = Signal(str)          # retirer du livre de codes un thème inutilisé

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
    def populate(self, documents, themes, video_themes, colors=None):
        colors = colors or {}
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
            is_media = d["kind"] in ("video", "audio")
            icon = "🎬" if d["kind"] == "video" else "🎵" if d["kind"] == "audio" else "📄"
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
                    col = theme_color_of(colors, cur)
                    if col:
                        node.setIcon(0, color_swatch(col))
                    node.setToolTip(0, tr("Clic droit : couleur du thème") if cur not in colors
                                    else trf("Couleur : {0} (clic droit pour la changer)", colors[cur]))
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
        if not item:
            return
        kind = item.data(0, ROLE_KIND)
        if kind in ("theme", "themes_root"):
            menu = QMenu(self)
            if kind == "theme":
                path = item.data(0, ROLE_VALUE)
                menu.addAction(tr("🎨 Couleur du thème…"), lambda: self.colorRequested.emit(path))
                menu.addAction(tr("Retirer la couleur"), lambda: self.colorCleared.emit(path))
            menu.addAction(tr("🎨 Colorer automatiquement les thèmes sans couleur"), self.autoColorRequested.emit)
            if kind == "theme":
                menu.addAction(tr("Retirer ce thème inutilisé du livre de codes"), lambda: self.forgetRequested.emit(path))
            menu.exec(self.viewport().mapToGlobal(pos))
            return
        if kind != "doc":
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
                trf("<p>▶️ <a href=\"{0}\">{1} @ {2}</a> <i>({3})</i><br>{4}</p>", link, _h.escape(r['doc_name']), time_span(r['timestamp'], r['end_ms']), _h.escape(r['name']), _h.escape(r['note'] or '')))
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
    boxSelected = Signal(list)       # [x, y, largeur, hauteur] normalisés (cadre de l'objet à suivre)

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
        self.box_mode = False            # sélection du cadre d'un objet à suivre
        self._box_start = None
        self._box_item = None
        self._overlay = []               # [(couleur, (cx, cy, l, h) ou None, [[x, y], ...], libellé)]
        self._overlay_items = []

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
        self._render_overlay()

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

    # ---------------------------------------------------------------- suivi d'objet
    def start_box_selection(self):
        """Le prochain glisser sur l'image dessine le cadre de l'objet à suivre (émet boxSelected)."""
        self.box_mode = True
        self.viewport().setCursor(Qt.CrossCursor)

    def cancel_box_selection(self):
        self.box_mode = False
        self._box_start = None
        if self._box_item is not None:
            self.gscene.removeItem(self._box_item)
            self._box_item = None
        self.viewport().setCursor(Qt.CrossCursor if self.drawing_enabled else Qt.ArrowCursor)

    def set_track_overlay(self, overlay):
        """overlay = [(couleur, cadre (cx, cy, l, h) normalisé ou None, traînée [[x, y], ...], libellé)]."""
        self._overlay = overlay
        self._render_overlay()

    def _render_overlay(self):
        for it in self._overlay_items:
            self.gscene.removeItem(it)
        self._overlay_items = []
        r = self._rect()
        if r.isEmpty():
            return
        for color, box, trail, label in self._overlay:
            col = QColor(color)
            if len(trail) >= 2:
                item = self._add_item(color, trail)
                pen = item.pen()
                pen.setWidthF(2)
                pen.setStyle(Qt.DotLine)
                item.setPen(pen)
                self._overlay_items.append(item)
            if box is not None:
                cx, cy, bw, bh = box
                rect = self.gscene.addRect(QRectF((cx - bw / 2) * r.width(), (cy - bh / 2) * r.height(),
                                                  bw * r.width(), bh * r.height()), QPen(col, 2))
                rect.setZValue(11)
                text = self.gscene.addSimpleText(label)
                text.setBrush(QBrush(col))
                text.setPos((cx - bw / 2) * r.width(), max((cy - bh / 2) * r.height() - 16, 0))
                text.setZValue(11)
                self._overlay_items += [rect, text]

    def _norm(self, p: QPointF):
        r = self._rect()
        x = min(max(p.x() / r.width(), 0.0), 1.0)
        y = min(max(p.y() / r.height(), 0.0), 1.0)
        return [round(x, 5), round(y, 5)]

    def mousePressEvent(self, e):
        if self.box_mode and e.button() == Qt.LeftButton and not self._rect().isEmpty():
            self._box_start = self._norm(self.mapToScene(e.position().toPoint()))
            e.accept()
            return
        if self.drawing_enabled and e.button() == Qt.LeftButton and not self._rect().isEmpty():
            self._current = [self._norm(self.mapToScene(e.position().toPoint()))]
            self._temp_item = self._add_item(self.pen_color.name(), self._current)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.box_mode and self._box_start is not None:
            x1, y1 = self._norm(self.mapToScene(e.position().toPoint()))
            x0, y0 = self._box_start
            r = self._rect()
            rect = QRectF(min(x0, x1) * r.width(), min(y0, y1) * r.height(),
                          abs(x1 - x0) * r.width(), abs(y1 - y0) * r.height())
            if self._box_item is None:
                self._box_item = self.gscene.addRect(rect, QPen(QColor("#FFEB3B"), 2, Qt.DashLine))
                self._box_item.setZValue(12)
            else:
                self._box_item.setRect(rect)
            e.accept()
            return
        if self._current is not None:
            self._current.append(self._norm(self.mapToScene(e.position().toPoint())))
            self._temp_item.setPath(self._to_path(self._current))
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.box_mode and self._box_start is not None:
            x1, y1 = self._norm(self.mapToScene(e.position().toPoint()))
            x0, y0 = self._box_start
            self.cancel_box_selection()
            e.accept()
            box = [min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)]
            if box[2] > 0.01 and box[3] > 0.01:
                self.boxSelected.emit(box)
            return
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


# ====================================================================== Ligne de temps de codage
TIMELINE_COLORS = ["#1E88E5", "#E53935", "#43A047", "#FB8C00", "#8E24AA", "#00ACC1", "#6D4C41", "#D81B60",
                   "#7CB342", "#3949AB", "#F4511E", "#546E7A"]


def time_span(start_ms, end_ms=None) -> str:
    """« 01:05 » pour un instant, « 01:05–01:20 » pour un intervalle."""
    return mmss(start_ms) if end_ms is None else f"{mmss(start_ms)}–{mmss(end_ms)}"


class CodingTimeline(QWidget):
    """Ligne de temps sous le lecteur : une rangée par thème, un repère par annotation.

    Clic : aller à ce moment. Glisser dans une zone vide : sélectionner un intervalle à annoter.
    Glisser un repère : le déplacer ; glisser le bord d'un intervalle : le redimensionner.
    Ctrl + molette : zoom ; molette : défilement quand on a zoomé. Clic droit sur un repère : modifier, supprimer."""
    seekRequested = Signal(int)                # ms
    codeActivated = Signal(int)                # id de l'annotation
    rangeSelected = Signal(int, int)           # début, fin (ms) ; -1, -1 = sélection effacée
    spanChanged = Signal(int, int, int)        # id, début, fin (-1 = instant)
    editRequested = Signal(int)
    deleteRequested = Signal(int)
    viewChanged = Signal(int, int)             # portion affichée (ms) : pour les courbes alignées dessous

    LABEL_W, RULER_H, LANE_H, EDGE = 150, 20, 20, 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.duration = 0
        self.position = 0
        self.codes = []                     # dicts : id, name, timestamp, end_ms, note
        self.theme_colors = {}              # couleurs choisies par thème (chemin -> #rrggbb)
        self.lanes = []                     # chemins de thèmes, dans l'ordre d'affichage
        self.colors = {}
        self.v0, self.v1 = 0, 1
        self.selection = None               # (début, fin) en ms
        self._drag = None                   # dict décrivant le geste en cours
        self.setToolTip(tr("Cliquez pour aller à ce moment ; glissez dans une zone vide pour sélectionner un "
                           "intervalle, puis « Annoter ». Ctrl + molette : zoom."))
        self._update_height()

    # ------------------------------------------------------------------ données
    def set_duration(self, ms):
        self.duration = max(int(ms), 0)
        self.v0, self.v1 = 0, max(self.duration, 1)
        self.viewChanged.emit(self.v0, self.v1)
        self.update()

    def set_position(self, ms):
        self.position = int(ms)
        if self.duration and not (self.v0 <= self.position <= self.v1) and self._drag is None:
            span = self.v1 - self.v0                         # la tête de lecture sort de la vue zoomée
            self.v0 = min(max(self.position - span // 10, 0), max(self.duration - span, 0))
            self.v1 = self.v0 + span
            self.viewChanged.emit(self.v0, self.v1)
        self.update()

    def set_codes(self, rows, derived=()):
        """rows : annotations du média ; derived : extraits codés dans le verbatim synchronisé,
        dicts {id, name, timestamp, end_ms, note} affichés en pointillés et non déplaçables."""
        self.codes = [{"id": r["id"], "name": r["name"], "timestamp": int(r["timestamp"]),
                       "end_ms": r["end_ms"], "note": r["note"] or "", "derived": False} for r in rows]
        self.codes += [dict(d, derived=True) for d in derived]
        self.lanes = sorted({c["name"] for c in self.codes}, key=str.casefold)
        roots = sorted({n.split("/")[0] for n in self.lanes}, key=str.casefold)
        chosen = self.theme_colors
        self.colors = {n: QColor(theme_color_of(chosen, n) or
                                 TIMELINE_COLORS[roots.index(n.split("/")[0]) % len(TIMELINE_COLORS)])
                       for n in self.lanes}
        self._update_height()
        self.update()

    def set_selection(self, start, end):
        """Sélectionne l'intervalle [start, end] (ms), comme un glisser à la souris."""
        self.selection = (int(min(start, end)), int(max(start, end)))
        self.rangeSelected.emit(*self.selection)
        self.update()

    def clear_selection(self):
        if self.selection is not None:
            self.selection = None
            self.rangeSelected.emit(-1, -1)
            self.update()

    def fit(self):
        self.v0, self.v1 = 0, max(self.duration, 1)
        self.viewChanged.emit(self.v0, self.v1)
        self.update()

    def _update_height(self):
        self.setMinimumHeight(self.RULER_H + max(len(self.lanes), 1) * self.LANE_H + 4)

    # ------------------------------------------------------------------ géométrie
    def _track_w(self):
        return max(self.width() - self.LABEL_W - 6, 10)

    def _x(self, ms):
        return self.LABEL_W + (ms - self.v0) / max(self.v1 - self.v0, 1) * self._track_w()

    def _ms(self, x):
        ms = self.v0 + (x - self.LABEL_W) / self._track_w() * (self.v1 - self.v0)
        return int(min(max(ms, 0), self.duration))

    def _lane_y(self, i):
        return self.RULER_H + i * self.LANE_H

    def _code_rect(self, c):
        i = self.lanes.index(c["name"])
        y = self._lane_y(i) + 3
        x0 = self._x(c["timestamp"])
        if c["end_ms"] is None:
            return x0 - 5, y, 10, self.LANE_H - 6
        return x0, y, max(self._x(c["end_ms"]) - x0, 3), self.LANE_H - 6

    def _hit(self, pos):
        """(annotation, partie) sous le pointeur ; partie = "body", "start" ou "end"."""
        for c in reversed(self.codes):
            x, y, w, h = self._code_rect(c)
            if not (y <= pos.y() <= y + h and x - 2 <= pos.x() <= x + w + 2):
                continue
            if c["end_ms"] is not None and w > 2 * self.EDGE and not c["derived"]:
                if abs(pos.x() - x) <= self.EDGE:
                    return c, "start"
                if abs(pos.x() - (x + w)) <= self.EDGE:
                    return c, "end"
            return c, "body"
        return None, None

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        p.fillRect(self.rect(), pal.base())
        text_col, mid = pal.text().color(), pal.mid().color()
        fm = p.fontMetrics()
        # graduations
        span = max(self.v1 - self.v0, 1)
        step = next((s for s in (1000, 2000, 5000, 10000, 15000, 30000, 60000, 120000, 300000, 600000, 1800000)
                     if span / s <= self._track_w() / 70), 3600000)
        p.setPen(QPen(mid))
        t = (self.v0 // step) * step
        while t <= self.v1:
            if t >= self.v0:
                x = self._x(t)
                p.drawLine(int(x), self.RULER_H - 5, int(x), self.height())
                p.setPen(QPen(text_col))
                p.drawText(int(x) + 3, self.RULER_H - 6, mmss(t))
                p.setPen(QPen(mid))
            t += step
        p.drawLine(self.LABEL_W, self.RULER_H, self.width(), self.RULER_H)
        # rangées
        for i, name in enumerate(self.lanes):
            y = self._lane_y(i)
            if i % 2:
                p.fillRect(0, y, self.width(), self.LANE_H, pal.alternateBase())
            p.setPen(QPen(self.colors[name]))
            p.drawText(6, y, self.LABEL_W - 10, self.LANE_H, Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(name, Qt.ElideMiddle, self.LABEL_W - 10))
        if not self.lanes:
            p.setPen(QPen(mid))
            p.drawText(self.LABEL_W + 6, self.RULER_H, self._track_w(), self.LANE_H, Qt.AlignVCenter,
                       tr("Aucune annotation : glissez ici pour sélectionner un intervalle à coder."))
        # sélection
        if self.selection:
            a, b = self.selection
            sel = QColor(pal.highlight().color())
            sel.setAlpha(60)
            p.fillRect(int(self._x(a)), self.RULER_H, max(int(self._x(b) - self._x(a)), 1),
                       self.height() - self.RULER_H, sel)
        # repères
        p.setClipRect(self.LABEL_W, 0, self.width() - self.LABEL_W, self.height())
        for c in self.codes:
            x, y, w, h = self._code_rect(c)
            col = QColor(self.colors[c["name"]])
            if c["derived"]:
                p.setPen(QPen(col.darker(130), 1, Qt.DashLine))
                col.setAlpha(110)
            else:
                p.setPen(QPen(col.darker(140), 1))
            p.setBrush(QBrush(col))
            if c["end_ms"] is None:
                path = QPainterPath()
                cx, cy = x + w / 2, y + h / 2
                path.moveTo(cx, y)
                path.lineTo(cx + w / 2, cy)
                path.lineTo(cx, y + h)
                path.lineTo(cx - w / 2, cy)
                path.closeSubpath()
                p.drawPath(path)
            else:
                p.drawRoundedRect(QRectF(x, y, w, h), 3, 3)
        # tête de lecture
        if self.duration:
            x = self._x(self.position)
            p.setPen(QPen(QColor("#E53935"), 2))
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        p.end()

    # ------------------------------------------------------------------ souris
    def mousePressEvent(self, e):
        if not self.duration or e.button() != Qt.LeftButton or e.position().x() < self.LABEL_W:
            return super().mousePressEvent(e)
        pos = e.position()
        ms = self._ms(pos.x())
        if pos.y() < self.RULER_H:
            self._drag = {"kind": "scrub"}
            self.seekRequested.emit(ms)
            return
        c, part = self._hit(pos)
        if c is not None and c["derived"]:
            self._drag = {"kind": "derived", "code": c}
        elif c is not None:
            self._drag = {"kind": part, "code": c, "x0": pos.x(), "t0": c["timestamp"], "e0": c["end_ms"],
                          "moved": False}
        else:
            self._drag = {"kind": "select", "x0": pos.x(), "ms0": ms, "moved": False}

    def mouseMoveEvent(self, e):
        pos = e.position()
        d = self._drag
        if d is None:
            c, part = self._hit(pos) if pos.x() >= self.LABEL_W else (None, None)
            if c is not None and c["derived"]:
                part = "body"
            self.setCursor(Qt.PointingHandCursor if c is not None and c["derived"] else
                           Qt.SizeHorCursor if part in ("start", "end") else
                           Qt.OpenHandCursor if c is not None else Qt.ArrowCursor)
            return
        ms = self._ms(pos.x())
        if d["kind"] == "scrub":
            self.seekRequested.emit(ms)
            return
        if d["kind"] == "derived":
            return
        if abs(pos.x() - d["x0"]) < 4 and not d["moved"]:
            return
        d["moved"] = True
        if d["kind"] == "select":
            self.selection = (min(d["ms0"], ms), max(d["ms0"], ms))
        else:
            c = d["code"]
            delta = int((pos.x() - d["x0"]) / self._track_w() * (self.v1 - self.v0))
            if d["kind"] == "body":
                length = (d["e0"] - d["t0"]) if d["e0"] is not None else 0
                start = min(max(d["t0"] + delta, 0), max(self.duration - length, 0))
                c["timestamp"] = start
                c["end_ms"] = start + length if d["e0"] is not None else None
            elif d["kind"] == "start":
                c["timestamp"] = min(max(ms, 0), c["end_ms"] - 100)
            else:
                c["end_ms"] = max(min(ms, self.duration), c["timestamp"] + 100)
        self.update()

    def mouseReleaseEvent(self, e):
        d, self._drag = self._drag, None
        if d is None or e.button() != Qt.LeftButton:
            return super().mouseReleaseEvent(e)
        if d["kind"] == "scrub":
            return
        if d["kind"] == "derived":
            self.seekRequested.emit(d["code"]["timestamp"])
            return
        if d["kind"] == "select":
            if d["moved"] and self.selection and self.selection[1] - self.selection[0] >= 100:
                self.rangeSelected.emit(*self.selection)
            else:
                self.clear_selection()
                self.seekRequested.emit(self._ms(e.position().x()))
            self.update()
            return
        c = d["code"]
        if d["moved"]:
            self.spanChanged.emit(c["id"], c["timestamp"], -1 if c["end_ms"] is None else c["end_ms"])
        else:
            self.codeActivated.emit(c["id"])

    def contextMenuEvent(self, e):
        c, _ = self._hit(e.pos())
        if c is None or c["derived"]:
            return
        menu = QMenu(self)
        a_edit = menu.addAction(tr("✏️ Modifier l'annotation…"))
        a_del = menu.addAction(tr("🗑️ Supprimer l'annotation"))
        chosen = menu.exec(e.globalPos())
        if chosen is a_edit:
            self.editRequested.emit(c["id"])
        elif chosen is a_del:
            self.deleteRequested.emit(c["id"])

    def wheelEvent(self, e):
        if not self.duration:
            return super().wheelEvent(e)
        steps = e.angleDelta().y() / 120
        span = self.v1 - self.v0
        if e.modifiers() & Qt.ControlModifier:
            anchor = self._ms(e.position().x())
            new_span = int(min(max(span * (0.8 ** steps), 2000), max(self.duration, 1)))
            frac = (anchor - self.v0) / max(span, 1)
            self.v0 = int(min(max(anchor - frac * new_span, 0), max(self.duration - new_span, 0)))
            self.v1 = self.v0 + new_span
        elif span < self.duration:
            shift = int(-steps * span / 10)
            self.v0 = min(max(self.v0 + shift, 0), self.duration - span)
            self.v1 = self.v0 + span
        else:
            return super().wheelEvent(e)
        e.accept()
        self.viewChanged.emit(self.v0, self.v1)
        self.update()

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            c, _ = self._hit(e.pos())
            if c is not None:
                text = f"<b>{_html.escape(c['name'])}</b> [{time_span(c['timestamp'], c['end_ms'])}]"
                if c["derived"]:
                    text += " " + _html.escape(tr("(codé dans le verbatim)"))
                if c["note"]:
                    text += "<br>" + _html.escape(c["note"])
                QToolTip.showText(e.globalPos(), text, self)
                return True
        return super().event(e)

    def lane_summary(self):
        """{thème: (nombre d'annotations, durée totale en ms)} : pour l'export et les statistiques."""
        out = {}
        for c in self.codes:
            n, tot = out.get(c["name"], (0, 0))
            out[c["name"]] = (n + 1, tot + ((c["end_ms"] - c["timestamp"]) if c["end_ms"] is not None else 0))
        return out


# ====================================================================== Courbes physiologiques
class SignalStrip(QWidget):
    """Courbes (EDA, fréquence cardiaque, respiration…) sur une échelle de temps, une rangée par signal.

    Le temps affiché est en ms ; `offset_ms` décale les données (temps du signal + décalage = temps affiché), ce qui
    aligne les courbes sur une vidéo. Clic : aller à ce moment (`seekRequested`). En mode autonome, Ctrl + molette
    zoome et la molette fait défiler ; en mode lié (`follow=True`), la vue est imposée par `set_view`.
    """
    seekRequested = Signal(int)                # ms (temps affiché)

    RULER_H, LANE_H = 18, 54

    def __init__(self, label_w=150, follow=False, parent=None):
        super().__init__(parent)
        self.label_w = label_w
        self.follow = follow
        self.series = []                      # (nom, valeurs, couleur, unité)
        self.times = []                       # s
        self.marks = []                       # (t en s, libellé) : événements
        self.dots = []                        # (indice de série, temps en s) : réponses détectées
        self.offset_ms = 0
        self.duration = 0
        self.position = -1
        self.v0, self.v1 = 0, 1
        self._drag = False
        self.setMouseTracking(True)
        self._update_height()

    def set_data(self, times, series, marks=(), dots=(), offset_ms=0, duration_ms=None):
        import numpy as _np
        self.times = _np.asarray(times, dtype=float)
        self.series = [(n, _np.asarray(v, dtype=float), QColor(c), u) for n, v, c, u in series]
        self.marks = list(marks)
        self.dots = list(dots)
        self.offset_ms = int(offset_ms)
        end = int(self.times[-1] * 1000) + self.offset_ms if len(self.times) else 0
        self.duration = int(duration_ms) if duration_ms else max(end, 1)
        if not self.follow:
            self.v0, self.v1 = 0, max(self.duration, 1)
        self._update_height()
        self.update()

    def clear(self):
        self.set_data([], [])

    def set_view(self, v0, v1):
        self.v0, self.v1 = int(v0), max(int(v1), int(v0) + 1)
        self.update()

    def set_position(self, ms):
        self.position = int(ms)
        if not self.follow and self.duration and not (self.v0 <= self.position <= self.v1) and not self._drag:
            span = self.v1 - self.v0
            self.v0 = min(max(self.position - span // 10, 0), max(self.duration - span, 0))
            self.v1 = self.v0 + span
        self.update()

    def fit(self):
        self.v0, self.v1 = 0, max(self.duration, 1)
        self.update()

    def _update_height(self):
        self.setMinimumHeight(self.RULER_H + max(len(self.series), 1) * self.LANE_H + 4)

    def _track_w(self):
        return max(self.width() - self.label_w - 6, 10)

    def _lane_h(self):
        """Hauteur d'une rangée : au moins LANE_H, davantage si la zone est plus haute (onglet dédié)."""
        n = max(len(self.series), 1)
        return max(self.LANE_H, (self.height() - self.RULER_H - 4) // n)

    def _x(self, ms):
        return self.label_w + (ms - self.v0) / max(self.v1 - self.v0, 1) * self._track_w()

    def _ms(self, x):
        return int(self.v0 + (x - self.label_w) / self._track_w() * (self.v1 - self.v0))

    def paintEvent(self, event):
        import numpy as _np
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        p.fillRect(self.rect(), pal.base())
        text_col, mid = pal.text().color(), pal.mid().color()
        fm = p.fontMetrics()
        span = max(self.v1 - self.v0, 1)
        step = next((s for s in (1000, 2000, 5000, 10000, 15000, 30000, 60000, 120000, 300000, 600000, 1800000)
                     if span / s <= self._track_w() / 70), 3600000)
        grid = QColor(mid)
        grid.setAlpha(90)
        lane_h = self._lane_h()
        t = (self.v0 // step) * step
        while t <= self.v1:
            if t >= self.v0:
                x = self._x(t)
                p.setPen(QPen(grid))
                p.drawLine(int(x), self.RULER_H - 4, int(x), self.height())
                p.setPen(QPen(text_col))
                p.drawText(int(x) + 3, self.RULER_H - 5, mmss(t))
            t += step
        if not self.series:
            p.setPen(QPen(mid))
            p.drawText(self.label_w + 6, self.RULER_H, self._track_w(), lane_h, Qt.AlignVCenter,
                       tr("Aucun signal à afficher."))
        ts = self.times * 1000.0 + self.offset_ms if len(self.times) else self.times
        vis = (ts >= self.v0 - span * 0.02) & (ts <= self.v1 + span * 0.02) if len(ts) else _np.array([], bool)
        for i, (name, vals, col, unit) in enumerate(self.series):
            y0 = self.RULER_H + i * lane_h
            if i % 2:
                p.fillRect(0, y0, self.width(), lane_h, pal.alternateBase())
            p.setPen(QPen(col))
            p.drawText(6, y0, self.label_w - 10, min(lane_h // 2, 26), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(name, Qt.ElideRight, self.label_w - 10))
            sel = vals[vis] if len(vals) == len(ts) else _np.array([])
            sel = sel[_np.isfinite(sel)]
            if not len(sel):
                continue
            lo, hi = float(sel.min()), float(sel.max())
            if hi - lo < 1e-9:
                lo, hi = lo - 0.5, hi + 0.5
            p.setPen(QPen(mid))
            p.drawText(6, y0 + min(lane_h // 2, 26), self.label_w - 10, min(lane_h // 2, 26),
                       Qt.AlignVCenter | Qt.AlignLeft,
                       f"{lo:.3g} – {hi:.3g} {unit}".strip())
            top, h = y0 + 4, lane_h - 8
            idx = _np.nonzero(vis)[0]
            stride = max(1, len(idx) // max(self._track_w() * 2, 1))
            idx = idx[::stride]
            path = QPainterPath()
            started = False
            for k in idx:
                v = vals[k]
                if not _np.isfinite(v):
                    started = False
                    continue
                pt = QPointF(self._x(ts[k]), top + h - (v - lo) / (hi - lo) * h)
                if started:
                    path.lineTo(pt)
                else:
                    path.moveTo(pt)
                    started = True
            p.save()
            p.setClipRect(self.label_w, y0, self.width() - self.label_w, lane_h)
            p.setPen(QPen(col, 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            p.setBrush(QBrush(col.darker(130)))
            p.setPen(Qt.NoPen)
            for si, tt in self.dots:
                if si != i:
                    continue
                ms = tt * 1000.0 + self.offset_ms
                if self.v0 <= ms <= self.v1:
                    v = float(_np.interp(tt, self.times, vals))
                    p.drawEllipse(QPointF(self._x(ms), top + h - (v - lo) / (hi - lo) * h), 3, 3)
            p.restore()
        # événements
        p.save()
        p.setClipRect(self.label_w, 0, self.width() - self.label_w, self.height())
        labels = sorted({str(lab) for _, lab in self.marks}, key=str.casefold)
        px_per_ms = self._track_w() / max(self.v1 - self.v0, 1)
        text_end = -1e9
        for tt, lab in sorted(self.marks, key=lambda m: m[0]):
            ms = tt * 1000.0 + self.offset_ms
            if not (self.v0 <= ms <= self.v1):
                continue
            x = self._x(ms)
            col = QColor(TIMELINE_COLORS[(labels.index(str(lab)) + 3) % len(TIMELINE_COLORS)])
            line = QColor(col)
            line.setAlpha(150)
            p.setPen(QPen(line, 1, Qt.DashLine))
            p.drawLine(QPointF(x, self.RULER_H), QPointF(x, self.height()))
            text = fm.elidedText(str(lab), Qt.ElideRight, 110)
            if x + 3 > text_end + 6 and px_per_ms > 0:
                p.setPen(QPen(col))
                p.drawText(QPointF(x + 3, self.height() - 4), text)
                text_end = x + 3 + fm.horizontalAdvance(text)
        p.restore()
        if self.position >= 0 and self.duration:
            x = self._x(self.position)
            if x >= self.label_w:
                p.setPen(QPen(QColor("#E53935"), 2))
                p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().x() >= self.label_w and self.duration:
            self._drag = True
            self.seekRequested.emit(max(self._ms(e.position().x()), 0))
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag:
            self.seekRequested.emit(max(self._ms(e.position().x()), 0))

    def mouseReleaseEvent(self, e):
        self._drag = False
        super().mouseReleaseEvent(e)

    def wheelEvent(self, e):
        if self.follow or not self.duration:
            return super().wheelEvent(e)
        steps = e.angleDelta().y() / 120
        span = self.v1 - self.v0
        if e.modifiers() & Qt.ControlModifier:
            anchor = self._ms(e.position().x())
            new_span = int(min(max(span * (0.8 ** steps), 2000), max(self.duration, 1)))
            frac = (anchor - self.v0) / max(span, 1)
            self.v0 = int(min(max(anchor - frac * new_span, 0), max(self.duration - new_span, 0)))
            self.v1 = self.v0 + new_span
        elif span < self.duration:
            shift = int(-steps * span / 10)
            self.v0 = min(max(self.v0 + shift, 0), self.duration - span)
            self.v1 = self.v0 + span
        else:
            return super().wheelEvent(e)
        e.accept()
        self.update()

    def event(self, e):
        if e.type() == QEvent.ToolTip and e.pos().x() >= self.label_w and len(self.times):
            ms = self._ms(e.pos().x())
            near = [lab for tt, lab in self.marks
                    if abs(tt * 1000.0 + self.offset_ms - ms) <= (self.v1 - self.v0) / max(self._track_w(), 1) * 4]
            text = mmss(ms)
            if near:
                text += " · " + ", ".join(_html.escape(str(x)) for x in near[:4])
            QToolTip.showText(e.globalPos(), text, self)
            return True
        return super().event(e)


# ====================================================================== Verbatim synchronisé
class TranscriptView(QTextEdit):
    """Verbatim en lecture seule à côté du lecteur : la ligne en cours est surlignée et suivie ;
    un clic (sans sélection) sur une ligne demande d'aller à ce moment."""
    lineClicked = Signal(int)            # position du curseur cliquée

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self._current = None             # (pos_début, pos_fin) de la ligne surlignée
        self.follow = True               # défilement automatique pendant la lecture

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if e.button() == Qt.LeftButton and not self.textCursor().hasSelection():
            self.lineClicked.emit(self.cursorForPosition(e.position().toPoint()).position())

    def set_current_line(self, span):
        """span = (pos_début, pos_fin) en positions QTextCursor, ou None."""
        if span == self._current:
            return
        self._current = span
        sels = []
        if span is not None:
            sel = QTextEdit.ExtraSelection()
            col = QColor(self.palette().highlight().color())
            col.setAlpha(70)
            sel.format.setBackground(col)
            sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            c = QTextCursor(self.document())
            c.setPosition(min(span[0], self.document().characterCount() - 1))
            sel.cursor = c
            sels.append(sel)
            if self.follow and not self.textCursor().hasSelection():
                rect = self.cursorRect(c)
                view = self.viewport().rect()
                if rect.top() < view.height() * 0.15 or rect.bottom() > view.height() * 0.85:
                    bar = self.verticalScrollBar()
                    bar.setValue(bar.value() + rect.top() - int(view.height() * 0.3))
        self.setExtraSelections(sels)



# ====================================================================== espaces de travail (barre latérale)
class WorkspaceTabs(QWidget):
    """Pages de l'application rangées en espaces de travail : une barre d'icônes à gauche choisit l'espace,
    une rangée de sous-onglets (masquée s'il n'y a qu'une page) choisit la page.

    Reprend l'interface d'un QTabWidget à plat (addTab, count, tabText, widget, indexOf, currentIndex,
    currentWidget, setCurrentIndex, setCurrentWidget, currentChanged) : les indices sont ceux des pages dans
    l'ordre d'ajout, quel que soit l'espace. Un espace peut être masqué (modules non utilisés par le projet).
    """
    currentChanged = Signal(int)
    searchRequested = Signal()

    def __init__(self, parent=None, external_sidebar=False):
        """`external_sidebar` : la barre (`self.sidebar`) sera placée par l'appelant (barre d'outils à gauche de
        la fenêtre, avant les panneaux ancrés)."""
        super().__init__(parent)
        self._pages = []                 # (widget, label, group_key)
        self._groups = {}                # key -> {"label", "tabs": QTabWidget, "button": QToolButton, "visible"}
        self._order = []
        self._current = -1
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("workspaceSidebar")
        self.sidebar.setFixedWidth(96)
        self._side = QVBoxLayout(self.sidebar)
        self._side.setContentsMargins(4, 6, 4, 6)
        self._side.setSpacing(4)
        self.search_button = QToolButton()
        self.search_button.setText(tr("🔍 Chercher"))
        self.search_button.setToolTip(tr("Chercher un outil, une commande ou une leçon (Ctrl+P)"))
        self.search_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.search_button.clicked.connect(self.searchRequested.emit)
        self._side.addWidget(self.search_button)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        self._side.addWidget(line)
        self._side.addStretch(1)
        self._buttons = QButtonGroup(self)
        self._buttons.setExclusive(True)
        self.stack = QStackedWidget()
        if not external_sidebar:
            lay.addWidget(self.sidebar)
        lay.addWidget(self.stack, 1)
        self.restyle()

    def restyle(self):
        acc = theme.color("accent")
        self.sidebar.setStyleSheet(
            f"#workspaceSidebar {{ border-right: 1px solid {theme.color('grid')}; }}"
            "#workspaceSidebar QToolButton { border: none; border-radius: 6px; padding: 6px 2px; }"
            f"#workspaceSidebar QToolButton:hover {{ background: {theme.color('grid')}; }}"
            f"#workspaceSidebar QToolButton:checked {{ background: {acc}; color: white; font-weight: bold; }}")

    # ---- espaces
    def add_group(self, key, icon, label, tooltip=""):
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.currentChanged.connect(lambda _i, k=key: self._on_inner_changed(k))
        btn = QToolButton()
        btn.setText(label)
        btn.setIcon(emoji_icon(icon))
        btn.setIconSize(QSize(28, 28))
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        btn.setToolTip(tooltip or label)
        btn.setCheckable(True)
        btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        btn.setMinimumHeight(62)
        btn.clicked.connect(lambda _=False, k=key: self.show_group(k))
        self._buttons.addButton(btn)
        self._side.insertWidget(self._side.count() - 1, btn)
        self.stack.addWidget(tabs)
        self._groups[key] = {"label": f"{icon} {label}", "tabs": tabs, "button": btn, "visible": True}
        self._order.append(key)

    def groups(self):
        return list(self._order)

    def group_label(self, key):
        return self._groups[key]["label"]

    def group_button(self, key):
        return self._groups[key]["button"]

    def group_tabs(self, key):
        return self._groups[key]["tabs"]

    def group_of(self, index):
        return self._pages[index][2] if 0 <= index < len(self._pages) else None

    def current_group(self):
        return self.group_of(self._current)

    def is_group_visible(self, key):
        return self._groups[key]["visible"]

    def set_group_visible(self, key, visible):
        g = self._groups[key]
        g["visible"] = bool(visible)
        g["button"].setVisible(bool(visible))
        if not visible and self.current_group() == key:
            other = next((k for k in self._order if self._groups[k]["visible"]), None)
            if other is not None:
                self.show_group(other)

    def show_group(self, key):
        g = self._groups[key]
        if not g["visible"]:
            self.set_group_visible(key, True)
        self.stack.setCurrentWidget(g["tabs"])
        g["button"].setChecked(True)
        self._on_inner_changed(key)

    # ---- pages (interface de QTabWidget)
    def addTab(self, widget, label, group=None):
        key = group or self._order[-1]
        tabs = self._groups[key]["tabs"]
        tabs.blockSignals(True)
        tabs.addTab(widget, label)
        tabs.blockSignals(False)
        tabs.tabBar().setVisible(tabs.count() > 1)
        self._pages.append((widget, label, key))
        if self._current < 0:
            self.setCurrentIndex(0)
        return len(self._pages) - 1

    def count(self):
        return len(self._pages)

    def tabText(self, index):
        return self._pages[index][1] if 0 <= index < len(self._pages) else ""

    def widget(self, index):
        return self._pages[index][0] if 0 <= index < len(self._pages) else None

    def indexOf(self, widget):
        return next((i for i, p in enumerate(self._pages) if p[0] is widget), -1)

    def currentIndex(self):
        return self._current

    def currentWidget(self):
        return self.widget(self._current)

    def setCurrentWidget(self, widget):
        i = self.indexOf(widget)
        if i >= 0:
            self.setCurrentIndex(i)

    def setCurrentIndex(self, index):
        if not 0 <= index < len(self._pages):
            return
        widget, _, key = self._pages[index]
        tabs = self._groups[key]["tabs"]
        tabs.blockSignals(True)
        tabs.setCurrentWidget(widget)
        tabs.blockSignals(False)
        self.show_group(key)

    def _on_inner_changed(self, key):
        if self.stack.currentWidget() is not self._groups[key]["tabs"]:
            return
        idx = self.indexOf(self._groups[key]["tabs"].currentWidget())
        if idx != self._current and idx >= 0:
            self._current = idx
            self.currentChanged.emit(idx)

    def current_text(self):
        """« 🧬 Biosignaux › 🧠 EEG » (ou le nom de la page seule si l'espace n'en a qu'une)."""
        if self._current < 0:
            return ""
        _, label, key = self._pages[self._current]
        if self._groups[key]["tabs"].count() > 1:
            return f"{self._groups[key]['label']} › {label}"
        return label

    def page_target(self, index):
        """Zone à montrer pour aller à une page : l'icône de l'espace tant qu'il n'est pas affiché, puis le
        sous-onglet. → (widget, QRect)"""
        _, _, key = self._pages[index]
        g = self._groups[key]
        if self.current_group() != key or g["tabs"].count() == 1:
            return g["button"], g["button"].rect()
        bar = g["tabs"].tabBar()
        return bar, bar.tabRect(g["tabs"].indexOf(self._pages[index][0]))


def emoji_icon(char, size=64):
    """Icône dessinée à partir d'un émoji (les émojis du texte d'un bouton restent minuscules)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    f = QFont()
    f.setPixelSize(int(size * 0.78))
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, char)
    p.end()
    return QIcon(pm)


def _fold(text):
    """Minuscules sans accents ni émojis superflus, pour une recherche tolérante."""
    text = unicodedata.normalize("NFKD", str(text).replace("&", "")).casefold()
    return "".join(c for c in text if not unicodedata.combining(c))


class CommandPalette(QDialog):
    """Recherche rapide : tapez quelques lettres pour trouver un espace de travail, une commande d'un menu ou
    une leçon, puis Entrée. `entries` : liste de (titre, chemin, rappel)."""

    def __init__(self, entries, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Chercher un outil"))
        self.resize(640, 460)
        self.entries = [(t, p, cb, _fold(t + " " + p)) for t, p, cb in entries]
        self.chosen = None
        lay = QVBoxLayout(self)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(tr("Ex. : ICA, khi-carré, importer EEG, carte de chaleur…"))
        self.edit.textChanged.connect(self._filter)
        self.edit.installEventFilter(self)
        lay.addWidget(self.edit)
        self.list = QListWidget()
        self.list.itemActivated.connect(self._activate)
        lay.addWidget(self.list, 1)
        self.hint = QLabel(tr("↑ ↓ pour choisir, Entrée pour ouvrir, Échap pour fermer."))
        self.hint.setStyleSheet(f"color:{theme.color('muted')}")
        lay.addWidget(self.hint)
        self._filter("")

    def matches(self, query):
        """Indices des entrées contenant tous les mots ; si certaines les contiennent en début de mot, seulement
        celles-là (« ICA » ne ramène pas « Empatica »)."""
        words = _fold(query).split()
        pats = [re.compile(r"(^|[^\w])" + re.escape(w)) for w in words]
        loose, strict = [], []
        for i, (title, path, _, hay) in enumerate(self.entries):
            if all(w in hay for w in words):
                ft = _fold(title)
                score = (-sum(1 for p in pats if p.search(ft)), 0 if all(w in ft for w in words) else 1, i)
                (strict if all(p.search(hay) for p in pats) else loose).append((score, i))
        return [i for _, i in sorted(strict or loose)]

    def _filter(self, text):
        self.list.clear()
        for i in self.matches(text)[:200]:
            title, path, _, _ = self.entries[i]
            it = QListWidgetItem(f"{title}\n    {path}" if path else title)
            it.setData(Qt.UserRole, i)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def eventFilter(self, obj, ev):
        if obj is self.edit and ev.type() == QEvent.Type.KeyPress:
            k = ev.key()
            if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                row = self.list.currentRow() + (1 if k == Qt.Key.Key_Down else -1)
                self.list.setCurrentRow(max(0, min(row, self.list.count() - 1)))
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self.list.currentItem() is not None:
                    self._activate(self.list.currentItem())
                return True
        return super().eventFilter(obj, ev)

    def _activate(self, item):
        self.chosen = self.entries[item.data(Qt.UserRole)][2]
        self.accept()



class ModulesDialog(QDialog):
    """« À quoi servira ce projet ? » : cases à cocher des espaces de travail à afficher.
    `modules` : liste de (clé, nom, description) ; `checked` : clés cochées au départ."""

    def __init__(self, modules, checked, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Espaces de travail du projet"))
        lay = QVBoxLayout(self)
        head = QLabel(tr("<b>À quoi servira ce projet ?</b><br>Seuls les espaces cochés apparaîtront dans la barre "
                         "de gauche. Vous pourrez les changer à tout moment : <i>Affichage › Espaces de travail du "
                         "projet</i>."))
        head.setWordWrap(True)
        lay.addWidget(head)
        self.boxes = {}
        for key, name, desc in modules:
            cb = QCheckBox(name)
            cb.setChecked(key in checked)
            cb.toggled.connect(self._update)
            lay.addWidget(cb)
            d = QLabel(desc)
            d.setWordWrap(True)
            d.setStyleSheet(f"color:{theme.color('muted')}; margin-left: 22px")
            lay.addWidget(d)
            self.boxes[key] = cb
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self._update()

    def _update(self):
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(bool(self.selected()))

    def selected(self):
        return [k for k, cb in self.boxes.items() if cb.isChecked()]



class ShortcutsDialog(QDialog):
    """Aide-mémoire des raccourcis clavier. `sections` : [(titre, [(touches, description)])]."""

    def __init__(self, sections, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Raccourcis clavier"))
        self.resize(620, 640)
        lay = QVBoxLayout(self)
        view = QTextBrowser()
        rows = []
        for title, items in sections:
            rows.append(f"<tr><td colspan='2' style='padding-top:10px'><b>{_html.escape(title)}</b></td></tr>")
            for keys, desc in items:
                rows.append(f"<tr><td style='padding:2px 14px 2px 4px; white-space:nowrap'><code>"
                            f"{_html.escape(keys)}</code></td><td>{_html.escape(desc)}</td></tr>")
        view.setHtml("<table>" + "".join(rows) + "</table>")
        lay.addWidget(view)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
