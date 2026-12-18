"""OgmaLab – accès des assistants IA externes (MCP) : consentement, réglages par projet, journal et suggestions.

L'accès est désactivé par défaut. Il s'active projet par projet, après un écran d'information que l'utilisateur doit
accepter : les données lues par l'assistant quittent l'ordinateur et l'utilisateur est l'unique responsable de la
conformité (protection des données, éthique, consentement des participants, politiques de son établissement).
"""
from i18n import tr, trf  # noqa: E402,F401
import datetime
import json
import os
import shutil
import sys

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QTabWidget, QTableWidget,
    QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)

import mcp_tools
import web_capture

CONSENT_VERSION = "1"
TOKEN_KEY = "mcp/token"
LOG_MAX = 300


def consent_html():
    return tr(
        "<h3>⚠️ Avant d'activer : les données lues par l'assistant quitteront cet ordinateur</h3>"
        "<p>OgmaLab fonctionne hors ligne. Cet accès permet à un assistant IA externe (Claude Desktop ou un autre "
        "logiciel compatible MCP) de <b>lire les données de ce projet</b> que vous autorisez ci-dessous, et de "
        "lancer les statistiques d'OgmaLab.</p>"
        "<ul>"
        "<li>Tout ce que l'assistant lit (textes, extraits, noms des documents et des thèmes, résultats "
        "statistiques, références) est <b>envoyé aux serveurs du fournisseur de l'IA</b>, hors de votre "
        "ordinateur et parfois dans un autre pays, et traité selon ses conditions d'utilisation et sa politique de "
        "confidentialité. OgmaLab ne contrôle pas ce traitement.</li>"
        "<li><b>Vous êtes l'unique responsable de la conformité de ce partage</b> : lois sur la protection des "
        "renseignements personnels et des données (par exemple RGPD, Loi 25 au Québec, LPRPDE, HIPAA), certificat "
        "d'éthique et protocole approuvé, formulaires de consentement des participants, ententes de "
        "confidentialité, politiques de votre établissement, de vos partenaires et de vos bailleurs de fonds.</li>"
        "<li>Avant d'activer, vérifiez que le protocole et le consentement des participants autorisent le transfert "
        "de leurs données à un service d'IA externe. Privilégiez des données <b>anonymisées ou "
        "dépersonnalisées</b>, et ne partagez que les catégories et les documents nécessaires. Les noms des "
        "documents eux-mêmes peuvent identifier des personnes.</li>"
        "<li>L'assistant ne peut rien modifier : ses suggestions de codage n'entrent dans le projet que si vous les "
        "acceptez une par une. Chaque accès est noté dans le journal ci-dessous.</li>"
        "<li>OgmaLab est fourni « tel quel » (licence MIT), sans garantie. Ses auteurs ne sont pas responsables de "
        "l'usage que vous faites de cet accès, ni des traitements effectués par des services tiers.</li>"
        "</ul>"
        "<p>Pour une analyse entièrement hors ligne, utilisez plutôt l'<b>assistant Ollama</b> intégré.</p>")


def consent_checkbox_text():
    return tr("J'ai lu ces informations. J'assume l'entière responsabilité de la conformité légale, éthique et "
              "contractuelle de ce partage, et je confirme disposer des autorisations nécessaires pour ce projet.")


# ---------------------------------------------------------------------- réglages persistants
def global_token(create=True):
    s = QSettings("OgmaLab", "OgmaLab")
    token = s.value(TOKEN_KEY, "")
    if not token and create:
        token = web_capture.new_token()
        s.setValue(TOKEN_KEY, token)
    return token or ""


def reset_token():
    token = web_capture.new_token()
    QSettings("OgmaLab", "OgmaLab").setValue(TOKEN_KEY, token)
    return token


def load_project_config(db):
    """État MCP enregistré dans le projet : activé, permissions, documents exclus, consentement."""
    def js(key, default):
        try:
            return json.loads(db.get_metadata(key) or "null") or default
        except ValueError:
            return default
    perms = dict(mcp_tools.DEFAULT_PERMS)
    perms.update({k: bool(v) for k, v in js("mcp_perms", {}).items() if k in perms})
    consent = js("mcp_consent", {})
    enabled = db.get_metadata("mcp_enabled") == "1" and consent.get("version") == CONSENT_VERSION
    return {"enabled": enabled, "perms": perms, "excluded": [int(x) for x in js("mcp_excluded", [])],
            "consent": consent}


