"""OgmaLab – accord inter-codeurs : copie à coder, retour des codages, mesures et désaccords à discuter."""
from i18n import tr, trf  # noqa: E402,F401
import csv
import json
import os
import shutil
import sqlite3
import tempfile

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QMessageBox, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

import agreement as ag
from db_manager import DatabaseManager, ProjectTooNewError
from ui_components import time_span

LAST_RESULT_KEY = "agreement_last"       # dernier résultat, repris par les rapports


# ====================================================================== copie à coder
def export_coding_copy(parent, db):
    title = tr("Préparer une copie à coder")
    name, ok = QInputDialog.getText(parent, title, tr(
        "La copie contient les documents et le livre de codes, sans vos codages ni vos mémos.\n\n"
        "Nom ou initiales de la personne qui va coder :"))
    name = " ".join(name.split())
    if not ok:
        return
    if not name or name.casefold() == db.coder_name(db.active_coder()).casefold():
        QMessageBox.warning(parent, title, tr("Indiquez un nom différent du vôtre."))
        return
    base = os.path.splitext(db.path)[0]
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
    path, _ = QFileDialog.getSaveFileName(parent, title, f"{base}_{safe}.qntq", tr("Projet OgmaLab (*.qntq)"))
    if not path:
        return
    if not path.lower().endswith(".qntq"):
        path += ".qntq"
        if os.path.exists(path) and QMessageBox.question(parent, title, trf(
                "{0} existe déjà. Le remplacer ?", os.path.basename(path))) != QMessageBox.StandardButton.Yes:
            return
    try:
        db.export_coding_copy(path, name)
    except (ValueError, OSError, sqlite3.Error) as exc:
        QMessageBox.warning(parent, title, str(exc))
        return
    text = trf("La copie pour {0} est prête :\n{1}\n\nQuand elle est codée, revenez ici : Codage › Importer les codages "
               "d'une copie.", name, path)
    if any(d["kind"] != "text" for d in db.get_documents()):
        text += "\n\n" + tr("Les vidéos et les sons ne sont pas dans le fichier : envoyez-les aussi, à placer dans le même "
                            "dossier que la copie.")
    QMessageBox.information(parent, title, text)


def import_codings(parent, db):
    """Importe les codages d'une personne depuis sa copie. Retourne True si le projet a changé."""
    title = tr("Importer les codages d'une copie")
    path, _ = QFileDialog.getOpenFileName(parent, title, os.path.dirname(db.path), tr("Projet OgmaLab (*.qntq)"))
    if not path:
        return False
    if os.path.samefile(path, db.path):
        QMessageBox.warning(parent, title, tr("Choisissez un autre fichier que le projet ouvert."))
        return False
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:     # la copie reçue n'est jamais modifiée
        work = os.path.join(tmp, "copie.qntq")
        other = None
        try:
            shutil.copyfile(path, work)
            other = DatabaseManager(work)
            return _import_from(parent, db, other, title)
        except (OSError, sqlite3.Error, ProjectTooNewError, ValueError) as exc:
            QMessageBox.warning(parent, title, trf("Importation impossible : {0}", exc))
            return False
        finally:
            if other is not None:
                other.close()


