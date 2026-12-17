"""OgmaLab – mode Quantitatif : éditeur de données (données / variables), transformations, analyses, résultats.

QuantWorkspace est un widget autonome affiché dans l'onglet « Données quantitatives » de la fenêtre principale
(interface unique pour tous les projets).
"""
from i18n import tr, trf  # noqa: E402,F401
import datetime
import json
import math
import os
import traceback

import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QImage, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMenuBar, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QSplitter, QStyledItemDelegate, QTableView, QTabWidget, QTextBrowser, QToolButton, QVBoxLayout,
    QWidget,
)

import quant_advanced as qa
import quant_data as qd
import quant_stats as qs
import rct_menu
import i18n
import theme

MEASURE_ICON = {"scale": "📏", "ordinal": "📶", "nominal": "🏷️"}
ALIGN_NUM = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
ALIGN_TXT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter


# ====================================================================== modèles Qt
class DataModel(QAbstractTableModel):
    """Affichage des données : une ligne vide en bas permet d'ajouter des observations par saisie."""

    def __init__(self, workspace):
        super().__init__()
        self.ws = workspace
        self.show_labels = False

    @property
    def ds(self):
        return self.ws.ds

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.ds is None else self.ds.n_rows + 1

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.ds is None else len(self.ds.variables)

    def _text(self, row, col):
        var = self.ds.variables[col]
        val = self.ds.df.iat[row, col]
        if var["type"] == "numeric":
            if val is None or (isinstance(val, float) and math.isnan(val)):
                return ""
            if self.show_labels and qd.vkey(val) in var["values"]:
                return var["values"][qd.vkey(val)]
            return f"{val:.{int(var['decimals'])}f}".replace(".", i18n.decimal_sep())
        if self.show_labels and val in var["values"]:
            return var["values"][val]
        return "" if val is None else str(val)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or self.ds is None:
            return None
        row, col = index.row(), index.column()
        if row >= self.ds.n_rows:
            return None
        var = self.ds.variables[col]
        if role == Qt.ItemDataRole.DisplayRole:
            return self._text(row, col)
        if role == Qt.ItemDataRole.EditRole:
            val = self.ds.df.iat[row, col]
            if var["type"] == "numeric":
                return "" if (isinstance(val, float) and math.isnan(val)) else qd.vkey(val).replace(".", i18n.decimal_sep())
            return str(val)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return ALIGN_NUM if var["type"] == "numeric" else ALIGN_TXT
        if role == Qt.ItemDataRole.ForegroundRole and self._user_missing(var, self.ds.df.iat[row, col]):
            return QBrush(QColor(theme.color("error")))
        if role == Qt.ItemDataRole.ToolTipRole and var["label"]:
            return var["label"]
        return None

    @staticmethod
    def _user_missing(var, val):
        """Valeur déclarée manquante par l'utilisateur (affichée en rouge)."""
        if val is None or (isinstance(val, float) and math.isnan(val)) or val == "":
            return False
        miss = var["missing"]
        if var["type"] == "numeric":
            rng = miss.get("range")
            return val in miss.get("discrete", []) or bool(rng and rng[0] <= val <= rng[1])
        return str(val) in [str(d) for d in miss.get("discrete", [])]

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if self.ds is None:
            return None
        if orientation == Qt.Orientation.Horizontal:
            if section >= len(self.ds.variables):
                return None
            var = self.ds.variables[section]
            if role == Qt.ItemDataRole.DisplayRole:
                return var["name"]
            if role == Qt.ItemDataRole.ToolTipRole:
                return var["label"] or var["name"]
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            if section >= self.ds.n_rows:
                return "*"
            return str(section + 1)
        if role == Qt.ItemDataRole.ForegroundRole and section < self.ds.n_rows:
            if not self.ws.filter_cache.iat[section]:
                return QBrush(QColor(theme.color("disabled")))
        if role == Qt.ItemDataRole.FontRole and section < self.ds.n_rows and not self.ws.filter_cache.iat[section]:
            f = QFont()
            f.setStrikeOut(True)
            return f
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if role != Qt.ItemDataRole.EditRole or not index.isValid():
            return False
        row, col = index.row(), index.column()
        name = self.ds.variables[col]["name"]
        grow = row >= self.ds.n_rows
        try:
            if grow:
                self.beginInsertRows(QModelIndex(), self.ds.n_rows + 1, row + 1)
            self.ds.set_value(row, name, value)
        except ValueError as e:
            if grow:
                self.endInsertRows()
            self.ws.status(str(e), error=True)
            return False
        if grow:
            self.endInsertRows()
        self.dataChanged.emit(index, index)
        self.ws.mark_dirty()
        return True

    def reset(self):
        self.beginResetModel()
        self.endResetModel()


VAR_COLS = [tr("Nom"), tr("Type"), tr("Décimales"), tr("Libellé"), tr("Valeurs"), tr("Manquant"), tr("Mesure")]


class VariableModel(QAbstractTableModel):
    def __init__(self, workspace):
        super().__init__()
        self.ws = workspace

    @property
    def ds(self):
        return self.ws.ds

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.ds is None else len(self.ds.variables) + 1

    def columnCount(self, parent=QModelIndex()):
        return len(VAR_COLS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return VAR_COLS[section]
        return "*" if self.ds is None or section >= len(self.ds.variables) else str(section + 1)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or self.ds is None or index.row() >= len(self.ds.variables):
            return None
        v = self.ds.variables[index.row()]
        c = index.column()
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            if c == 0:
                return v["name"]
            if c == 1:
                return qd.TYPES[v["type"]]
            if c == 2:
                return str(v["decimals"])
            if c == 3:
                return v["label"]
            if c == 4:
                return qd.values_to_text(v["values"])
            if c == 5:
                return qd.missing_to_text(v["missing"])
            if c == 6:
                return (MEASURE_ICON[v["measure"]] + " " if role == Qt.ItemDataRole.DisplayRole else "") + \
                    qd.MEASURES[v["measure"]]
        if role == Qt.ItemDataRole.ToolTipRole:
            if c == 4:
                return tr("Format : 1=Homme; 2=Femme")
            if c == 5:
                return tr("Format : 99; -1  ou  90 THRU 99")
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        f = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.row() < len(self.ds.variables) or index.column() == 0:
            f |= Qt.ItemFlag.ItemIsEditable
        return f

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if role != Qt.ItemDataRole.EditRole or not index.isValid():
            return False
        row, c = index.row(), index.column()
        ds = self.ds
        value = str(value)
        try:
            if row >= len(ds.variables):
                name = value.strip()
                if not name:
                    return False
                if not qd.NAME_RE.match(name) or name in ds.names():
                    raise ValueError(trf("Nom invalide ou déjà utilisé : « {0} ».", name))
                self.beginInsertRows(QModelIndex(), row + 1, row + 1)
                ds.add_variable(name)
                self.endInsertRows()
                self.ws.structure_changed()
                return True
            v = ds.variables[row]
            if c == 0:
                ds.rename_variable(v["name"], value.strip())
            elif c == 1:
                vtype = "numeric" if value.startswith("Num") else "string"
                lost = ds.change_type(v["name"], vtype)
                if lost:
                    self.ws.status(trf("{0} valeur(s) non numérique(s) ont été effacées.", lost), error=True)
            elif c == 2:
                v["decimals"] = max(0, min(16, int(value)))
            elif c == 3:
                v["label"] = value
            elif c == 4:
                v["values"] = qd.text_to_values(value)
            elif c == 5:
                v["missing"] = qd.text_to_missing(value, v["type"])
            elif c == 6:
                rev = {lab: k for k, lab in qd.MEASURES.items()}
                v["measure"] = rev.get(value.strip(), v["measure"])
        except ValueError as e:
            self.ws.status(str(e), error=True)
            return False
        self.dataChanged.emit(self.index(row, 0), self.index(row, len(VAR_COLS) - 1))
        self.ws.structure_changed()
        return True

    def reset(self):
        self.beginResetModel()
        self.endResetModel()


class ComboDelegate(QStyledItemDelegate):
    def __init__(self, choices, parent=None):
        super().__init__(parent)
        self.choices = choices

    def createEditor(self, parent, option, index):
        cb = QComboBox(parent)
        cb.addItems(self.choices)
        return cb

    def setEditorData(self, editor, index):
        txt = index.data(Qt.ItemDataRole.EditRole) or ""
        i = editor.findText(txt)
        editor.setCurrentIndex(max(i, 0))

    def setModelData(self, editor, model, index):
        model.setData(index, editor.currentText(), Qt.ItemDataRole.EditRole)


class DataTable(QTableView):
    """Tableau de données avec copier / coller compatible Excel et effacement par Suppr."""

    def __init__(self, workspace):
        super().__init__()
        self.ws = workspace

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Copy):
            self.copy_selection()
            return
        if event.matches(QKeySequence.StandardKey.Paste):
            self.paste()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.state() != QAbstractItemView.State.EditingState:
            for idx in self.selectedIndexes():
                if idx.row() < self.ws.ds.n_rows:
                    self.model().setData(idx, "", Qt.ItemDataRole.EditRole)
            return
        super().keyPressEvent(event)

    def copy_selection(self):
        idxs = self.selectedIndexes()
        if not idxs:
            return
        rows = sorted({i.row() for i in idxs})
        cols = sorted({i.column() for i in idxs})
        m = self.model()
        lines = []
        for r in rows:
            lines.append("\t".join(m.data(m.index(r, c), Qt.ItemDataRole.EditRole) or "" for c in cols))
        QApplication.clipboard().setText("\n".join(lines))

    def paste(self):
        text = QApplication.clipboard().text()
        if not text:
            return
        cur = self.currentIndex()
        r0, c0 = (cur.row(), cur.column()) if cur.isValid() else (0, 0)
        lines = [ln.split("\t") for ln in text.rstrip("\n").split("\n")]
        ds = self.ws.ds
        width = max(len(ln) for ln in lines)
        while c0 + width > len(ds.variables):
            ds.add_variable()
        if r0 + len(lines) > ds.n_rows:
            ds.insert_rows(ds.n_rows, r0 + len(lines) - ds.n_rows)
        errors = 0
        for i, ln in enumerate(lines):
            for j, val in enumerate(ln):
                try:
                    ds.set_value(r0 + i, ds.variables[c0 + j]["name"], val.strip())
                except ValueError:
                    errors += 1
        self.ws.structure_changed()
        if errors:
            self.ws.status(trf("{0} cellule(s) non numérique(s) ignorée(s) lors du collage.", errors), error=True)


class OutputBrowser(QTextBrowser):
    """Visionneuse de résultats : les figures sont servies depuis la mémoire (schéma ogfig:)."""

    def __init__(self):
        super().__init__()
        self.images = {}
        self.setOpenLinks(False)

    def loadResource(self, rtype, url):
        key = url.toString()
        if key in self.images:
            return self.images[key]
        return super().loadResource(rtype, url)


