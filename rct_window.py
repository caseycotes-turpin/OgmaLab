"""OgmaLab – onglet « 🎲 Randomisation » : plans de randomisation d'essais cliniques (inspiré de REDCap).

Plan (bras, ratio, blocs, strates, graine) → liste d'allocation générée une fois → randomisation des participants un par
un (allocation dissimulée, codes en aveugle) → levée d'aveugle motivée, journal d'audit, rapport d'équilibre, exports.
"""
from i18n import tr, trf  # noqa: E402,F401
import csv
import datetime
import getpass
import json
import re

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMenuBar, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)

import i18n
import quant_data as qd
import quant_stats as qs
import rct_random as rr
import theme

ACTIONS = {"create": tr("Création de l'essai"), "edit": tr("Modification du plan"), "generate": tr("Liste d'allocation générée"),
           "randomize": tr("Randomisation"), "unblind": tr("Levée d'aveugle"), "export_list": tr("Export de la liste d'allocation"),
           "export_data": tr("Envoi vers les données quantitatives"), "rename": tr("Renommage")}


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _user():
    try:
        return getpass.getuser()
    except (OSError, KeyError):
        return tr("inconnu")


def _item(text, align_center=False):
    it = QTableWidgetItem(str(text))
    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if align_center:
        it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    return it