def save_project_config(db, enabled, perms, excluded, consent=None):
    db.set_metadata("mcp_enabled", "1" if enabled else "0")
    db.set_metadata("mcp_perms", json.dumps(perms))
    db.set_metadata("mcp_excluded", json.dumps(sorted(int(x) for x in excluded)))
    if consent is not None:
        db.set_metadata("mcp_consent", json.dumps(consent, ensure_ascii=False))


def append_log(db, entry):
    try:
        log = json.loads(db.get_metadata("mcp_log") or "[]")
    except ValueError:
        log = []
    log.append(entry)
    db.set_metadata("mcp_log", json.dumps(log[-LOG_MAX:], ensure_ascii=False))


def read_log(db):
    try:
        return json.loads(db.get_metadata("mcp_log") or "[]")
    except ValueError:
        return []


# ---------------------------------------------------------------------- configuration du client
def bridge_command():
    """Commande qui lance la passerelle : exécutable livré avec OgmaLab, sinon Python + ogmalab_mcp.py."""
    if getattr(sys, "frozen", False):
        exe = os.path.join(os.path.dirname(sys.executable), "ogmalab-mcp.exe")
        return exe, []
    python = sys.executable
    if os.path.basename(python).lower() == "pythonw.exe":
        python = os.path.join(os.path.dirname(python), "python.exe")
    return python, [os.path.join(os.path.dirname(os.path.abspath(__file__)), "ogmalab_mcp.py")]


def client_config(token, url="http://127.0.0.1:8000"):
    cmd, args = bridge_command()
    return {"mcpServers": {"ogmalab": {"command": cmd, "args": args,
                                       "env": {"OGMALAB_MCP_TOKEN": token, "OGMALAB_URL": url}}}}


def claude_desktop_config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    elif not sys.platform.startswith("win"):
        base = os.path.expanduser("~/.config")
    return os.path.join(base, "Claude", "claude_desktop_config.json")


