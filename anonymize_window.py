"""OgmaLab – fenêtre d'anonymisation : repérer, relire, remplacer dans une copie, enregistrer la clé."""
import datetime
import os
import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QSplitter,
    QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

import anonymize as an
import i18n
import theme
from i18n import tr, trf
from db_manager import utf16_len
from workers import CancellableWorker

C_ON, C_TEXT, C_KIND, C_COUNT, C_NEW, C_EXACT = range(6)
LABELS_VIEW = "labels"      # vue qui rassemble les textes courts du projet (noms, thèmes, personnes…)
PREVIEW_MAX = 500          # occurrences listées pour un terme


class PasswordDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Clé d'anonymisation"))
        form = QFormLayout(self)
        text = QLabel(tr("La clé relie chaque pseudonyme au nom d'origine. Elle est enregistrée dans un fichier séparé, "
                         "protégé par un mot de passe.<br><br><b>Un mot de passe oublié ne peut pas être retrouvé.</b> "
                         "Gardez la clé ailleurs que la copie anonymisée, et ne les envoyez jamais ensemble."))
        text.setWordWrap(True)
        form.addRow(text)
        self.p1, self.p2 = QLineEdit(), QLineEdit()
        for p in (self.p1, self.p2):
            p.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(tr("Mot de passe :"), self.p1)
        form.addRow(tr("Encore une fois :"), self.p2)
        self.none = QCheckBox(tr("Ne pas enregistrer de clé (personne ne pourra revenir aux noms d'origine)"))
        self.none.toggled.connect(lambda on: (self.p1.setDisabled(on), self.p2.setDisabled(on)))
        form.addRow(self.none)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self._check)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def _check(self):
        if not self.none.isChecked():
            if len(self.p1.text()) < an.MIN_PASSWORD:
                QMessageBox.warning(self, self.windowTitle(),
                                    trf("Le mot de passe doit avoir au moins {0} caractères.", an.MIN_PASSWORD))
                return
            if self.p1.text() != self.p2.text():
                QMessageBox.warning(self, self.windowTitle(), tr("Les deux mots de passe sont différents."))
                return
        self.accept()

    def password(self):
        return None if self.none.isChecked() else self.p1.text()