def _import_from(parent, db, other, title):
    counts = other.coder_code_counts()
    people = [c for c in other.get_coders() if counts[c["id"]]]
    if not people:
        QMessageBox.information(parent, title, tr("Ce fichier ne contient aucun codage."))
        return False
    who = people[0]
    if len(people) > 1:
        labels = [trf("{0} ({1} codage(s))", c["name"], counts[c["id"]]) for c in people]
        label, ok = QInputDialog.getItem(parent, title, tr("Codages à importer :"), labels, 0, False)
        if not ok:
            return False
        who = people[labels.index(label)]
    texts, media, unmatched = db.match_documents(other)
    if media:
        names = "\n".join("• " + other.get_document(i)["name"] for i in media)
        if QMessageBox.question(parent, title, trf(
                "Ces médias ont le même nom dans les deux projets :\n{0}\n\nEst-ce bien les mêmes fichiers ? Si vous "
                "répondez Non, leurs annotations ne seront pas importées.", names)) != QMessageBox.StandardButton.Yes:
            unmatched += [(other.get_document(i)["name"], tr("média non confirmé")) for i in media]
            media = {}
    doc_map = {**texts, **media}
    if not doc_map:
        QMessageBox.warning(parent, title, tr("Aucun document de ce fichier ne correspond à ceux du projet.")
                            + "\n\n" + "\n".join(f"• {n} : {why}" for n, why in unmatched))
        return False
    name, replace = who["name"], None
    while True:
        name, ok = QInputDialog.getText(parent, title, tr("Importer ces codages sous le nom :"), text=name)
        name = " ".join(name.split())
        if not ok:
            return False
        if not name:
            continue
        same = next((c for c in db.get_coders() if c["name"].casefold() == name.casefold()), None)
        if same is None:
            break
        n = db.coder_code_counts()[same["id"]]
        if QMessageBox.warning(parent, title, trf(
                "« {0} » a déjà {1} codage(s) dans ce projet. Remplacer ses codages dans les documents importés ? "
                "Répondez Non pour choisir un autre nom.", same["name"], n),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            replace = same["id"]
            break
    _coder, n = db.import_codings(other, who["id"], name, doc_map, replace)
    text = trf("{0} codage(s) de {1} importé(s).", n, name)
    if unmatched:
        text += "\n\n" + tr("Documents non importés :") + "\n" + "\n".join(f"• {d} : {why}" for d, why in unmatched)
    text += "\n\n" + tr("Vous continuez à voir vos propres codages. Pour comparer : Codage › Accord inter-codeurs.")
    QMessageBox.information(parent, title, text)
    return True


# ====================================================================== fenêtre d'accord
class AgreementWindow(QDialog):
    unitRequested = Signal(int, int, int)       # document, début, fin (positions du texte ou millisecondes)

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db, self.result, self._durations, self._shown = db, None, {}, []
        self.setWindowTitle(tr("Accord inter-codeurs"))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1240, 680)
        lay = QVBoxLayout(self)
        split = QSplitter(Qt.Orientation.Horizontal)
        lay.addWidget(split, 1)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        intro = QLabel(tr("<b>Qui a codé quoi ?</b> Cochez une personne même si elle n'a rien trouvé à coder dans un "
                          "document : l'absence de code est aussi une réponse."))
        intro.setWordWrap(True)
        ll.addWidget(intro)
        self.who = QTableWidget()
        self.who.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        names = self.who.verticalHeader()
        names.setMaximumWidth(230)                # sinon un long nom de document cache la seconde personne
        names.setTextElideMode(Qt.TextElideMode.ElideRight)
        ll.addWidget(self.who, 1)
        form = QFormLayout()
        self.text_unit = QComboBox()
        self.text_unit.addItem(tr("Paragraphe"), ag.UNIT_PARAGRAPH)
        self.text_unit.addItem(tr("Phrase"), ag.UNIT_SENTENCE)
        form.addRow(tr("Unité pour les textes :"), self.text_unit)
        self.step = QDoubleSpinBox()
        self.step.setRange(0.1, 600)
        self.step.setDecimals(1)
        self.step.setValue(1.0)
        self.step.setSuffix(" s")
        form.addRow(tr("Unité pour les vidéos et les sons :"), self.step)
        self.roots = QCheckBox(tr("Regrouper les sous-thèmes sous leur thème principal"))
        form.addRow(self.roots)
        ll.addLayout(form)
        self.btn_run = QPushButton(tr("Calculer l'accord"))
        self.btn_run.setDefault(True)
        self.btn_run.clicked.connect(self.calculate)
        ll.addWidget(self.btn_run)
        split.addWidget(left)

        self.pages = QTabWidget()
        page = QWidget()
        pl = QVBoxLayout(page)
        self.table = self._result_table()
        pl.addWidget(self.table, 1)
        self.notes = QLabel()
        self.notes.setWordWrap(True)
        self.notes.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        pl.addWidget(self.notes)
        self.pages.addTab(page, tr("Mesures"))
        page2 = QWidget()
        dl = QVBoxLayout(page2)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Thème :")))
        self.filter = QComboBox()
        self.filter.currentIndexChanged.connect(self._fill_disagreements)
        row.addWidget(self.filter, 1)
        dl.addLayout(row)
        self.diff = self._result_table()
        self.diff.setWordWrap(True)
        self.diff.cellDoubleClicked.connect(self._open_row)
        dl.addWidget(self.diff, 1)
        hint = QLabel(tr("En gras : les thèmes qui diffèrent. Double-cliquez sur une ligne pour ouvrir le passage."))
        hint.setWordWrap(True)
        dl.addWidget(hint)
        self.pages.addTab(page2, tr("Désaccords"))
        split.addWidget(self.pages)
        split.setSizes([410, 830])

        row = QHBoxLayout()
        self.btn_csv = QPushButton(tr("📤 Exporter les mesures (CSV)"))
        self.btn_csv.clicked.connect(lambda: self.export_csv(False))
        self.btn_diff = QPushButton(tr("📤 Exporter les désaccords (CSV)"))
        self.btn_diff.clicked.connect(lambda: self.export_csv(True))
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.close)
        row.addWidget(self.btn_csv)
        row.addWidget(self.btn_diff)
        row.addStretch(1)
        row.addWidget(b_close)
        lay.addLayout(row)

    @staticmethod
    def _result_table():
        t = QTableWidget()
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setAlternatingRowColors(True)
        t.verticalHeader().setVisible(False)
        return t

    # ---------------------------------------------------------------- choix
    def reload(self):
        """Relit les personnes et les documents ; une case déjà réglée dans cette fenêtre garde son état."""
        before = self._checks()
        self.coders = [(c["id"], c["name"]) for c in self.db.get_coders()]
        self.docs = [dict(d) for d in self.db.get_documents()]
        self.codes = {d["id"]: self.db.comparison_codes(d["id"]) for d in self.docs}
        self.who.setRowCount(len(self.docs))
        self.who.setColumnCount(len(self.coders))
        self.who.setHorizontalHeaderLabels([n for _i, n in self.coders])
        self.who.setVerticalHeaderLabels([d["name"] for d in self.docs])
        for r, d in enumerate(self.docs):
            self.who.verticalHeaderItem(r).setToolTip(d["name"])
        for r, d in enumerate(self.docs):
            having = {c["coder_id"] for c in self.codes[d["id"]]}
            for c, (cid, _name) in enumerate(self.coders):
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                on = before.get((cid, d["id"]), False) or cid in having
                item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
                item.setData(Qt.ItemDataRole.UserRole, (cid, d["id"]))
                self.who.setItem(r, c, item)
        self.who.resizeColumnsToContents()
        self._clear()
        if len(self.coders) < 2:
            self.notes.setText(tr("Il faut au moins deux personnes. Menu Codage : préparez une copie pour une autre "
                                  "personne, ou ajoutez une personne pour coder à tour de rôle sur cet ordinateur."))
        self.btn_run.setEnabled(len(self.coders) > 1)

    def _checks(self):
        out = {}
        for r in range(self.who.rowCount()):
            for c in range(self.who.columnCount()):
                item = self.who.item(r, c)
                out[tuple(item.data(Qt.ItemDataRole.UserRole))] = item.checkState() == Qt.CheckState.Checked
        return out

    def _clear(self):
        self.result = None
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self.diff.setRowCount(0)
        self.filter.clear()
        self.notes.clear()
        self.pages.setTabText(1, tr("Désaccords"))
        self.btn_csv.setEnabled(False)
        self.btn_diff.setEnabled(False)

    # ---------------------------------------------------------------- calcul
    def calculate(self):
        participation = {k for k, on in self._checks().items() if on}
        self._clear()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            documents = []
            for d in self.docs:
                if sum((c, d["id"]) in participation for c, _n in self.coders) < 2:
                    continue
                if d["kind"] != "text" and d["id"] not in self._durations:
                    self._durations[d["id"]] = ag.media_duration_ms(d["media_path"])
                documents.append({"id": d["id"], "name": d["name"], "kind": d["kind"], "content": d["content"],
                                  "duration_ms": self._durations.get(d["id"]), "codes": self.codes[d["id"]]})
            result = ag.compare(documents, participation, self.coders, self.text_unit.currentData(),
                                int(round(self.step.value() * 1000)), self.roots.isChecked())
        finally:
            QApplication.restoreOverrideCursor()
        if not result["n_units"]:
            self.notes.setText(tr("Aucun document n'est coché pour au moins deux personnes."))
            return
        if not result["rows"]:
            self.notes.setText(tr("Aucun thème n'est appliqué dans les documents comparés."))
            return
        self.result = result
        saved = {k: v for k, v in result.items() if k != "disagreements"}
        self.db.set_metadata(LAST_RESULT_KEY, json.dumps(saved, ensure_ascii=False))
        self._fill_measures()
        themes = sorted({t for d in result["disagreements"] for t in d["themes"]}, key=str.casefold)
        self.filter.blockSignals(True)
        self.filter.addItem(tr("Tous les thèmes"), None)
        for t in themes:
            self.filter.addItem(t, t)
        self.filter.blockSignals(False)
        self._fill_disagreements()
        self.pages.setTabText(1, trf("Désaccords ({0})", len(result["disagreements"])))
        self.btn_csv.setEnabled(True)
        self.btn_diff.setEnabled(bool(result["disagreements"]))

    def _fill_measures(self):
        cols, rows = ag.table(self.result)
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                item = QTableWidgetItem(text)
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if r == len(rows) - 1:
                    font = QFont(item.font())
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(r, c, item)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.notes.setText("\n".join(ag.reading_notes(self.result) + [tr(
            "Repère courant pour l'alpha (Krippendorff) : 0,80 ou plus est jugé fiable, de 0,67 à 0,80 permet des "
            "conclusions prudentes. Discutez les désaccords avant de juger le livre de codes.")]))

    def _place(self, d):
        return d["text"] if d["kind"] == "text" else time_span(d["start"], d["end"])

    def _fill_disagreements(self):
        if not self.result:
            return
        wanted = self.filter.currentData()
        self._shown = [d for d in self.result["disagreements"] if wanted is None or wanted in d["themes"]]
        cols = [tr("Document"), tr("Passage")] + self.result["coders"]
        self.diff.setColumnCount(len(cols))
        self.diff.setHorizontalHeaderLabels(cols)
        self.diff.setRowCount(0)
        self.diff.setRowCount(len(self._shown))
        for r, d in enumerate(self._shown):
            place = self._place(d)
            for c, text in enumerate((d["doc"], place if len(place) <= 200 else place[:200] + "…")):
                item = QTableWidgetItem(text)
                item.setToolTip(d["doc"] if c == 0 else place)
                self.diff.setItem(r, c, item)
            for c, names in enumerate(d["codes"], 2):
                item = QTableWidgetItem(tr("(n'a pas codé ce document)") if names is None else
                                        "\n".join(names) or tr("(aucun thème)"))
                if names and any(n in d["themes"] for n in names):
                    font = QFont(item.font())
                    font.setBold(True)
                    item.setFont(font)
                self.diff.setItem(r, c, item)
        header = self.diff.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        if len(self._shown) <= 500:
            self.diff.resizeRowsToContents()

    def _open_row(self, row, _col):
        d = self._shown[row]
        self.unitRequested.emit(d["doc_id"], d["start"], d["end"])

    # ---------------------------------------------------------------- export
    def export_csv(self, disagreements):
        name = tr("desaccords.csv") if disagreements else tr("accord_inter_codeurs.csv")
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter"), name, tr("CSV (*.csv)"))
        if not path:
            return
        if disagreements:
            cols = [tr("Document"), tr("Passage")] + self.result["coders"]
            rows = [[d["doc"], self._place(d)] + ["" if n is None else " ; ".join(n) for n in d["codes"]] for d in self._shown]
        else:
            cols, rows = ag.table(self.result)
            rows = rows + [[]] + [[n] for n in ag.reading_notes(self.result)]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                wr = csv.writer(fh)
                wr.writerow(cols)
                wr.writerows(rows)
        except OSError as exc:
            QMessageBox.warning(self, tr("Exporter"), str(exc))