def merge_into_claude_desktop(token):
    """Ajoute (ou met à jour) l'entrée « ogmalab » dans la configuration de Claude Desktop, avec une copie de
    sauvegarde. Retourne le chemin du fichier."""
    path = claude_desktop_config_path()
    data = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            text = fh.read().strip()
        if text:
            data = json.loads(text)          # ValueError si le fichier est invalide : signalé à l'utilisateur
        shutil.copyfile(path, path + ".bak-ogmalab")
    data.setdefault("mcpServers", {})["ogmalab"] = client_config(token)["mcpServers"]["ogmalab"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    return path


# ---------------------------------------------------------------------- fenêtre des réglages
class McpSettingsDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main, self.db = main, main.db
        self.setWindowTitle(tr("Assistant IA externe (MCP)"))
        self.resize(820, 760)
        cfg = load_project_config(self.db)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)

        # -- onglet 1 : consentement et activation
        page = QWidget()
        pl = QVBoxLayout(page)
        info = QTextBrowser()
        info.setHtml(consent_html())
        info.setMinimumHeight(300)
        pl.addWidget(info, 2)
        statement = QLabel("<b>" + consent_checkbox_text() + "</b>")
        statement.setWordWrap(True)
        pl.addWidget(statement)
        self.consent = QCheckBox(tr("Je confirme et j'accepte"))
        self.consent.setChecked(cfg["enabled"])
        pl.addWidget(self.consent)
        self.state = QLabel()
        self.state.setWordWrap(True)
        pl.addWidget(self.state)
        row = QHBoxLayout()
        self.btn_on = QPushButton(tr("✅ Activer l'accès pour ce projet"))
        self.btn_on.clicked.connect(self.enable)
        self.btn_off = QPushButton(tr("⛔ Désactiver l'accès"))
        self.btn_off.clicked.connect(self.disable)
        row.addWidget(self.btn_on)
        row.addWidget(self.btn_off)
        row.addStretch(1)
        pl.addLayout(row)
        self.consent.toggled.connect(self._update_state)
        tabs.addTab(page, tr("1. Information et activation"))

        # -- onglet 2 : ce qui est partagé
        page = QWidget()
        pl = QVBoxLayout(page)
        box = QGroupBox(tr("Catégories de données accessibles"))
        bl = QVBoxLayout(box)
        self.perm_boxes = {}
        for key, label in mcp_tools.PERMISSIONS.items():
            cb = QCheckBox(label)
            cb.setChecked(cfg["perms"].get(key, False))
            cb.toggled.connect(self._save_perms)
            bl.addWidget(cb)
            self.perm_boxes[key] = cb
        pl.addWidget(box)
        pl.addWidget(QLabel(tr("Documents partagés (décochez ceux que l'assistant ne doit pas voir) :")))
        self.doc_list = QListWidget()
        for d in self.db.get_documents():
            it = QListWidgetItem(d["name"])
            it.setData(Qt.UserRole, d["id"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked if d["id"] in cfg["excluded"] else Qt.Checked)
            self.doc_list.addItem(it)
        self.doc_list.itemChanged.connect(self._save_perms)
        pl.addWidget(self.doc_list, 1)
        tabs.addTab(page, tr("2. Données partagées"))

        # -- onglet 3 : connexion du logiciel d'IA
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.addWidget(QLabel(tr(
            "<b>Claude Desktop</b> : cliquez sur « Ajouter à Claude Desktop », puis redémarrez Claude Desktop. "
            "<br><b>Autre logiciel compatible MCP</b> : copiez la configuration ci-dessous dans ses réglages "
            "(serveur « stdio »).<br>OgmaLab doit rester ouvert, sur ce projet, pendant que l'assistant travaille.")))
        self.config_view = QPlainTextEdit()
        self.config_view.setReadOnly(True)
        pl.addWidget(self.config_view, 1)
        row = QHBoxLayout()
        b_claude = QPushButton(tr("➕ Ajouter à Claude Desktop"))
        b_claude.clicked.connect(self.add_to_claude)
        b_copy = QPushButton(tr("📋 Copier la configuration"))
        b_copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.config_view.toPlainText()))
        b_token = QPushButton(tr("🔑 Changer le jeton"))
        b_token.setToolTip(tr("Les logiciels configurés avec l'ancien jeton n'auront plus accès"))
        b_token.clicked.connect(self.new_token)
        for b in (b_claude, b_copy, b_token):
            row.addWidget(b)
        row.addStretch(1)
        pl.addLayout(row)
        tabs.addTab(page, tr("3. Connecter un logiciel d'IA"))

        # -- onglet 4 : journal
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.addWidget(QLabel(tr("Chaque demande de l'assistant est notée ici (les 300 dernières, enregistrées dans "
                               "le projet).")))
        self.log_table = QTableWidget(0, 3)
        self.log_table.setHorizontalHeaderLabels([tr("Date"), tr("Outil"), tr("Paramètres")])
        self.log_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.log_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        pl.addWidget(self.log_table, 1)
        tabs.addTab(page, tr("4. Journal des accès"))

        close = QPushButton(tr("Fermer"))
        close.clicked.connect(self.accept)
        lay.addWidget(close, 0, Qt.AlignRight)
        self._refresh_config()
        self.refresh_log()
        self._update_state()

    # ---------------------------------------------------------------- état
    def _cfg(self):
        return load_project_config(self.db)

    def _update_state(self):
        cfg = self._cfg()
        on = cfg["enabled"]
        self.btn_on.setEnabled(self.consent.isChecked() and not on)
        self.btn_off.setEnabled(on)
        if on:
            self.state.setText(trf("🟢 Accès activé pour ce projet (consentement donné le {0}).",
                                   cfg["consent"].get("at", "?")))
        else:
            self.state.setText(tr("⚪ Accès désactivé : aucun assistant externe ne peut lire ce projet."))

    def _perms_from_ui(self):
        perms = {k: cb.isChecked() for k, cb in self.perm_boxes.items()}
        excluded = [self.doc_list.item(i).data(Qt.UserRole) for i in range(self.doc_list.count())
                    if self.doc_list.item(i).checkState() != Qt.Checked]
        return perms, excluded

    def _save_perms(self, *_):
        cfg = self._cfg()
        perms, excluded = self._perms_from_ui()
        save_project_config(self.db, cfg["enabled"], perms, excluded)
        self.main.apply_mcp_config()

    def enable(self):
        if not self.consent.isChecked():
            return
        perms, excluded = self._perms_from_ui()
        consent = {"version": CONSENT_VERSION,
                   "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
        save_project_config(self.db, True, perms, excluded, consent)
        global_token()
        self.main.apply_mcp_config()
        append_log(self.db, {"at": consent["at"], "tool": tr("(accès activé)"), "args": "", "error": False})
        self.refresh_log()
        self._refresh_config()
        self._update_state()

    def disable(self):
        cfg = self._cfg()
        save_project_config(self.db, False, cfg["perms"], cfg["excluded"])
        self.consent.setChecked(False)
        self.main.apply_mcp_config()
        append_log(self.db, {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                             "tool": tr("(accès désactivé)"), "args": "", "error": False})
        self.refresh_log()
        self._update_state()

    # ---------------------------------------------------------------- configuration du client
    def _refresh_config(self):
        self.config_view.setPlainText(json.dumps(client_config(global_token()), indent=2, ensure_ascii=False))

    def new_token(self):
        if QMessageBox.question(self, self.windowTitle(), tr("Créer un nouveau jeton ? Il faudra mettre à jour la "
                                                             "configuration du logiciel d'IA.")
                                ) != QMessageBox.StandardButton.Yes:
            return
        reset_token()
        self.main.apply_mcp_config()
        self._refresh_config()

    def add_to_claude(self):
        try:
            path = merge_into_claude_desktop(global_token())
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, self.windowTitle(),
                                trf("Impossible de modifier la configuration de Claude Desktop : {0}\n\nCopiez la "
                                    "configuration et ajoutez-la à la main.", exc))
            return
        QMessageBox.information(self, self.windowTitle(), trf(
            "OgmaLab a été ajouté à Claude Desktop ({0}). Redémarrez Claude Desktop pour voir les outils "
            "OgmaLab.", path))
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))

    # ---------------------------------------------------------------- journal
    def refresh_log(self):
        log = list(reversed(read_log(self.db)))
        self.log_table.setRowCount(len(log))
        for i, e in enumerate(log):
            for j, v in enumerate((e.get("at", ""), ("⚠️ " if e.get("error") else "") + e.get("tool", ""),
                                   e.get("args", ""))):
                self.log_table.setItem(i, j, QTableWidgetItem(v))
        self.log_table.resizeColumnToContents(0)
        self.log_table.resizeColumnToContents(1)