# ====================================================================== plan de randomisation
class TrialSetupDialog(QDialog):
    """Paramètres d'un essai : bras et ratio, méthode, blocs, stratification, graine, aveugle."""

    def __init__(self, parent, name="", settings=None, help_provider=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Plan de randomisation"))
        self.resize(640, 640)
        s = settings or rr.default_settings()
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(name or tr("Mon essai"))
        form.addRow(tr("Nom de l'essai"), self.name)
        lay.addLayout(form)

        g = QGroupBox(tr("Bras de l'essai"))
        gl = QVBoxLayout(g)
        self.arms = QTableWidget(0, 3)
        self.arms.setHorizontalHeaderLabels([tr("Nom du bras"), tr("Code (aveugle)"), tr("Ratio")])
        self.arms.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for a in s["arms"]:
            self._add_arm(a["name"], a["code"], a["ratio"])
        gl.addWidget(self.arms)
        row = QHBoxLayout()
        b = QPushButton(tr("➕ Ajouter un bras"))
        b.clicked.connect(lambda: self._add_arm("", chr(ord("A") + self.arms.rowCount()), 1))
        row.addWidget(b)
        b = QPushButton(tr("➖ Retirer le bras sélectionné"))
        b.clicked.connect(lambda: self.arms.removeRow(self.arms.currentRow()) if self.arms.currentRow() >= 0 else None)
        row.addWidget(b)
        row.addStretch(1)
        gl.addLayout(row)
        lay.addWidget(g)

        g = QGroupBox(tr("Méthode"))
        f = QFormLayout(g)
        self.method = QComboBox()
        for k, lab in rr.METHODS.items():
            self.method.addItem(lab, k)
        self.method.setCurrentIndex(max(0, self.method.findData(s["method"])))
        f.addRow(tr("Méthode"), self.method)
        self.blocks = QLineEdit(", ".join(str(b) for b in s.get("block_sizes") or [4]))
        self.blocks.setToolTip(tr("Multiples de la somme des ratios (ex. 4, 6 pour un ratio 1:1)."))
        f.addRow(tr("Tailles de bloc"), self.blocks)
        self.random_blocks = QCheckBox(tr("Tirer la taille de chaque bloc au hasard (rend la séquence imprévisible)"))
        self.random_blocks.setChecked(bool(s.get("random_blocks")))
        f.addRow(self.random_blocks)
        self.n = QSpinBox()
        self.n.setRange(2, 100000)
        self.n.setValue(int(s.get("n_per_stratum", 60)))
        f.addRow(tr("Rangs générés par strate (au moins)"), self.n)
        seed_row = QHBoxLayout()
        self.seed = QSpinBox()
        self.seed.setRange(1, 2_000_000_000)
        self.seed.setValue(int(s["seed"]))
        seed_row.addWidget(self.seed, 1)
        b = QPushButton(tr("🎲 Nouvelle graine"))
        b.clicked.connect(lambda: self.seed.setValue(int(rr.default_settings()["seed"])))
        seed_row.addWidget(b)
        f.addRow(tr("Graine"), seed_row)
        self.blinded = QCheckBox(tr("Essai en aveugle : n'afficher que les codes des bras"))
        self.blinded.setChecked(bool(s.get("blinded")))
        f.addRow(self.blinded)
        lay.addWidget(g)
        self.method.currentIndexChanged.connect(self._sync)

        g = QGroupBox(tr("Stratification (facultatif)"))
        gl = QVBoxLayout(g)
        self.strata = QTableWidget(0, 2)
        self.strata.setHorizontalHeaderLabels([tr("Facteur"), tr("Modalités (séparées par des virgules)")])
        self.strata.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for st in s.get("strata") or []:
            self._add_stratum(st["name"], ", ".join(st["levels"]))
        gl.addWidget(self.strata)
        row = QHBoxLayout()
        b = QPushButton(tr("➕ Ajouter un facteur"))
        b.clicked.connect(lambda: self._add_stratum("", ""))
        row.addWidget(b)
        b = QPushButton(tr("➖ Retirer le facteur sélectionné"))
        b.clicked.connect(lambda: self.strata.removeRow(self.strata.currentRow()) if self.strata.currentRow() >= 0 else None)
        row.addWidget(b)
        row.addStretch(1)
        gl.addLayout(row)
        lay.addWidget(g)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        if help_provider is not None and help_provider.has(tr("Plan de randomisation")):
            b_help = bb.addButton(tr("❓ Quand utiliser ce test ?"), QDialogButtonBox.ButtonRole.HelpRole)
            b_help.clicked.connect(lambda: help_provider.show(self, tr("Plan de randomisation")))
        lay.addWidget(bb)
        self.result_settings = None
        self._sync()

    def _add_arm(self, name, code, ratio):
        r = self.arms.rowCount()
        self.arms.insertRow(r)
        self.arms.setItem(r, 0, QTableWidgetItem(name))
        self.arms.setItem(r, 1, QTableWidgetItem(str(code)))
        sp = QSpinBox()
        sp.setRange(1, 10)
        sp.setValue(int(ratio))
        self.arms.setCellWidget(r, 2, sp)

    def _add_stratum(self, name, levels):
        r = self.strata.rowCount()
        self.strata.insertRow(r)
        self.strata.setItem(r, 0, QTableWidgetItem(name))
        self.strata.setItem(r, 1, QTableWidgetItem(levels))

    def _sync(self):
        blocks = self.method.currentData() == "blocks"
        self.blocks.setEnabled(blocks)
        self.random_blocks.setEnabled(blocks)

    def _text(self, table, r, c):
        it = table.item(r, c)
        return it.text().strip() if it is not None else ""

    def settings(self):
        arms = [{"name": self._text(self.arms, r, 0), "code": self._text(self.arms, r, 1),
                 "ratio": self.arms.cellWidget(r, 2).value()} for r in range(self.arms.rowCount())]
        try:
            sizes = [int(x) for x in self.blocks.text().replace(";", ",").split(",") if x.strip()]
        except ValueError:
            raise ValueError(tr("Les tailles de bloc doivent être des nombres entiers séparés par des virgules."))
        strata = [{"name": self._text(self.strata, r, 0),
                   "levels": [lv.strip() for lv in self._text(self.strata, r, 1).split(",") if lv.strip()]}
                  for r in range(self.strata.rowCount())]
        return {"arms": arms, "method": self.method.currentData(), "block_sizes": sizes,
                "random_blocks": self.random_blocks.isChecked(), "strata": strata, "n_per_stratum": self.n.value(),
                "seed": self.seed.value(), "blinded": self.blinded.isChecked()}

    def _accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, self.windowTitle(), tr("Donnez un nom à l'essai."))
            return
        try:
            s = self.settings()
            rr.validate(s)
        except ValueError as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return
        self.result_settings = s
        self.accept()