class AnonymizeWindow(QDialog):
    def __init__(self, db, start_worker, parent=None):
        super().__init__(parent)
        self.db, self._start_worker = db, start_worker
        self.worker = None
        self.fields = db.anonymizable_fields()
        self.texts = {f: t for f, _label, t in self.fields}
        self.terms, self.hits, self.skips, self.replacer = [], {}, set(), an.Replacer([])
        self._filling = self._closed = False
        self.setWindowTitle(tr("Anonymiser le projet"))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1180, 740)
        lay = QVBoxLayout(self)
        intro = QLabel(tr(
            "OgmaLab crée une <b>copie anonymisée</b> ; ce projet n'est pas modifié. Le repérage automatique <b>oublie "
            "des noms</b> : relisez chaque document dans « Relecture » et ajoutez ce qui manque. Des indices indirects "
            "(un métier rare, un événement) peuvent aussi identifier quelqu'un."))
        intro.setWordWrap(True)
        lay.addWidget(intro)

        row = QHBoxLayout()
        self.btn_detect = QPushButton(tr("🔍 Repérer les noms, lieux, dates et coordonnées"))
        self.btn_detect.clicked.connect(self.detect)
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.new_term = QLineEdit()
        self.new_term.setPlaceholderText(tr("Autre mot ou expression à remplacer partout…"))
        self.new_term.returnPressed.connect(self._add_typed)
        b_add = QPushButton(tr("Ajouter"))
        b_add.setAutoDefault(False)
        self.btn_detect.setAutoDefault(False)
        b_add.clicked.connect(self._add_typed)
        for w, s in ((self.btn_detect, 0), (self.progress, 1), (self.new_term, 1), (b_add, 0)):
            row.addWidget(w, s)
        lay.addLayout(row)

        split = QSplitter(Qt.Orientation.Horizontal)
        lay.addWidget(split, 1)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr("Remplacer"), tr("Texte trouvé"), tr("Type"), tr("Nombre"),
                                              tr("Pseudonyme"), tr("Casse exacte")])
        self.table.horizontalHeaderItem(C_EXACT).setToolTip(
            tr("Coché : « Pierre » est remplacé, « pierre » ne l'est pas."))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(C_TEXT, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(C_NEW, QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(self._on_item)
        self.table.itemSelectionChanged.connect(self._show_occurrences)
        split.addWidget(self.table)

        self.pages = QTabWidget()
        page = QWidget()
        pl = QVBoxLayout(page)
        self.doc_combo = QComboBox()
        self.doc_combo.currentIndexChanged.connect(self._show_document)
        pl.addWidget(self.doc_combo)
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        pl.addWidget(self.view, 1)
        self.btn_mark = QPushButton(tr("➕ Remplacer partout le texte sélectionné"))
        self.btn_mark.setAutoDefault(False)
        self.btn_mark.clicked.connect(self._add_selection)
        pl.addWidget(self.btn_mark)
        self.pages.addTab(page, tr("Relecture"))
        page2 = QWidget()
        ol = QVBoxLayout(page2)
        hint = QLabel(tr("Décochez une occurrence pour la laisser telle quelle."))
        ol.addWidget(hint)
        self.occ = QListWidget()
        self.occ.setWordWrap(True)
        self.occ.itemChanged.connect(self._on_occurrence)
        ol.addWidget(self.occ, 1)
        self.pages.addTab(page2, tr("Occurrences"))
        split.addWidget(self.pages)
        split.setSizes([600, 560])

        self.x_data = QCheckBox(tr("Inclure les données quantitatives, les biosignaux et les essais (⚠ non vérifiés)"))
        self.x_bib = QCheckBox(tr("Inclure la bibliographie (⚠ non vérifiée)"))
        lay.addWidget(self.x_data)
        lay.addWidget(self.x_bib)
        row = QHBoxLayout()
        self.summary = QLabel()
        self.btn_make = QPushButton(tr("Créer la copie anonymisée…"))
        self.btn_make.setAutoDefault(False)
        self.btn_make.clicked.connect(self.make_copy)
        b_close = QPushButton(tr("Fermer"))
        b_close.setAutoDefault(False)
        b_close.clicked.connect(self.close)
        row.addWidget(self.summary, 1)
        row.addWidget(self.btn_make)
        row.addWidget(b_close)
        lay.addLayout(row)

        self.labels = "\n".join(f"{label} : {text}" if label != text else text for f, label, text in self.fields
                                if f[0] not in ("doc", "memo", "note", "doc_name"))
        names = "\n".join(text for f, _label, text in self.fields if f[0] == "doc_name")
        self.labels = names + "\n" + self.labels
        self.doc_combo.addItem(tr("🏷 Noms des documents, thèmes, personnes qui codent…"), LABELS_VIEW)
        for f, label, _t in self.fields:
            if f[0] in ("doc", "memo", "note"):
                self.doc_combo.addItem(("📄 " if f[0] == "doc" else "📝 ") + label, f)
        self._refresh()

    # ---------------------------------------------------------------- repérage
    def detect(self):
        if self.worker is not None:
            self.worker.cancel()
            return
        texts = [t for t in self.texts.values() if t]
        lang = i18n.lang()
        self.worker = CancellableWorker(lambda progress, stop: an.detect(texts, lang, progress, stop))
        self.worker.progress.connect(lambda i, n: (self.progress.setMaximum(n), self.progress.setValue(i)))
        self.worker.done.connect(self._detected)
        self.worker.error.connect(self._detect_failed)
        self.worker.finished.connect(self._detect_finished)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        self.btn_detect.setText(tr("Arrêter le repérage"))
        self._start_worker(self.worker)

    def _detect_failed(self, message):
        if self._closed:
            return
        QMessageBox.warning(self, tr("Repérage"), message + "\n\n" + tr(
            "Vous pouvez quand même ajouter les noms à la main, puis créer la copie."))

    def _detect_finished(self):
        self.worker = None
        self.progress.setVisible(False)
        self.btn_detect.setText(tr("🔍 Repérer les noms, lieux, dates et coordonnées"))

    def _detected(self, found):
        if self._closed:
            return
        n = self.add_terms(found)
        if not n:
            QMessageBox.information(self, tr("Repérage"), tr("Aucun nouveau terme repéré. Relisez quand même les documents."))

    def add_terms(self, found):
        """Ajoute les termes absents de la liste ; retourne leur nombre."""
        known = {t.text for t in self.terms}
        found = [(k, t) for k, t in found if t not in known]
        everyone = [(t.kind, t.text) for t in self.terms] + found
        proposed = an.propose_pseudonyms(everyone, [t.replacement for t in self.terms])
        by_text = {an._fold(t.text): t.replacement for t in self.terms}
        texts = list(self.texts.values())
        for kind, text in found:
            # même personne qu'un terme déjà listé : reprendre son pseudonyme, y compris s'il a été modifié
            twin = next((t.replacement for t in self.terms if t.kind == kind and proposed[t.text] == proposed[text]), None)
            self.terms.append(an.Term(text, kind, by_text.get(an._fold(text)) or twin or proposed[text], True,
                                      an.is_common_word(text, texts)))
        self._refresh()
        return len(found)

    def _add_typed(self):
        self._add_one(self.new_term.text())
        self.new_term.clear()

    def _add_selection(self):
        self._add_one(self.view.textCursor().selectedText().replace("\u2029", " "))

    def _add_one(self, text):
        text = " ".join(text.split())
        if not text:
            return
        if any(t.text == text for t in self.terms):
            self.summary.setText(trf("« {0} » est déjà dans la liste.", text))
            return
        found = an.Replacer([an.Term(text)])
        if not any(found.find(t) for t in self.texts.values()):
            self.summary.setText(trf("« {0} » n'apparaît nulle part comme mot entier.", text))
            return
        person = any(ch.isupper() for ch in text)
        self.add_terms([(an.PERSON if person else an.OTHER, text)])
        self.table.selectRow(len(self.terms) - 1)

    # ---------------------------------------------------------------- tableau
    def _count(self):
        """Occurrences de chaque terme, dans l'ordre où elles seront remplacées (les acceptés d'abord)."""
        self.hits = {id(t): [] for t in self.terms}
        accepted = an.Replacer(self.terms)
        rejected = an.Replacer([an.Term(t.text, t.kind, "", True, t.exact) for t in self.terms if not t.accepted])
        back = {(t.text, t.exact): t for t in self.terms if not t.accepted}
        for f, text in self.texts.items():
            for a, b, t in accepted.find(text):
                self.hits[id(t)].append((f, a, b))
            for a, b, t in rejected.find(text):
                self.hits[id(back[(t.text, t.exact)])].append((f, a, b))
        self.replacer = an.Replacer(self.terms, self.skips)

    def _refresh(self):
        self._count()
        self._filling = True
        self.table.setRowCount(len(self.terms))
        flag = Qt.ItemFlag
        for r, t in enumerate(self.terms):
            for c, text in ((C_ON, ""), (C_TEXT, t.text), (C_KIND, an.KINDS[t.kind]), (C_COUNT, str(len(self.hits[id(t)]))),
                            (C_NEW, t.replacement), (C_EXACT, "")):
                item = QTableWidgetItem(text)
                flags = flag.ItemIsEnabled | flag.ItemIsSelectable
                if c in (C_ON, C_EXACT):
                    flags |= flag.ItemIsUserCheckable
                    on = t.accepted if c == C_ON else t.exact
                    item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
                elif c == C_NEW:
                    flags |= flag.ItemIsEditable
                item.setFlags(flags)
                self.table.setItem(r, c, item)
        self._filling = False
        self._after_change()

    def _on_item(self, item):
        if self._filling:
            return
        t = self.terms[item.row()]
        if item.column() == C_NEW:
            text = " ".join(item.text().split())
            if not text:
                self._filling = True
                item.setText(t.replacement)
                self._filling = False
                return
            t.replacement = text
        elif item.column() == C_ON:
            t.accepted = item.checkState() == Qt.CheckState.Checked
        elif item.column() == C_EXACT:
            t.exact = item.checkState() == Qt.CheckState.Checked
        else:
            return
        self._count()
        self._filling = True
        for r, x in enumerate(self.terms):
            self.table.item(r, C_COUNT).setText(str(len(self.hits[id(x)])))
        self._filling = False
        self._after_change()

    def _after_change(self):
        n = sum(1 for t in self.terms if t.accepted)
        total = sum(1 for t in self.terms if t.accepted for f, a, _b in self.hits[id(t)] if (f, a) not in self.skips)
        self.summary.setText(trf("{0} terme(s) à remplacer, {1} occurrence(s).", n, total))
        self.btn_make.setEnabled(n > 0)
        self._show_document()
        self._show_occurrences(switch=False)

    # ---------------------------------------------------------------- relecture
    def _show_document(self, *_):
        f = self.doc_combo.currentData()
        text = self.labels if f == LABELS_VIEW else self.texts.get(f, "")
        if self.view.property("champ") != str(f):
            self.view.setPlainText(text)
            self.view.setProperty("champ", str(f))
        marks = []
        at = 0
        pos = 0
        for a, b, t in self.replacer.find(text):
            pos += utf16_len(text[at:a])
            size = utf16_len(text[a:b])
            sel = QTextEdit.ExtraSelection()
            fmt = QTextCharFormat()
            kept = (f, a) in self.skips
            fmt.setBackground(QColor(theme.color("faint") if kept else "#FFB74D"))
            fmt.setForeground(QColor("#000000"))
            sel.format = fmt
            cur = QTextCursor(self.view.document())
            cur.setPosition(pos)
            cur.setPosition(pos + size, QTextCursor.MoveMode.KeepAnchor)
            sel.cursor = cur
            marks.append(sel)
            pos += size
            at = b
        self.view.setExtraSelections(marks)

    def _show_occurrences(self, switch=True):
        rows = self.table.selectionModel().selectedRows()
        self._filling = True
        self.occ.clear()
        if rows:
            t = self.terms[rows[0].row()]
            labels = {f: label for f, label, _t in self.fields}
            for f, a, b in self.hits[id(t)][:PREVIEW_MAX]:
                text = self.texts[f]
                before, after = text[max(a - 50, 0):a].replace("\n", " "), text[b:b + 50].replace("\n", " ")
                item = QListWidgetItem(f"{labels[f]}\n…{before}【{text[a:b]}】{after}…")
                item.setData(Qt.ItemDataRole.UserRole, (f, a))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked if (f, a) in self.skips or not t.accepted else
                                   Qt.CheckState.Checked)
                self.occ.addItem(item)
            if switch:
                self.pages.setCurrentIndex(1)
        self._filling = False

    def _on_occurrence(self, item):
        if self._filling:
            return
        f, a = item.data(Qt.ItemDataRole.UserRole)
        key = (tuple(f), a)
        if item.checkState() == Qt.CheckState.Checked:
            self.skips.discard(key)
        else:
            self.skips.add(key)
        self.replacer = an.Replacer(self.terms, self.skips)
        n = sum(1 for t in self.terms if t.accepted)
        total = sum(1 for t in self.terms if t.accepted for x, p, _b in self.hits[id(t)] if (x, p) not in self.skips)
        self.summary.setText(trf("{0} terme(s) à remplacer, {1} occurrence(s).", n, total))
        self._show_document()

    # ---------------------------------------------------------------- copie
    def make_copy(self):
        title = tr("Créer la copie anonymisée")
        if QMessageBox.question(self, title, tr(
                "Avez-vous relu chaque document ? Le repérage automatique oublie des noms, et vous êtes responsable de "
                "vérifier la copie avant de la partager.")) != QMessageBox.StandardButton.Yes:
            return
        replacer = an.Replacer(self.terms, self.skips)
        folder = os.path.dirname(os.path.abspath(self.db.path))
        path = os.path.join(folder, tr("projet_anonymise.qntq"))
        while True:
            path, _ = QFileDialog.getSaveFileName(self, title, path, tr("Projet OgmaLab (*.qntq)"))
            if not path:
                return
            if not path.lower().endswith(".qntq"):
                path += ".qntq"
                if os.path.exists(path) and QMessageBox.question(self, title, trf(
                        "{0} existe déjà. Le remplacer ?", os.path.basename(path))) != QMessageBox.StandardButton.Yes:
                    continue
            if replacer.find(os.path.basename(path)):
                QMessageBox.warning(self, title, tr("Le nom du fichier contient un terme à remplacer. Choisissez un autre "
                                                    "nom."))
                continue
            break
        dlg = PasswordDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        password, key_path = dlg.password(), None
        if password is not None:
            key_path, _ = QFileDialog.getSaveFileName(
                self, tr("Où enregistrer la clé ? (pas avec la copie)"),
                os.path.join(os.path.expanduser("~"), os.path.splitext(os.path.basename(path))[0] + ".ogmakey"),
                tr("Clé d'anonymisation (*.ogmakey)"))
            if not key_path:
                return
            if not key_path.lower().endswith(".ogmakey"):
                key_path += ".ogmakey"
        extras = [k for k, box in (("data", self.x_data), ("bibliography", self.x_bib)) if box.isChecked()]
        try:
            if key_path:                  # la clé d'abord : jamais de copie sans la clé demandée
                an.save_key(key_path, password, self.terms, os.path.basename(self.db.path),
                            datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
            self.db.export_anonymized(path, replacer, extras)
        except (OSError, ValueError, sqlite3.Error, ImportError) as exc:
            QMessageBox.warning(self, title, trf("La copie n'a pas été créée : {0}", exc))
            return
        text = trf("Copie anonymisée créée :\n{0}", path)
        if key_path:
            text += "\n\n" + trf("Clé :\n{0}", key_path)
        kept = sum(1 for t in self.terms if t.accepted for f, a, _b in self.hits[id(t)] if (f, a) in self.skips)
        if kept:
            text += "\n\n" + trf("{0} occurrence(s) laissée(s) telle(s) quelle(s), comme demandé.", kept)
        if any(d["kind"] != "text" for d in self.db.get_documents()):
            text += "\n\n" + tr("Les vidéos et les sons ne sont pas liés à la copie : les visages et les voix peuvent "
                                "identifier quelqu'un. Voir Vidéo › Flouter les visages.")
        if extras:
            text += "\n\n" + tr("⚠ Les données ajoutées sans vérification peuvent contenir des noms.")
        QMessageBox.information(self, title, text)

    def done(self, result):
        """Fermeture (bouton, Échap ou croix) : un repérage en cours s'arrête sans afficher de message."""
        self._closed = True
        if self.worker is not None:
            self.worker.cancel()
        super().done(result)


class KeyDialog(QDialog):
    """Consultation d'une clé déjà déverrouillée."""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Clé d'anonymisation"))
        self.resize(620, 480)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(trf("Projet d'origine : {0} ({1})", data.get("project", ""), data.get("created", ""))))
        rows = data.get("terms", [])
        table = QTableWidget(len(rows), 3)
        table.setHorizontalHeaderLabels([tr("Pseudonyme"), tr("Texte d'origine"), tr("Type")])
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for r, t in enumerate(sorted(rows, key=lambda x: x["replacement"])):
            for c, text in enumerate((t["replacement"], t["text"], an.KINDS.get(t["kind"], ""))):
                table.setItem(r, c, QTableWidgetItem(text))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(table, 1)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.table = table


def open_key(parent):
    from PySide6.QtWidgets import QInputDialog
    title = tr("Ouvrir une clé d'anonymisation")
    path, _ = QFileDialog.getOpenFileName(parent, title, os.path.expanduser("~"), tr("Clé d'anonymisation (*.ogmakey)"))
    if not path:
        return
    while True:
        password, ok = QInputDialog.getText(parent, title, tr("Mot de passe :"), QLineEdit.EchoMode.Password)
        if not ok:
            return
        try:
            data = an.open_key(path, password)
        except an.WrongPassword as exc:
            QMessageBox.warning(parent, title, str(exc))
            continue
        except (OSError, ValueError, ImportError) as exc:
            QMessageBox.warning(parent, title, str(exc))
            return
        KeyDialog(data, parent).exec()
        return