# ---------------------------------------------------------------------- suggestions de codage
class SuggestionsDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle(tr("Suggestions de codage de l'assistant IA"))
        self.resize(760, 560)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Rien n'est codé sans votre accord. Lisez chaque suggestion et acceptez-la ou "
                                "refusez-la.")))
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        lay.addWidget(self.scroll, 1)
        row = QHBoxLayout()
        b_all = QPushButton(tr("✅ Tout accepter"))
        b_all.clicked.connect(self.accept_all)
        b_none = QPushButton(tr("✖ Tout refuser"))
        b_none.clicked.connect(self.reject_all)
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.close)
        row.addWidget(b_all)
        row.addWidget(b_none)
        row.addStretch(1)
        row.addWidget(b_close)
        lay.addLayout(row)
        self.refresh()

    def refresh(self):
        host = QWidget()
        vl = QVBoxLayout(host)
        items = self.main.mcp_suggestions
        if not items:
            vl.addWidget(QLabel(tr("<i>Aucune suggestion en attente.</i>")))
        for i, s in enumerate(items):
            box = QGroupBox(trf("{0} → {1}", s["doc_name"], s["theme"]))
            bl = QVBoxLayout(box)
            ex = QLabel(f"« {s['excerpt']} »")
            ex.setWordWrap(True)
            ex.setTextInteractionFlags(Qt.TextSelectableByMouse)
            bl.addWidget(ex)
            if s.get("rationale"):
                why = QLabel(trf("<i>Justification de l'assistant : {0}</i>", s["rationale"]))
                why.setWordWrap(True)
                bl.addWidget(why)
            row = QHBoxLayout()
            ok = QPushButton(tr("✅ Accepter"))
            ok.clicked.connect(lambda _=False, k=i: self.decide(k, True))
            no = QPushButton(tr("✖ Refuser"))
            no.clicked.connect(lambda _=False, k=i: self.decide(k, False))
            see = QPushButton(tr("👁 Voir dans le document"))
            see.clicked.connect(lambda _=False, k=i: self.main.show_mcp_suggestion(self.main.mcp_suggestions[k]))
            for b in (ok, no, see):
                row.addWidget(b)
            row.addStretch(1)
            bl.addLayout(row)
            vl.addWidget(box)
        vl.addStretch(1)
        self.scroll.setWidget(host)

    def decide(self, index, accept):
        if 0 <= index < len(self.main.mcp_suggestions):
            s = self.main.mcp_suggestions.pop(index)
            if accept:
                self.main.apply_mcp_suggestion(s)
            self.main.update_mcp_indicator()
        self.refresh()

    def accept_all(self):
        while self.main.mcp_suggestions:
            self.main.apply_mcp_suggestion(self.main.mcp_suggestions.pop(0))
        self.main.update_mcp_indicator()
        self.refresh()

    def reject_all(self):
        self.main.mcp_suggestions.clear()
        self.main.update_mcp_indicator()
        self.refresh()