class RandomizeDialog(QDialog):
    """Identifiant + modalités de stratification + confirmation d'éligibilité (comme REDCap)."""

    def __init__(self, parent, settings, suggestion=""):
        super().__init__(parent)
        self.setWindowTitle(tr("Randomiser un participant"))
        self.resize(460, 260)
        self.settings = settings
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.pid = QLineEdit(suggestion)
        form.addRow(tr("Identifiant du participant"), self.pid)
        self.combos = {}
        for st in settings.get("strata") or []:
            cb = QComboBox()
            cb.addItem("")
            cb.addItems(st["levels"])
            form.addRow(st["name"], cb)
            self.combos[st["name"]] = cb
        lay.addLayout(form)
        self.confirm = QCheckBox(tr("J'ai vérifié l'éligibilité et le consentement de ce participant"))
        lay.addWidget(self.confirm)
        note = QLabel(tr("La randomisation est définitive : le participant ne pourra pas être randomisé une seconde fois."))
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{theme.color('muted')}")
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText(tr("🎲 Randomiser"))
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self):
        return self.pid.text().strip(), {k: cb.currentText() for k, cb in self.combos.items()}

    def _accept(self):
        pid, vals = self.values()
        if not pid:
            QMessageBox.warning(self, self.windowTitle(), tr("Indiquez l'identifiant du participant."))
            return
        missing = [k for k, v in vals.items() if not v]
        if missing:
            QMessageBox.warning(self, self.windowTitle(), trf("Choisissez la modalité de : {0}.", ", ".join(missing)))
            return
        if not self.confirm.isChecked():
            QMessageBox.warning(self, self.windowTitle(), tr("Confirmez l'éligibilité et le consentement avant de randomiser."))
            return
        self.accept()


class UnblindDialog(QDialog):
    def __init__(self, parent, participants):
        super().__init__(parent)
        self.setWindowTitle(tr("Levée d'aveugle"))
        self.resize(480, 300)
        lay = QVBoxLayout(self)
        warn = QLabel(tr("La levée d'aveugle révèle le bras réel d'un participant. Elle est réservée aux situations qui "
                         "l'exigent (sécurité, urgence médicale) et elle est consignée dans le journal d'audit."))
        warn.setWordWrap(True)
        warn.setStyleSheet(f"color:{theme.color('error')}")
        lay.addWidget(warn)
        form = QFormLayout()
        self.who = QComboBox()
        self.who.addItems(participants)
        self.who.setEditable(True)
        form.addRow(tr("Participant"), self.who)
        self.reason = QPlainTextEdit()
        self.reason.setPlaceholderText(tr("Motif (obligatoire), ex. événement indésirable grave nécessitant de connaître le traitement"))
        form.addRow(tr("Motif"), self.reason)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText(tr("🔓 Lever l'aveugle"))
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self):
        return self.who.currentText().strip(), self.reason.toPlainText().strip()

    def _accept(self):
        who, reason = self.values()
        if not who:
            QMessageBox.warning(self, self.windowTitle(), tr("Choisissez le participant."))
            return
        if len(reason) < 10:
            QMessageBox.warning(self, self.windowTitle(), tr("Décrivez le motif de la levée d'aveugle (10 caractères au moins)."))
            return
        self.accept()