# ====================================================================== boîte d'analyse générique
class AnalysisDialog(QDialog):
    """Sélection de variables (liste source → cases cibles) + options, à la manière des boîtes SPSS.

    slots   : [{"key", "label", "multi": bool, "numeric": bool}]
    options : [("check", key, label, défaut) | ("checks", key, titre, [(k, label, défaut)]) |
               ("combo", key, label, [choix], défaut) | ("line", key, label, défaut) |
               ("double", key, label, défaut, min, max, décimales) | ("label", texte)]
    """

    def __init__(self, parent, title, ds, slots, options=(), memory=None, help_text="", tutor_hook=None,
                 help_provider=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.title_ = title
        self.resize(720, 520)
        self.ds = ds
        self.slots = slots
        self.widgets = {}
        memory = memory or {}
        main = QVBoxLayout(self)
        if help_text:
            h = QLabel(help_text)
            h.setWordWrap(True)
            h.setStyleSheet(f"color:{theme.color('muted')}")
            main.addWidget(h)
        top = QHBoxLayout()
        main.addLayout(top, 1)
        self.source = QListWidget()
        self.source.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for v in ds.variables:
            it = QListWidgetItem(f"{MEASURE_ICON[v['measure']]} {v['label'] or v['name']}"
                                 + (f"  [{v['name']}]" if v["label"] else ""))
            it.setData(Qt.ItemDataRole.UserRole, v["name"])
            it.setToolTip(f"{v['name']} – {qd.TYPES[v['type']]}, {qd.MEASURES[v['measure']]}")
            self.source.addItem(it)
        self.source.itemDoubleClicked.connect(self._auto_add)
        top.addWidget(self.source, 1)
        right = QVBoxLayout()
        top.addLayout(right, 1)
        self.targets = {}
        for s in slots:
            row = QHBoxLayout()
            col = QVBoxLayout()
            b_add = QToolButton()
            b_add.setText("➡")
            b_add.clicked.connect(lambda _=False, k=s["key"]: self._add_to(k))
            b_rem = QToolButton()
            b_rem.setText("⬅")
            b_rem.clicked.connect(lambda _=False, k=s["key"]: self._remove_from(k))
            col.addWidget(b_add)
            col.addWidget(b_rem)
            col.addStretch(1)
            row.addLayout(col)
            box = QVBoxLayout()
            box.addWidget(QLabel(s["label"] + ("" if s.get("multi") else tr(" (une variable)"))))
            lw = QListWidget()
            lw.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            lw.setMaximumHeight(140 if s.get("multi") else 30)
            lw.itemDoubleClicked.connect(lambda item, k=s["key"]: self._remove_item(k, item))
            box.addWidget(lw)
            row.addLayout(box, 1)
            right.addLayout(row)
            self.targets[s["key"]] = lw
            for name in memory.get(s["key"], []) if s.get("multi") else ([memory[s["key"]]] if memory.get(s["key"]) else []):
                if name in ds.names():
                    self._put(s["key"], name)
        right.addStretch(1)
        if options:
            opt_w = QWidget()
            form = QFormLayout(opt_w)
            for spec in options:
                kind = spec[0]
                if kind == "label":
                    lab = QLabel(spec[1])
                    lab.setWordWrap(True)
                    form.addRow(lab)
                    continue
                key = spec[1]
                if kind == "check":
                    w = QCheckBox(spec[2])
                    w.setChecked(bool(memory.get(key, spec[3])))
                    form.addRow(w)
                elif kind == "checks":
                    w = QGroupBox(spec[2])
                    grid = QGridLayout(w)
                    w.boxes = {}
                    remembered = memory.get(key)
                    for i, (k, lab, default) in enumerate(spec[3]):
                        cb = QCheckBox(lab)
                        cb.setChecked(k in remembered if remembered is not None else default)
                        grid.addWidget(cb, i // 3, i % 3)
                        w.boxes[k] = cb
                    form.addRow(w)
                elif kind == "combo":
                    w = QComboBox()
                    w.addItems(spec[3])
                    w.setCurrentText(memory.get(key, spec[4]))
                    form.addRow(spec[2], w)
                elif kind == "line":
                    w = QLineEdit(str(memory.get(key, spec[3])))
                    form.addRow(spec[2], w)
                elif kind == "double":
                    w = QDoubleSpinBox()
                    w.setRange(spec[4], spec[5])
                    w.setDecimals(spec[6])
                    w.setValue(float(memory.get(key, spec[3])))
                    form.addRow(spec[2], w)
                else:
                    raise ValueError(kind)
                self.widgets[key] = (kind, w)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(opt_w)
            scroll.setMaximumHeight(260)
            main.addWidget(scroll)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
                              | QDialogButtonBox.StandardButton.Reset)
        bb.button(QDialogButtonBox.StandardButton.Reset).setText(tr("Réinitialiser"))
        bb.button(QDialogButtonBox.StandardButton.Reset).clicked.connect(self._reset_targets)
        if help_provider is not None and help_provider.has(title):
            b_help = bb.addButton(tr("❓ Quand utiliser ce test ?"), QDialogButtonBox.ButtonRole.HelpRole)
            b_help.setToolTip(tr("But, conditions d'application, alternatives et modèle de rapport APA"))
            b_help.clicked.connect(lambda: help_provider.show(self, title))
        if tutor_hook is not None:
            b_tut = bb.addButton(tr("🎓 Demander au tuteur"), QDialogButtonBox.ButtonRole.HelpRole)
            b_tut.clicked.connect(lambda: tutor_hook(
                self, trf("Boîte « {0} »", title), self.describe(),
                trf("À quoi sert « {0} », quand l'utiliser et quelles options choisir dans mon cas ?", title)))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        main.addWidget(bb)

    def _slot(self, key):
        return next(s for s in self.slots if s["key"] == key)

    def _put(self, key, name):
        lw = self.targets[key]
        s = self._slot(key)
        if s.get("numeric") and self.ds.var(name)["type"] != "numeric":
            QMessageBox.information(self, tr("Variable"), trf("« {0} » est une variable chaîne : une variable numérique est requise.", name))
            return False
        if not s.get("multi"):
            lw.clear()
        elif any(lw.item(i).data(Qt.ItemDataRole.UserRole) == name for i in range(lw.count())):
            return False
        v = self.ds.var(name)
        it = QListWidgetItem(f"{MEASURE_ICON[v['measure']]} {v['label'] or name}")
        it.setData(Qt.ItemDataRole.UserRole, name)
        lw.addItem(it)
        return True

    def _add_to(self, key):
        for it in self.source.selectedItems():
            self._put(key, it.data(Qt.ItemDataRole.UserRole))
            if not self._slot(key).get("multi"):
                break

    def _auto_add(self, item):
        for s in self.slots:
            lw = self.targets[s["key"]]
            if s.get("multi") or lw.count() == 0:
                self._put(s["key"], item.data(Qt.ItemDataRole.UserRole))
                return

    def _remove_from(self, key):
        lw = self.targets[key]
        for it in lw.selectedItems() or ([lw.item(0)] if lw.count() == 1 else []):
            lw.takeItem(lw.row(it))

    def _remove_item(self, key, item):
        lw = self.targets[key]
        lw.takeItem(lw.row(item))

    def _reset_targets(self):
        for lw in self.targets.values():
            lw.clear()

    def describe(self):
        """Description textuelle de la boîte (variables choisies, options) pour le tuteur."""
        lines = [trf("Boîte de dialogue ouverte : {0}", self.title_)]
        vals = self.values()
        for s in self.slots:
            v = vals[s["key"]]
            names = v if isinstance(v, list) else ([v] if v else [])
            desc = [f"{n} ({self.ds.label(n)}, {qd.MEASURES[self.ds.var(n)['measure']]})" for n in names]
            lines.append(f"{s['label']} : {', '.join(desc) or tr("(vide)")}")
        for key, (kind, w) in self.widgets.items():
            lines.append(trf("Option {0} : {1}", key, vals.get(key)))
        return "\n".join(lines)

    def values(self):
        out = {}
        for s in self.slots:
            lw = self.targets[s["key"]]
            names = [lw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(lw.count())]
            out[s["key"]] = names if s.get("multi") else (names[0] if names else None)
        for key, (kind, w) in self.widgets.items():
            if kind == "check":
                out[key] = w.isChecked()
            elif kind == "checks":
                out[key] = [k for k, cb in w.boxes.items() if cb.isChecked()]
            elif kind == "combo":
                out[key] = w.currentText()
            elif kind == "line":
                out[key] = w.text()
            elif kind == "double":
                out[key] = w.value()
        return out


class InterpretDialog(QDialog):
    """« Interpréter ce résultat » : lecture produite par des règles à partir des valeurs exactes."""

    def __init__(self, parent, entry, level, tutor_hook=None):
        super().__init__(parent)
        self.entry = entry
        self.setWindowTitle(trf("Interpréter – {0}", entry['title']))
        self.resize(760, 620)
        lay = QVBoxLayout(self)
        view = QTextBrowser()
        view.setOpenExternalLinks(False)
        view.setHtml(qs.interpretation_html(entry, level))
        lay.addWidget(view, 1)
        row = QHBoxLayout()
        b_copy = QPushButton(tr("📋 Copier les phrases APA"))
        b_copy.setEnabled(bool(qs.interpretation_apa(entry)))
        b_copy.clicked.connect(self._copy)
        row.addWidget(b_copy)
        if tutor_hook is not None:
            b_tut = QPushButton(tr("🎓 Poser une question au tuteur"))
            b_tut.clicked.connect(lambda: tutor_hook(
                self, trf("Résultat « {0} »", entry['title']), qs.entry_to_text(entry),
                tr("J'ai lu l'interprétation automatique de ce résultat. Aide-moi à comprendre ce qu'elle signifie pour ma question de recherche et ce que je dois vérifier avant de conclure.")))
            row.addWidget(b_tut)
        row.addStretch(1)
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.accept)
        row.addWidget(b_close)
        lay.addLayout(row)
        self.copied = QLabel()
        self.copied.setStyleSheet(f"color:{theme.color('ok')}")
        lay.addWidget(self.copied)

    def _copy(self):
        QApplication.clipboard().setText(qs.interpretation_apa(self.entry))
        self.copied.setText(tr("Phrases APA copiées dans le presse-papiers. Relisez-les et adaptez-les à votre texte."))


