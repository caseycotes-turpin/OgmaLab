"""OgmaLab – fenêtre principale : docks, onglets et logique métier."""
from i18n import tr, trf  # noqa: E402,F401
import html
import json
import os
import re
import sqlite3

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from PySide6.QtCore import QRegularExpression, Qt, QUrl
from PySide6.QtGui import (
    QActionGroup,
    QAction, QBrush, QColor, QIcon, QKeySequence, QPixmap, QShortcut, QTextCharFormat, QTextCursor,
)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QComboBox, QDockWidget, QFileDialog, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QProgressDialog,
    QDialog, QPushButton, QSlider, QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser, QTextEdit, QVBoxLayout,
    QWidget,
)

from db_manager import DatabaseManager, format_citation
from ui_components import AnnotationDialog, ProjectTreeWidget, ThemeSummaryDialog, VideoDrawView, mmss
from workers import APIServerWorker, AIWorker, CrossrefWorker, TranscribeWorker, UpdateCheckerWorker
from quant_window import QuantWorkspace
from eeg_window import EEGWorkspace
from eye_window import EyeWorkspace
from rct_window import RandomizationWorkspace
from tutorial import TRACKS, TutorialSettings
from tutorial import create_practice_project as make_practice_project
from tutorial_ui import HelpProvider, LearningPanel, LevelDialog, TestChooserDialog, TutorDialog, TutorService
import i18n
import theme

_OPEN_WINDOWS = []                      # fenêtres ouvertes depuis une autre (projet d'entraînement)