# ====================================================================== onglet
class RandomizationWorkspace(QWidget):
    def __init__(self, db, quant_workspace, parent=None):
        super().__init__(parent)
        self.db = db
        self.quant = quant_workspace
        self.help_provider = None
        self.tutor_hook = None
        self.show_tab = None
        self.trial_id = None
        self.settings = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.menubar = QMenuBar()
        lay.addWidget(self.menubar)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Essai :")))
        self.trial_combo = QComboBox()
        self.trial_combo.setMinimumWidth(280)
        self.trial_combo.currentIndexChanged.connect(self._on_trial_changed)
        bar.addWidget(self.trial_combo)
        b = QPushButton(tr("➕ Nouvel essai…"))
        b.clicked.connect(self.new_trial)
        bar.addWidget(b)
        self.btn_rand = QPushButton(tr("🎲 Randomiser un participant…"))
        self.btn_rand.clicked.connect(self.randomize)
        bar.addWidget(self.btn_rand)
        self.btn_unblind = QPushButton(tr("🔓 Levée d'aveugle…"))
        self.btn_unblind.clicked.connect(self.unblind)
        bar.addWidget(self.btn_unblind)
        self.info = QLabel("")
        self.info.setStyleSheet(f"color:{theme.color('accent')}")
        bar.addWidget(self.info, 1)
        lay.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.plan_view = QTextBrowser()
        split.addWidget(self.plan_view)
        right = QSplitter(Qt.Orientation.Vertical)
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(QLabel(tr("Participants randomisés")))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr("N°"), tr("Participant"), tr("Strate"), tr("Bras"), tr("Date"), tr("Par")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        bl.addWidget(self.table)
        right.addWidget(box)
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(QLabel(tr("Journal d'audit")))
        self.log = QTableWidget(0, 5)
        self.log.setHorizontalHeaderLabels([tr("Date"), tr("Utilisateur"), tr("Action"), tr("Participant"), tr("Détails")])
        self.log.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.log.verticalHeader().setVisible(False)
        bl.addWidget(self.log)
        right.addWidget(box)
        split.addWidget(right)
        split.setSizes([380, 900])
        lay.addWidget(split, 1)
        self._build_menus()
        self.refresh_trials()

    # ---------------------------------------------------------------- menus
    def _act(self, menu, text, slot):
        a = menu.addAction(text)
        a.triggered.connect(lambda _=False: slot())
        return a

    def _build_menus(self):
        m = self.menubar.addMenu(tr("Essai"))
        self._act(m, tr("Nouvel essai…"), self.new_trial)
        self._act(m, tr("Modifier le plan…"), self.edit_trial)
        self._act(m, tr("Renommer l'essai…"), self.rename_trial)
        self._act(m, tr("Supprimer l'essai"), self.delete_trial)
        m = self.menubar.addMenu(tr("Randomisation"))
        self._act(m, tr("Randomiser un participant…"), self.randomize)
        self._act(m, tr("Levée d'aveugle…"), self.unblind)
        m = self.menubar.addMenu(tr("Rapports"))
        self._act(m, tr("Rapport d'équilibre des bras"), self.balance_report)
        self._act(m, tr("Envoyer les participants vers les données quantitatives"), self.send_to_quant)
        m.addSeparator()
        self._act(m, tr("Exporter la liste d'allocation (CSV)…"), self.export_list)
        self._act(m, tr("Exporter le journal d'audit (CSV)…"), self.export_log)

    # ---------------------------------------------------------------- état
    def refresh_trials(self, select_id=None):
        select_id = select_id if select_id is not None else self.trial_id
        self.trial_combo.blockSignals(True)
        self.trial_combo.clear()
        for row in self.db.get_rct_trials():
            self.trial_combo.addItem(row["name"], row["id"])
        idx = self.trial_combo.findData(select_id) if select_id is not None else 0
        self.trial_combo.setCurrentIndex(max(idx, 0) if self.trial_combo.count() else -1)
        self.trial_combo.blockSignals(False)
        self._on_trial_changed()

    def _on_trial_changed(self):
        self.trial_id = self.trial_combo.currentData()
        row = self.db.get_rct_trial(self.trial_id) if self.trial_id is not None else None
        self.settings = json.loads(row["settings_json"]) if row else None
        self.refresh_view()

    def allocated_count(self):
        return len(self.db.get_rct_allocated(self.trial_id)) if self.trial_id is not None else 0

    def refresh_view(self):
        has = self.settings is not None
        self.btn_rand.setEnabled(has)
        self.btn_unblind.setEnabled(has and bool(self.settings.get("blinded")))
        self.table.setRowCount(0)
        self.log.setRowCount(0)
        if not has:
            self.info.setText("")
            self.plan_view.setMarkdown(tr("## Aucun essai\n\nCréez un essai avec **➕ Nouvel essai…** : définissez les bras, "
                                          "le ratio, les blocs et les strates. OgmaLab génère la liste d'allocation, puis "
                                          "vous randomisez les participants un par un."))
            return
        slots = self.db.get_rct_slots(self.trial_id)
        allocated = [s for s in slots if s["participant"]]
        free = {}
        for s in slots:
            if not s["participant"]:
                free[s["stratum"]] = free.get(s["stratum"], 0) + 1
        lines = [f"## {self.trial_combo.currentText()}", ""] + [f"- {x}" for x in rr.describe(self.settings)]
        lines += ["", trf("**Participants randomisés : {0}**", len(allocated)), "",
                  tr("Rangs encore disponibles par strate :")]
        lines += [f"- {k} : {free.get(k, 0)}" for k in rr.stratum_keys(self.settings)]
        if allocated:
            lines += ["", tr("🔒 Le plan ne peut plus être modifié : des participants ont été randomisés.")]
        self.plan_view.setMarkdown("\n".join(lines))
        self.info.setText(trf("{0} participant(s) randomisé(s)", len(allocated)))
        allocated.sort(key=lambda s: (s["randomized_at"] or "", s["id"]))
        self.table.setRowCount(len(allocated))
        for i, s in enumerate(allocated):
            arm = rr.shown_arm(self.settings, s["arm"], bool(s["unblinded"]))
            if s["unblinded"] and self.settings.get("blinded"):
                arm = trf("{0} (aveugle levé)", arm)
            for c, val in enumerate([i + 1, s["participant"], s["stratum"], arm, s["randomized_at"], s["randomized_by"]]):
                self.table.setItem(i, c, _item(val, c == 0))
        logs = self.db.get_rct_log(self.trial_id)
        self.log.setRowCount(len(logs))
        for i, row in enumerate(reversed(logs)):
            for c, val in enumerate([row["ts"], row["user"], ACTIONS.get(row["action"], row["action"]),
                                     row["participant"] or "", row["details"] or ""]):
                self.log.setItem(i, c, _item(val))

    def _log(self, action, participant="", details=""):
        self.db.add_rct_log(self.trial_id, _now(), _user(), action, participant, details)

    # ---------------------------------------------------------------- essais
    def new_trial(self):
        dlg = TrialSetupDialog(self, help_provider=self.help_provider)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        s = dlg.result_settings
        self.trial_id = self.db.add_rct_trial(dlg.name.text().strip(), json.dumps(s, ensure_ascii=False), _now())
        self._log("create", "", " ; ".join(rr.describe(s)))
        self._generate(s)
        self.refresh_trials(self.trial_id)

    def _generate(self, s):
        slots = rr.generate(s)
        self.db.replace_rct_slots(self.trial_id, slots)
        self._log("generate", "", trf("{0} rangs, {1} strate(s), graine {2}", len(slots), len(rr.stratum_keys(s)), s["seed"]))

    def edit_trial(self):
        if self.settings is None:
            return
        if self.allocated_count():
            QMessageBox.information(self, tr("Modifier le plan"),
                                    tr("Des participants ont déjà été randomisés : le plan est verrouillé. Pour un autre "
                                       "plan, créez un nouvel essai."))
            return
        dlg = TrialSetupDialog(self, self.trial_combo.currentText(), self.settings, self.help_provider)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        s = dlg.result_settings
        self.db.update_rct_trial(self.trial_id, dlg.name.text().strip(), json.dumps(s, ensure_ascii=False))
        self._log("edit", "", " ; ".join(rr.describe(s)))
        self._generate(s)
        self.refresh_trials(self.trial_id)

    def rename_trial(self):
        if self.trial_id is None:
            return
        old = self.trial_combo.currentText()
        name, ok = QInputDialog.getText(self, tr("Renommer l'essai"), tr("Nouveau nom :"), text=old)
        if ok and name.strip() and name.strip() != old:
            self.db.update_rct_trial(self.trial_id, name.strip(), json.dumps(self.settings, ensure_ascii=False))
            self._log("rename", "", f"{old} → {name.strip()}")
            self.refresh_trials(self.trial_id)

    def delete_trial(self):
        if self.trial_id is None:
            return
        n = self.allocated_count()
        msg = trf("Supprimer l'essai « {0} », sa liste d'allocation et son journal d'audit ?", self.trial_combo.currentText())
        if n:
            msg += "\n\n" + trf("⚠️ {0} participant(s) ont déjà été randomisés : cette suppression est définitive.", n)
        if QMessageBox.question(self, tr("Supprimer l'essai"), msg) != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_rct_trial(self.trial_id)
        self.trial_id = None
        self.refresh_trials()

    # ---------------------------------------------------------------- randomisation
    def _suggest_id(self):
        n = self.allocated_count() + 1
        while True:
            pid = f"P{n:03d}"
            if self.db.find_rct_participant(self.trial_id, pid) is None:
                return pid
            n += 1

    def randomize(self):
        if self.settings is None:
            QMessageBox.information(self, tr("Randomisation"), tr("Créez d'abord un essai (➕ Nouvel essai…)."))
            return
        dlg = RandomizeDialog(self, self.settings, self._suggest_id())
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        pid, vals = dlg.values()
        self.randomize_participant(pid, vals, interactive=True)

    def randomize_participant(self, pid, vals, interactive=False):
        """Attribue le prochain rang de la strate. Retourne le texte du bras affiché ou None (avec message)."""
        def fail(text):
            if interactive:
                QMessageBox.warning(self, tr("Randomisation"), text)
            return None
        if self.db.find_rct_participant(self.trial_id, pid) is not None:
            return fail(trf("Le participant « {0} » a déjà été randomisé : une seconde randomisation est impossible.", pid))
        try:
            key = rr.stratum_key(self.settings, vals)
        except ValueError as e:
            return fail(str(e))
        row = self.db.allocate_rct_slot(self.trial_id, key, pid, json.dumps(vals, ensure_ascii=False), _now(), _user())
        if row is None:
            return fail(trf("La liste d'allocation de la strate « {0} » est épuisée. Créez un nouvel essai avec plus de "
                            "rangs par strate.", key))
        shown = rr.shown_arm(self.settings, row["arm"])
        self._log("randomize", pid, trf("Strate {0}, rang {1} → {2}", key, row["seq"], shown))
        self.refresh_view()
        if interactive:
            QMessageBox.information(self, tr("Randomisation"), trf("Participant « {0} » randomisé.\n\nBras attribué : {1}", pid, shown))
        return shown

    def unblind(self):
        if self.settings is None:
            return
        if not self.settings.get("blinded"):
            QMessageBox.information(self, tr("Levée d'aveugle"), tr("Cet essai est ouvert : les bras sont déjà visibles."))
            return
        people = [s["participant"] for s in self.db.get_rct_allocated(self.trial_id) if not s["unblinded"]]
        if not people:
            QMessageBox.information(self, tr("Levée d'aveugle"), tr("Aucun participant randomisé dont l'aveugle est maintenu."))
            return
        dlg = UnblindDialog(self, people)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        who, reason = dlg.values()
        arm = self.unblind_participant(who, reason)
        if arm is None:
            QMessageBox.warning(self, tr("Levée d'aveugle"), trf("Le participant « {0} » n'a pas été randomisé dans cet essai.", who))
            return
        QMessageBox.information(self, tr("Levée d'aveugle"), trf("Participant « {0} » : bras réel = {1}.\n\nCette levée est "
                                                                  "consignée dans le journal d'audit.", who, arm))

    def unblind_participant(self, who, reason):
        row = self.db.find_rct_participant(self.trial_id, who)
        if row is None:
            return None
        self.db.set_rct_unblinded(row["id"])
        code = rr.arm_by_name(self.settings, row["arm"])["code"]
        self._log("unblind", who, trf("Code {0} = {1}. Motif : {2}", code, row["arm"], reason))
        self.refresh_view()
        return row["arm"]

    # ---------------------------------------------------------------- rapports et exports
    def balance_report(self):
        if self.settings is None:
            return
        allocated = self.db.get_rct_allocated(self.trial_id)
        rows, arms = rr.balance(self.settings, [(s["stratum"], s["arm"]) for s in allocated])
        blinded = bool(self.settings.get("blinded"))
        heads = [rr.shown_arm(self.settings, a) for a in arms]
        r = qs.Result(tr("Randomisation – Rapport d'équilibre"))
        r.text(trf("Essai : {0}. ", self.trial_combo.currentText()) + " ; ".join(rr.describe(self.settings)))
        r.table(tr("Participants par strate et par bras"), [tr("Strate")] + heads + [tr("Total"), tr("Écart max.")],
                [[str(c) for c in row] for row in rows],
                [tr("Écart max. : différence entre le bras le plus et le moins nombreux de la strate.")]
                + ([tr("Essai en aveugle : les bras sont désignés par leur code.")] if blinded else []))
        total = rows[-1]
        n = total[-2]
        if n:
            share = rr.expected_share(self.settings)
            exp_rows = [[h, str(c), qs.pct(100 * c / n), qs.pct(100 * share[a])] for h, a, c in zip(heads, arms, total[1:-2])]
            r.table(tr("Répartition globale"), [tr("Bras"), "N", tr("% observé"), tr("% attendu")], exp_rows)
            fig, ax = qs.new_fig(5.5, 3.2)
            ax.bar(heads, total[1:-2], color=qs.PALETTE[:len(arms)])
            ax.set_ylabel(tr("Participants"))
            ax.set_title(tr("Participants par bras"))
            r.image(qs.fig_png(fig), tr("Participants randomisés dans chaque bras"))
        worst = max((row[-1] for row in rows[:-1]), default=0)
        r.interp(trf("{0} participant(s) randomisé(s) ; l'écart maximal entre bras dans une strate est de {1}.", n, worst))
        if self.settings["method"] == "blocks":
            biggest = max(self.settings["block_sizes"])
            r.interp(trf("Avec des blocs permutés, l'écart dans une strate ne peut pas dépasser la moitié de la plus grande "
                         "taille de bloc ({0}) : l'équilibre est garanti tout au long du recrutement.", biggest // 2), "detail")
        else:
            r.interp(trf("Avec une randomisation simple, des écarts de l'ordre de {0} participants entre deux bras sont "
                         "attendus par hasard pour {1} participants : c'est pourquoi les blocs sont préférés dans les petits essais.",
                         qs.fmt(rr.max_imbalance_simple(n), 0), n), "detail")
        r.interp(tr("La randomisation par blocs permutés garantit des bras de taille comparable ; la stratification répartit "
                    "équitablement les facteurs pronostiques importants (site, sexe…). Les tailles de bloc variables empêchent "
                    "l'équipe de deviner le prochain bras."), "learn")
        self.quant.add_result(r, trf("Essai : {0}", self.trial_combo.currentText()))
        if self.show_tab is not None:
            self.show_tab(self.quant)

    def send_to_quant(self):
        if self.settings is None:
            return
        allocated = self.db.get_rct_allocated(self.trial_id)
        if not allocated:
            QMessageBox.information(self, tr("Randomisation"), tr("Aucun participant randomisé pour le moment."))
            return
        blinded = bool(self.settings.get("blinded"))
        arms = self.settings["arms"]
        frame = pd.DataFrame({"participant": [s["participant"] for s in allocated]})
        for st in self.settings.get("strata") or []:
            col = re.sub(r"\W+", "_", st["name"].strip().lower()).strip("_") or "strate"
            frame[col] = [
                json.loads(s["strata_json"] or "{}").get(st["name"], "") for s in allocated]
        arm_col, date_col = ("arm", "randomization_date") if i18n.lang() == "en" else ("bras", "date_randomisation")
        frame[arm_col] = [1 + [a["name"] for a in arms].index(s["arm"]) for s in allocated]
        frame[date_col] = [s["randomized_at"] for s in allocated]
        name = trf("Randomisation – {0}", self.trial_combo.currentText())
        ds = qd.Dataset(frame, name=name)
        ds.var("participant").update({"label": tr("Identifiant du participant"), "measure": "nominal"})
        ds.var(arm_col).update({"label": tr("Bras (code)") if blinded else tr("Bras de randomisation"), "decimals": 0,
                               "measure": "nominal",
                               "values": {str(i + 1): (trf("Code {0}", a["code"]) if blinded else a["name"])
                                          for i, a in enumerate(arms)}})
        ds.var(date_col).update({"label": tr("Date de randomisation"), "measure": "nominal"})
        new_id = self.db.add_quant_dataset(ds.name, *ds.to_json())
        self._log("export_data", "", trf("{0} participant(s){1}", len(allocated), tr(" (codes en aveugle)") if blinded else ""))
        self.refresh_view()
        self.quant.refresh_datasets(new_id)
        self.quant.tabs.setCurrentIndex(0)
        if self.show_tab is not None:
            self.show_tab(self.quant)

    def export_list(self):
        if self.settings is None:
            return
        if QMessageBox.question(self, tr("Exporter la liste d'allocation"),
                                tr("La liste complète révèle les bras à venir : elle doit rester entre les mains de la "
                                   "personne responsable de la randomisation (souvent le ou la statisticien·ne), hors de "
                                   "l'équipe qui recrute. L'export sera consigné dans le journal. Continuer ?")) \
                != QMessageBox.StandardButton.Yes:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter la liste d'allocation"),
                                              f"{self.trial_combo.currentText()}_allocation.csv", tr("CSV (*.csv)"))
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow([tr("Strate"), tr("Rang"), tr("Bloc"), tr("Bras"), tr("Code"), tr("Participant"), tr("Date")])
            for s in self.db.get_rct_slots(self.trial_id):
                w.writerow([s["stratum"], s["seq"], s["block"] or "", s["arm"],
                            rr.arm_by_name(self.settings, s["arm"])["code"], s["participant"] or "", s["randomized_at"] or ""])
        self._log("export_list", "", path)
        self.refresh_view()

    def export_log(self):
        if self.trial_id is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter le journal d'audit"),
                                              f"{self.trial_combo.currentText()}_journal.csv", tr("CSV (*.csv)"))
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow([tr("Date"), tr("Utilisateur"), tr("Action"), tr("Participant"), tr("Détails")])
            for row in self.db.get_rct_log(self.trial_id):
                w.writerow([row["ts"], row["user"], ACTIONS.get(row["action"], row["action"]), row["participant"] or "",
                            row["details"] or ""])
