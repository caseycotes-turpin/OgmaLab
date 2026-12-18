"""OgmaLab – fenêtre « Connecter le navigateur » : installation de l'extension et appairage par code."""
from i18n import tr, trf  # noqa: E402,F401
import os
import sys

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTextBrowser,
                               QVBoxLayout)

SETTINGS_KEY = "connector/tokens"


def connector_folder():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "browser_connector")


def saved_tokens():
    value = QSettings("OgmaLab", "OgmaLab").value(SETTINGS_KEY, [])
    if isinstance(value, str):
        value = [value]
    return [t for t in (value or []) if t]


def save_tokens(tokens):
    QSettings("OgmaLab", "OgmaLab").setValue(SETTINGS_KEY, list(tokens))


class ConnectorDialog(QDialog):
    def __init__(self, server, parent=None):
        super().__init__(parent)
        self.server = server
        self.setWindowTitle(tr("Connecter le navigateur"))
        self.resize(620, 560)
        lay = QVBoxLayout(self)
        info = QTextBrowser()
        info.setOpenExternalLinks(False)
        info.setHtml(tr(
            "<h3>🌐 Ajouter des articles depuis le navigateur</h3>"
            "<p>L'extension OgmaLab pour Chrome ou Edge ajoute un bouton à la barre d'outils. Sur la page d'un "
            "article (revue, PubMed, Google Scholar, arXiv…), un clic lit le titre, les auteurs, la revue, "
            "l'année et le DOI, puis les envoie à OgmaLab, avec le PDF si votre navigateur y a accès.</p>"
            "<p><b>Installation (une seule fois)</b></p><ol>"
            "<li>Dans Chrome, ouvrez <code>chrome://extensions</code> (Edge : <code>edge://extensions</code>).</li>"
            "<li>Activez le <b>mode développeur</b> (en haut à droite).</li>"
            "<li>Cliquez sur <b>Charger l'extension non empaquetée</b> et choisissez le dossier "
            "<code>browser_connector</code> (bouton ci-dessous).</li>"
            "<li>Épinglez l'icône OgmaLab dans la barre d'outils.</li></ol>"
            "<p><b>Appairage</b> : cliquez sur l'icône OgmaLab dans le navigateur et saisissez le code ci-dessous. "
            "Le code est valable 10 minutes. OgmaLab doit être ouvert pour recevoir les articles.</p>"
            "<p><i>Tout reste sur cet ordinateur : l'extension ne parle qu'à OgmaLab (127.0.0.1), et seul un "
            "navigateur appairé peut ajouter des références.</i></p>"))
        lay.addWidget(info, 1)

        row = QHBoxLayout()
        b_folder = QPushButton(tr("📂 Ouvrir le dossier de l'extension"))
        b_folder.clicked.connect(self.open_folder)
        b_copy = QPushButton(tr("📋 Copier chrome://extensions"))
        b_copy.clicked.connect(lambda: QGuiApplication.clipboard().setText("chrome://extensions"))
        row.addWidget(b_folder)
        row.addWidget(b_copy)
        row.addStretch(1)
        lay.addLayout(row)

        self.code_label = QLabel()
        f = QFont()
        f.setPointSize(26)
        f.setBold(True)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 6)
        self.code_label.setFont(f)
        self.code_label.setAlignment(Qt.AlignCenter)
        self.code_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.code_label)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.status)

        row2 = QHBoxLayout()
        b_new = QPushButton(tr("🔄 Nouveau code"))
        b_new.clicked.connect(self.new_code)
        self.b_revoke = QPushButton(tr("🚫 Déconnecter les navigateurs appairés"))
        self.b_revoke.clicked.connect(self.revoke)
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.close)
        row2.addWidget(b_new)
        row2.addWidget(self.b_revoke)
        row2.addStretch(1)
        row2.addWidget(b_close)
        lay.addLayout(row2)

        self._paired_conn = self.server.paired.connect(self._on_paired)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self.new_code()

    def _paired_text(self):
        n = len(saved_tokens())
        return trf("Navigateurs appairés : {0}", n) if n else tr("Aucun navigateur appairé pour l'instant.")

    def new_code(self):
        if not self.server.isRunning():
            self.code_label.setText("— — —")
            self.status.setText(tr("Le serveur local d'OgmaLab n'est pas démarré (port 8000 occupé ?)."))
            return
        code = self.server.start_pairing()
        self.code_label.setText(f"{code[:3]} {code[3:]}")
        self.status.setText(self._paired_text())

    def _tick(self):
        if not self.server.pairing_active() and self.code_label.text() not in ("✅", "— — —"):
            self.code_label.setText("— — —")
            self.status.setText(tr("Code expiré ou trop d'essais : cliquez sur « Nouveau code ».") + "  "
                                + self._paired_text())

    def _on_paired(self, _token):
        self.code_label.setText("✅")
        self.status.setText(tr("Navigateur appairé ! Vous pouvez fermer cette fenêtre.") + "  "
                            + self._paired_text())

    def open_folder(self):
        folder = connector_folder()
        if not os.path.isdir(folder):
            QMessageBox.warning(self, self.windowTitle(), trf("Dossier introuvable : {0}", folder))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def revoke(self):
        if QMessageBox.question(self, self.windowTitle(),
                                tr("Déconnecter tous les navigateurs appairés ? Il faudra refaire l'appairage.")
                                ) != QMessageBox.StandardButton.Yes:
            return
        save_tokens([])
        self.server.tokens = []
        self.status.setText(self._paired_text())

    def closeEvent(self, e):
        self.timer.stop()
        self.server.stop_pairing()
        if self._paired_conn is not None:
            QObject.disconnect(self._paired_conn)
            self._paired_conn = None
        super().closeEvent(e)