DOI_REGEX = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)\b", re.I)
IMPORT_FILTER = (tr("Documents et médias (*.docx *.pdf *.txt *.mp4 *.avi *.mov *.mp3 *.wav *.m4a *.aac);;Tous les fichiers (*)"))
VIDEO_EXT = {".mp4", ".avi", ".mov"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac"}
TAB_TEXT, TAB_MEDIA, TAB_QUERY, TAB_VIZ, TAB_BIB = range(5)


def clean_format() -> QTextCharFormat:
    """Format à fond transparent (anti « pinceau collant » de Qt)."""
    fmt = QTextCharFormat()
    fmt.setBackground(QBrush(Qt.GlobalColor.transparent))
    return fmt


class MainWindow(QMainWindow):
    def __init__(self, db_path, parent=None, start_tutorial=False):
        super().__init__(parent)
        self.db_path = db_path
        self.db = DatabaseManager(db_path)
        self.active_workers = []           # protège les QThread du Garbage Collector
        self.api_worker = None
        self.current_doc_id = None
        self.current_doc_kind = None       # "text" | "media"
        self.current_memo_id = None
        self.quant_workspace = None        # onglet « Données quantitatives »
        self._notes_cache = []
        self._shown_note_id = None
        self._pending_seek = None

        self.setWindowTitle(trf("OgmaLab – {0}", os.path.basename(db_path)))
        self.resize(1450, 880)

        self._build_central()
        self.quant_workspace = QuantWorkspace(self.db, self)
        self.tabs.addTab(self.quant_workspace, tr("📈 Données quantitatives"))
        self.eeg_workspace = EEGWorkspace(self.db, self.quant_workspace, self)
        self.eeg_workspace.show_tab = self.tabs.setCurrentWidget
        self.tabs.addTab(self.eeg_workspace, tr("🧠 EEG"))
        self.eye_workspace = EyeWorkspace(self.db, self.quant_workspace, self)
        self.eye_workspace.show_tab = self.tabs.setCurrentWidget
        self.tabs.addTab(self.eye_workspace, tr("👁 Oculométrie"))
        self.rct_workspace = RandomizationWorkspace(self.db, self.quant_workspace, self)
        self.rct_workspace.show_tab = self.tabs.setCurrentWidget
        self.tabs.addTab(self.rct_workspace, tr("🎲 Randomisation"))
        self._build_docks()
        self._build_menu()
        self._build_tutorial()
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.code_selection)
        QShortcut(QKeySequence("F1"), self, activated=self.toggle_learning)

        self.refresh_all()
        self._start_api_server()
        self._start_update_check()
        if start_tutorial:
            self.show_learning()
            if self.learning.lessons:
                self.learning.open_lesson(self.learning.lessons[0].id)

    # ================================================================== construction UI
    def _build_central(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.tabs.addTab(self._build_text_tab(), tr("📝 Texte"))
        self.tabs.addTab(self._build_media_tab(), tr("🎬 Multimédia"))
        self.tabs.addTab(self._build_query_tab(), tr("🔎 Requêtes"))
        self.tabs.addTab(self._build_viz_tab(), tr("📊 Visualisations"))
        self.tabs.addTab(self._build_bib_tab(), tr("📚 Bibliographie"))
        self.tabs.currentChanged.connect(self._on_tab_changed)

    # ---- Onglet 1 : texte
    def _build_text_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        bar = QHBoxLayout()
        b_import = self.btn_import = QPushButton(tr("📥 Importer…"))
        b_import.clicked.connect(self.import_files)
        b_code = self.btn_code = QPushButton(tr("🏷️ Coder la sélection (Ctrl+K)"))
        b_code.clicked.connect(self.code_selection)
        self.doc_label = QLabel(tr("Aucun document ouvert"))
        bar.addWidget(b_import)
        bar.addWidget(b_code)
        bar.addWidget(self.doc_label, 1)
        self.editor = QTextEdit()
        self.editor.setReadOnly(True)
        self.editor.setUndoRedoEnabled(False)
        lay.addLayout(bar)
        lay.addWidget(self.editor)
        return w

    # ---- Onglet 2 : multimédia
    def _build_media_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.video_view = VideoDrawView()
        self.video_view.drawingFinished.connect(self.on_drawing_finished)
        lay.addWidget(self.video_view, 1)

        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_out)
        self.player.setVideoOutput(self.video_view.video_item)
        self.player.positionChanged.connect(self.update_slider)
        self.player.durationChanged.connect(lambda d: self.slider.setRange(0, d))
        self.player.playbackStateChanged.connect(self._on_playback_state)
        self.player.mediaStatusChanged.connect(self._on_media_status)

        ctrl = QHBoxLayout()
        self.btn_play = QPushButton("▶️")
        self.btn_play.clicked.connect(self.toggle_play)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.sliderMoved.connect(self.player.setPosition)
        self.time_label = QLabel("00:00")
        self.btn_draw = QPushButton(tr("🖍️ Dessin"))
        self.btn_draw.setCheckable(True)
        self.btn_draw.toggled.connect(self.toggle_drawing)
        btn_color = QPushButton(tr("🎨 Couleur"))
        btn_color.clicked.connect(self.pick_color)
        btn_note = QPushButton(tr("🔖 Annoter ce moment"))
        btn_note.clicked.connect(self.add_media_note)
        for x in (self.btn_play, self.slider, self.time_label, self.btn_draw, btn_color, btn_note):
            ctrl.addWidget(x, 1 if x is self.slider else 0)
        lay.addLayout(ctrl)

        self.notes_list = QListWidget()
        self.notes_list.setMaximumHeight(170)
        self.notes_list.itemDoubleClicked.connect(self.jump_to_media_note)
        lay.addWidget(self.notes_list)
        return w

    # ---- Onglet 3 : requêtes
    def _build_query_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)

        lay.addWidget(QLabel(tr("<b>Auto-codage lexical</b> : coder chaque paragraphe contenant un mot/expression")))
        row = QHBoxLayout()
        self.q_word = QLineEdit()
        self.q_word.setPlaceholderText(tr("Mot ou expression…"))
        self.q_theme = QComboBox()
        self.q_theme.setEditable(True)
        b = QPushButton(tr("Lancer l'auto-codage"))
        b.clicked.connect(self.run_lexical_autocode)
        row.addWidget(self.q_word, 2)
        row.addWidget(QLabel(tr("→ Thème :")))
        row.addWidget(self.q_theme, 2)
        row.addWidget(b)
        lay.addLayout(row)

        lay.addWidget(QLabel(tr("<b>Co-occurrences</b> : documents contenant les thèmes A et B")))
        row2 = QHBoxLayout()
        self.q_a, self.q_b = QComboBox(), QComboBox()
        b2 = QPushButton(tr("Chercher"))
        b2.clicked.connect(self.run_cooccurrence)
        row2.addWidget(QLabel("A :"))
        row2.addWidget(self.q_a, 1)
        row2.addWidget(QLabel("B :"))
        row2.addWidget(self.q_b, 1)
        row2.addWidget(b2)
        lay.addLayout(row2)

        self.q_result = QTextBrowser()
        lay.addWidget(self.q_result, 1)
        return w

    # ---- Onglet 4 : visualisations
    def _build_viz_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        b = QPushButton(tr("🔄 Actualiser la matrice de co-occurrence"))
        b.clicked.connect(self.refresh_heatmap)
        self.heatmap = QTableWidget()
        self.heatmap.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(b)
        lay.addWidget(self.heatmap, 1)
        return w

    # ---- Onglet 5 : bibliographie
    def _build_bib_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.bib_table = QTableWidget(0, 6)
        self.bib_table.setHorizontalHeaderLabels([tr("ID"), tr("Clé (Zotero)"), tr("Auteurs"), tr("Année"), tr("Titre"), tr("Source")])
        self.bib_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.bib_table.horizontalHeader().setStretchLastSection(True)
        self.bib_table.itemChanged.connect(self._on_bib_changed)
        lay.addWidget(self.bib_table, 2)
        row = QHBoxLayout()
        self.bib_style = QComboBox()
        self.bib_style.addItems([tr("APA 7e"), tr("IEEE")])
        self.bib_style.currentTextChanged.connect(lambda _: self.refresh_bib_preview())
        b = QPushButton(tr("📄 Exporter en .docx"))
        b.clicked.connect(self.export_bibliography)
        row.addWidget(QLabel(tr("Style :")))
        row.addWidget(self.bib_style)
        row.addStretch()
        row.addWidget(b)
        lay.addLayout(row)
        self.bib_preview = QTextBrowser()
        lay.addWidget(self.bib_preview, 2)
        return w

    # ---- docks
    def _build_docks(self):
        self.tree = ProjectTreeWidget()
        self.tree.documentSelected.connect(self.open_document)
        self.tree.themeActivated.connect(self.show_theme_summary)
        self.tree.themeMoved.connect(self.on_theme_moved)
        self.tree.verbatimRequested.connect(self.generate_verbatim)
        self.tree.deleteRequested.connect(self.delete_document)
        d_tree = QDockWidget(tr("Explorateur de projet"), self)
        d_tree.setWidget(self.tree)
        self.addDockWidget(Qt.LeftDockWidgetArea, d_tree)

        # Journal (mémos)
        memo_w = QWidget()
        ml = QVBoxLayout(memo_w)
        self.memo_list = QListWidget()
        self.memo_list.setMaximumHeight(130)
        self.memo_list.itemClicked.connect(self.load_memo)
        self.memo_title = QLineEdit()
        self.memo_title.setPlaceholderText(tr("Titre du mémo"))
        self.memo_editor = QTextEdit()
        self.memo_editor.setStyleSheet(f"QTextEdit {{ background-color: {theme.color('memo_bg')}; "
                                       f"color: {theme.color('memo_text')}; }}")
        row = QHBoxLayout()
        b_new = QPushButton(tr("Nouveau"))
        b_new.clicked.connect(self.new_memo)
        b_save = QPushButton(tr("💾 Sauver"))
        b_save.clicked.connect(self.save_memo)
        b_ref = QPushButton(tr("🔗 Lien Contexte"))
        b_ref.clicked.connect(self.insert_context_link)
        for b in (b_new, b_save, b_ref):
            row.addWidget(b)
        for x in (self.memo_list, self.memo_title, self.memo_editor):
            ml.addWidget(x)
        ml.addLayout(row)
        self.dock_memo = QDockWidget(tr("Journal (Mémos)"), self)
        self.dock_memo.setWidget(memo_w)

        # Assistant IA
        ai_w = QWidget()
        al = QVBoxLayout(ai_w)
        self.chat = QTextBrowser()
        self.ai_progress = QProgressBar()
        self.ai_progress.setVisible(False)
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText(tr("Posez une question sur le document actif…"))
        self.chat_input.returnPressed.connect(self.send_chat)
        row2 = QHBoxLayout()
        self.btn_send = QPushButton(tr("Envoyer"))
        self.btn_send.clicked.connect(self.send_chat)
        self.btn_autocode = QPushButton(tr("🤖 Auto-Codage"))
        self.btn_autocode.clicked.connect(self.run_ai_autocode)
        row2.addWidget(self.btn_send)
        row2.addWidget(self.btn_autocode)
        al.addWidget(self.chat, 1)
        al.addWidget(self.ai_progress)
        al.addWidget(self.chat_input)
        al.addLayout(row2)
        self.dock_ai = QDockWidget(tr("Assistant IA (Ollama)"), self)
        self.dock_ai.setWidget(ai_w)

        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_memo)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_ai)
        self.tabifyDockWidget(self.dock_memo, self.dock_ai)
        self.dock_memo.raise_()

    def _build_menu(self):
        m = self.menuBar().addMenu(tr("&Fichier"))
        a = QAction(tr("Importer des documents…"), self, triggered=self.import_files)
        a.setShortcut(QKeySequence("Ctrl+I"))
        m.addAction(a)
        m.addSeparator()
        m.addAction(QAction(tr("Quitter"), self, triggered=self.close))

        v = self.menuBar().addMenu(tr("Afficha&ge"))
        tm = v.addMenu(tr("Thème de l'interface"))
        group = QActionGroup(self)
        current = theme.saved_theme()
        for name in theme.THEMES:
            act = QAction(tr(name), self, checkable=True)
            act.setChecked(name == current)
            act.triggered.connect(lambda _=False, n=name: self.change_theme(n))
            group.addAction(act)
            tm.addAction(act)
        lm = v.addMenu("Langue / Language")  # identique dans toutes les langues, pour être retrouvé
        lgroup = QActionGroup(self)
        for code, label in i18n.LANGUAGES.items():
            act = QAction(label, self, checkable=True)
            act.setChecked(code == i18n.lang())
            act.triggered.connect(lambda _=False, c=code: self.change_language(c))
            lgroup.addAction(act)
            lm.addAction(act)

        h = self.menuBar().addMenu(tr("&Aide"))
        a = QAction(tr("🎓 Centre d'apprentissage (tutoriel)"), self, triggered=self.show_learning)
        a.setShortcut(QKeySequence("F1"))
        a.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        h.addAction(a)
        h.addAction(QAction(tr("🗺️ Visite guidée de l'interface"), self, triggered=self.start_tour))
        h.addAction(QAction(tr("🧭 Quel test choisir ?…"), self, triggered=self.open_test_chooser))
        h.addAction(QAction(tr("🎓 Demander au tuteur…"), self, triggered=lambda: self.open_tutor_popup(
            self, tr("Question libre"), "", None)))
        h.addSeparator()
        h.addAction(QAction(tr("Changer de niveau…"), self, triggered=self.change_level))
        h.addAction(QAction(tr("🧪 Créer un projet d'entraînement…"), self, triggered=self.create_practice_project))
        h.addAction(QAction(tr("Réinitialiser ma progression"), self, triggered=self.reset_progress))

    # ================================================================== tutoriel
    def _build_tutorial(self):
        self.tutorial_settings = TutorialSettings()
        self.tutor = TutorService(self, self.tutorial_settings)
        self.learning = LearningPanel(self, self.tutorial_settings, self.tutor)
        self.dock_learn = QDockWidget(tr("🎓 Centre d'apprentissage"), self)
        self.dock_learn.setObjectName("dock_learn")
        self.dock_learn.setWidget(self.learning)
        self.dock_learn.setMinimumWidth(380)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_learn)
        self.tabifyDockWidget(self.dock_ai, self.dock_learn)
        self.dock_memo.raise_()
        self.dock_learn.hide()
        self.quant_workspace.tutor_hook = self.open_tutor_popup
        self.quant_workspace.chooser_hook = self.open_test_chooser
        self.help_provider = HelpProvider(self)
        self.quant_workspace.help_provider = self.help_provider
        self.eeg_workspace.help_provider = self.help_provider
        self.eeg_workspace.tutor_hook = self.open_tutor_popup
        self.eye_workspace.help_provider = self.help_provider
        self.eye_workspace.tutor_hook = self.open_tutor_popup
        self.rct_workspace.help_provider = self.help_provider
        self.rct_workspace.tutor_hook = self.open_tutor_popup
        self.quant_workspace.level_getter = lambda: self.tutorial_settings.level

    def show_learning(self):
        self.dock_learn.show()
        self.dock_learn.raise_()

    def toggle_learning(self):
        if self.dock_learn.isVisible():
            self.dock_learn.hide()
        else:
            self.show_learning()

    def start_tour(self):
        self.show_learning()
        tours = [l for l in self.learning.lessons if l.track == "A"]
        if tours:
            self.learning.open_lesson(tours[0].id)

    def change_level(self):
        dlg = LevelDialog(self.tutorial_settings.level, False, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.learning.set_level(dlg.level())

    def reset_progress(self):
        if QMessageBox.question(self, tr("Tutoriel"), tr("Remettre à zéro les leçons terminées ?")) == QMessageBox.Yes:
            self.tutorial_settings.reset_progress()
            self.learning.refresh_tree()

    def open_tutor_popup(self, parent, label, context, question=None):
        dlg = TutorDialog(self.tutor, label, context, question, parent or self)
        dlg.show()
        dlg.raise_()

    def open_test_chooser(self):
        def open_action(action):
            if action.startswith("rctm:"):
                import rct_menu
                self.tabs.setCurrentWidget(self.quant_workspace)
                getattr(rct_menu, action.split(":", 1)[1])(self.quant_workspace)
                return
            target = {"eeg": self.eeg_workspace, "eye": self.eye_workspace, "rct": self.rct_workspace}.get(action.split(":", 1)[0],
                                                                                 self.quant_workspace)
            self.tabs.setCurrentWidget(target)
            getattr(target, action.split(":", 1)[-1])()
        TestChooserDialog(open_action, self.open_tutor_popup, self).exec()

    def create_practice_project(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Créer un projet d'entraînement"),
                                              os.path.join(os.path.expanduser("~"), "Documents",
                                                           "OgmaLab_entrainement.qntq"), tr("Projet OgmaLab (*.qntq)"))
        if not path:
            return
        if not path.lower().endswith(".qntq"):
            path += ".qntq"
        if os.path.abspath(path) == os.path.abspath(self.db_path):
            QMessageBox.warning(self, tr("Tutoriel"), tr("Choisissez un autre fichier que le projet actuellement ouvert."))
            return
        make_practice_project(path)
        win = MainWindow(path, start_tutorial=True)
        win.setWindowIcon(self.windowIcon())
        _OPEN_WINDOWS.append(win)
        win.show()
        self.close()

    def tutorial_target(self, name):
        """Zone de l'interface désignée par une ligne « cible: » d'une leçon → (widget, QRect | None)."""
        if not name:
            return None
        ws = self.quant_workspace
        if name.startswith(("tab:", "quant_tab:")):
            name = name.replace("tab:", "onglet:", 1)
        if name.startswith("onglet:"):
            key = name.split(":", 1)[1].strip().lower()
            for i in range(self.tabs.count()):
                if key in self.tabs.tabText(i).lower():
                    return self.tabs.tabBar(), self.tabs.tabBar().tabRect(i)
            return None
        if name.startswith("quant_onglet:"):
            key = name.split(":", 1)[1].strip().lower()
            for i in range(ws.tabs.count()):
                if key in ws.tabs.tabText(i).lower():
                    return ws.tabs.tabBar(), ws.tabs.tabBar().tabRect(i)
            return None
        widgets = {
            "arbre": self.tree, "editeur": self.editor, "bouton_importer": self.btn_import,
            "bouton_coder": self.btn_code, "media": self.video_view, "notes_media": self.notes_list,
            "autocodage": self.q_word, "cooccurrence": self.q_a, "resultats_requete": self.q_result,
            "matrice": self.heatmap, "bibliographie": self.bib_table, "memos": self.memo_editor,
            "liste_memos": self.memo_list, "ia": self.chat, "onglets": self.tabs.tabBar(),
            "quant_menus": ws.menubar, "quant_jeu": ws.ds_combo, "quant_onglets": ws.tabs.tabBar(),
            "quant_donnees": ws.data_view, "quant_variables": ws.var_view, "quant_resultats": ws.output,
            "quant_plan": ws.outline, "apprentissage": self.learning.stack, "tuteur": self.learning.chat.input,
            "niveau": self.learning.level_combo,
            "eeg_menus": self.eeg_workspace.menubar, "eeg_signal": self.eeg_workspace.view,
            "eeg_liste": self.eeg_workspace.rec_combo, "eeg_etapes": self.eeg_workspace.steps_list,
            "oculo_menus": self.eye_workspace.menubar, "oculo_stimulus": self.eye_workspace.view,
            "oculo_liste": self.eye_workspace.rec_combo, "oculo_zones": self.eye_workspace.aoi_list,
            "oculo_essai": self.eye_workspace.trial_combo,
            "rando_menus": self.rct_workspace.menubar, "rando_liste": self.rct_workspace.trial_combo,
            "rando_participants": self.rct_workspace.table, "rando_journal": self.rct_workspace.log,
            "rando_randomiser": self.rct_workspace.btn_rand, "rando_levee": self.rct_workspace.btn_unblind,
        }
        w = widgets.get(name)
        return (w, None) if w is not None else None

    def tutor_context(self):
        """Ce que la personne voit : leçon, onglet, document/sélection, jeu de données et dernier résultat."""
        lines = [trf("Niveau de l'apprenant : {0}", tr(self.tutorial_settings.level))]
        if self.learning.lesson is not None:
            lines.append(trf("Leçon en cours ({0}) : ", TRACKS.get(self.learning.lesson.track, ''))
                         + self.learning.current_page_text()[:1800])
        tab = self.tabs.tabText(self.tabs.currentIndex())
        lines.append(trf("Onglet actif : {0}", tab))
        themes = self.db.get_theme_names()
        if themes:
            lines.append(tr("Thèmes de codage du projet : ") + ", ".join(themes[:40]))
        if self.tabs.currentWidget() is self.quant_workspace:
            ws = self.quant_workspace
            lines.append(trf("Sous-onglet : {0}", ws.tabs.tabText(ws.tabs.currentIndex())))
            if ws.ds is not None:
                lines.append(trf("Jeu de données « {0} » : {1} observations.", ws.ds.name, ws.ds.n_rows))
                for v in ws.ds.variables[:40]:
                    vals = "; ".join(f"{k}={lab}" for k, lab in list(v["values"].items())[:8])
                    lines.append(f"- {v['name']} : {v['label'] or tr("(sans libellé)")} ; {v['type']} ; "
                                 f"{v['measure']}" + (trf(" ; valeurs {0}", vals) if vals else ""))
            out = ws.last_output_text()
            if out:
                lines.append(tr("Dernier résultat affiché :\n") + out[:3000])
        elif self.current_doc_id is not None and self.current_doc_kind == "text":
            doc = self.db.get_document(self.current_doc_id)
            sel = self.editor.textCursor().selectedText().replace("\u2029", "\n")
            if doc is not None:
                lines.append(trf("Document ouvert : {0}", doc['name']))
                lines.append(tr("Passage sélectionné : ") + sel[:1500] if sel else tr("Début du document : ") +
                             (doc["content"] or "")[:1500])
                codes = self.db.get_codes(self.current_doc_id)
                if codes:
                    lines.append(tr("Codages de ce document : ") + "; ".join(
                        f"{c['name']} ← « {c['segment'][:80]} »" for c in codes[:20]))
        if self.tabs.currentWidget() is not self.quant_workspace:
            out = self.quant_workspace.last_output_text()
            if out:
                lines.append(tr("Dernier résultat statistique (onglet Données quantitatives) :\n") + out[:2000])
        return "\n".join(lines)

    # ================================================================== threads
    def start_worker(self, worker):
        self.active_workers.append(worker)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _cleanup_worker(self, worker):
        if worker in self.active_workers:
            self.active_workers.remove(worker)
        worker.deleteLater()
        self._set_ai_busy(False)

    def _start_api_server(self):
        self.api_worker = APIServerWorker(self.db_path)
        self.api_worker.error.connect(lambda m: self.statusBar().showMessage(m, 8000))
        self.api_worker.start()

    def _start_update_check(self):
        w = UpdateCheckerWorker()
        w.updateAvailable.connect(lambda v, u: self.statusBar().showMessage(
            trf("Nouvelle version {0} disponible : {1}", v, u), 15000))
        self.start_worker(w)

    # ================================================================== rafraîchissement
    def refresh_all(self):
        self.refresh_tree()
        self.refresh_theme_combos()
        self.refresh_memos()
        self.refresh_bibliography()
        self.refresh_heatmap()

    def refresh_tree(self):
        self.tree.populate(self.db.get_documents(), self.db.get_theme_names(), self.db.get_video_theme_names())

    def refresh_theme_combos(self):
        themes = self.db.get_theme_names()
        for combo in (self.q_theme, self.q_a, self.q_b):
            current = combo.currentText()
            combo.clear()
            combo.addItems(themes)
            combo.setCurrentText(current if combo.isEditable() else (current if current in themes else ""))

    def _on_tab_changed(self, idx):
        if idx == TAB_VIZ:
            self.refresh_heatmap()
        elif idx == TAB_BIB:
            self.refresh_bibliography()

    # ================================================================== documents
    def open_document(self, doc_id):
        doc = self.db.get_document(doc_id)
        if not doc:
            return
        self.player.stop()
        self.current_doc_id = doc_id
        content = doc["content"] or ""
        self.doc_label.setText(doc["name"])
        if content.startswith(("VIDEO_FILE:", "AUDIO_FILE:")):
            self.current_doc_kind = "media"
            path = content.split(":", 1)[1]
            if not os.path.exists(path):
                QMessageBox.warning(self, tr("Fichier introuvable"), trf("Le fichier multimédia est introuvable :\n{0}", path))
            self._shown_note_id = None
            self.video_view.clear_drawings()
            self.player.setSource(QUrl.fromLocalFile(path))
            self.refresh_media_notes()
            self.tabs.setCurrentIndex(TAB_MEDIA)
        else:
            self.current_doc_kind = "text"
            self.load_text_document(content)
            self.tabs.setCurrentIndex(TAB_TEXT)

    def load_text_document(self, content):
        ed = self.editor
        ed.blockSignals(True)
        ed.setCurrentCharFormat(clean_format())          # anti « pinceau collant »
        ed.setPlainText(content)
        cur = QTextCursor(ed.document())
        cur.select(QTextCursor.SelectionType.Document)
        cur.setCharFormat(clean_format())
        ed.setCurrentCharFormat(clean_format())
        ed.blockSignals(False)
        self.apply_highlights()

    def delete_document(self, doc_id):
        doc = self.db.get_document(doc_id)
        if not doc:
            return
        if QMessageBox.question(self, tr("Supprimer"), trf("Supprimer « {0} » et tous ses codes ?", doc['name'])) \
                != QMessageBox.Yes:
            return
        if doc_id == self.current_doc_id:
            self.player.stop()
            self.player.setSource(QUrl())
            self.editor.clear()
            self.notes_list.clear()
            self.video_view.clear_drawings()
            self.current_doc_id = self.current_doc_kind = None
            self.doc_label.setText(tr("Aucun document ouvert"))
        self.db.delete_document(doc_id)
        self.refresh_all()

    # ================================================================== import
    def import_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, tr("Importer des documents"), "", IMPORT_FILTER)
        if not files:
            return
        prog = QProgressDialog("", tr("Annuler"), 0, len(files), self)
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(0)
        errors = []
        last_id = None
        for i, path in enumerate(files):
            prog.setLabelText(trf("Importation {0} sur {1} : {2}", i + 1, len(files), os.path.basename(path)))
            prog.setValue(i)
            QApplication.processEvents()
            if prog.wasCanceled():
                break
            try:
                last_id = self._import_one(path)
            except Exception as exc:          # fichier illisible : signalé à la fin, l'import continue
                errors.append(trf("{0} : {1}", os.path.basename(path), exc))
        prog.setValue(len(files))
        self.refresh_tree()                  # une seule fois, à la fin
        self.refresh_bibliography()
        if last_id is not None:
            self.open_document(last_id)      # ouvre le dernier document importé
        if errors:
            QMessageBox.warning(self, tr("Importation"), tr("Certains fichiers n'ont pas pu être importés :\n\n")
                                + "\n".join(errors))

    def _import_one(self, path):
        name, ext = os.path.basename(path), os.path.splitext(path)[1].lower()
        """Importe un fichier et renvoie l'identifiant du document créé."""
        if ext in VIDEO_EXT:
            return self.db.add_document(name, f"VIDEO_FILE:{path}")
        if ext in AUDIO_EXT:
            return self.db.add_document(name, f"AUDIO_FILE:{path}")
        if ext == ".docx":
            text = "\n".join(p.text for p in DocxDocument(path).paragraphs)
            return self.db.add_document(name, text)
        if ext == ".txt":
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return self.db.add_document(name, f.read())
        if ext == ".pdf":
            pdf = fitz.open(path)
            try:
                pages = [p.get_text() for p in pdf]
                meta = pdf.metadata or {}
            finally:
                pdf.close()
            doc_id = self.db.add_document(name, "\n".join(pages))
            self._extract_pdf_metadata(doc_id, "\n".join(pages[:3]), meta)
            return doc_id
        raise ValueError(tr("format non pris en charge"))

    def _extract_pdf_metadata(self, doc_id, first_pages_text, meta):
        """Référence immédiate à partir des métadonnées du PDF, complétée par Crossref en arrière-plan si un DOI existe."""
        title = (meta.get("title") or "").strip()
        authors = (meta.get("author") or "").strip()
        y = re.search(r"(\d{4})", meta.get("creationDate") or "")
        self._save_reference(doc_id, title, authors, y.group(1) if y else "", "")
        m = DOI_REGEX.search(first_pages_text)
        if m:
            worker = CrossrefWorker(doc_id, m.group(1).rstrip(".,;)"))
            worker.found.connect(self._crossref_found)
            worker.failed.connect(lambda _id, msg: self.statusBar().showMessage(msg, 8000))
            self.active_workers.append(worker)          # référence conservée tant que le thread tourne
            worker.finished.connect(lambda w=worker: self._forget_worker(w))
            worker.start()

    def _save_reference(self, doc_id, title, authors, year, journal):
        first = re.split(r"[;,]", authors)[0].strip() if authors else ""
        first = re.sub(r"\W+", "", first) or tr("Anon")
        self.db.upsert_bibliography(doc_id, f"{first}{year}_{doc_id}", title, authors, year, journal)

    def _crossref_found(self, doc_id, fields):
        if self.db.get_document(doc_id) is None:        # document supprimé entre-temps
            return
        self._save_reference(doc_id, fields["title"], fields["authors"], fields["year"], fields["journal"])
        self.refresh_bibliography()
        self.statusBar().showMessage(trf("Référence complétée par Crossref : {0}", fields["title"] or fields["authors"]), 6000)

    def _forget_worker(self, worker):
        if worker in self.active_workers:
            self.active_workers.remove(worker)
        worker.deleteLater()

    # ================================================================== codage texte
    def _clean_theme(self, t):
        return re.sub(r"\s*/\s*", "/", t.strip()).strip("/")

    def _ask_theme(self, title=tr("Thème"), label=tr("Nom du thème (ex : Émotions/Joie) :")):
        dlg = QInputDialog(self)
        dlg.setWindowTitle(title)
        dlg.setLabelText(label)
        dlg.setComboBoxItems(self.db.get_theme_names())
        dlg.setComboBoxEditable(True)        # l'éditable offre l'autocomplétion
        dlg.setTextValue("")
        if dlg.exec() != QInputDialog.Accepted:
            return None
        theme = self._clean_theme(dlg.textValue())
        return theme or None

    def code_selection(self):
        if self.current_doc_kind != "text" or self.current_doc_id is None:
            return
        cursor = self.editor.textCursor()
        if not cursor.hasSelection():
            return
        segment = cursor.selectedText().replace("\u2029", "\n").replace("\u2028", "\n").strip()
        if not segment:
            return
        theme_name = self._ask_theme()
        if not theme_name:
            return
        fmt = QTextCharFormat()
        fmt.setBackground(QColor(theme.color("highlight")))
        cursor.mergeCharFormat(fmt)
        self.db.add_code(self.current_doc_id, theme_name, segment)
        # Anti « pinceau collant »
        cursor.clearSelection()
        self.editor.setTextCursor(cursor)
        self.editor.setCurrentCharFormat(clean_format())
        self.refresh_tree()
        self.refresh_theme_combos()

    def apply_highlights(self):
        """Réapplique les surlignages depuis la base (robuste aux sauts de ligne des PDF)."""
        if self.current_doc_id is None or self.current_doc_kind != "text":
            return
        ed = self.editor
        doc = ed.document()
        fmt = QTextCharFormat()
        fmt.setBackground(QColor(theme.color("highlight")))
        ed.blockSignals(True)
        cursor = QTextCursor(doc)
        cursor.setPosition(0)               # QTextCursor.Start
        cursor.beginEditBlock()
        try:
            for row in self.db.get_codes(self.current_doc_id):
                seg = (row["segment"] or "").replace("\u2029", "\n").strip()
                parts = [re.escape(p.strip()) for p in re.split(r"\s*\n\s*", seg) if p.strip()]
                if not parts:
                    continue
                rx = QRegularExpression(r"\s+".join(parts))
                pos, found = 0, False
                while True:
                    c = doc.find(rx, pos)
                    if c.isNull():
                        break
                    c.mergeCharFormat(fmt)
                    found = True
                    pos = max(c.selectionEnd(), pos + 1)
                if not found:                # plusieurs blocs : repli sur le texte brut du document
                    self._highlight_fallback(doc, seg, fmt)
        finally:
            cursor.endEditBlock()
            ed.blockSignals(False)

    @staticmethod
    def _highlight_fallback(doc, seg, fmt):
        tokens = seg.split()
        if not tokens:
            return
        rx = re.compile(r"\s+".join(re.escape(t) for t in tokens))
        for m in rx.finditer(doc.toPlainText()):
            c = QTextCursor(doc)
            c.setPosition(m.start())
            c.setPosition(m.end(), QTextCursor.MoveMode.KeepAnchor)
            c.mergeCharFormat(fmt)

    # ================================================================== thèmes
    def on_theme_moved(self, old_path, new_path):
        self.db.rename_theme_tree(old_path, new_path)
        self.refresh_tree()
        self.refresh_theme_combos()
        self.refresh_heatmap()

    def show_theme_summary(self, theme):
        dlg = ThemeSummaryDialog(theme, self.db.get_theme_excerpts(theme), self)
        dlg.mediaRequested.connect(self.open_media_at)
        dlg.exec()

    # ================================================================== multimédia
    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _on_playback_state(self, state):
        self.btn_play.setText("⏸️" if state == QMediaPlayer.PlaybackState.PlayingState else "▶️")

    def toggle_drawing(self, on):
        self.video_view.set_drawing_enabled(on)
        if on:
            self.player.pause()

    def pick_color(self):
        c = QColorDialog.getColor(self.video_view.pen_color, self, tr("Couleur du dessin"))
        if c.isValid():
            self.video_view.set_pen_color(c)

    def refresh_media_notes(self):
        self.notes_list.clear()
        self._notes_cache = []
        if self.current_doc_id is None or self.current_doc_kind != "media":
            return
        self._notes_cache = list(self.db.get_video_codes(self.current_doc_id))
        for r in self._notes_cache:
            item = QListWidgetItem(f"[{mmss(r['timestamp'])}] {r['name']} : {r['note'] or ''}")
            item.setData(Qt.UserRole, r["id"])
            color = self._drawing_color(r["drawing_data"])
            if color:
                pm = QPixmap(16, 16)
                pm.fill(QColor(color))
                item.setIcon(QIcon(pm))
            self.notes_list.addItem(item)

    @staticmethod
    def _drawing_color(drawing_json):
        if not drawing_json:
            return None
        try:
            data = json.loads(drawing_json)
        except ValueError:
            return None                      # dessin illisible : la note s'affiche sans pastille de couleur
        if isinstance(data, dict) and data.get("paths"):
            return data.get("color") or "#FF1744"
        return None

    def update_slider(self, pos):
        if not self.slider.isSliderDown():
            self.slider.setValue(pos)
        self.time_label.setText(mmss(pos))
        if self.current_doc_kind != "media":
            return
        # tolérance de ±1000 ms (keyframes)
        near = None
        for r in self._notes_cache:
            if abs(r["timestamp"] - pos) <= 1000 and (near is None or
                                                       abs(r["timestamp"] - pos) < abs(near["timestamp"] - pos)):
                near = r
        if near is not None:
            if near["id"] != self._shown_note_id:
                self._shown_note_id = near["id"]
                self.video_view.load_drawing(near["drawing_data"])
        elif self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            # on n'efface JAMAIS les dessins quand la vidéo est en pause
            if self._shown_note_id is not None:
                self.video_view.clear_drawings()
                self._shown_note_id = None

    def on_drawing_finished(self, points):
        self.player.pause()
        color = self.video_view.pen_color.name()
        drawing = json.dumps({"color": color, "paths": [points]})
        if not self._save_media_note(drawing):
            self.video_view.clear_drawings()

    def add_media_note(self):
        if self.current_doc_kind == "media":
            self._save_media_note(None)

    def _save_media_note(self, drawing_json):
        dlg = AnnotationDialog(self.db.get_theme_names(), self, tr("Annotation à ") + mmss(self.player.position()))
        if dlg.exec() != AnnotationDialog.Accepted:
            return False
        theme, note = dlg.values()
        note_id = self.db.add_video_code(self.current_doc_id, theme, note, self.player.position(), drawing_json)
        self._shown_note_id = note_id
        self.refresh_media_notes()
        self.refresh_tree()
        self.refresh_theme_combos()
        return True

    def jump_to_media_note(self, item):
        row = self.db.get_video_code(item.data(Qt.UserRole))
        if row:
            self._seek_to(row["timestamp"], row)

    def _seek_to(self, ts, row=None):
        self.player.pause()
        self.player.setPosition(int(ts))
        if row is not None:                       # affichage forcé, sans attendre le slider
            self._shown_note_id = row["id"]
            self.video_view.load_drawing(row["drawing_data"])

    def open_media_at(self, doc_id, ts, note_id):
        row = self.db.get_video_code(note_id)
        if self.current_doc_id != doc_id or self.current_doc_kind != "media":
            self._pending_seek = (ts, note_id)
            self.open_document(doc_id)
        else:
            self.tabs.setCurrentIndex(TAB_MEDIA)
            self._seek_to(ts, row)

    def _on_media_status(self, status):
        loaded = (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia)
        if status in loaded and self._pending_seek:
            ts, note_id = self._pending_seek
            self._pending_seek = None
            self._seek_to(ts, self.db.get_video_code(note_id))
        if status in loaded:
            self.video_view.resize_video()

    # ================================================================== requêtes
    def run_lexical_autocode(self):
        word, theme = self.q_word.text().strip(), self._clean_theme(self.q_theme.currentText())
        if not word or not theme:
            QMessageBox.information(self, tr("Auto-codage"), tr("Saisissez un mot et un thème."))
            return
        count = 0
        for d in self.db.get_documents():
            content = d["content"] or ""
            if content.startswith(("VIDEO_FILE:", "AUDIO_FILE:")):
                continue
            for para in content.split("\n"):
                para = para.strip()
                if para and word.lower() in para.lower() and not self.db.code_exists(d["id"], theme, para):
                    self.db.add_code(d["id"], theme, para)
                    count += 1
        QMessageBox.information(self, tr("Auto-codage"), trf("{0} paragraphe(s) codé(s) sous « {1} ».", count, theme))
        self.refresh_tree()
        self.refresh_theme_combos()
        if self.current_doc_kind == "text":
            self.load_text_document(self.editor.toPlainText())

    def run_cooccurrence(self):
        a, b = self.q_a.currentText().strip(), self.q_b.currentText().strip()
        if not a or not b:
            return
        docs = self.db.docs_with_both(a, b)
        out = [trf("<h3>Thèmes « {0} » + « {1} » : {2} document(s)</h3>", html.escape(a), html.escape(b), len(docs))]
        for d in docs:
            out.append(f"<h4>📄 {html.escape(d['name'])}</h4>")
            for label, th_name in (("A", a), ("B", b)):
                ex = self.db.get_theme_excerpts(th_name, d["id"])
                out.append(trf("<p><b>{0} – {1}</b></p><ul>", label, html.escape(th_name)))
                for r in ex["text"]:
                    out.append(trf("<li>« {0} »</li>", html.escape((r['segment'] or '').replace(chr(0x2029), ' '))))
                for r in ex["media"]:
                    out.append(trf("<li>▶️ [{0}] {1}</li>", mmss(r['timestamp']), html.escape(r['note'] or '')))
                out.append(tr("</ul>"))
        self.q_result.setHtml("".join(out))

    # ================================================================== visualisations
    def refresh_heatmap(self):
        data = self.db.get_root_theme_docs()
        roots = sorted(data, key=str.casefold)
        t = self.heatmap
        t.clear()
        t.setRowCount(len(roots))
        t.setColumnCount(len(roots))
        t.setHorizontalHeaderLabels(roots)
        t.setVerticalHeaderLabels(roots)
        peak = max([len(data[a] & data[b]) for a in roots for b in roots] or [1]) or 1
        for i, a in enumerate(roots):
            for j, b in enumerate(roots):
                n = len(data[a] & data[b])
                item = QTableWidgetItem(str(n) if n else "")
                item.setTextAlignment(Qt.AlignCenter)
                if n:
                    alpha = int(40 + 215 * n / peak)
                    item.setBackground(QColor(0, 121, 107, alpha))
                    item.setForeground(QColor("white" if alpha > 140 else "black"))
                t.setItem(i, j, item)

    # ================================================================== bibliographie
    def refresh_bibliography(self):
        t = self.bib_table
        t.blockSignals(True)
        rows = self.db.get_bibliography()
        t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [r["doc_id"], r["citation_key"], r["authors"], r["year"], r["title"], r["journal"]]
            for j, v in enumerate(vals):
                item = QTableWidgetItem("" if v is None else str(v))
                if j == 0:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                t.setItem(i, j, item)
        t.blockSignals(False)
        t.resizeColumnsToContents()
        self.refresh_bib_preview()

    def _on_bib_changed(self, item):
        fields = {1: "citation_key", 2: "authors", 3: "year", 4: "title", 5: "journal"}
        if item.column() not in fields:
            return
        doc_id = int(self.bib_table.item(item.row(), 0).text())
        try:
            self.db.update_bibliography_field(doc_id, fields[item.column()], item.text().strip())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, tr("Bibliographie"), tr("Cette clé de citation existe déjà."))
            self.refresh_bibliography()
            return
        self.refresh_bib_preview()

    def refresh_bib_preview(self):
        style = self.bib_style.currentText()
        items = [format_citation(r, style, i + 1) for i, r in enumerate(self.db.get_bibliography())]
        self.bib_preview.setHtml("".join(f"<p>{x}</p>" for x in items) or tr("<i>Aucune référence.</i>"))

    def export_bibliography(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter la bibliographie"), tr("bibliographie.docx"),
                                              tr("Word (*.docx)"))
        if not path:
            return
        style = self.bib_style.currentText()
        doc = DocxDocument()
        doc.add_heading(tr("Bibliographie"), level=1)
        for i, r in enumerate(self.db.get_bibliography()):
            para = doc.add_paragraph()
            for part in re.split(r"(<i>.*?</i>)", format_citation(r, style, i + 1)):
                if not part:
                    continue
                italic = part.startswith("<i>")
                run = para.add_run(html.unescape(part[3:-4] if italic else part))
                run.italic = italic
        doc.save(path)
        self.statusBar().showMessage(trf("Bibliographie exportée : {0}", path), 6000)

    # ================================================================== mémos
    def refresh_memos(self):
        self.memo_list.clear()
        for m in self.db.get_memos():
            it = QListWidgetItem(m["title"] or tr("(sans titre)"))
            it.setData(Qt.UserRole, m["id"])
            self.memo_list.addItem(it)

    def load_memo(self, item):
        m = self.db.get_memo(item.data(Qt.UserRole))
        if m:
            self.current_memo_id = m["id"]
            self.memo_title.setText(m["title"] or "")
            self.memo_editor.setPlainText(m["content"] or "")

    def new_memo(self):
        self.current_memo_id = None
        self.memo_title.clear()
        self.memo_editor.clear()

    def save_memo(self):
        title, content = self.memo_title.text().strip() or tr("(sans titre)"), self.memo_editor.toPlainText()
        if self.current_memo_id is None:
            self.current_memo_id = self.db.add_memo(title, content)
        else:
            self.db.update_memo(self.current_memo_id, title, content)
        self.refresh_memos()

    def insert_context_link(self):
        if self.current_doc_id is None:
            return
        doc = self.db.get_document(self.current_doc_id)
        if self.tabs.currentIndex() == TAB_MEDIA and self.current_doc_kind == "media":
            ref = trf("[Réf : {0} @ {1}]", doc['name'], mmss(self.player.position()))
        else:
            ref = trf("[Réf : {0}]", doc['name'])
        self.memo_editor.insertPlainText(ref)

    # ================================================================== IA
    def _set_ai_busy(self, busy):
        if busy:
            self.btn_send.setEnabled(False)
            self.btn_autocode.setEnabled(False)
        elif not any(isinstance(w, AIWorker) for w in self.active_workers):
            self.btn_send.setEnabled(True)
            self.btn_autocode.setEnabled(True)
            self.ai_progress.setVisible(False)

    def _active_text(self):
        if self.current_doc_kind != "text" or self.current_doc_id is None:
            QMessageBox.information(self, tr("Assistant IA"), tr("Ouvrez d'abord un document texte."))
            return None
        return self.editor.toPlainText()

    def _chat_append(self, who, text):
        self.chat.append(trf("<p><b>{0}</b><br>{1}</p>", tr(who), html.escape(text).replace(chr(10), '<br>')))

    def send_chat(self):
        question = self.chat_input.text().strip()
        text = self._active_text()
        if not question or text is None:
            return
        self.chat_input.clear()
        self._chat_append("Vous", question)
        w = AIWorker("chat", text=text, question=question)
        w.result.connect(lambda r: self._chat_append(tr("Llama3"), r))
        w.error.connect(lambda e: self._chat_append("⚠️ Erreur", e))
        self.ai_progress.setRange(0, 0)
        self.ai_progress.setVisible(True)
        self._set_ai_busy(True)
        self.start_worker(w)

    def run_ai_autocode(self):
        text = self._active_text()
        if text is None:
            return
        doc_id = self.current_doc_id
        w = AIWorker("autocode", text=text)
        w.progress.connect(lambda i, n: (self.ai_progress.setRange(0, n), self.ai_progress.setValue(i)))
        w.codes_ready.connect(lambda codes: self._apply_ai_codes(doc_id, text, codes))
        w.error.connect(lambda e: self._chat_append("⚠️ Erreur", e))
        self.ai_progress.setRange(0, 100)
        self.ai_progress.setValue(0)
        self.ai_progress.setVisible(True)
        self._set_ai_busy(True)
        self._chat_append("🤖", tr("Auto-codage lancé (blocs de 1500 caractères)…"))
        self.start_worker(w)

    def _apply_ai_codes(self, doc_id, text, codes):
        added = 0
        for c in codes:
            tokens = c["quote"].split()
            if not tokens:
                continue
            m = re.search(r"\s+".join(re.escape(t) for t in tokens), text)
            if not m:                      # citation non exacte : rejetée
                continue
            theme, seg = self._clean_theme(c["theme"]), m.group(0)
            if theme and not self.db.code_exists(doc_id, theme, seg):
                self.db.add_code(doc_id, theme, seg)
                added += 1
        self._chat_append("🤖", trf("Auto-codage terminé : {0} code(s) ajouté(s) ({1} rejeté(s) ou déjà présents).", added, len(codes) - added))
        self.refresh_tree()
        self.refresh_theme_combos()
        if self.current_doc_id == doc_id and self.current_doc_kind == "text":
            self.load_text_document(self.editor.toPlainText())

    # ================================================================== transcription
    def generate_verbatim(self, doc_id):
        doc = self.db.get_document(doc_id)
        if not doc or not (doc["content"] or "").startswith(("VIDEO_FILE:", "AUDIO_FILE:")):
            return
        path = doc["content"].split(":", 1)[1]
        if not os.path.exists(path):
            QMessageBox.warning(self, tr("Verbatim"), trf("Fichier introuvable :\n{0}", path))
            return
        w = TranscribeWorker(path, doc_id)
        w.status.connect(lambda m: self.statusBar().showMessage(m))
        w.error.connect(lambda e: QMessageBox.warning(self, tr("Transcription"), e))
        w.done.connect(lambda i, txt, ai, n=doc["name"]: self._on_transcription_done(n, txt, ai))
        self.statusBar().showMessage(tr("Transcription lancée en arrière-plan…"))
        self.start_worker(w)

    def _on_transcription_done(self, media_name, text, used_ai):
        new_id = self.db.add_document(trf("Verbatim – {0}", media_name), text)
        self.refresh_tree()
        note = tr("avec identification des locuteurs") if used_ai else tr("transcription brute Whisper")
        self.statusBar().showMessage(trf("Verbatim créé ({0}).", note), 8000)
        self.open_document(new_id)

    # ================================================================== fermeture
    def change_theme(self, name):
        if name == theme.saved_theme():
            return
        theme.save_theme(name)
        theme.apply_theme(QApplication.instance(), name)
        self.quant_workspace.refresh_outputs()
        self.memo_editor.setStyleSheet(f"QTextEdit {{ background-color: {theme.color('memo_bg')}; "
                                       f"color: {theme.color('memo_text')}; }}")
        self.update()
        if QMessageBox.question(self, tr("Thème de l'interface"),
                                trf("Thème « {0} » appliqué. Certains éléments (graphiques déjà produits, textes colorés) ne seront entièrement mis à jour qu'au prochain démarrage.\n\nRedémarrer OgmaLab maintenant ? Le projet sera rouvert.", tr(name))) == QMessageBox.StandardButton.Yes:
            self.restart_app()

    def change_language(self, code):
        if code == i18n.lang():
            return
        i18n.save_language(code)
        msg = {"fr": "La langue sera « Français » au prochain démarrage.\n\nRedémarrer OgmaLab maintenant ? Le projet "
                     "sera rouvert.",
               "en": "The language will be English after a restart.\n\nRestart OgmaLab now? The project will be "
                     "reopened."}.get(code, "Restart OgmaLab now?")
        if QMessageBox.question(self, "OgmaLab", msg) == QMessageBox.StandardButton.Yes:
            self.restart_app()

    def restart_app(self):
        """Relance OgmaLab sur le même projet (après un changement de thème ou de langue)."""
        import sys

        from PySide6.QtCore import QProcess
        main_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
        args = [self.db_path] if getattr(sys, "frozen", False) else [main_py, self.db_path]
        if self.close():
            QProcess.startDetached(sys.executable, args)
            QApplication.instance().quit()

    def closeEvent(self, event):
        self.quant_workspace.flush()
        self.learning.auto_timer.stop()
        self.learning.highlighter.clear()
        self.player.stop()
        if self.api_worker is not None:
            self.api_worker.stop()
            self.api_worker.wait(2000)
        for w in list(self.active_workers):
            if w.isRunning():
                w.requestInterruption()
                w.wait(3000)
        self.db.close()
        super().closeEvent(event)
