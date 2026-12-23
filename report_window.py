"""OgmaLab – fenêtre « Rapport » : choisir et ordonner les sections, puis enregistrer en Word, PDF ou HTML."""
import datetime
import os

from PySide6.QtCore import Qt, QLocale, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

import i18n
import reports as rp
from i18n import tr, trf

ROLE = Qt.ItemDataRole.UserRole
FORMATS = (("docx", tr("Word (*.docx)")), ("pdf", tr("PDF (*.pdf)")), ("html", tr("Page web (*.html)")))
CHECKED, UNCHECKED = Qt.CheckState.Checked, Qt.CheckState.Unchecked


class ReportWindow(QDialog):
    def __init__(self, db, bib_style="APA 7e", parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle(tr("Créer un rapport"))
        self.resize(760, 700)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.title = QLineEdit(tr("Rapport d'analyse"))
        self.author = QLineEdit()
        self.author.setPlaceholderText(tr("Facultatif"))
        form.addRow(tr("Titre :"), self.title)
        form.addRow(tr("Auteur·e :"), self.author)
        lay.addLayout(form)
        hint = QLabel(tr("Cochez les sections à inclure et ouvrez-les pour choisir les extraits, les résultats et les "
                         "mémos. Les flèches changent l'ordre des sections."))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        row = QHBoxLayout()
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setWordWrap(True)
        self.tree.setUniformRowHeights(False)
        row.addWidget(self.tree, 1)
        col = QVBoxLayout()
        for text, step, tip in (("▲", -1, tr("Monter la section")), ("▼", 1, tr("Descendre la section"))):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setAutoDefault(False)
            b.setFixedWidth(40)
            b.clicked.connect(lambda _=False, s=step: self.move_section(s))
            col.addWidget(b)
        col.addStretch(1)
        row.addLayout(col)
        lay.addLayout(row, 1)
        row = QHBoxLayout()
        self.style = QComboBox()
        self.style.addItems([tr("APA 7e"), tr("IEEE")])
        self.style.setCurrentText(bib_style)
        self.format = QComboBox()
        for key, label in FORMATS:
            self.format.addItem(label, key)
        self.open_after = QCheckBox(tr("Ouvrir le rapport ensuite"))
        self.open_after.setChecked(True)
        self.b_save = QPushButton(tr("Enregistrer le rapport…"))
        self.b_save.clicked.connect(self.save)
        for w in (QLabel(tr("Références :")), self.style, QLabel(tr("Format :")), self.format, self.open_after):
            row.addWidget(w)
        row.addStretch(1)
        row.addWidget(self.b_save)
        lay.addLayout(row)
        self._fill()

    def _fill(self):
        has = rp.available(self.db)
        for key, label in rp.SECTIONS.items():
            top = QTreeWidgetItem([label])
            top.setData(0, ROLE, key)
            if key in has:
                choosable = key in (rp.EXCERPTS, rp.STATS, rp.MEMOS)
                top.setFlags(top.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                top.setCheckState(0, UNCHECKED if key in (rp.MEMOS, rp.EXCERPTS) else CHECKED)
                if choosable:
                    self._children(top, key)
            else:
                top.setText(0, trf("{0} (rien dans ce projet)", label))
                top.setFlags(Qt.ItemFlag.ItemIsSelectable)
            self.tree.addTopLevelItem(top)

    def _children(self, top, key):
        auto = Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable
        top.setFlags(top.flags() | auto)
        state = CHECKED if key == rp.STATS else UNCHECKED

        def leaf(parent, text, value):
            it = QTreeWidgetItem(parent, [text])
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(0, state)
            it.setData(0, ROLE, value)
        if key == rp.EXCERPTS:
            for theme, items in rp.excerpt_groups(self.db):
                node = QTreeWidgetItem(top, [f"{theme} ({len(items)})"])
                node.setFlags(node.flags() | auto)
                for value, text, source in items:
                    short = " ".join(text.split())
                    leaf(node, (short[:220] + "…" if len(short) > 220 else short) + f"\n— {source}", value)
        elif key == rp.STATS:
            for e in rp.stats_entries(self.db):
                leaf(top, f"{e['title']} ({e['created']})", e["id"])
        else:
            for m in self.db.get_memos():
                leaf(top, m["title"] or tr("(sans titre)"), m["id"])

    def move_section(self, step):
        item = self.tree.currentItem()
        while item is not None and item.parent() is not None:
            item = item.parent()
        i = self.tree.indexOfTopLevelItem(item) if item is not None else -1
        if i < 0 or not 0 <= i + step < self.tree.topLevelItemCount():
            return
        opened = item.isExpanded()
        self.tree.takeTopLevelItem(i)
        self.tree.insertTopLevelItem(i + step, item)
        item.setExpanded(opened)
        self.tree.setCurrentItem(item)

    def chosen(self):
        """(sections dans l'ordre, {section: [identifiants cochés]})."""
        sections, picks = [], {rp.EXCERPTS: [], rp.STATS: [], rp.MEMOS: []}

        def leaves(item):
            for i in range(item.childCount()):
                child = item.child(i)
                if child.childCount():
                    yield from leaves(child)
                elif child.checkState(0) == CHECKED:
                    yield child.data(0, ROLE)
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            key = top.data(0, ROLE)
            if not top.flags() & Qt.ItemFlag.ItemIsEnabled or top.checkState(0) == UNCHECKED:
                continue
            if key in picks:
                picks[key] = [tuple(v) if isinstance(v, (list, tuple)) else v for v in leaves(top)]
            sections.append(key)
        return sections, picks

    def save(self):
        heading = self.windowTitle()
        sections, picks = self.chosen()
        if not sections:
            QMessageBox.information(self, heading, tr("Cochez au moins une section."))
            return
        personal = [rp.SECTIONS[s] for s in (rp.EXCERPTS, rp.MEMOS) if s in sections]
        if personal and not self.db.is_anonymized() and QMessageBox.question(self, heading, trf(
                "Ce projet n'est pas une copie anonymisée. Le rapport contiendra des textes qui peuvent identifier des "
                "personnes ({0}). Continuer ?", ", ".join(personal))) != QMessageBox.StandardButton.Yes:
            return
        kind = self.format.currentData()
        path, _ = QFileDialog.getSaveFileName(
            self, heading, os.path.join(os.path.dirname(os.path.abspath(self.db.path)), tr("rapport") + "." + kind),
            self.format.currentText())
        if not path:
            return
        if not path.lower().endswith("." + kind):
            path += "." + kind
            if os.path.exists(path) and QMessageBox.question(self, heading, trf(
                    "{0} existe déjà. Le remplacer ?", os.path.basename(path))) != QMessageBox.StandardButton.Yes:
                return
        locale = QLocale(QLocale.Language.French if i18n.lang() == "fr" else QLocale.Language.English)
        today = datetime.date.today()
        date = locale.toString(today, "d MMMM yyyy" if i18n.lang() == "fr" else "MMMM d, yyyy")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            blocks = rp.build(self.db, sections, self.title.text().strip() or tr("Rapport d'analyse"),
                              self.author.text().strip(), date, picks[rp.EXCERPTS], picks[rp.STATS], picks[rp.MEMOS],
                              self.style.currentText())
            rp.SAVERS[kind](blocks, path)
        except OSError as exc:
            error = trf("Le rapport n'a pas pu être enregistré. S'il est ouvert dans un autre logiciel, fermez-le.\n\n{0}",
                        exc)
        else:
            error = ""
        finally:
            QApplication.restoreOverrideCursor()
        if error:
            QMessageBox.warning(self, heading, error)
            return
        if self.open_after.isChecked():
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            QMessageBox.information(self, heading, trf("Rapport enregistré :\n{0}", path))