class ComputeDialog(QDialog):
    def __init__(self, parent, ds):
        super().__init__(parent)
        self.setWindowTitle(tr("Calculer la variable"))
        self.resize(720, 460)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.target = QLineEdit()
        self.target.setPlaceholderText(tr("nom de la variable cible (nouvelle ou existante)"))
        self.label = QLineEdit()
        form.addRow(tr("Variable cible :"), self.target)
        form.addRow(tr("Libellé :"), self.label)
        lay.addLayout(form)
        mid = QHBoxLayout()
        self.vars = QListWidget()
        for v in ds.variables:
            it = QListWidgetItem(f"{MEASURE_ICON[v['measure']]} {v['name']}")
            it.setData(Qt.ItemDataRole.UserRole, v["name"])
            self.vars.addItem(it)
        self.vars.itemDoubleClicked.connect(self._insert)
        mid.addWidget(self.vars, 1)
        right = QVBoxLayout()
        right.addWidget(QLabel(tr("Expression numérique :")))
        self.expr = QPlainTextEdit()
        right.addWidget(self.expr, 1)
        help_ = QLabel(qd.SPSS_FUNCS_HELP + tr("\nExemple : MEAN(item1, item2, item3)  ou  IF(age >= 18, 1, 0)"))
        help_.setWordWrap(True)
        help_.setStyleSheet(f"color:{theme.color('muted')}")
        right.addWidget(help_)
        mid.addLayout(right, 2)
        lay.addLayout(mid, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _insert(self, item):
        name = item.data(Qt.ItemDataRole.UserRole)
        self.expr.insertPlainText(name if (qd.NAME_RE.match(name) and "." not in name) else f'col("{name}")')


class RecodeDialog(QDialog):
    def __init__(self, parent, ds):
        super().__init__(parent)
        self.setWindowTitle(tr("Recoder"))
        self.resize(560, 440)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.source = QComboBox()
        self.source.addItems(ds.names())
        self.target = QLineEdit()
        self.target.setPlaceholderText(tr("vide = recoder dans la même variable"))
        self.label = QLineEdit()
        self.out_type = QComboBox()
        self.out_type.addItems([tr("Numérique"), tr("Chaîne")])
        form.addRow(tr("Variable source :"), self.source)
        form.addRow(tr("Variable cible :"), self.target)
        form.addRow(tr("Libellé de la cible :"), self.label)
        form.addRow(tr("Type du résultat :"), self.out_type)
        lay.addLayout(form)
        lay.addWidget(QLabel(tr("Règles « ancienne valeur = nouvelle valeur » (une par ligne) :")))
        self.rules = QPlainTextEdit()
        self.rules.setPlaceholderText(tr("LOWEST THRU 17 = 1\n18 THRU 64 = 2\n65 THRU HIGHEST = 3\nMISSING = SYSMIS\nELSE = COPY"))
        lay.addWidget(self.rules, 1)
        h = QLabel(tr("Mots-clés : THRU, LOWEST, HIGHEST, MISSING, ELSE ; à droite : une valeur, COPY ou SYSMIS. Les règles sont évaluées dans l'ordre ; les valeurs non couvertes deviennent manquantes (ajoutez ELSE = COPY pour les conserver)."))
        h.setWordWrap(True)
        h.setStyleSheet(f"color:{theme.color('muted')}")
        lay.addWidget(h)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


# ====================================================================== espace de travail
class QuantWorkspace(QWidget):
    def __init__(self, db, parent=None, menubar=None, quit_callback=None):
        super().__init__(parent)
        self.db = db
        self.ds = None
        self.tutor_hook = None          # fn(parent, libellé, contexte, question) – fourni par la fenêtre principale
        self.chooser_hook = None        # ouvre l'assistant « Quel test choisir ? »
        self.help_provider = None       # objet {has(titre), show(parent, titre)} : aide « Quand utiliser ce test ? »
        self.level_getter = None        # fn() -> niveau du tutoriel (adapte l'interprétation)
        self.interpret_count = 0        # nombre d'interprétations ouvertes (vérifications du tutoriel)
        self.filter_cache = pd.Series(dtype=bool)
        self.memory = {}
        self._dirty = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self.flush)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.embedded = menubar is None
        self.menubar = menubar if menubar is not None else QMenuBar(self)
        if self.embedded:
            lay.setMenuBar(self.menubar)
        self._build_menus(quit_callback)

        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Jeu de données :")))
        self.ds_combo = QComboBox()
        self.ds_combo.setMinimumWidth(220)
        self.ds_combo.currentIndexChanged.connect(self._on_dataset_changed)
        bar.addWidget(self.ds_combo)
        for text, slot in (("🆕 Nouveau", self.new_dataset), (tr("📥 Importer…"), self.import_data), (tr("📤 Exporter…"), self.export_data)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            bar.addWidget(b)
        self.labels_toggle = QCheckBox(tr("Étiquettes de valeurs"))
        self.labels_toggle.toggled.connect(self._toggle_labels)
        bar.addWidget(self.labels_toggle)
        bar.addStretch(1)
        self.info = QLabel()
        self.info.setStyleSheet(f"color:{theme.color('accent')}; font-weight:600")
        bar.addWidget(self.info)
        lay.addLayout(bar)

        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        self.data_model = DataModel(self)
        self.data_view = DataTable(self)
        self.data_view.setModel(self.data_model)
        self.data_view.horizontalHeader().setDefaultSectionSize(90)
        self.data_view.verticalHeader().setDefaultSectionSize(22)
        self.tabs.addTab(self.data_view, tr("📋 Affichage des données"))

        self.var_model = VariableModel(self)
        self.var_view = QTableView()
        self.var_view.setModel(self.var_model)
        self.var_view.setItemDelegateForColumn(1, ComboDelegate(list(qd.TYPES.values()), self.var_view))
        self.var_view.setItemDelegateForColumn(6, ComboDelegate(list(qd.MEASURES.values()), self.var_view))
        hh = self.var_view.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for c, w in enumerate((130, 100, 80, 220, 260, 150, 110)):
            self.var_view.setColumnWidth(c, w)
        self.tabs.addTab(self.var_view, tr("🧾 Affichage des variables"))

        out_w = QWidget()
        ol = QVBoxLayout(out_w)
        ob = QHBoxLayout()
        for text, slot in ((tr("🔎 Interpréter ce résultat"), self.interpret_output),
                           (tr("🎓 Expliquer avec le tuteur"), self.explain_output),
                           (tr("💾 Exporter en Word…"), self.export_output_docx), (tr("🌐 Exporter en HTML…"), self.export_output_html),
                           (tr("🗑️ Supprimer la sélection"), self.delete_output), (tr("🧹 Tout effacer"), self.clear_outputs)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            ob.addWidget(b)
        ob.addStretch(1)
        ol.addLayout(ob)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.outline = QListWidget()
        self.outline.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.outline.itemClicked.connect(lambda it: self.output.scrollToAnchor(f"out{it.data(Qt.ItemDataRole.UserRole)}"))
        self.output = OutputBrowser()
        self.output.anchorClicked.connect(self._output_link)
        split.addWidget(self.outline)
        split.addWidget(self.output)
        split.setSizes([220, 900])
        ol.addWidget(split, 1)
        self.tabs.addTab(out_w, tr("📊 Résultats"))

        self.status_label = QLabel()
        lay.addWidget(self.status_label)

        self.refresh_datasets()
        self.refresh_outputs()

    # ---------------------------------------------------------------- menus
    def _act(self, menu, text, slot, shortcut=None):
        a = QAction(text, self)
        a.triggered.connect(lambda _=False: slot())
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        menu.addAction(a)
        return a

    def _build_menus(self, quit_callback):
        mb = self.menubar
        # Intégré dans la fenêtre qualitative (projet Mixte) : pas de raccourcis ni de mnémoniques en double.
        m = mb.addMenu(tr("Fichier de données") if self.embedded else tr("&Fichier"))
        self._act(m, tr("Nouveau jeu de données"), self.new_dataset)
        self._act(m, tr("Importer des données (CSV, Excel, SPSS .sav)…"), self.import_data,
                  None if self.embedded else "Ctrl+I")
        self._act(m, tr("Exporter le jeu de données…"), self.export_data)
        m.addSeparator()
        self._act(m, tr("Renommer le jeu de données…"), self.rename_dataset)
        self._act(m, tr("Supprimer le jeu de données"), self.delete_dataset)
        if quit_callback:
            m.addSeparator()
            self._act(m, tr("Quitter"), quit_callback)

        m = mb.addMenu(tr("É&dition"))
        self._act(m, tr("Insérer une variable"), self.insert_variable)
        self._act(m, tr("Insérer une observation"), self.insert_case)
        self._act(m, tr("Supprimer les variables sélectionnées"), self.delete_variables)
        self._act(m, tr("Supprimer les observations sélectionnées"), self.delete_cases)

        m = mb.addMenu(tr("&Données"))
        self._act(m, tr("Trier les observations…"), self.sort_cases)
        self._act(m, tr("Sélectionner des observations…"), self.select_cases)
        self._act(m, tr("Toutes les observations (désactiver le filtre)"), self.clear_filter)
        self._act(m, tr("Scinder le fichier…"), self.split_file)
        m.addSeparator()
        self._act(m, tr("Restructurer (format large → long)…"), self.restructure)

        m = mb.addMenu(tr("&Transformer"))
        self._act(m, tr("Calculer la variable…"), self.compute_variable)
        self._act(m, tr("Recoder…"), self.recode_variable)
        self._act(m, tr("Recodage automatique (chaîne → codes)…"), self.auto_recode)
        self._act(m, tr("Rangs des observations…"), self.rank_cases)
        self._act(m, tr("Créer des scores Z…"), lambda: self._dlg_descriptives(force_z=True))

        m = mb.addMenu(tr("&Analyse"))
        self._act(m, tr("🧭 Quel test choisir ?…"), lambda: self.chooser_hook() if self.chooser_hook else None)
        m.addSeparator()
        d = m.addMenu(tr("Statistiques descriptives"))
        self._act(d, tr("Fréquences…"), self._dlg_frequencies)
        self._act(d, tr("Descriptives…"), self._dlg_descriptives)
        self._act(d, tr("Explorer…"), self._dlg_explore)
        self._act(d, tr("Tableaux croisés…"), self._dlg_crosstabs)
        c = m.addMenu(tr("Comparer les moyennes"))
        self._act(c, tr("Moyennes…"), self._dlg_means)
        self._act(c, tr("Test t pour échantillon unique…"), self._dlg_t_one)
        self._act(c, tr("Test t pour échantillons indépendants…"), self._dlg_t_ind)
        self._act(c, tr("Test t pour échantillons appariés…"), self._dlg_t_paired)
        self._act(c, tr("ANOVA à 1 facteur…"), self._dlg_anova)
        gl = m.addMenu(tr("Modèle linéaire général"))
        self._act(gl, tr("Univarié (ANOVA factorielle, ANCOVA)…"), self._dlg_glm)
        self._act(gl, tr("Multivarié (MANOVA)…"), self._dlg_manova)
        self._act(gl, tr("Mesures répétées…"), self._dlg_rm)
        mx = m.addMenu(tr("Modèles mixtes"))
        self._act(mx, tr("Linéaire…"), self._dlg_mixed)
        k = m.addMenu(tr("Corrélation"))
        self._act(k, tr("Bivariée…"), self._dlg_corr)
        self._act(k, tr("Partielle…"), self._dlg_partial)
        g = m.addMenu(tr("Régression"))
        self._act(g, tr("Linéaire…"), self._dlg_regression)
        self._act(g, tr("Logistique binaire…"), self._dlg_logit)
        self._act(g, tr("Logistique multinomiale…"), self._dlg_mnlogit)
        self._act(g, tr("Ordinale…"), self._dlg_ordinal)
        cl = m.addMenu(tr("Classification"))
        self._act(cl, tr("Nuées dynamiques (k-moyennes)…"), self._dlg_kmeans)
        self._act(cl, tr("Hiérarchique…"), self._dlg_hclust)
        self._act(cl, tr("Analyse discriminante…"), self._dlg_discriminant)
        rd = m.addMenu(tr("Réduction des dimensions"))
        self._act(rd, tr("Analyse factorielle (ACP, AFE)…"), self._dlg_factor)
        sc = m.addMenu(tr("Échelles"))
        self._act(sc, tr("Analyse de fiabilité…"), self._dlg_reliability)
        n = m.addMenu(tr("Tests non paramétriques"))
        self._act(n, tr("Khi-carré (ajustement)…"), self._dlg_np_chi)
        self._act(n, tr("Binomial…"), self._dlg_np_binom)
        self._act(n, tr("Kolmogorov-Smirnov à un échantillon…"), self._dlg_np_ks)
        n.addSeparator()
        self._act(n, tr("2 échantillons indépendants (Mann-Whitney)…"), self._dlg_np_mw)
        self._act(n, tr("K échantillons indépendants (Kruskal-Wallis)…"), self._dlg_np_kw)
        n.addSeparator()
        self._act(n, tr("2 échantillons liés (Wilcoxon, signes, McNemar)…"), self._dlg_np_two_related)
        self._act(n, tr("K échantillons liés (Friedman, Q de Cochran)…"), self._dlg_np_k_related)
        m.addSeparator()
        rct_menu.build_menu(self, m)

        m = mb.addMenu(tr("&Graphiques"))
        self._act(m, tr("Générateur de graphiques…"), self._dlg_chart)

    # ---------------------------------------------------------------- état
    def status(self, text, error=False):
        self.status_label.setStyleSheet(f"color:{theme.color('error') if error else theme.color('muted')}")
        self.status_label.setText(text)

    def mark_dirty(self):
        if self.ds is not None:
            self.filter_cache = self.ds.filter_mask()
        self._dirty = True
        self._save_timer.start()
        self._update_info()

    def flush(self):
        if self.ds is not None and self._dirty and self.ds.id is not None:
            self.db.update_quant_dataset(self.ds.id, *self.ds.to_json())
            self._dirty = False

    def structure_changed(self):
        self.filter_cache = self.ds.filter_mask() if self.ds is not None else pd.Series(dtype=bool)
        self.data_model.reset()
        self.var_model.reset()
        self.mark_dirty()

    def _update_info(self):
        if self.ds is None:
            self.info.setText("")
            return
        parts = [f"{self.ds.n_rows} observations × {len(self.ds.variables)} variables"]
        if self.ds.settings.get("filter"):
            parts.append(trf("Filtre actif : {0} ({1} retenues)", self.ds.settings['filter'], int(self.filter_cache.sum())))
        if self.ds.settings.get("split"):
            parts.append(tr("Fichier scindé par ") + ", ".join(self.ds.settings["split"]))
        self.info.setText("   |   ".join(parts))

    def _toggle_labels(self, on):
        self.data_model.show_labels = on
        self.data_model.reset()

    # ---------------------------------------------------------------- jeux de données
    def refresh_datasets(self, select_id=None):
        rows = self.db.get_quant_datasets()
        if not rows:
            ds = qd.Dataset(pd.DataFrame(index=range(0)), name=tr("Jeu de données 1"))
            ds.id = self.db.add_quant_dataset(ds.name, *ds.to_json())
            rows = self.db.get_quant_datasets()
        self.ds_combo.blockSignals(True)
        self.ds_combo.clear()
        for r in rows:
            self.ds_combo.addItem(r["name"], r["id"])
        self.ds_combo.blockSignals(False)
        target = select_id if select_id is not None else rows[0]["id"]
        idx = self.ds_combo.findData(target)
        self.ds_combo.setCurrentIndex(max(idx, 0))
        self._on_dataset_changed(self.ds_combo.currentIndex())

    def _on_dataset_changed(self, idx):
        if idx < 0:
            return
        self.flush()
        ds_id = self.ds_combo.itemData(idx)
        row = self.db.get_quant_dataset(ds_id)
        if row is None:
            return
        self.ds = qd.Dataset.from_json(row["data_json"], row["variables_json"], row["settings_json"], row["name"], row["id"])
        self._dirty = False
        self.filter_cache = self.ds.filter_mask()
        self.data_model.reset()
        self.var_model.reset()
        self._update_info()
        if not self.ds.variables:
            self.status(tr("Jeu de données vide : définissez des variables dans « Affichage des variables » (saisissez un nom sur la ligne *) ou importez un fichier."))

    def new_dataset(self):
        name, ok = QInputDialog.getText(self, tr("Nouveau jeu de données"), tr("Nom :"),
                                        text=trf("Jeu de données {0}", self.ds_combo.count() + 1))
        if not ok or not name.strip():
            return
        self.flush()
        ds = qd.Dataset(pd.DataFrame(index=range(0)), name=name.strip())
        new_id = self.db.add_quant_dataset(ds.name, *ds.to_json())
        self.refresh_datasets(new_id)

    def rename_dataset(self):
        name, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nouveau nom :"), text=self.ds.name)
        if ok and name.strip():
            self.db.rename_quant_dataset(self.ds.id, name.strip())
            self.refresh_datasets(self.ds.id)

    def delete_dataset(self):
        if QMessageBox.question(self, tr("Supprimer"), trf("Supprimer définitivement le jeu de données « {0} » ?", self.ds.name)) \
                != QMessageBox.StandardButton.Yes:
            return
        self._dirty = False
        self.db.delete_quant_dataset(self.ds.id)
        self.ds = None
        self.refresh_datasets()

    def import_data(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Importer des données"), "",
                                              tr("Données (*.csv *.txt *.tsv *.xlsx *.xls *.sav *.zsav *.por);;Tous (*)"))
        if not path:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ds = qd.import_file(path)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, tr("Import"), trf("Impossible d'importer ce fichier :\n{0}", e))
            return
        QApplication.restoreOverrideCursor()
        self.flush()
        replace = self.ds is not None and self.ds.n_rows == 0 and not self.ds.variables
        if replace:
            ds.id, ds.name = self.ds.id, self.ds.name
            self.db.update_quant_dataset(ds.id, *ds.to_json())
            self.db.rename_quant_dataset(ds.id, ds.name)
            new_id = ds.id
        else:
            new_id = self.db.add_quant_dataset(ds.name, *ds.to_json())
        self.refresh_datasets(new_id)
        self.status(trf("Importé : {0} ({1} observations, {2} variables).", os.path.basename(path), ds.n_rows, len(ds.variables)))

    def export_data(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter le jeu de données"), trf("{0}.sav", self.ds.name),
                                              tr("SPSS (*.sav);;Excel (*.xlsx);;CSV point-virgule (*.csv);;Texte tabulé (*.txt)"))
        if not path:
            return
        try:
            qd.export_file(self.ds, path)
            self.status(trf("Exporté : {0}", path))
        except Exception as e:
            QMessageBox.critical(self, tr("Export"), trf("Échec de l'export :\n{0}", e))

    # ---------------------------------------------------------------- édition
    def insert_variable(self):
        col = self.data_view.currentIndex().column() if self.tabs.currentIndex() == 0 else \
            self.var_view.currentIndex().row()
        pos = col if col is not None and 0 <= col < len(self.ds.variables) else None
        self.ds.add_variable(position=pos)
        self.structure_changed()

    def insert_case(self):
        row = self.data_view.currentIndex().row()
        pos = row if 0 <= row < self.ds.n_rows else self.ds.n_rows
        self.ds.insert_rows(pos)
        self.structure_changed()

    def delete_variables(self):
        if self.tabs.currentIndex() == 1:
            rows = {i.row() for i in self.var_view.selectionModel().selectedIndexes()}
        else:
            rows = {i.column() for i in self.data_view.selectionModel().selectedIndexes()}
        names = [self.ds.variables[r]["name"] for r in sorted(rows) if r < len(self.ds.variables)]
        if not names:
            self.status(tr("Sélectionnez au moins une variable (colonne)."), error=True)
            return
        if QMessageBox.question(self, tr("Supprimer"), trf("Supprimer {0} variable(s) : {1} ?", len(names), ', '.join(names))) \
                != QMessageBox.StandardButton.Yes:
            return
        self.ds.delete_variables(names)
        self.structure_changed()

    def delete_cases(self):
        rows = sorted({i.row() for i in self.data_view.selectionModel().selectedIndexes() if i.row() < self.ds.n_rows})
        if not rows:
            self.status(tr("Sélectionnez au moins une observation (ligne)."), error=True)
            return
        if QMessageBox.question(self, tr("Supprimer"), trf("Supprimer {0} observation(s) ?", len(rows))) \
                != QMessageBox.StandardButton.Yes:
            return
        self.ds.delete_rows(rows)
        self.structure_changed()

    # ---------------------------------------------------------------- données
    def _dialog(self, title, slots, options=(), help_text=""):
        if self.ds is None or not self.ds.variables:
            QMessageBox.information(self, title, tr("Le jeu de données ne contient aucune variable."))
            return None
        dlg = AnalysisDialog(self, title, self.ds, slots, options, self.memory.get(title), help_text, self.tutor_hook,
                             self.help_provider)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        vals = dlg.values()
        self.memory[title] = vals
        return vals

    def sort_cases(self):
        v = self._dialog(tr("Trier les observations"), [{"key": "keys", "label": tr("Trier par"), "multi": True}],
                         [("combo", "order", tr("Ordre"), [tr("Croissant"), tr("Décroissant")], tr("Croissant"))])
        if v and v["keys"]:
            self.ds.sort(v["keys"], v["order"] == tr("Croissant"))
            self.structure_changed()

    def select_cases(self):
        if self.ds is None or not self.ds.variables:
            return
        expr, ok = QInputDialog.getMultiLineText(
            self, tr("Sélectionner des observations"),
            tr("Condition (les observations qui ne la remplissent pas sont filtrées, pas supprimées).\nEx. : age >= 18 & sexe == 2\n") + qd.SPSS_FUNCS_HELP, self.memory.get("select_expr", ""))
        if not ok or not expr.strip():
            return
        try:
            res = qd.evaluate_expression(self.ds, expr)
        except ValueError as e:
            QMessageBox.warning(self, tr("Sélection"), str(e))
            return
        self.memory["select_expr"] = expr
        flt = pd.to_numeric(res, errors="coerce").fillna(0).ne(0).astype(float)
        meta = qd.default_var("filter_$")
        meta.update({"label": f"{expr.strip()} (FILTRE)", "decimals": 0, "measure": "nominal",
                     "values": {"0": tr("Non sélectionné"), "1": tr("Sélectionné")}})
        self.ds.set_column("filter_$", flt, meta)
        self.ds.settings["filter"] = "filter_$"
        self.structure_changed()
        self.status(trf("Filtre appliqué : {0} observation(s) retenue(s) sur {1}.", int(flt.sum()), self.ds.n_rows))

    def clear_filter(self):
        self.ds.settings["filter"] = None
        self.structure_changed()
        self.status(tr("Toutes les observations sont utilisées."))

    def split_file(self):
        v = self._dialog(tr("Scinder le fichier"), [{"key": "groups", "label": tr("Groupes basés sur"), "multi": True}],
                         help_text=tr("Les analyses seront produites séparément pour chaque groupe. Laissez la liste vide pour désactiver la scission."))
        if v is not None:
            self.ds.settings["split"] = v["groups"]
            self.mark_dirty()
            self.status(tr("Fichier scindé.") if v["groups"] else tr("Scission désactivée."))

    # ---------------------------------------------------------------- transformations
    def compute_variable(self):
        if self.ds is None or not self.ds.variables:
            return
        dlg = ComputeDialog(self, self.ds)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name = dlg.target.text().strip()
        if not qd.NAME_RE.match(name):
            QMessageBox.warning(self, tr("Calculer"), tr("Nom de variable cible invalide."))
            return
        try:
            res = qd.evaluate_expression(self.ds, dlg.expr.toPlainText())
        except ValueError as e:
            QMessageBox.warning(self, tr("Calculer"), str(e))
            return
        if name in self.ds.names() and QMessageBox.question(
                self, tr("Calculer"), trf("Remplacer la variable existante « {0} » ?", name)) != QMessageBox.StandardButton.Yes:
            return
        numeric = pd.api.types.is_numeric_dtype(res)
        meta = qd.default_var(name, "numeric" if numeric else "string")
        if name in self.ds.names():
            meta = dict(self.ds.var(name))
            meta["type"] = "numeric" if numeric else "string"
        if dlg.label.text().strip():
            meta["label"] = dlg.label.text().strip()
        self.ds.set_column(name, res if numeric else res.astype(str), meta)
        self.structure_changed()
        self.status(trf("Variable « {0} » calculée.", name))

    def recode_variable(self):
        if self.ds is None or not self.ds.variables:
            return
        dlg = RecodeDialog(self, self.ds)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        src = dlg.source.currentText()
        target = dlg.target.text().strip() or src
        if not qd.NAME_RE.match(target):
            QMessageBox.warning(self, tr("Recoder"), tr("Nom de variable cible invalide."))
            return
        numeric = dlg.out_type.currentText() == tr("Numérique")
        try:
            res = qd.recode(self.ds, src, qd.parse_recode_rules(dlg.rules.toPlainText()), numeric)
        except ValueError as e:
            QMessageBox.warning(self, tr("Recoder"), str(e))
            return
        meta = dict(self.ds.var(target)) if target in self.ds.names() else qd.default_var(target, "numeric" if numeric else "string")
        meta["type"] = "numeric" if numeric else "string"
        if target != src:
            meta["values"] = {}
            meta["missing"] = {"discrete": [], "range": None}
        if dlg.label.text().strip():
            meta["label"] = dlg.label.text().strip()
        if numeric:
            meta["decimals"] = 0 if res.dropna().eq(res.dropna().round()).all() else 2
        self.ds.set_column(target, res, meta)
        self.structure_changed()
        self.status(trf("Recodage de « {0} » vers « {1} » effectué.", src, target))

    def auto_recode(self):
        v = self._dialog(tr("Recodage automatique"), [{"key": "vars", "label": tr("Variables à recoder"), "multi": True}])
        if not v or not v["vars"]:
            return
        for src in v["vars"]:
            codes, labels = qd.automatic_recode(self.ds, src)
            name = self.ds.unique_name("R" + src)
            meta = qd.default_var(name)
            meta.update({"label": trf("Recodage automatique de {0}", self.ds.label(src)), "values": labels, "decimals": 0,
                         "measure": "nominal"})
            self.ds.set_column(name, codes, meta)
        self.structure_changed()
        self.status(tr("Recodage automatique terminé."))

    def rank_cases(self):
        v = self._dialog(tr("Rangs des observations"), [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True}],
                         [("combo", "ties", tr("Ex aequo"), [tr("Moyenne"), tr("Minimum"), tr("Maximum"), tr("Séquentiel")], tr("Moyenne")),
                          ("combo", "order", tr("Rang 1 attribué à"), [tr("La plus petite valeur"), tr("La plus grande valeur")],
                           tr("La plus petite valeur"))])
        if not v or not v["vars"]:
            return
        method = {tr("Moyenne"): "average", tr("Minimum"): "min", tr("Maximum"): "max", tr("Séquentiel"): "dense"}[v["ties"]]
        for src in v["vars"]:
            ranks = qd.rank_cases(self.ds, src, method, v["order"] == tr("La plus petite valeur"))
            name = self.ds.unique_name("R" + src)
            meta = qd.default_var(name)
            meta.update({"label": trf("Rang de {0}", self.ds.label(src)), "decimals": 1, "measure": "ordinal"})
            self.ds.set_column(name, ranks, meta)
        self.structure_changed()

    # ---------------------------------------------------------------- exécution des analyses
    def run(self, func, **kwargs):
        if self.ds is None:
            return
        self.flush()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            frame = self.ds.clean_frame()
            split = [s for s in self.ds.settings.get("split", []) if s in frame.columns]
            if split:
                result = None
                keys = frame[split].astype(object).where(frame[split].notna(), None)
                groups = frame.groupby([keys[s].map(lambda x: qd.vkey(x) if x is not None else "") for s in split],
                                       sort=True)
                new_cols = {}
                for key, sub in groups:
                    key = key if isinstance(key, tuple) else (key,)
                    if any(k == "" for k in key):
                        continue
                    label = ", ".join(f"{self.ds.label(s)} = {self.ds.value_label(s, sub[s].iloc[0])}" for s in split)
                    part = func(self.ds, sub, **kwargs)
                    if result is None:
                        result = qs.Result(part.title)
                    result.heading(label, 2)
                    result.items.extend(part.items)
                    for name, series, meta in part.new_columns:
                        prev = new_cols.get(name)
                        new_cols[name] = (series if prev is None else prev[0].combine_first(series), meta)
                if result is None:
                    raise qs.AnalysisError(tr("Aucun groupe valide pour la scission du fichier."))
                result.new_columns = [(n, s, m) for n, (s, m) in new_cols.items()]
            else:
                result = func(self.ds, frame, **kwargs)
        except qs.AnalysisError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, tr("Analyse"), str(e))
            return
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, tr("Analyse"), trf("L'analyse a échoué : {0}\n\n{1}", e, traceback.format_exc(limit=3)))
            return
        QApplication.restoreOverrideCursor()
        if result.new_columns:
            for name, series, meta in result.new_columns:
                self.ds.set_column(name, series, meta)
            self.structure_changed()
        ctx = [trf("Jeu de données : {0}", self.ds.name)]
        if self.ds.settings.get("filter"):
            ctx.append(trf("filtre : {0}", self.ds.var(self.ds.settings['filter'])['label'] or self.ds.settings['filter']))
        if self.ds.settings.get("split"):
            ctx.append(tr("scindé par ") + ", ".join(self.ds.settings["split"]))
        self.add_result(result, " ; ".join(ctx))

    def add_result(self, result, context=""):
        """Enregistre un résultat (y compris venant de l'onglet EEG) et l'affiche dans « Résultats »."""
        content = result.to_dict()
        content["context"] = context
        created = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        out_id = self.db.add_quant_output(created, result.title, json.dumps(content))
        self.refresh_outputs(scroll_to=out_id)
        self.tabs.setCurrentIndex(2)
        return out_id

    def add_frame_dataset(self, name, frame, labels=None):
        """Crée un nouveau jeu de données à partir d'un DataFrame (mesures EEG, oculométrie…) et l'affiche."""
        self.flush()
        ds = qd.Dataset(frame.reset_index(drop=True), name=name)
        for v in ds.variables:
            col = ds.df[v["name"]]
            if labels and v["name"] in labels:
                v["label"] = labels[v["name"]]
            if v["type"] != "numeric":
                v["measure"] = "nominal"
            elif v["name"] in ("essai", "id"):
                v.update({"measure": "nominal", "decimals": 0})
            else:
                v["decimals"] = 3 if col.abs().max() < 100 else 2
        new_id = self.db.add_quant_dataset(ds.name, *ds.to_json())
        self.refresh_datasets(new_id)
        self.tabs.setCurrentIndex(0)
        return new_id

    # ---------------------------------------------------------------- boîtes d'analyse
    def _dlg_frequencies(self):
        v = self._dialog(tr("Fréquences"), [{"key": "vars", "label": tr("Variables"), "multi": True}],
                         [("check", "tables", tr("Afficher les tableaux de fréquences"), True),
                          ("checks", "stats", tr("Statistiques"), [(k, lab, k in ("mean", "median", "std", "min", "max"))
                                                              for k, lab in qs.FREQ_STATS]),
                          ("line", "pct", tr("Centiles (séparés par ;)"), ""),
                          ("combo", "chart", tr("Graphique"), [tr("Aucun"), tr("Barres"), tr("Secteurs"), tr("Histogramme")], tr("Aucun"))])
        if v:
            self.run(qs.frequencies, variables=v["vars"], stats_keys=v["stats"], percentiles=v["pct"],
                     chart=v["chart"], show_tables=v["tables"])

    def _dlg_descriptives(self, force_z=False):
        v = self._dialog(tr("Descriptives"), [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True}],
                         [("check", "z", tr("Enregistrer les valeurs standardisées (scores Z) dans des variables"),
                           force_z)])
        if v:
            self.run(qs.descriptives, variables=v["vars"], save_z=v["z"] or force_z)

    def _dlg_explore(self):
        v = self._dialog(tr("Explorer"), [{"key": "deps", "label": tr("Variables dépendantes"), "multi": True, "numeric": True},
                                      {"key": "factor", "label": tr("Facteur")}],
                         [("checks", "plots", tr("Graphiques"), [("box", tr("Boîte à moustaches"), True),
                                                             ("hist", tr("Histogramme"), True), ("qq", "Q-Q normal", True)]),
                          ("check", "norm", tr("Tests de normalité (Kolmogorov-Smirnov / Lilliefors, Shapiro-Wilk)"), True)])
        if v:
            self.run(qs.explore, dependents=v["deps"], factor=v["factor"], plots=v["plots"], normality=v["norm"])

    def _dlg_crosstabs(self):
        v = self._dialog(tr("Tableaux croisés"), [{"key": "row", "label": tr("Ligne")}, {"key": "col", "label": tr("Colonne")}],
                         [("checks", "cells", tr("Cellules"), [("observed", tr("Effectifs observés"), True),
                                                           ("expected", tr("Effectifs théoriques"), False),
                                                           ("row", tr("% en ligne"), True), ("col", tr("% en colonne"), False),
                                                           ("total", tr("% du total"), False),
                                                           ("adjres", tr("Résidus ajustés"), False)]),
                          ("check", "chi2", tr("Khi-carré (et Fisher pour 2 × 2)"), True),
                          ("check", "measures", tr("Phi, V de Cramer, coefficient de contingence"), True),
                          ("check", "ordinal", tr("Mesures ordinales (gamma, tau-b, Spearman)"), False),
                          ("check", "chart", tr("Diagramme en barres groupées"), False)])
        if v:
            self.run(qs.crosstabs, row_var=v["row"], col_var=v["col"], cells=v["cells"], chi2=v["chi2"],
                     measures=v["measures"], ordinal=v["ordinal"], chart=v["chart"])

    def _dlg_means(self):
        v = self._dialog(tr("Moyennes"), [{"key": "deps", "label": tr("Variables dépendantes"), "multi": True, "numeric": True},
                                      {"key": "factor", "label": tr("Variable indépendante (groupes)")}],
                         [("check", "anova", tr("Tableau ANOVA et êta"), True)])
        if v:
            self.run(qs.means, dependents=v["deps"], factor=v["factor"], anova=v["anova"])

    def _dlg_t_one(self):
        v = self._dialog(tr("Test t pour échantillon unique"),
                         [{"key": "vars", "label": tr("Variables à tester"), "multi": True, "numeric": True}],
                         [("double", "test", tr("Valeur de test"), 0.0, -1e12, 1e12, 4),
                          ("double", "conf", tr("Intervalle de confiance (%)"), 95, 50, 99.99, 2)])
        if v:
            self.run(qs.ttest_one, variables=v["vars"], test_value=v["test"], conf=v["conf"])

    def _dlg_t_ind(self):
        v = self._dialog(tr("Test t pour échantillons indépendants"),
                         [{"key": "deps", "label": tr("Variables à tester"), "multi": True, "numeric": True},
                          {"key": "group", "label": tr("Critère de regroupement")}],
                         [("line", "g1", tr("Groupe 1 (valeur ou étiquette)"), "1"),
                          ("line", "g2", tr("Groupe 2 (valeur ou étiquette)"), "2"),
                          ("double", "conf", tr("Intervalle de confiance (%)"), 95, 50, 99.99, 2)])
        if v:
            self.run(qs.ttest_independent, dependents=v["deps"], group=v["group"], g1=v["g1"], g2=v["g2"], conf=v["conf"])

    def _dlg_t_paired(self):
        v = self._dialog(tr("Test t pour échantillons appariés"),
                         [{"key": "a", "label": tr("Variable 1 (paires dans l'ordre)"), "multi": True, "numeric": True},
                          {"key": "b", "label": tr("Variable 2 (paires dans l'ordre)"), "multi": True, "numeric": True}],
                         [("double", "conf", tr("Intervalle de confiance (%)"), 95, 50, 99.99, 2)])
        if v:
            self.run(qs.ttest_paired, first=v["a"], second=v["b"], conf=v["conf"])

    def _dlg_anova(self):
        v = self._dialog(tr("ANOVA à 1 facteur"),
                         [{"key": "deps", "label": tr("Variables dépendantes"), "multi": True, "numeric": True},
                          {"key": "factor", "label": tr("Facteur")}],
                         [("check", "desc", tr("Descriptives"), True),
                          ("check", "homo", tr("Test d'homogénéité des variances (Levene)"), True),
                          ("check", "welch", tr("Welch"), False), ("check", "bf", tr("Brown-Forsythe"), False),
                          ("checks", "post", tr("Tests post hoc"), [(p, p, False) for p in qs.POSTHOCS]),
                          ("check", "plot", tr("Diagramme des moyennes"), False)])
        if v:
            self.run(qs.oneway_anova, dependents=v["deps"], factor=v["factor"], descriptives_=v["desc"],
                     homogeneity=v["homo"], welch=v["welch"], bf=v["bf"], posthocs=v["post"], means_plot=v["plot"])

    def _dlg_corr(self):
        v = self._dialog(tr("Corrélations bivariées"), [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True}],
                         [("checks", "methods", tr("Coefficients de corrélation"),
                           [("pearson", tr("Pearson"), True), ("kendall", tr("Tau-b de Kendall"), False),
                            ("spearman", tr("Spearman"), False)]),
                          ("combo", "tails", tr("Test de signification"), [tr("Bilatéral"), tr("Unilatéral")], tr("Bilatéral")),
                          ("check", "flag", tr("Repérer les corrélations significatives"), True)])
        if v:
            self.run(qs.correlations, variables=v["vars"], methods=v["methods"] or ["pearson"],
                     two_tailed=v["tails"] == tr("Bilatéral"), flag=v["flag"])

    def _dlg_regression(self):
        v = self._dialog(tr("Régression linéaire"),
                         [{"key": "dep", "label": tr("Variable dépendante"), "numeric": True},
                          {"key": "ind", "label": tr("Variables indépendantes"), "multi": True, "numeric": True}],
                         [("combo", "method", tr("Méthode"), [tr("Entrée"), tr("Pas à pas"), tr("Ascendante"), tr("Descendante")], tr("Entrée")),
                          ("double", "pin", tr("Probabilité pour introduire"), 0.05, 0.0001, 0.99, 4),
                          ("double", "pout", tr("Probabilité pour éliminer"), 0.10, 0.0001, 0.99, 4),
                          ("check", "ci", tr("Intervalles de confiance à 95 % pour B"), True),
                          ("check", "col", tr("Diagnostics de colinéarité (tolérance, VIF)"), True),
                          ("check", "dw", tr("Durbin-Watson"), True),
                          ("check", "desc", tr("Statistiques descriptives et corrélations"), False),
                          ("checks", "plots", tr("Graphiques"), [("hist", tr("Histogramme des résidus"), False),
                                                             ("pp", "P-P normal", False),
                                                             ("scatter", "ZRESID × ZPRED", False)]),
                          ("checks", "save", tr("Enregistrer"), [("pred", tr("Prévisions"), False), ("resid", tr("Résidus"), False),
                                                             ("zresid", tr("Résidus standardisés"), False),
                                                             ("cook", tr("Distance de Cook"), False)])])
        if v:
            if v["pout"] <= v["pin"] and v["method"] != tr("Entrée"):
                QMessageBox.warning(self, tr("Régression"), tr("La probabilité pour éliminer doit être supérieure à celle pour introduire."))
                return
            self.run(qs.linear_regression, dependent=v["dep"], independents=v["ind"], method=v["method"], pin=v["pin"],
                     pout=v["pout"], ci=v["ci"], collinearity=v["col"], durbin=v["dw"], desc=v["desc"],
                     plots=v["plots"], save=v["save"])

    def _dlg_np_chi(self):
        v = self._dialog(tr("Khi-carré (ajustement)"), [{"key": "vars", "label": tr("Variables"), "multi": True}],
                         [("line", "exp", tr("Valeurs attendues (vide = toutes égales ; sinon ex. 50;30;20)"), "")])
        if v:
            self.run(qs.np_chisquare, variables=v["vars"], expected=v["exp"])

    def _dlg_np_binom(self):
        v = self._dialog(tr("Test binomial"), [{"key": "vars", "label": tr("Variables"), "multi": True}],
                         [("double", "p", tr("Proportion de test"), 0.5, 0.0001, 0.9999, 4),
                          ("line", "cut", tr("Point de coupure (vide si variable dichotomique)"), "")])
        if v:
            self.run(qs.np_binomial, variables=v["vars"], test_prop=v["p"], cut=v["cut"])

    def _dlg_np_ks(self):
        v = self._dialog(tr("Kolmogorov-Smirnov à un échantillon"),
                         [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True}])
        if v:
            self.run(qs.np_ks_one, variables=v["vars"])

    def _dlg_np_mw(self):
        v = self._dialog(tr("Mann-Whitney (2 échantillons indépendants)"),
                         [{"key": "deps", "label": tr("Variables à tester"), "multi": True, "numeric": True},
                          {"key": "group", "label": tr("Critère de regroupement")}],
                         [("line", "g1", tr("Groupe 1"), "1"), ("line", "g2", tr("Groupe 2"), "2")])
        if v:
            if not v["group"]:
                QMessageBox.warning(self, tr("Mann-Whitney"), tr("Sélectionnez un critère de regroupement."))
                return
            self.run(qs.mann_whitney, dependents=v["deps"], group=v["group"], g1=v["g1"], g2=v["g2"])

    def _dlg_np_kw(self):
        v = self._dialog(tr("Kruskal-Wallis (K échantillons indépendants)"),
                         [{"key": "deps", "label": tr("Variables à tester"), "multi": True, "numeric": True},
                          {"key": "group", "label": tr("Critère de regroupement")}],
                         [("check", "dunn", tr("Comparaisons par paires (Dunn, Bonferroni)"), True)])
        if v:
            self.run(qs.kruskal_wallis, dependents=v["deps"], group=v["group"], dunn=v["dunn"])

    def _dlg_np_two_related(self):
        v = self._dialog(tr("2 échantillons liés"),
                         [{"key": "a", "label": tr("Variable 1 (paires dans l'ordre)"), "multi": True},
                          {"key": "b", "label": tr("Variable 2 (paires dans l'ordre)"), "multi": True}],
                         [("checks", "tests", tr("Tests"), [("wilcoxon", tr("Wilcoxon"), True), ("sign", tr("Signes"), False),
                                                        ("mcnemar", "McNemar", False)])])
        if v:
            for t in v["tests"]:
                fn = {"wilcoxon": qs.wilcoxon_signed, "sign": qs.sign_test, "mcnemar": qs.mcnemar_test}[t]
                self.run(fn, first=v["a"], second=v["b"])

    def _dlg_np_k_related(self):
        v = self._dialog(tr("K échantillons liés"), [{"key": "vars", "label": tr("Variables (mesures répétées)"), "multi": True}],
                         [("checks", "tests", tr("Tests"), [("friedman", tr("Friedman (avec W de Kendall)"), True),
                                                        ("cochran", tr("Q de Cochran (dichotomiques)"), False)])])
        if v:
            for t in v["tests"]:
                self.run(qs.friedman if t == "friedman" else qs.cochran_q, variables=v["vars"])

    # ---------------------------------------------------------------- phase 2 : statistiques avancées
    def restructure(self):
        v = self._dialog(tr("Restructurer les données"),
                         [{"key": "rep", "label": tr("Variables mesurées à plusieurs reprises (dans l'ordre)"), "multi": True},
                          {"key": "id", "label": tr("Identifiant des sujets (facultatif)")},
                          {"key": "keep", "label": tr("Variables fixes à recopier (groupe, sexe…)"), "multi": True}],
                         [("line", "value", tr("Nom de la variable des valeurs"), tr("score")),
                          ("line", "index", tr("Nom de la variable d'index (numéro de la mesure)"), tr("temps")),
                          ("label", tr("Crée un nouveau jeu de données au format long : une ligne par sujet et par mesure (nécessaire pour les modèles mixtes). Le jeu de données actuel n'est pas modifié."))],
                         tr("Format large → long"))
        if not v:
            return
        try:
            new = qd.wide_to_long(self.ds, v["rep"], v["value"].strip(), v["index"].strip(), v["id"] or None, v["keep"])
        except (ValueError, KeyError) as e:
            QMessageBox.warning(self, tr("Restructurer"), str(e))
            return
        self.flush()
        new_id = self.db.add_quant_dataset(new.name, *new.to_json())
        self.refresh_datasets(new_id)
        self.status(trf("Nouveau jeu de données « {0} » : {1} lignes.", new.name, new.n_rows))

    def _dlg_glm(self):
        v = self._dialog(tr("Modèle linéaire général univarié"),
                         [{"key": "dep", "label": tr("Variable dépendante"), "numeric": True},
                          {"key": "factors", "label": tr("Facteurs fixes (3 au maximum)"), "multi": True},
                          {"key": "covs", "label": tr("Covariables (ANCOVA)"), "multi": True, "numeric": True}],
                         [("check", "desc", tr("Statistiques descriptives"), True),
                          ("check", "homo", tr("Test d'homogénéité (Levene)"), True),
                          ("check", "emm", tr("Moyennes marginales estimées"), True),
                          ("checks", "post", tr("Tests post hoc (facteurs à 3 niveaux ou plus, sans covariable)"),
                           [(p, p, False) for p in qs.POSTHOCS]),
                          ("check", "plot", tr("Tracé de profil"), True),
                          ("checks", "save", tr("Enregistrer"), [("pred", tr("Valeurs prévues"), False),
                                                             ("resid", tr("Résidus"), False)])])
        if v:
            self.run(qa.glm_univariate, dependent=v["dep"], factors=v["factors"], covariates=v["covs"],
                     descriptives_=v["desc"], homogeneity=v["homo"], emmeans=v["emm"], posthocs=v["post"],
                     profile=v["plot"], save=v["save"])

    def _dlg_manova(self):
        v = self._dialog("MANOVA",
                         [{"key": "deps", "label": tr("Variables dépendantes (2 ou plus)"), "multi": True, "numeric": True},
                          {"key": "factors", "label": tr("Facteurs fixes (2 au maximum)"), "multi": True}],
                         [("check", "desc", tr("Statistiques descriptives"), True),
                          ("check", "homo", tr("Tests d'homogénéité (M de Box, Levene)"), True)])
        if v:
            self.run(qa.manova, dependents=v["deps"], factors=v["factors"], descriptives_=v["desc"],
                     homogeneity=v["homo"])

    def _dlg_rm(self):
        v = self._dialog(tr("ANOVA à mesures répétées"),
                         [{"key": "levels", "label": tr("Niveaux du facteur intra-sujets (une variable par mesure, dans l'ordre)"), "multi": True, "numeric": True},
                          {"key": "between", "label": tr("Facteur inter-sujets (facultatif, plan mixte)")}],
                         [("line", "name", tr("Nom du facteur intra-sujets"), tr("temps")),
                          ("check", "desc", tr("Statistiques descriptives"), True),
                          ("check", "pairs", tr("Comparaisons par paires (Bonferroni)"), True),
                          ("check", "simple", tr("Effets simples dans chaque groupe (plan mixte)"), False),
                          ("check", "plot", tr("Tracé de profil"), True)])
        if v:
            self.run(qa.repeated_anova, levels_vars=v["levels"], factor_name=v["name"], between=v["between"],
                     descriptives_=v["desc"], pairwise=v["pairs"], simple_effects=v["simple"], profile=v["plot"])

    def _dlg_mixed(self):
        v = self._dialog(tr("Modèle linéaire mixte"),
                         [{"key": "dep", "label": tr("Variable dépendante"), "numeric": True},
                          {"key": "subject", "label": tr("Sujets / groupes (effet aléatoire)")},
                          {"key": "factors", "label": tr("Facteurs (effets fixes)"), "multi": True},
                          {"key": "covs", "label": tr("Covariables (effets fixes)"), "multi": True, "numeric": True},
                          {"key": "slope", "label": tr("Pente aléatoire (une des covariables, facultatif)"), "numeric": True}],
                         [("combo", "method", tr("Estimation"), ["REML", "ML"], "REML"),
                          ("check", "inter", tr("Inclure les interactions entre facteurs"), True),
                          ("label", tr("Les données doivent être au format long (une ligne par mesure) : utilisez Données › Restructurer si besoin."))])
        if v:
            self.run(qa.mixed_model, dependent=v["dep"], subject=v["subject"], factors=v["factors"],
                     covariates=v["covs"], random_slope=v["slope"], method=v["method"], interaction=v["inter"])

    def _dlg_partial(self):
        v = self._dialog(tr("Corrélations partielles"),
                         [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True},
                          {"key": "ctrl", "label": tr("Variables de contrôle"), "multi": True, "numeric": True}],
                         [("combo", "tails", tr("Test de signification"), [tr("Bilatéral"), tr("Unilatéral")], tr("Bilatéral")),
                          ("check", "zero", tr("Corrélations d'ordre zéro (pour comparer)"), True)])
        if v:
            self.run(qa.partial_correlations, variables=v["vars"], controls=v["ctrl"],
                     two_tailed=v["tails"] == tr("Bilatéral"), zero_order=v["zero"])

    def _dlg_logit(self):
        v = self._dialog(tr("Régression logistique binaire"),
                         [{"key": "dep", "label": tr("Variable dépendante (2 modalités)")},
                          {"key": "covs", "label": tr("Covariables"), "multi": True},
                          {"key": "cat", "label": tr("Covariables catégorielles (parmi les covariables)"), "multi": True}],
                         [("combo", "method", tr("Méthode"), [tr("Entrée"), tr("Ascendante (RV)")], tr("Entrée")),
                          ("combo", "ref", tr("Modalité de référence des catégorielles"), [tr("Dernière"), tr("Première")],
                           tr("Dernière")),
                          ("double", "cut", tr("Valeur de césure du classement"), 0.5, 0.01, 0.99, 2),
                          ("check", "hl", tr("Test de Hosmer-Lemeshow"), True),
                          ("check", "ci", tr("IC à 95 % pour Exp(B)"), True),
                          ("checks", "save", tr("Enregistrer"), [("prob", tr("Probabilités prévues"), False),
                                                             ("group", tr("Groupe prévu"), False)])])
        if v:
            self.run(qa.logistic_binary, dependent=v["dep"], predictors=v["covs"], categorical=v["cat"],
                     method=v["method"], cut=v["cut"], hosmer=v["hl"], ci=v["ci"], ref_last=v["ref"] == tr("Dernière"),
                     save=v["save"])

    def _dlg_mnlogit(self):
        v = self._dialog(tr("Régression logistique multinomiale"),
                         [{"key": "dep", "label": tr("Variable dépendante (catégorielle)")},
                          {"key": "covs", "label": tr("Prédicteurs"), "multi": True},
                          {"key": "cat", "label": tr("Prédicteurs catégoriels (parmi les prédicteurs)"), "multi": True}],
                         [("combo", "ref", tr("Modalité de référence de la variable dépendante"), [tr("Dernière"), tr("Première")],
                           tr("Dernière")),
                          ("check", "cls", tr("Tableau de classement"), True)])
        if v:
            self.run(qa.logistic_multinomial, dependent=v["dep"], predictors=v["covs"], categorical=v["cat"],
                     reference=v["ref"], classification=v["cls"])

    def _dlg_ordinal(self):
        v = self._dialog(tr("Régression ordinale"),
                         [{"key": "dep", "label": tr("Variable dépendante (ordinale)")},
                          {"key": "covs", "label": tr("Prédicteurs"), "multi": True},
                          {"key": "cat", "label": tr("Prédicteurs catégoriels (parmi les prédicteurs)"), "multi": True}],
                         [("combo", "link", tr("Fonction de lien"), [tr("Logit"), tr("Probit")], tr("Logit")),
                          ("check", "par", tr("Test des droites parallèles"), True)])
        if v:
            self.run(qa.ordinal_regression, dependent=v["dep"], predictors=v["covs"], categorical=v["cat"],
                     link=v["link"], parallel=v["par"])

    def _dlg_reliability(self):
        v = self._dialog(tr("Analyse de fiabilité"), [{"key": "items", "label": tr("Éléments (items)"), "multi": True,
                                                   "numeric": True}],
                         [("combo", "model", tr("Modèle"), [tr("Alpha"), tr("Deux moitiés")], tr("Alpha")),
                          ("check", "item", tr("Statistiques des éléments"), True),
                          ("check", "del", tr("Échelle si l'élément est supprimé"), True),
                          ("check", "inter", tr("Corrélations inter-éléments"), False),
                          ("check", "omega", tr("Oméga de McDonald"), True)])
        if v:
            self.run(qa.reliability, items=v["items"], model=v["model"], item_stats=v["item"], if_deleted=v["del"],
                     inter_item=v["inter"], omega=v["omega"])

    def _dlg_factor(self):
        v = self._dialog(tr("Analyse factorielle"), [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True}],
                         [("combo", "ext", tr("Méthode d'extraction"), qa.EXTRACTIONS, qa.EXTRACTIONS[0]),
                          ("combo", "crit", tr("Nombre de facteurs"), [tr("Valeurs propres > 1"), tr("Nombre de facteurs fixé")],
                           tr("Valeurs propres > 1")),
                          ("double", "nf", tr("Nombre de facteurs (si fixé)"), 2, 1, 50, 0),
                          ("combo", "rot", tr("Rotation"), qa.ROTATIONS, tr("Varimax")),
                          ("check", "kmo", tr("Indice KMO et test de Bartlett"), True),
                          ("check", "scree", tr("Graphique des valeurs propres"), True),
                          ("check", "pa", tr("Analyse parallèle (Horn)"), True),
                          ("double", "sup", tr("Masquer les saturations inférieures à"), 0.30, 0, 0.99, 2),
                          ("check", "sort", tr("Trier les saturations par taille"), True),
                          ("check", "save", tr("Enregistrer les scores factoriels (régression)"), False)])
        if v:
            self.run(qa.factor_analysis, variables=v["vars"], extraction=v["ext"], rotation=v["rot"],
                     criterion=v["crit"], n_factors=int(v["nf"]), kmo=v["kmo"], scree=v["scree"], parallel=v["pa"],
                     suppress=v["sup"], sort=v["sort"], save_scores=v["save"])

    def _dlg_kmeans(self):
        v = self._dialog(tr("Classification en k-moyennes"), [{"key": "vars", "label": tr("Variables"), "multi": True,
                                                           "numeric": True}],
                         [("double", "k", tr("Nombre de classes"), 3, 2, 30, 0),
                          ("check", "std", tr("Standardiser les variables (scores Z)"), True),
                          ("check", "anova", tr("Tableau ANOVA"), True),
                          ("check", "cmp", tr("Comparer 2 à 8 classes (coude, silhouette)"), False),
                          ("checks", "save", tr("Enregistrer"), [("member", tr("Appartenance à la classe"), False),
                                                             ("dist", tr("Distance au centre"), False)])])
        if v:
            self.run(qa.kmeans_cluster, variables=v["vars"], k=int(v["k"]), standardize=v["std"], anova=v["anova"],
                     compare=v["cmp"], save=v["save"])

    def _dlg_hclust(self):
        v = self._dialog(tr("Classification hiérarchique"),
                         [{"key": "vars", "label": tr("Variables"), "multi": True, "numeric": True},
                          {"key": "lab", "label": tr("Étiqueter les observations par (facultatif)")}],
                         [("combo", "method", tr("Méthode d'agrégation"), list(qa.CLUSTER_METHODS), tr("Ward")),
                          ("combo", "metric", tr("Distance (sauf Ward et centroïde)"), list(qa.CLUSTER_METRICS),
                           tr("Euclidienne au carré")),
                          ("check", "std", tr("Standardiser les variables (scores Z)"), True),
                          ("double", "kmin", tr("Solutions de"), 2, 2, 30, 0),
                          ("double", "kmax", tr("à (classes)"), 5, 2, 30, 0),
                          ("check", "dendro", tr("Dendrogramme"), True),
                          ("check", "sched", tr("Chaîne des agrégations"), True),
                          ("double", "save", tr("Enregistrer l'appartenance pour k classes (0 = non)"), 0, 0, 30, 0)])
        if v:
            self.run(qa.hierarchical_cluster, variables=v["vars"], method=v["method"], metric=v["metric"],
                     standardize=v["std"], k_min=int(v["kmin"]), k_max=int(v["kmax"]), dendro=v["dendro"],
                     schedule=v["sched"], save_k=int(v["save"]), label_var=v["lab"])

    def _dlg_discriminant(self):
        v = self._dialog(tr("Analyse discriminante"),
                         [{"key": "group", "label": tr("Variable de regroupement")},
                          {"key": "vars", "label": tr("Variables indépendantes"), "multi": True, "numeric": True}],
                         [("combo", "priors", tr("Probabilités a priori"), [tr("Égales"), tr("Selon les effectifs des groupes")],
                           tr("Égales")),
                          ("check", "box", tr("M de Box"), True),
                          ("check", "loo", tr("Validation croisée (une observation à la fois)"), True),
                          ("check", "fisher", tr("Coefficients de classement de Fisher"), False),
                          ("checks", "save", tr("Enregistrer"), [("group", tr("Groupe prévu"), False),
                                                             ("scores", tr("Scores discriminants"), False)])])
        if v:
            self.run(qa.discriminant, group=v["group"], predictors=v["vars"], priors=v["priors"], box=v["box"],
                     loo=v["loo"], fisher=v["fisher"], save=v["save"])

    def _dlg_chart(self):
        v = self._dialog(tr("Générateur de graphiques"),
                         [{"key": "x", "label": tr("Axe X / catégories")}, {"key": "y", "label": tr("Axe Y (numérique)")},
                          {"key": "group", "label": tr("Couleur / groupes")}],
                         [("combo", "kind", tr("Type"),
                           [tr("Histogramme"), tr("Barres"), tr("Lignes"), tr("Secteurs"), tr("Barres d'erreur"), tr("Boîte à moustaches"),
                            tr("Nuage de points")], tr("Barres")),
                          ("combo", "stat", tr("Statistique (barres / lignes)"), [tr("Effectif"), tr("Moyenne")], tr("Effectif")),
                          ("check", "normal", tr("Courbe normale (histogramme)"), True),
                          ("check", "fit", tr("Droite d'ajustement (nuage de points)"), True)],
                         help_text=tr("Histogramme : variable en X. Boîte à moustaches : variable en Y, groupes facultatifs. Nuage de points : X et Y. Barres / lignes / secteurs : catégories en X, Y pour une moyenne. Barres d'erreur : catégories en X, Y numérique."))
        if v:
            self.run(qs.chart, kind=v["kind"], x=v["x"], y=v["y"], group=v["group"], normal=v["normal"],
                     fit=v["fit"], stat=v["stat"])

    # ---------------------------------------------------------------- résultats
    def _entries(self):
        out = []
        for r in self.db.get_quant_outputs():
            e = json.loads(r["content_json"])
            e["id"], e["created"] = r["id"], r["created"]
            out.append(e)
        return out

    def refresh_outputs(self, scroll_to=None):
        entries = self._entries()
        self.outline.clear()
        self.output.images.clear()
        parts = []
        for e in entries:
            it = QListWidgetItem(f"{e['title']}  ({e['created']})")
            it.setData(Qt.ItemDataRole.UserRole, e["id"])
            self.outline.addItem(it)

            def src(i, b64, eid=e["id"]):
                key = f"ogfig:{eid}_{i}"
                if key not in self.output.images:
                    import base64
                    self.output.images[key] = QImage.fromData(base64.b64decode(b64), "PNG")
                return key
            parts.append(qs.render_items_html(e, src, links=True))
        if not parts:
            parts = [trf("<p style='color:{0}'>Aucun résultat pour le moment. Lancez une analyse depuis le menu « Analyse » ou « Graphiques ».</p>", theme.color('faint'))]
        self.output.document().setDefaultStyleSheet(theme.results_css())
        self.output.setHtml("<hr>".join(parts))
        if scroll_to is not None:
            QTimer.singleShot(50, lambda: self.output.scrollToAnchor(f"out{scroll_to}"))

    def _selected_or_all(self):
        ids = [it.data(Qt.ItemDataRole.UserRole) for it in self.outline.selectedItems()]
        entries = self._entries()
        return [e for e in entries if e["id"] in ids] if ids else entries

    def last_output_text(self):
        entries = self._entries()
        if not entries:
            return ""
        ids = [it.data(Qt.ItemDataRole.UserRole) for it in self.outline.selectedItems()]
        chosen = [e for e in entries if e["id"] in ids] or entries[-1:]
        return "\n\n".join(qs.entry_to_text(e) for e in chosen)

    def _entry(self, out_id):
        return next((e for e in self._entries() if e["id"] == out_id), None)

    def _target_entry(self):
        """Résultat sélectionné dans la liste de gauche, sinon le dernier."""
        entries = self._entries()
        ids = [it.data(Qt.ItemDataRole.UserRole) for it in self.outline.selectedItems()]
        chosen = [e for e in entries if e["id"] in ids] or entries[-1:]
        return chosen[-1] if chosen else None

    def _output_link(self, url):
        text = url.toString()
        kind, _, ident = text.partition(":")
        try:
            out_id = int(ident)
        except ValueError:
            return
        entry = self._entry(out_id)
        if entry is None:
            return
        if kind == "interp":
            self.interpret_output(entry)
        elif kind == "tutor":
            self.explain_output(entry)

    def interpret_output(self, entry=None):
        entry = entry or self._target_entry()
        if entry is None:
            self.status(tr("Aucun résultat à interpréter : lancez d'abord une analyse."), error=True)
            return
        level = self.level_getter() if self.level_getter else "Intermédiaire"
        self.interpret_count += 1
        InterpretDialog(self, entry, level, self.tutor_hook).exec()

    def explain_output(self, entry=None):
        if entry:
            text = qs.entry_to_text(entry)
        else:
            text = self.last_output_text()
        if not text:
            self.status(tr("Aucun résultat à expliquer : lancez d'abord une analyse."), error=True)
            return
        if self.tutor_hook:
            title = text.splitlines()[0].replace(trf("RÉSULTAT : {0}", ""), "")
            self.tutor_hook(self, trf("Résultat « {0} »", title), text,
                            tr("Explique-moi ce résultat : ce qu'il montre, s'il est significatif, la taille de l'effet, les hypothèses à vérifier et comment le rapporter en style APA."))

    def export_output_docx(self):
        entries = self._selected_or_all()
        if not entries:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter les résultats"), tr("resultats.docx"), tr("Word (*.docx)"))
        if path:
            try:
                qs.export_docx(entries, path)
                self.status(trf("Résultats exportés : {0}", path))
            except Exception as e:
                QMessageBox.critical(self, tr("Export"), trf("Échec de l'export Word :\n{0}", e))

    def export_output_html(self):
        entries = self._selected_or_all()
        if not entries:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter les résultats"), tr("resultats.html"), tr("HTML (*.html)"))
        if path:
            qs.export_html(entries, path)
            self.status(trf("Résultats exportés : {0}", path))

    def delete_output(self):
        items = self.outline.selectedItems()
        if not items:
            self.status(tr("Sélectionnez des résultats dans la liste de gauche."), error=True)
            return
        for it in items:
            self.db.delete_quant_output(it.data(Qt.ItemDataRole.UserRole))
        self.refresh_outputs()

    def clear_outputs(self):
        if QMessageBox.question(self, tr("Résultats"), tr("Effacer tous les résultats ?")) == QMessageBox.StandardButton.Yes:
            self.db.clear_quant_outputs()
            self.refresh_outputs()

