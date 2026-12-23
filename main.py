"""OgmaLab – point d'entrée."""
from i18n import tr  # noqa: E402
import ctypes
import logging
import os
import sys

# Identité Windows distincte (icône correcte dans la barre des tâches).
if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OgmaLab.QualitativeAnalysis.1")
    except (AttributeError, OSError) as exc:     # seule conséquence : icône générique dans la barre des tâches
        print(f"OgmaLab : identité Windows non définie ({exc})", file=sys.stderr)

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout

import theme
from db_manager import ProjectTooNewError
from main_window import MainWindow
from tutorial import TutorialSettings, create_practice_project
from tutorial_ui import LevelDialog


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


class WelcomeDialog(QDialog):
    """Ouvrir un projet .qntq ou en créer un nouveau (interface unique : qualitatif + quantitatif)."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("OgmaLab – Bienvenue"))
        self.setMinimumWidth(380)
        self.action = None        # "open", "new" ou "tutorial"
        lay = QVBoxLayout(self)
        title = QLabel(tr("<h2>OgmaLab</h2><p>Analyse de données qualitatives, multimédias et quantitatives</p>"))
        title.setAlignment(Qt.AlignHCenter)
        lay.addWidget(title)
        b_open = QPushButton(tr("📂 Ouvrir un projet existant (.qntq)"))
        b_open.clicked.connect(lambda: self._choose("open"))
        lay.addWidget(b_open)
        b_new = QPushButton(tr("🆕 Nouveau projet"))
        b_new.clicked.connect(lambda: self._choose("new"))
        lay.addWidget(b_new)
        b_tut = QPushButton(tr("🎓 Tutoriel (projet d'entraînement)"))
        b_tut.clicked.connect(lambda: self._choose("tutorial"))
        lay.addWidget(b_tut)

    def _choose(self, action):
        self.action = action
        self.accept()


def pick_project():
    """Boucle d'accueil ; retourne (chemin, démarrer_tutoriel) ou None si l'utilisateur quitte."""
    while True:
        dlg = WelcomeDialog()
        if dlg.exec() != QDialog.Accepted:
            return None
        if dlg.action == "tutorial":
            path = ask_practice_path()
            if path:
                return path, True
        elif dlg.action == "open":
            path, _ = QFileDialog.getOpenFileName(None, tr("Ouvrir un projet"), "", tr("Projet OgmaLab (*.qntq)"))
            if path:
                return path, False
        else:
            path, _ = QFileDialog.getSaveFileName(None, tr("Nouveau projet"), tr("projet.qntq"),
                                                  tr("Projet OgmaLab (*.qntq)"))
            if path:
                if not path.lower().endswith(".qntq"):
                    path += ".qntq"
                if os.path.exists(path):          # l'écrasement a été confirmé par la boîte de dialogue
                    os.remove(path)
                return path, False


def ask_practice_path():
    """Choisit l'emplacement du projet d'entraînement et le crée ; retourne son chemin ou None."""
    default = os.path.join(os.path.expanduser("~"), "Documents", "OgmaLab_entrainement.qntq")
    path, _ = QFileDialog.getSaveFileName(None, tr("Créer le projet d'entraînement"), default, tr("Projet OgmaLab (*.qntq)"))
    if not path:
        return None
    if not path.lower().endswith(".qntq"):
        path += ".qntq"
    return create_practice_project(path)


def self_check(report):
    """Vérifie que les composants livrés avec l'application se chargent (« OgmaLab.exe --verifier rapport.txt »)."""
    import tempfile

    import anonymize
    import face_blur
    import reports

    def names(lang, text, expected):
        found = anonymize.detect([text], lang)
        if (anonymize.PERSON, expected) not in found:
            raise RuntimeError(f"{expected} : {found}")

    def key():
        path = os.path.join(folder, "k.ogmakey")
        anonymize.save_key(path, "mot de passe", [anonymize.Term("Zoé", replacement="P1")], "p", "d")
        if anonymize.open_key(path, "mot de passe")["terms"][0]["text"] != "Zoé":
            raise RuntimeError("clé illisible")

    def video():
        path = os.path.join(folder, "v.mp4")
        writer = face_blur._Writer(path, 25, 64, 64, [])
        for _ in range(5):
            writer.write(face_blur.np.zeros((64, 64, 3), "uint8"))
        writer.finish()
        info, _zones = face_blur.detect(path, os.path.join(folder, "t.mp4"))
        if info["frames"] != 5:
            raise RuntimeError(info)

    def report_file(kind):
        path = os.path.join(folder, "r." + kind)
        reports.SAVERS[kind]([("title", "T", []), ("table", "1", "t", ["a", "b"], [["c", "d"]], ["n"])], path)

    checks = {"noms fr": lambda: names("fr", "Hier, j'ai parlé avec Sophie Gagnon dans la cuisine.", "Sophie Gagnon"),
              "noms en": lambda: names("en", "Yesterday I talked with Sarah Connor in the kitchen.", "Sarah Connor"),
              "clé": key, "visages": video, "docx": lambda: report_file("docx"), "pdf": lambda: report_file("pdf"),
              "html": lambda: report_file("html")}
    lines = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, check in checks.items():
            try:
                check()
                lines.append(f"OK {name}")
            except Exception as exc:              # le rapport nomme chaque composant en défaut
                lines.append(f"ÉCHEC {name} : {type(exc).__name__} : {exc}")
    with open(report, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return 0 if all(line.startswith("OK") for line in lines) else 1


def main():
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s OgmaLab %(levelname)s : %(message)s")
    app = QApplication(sys.argv)
    app.setApplicationName("OgmaLab")
    if len(sys.argv) == 3 and sys.argv[1] == "--verifier":
        return self_check(sys.argv[2])
    theme.apply_theme(app, theme.saved_theme())
    icon_file = resource_path(os.path.join("Assets", "icon256.png"))
    if os.path.exists(icon_file):
        app.setWindowIcon(QIcon(icon_file))

    # Un chemin .qntq passé en argument (double-clic, raccourci) ouvre directement le projet.
    arg = next((a for a in sys.argv[1:] if a.lower().endswith(".qntq") and os.path.exists(a)), None)
    start_tutorial = False
    settings = TutorialSettings()
    path = None
    if not settings.first_run_done:
        # Premier lancement : choix du niveau et proposition du tutoriel (rouvrable ensuite avec F1 / menu Aide).
        dlg = LevelDialog(settings.level, first_run=True)
        dlg.exec()
        settings.level = dlg.level()
        settings.mark_first_run_done()
        if dlg.start_tutorial:
            path = ask_practice_path()
            start_tutorial = path is not None
    if path is None:
        if arg:
            path = arg
        else:
            choice = pick_project()
            if choice is None:
                return 0
            path, start_tutorial = choice
    # Interface unique : tout projet (y compris les anciens « Qualitatif » / « Quantitatif ») est ouvert
    # dans la fenêtre complète, qui regroupe les outils qualitatifs, multimédias et quantitatifs.
    try:
        win = MainWindow(path, start_tutorial=start_tutorial)
    except ProjectTooNewError as exc:
        QMessageBox.warning(None, tr("Ouvrir un projet"), str(exc))
        return 1
    if os.path.exists(icon_file):
        win.setWindowIcon(QIcon(icon_file))
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
