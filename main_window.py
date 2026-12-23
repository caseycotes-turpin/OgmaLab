"""OgmaLab – fenêtre principale : docks, onglets et logique métier."""
from i18n import tr, trf  # noqa: E402,F401
import csv
import datetime
import html
import importlib.util
import json
import os
import re
import sqlite3

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from PySide6.QtCore import QEvent, QRegularExpression, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QActionGroup,
    QAction, QBrush, QColor, QIcon, QKeySequence, QPixmap, QShortcut, QTextCharFormat, QTextCursor,
)
from PySide6.QtMultimedia import QAudioOutput, QMediaMetaData, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QComboBox, QDockWidget, QFileDialog, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QProgressDialog,
    QDialog, QPushButton, QSlider, QTableWidget, QTableWidgetItem, QTextBrowser, QTextEdit, QToolBar, QVBoxLayout,
    QCheckBox, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QMenu, QScrollArea, QSplitter, QWidget,
    QAbstractItemView, QAbstractSpinBox, QPlainTextEdit,
)

from db_manager import DatabaseManager, format_citation, utf16_len, utf16_span
from ui_components import (THEME_PALETTE, AnnotationDialog, CodingTimeline, CommandPalette, ModulesDialog,
                           ProjectTreeWidget, SignalStrip, ThemeSummaryDialog, TranscriptView, WorkspaceTabs,
                           ShortcutsDialog, color_swatch, highlight_color, theme_color_of,
                           VideoDrawView, mmss, time_span)
from transcript import TranscriptIndex, line_timings
from workers import APIServerWorker, AIWorker, CrossrefWorker, TrackWorker, TranscribeWorker, UpdateCheckerWorker
import quant_data as qd
import video_track
import connector_window
import agreement_window
import anonymize_window
import report_window
import mcp_window
from quant_window import QuantWorkspace
from eeg_window import EEGWorkspace
from eye_window import EyeWorkspace
from physio_window import PhysioWorkspace, trace_series
from multimodal_window import MultimodalWorkspace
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


def modules():
    """Espaces de travail de la barre de gauche : (clé, icône, nom, info-bulle), traduits à l'appel."""
    return [
    ("qual", "🗂", tr("Qualitatif"), tr("Documents, médias, requêtes et visualisations : coder et analyser des données qualitatives.")),
    ("quant", "📈", tr("Quantitatif"), tr("Données chiffrées : saisie, import, statistiques et résultats.")),
    ("bio", "🧬", tr("Biosignaux"), tr("EEG, oculométrie, signaux physiologiques et vue synchronisée avec une vidéo.")),
    ("trial", "🎲", tr("Essais"), tr("Randomisation d'un essai clinique.")),
    ("bib", "📚", tr("Bibliographie"), tr("Références bibliographiques (APA, IEEE).")),
    ]


MODULES_KEY = "modules"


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
        self._play_after_seek = False
        self._tr_doc_id = None             # verbatim synchronisé avec le média ouvert
        self._tr_index = TranscriptIndex([])
        self._derived_cache = []           # extraits du verbatim placés sur la ligne de temps
        self._text_media_id = None         # média du verbatim ouvert dans l'onglet Texte
        self._tracks = []                  # pistes de suivi automatique du média ouvert
        self._hidden_tracks = set()
        self._track_worker = None
        self.multicam = None
        self.agreement = None              # fenêtre d'accord inter-codeurs
        self.mcp_suggestions = []          # suggestions de codage de l'assistant externe, en attente
        self.mcp_button = None
        self._undo_stack = []              # codages et annotations créés pendant la séance (Ctrl+Z)
        self._mark_in = None               # début d'intervalle posé avec la touche I

        self.setWindowTitle(trf("OgmaLab – {0}", os.path.basename(db_path)))
        self.resize(1450, 880)

        self._build_central()
        self.quant_workspace = QuantWorkspace(self.db, self)
        self.tabs.addTab(self.quant_workspace, tr("📈 Données quantitatives"), "quant")
        # Biosignaux : EEG, oculométrie, signaux physiologiques et vue synchronisée
        self.eeg_workspace = EEGWorkspace(self.db, self.quant_workspace, self)
        self.eeg_workspace.show_tab = self.show_widget
        self.tabs.addTab(self.eeg_workspace, tr("🧠 EEG"), "bio")
        self.eye_workspace = EyeWorkspace(self.db, self.quant_workspace, self)
        self.eye_workspace.show_tab = self.show_widget
        self.tabs.addTab(self.eye_workspace, tr("👁 Oculométrie"), "bio")
        self.physio_workspace = PhysioWorkspace(self.db, self.quant_workspace, self)
        self.physio_workspace.show_tab = self.show_widget
        self.physio_workspace.open_media = self.open_media_time
        self.tabs.addTab(self.physio_workspace, tr("💓 Signaux physiologiques"), "bio")
        self.multimodal_workspace = MultimodalWorkspace(self.db, self)
        self.multimodal_workspace.show_tab = self.show_widget
        self.tabs.addTab(self.multimodal_workspace, tr("🎛 Vue synchronisée"), "bio")
        self.rct_workspace = RandomizationWorkspace(self.db, self.quant_workspace, self)
        self.rct_workspace.show_tab = self.show_widget
        self.tabs.addTab(self.rct_workspace, tr("🎲 Randomisation"), "trial")
        self.tabs.setCurrentIndex(TAB_TEXT)
        self._build_docks()
        self._build_menu()
        self._build_tutorial()
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.code_selection)
        QShortcut(QKeySequence("F1"), self, activated=self.toggle_learning)
        QShortcut(QKeySequence("Ctrl+P"), self, activated=self.open_command_palette)
        self.tabs.searchRequested.connect(self.open_command_palette)
        self._install_shortcuts()
        self._apply_modules()
        self.resizeDocks([self.dock_tree, self.dock_memo], [220, 300], Qt.Orientation.Horizontal)

        self.refresh_all()
        self._start_api_server()
        self._start_update_check()
        self._report_migration()
        self._report_upgrade()
        if start_tutorial:
            self.show_learning()
            if self.learning.lessons:
                self.learning.open_lesson(self.learning.lessons[0].id)

    def _report_migration(self):
        """Signale la conversion d'un ancien projet au schéma v1 (sauvegarde et extraits non retrouvés)."""
        rep = self.db.migration_report
        if not rep:
            return
        msg = trf("Projet converti au nouveau format. Sauvegarde de l'ancienne version : {0}", rep["backup"])
        if rep["codes_orphaned"]:
            msg += "\n\n" + trf("{0} extrait(s) codé(s) n'ont pas été retrouvés dans leur document : ils restent dans "
                                 "les résumés de thèmes, sans surlignage.", rep["codes_orphaned"])
        self.statusBar().showMessage(msg.split("\n")[0], 15000)
        if rep["codes_orphaned"]:
            QMessageBox.information(self, tr("Conversion du projet"), msg)

    def _report_upgrade(self):
        """Signale la conversion au format v4 (sauvegarde) ou l'attribution de codages ajoutés avec OgmaLab 1.2."""
        if self.db.upgrade_backup:
            self.statusBar().showMessage(trf("Projet converti au nouveau format. Sauvegarde de l'ancienne version : {0}",
                                             self.db.upgrade_backup), 15000)
        if self.db.adopted_codes:
            QMessageBox.information(self, tr("Codages sans auteur"), trf(
                "{0} codage(s) ajouté(s) avec une ancienne version d'OgmaLab n'avaient pas d'auteur. Ils ont été "
                "attribués à « {1} ».", self.db.adopted_codes, self.db.get_coders()[0]["name"]))

    # ================================================================== construction UI
    def _build_central(self):
        # Espaces de travail (barre de gauche) ; chaque espace a sa rangée de sous-onglets
        self.tabs = WorkspaceTabs(external_sidebar=True)
        self.setCentralWidget(self.tabs)
        bar = QToolBar(tr("Espaces de travail"))
        bar.setObjectName("workspace_bar")
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.toggleViewAction().setVisible(False)
        bar.addWidget(self.tabs.sidebar)
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, bar)
        for key, icon, label, tip in modules():
            self.tabs.add_group(key, icon, label, tip)
        self.tabs.addTab(self._build_text_tab(), tr("📝 Texte"), "qual")
        self.tabs.addTab(self._build_media_tab(), tr("🎬 Multimédia"), "qual")
        self.tabs.addTab(self._build_query_tab(), tr("🔎 Requêtes"), "qual")
        self.tabs.addTab(self._build_viz_tab(), tr("📊 Visualisations"), "qual")
        self.tabs.addTab(self._build_bib_tab(), tr("📚 Bibliographie"), "bib")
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
        self.btn_listen = QPushButton(tr("▶️ Écouter ce passage"))
        self.btn_listen.setToolTip(tr("Ouvre le média de ce verbatim au moment de la ligne où se trouve le curseur"))
        self.btn_listen.clicked.connect(self.listen_at_cursor)
        self.btn_listen.setVisible(False)
        bar.addWidget(b_import)
        bar.addWidget(b_code)
        bar.addWidget(self.btn_listen)
        bar.addWidget(self.doc_label, 1)
        self.editor = QTextEdit()
        self.editor.setReadOnly(True)
        self.editor.setUndoRedoEnabled(False)
        self.editor.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.editor.customContextMenuRequested.connect(lambda p: self.text_context_menu(self.editor, p))
        lay.addLayout(bar)
        lay.addWidget(self.editor)
        return w

    # ---- Onglet 2 : multimédia
    def _build_media_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.video_view = VideoDrawView()
        self.video_view.drawingFinished.connect(self.on_drawing_finished)
        self.video_view.boxSelected.connect(self._on_track_box)
        self.media_split = QSplitter(Qt.Horizontal)
        self.media_split.addWidget(self.video_view)
        self.media_split.addWidget(self._build_transcript_panel())
        self.media_split.setStretchFactor(0, 3)
        self.media_split.setStretchFactor(1, 2)
        lay.addWidget(self.media_split, 1)

        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_out)
        self.player.setVideoOutput(self.video_view.video_item)
        self.player.positionChanged.connect(self.update_slider)
        self.player.durationChanged.connect(self._on_duration)
        self.player.playbackStateChanged.connect(self._on_playback_state)
        self.player.mediaStatusChanged.connect(self._on_media_status)

        ctrl = QHBoxLayout()
        self.btn_play = QPushButton("▶️")
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_play.setToolTip(tr("Lecture / pause (Espace). ← → : 5 s, Maj + ← → : 1 s, virgule / point : image par image."))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.sliderMoved.connect(self.player.setPosition)
        self.time_label = QLabel("00:00")
        self.btn_draw = QPushButton(tr("🖍️ Dessin"))
        self.btn_draw.setCheckable(True)
        self.btn_draw.toggled.connect(self.toggle_drawing)
        btn_color = QPushButton(tr("🎨 Couleur"))
        btn_color.clicked.connect(self.pick_color)
        self.btn_note = QPushButton(tr("🔖 Annoter ce moment"))
        self.btn_note.clicked.connect(self.add_media_note)
        self.btn_note.setToolTip(tr("Annoter ce moment (M). Pour un intervalle : I au début, O à la fin."))
        self.btn_track = QPushButton(tr("🎯 Suivre un objet"))
        self.btn_track.setToolTip(tr("Encadrez un objet ou une personne sur l'image : OpenCV le suit d'image en "
                                     "image, hors ligne"))
        self.btn_track.clicked.connect(self.start_tracking)
        btn_multi = QPushButton(tr("🎥 Multi-caméras"))
        btn_multi.clicked.connect(self.open_multicam)
        for x in (self.btn_play, self.slider, self.time_label, self.btn_draw, btn_color, self.btn_note,
                  self.btn_track, btn_multi):
            ctrl.addWidget(x, 1 if x is self.slider else 0)
        lay.addLayout(ctrl)

        # Ligne de temps de codage : une rangée par thème, intervalles et instants
        tl_bar = QHBoxLayout()
        tl_title = QLabel(tr("<b>Ligne de temps de codage</b>"))
        self.tl_info = QLabel("")
        btn_fit = QPushButton(tr("↔ Tout afficher"))
        btn_fit.setToolTip(tr("Revenir à la vue complète (Ctrl + molette pour zoomer)"))
        btn_tl_csv = QPushButton(tr("📤 Exporter (CSV)"))
        btn_tl_csv.setToolTip(tr("Une ligne par annotation : thème, début, fin, durée, note"))
        btn_tl_csv.clicked.connect(self.export_timeline_csv)
        for x in (tl_title, self.tl_info):
            tl_bar.addWidget(x)
        tl_bar.addStretch(1)
        tl_bar.addWidget(btn_fit)
        tl_bar.addWidget(btn_tl_csv)
        lay.addLayout(tl_bar)
        self.timeline = CodingTimeline()
        btn_fit.clicked.connect(self.timeline.fit)
        self.timeline.seekRequested.connect(self.player.setPosition)
        self.timeline.codeActivated.connect(self._jump_to_note_id)
        self.timeline.rangeSelected.connect(self._on_timeline_range)
        self.timeline.spanChanged.connect(self._on_timeline_span)
        self.timeline.editRequested.connect(self.edit_media_note)
        self.timeline.deleteRequested.connect(self.delete_media_note)
        self.tl_scroll = QScrollArea()
        self.tl_scroll.setWidget(self.timeline)
        self.tl_scroll.setWidgetResizable(True)
        self.tl_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._fit_timeline_height()
        lay.addWidget(self.tl_scroll)
        # Courbes physiologiques alignées sur la ligne de temps (enregistrement lié à ce média)
        self.physio_strip_label = QLabel("")
        self.physio_strip_label.setVisible(False)
        lay.addWidget(self.physio_strip_label)
        self.physio_strip = SignalStrip(label_w=CodingTimeline.LABEL_W, follow=True)
        self.physio_strip.LANE_H = 38
        self.physio_strip.setVisible(False)
        self.physio_strip.seekRequested.connect(self.player.setPosition)
        self.timeline.viewChanged.connect(self.physio_strip.set_view)
        lay.addWidget(self.physio_strip)

        self.notes_list = QListWidget()
        self.notes_list.setMaximumHeight(120)
        self.notes_list.itemDoubleClicked.connect(self.jump_to_media_note)
        self.notes_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.notes_list.customContextMenuRequested.connect(self._notes_menu)
        lay.addWidget(self.notes_list)
        return w

    def _build_transcript_panel(self):
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        self.tr_title = QLabel(tr("<b>Verbatim synchronisé</b>"))
        self.tr_follow = QCheckBox(tr("Suivre la lecture"))
        self.tr_follow.setChecked(True)
        self.tr_follow.toggled.connect(lambda on: setattr(self.tr_view, "follow", on))
        head.addWidget(self.tr_title, 1)
        head.addWidget(self.tr_follow)
        v.addLayout(head)
        self.tr_view = TranscriptView()
        self.tr_view.lineClicked.connect(self._on_transcript_click)
        self.tr_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tr_view.customContextMenuRequested.connect(lambda p: self.text_context_menu(self.tr_view, p))
        v.addWidget(self.tr_view, 1)
        row = QHBoxLayout()
        self.tr_btn_code = QPushButton(tr("🏷️ Coder la sélection"))
        self.tr_btn_code.clicked.connect(self.code_transcript_selection)
        self.tr_btn_open = QPushButton(tr("📄 Ouvrir dans l'onglet Texte"))
        self.tr_btn_open.clicked.connect(lambda: self._tr_doc_id and self.open_document(self._tr_doc_id))
        self.tr_btn_make = QPushButton(tr("📝 Générer le verbatim"))
        self.tr_btn_make.clicked.connect(lambda: self.current_doc_id and self.generate_verbatim(self.current_doc_id))
        for b in (self.tr_btn_code, self.tr_btn_open, self.tr_btn_make):
            row.addWidget(b)
        v.addLayout(row)
        self._show_transcript(None)
        return panel

    def _show_transcript(self, doc):
        """Affiche le verbatim (ou une invitation à le générer) dans le panneau du lecteur."""
        self._tr_doc_id = doc["id"] if doc else None
        self.tr_view.set_current_line(None)
        if doc is None:
            self._tr_index = TranscriptIndex([])
            self.tr_view.setPlainText(tr("Pas encore de verbatim pour ce média.\n\nCliquez sur « 📝 Générer le verbatim » "
                                         "(Whisper) : chaque ligne horodatée sera ensuite surlignée pendant la lecture, "
                                         "et un clic sur une ligne y amènera la lecture."))
            for b, on in ((self.tr_btn_code, False), (self.tr_btn_open, False), (self.tr_btn_make, True)):
                b.setVisible(on)
            return
        content = doc["content"] or ""
        self._tr_index = TranscriptIndex(line_timings(content, self.db.get_transcript_segments(doc["id"])))
        ed = self.tr_view
        ed.blockSignals(True)
        ed.setCurrentCharFormat(clean_format())
        ed.setPlainText(content)
        ed.blockSignals(False)
        self.apply_highlights(ed, doc["id"])
        for b, on in ((self.tr_btn_code, True), (self.tr_btn_open, True), (self.tr_btn_make, False)):
            b.setVisible(on)

    def _transcript_name_candidates(self, media_name):
        return {f"Verbatim – {media_name}", trf("Verbatim – {0}", media_name)}

    def load_transcript_panel(self):
        doc = None
        if self.current_doc_kind == "media" and self.current_doc_id is not None:
            media = self.db.get_document(self.current_doc_id)
            doc = self.db.find_transcript(media["id"], self._transcript_name_candidates(media["name"]))
        self._show_transcript(doc)

    def _media_of_transcript(self, doc):
        """Média dont ce document texte est le verbatim (lien enregistré, ou nom « Verbatim – … »)."""
        if doc["source_id"] is not None:
            return doc["source_id"]
        for prefix in {"Verbatim – ", trf("Verbatim – {0}", "")}:
            if prefix and (doc["name"] or "").startswith(prefix):
                media = self.db.find_media_by_name(doc["name"][len(prefix):])
                if media is not None:
                    return media["id"]
        return None

    def _on_transcript_click(self, pos):
        t = self._tr_index.time_at_pos(pos)
        if t is not None:
            self.player.setPosition(t)
            self.timeline.set_position(t)

    def code_transcript_selection(self):
        if self._tr_doc_id is not None and self._code_in_editor(self.tr_view, self._tr_doc_id):
            self.refresh_media_notes()

    def listen_at_cursor(self):
        """Depuis un verbatim ouvert dans l'onglet Texte : lire le média à partir de la ligne du curseur."""
        if self._text_media_id is None or self.current_doc_id is None:
            return
        doc = self.db.get_document(self.current_doc_id)
        index = TranscriptIndex(line_timings(doc["content"] or "", self.db.get_transcript_segments(doc["id"])))
        t = index.time_at_pos(self.editor.textCursor().position())
        self._pending_seek = (0 if t is None else t, None)
        self._play_after_seek = True
        self.open_document(self._text_media_id)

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
        self.bib_table = QTableWidget(0, 7)
        self.bib_table.setHorizontalHeaderLabels([tr("ID"), tr("Clé (Zotero)"), tr("Auteurs"), tr("Année"), tr("Titre"),
                                                  tr("Source"), tr("DOI")])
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
        self.btn_connector = QPushButton(tr("🌐 Connecter le navigateur…"))
        self.btn_connector.setToolTip(tr("Extension Chrome / Edge : ajoutez un article à la bibliographie depuis "
                                         "sa page web, avec son PDF"))
        self.btn_connector.clicked.connect(self.open_connector)
        row.addWidget(self.btn_connector)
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
        self.tree.colorRequested.connect(self.choose_theme_color)
        self.tree.colorCleared.connect(lambda p: self.set_theme_color(p, None))
        self.tree.autoColorRequested.connect(self.auto_color_themes)
        self.tree.forgetRequested.connect(self.forget_theme)
        d_tree = QDockWidget(tr("Explorateur de projet"), self)
        d_tree.setWidget(self.tree)
        self.addDockWidget(Qt.LeftDockWidgetArea, d_tree)
        self.dock_tree = d_tree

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
        b_new.setToolTip(tr("Nouveau mémo (Ctrl+M)"))
        b_save = QPushButton(tr("💾 Sauver"))
        b_save.clicked.connect(self.save_memo)
        b_save.setToolTip(tr("Enregistrer le mémo (Ctrl+S)"))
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
        m.addAction(QAction(tr("📄 Créer un rapport…"), self, triggered=self.open_report))
        m.addAction(QAction(tr("🕶 Anonymiser le projet (copie)…"), self, triggered=self.open_anonymize))
        m.addAction(QAction(tr("🔑 Ouvrir une clé d'anonymisation…"), self,
                            triggered=lambda: anonymize_window.open_key(self)))
        m.addSeparator()
        m.addAction(QAction(tr("🤖 Assistant IA externe (MCP)…"), self, triggered=self.open_mcp_settings))
        m.addAction(QAction(tr("🤖 Suggestions de codage de l'assistant…"), self, triggered=self.open_mcp_suggestions))
        m.addSeparator()
        m.addAction(QAction(tr("Quitter"), self, triggered=self.close))

        cod = self.menuBar().addMenu(tr("&Codage"))
        self.coder_menu = cod.addMenu(tr("Qui code en ce moment"))
        self.coder_group = QActionGroup(self)
        self.act_all_coders = QAction(tr("Afficher les codages de tout le monde"), self, checkable=True)
        self.act_all_coders.setToolTip(tr("Décoché, vous ne voyez que vos propres codages (codage en aveugle)."))
        self.act_all_coders.triggered.connect(self.set_show_all_coders)
        cod.addAction(self.act_all_coders)
        cod.addSeparator()
        cod.addAction(QAction(tr("Ajouter une personne…"), self, triggered=self.add_coder))
        cod.addAction(QAction(tr("Changer le nom de la personne active…"), self, triggered=self.rename_active_coder))
        cod.addAction(QAction(tr("Retirer une personne et ses codages…"), self, triggered=self.remove_coder))
        cod.addSeparator()
        cod.addAction(QAction(tr("📤 Préparer une copie à coder…"), self, triggered=self.export_coding_copy))
        cod.addAction(QAction(tr("📥 Importer les codages d'une copie…"), self, triggered=self.import_codings))
        cod.addAction(QAction(tr("🤝 Accord inter-codeurs…"), self, triggered=self.open_agreement))
        self.coder_label = QLabel()
        self.statusBar().addPermanentWidget(self.coder_label)
        self.refresh_coders()

        vid = self.menuBar().addMenu(tr("&Vidéo"))
        vid.addAction(QAction(tr("🎯 Suivre un objet dans la vidéo ouverte…"), self, triggered=self.start_tracking))
        vid.addAction(QAction(tr("🎥 Multi-caméras synchronisées…"), self, triggered=self.open_multicam))
        vid.addAction(QAction(tr("😶 Flouter les visages…"), self, triggered=self.open_face_blur))

        v = self.menuBar().addMenu(tr("Afficha&ge"))
        a = QAction(tr("🔍 Chercher un outil ou une commande…"), self, triggered=self.open_command_palette)
        a.setShortcut(QKeySequence("Ctrl+P"))
        a.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        v.addAction(a)
        mm_menu = v.addMenu(tr("Espaces de travail du projet"))
        self.module_actions = {}
        for key, icon, label, tip in modules():
            act = QAction(f"{icon} {label}", self, checkable=True)
            act.setChecked(True)
            act.setToolTip(tip)
            act.toggled.connect(lambda on, k=key: self.toggle_module(k, on))
            mm_menu.addAction(act)
            self.module_actions[key] = act
        mm_menu.addSeparator()
        mm_menu.addAction(QAction(tr("Choisir les espaces de travail…"), self, triggered=self.ask_modules))
        v.addSeparator()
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
        a = QAction(tr("⌨️ Raccourcis clavier"), self, triggered=self.show_shortcuts)
        a.setShortcut(QKeySequence("Ctrl+/"))
        a.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        h.addAction(a)
        h.addAction(QAction(tr("🧭 Quel test choisir ?…"), self, triggered=self.open_test_chooser))
        h.addAction(QAction(tr("🎓 Demander au tuteur…"), self, triggered=lambda: self.open_tutor_popup(
            self, tr("Question libre"), "", None)))
        h.addSeparator()
        h.addAction(QAction(tr("Changer de niveau…"), self, triggered=self.change_level))
        h.addAction(QAction(tr("🧪 Créer un projet d'entraînement…"), self, triggered=self.create_practice_project))
        h.addAction(QAction(tr("Réinitialiser ma progression"), self, triggered=self.reset_progress))

    # ================================================================== personnes qui codent
    def refresh_coders(self):
        coders, active, show_all = self.db.get_coders(), self.db.active_coder(), self.db.show_all_coders()
        self.coder_menu.clear()
        for act in self.coder_group.actions():
            self.coder_group.removeAction(act)
            act.deleteLater()
        for c in coders:
            act = QAction(c["name"], self, checkable=True)
            act.setChecked(c["id"] == active)
            act.triggered.connect(lambda _=False, i=c["id"]: self.switch_coder(i))
            self.coder_group.addAction(act)
            self.coder_menu.addAction(act)
        self.act_all_coders.setChecked(show_all)
        self.act_all_coders.setEnabled(len(coders) > 1)
        text = trf("✍ {0}", self.db.coder_name(active))
        if len(coders) > 1:
            text += " · " + (tr("codages de tout le monde") if show_all else tr("vos codages seulement"))
        self.coder_label.setText(text)

    def _coding_view_changed(self):
        """La personne active ou les codages visibles ont changé : tout ce qui affiche des codages est relu."""
        self._undo_stack.clear()
        self.refresh_coders()
        self.refresh_all()
        if self.current_doc_kind == "text":
            self.apply_highlights()
        if self._tr_doc_id is not None:
            self.apply_highlights(self.tr_view, self._tr_doc_id)
        self.video_view.clear_drawings()
        self._shown_note_id = None
        self.refresh_media_notes()
        self.q_result.clear()
        self.multimodal_workspace.reload_codes()

    def switch_coder(self, coder_id):
        """Change de personne ; ses codages seuls sont affichés, pour ne pas l'influencer."""
        self.db.set_active_coder(coder_id)
        self.db.set_show_all_coders(False)
        self._coding_view_changed()

    def set_show_all_coders(self, on):
        self.db.set_show_all_coders(on)
        self._coding_view_changed()

    def add_coder(self):
        name, ok = QInputDialog.getText(self, tr("Ajouter une personne"),
                                        tr("Nom ou initiales de la personne qui va coder :"))
        if not ok:
            return
        try:
            coder_id = self.db.add_coder(name)
        except ValueError as exc:
            QMessageBox.warning(self, tr("Ajouter une personne"), str(exc))
            return
        self.switch_coder(coder_id)

    def rename_active_coder(self):
        coder_id = self.db.active_coder()
        name, ok = QInputDialog.getText(self, tr("Changer le nom"), tr("Nom ou initiales :"),
                                        text=self.db.coder_name(coder_id))
        if not ok:
            return
        try:
            self.db.rename_coder(coder_id, name)
        except ValueError as exc:
            QMessageBox.warning(self, tr("Changer le nom"), str(exc))
            return
        self._coding_view_changed()

    def remove_coder(self):
        coders, counts = self.db.get_coders(), self.db.coder_code_counts()
        if len(coders) < 2:
            QMessageBox.information(self, tr("Retirer une personne"), tr("Ce projet n'a qu'une seule personne."))
            return
        labels = [trf("{0} ({1} codage(s))", c["name"], counts[c["id"]]) for c in coders]
        label, ok = QInputDialog.getItem(self, tr("Retirer une personne"), tr("Personne à retirer :"), labels, 0, False)
        if not ok:
            return
        coder = coders[labels.index(label)]
        if QMessageBox.warning(self, tr("Retirer une personne"), trf(
                "Supprimer « {0} » et ses {1} codage(s) ? Cette action est définitive.", coder["name"], counts[coder["id"]]),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        self.db.remove_coder(coder["id"])
        self._coding_view_changed()

    def forget_theme(self, path):
        if self.db.forget_theme(path):
            self.refresh_tree()
            self.refresh_theme_combos()
        else:
            QMessageBox.information(self, tr("Livre de codes"), trf(
                "« {0} » est utilisé par au moins un codage (le vôtre ou celui d'une autre personne) : il reste dans le "
                "livre de codes.", path))

    def export_coding_copy(self):
        agreement_window.export_coding_copy(self, self.db)

    def import_codings(self):
        if agreement_window.import_codings(self, self.db):
            self._coding_view_changed()

    def open_agreement(self):
        if self.agreement is None:
            self.agreement = agreement_window.AgreementWindow(self.db, self)
            self.agreement.unitRequested.connect(self.open_unit)
        self.agreement.reload()
        self.agreement.show()
        self.agreement.raise_()
        self.agreement.activateWindow()

    def open_unit(self, doc_id, start, end):
        """Ouvre le passage (texte) ou l'instant (média) d'un désaccord."""
        doc = self.db.get_document(doc_id)
        if doc is None:
            return
        if doc["kind"] != "text":
            self.open_media_time(doc_id, start)
            return
        self.open_document(doc_id)
        cursor = self.editor.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()

    def open_face_blur(self):
        """Vidéo ouverte, sinon un fichier au choix ; le résultat est toujours une nouvelle vidéo."""
        title = tr("Flouter les visages")
        if importlib.util.find_spec("cv2") is None:
            QMessageBox.warning(self, title, tr("Le floutage des visages demande OpenCV (pip install "
                                                "opencv-contrib-python)."))
            return
        doc = self.db.get_document(self.current_doc_id) if self.current_doc_id is not None else None
        path = doc["media_path"] if doc and doc["kind"] == "video" else ""
        if not path or not os.path.exists(path):
            path, _ = QFileDialog.getOpenFileName(self, title, os.path.dirname(os.path.abspath(self.db_path)),
                                                  tr("Médias") + " (" + " ".join(f"*{e}" for e in sorted(VIDEO_EXT)) + ")")
            if not path:
                return
        self.player.pause()
        import face_window
        dlg = face_window.FaceBlurWindow(path, self.start_worker, self)
        dlg.detect()
        dlg.exec()

    def open_report(self):
        self.quant_workspace.flush()
        report_window.ReportWindow(self.db, self.bib_style.currentText(), self).exec()

    def open_anonymize(self):
        if not self.db.get_documents() and not self.db.get_memos():
            QMessageBox.information(self, tr("Anonymiser le projet"), tr("Ce projet ne contient aucun texte."))
            return
        anonymize_window.AnonymizeWindow(self.db, self.start_worker, self).exec()

    def _may_change(self, row):
        """Confirme avant de toucher au codage d'une autre personne (cela changerait la comparaison)."""
        if row is None or row["coder_id"] == self.db.active_coder():
            return True
        return QMessageBox.question(self, tr("Codage d'une autre personne"), trf(
            "« {0} » a été codé par {1}. Le modifier ou le supprimer changera ses codages. Continuer ?",
            row["name"], row["coder"])) == QMessageBox.StandardButton.Yes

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
        self.physio_workspace.help_provider = self.help_provider
        self.multimodal_workspace.help_provider = self.help_provider
        self.multimodal_workspace.tutor_hook = self.open_tutor_popup
        self.physio_workspace.tutor_hook = self.open_tutor_popup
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
            target = {"eeg": self.eeg_workspace, "eye": self.eye_workspace, "physio": self.physio_workspace,
                      "rct": self.rct_workspace}.get(action.split(":", 1)[0],
                                                                                 self.quant_workspace)
            self.show_widget(target)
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

    def show_widget(self, w):
        """Affiche une page, en passant à son espace de travail (réaffiché s'il était masqué)."""
        self.tabs.setCurrentWidget(w)

    def current_tab_text(self):
        """Page affichée, précédée de son espace s'il en a plusieurs (« 🧬 Biosignaux › 🧠 EEG »)."""
        return self.tabs.current_text()

    # ---- modules du projet (espaces de travail affichés)
    def visible_modules(self):
        return [k for k in self.tabs.groups() if self.tabs.is_group_visible(k)]

    def set_modules(self, keys, save=True):
        keys = [k for k in self.tabs.groups() if k in set(keys)] or ["qual"]
        for k in self.tabs.groups():
            self.tabs.set_group_visible(k, k in keys)
        for k, act in getattr(self, "module_actions", {}).items():
            act.blockSignals(True)
            act.setChecked(k in keys)
            act.blockSignals(False)
        if save:
            self.db.set_metadata(MODULES_KEY, json.dumps(keys))

    def _apply_modules(self):
        """Espaces enregistrés pour ce projet ; tous pour un projet existant sans réglage ; pour un projet
        vide, on demande à quoi il servira."""
        try:
            saved = json.loads(self.db.get_metadata(MODULES_KEY) or "null")
        except ValueError:
            saved = None
        if isinstance(saved, list):
            self.set_modules(saved, save=False)
            return
        self.set_modules(self.tabs.groups(), save=False)
        if not any(self.db.module_content().values()):
            QTimer.singleShot(0, self.ask_modules)

    def ask_modules(self):
        """Fenêtre « À quoi servira ce projet ? » (non bloquante)."""
        dlg = ModulesDialog([(k, f"{icon} {label}", tip) for k, icon, label, tip in modules()],
                            self.visible_modules(), self)
        dlg.accepted.connect(lambda: self.set_modules(dlg.selected()))
        dlg.rejected.connect(lambda: self.set_modules(self.visible_modules()))
        self._modules_dialog = dlg
        dlg.open()

    def toggle_module(self, key, on):
        keys = set(self.visible_modules())
        keys.add(key) if on else keys.discard(key)
        if not keys:
            self.module_actions[key].setChecked(True)
            return
        self.set_modules(keys)
        if on:
            self.tabs.show_group(key)

    # ---- raccourcis clavier
    def shortcut_sections(self):
        """Liste des raccourcis, pour l'aide-mémoire (Aide › Raccourcis clavier)."""
        return [
            (tr("Général"), [
                ("Ctrl+P", tr("Chercher un outil, une commande ou une leçon")),
                ("Ctrl+/", tr("Cet aide-mémoire")),
                ("F1", tr("Centre d'apprentissage")),
                ("Ctrl+I", tr("Importer des documents")),
                (tr("Ctrl+Maj+1 … 5"), tr("Aller à l'espace de travail 1 à 5 de la barre de gauche")),
                (tr("Ctrl+Tab / Ctrl+Maj+Tab"), tr("Sous-onglet suivant / précédent")),
            ]),
            (tr("Codage du texte (onglet Texte et verbatim du lecteur)"), [
                ("Ctrl+K", tr("Coder la sélection (choisir le thème)")),
                ("Ctrl+1 … 9", tr("Coder la sélection avec le thème récent 1 à 9 (ordre du clic droit)")),
                ("Ctrl+Z", tr("Annuler le dernier codage ou la dernière annotation de la séance")),
                (tr("Clic droit"), tr("Coder, recoder avec un thème récent, retirer un codage")),
            ]),
            (tr("Vidéo et audio (Multimédia et Vue synchronisée)"), [
                (tr("Espace"), tr("Lecture / pause")),
                ("← / →", tr("Reculer / avancer de 5 s")),
                (tr("Maj") + " + ← / →", tr("Reculer / avancer de 1 s")),
                (tr(", / ."), tr("Image précédente / suivante (met en pause)")),
                ("M", tr("Annoter ce moment (ou l'intervalle sélectionné)")),
                (tr("I puis O"), tr("Début puis fin d'un intervalle, puis annotation")),
            ]),
            (tr("Journal (mémos)"), [
                ("Ctrl+M", tr("Nouveau mémo")),
                ("Ctrl+S", tr("Enregistrer le mémo")),
            ]),
        ]

    def show_shortcuts(self):
        ShortcutsDialog(self.shortcut_sections(), self).exec()

    def _install_shortcuts(self):
        for n in range(1, 10):
            QShortcut(QKeySequence(f"Ctrl+{n}"), self, activated=lambda n=n: self.code_with_recent(n))
        for n in range(1, 6):
            QShortcut(QKeySequence(f"Ctrl+Shift+{n}"), self, activated=lambda n=n: self.go_to_workspace(n))
        QShortcut(QKeySequence("Ctrl+Tab"), self, activated=lambda: self.next_subtab(1))
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, activated=lambda: self.next_subtab(-1))
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self.undo_last_coding)
        QShortcut(QKeySequence("Ctrl+M"), self, activated=self.start_new_memo)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_memo_shortcut)
        QShortcut(QKeySequence("Ctrl+/"), self, activated=self.show_shortcuts)
        QApplication.instance().installEventFilter(self)

    def _coding_editor(self):
        """Éditeur où coder au clavier : le verbatim du lecteur s'il a une sélection, sinon le texte."""
        if self.tabs.currentIndex() == TAB_MEDIA and self._tr_doc_id is not None:
            return self.tr_view, self._tr_doc_id
        if self.tabs.currentIndex() == TAB_TEXT and self.current_doc_kind == "text" and self.current_doc_id:
            return self.editor, self.current_doc_id
        return None, None

    def code_with_recent(self, n):
        editor, doc_id = self._coding_editor()
        if editor is None or not editor.textCursor().hasSelection():
            self.statusBar().showMessage(tr("Sélectionnez d'abord un passage dans le texte ou le verbatim."), 4000)
            return
        recent = self.recent_themes()
        if n > len(recent):
            self.statusBar().showMessage(trf("Pas de thème récent n° {0} : codez d'abord avec Ctrl+K.", n), 4000)
            return
        if self._code_in_editor(editor, doc_id, recent[n - 1]):
            self._editor_coded(editor)
            self.statusBar().showMessage(trf("Codé avec « {0} »", recent[n - 1]), 3000)

    def undo_last_coding(self):
        while self._undo_stack:
            kind, item_id, editor, doc_id = self._undo_stack.pop()
            if kind == "code":
                row = next((r for r in self.db.get_codes(doc_id) if r["id"] == item_id), None)
                if row is None:
                    continue
                self.remove_code(editor, doc_id, item_id)
                self.statusBar().showMessage(trf("Codage annulé : « {0} »", row["name"]), 4000)
                return
            row = self.db.get_video_code(item_id)
            if row is None:
                continue
            self.db.delete_video_code(item_id)
            self.refresh_media_notes()
            self.refresh_tree()
            self.refresh_theme_combos()
            self.statusBar().showMessage(trf("Annotation annulée : « {0} »", row["name"]), 4000)
            return
        self.statusBar().showMessage(tr("Rien à annuler."), 3000)

    def go_to_workspace(self, n):
        keys = [k for k in self.tabs.groups() if self.tabs.is_group_visible(k)]
        if n <= len(keys):
            self.tabs.show_group(keys[n - 1])

    def next_subtab(self, step):
        g = self.tabs.current_group()
        if g is None:
            return
        tw = self.tabs.group_tabs(g)
        if tw.count() > 1:
            tw.setCurrentIndex((tw.currentIndex() + step) % tw.count())

    def start_new_memo(self):
        self.new_memo()
        self.dock_memo.show()
        self.dock_memo.raise_()
        self.memo_title.setFocus()

    def save_memo_shortcut(self):
        if self.memo_title.text().strip() or self.memo_editor.toPlainText().strip():
            self.save_memo()
            self.statusBar().showMessage(tr("Mémo enregistré."), 3000)

    @staticmethod
    def _typing_widget(w):
        """Vrai si le widget attend du texte (les touches vont à lui, pas au lecteur)."""
        if isinstance(w, (QLineEdit, QAbstractSpinBox)):
            return True
        if isinstance(w, (QTextEdit, QPlainTextEdit)):
            return not w.isReadOnly()
        if isinstance(w, QComboBox):
            return w.isEditable()
        return isinstance(w, QAbstractItemView) and w.state() == QAbstractItemView.State.EditingState

    def eventFilter(self, obj, ev):
        """Touches du lecteur (Espace, flèches, virgule/point, M, I, O) quand Multimédia ou la Vue synchronisée
        est affichée et que l'on n'est pas en train de saisir du texte."""
        if ev.type() != QEvent.Type.KeyPress or not self.isActiveWindow():
            return False
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            return False
        page = self.tabs.currentWidget()
        media = page is not None and self.tabs.currentIndex() == TAB_MEDIA and self.current_doc_kind == "media"
        sync = page is getattr(self, "multimodal_workspace", None)
        if not (media or sync) or self._typing_widget(QApplication.focusWidget()):
            return False
        mods = ev.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        if mods not in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier):
            return False
        return self.media_key(ev.key(), bool(mods & Qt.KeyboardModifier.ShiftModifier), sync)

    def _frame_ms(self):
        try:
            fps = float(self.player.metaData().value(QMediaMetaData.Key.VideoFrameRate) or 0)
        except (TypeError, ValueError):
            fps = 0
        return 1000.0 / fps if fps > 1 else 40.0

    def media_key(self, key, shift, sync=False):
        """Action d'une touche du lecteur ; True si elle a été utilisée."""
        if sync:
            mm = self.multimodal_workspace
            pos, seek, toggle = mm.position, mm.seek, mm.toggle_play
            frame = 40.0
        else:
            pos, seek, toggle = self.player.position(), self.player.setPosition, self.toggle_play
            frame = self._frame_ms()
        K = Qt.Key
        if key == K.Key_Space:
            toggle()
        elif key in (K.Key_Left, K.Key_Right):
            step = (1000 if shift else 5000) * (-1 if key == K.Key_Left else 1)
            seek(max(0, int(pos + step)))
        elif key in (K.Key_Comma, K.Key_Period, K.Key_Less, K.Key_Greater):
            if sync:
                mm.pause()
            else:
                self.player.pause()
            step = -frame if key in (K.Key_Comma, K.Key_Less) else frame
            seek(max(0, int(round(pos + step))))
        elif sync:
            return False
        elif key == K.Key_M:
            self.add_media_note()
        elif key == K.Key_I:
            self._mark_in = pos
            self.timeline.clear_selection()
            self.statusBar().showMessage(trf("Début de l'intervalle : {0} (O pour la fin)", mmss(pos)), 6000)
        elif key == K.Key_O:
            if self._mark_in is None or pos <= self._mark_in:
                self.statusBar().showMessage(tr("Posez d'abord le début avec I, puis avancez la lecture."), 4000)
                return True
            self.player.pause()
            self.timeline.set_selection(self._mark_in, pos)
            self._mark_in = None
            self.add_media_note()
        else:
            return False
        return True

    # ---- recherche rapide (Ctrl+P)
    def palette_entries(self):
        entries = []
        for i in range(self.tabs.count()):
            key = self.tabs.group_of(i)
            where = self.tabs.group_label(key)
            if not self.tabs.is_group_visible(key):
                where += " " + tr("(masqué : sera réaffiché)")
            entries.append((trf("Aller à : {0}", self.tabs.tabText(i)), where,
                            lambda i=i: self.tabs.setCurrentIndex(i)))

        def walk(menu, path, page):
            for act in menu.actions():
                if act.isSeparator() or not act.isVisible():
                    continue
                text = act.text().replace("&", "").strip()
                if act.menu() is not None:
                    walk(act.menu(), path + [text], page)
                elif text and act.isEnabled():
                    def run(a=act, p=page):
                        if p is not None:
                            self.tabs.setCurrentWidget(p)
                        a.trigger()
                    entries.append((text, " › ".join(path), run))
        walk(self.menuBar(), [tr("Menu")], None)
        for page in (self.quant_workspace, self.eeg_workspace, self.eye_workspace, self.physio_workspace,
                     self.rct_workspace):
            i = self.tabs.indexOf(page)
            walk(page.menubar, [self.tabs.group_label(self.tabs.group_of(i)), self.tabs.tabText(i)], page)
        seen = {e[0] for e in entries}
        for i in range(self.tabs.count()):
            page = self.tabs.widget(i)
            for b in page.findChildren(QPushButton):
                text = b.text().replace("&", "").strip()
                if len([c for c in text if c.isalpha()]) < 3 or text in seen or not b.isEnabled():
                    continue
                seen.add(text)
                entries.append((text, f"{self.tabs.group_label(self.tabs.group_of(i))} › {self.tabs.tabText(i)}",
                                lambda b=b, i=i: (self.tabs.setCurrentIndex(i), b.click())))
        for lesson in self.learning.lessons:
            entries.append((trf("🎓 Leçon : {0}", lesson.title), tr("Centre d'apprentissage"),
                            lambda lid=lesson.id: (self.show_learning(), self.learning.open_lesson(lid))))
        return entries

    def open_command_palette(self):
        dlg = CommandPalette(self.palette_entries(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.chosen is not None:
            QTimer.singleShot(0, dlg.chosen)

    def tutorial_target(self, name):
        """Zone de l'interface désignée par une ligne « cible: » d'une leçon → (widget, QRect | None)."""
        if not name:
            return None
        ws = self.quant_workspace
        if name.startswith(("tab:", "quant_tab:")):
            name = name.replace("tab:", "onglet:", 1)
        if name.startswith("onglet:"):
            key = name.split(":", 1)[1].strip().lower()
            for i in range(self.tabs.count()):     # l'icône de l'espace d'abord, puis le sous-onglet
                if key in self.tabs.tabText(i).lower():
                    g = self.tabs.group_of(i)
                    if not self.tabs.is_group_visible(g):     # une leçon réaffiche un module masqué
                        self.set_modules(self.visible_modules() + [g])
                    return self.tabs.page_target(i)
            for g in self.tabs.groups():
                if key in self.tabs.group_label(g).lower():
                    if not self.tabs.is_group_visible(g):
                        self.set_modules(self.visible_modules() + [g])
                    return self.tabs.group_button(g), self.tabs.group_button(g).rect()
            return None
        if name.startswith("quant_onglet:"):
            key = name.split(":", 1)[1].strip().lower()
            for i in range(ws.tabs.count()):
                if key in ws.tabs.tabText(i).lower():
                    return ws.tabs.tabBar(), ws.tabs.tabBar().tabRect(i)
            return None
        widgets = {
            "arbre": self.tree, "editeur": self.editor, "bouton_importer": self.btn_import,
            "bouton_coder": self.btn_code, "media": self.video_view, "notes_media": self.notes_list, "ligne_temps": self.timeline, "verbatim_media": self.tr_view,
            "autocodage": self.q_word, "cooccurrence": self.q_a, "resultats_requete": self.q_result,
            "matrice": self.heatmap, "bibliographie": self.bib_table, "memos": self.memo_editor,
            "liste_memos": self.memo_list, "ia": self.chat, "onglets": self.tabs.sidebar, "recherche": self.tabs.search_button,
            "quant_menus": ws.menubar, "quant_jeu": ws.ds_combo, "quant_onglets": ws.tabs.tabBar(),
            "quant_donnees": ws.data_view, "quant_variables": ws.var_view, "quant_resultats": ws.output,
            "quant_plan": ws.outline, "apprentissage": self.learning.stack, "tuteur": self.learning.chat.input,
            "niveau": self.learning.level_combo,
            "eeg_menus": self.eeg_workspace.menubar, "eeg_signal": self.eeg_workspace.view,
            "eeg_liste": self.eeg_workspace.rec_combo, "eeg_etapes": self.eeg_workspace.steps_list,
            "oculo_menus": self.eye_workspace.menubar, "oculo_stimulus": self.eye_workspace.view,
            "oculo_liste": self.eye_workspace.rec_combo, "oculo_zones": self.eye_workspace.aoi_list,
            "oculo_essai": self.eye_workspace.trial_combo,
            "physio_menus": self.physio_workspace.menubar, "physio_signal": self.physio_workspace.view,
            "physio_liste": self.physio_workspace.rec_combo, "physio_evenements": self.physio_workspace.events_list,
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
        lines.append(trf("Onglet actif : {0}", self.current_tab_text()))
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
        self.api_worker = APIServerWorker(self.db_path, tokens=connector_window.saved_tokens())
        self.api_worker.error.connect(lambda m: self.statusBar().showMessage(m, 8000))
        self.api_worker.captured.connect(self._on_web_capture)
        self.api_worker.paired.connect(
            lambda token: connector_window.save_tokens(connector_window.saved_tokens() + [token]))
        self.api_worker.mcpAccess.connect(self._on_mcp_access)
        self.api_worker.mcpSuggestion.connect(self._on_mcp_suggestion)
        self.apply_mcp_config()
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
        self.tree.populate(self.db.get_documents(), self.db.get_theme_names(), self.db.get_video_theme_names(),
                           self.db.get_theme_colors())

    def refresh_theme_combos(self):
        themes = self.db.get_theme_names()
        for combo in (self.q_theme, self.q_a, self.q_b):
            current = combo.currentText()
            combo.clear()
            combo.addItems(themes)
            combo.setCurrentText(current if combo.isEditable() else (current if current in themes else ""))

    def _on_tab_changed(self, idx):
        if self.tabs.widget(idx) is getattr(self, "multimodal_workspace", None):
            self.multimodal_workspace.refresh_references()
        elif hasattr(self, "multimodal_workspace"):
            self.multimodal_workspace.pause()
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
        self.doc_label.setText(doc["name"])
        if doc["kind"] in ("video", "audio"):
            self.current_doc_kind = "media"
            path = doc["media_path"]
            if not os.path.exists(path):
                path = self._locate_media(doc) or path
            self._shown_note_id = None
            self.video_view.clear_drawings()
            url = QUrl.fromLocalFile(path)
            same = self.player.source() == url
            self.player.setSource(url)
            if same and self._pending_seek:                # même fichier : Qt ne renvoie pas « LoadedMedia »
                self._on_media_status(QMediaPlayer.MediaStatus.LoadedMedia)
            self.load_transcript_panel()
            self.btn_track.setEnabled(doc["kind"] == "video")
            self._tracks = self.db.get_video_tracks(doc_id)
            self._hidden_tracks = set()
            self.video_view.set_track_overlay([])
            total = max(self.media_split.width(), 600)        # vidéo : image en grand ; audio : verbatim en grand
            share = 0.6 if doc["kind"] == "video" else 0.25
            self.media_split.setSizes([int(total * share), total - int(total * share)])
            self.refresh_media_notes()
            self.load_physio_strip()
            self.btn_listen.setVisible(False)
            self.tabs.setCurrentIndex(TAB_MEDIA)
        else:
            self.current_doc_kind = "text"
            self.load_text_document(doc["content"] or "")
            self._text_media_id = self._media_of_transcript(doc)
            self.btn_listen.setVisible(self._text_media_id is not None)
            self.tabs.setCurrentIndex(TAB_TEXT)

    def _locate_media(self, doc):
        """Média déplacé, ou projet venu d'un autre ordinateur : cherche à côté du projet, puis demande où il est."""
        name = re.split(r"[\\/]", doc["media_path"])[-1]
        folder = os.path.dirname(os.path.abspath(self.db_path))
        path = os.path.join(folder, name or doc["name"])
        # copie anonymisée : le lien a été retiré ; on ne reprend jamais seul un original trouvé à côté
        if not name or not os.path.exists(path):
            if QMessageBox.question(self, tr("Fichier introuvable"), trf(
                    "Le fichier multimédia est introuvable :\n{0}\n\nVoulez-vous indiquer où il se trouve ?",
                    doc["media_path"] or doc["name"])) != QMessageBox.StandardButton.Yes:
                return None
            exts = VIDEO_EXT if doc["kind"] == "video" else AUDIO_EXT
            path, _ = QFileDialog.getOpenFileName(self, trf("Où se trouve {0} ?", name or doc["name"]), folder,
                                                  tr("Médias") + " (" + " ".join(f"*{e}" for e in sorted(exts)) + ")")
            if not path:
                return None
        self.db.set_media_path(doc["id"], path)
        return path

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
        if doc_id == self._tr_doc_id:
            self.load_transcript_panel()
            self.refresh_media_notes()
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
            return self.db.add_media_document(name, "video", path)
        if ext in AUDIO_EXT:
            return self.db.add_media_document(name, "audio", path)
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
        self._code_in_editor(self.editor, self.current_doc_id)

    def _code_in_editor(self, editor, doc_id, theme_name=None):
        """Code la sélection d'un éditeur (onglet Texte ou verbatim du lecteur) ; True si un code a été créé.
        Sans `theme_name`, le thème est demandé."""
        cursor = editor.textCursor()
        if not cursor.hasSelection():
            return False
        raw = cursor.selectedText().replace("\u2029", "\n").replace("\u2028", "\n")
        segment = raw.strip()
        if not segment:
            return False
        # positions QTextCursor (unités UTF-16) de l'extrait sans les espaces de bord
        start = cursor.selectionStart() + utf16_len(raw[:len(raw) - len(raw.lstrip())])
        end = start + utf16_len(segment)
        theme_name = theme_name or self._ask_theme()
        if not theme_name:
            return False
        code_id = self.db.add_code(doc_id, theme_name, segment, start, end, "manual")
        self._undo_stack.append(("code", code_id, editor, doc_id))
        self._remember_theme(theme_name)
        # Anti « pinceau collant » (avant de surligner : setCurrentCharFormat s'applique à une sélection)
        cursor.clearSelection()
        editor.setTextCursor(cursor)
        editor.setCurrentCharFormat(clean_format())
        self.apply_highlights(editor, doc_id)
        self.refresh_tree()
        self.refresh_theme_combos()
        return True

    # ---- menu contextuel du texte : coder, recoder avec un thème récent, retirer un codage
    RECENT_KEY = "recent_themes"

    def recent_themes(self):
        try:
            names = json.loads(self.db.get_metadata(self.RECENT_KEY) or "[]")
        except ValueError:
            names = []
        existing = set(self.db.get_theme_names())
        return [n for n in names if n in existing][:9]

    def _remember_theme(self, name):
        names = [name] + [n for n in self.recent_themes() if n != name]
        self.db.set_metadata(self.RECENT_KEY, json.dumps(names[:9]))

    def _editor_doc(self, editor):
        if editor is self.editor:
            return self.current_doc_id if self.current_doc_kind == "text" else None
        return self._tr_doc_id

    def _editor_coded(self, editor):
        """Après un codage ou un retrait depuis un éditeur : mettre à jour ce qui en dépend."""
        if editor is self.tr_view:
            self.refresh_media_notes()

    def text_context_menu(self, editor, pos):
        """Clic droit dans le texte : options de codage au-dessus du menu habituel (copier, tout sélectionner…)."""
        menu = self.build_text_menu(editor, pos)
        menu.exec(editor.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def build_text_menu(self, editor, pos):
        doc_id = self._editor_doc(editor)
        menu = editor.createStandardContextMenu(pos)
        first = menu.actions()[0] if menu.actions() else None
        items = []
        if doc_id is not None and editor.textCursor().hasSelection():
            colors = self.db.get_theme_colors()
            a = QAction(tr("🏷️ Coder la sélection…") + "\tCtrl+K", menu)
            a.triggered.connect(lambda: self._code_in_editor(editor, doc_id) and self._editor_coded(editor))
            items.append(a)
            for n, name in enumerate(self.recent_themes()[:6], 1):
                a = QAction(trf("Coder avec « {0} »", name) + f"\tCtrl+{n}", menu)
                col = theme_color_of(colors, name)
                if col:
                    a.setIcon(color_swatch(col))
                a.triggered.connect(lambda _=False, n=name: self._code_in_editor(editor, doc_id, n)
                                    and self._editor_coded(editor))
                items.append(a)
            all_names = self.db.get_theme_names()
            if all_names:
                sub = QMenu(tr("Coder avec un autre thème"), menu)
                for name in all_names:
                    a = sub.addAction(name)
                    col = theme_color_of(colors, name)
                    if col:
                        a.setIcon(color_swatch(col))
                    a.triggered.connect(lambda _=False, n=name: self._code_in_editor(editor, doc_id, n)
                                        and self._editor_coded(editor))
                items.append(sub.menuAction())
        if doc_id is not None:
            at = editor.cursorForPosition(pos).position()
            sel = editor.textCursor()
            lo, hi = (sel.selectionStart(), sel.selectionEnd()) if sel.hasSelection() else (at, at + 1)
            hits = [r for r in self.db.get_codes(doc_id)
                    if r["start_pos"] is not None and r["start_pos"] < hi and r["end_pos"] > lo]
            for r in hits[:8]:
                excerpt = (r["segment"] or "").replace("\n", " ")
                excerpt = excerpt[:40] + ("…" if len(excerpt) > 40 else "")
                a = QAction(trf("✖ Retirer le codage « {0} » ({1})", r["name"], excerpt), menu)
                a.triggered.connect(lambda _=False, cid=r["id"]: self.remove_code(editor, doc_id, cid))
                items.append(a)
        if items:
            for a in items:
                menu.insertAction(first, a)
            menu.insertSeparator(first)
        return menu

    def remove_code(self, editor, doc_id, code_id):
        if not self._may_change(self.db.get_code(code_id)):
            return
        self.db.delete_code(code_id)
        self.apply_highlights(editor, doc_id)
        self.refresh_tree()
        self.refresh_theme_combos()
        self._editor_coded(editor)

    def apply_highlights(self, ed=None, doc_id=None):
        """Réapplique les surlignages depuis la base (robuste aux sauts de ligne des PDF), dans la couleur de
        chaque thème. Là où plusieurs thèmes se chevauchent : couleur mêlée, soulignement pointillé, et la liste
        des thèmes en info-bulle. Par défaut : document texte de l'onglet Texte ; sinon l'éditeur et le document
        donnés (verbatim du lecteur)."""
        if ed is None:
            if self.current_doc_id is None or self.current_doc_kind != "text":
                return
            ed, doc_id = self.editor, self.current_doc_id
        doc = ed.document()
        spans = []                                       # (début, fin, thème)
        show_who = self.db.show_all_coders() and len(self.db.get_coders()) > 1
        n_chars = doc.characterCount() - 1
        for row in self.db.get_codes(doc_id):
            seg = (row["segment"] or "").replace("\u2029", "\n").strip()
            name = (row["name"], row["coder"]) if show_who else (row["name"], None)
            if row["start_pos"] is not None and row["end_pos"] <= n_chars:
                c = QTextCursor(doc)
                c.setPosition(row["start_pos"])
                c.setPosition(row["end_pos"], QTextCursor.MoveMode.KeepAnchor)
                if c.selectedText().split() == seg.split():      # le texte n'a pas changé à cet endroit
                    spans.append((row["start_pos"], row["end_pos"], name))
                    continue
            # extrait sans position (non retrouvé à la conversion) ou texte modifié : recherche tolérante
            parts = [re.escape(p.strip()) for p in re.split(r"\s*\n\s*", seg) if p.strip()]
            if not parts:
                continue
            rx = QRegularExpression(r"\s+".join(parts))
            pos, found = 0, False
            while True:
                c = doc.find(rx, pos)
                if c.isNull():
                    break
                spans.append((c.selectionStart(), c.selectionEnd(), name))
                found = True
                pos = max(c.selectionEnd(), pos + 1)
            if not found:                # plusieurs blocs : repli sur le texte brut du document
                spans += [(a, b, name) for a, b in self._highlight_fallback(doc, seg)]
        colors = self.db.get_theme_colors()
        default = theme.color("highlight")
        ed.blockSignals(True)
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        try:
            clear = QTextCharFormat()
            clear.setBackground(QBrush(Qt.GlobalColor.transparent))
            clear.setUnderlineStyle(QTextCharFormat.UnderlineStyle.NoUnderline)
            clear.setToolTip("")
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.mergeCharFormat(clear)
            for a, b, pairs in self._overlap_segments(spans):
                names = {n for n, _coder in pairs}
                cols = sorted({theme_color_of(colors, n) or default for n in names})
                fmt = QTextCharFormat()
                fmt.setBackground(QColor(default) if cols == [default] else highlight_color(cols))
                fmt.setToolTip("\n".join(sorted((f"{n} ({c})" if c else n for n, c in pairs), key=str.casefold)))
                if len(names) > 1:
                    fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.DotLine)
                    fmt.setUnderlineColor(QColor(theme.color("strong")))
                c = QTextCursor(doc)
                c.setPosition(a)
                c.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
                c.mergeCharFormat(fmt)
        finally:
            cursor.endEditBlock()
            ed.blockSignals(False)

    @staticmethod
    def _overlap_segments(spans):
        """Découpe des extraits qui peuvent se chevaucher en morceaux consécutifs → [(début, fin, {thèmes})]."""
        cuts = sorted({p for a, b, _ in spans for p in (a, b)})
        out = []
        for a, b in zip(cuts, cuts[1:]):
            names = {n for s, e, n in spans if s < b and e > a}
            if names:
                out.append((a, b, names))
        return out

    @staticmethod
    def _highlight_fallback(doc, seg):
        tokens = seg.split()
        if not tokens:
            return []
        rx = re.compile(r"\s+".join(re.escape(t) for t in tokens))
        return [(m.start(), m.end()) for m in rx.finditer(doc.toPlainText())]

    # ---- couleurs des thèmes
    def choose_theme_color(self, path):
        colors = self.db.get_theme_colors()
        dlg = QColorDialog(QColor(theme_color_of(colors, path) or THEME_PALETTE[0]), self)
        dlg.setWindowTitle(trf("Couleur du thème « {0} »", path))
        for i, c in enumerate(THEME_PALETTE[:16]):
            QColorDialog.setCustomColor(i, QColor(c))
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selectedColor().isValid():
            self.set_theme_color(path, dlg.selectedColor().name())

    def set_theme_color(self, path, color):
        self.db.set_theme_color(path, color)
        self.refresh_theme_colors()

    def auto_color_themes(self):
        """Donne une couleur de la palette à chaque thème principal qui n'en a pas (les sous-thèmes la héritent)."""
        colors = self.db.get_theme_colors()
        used = set(colors.values())
        free = [c for c in THEME_PALETTE if c not in used] or list(THEME_PALETTE)
        roots = sorted({p.split("/")[0] for p in self.db.get_theme_names()}, key=str.casefold)
        n = 0
        for r in roots:
            if theme_color_of(colors, r) is None:
                self.db.set_theme_color(r, free[n % len(free)])
                n += 1
        self.refresh_theme_colors()

    def refresh_theme_colors(self):
        """Après un changement de couleur : arbre, texte, verbatim et ligne de temps."""
        self.refresh_tree()
        self.apply_highlights()
        if self._tr_doc_id is not None:
            self.apply_highlights(self.tr_view, self._tr_doc_id)
        self.timeline.theme_colors = self.db.get_theme_colors()
        self.refresh_media_notes()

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
            self.timeline.set_codes([])
            self.tl_info.setText("")
            return
        self.timeline.theme_colors = self.db.get_theme_colors()
        self._notes_cache = list(self.db.get_video_codes(self.current_doc_id))
        self._derived_cache = []
        if self._tr_doc_id is not None and self._tr_index:
            for c in self.db.get_codes(self._tr_doc_id):
                span = (self._tr_index.span_for_positions(c["start_pos"], c["end_pos"])
                        if c["start_pos"] is not None else None)
                if span:
                    self._derived_cache.append({"id": c["id"], "name": c["name"], "timestamp": span[0],
                                                "end_ms": span[1], "note": (c["segment"] or "")[:120]})
        self._tracks = self.db.get_video_tracks(self.current_doc_id)
        track_marks = [{"id": t["id"], "name": "🎯 " + t["label"], "timestamp": t["start_ms"], "end_ms": t["end_ms"],
                        "note": tr("piste de suivi automatique")} for t in self._tracks]
        self.timeline.set_codes(self._notes_cache, self._derived_cache + track_marks)
        self._fit_timeline_height()
        show_who = self.db.show_all_coders() and len(self.db.get_coders()) > 1
        n_int = sum(1 for r in self._notes_cache if r["end_ms"] is not None)
        self.tl_info.setText(trf("{0} annotation(s), dont {1} intervalle(s)", len(self._notes_cache), n_int)
                             if self._notes_cache else "")
        for r in self._notes_cache:
            by = f" ({r['coder']})" if show_who else ""
            item = QListWidgetItem(f"[{time_span(r['timestamp'], r['end_ms'])}] {r['name']}{by} : {r['note'] or ''}")
            item.setData(Qt.UserRole, r["id"])
            color = self._drawing_color(r["drawing_data"])
            if color:
                pm = QPixmap(16, 16)
                pm.fill(QColor(color))
                item.setIcon(QIcon(pm))
            self.notes_list.addItem(item)
        for t in self._tracks:
            item = QListWidgetItem(trf("🎯 [{0}] {1} : piste de suivi ({2})", time_span(t["start_ms"], t["end_ms"]),
                                       t["label"], video_track.TRACKERS.get(t["method"], t["method"])))
            item.setData(Qt.UserRole + 1, t["id"])
            pm = QPixmap(16, 16)
            pm.fill(QColor(t["color"] or "#FFEB3B"))
            item.setIcon(QIcon(pm))
            if t["id"] in self._hidden_tracks:
                item.setForeground(QColor("gray"))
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

    def _fit_timeline_height(self):
        """La zone de la ligne de temps s'ajuste au nombre de thèmes (au-delà de 8 rangées, elle défile)."""
        frame = 2 * self.tl_scroll.frameWidth()
        self.tl_scroll.setFixedHeight(min(self.timeline.minimumHeight(), CodingTimeline.RULER_H +
                                          8 * CodingTimeline.LANE_H + 4) + frame)

    def _on_duration(self, d):
        self.slider.setRange(0, d)
        self.timeline.set_duration(d)
        self.physio_strip.duration = max(int(d), 1)

    def update_slider(self, pos):
        if not self.slider.isSliderDown():
            self.slider.setValue(pos)
        self.time_label.setText(mmss(pos))
        self.timeline.set_position(pos)
        if self.physio_strip.isVisible():
            self.physio_strip.set_position(pos)
        if self._tracks:
            self._update_track_overlay(pos)
        if self._tr_index:
            i = self._tr_index.line_at_time(pos)
            self.tr_view.set_current_line(self._tr_index.timings[i][2:4] if i >= 0 else None)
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
        sel = self.timeline.selection
        start, end = sel if sel else (self.player.position(), None)
        dlg = AnnotationDialog(self.db.get_theme_names(), self, tr("Annotation à ") + time_span(start, end))
        if dlg.exec() != AnnotationDialog.Accepted:
            return False
        theme, note = dlg.values()
        note_id = self.db.add_video_code(self.current_doc_id, theme, note, start, drawing_json, end)
        self._undo_stack.append(("video", note_id, None, self.current_doc_id))
        self.timeline.clear_selection()
        self._shown_note_id = note_id
        self.refresh_media_notes()
        self.refresh_tree()
        self.refresh_theme_combos()
        return True

    def jump_to_media_note(self, item):
        track_id = item.data(Qt.UserRole + 1)
        if track_id is not None:
            t = self.db.get_video_track(track_id)
            if t:
                self._seek_to(t["start_ms"])
            return
        self._jump_to_note_id(item.data(Qt.UserRole))

    def _jump_to_note_id(self, note_id):
        row = self.db.get_video_code(note_id)
        if row:
            self._seek_to(row["timestamp"], row)

    def _on_timeline_range(self, start, end):
        if start < 0:
            self.btn_note.setText(tr("🔖 Annoter ce moment"))
        else:
            self.btn_note.setText(trf("🔖 Annoter {0}", time_span(start, end)))
            self.player.pause()
            self.player.setPosition(start)

    def _on_timeline_span(self, note_id, start, end):
        if self._may_change(self.db.get_video_code(note_id)):
            self.db.update_video_code_span(note_id, start, None if end < 0 else end)
        self.refresh_media_notes()

    def _notes_menu(self, pos):
        item = self.notes_list.itemAt(pos)
        if item is None:
            return
        if item.data(Qt.UserRole + 1) is not None:
            self._track_menu(item.data(Qt.UserRole + 1), self.notes_list.viewport().mapToGlobal(pos))
            return
        menu = QMenu(self)
        a_edit = menu.addAction(tr("✏️ Modifier l'annotation…"))
        a_del = menu.addAction(tr("🗑️ Supprimer l'annotation"))
        chosen = menu.exec(self.notes_list.viewport().mapToGlobal(pos))
        if chosen is a_edit:
            self.edit_media_note(item.data(Qt.UserRole))
        elif chosen is a_del:
            self.delete_media_note(item.data(Qt.UserRole))

    def edit_media_note(self, note_id):
        row = self.db.get_video_code(note_id)
        if row is None or not self._may_change(row):
            return
        dlg = AnnotationDialog(self.db.get_theme_names(), self,
                               tr("Annotation à ") + time_span(row["timestamp"], row["end_ms"]))
        dlg.theme.setCurrentText(row["name"])
        dlg.note.setText(row["note"] or "")
        if dlg.exec() != AnnotationDialog.Accepted:
            return
        theme, note = dlg.values()
        self.db.update_video_code(note_id, theme, note)
        self.refresh_media_notes()
        self.refresh_tree()
        self.refresh_theme_combos()

    def delete_media_note(self, note_id):
        row = self.db.get_video_code(note_id)
        if row is None or not self._may_change(row):
            return
        ok = QMessageBox.question(self, tr("Supprimer l'annotation"),
                                  trf("Supprimer l'annotation « {0} » à {1} ?", row["name"],
                                      time_span(row["timestamp"], row["end_ms"])))
        if ok != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_video_code(note_id)
        if self._shown_note_id == note_id:
            self.video_view.clear_drawings()
            self._shown_note_id = None
        self.refresh_media_notes()
        self.refresh_tree()
        self.refresh_theme_combos()

    # ---- suivi automatique d'objets
    TRACK_COLORS = ["#FFEB3B", "#00E5FF", "#FF4081", "#76FF03", "#FF9100", "#E040FB"]

    def start_tracking(self):
        if self.current_doc_kind != "media" or self.current_doc_id is None:
            QMessageBox.information(self, tr("Suivi automatique"), tr("Ouvrez d'abord une vidéo du projet."))
            return
        doc = self.db.get_document(self.current_doc_id)
        if doc["kind"] != "video":
            QMessageBox.information(self, tr("Suivi automatique"), tr("Le suivi automatique fonctionne sur une vidéo."))
            return
        if importlib.util.find_spec("cv2") is None:
            QMessageBox.warning(self, tr("Suivi automatique"),
                                tr("Le suivi automatique demande OpenCV (pip install opencv-contrib-python)."))
            return
        self.player.pause()
        self.tabs.setCurrentIndex(TAB_MEDIA)
        self.btn_draw.setChecked(False)
        self.video_view.start_box_selection()
        self.statusBar().showMessage(tr("🎯 Encadrez sur l'image l'objet ou la personne à suivre (cliquer-glisser)."),
                                     15000)

    def _on_track_box(self, box):
        doc = self.db.get_document(self.current_doc_id)
        start = self.player.position()
        sel = self.timeline.selection
        default_end = sel[1] if sel and sel[0] <= start < sel[1] else self.player.duration()
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Suivi automatique"))
        form = QFormLayout(dlg)
        label = QLineEdit(trf("Piste {0}", len(self._tracks) + 1))
        method = QComboBox()
        for k, v in video_track.TRACKERS.items():
            method.addItem(v, k)
        end = QDoubleSpinBox()
        end.setDecimals(1)
        end.setRange(start / 1000 + 0.1, max(self.player.duration() / 1000, start / 1000 + 0.1))
        end.setValue(max(default_end, start + 100) / 1000)
        end.setSuffix(" s")
        form.addRow(tr("Nom de la piste :"), label)
        form.addRow(tr("Méthode :"), method)
        form.addRow(trf("Suivre de {0} jusqu'à :", mmss(start)), end)
        form.addRow(QLabel(tr("<i>Le calcul se fait hors ligne, sur cet ordinateur. CSRT est plus précis, KCF plus "
                              "rapide.</i>")))
        box_btn = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box_btn.accepted.connect(dlg.accept)
        box_btn.rejected.connect(dlg.reject)
        form.addRow(box_btn)
        if dlg.exec() != QDialog.Accepted:
            return
        end_ms = int(end.value() * 1000)
        info = (label.text().strip() or trf("Piste {0}", len(self._tracks) + 1), method.currentData(), start, end_ms)
        prog = QProgressDialog(tr("Suivi en cours…"), tr("Arrêter"), 0, 100, self)
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(0)
        w = TrackWorker(doc["media_path"], start, box, end_ms, method.currentData())
        self._track_worker = w
        w.progress.connect(lambda i, n: (prog.setMaximum(n), prog.setValue(i)))
        prog.canceled.connect(w.cancel)
        w.error.connect(lambda e: (prog.close(), QMessageBox.warning(self, tr("Suivi automatique"), e)))
        w.done.connect(lambda res, d=doc["id"]: (prog.close(), self._on_track_done(d, info, res)))
        self.start_worker(w)

    def _on_track_done(self, doc_id, info, result):
        label, method, start, end_ms = info
        pts = result["points"]
        if len(pts) < 2:
            QMessageBox.information(self, tr("Suivi automatique"), tr("Suivi arrêté avant la deuxième image : rien à "
                                                                      "enregistrer."))
            return
        color = self.TRACK_COLORS[len(self.db.get_video_tracks(doc_id)) % len(self.TRACK_COLORS)]
        track_id = self.db.add_video_track(doc_id, label, method, color, pts[0][0], max(pts[-1][0], pts[0][0] + 1),
                                           result)
        if self.current_doc_id == doc_id:
            self.refresh_media_notes()
            self._update_track_overlay(self.player.position())
        s = video_track.summary(self.db.get_video_track(track_id)["data"])
        msg = trf("Piste « {0} » enregistrée : objet retrouvé sur {1:.0f} % des images, distance {2:.0f} px, "
                  "vitesse moyenne {3:.0f} px/s.", label, s["detection_pct"], s["distance_px"], s["vitesse_moy"])
        if result.get("cancelled"):
            msg += " " + tr("(suivi arrêté avant la fin)")
        if s["detection_pct"] < 80:
            msg += "\n\n" + tr("L'objet a souvent été perdu : essayez un cadre plus serré, la méthode CSRT, ou "
                                 "relancez le suivi après le moment où il a été perdu.")
            QMessageBox.information(self, tr("Suivi automatique"), msg)
        self.statusBar().showMessage(msg.split("\n")[0], 10000)

    def _update_track_overlay(self, pos):
        overlay = []
        for t in self._tracks:
            if t["id"] in self._hidden_tracks:
                continue
            pts = t["data"]["points"]
            cur = video_track.position_at(pts, pos)
            if cur is None:
                continue
            trail = [[p[1], p[2]] for p in pts if p[5] and pos - 2000 <= p[0] <= pos]
            overlay.append((t["color"] or "#FFEB3B", (cur[1], cur[2], cur[3], cur[4]), trail, t["label"]))
        self.video_view.set_track_overlay(overlay)

    def _track_menu(self, track_id, global_pos):
        t = self.db.get_video_track(track_id)
        if t is None:
            return
        menu = QMenu(self)
        a_quant = menu.addAction(tr("📈 Envoyer vers les données quantitatives"))
        a_csv = menu.addAction(tr("📤 Exporter la trajectoire (CSV)"))
        a_hide = menu.addAction(tr("👁 Afficher la piste") if track_id in self._hidden_tracks
                                else tr("🙈 Masquer la piste"))
        a_ren = menu.addAction(tr("✏️ Renommer…"))
        a_del = menu.addAction(tr("🗑️ Supprimer la piste"))
        chosen = menu.exec(global_pos)
        if chosen is a_quant:
            self.track_to_quant(t)
        elif chosen is a_csv:
            self.export_track_csv(t)
        elif chosen is a_hide:
            self._hidden_tracks ^= {track_id}
            self.refresh_media_notes()
            self._update_track_overlay(self.player.position())
        elif chosen is a_ren:
            name, ok = QInputDialog.getText(self, tr("Renommer la piste"), tr("Nom de la piste :"), text=t["label"])
            if ok and name.strip():
                self.db.rename_video_track(track_id, name.strip())
                self.refresh_media_notes()
        elif chosen is a_del:
            if QMessageBox.question(self, tr("Supprimer la piste"),
                                    trf("Supprimer la piste « {0} » ?", t["label"])) == QMessageBox.StandardButton.Yes:
                self.db.delete_video_track(track_id)
                self.refresh_media_notes()
                self._update_track_overlay(self.player.position())

    def track_to_quant(self, t):
        doc = self.db.get_document(t["doc_id"])
        frame = video_track.trajectory_frame(t["data"])
        ds = qd.Dataset(frame, name=trf("Trajectoire – {0} – {1}", t["label"], doc["name"]))
        labels = {"temps_s": tr("Temps (s)"), "x_px": tr("Position horizontale (px)"),
                  "y_px": tr("Position verticale (px)"), "vitesse_px_s": tr("Vitesse (px/s)"),
                  "distance_px": tr("Distance cumulée (px)"), "detecte": tr("Objet détecté (1 = oui)")}
        for key, lab in labels.items():
            if tr(key) in frame.columns:
                ds.var(tr(key)).update({"label": lab})
        new_id = self.db.add_quant_dataset(ds.name, *ds.to_json())
        self.quant_workspace.refresh_datasets(new_id)
        self.quant_workspace.tabs.setCurrentIndex(0)
        self.tabs.setCurrentWidget(self.quant_workspace)

    def export_track_csv(self, t):
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter la trajectoire"),
                                              trf("{0}_trajectoire.csv", t["label"]), tr("CSV (*.csv)"))
        if not path:
            return
        try:
            video_track.trajectory_frame(t["data"], t["label"]).to_csv(path, index=False, encoding="utf-8-sig")
        except OSError as exc:
            QMessageBox.warning(self, tr("Exporter la trajectoire"), str(exc))
            return
        self.statusBar().showMessage(trf("Trajectoire exportée : {0}", path), 8000)

    # ---- multi-caméras
    def open_multicam(self):
        from multicam_window import MultiCamDialog
        if self.multicam is None:
            self.multicam = MultiCamDialog(self.db, self)
            self.multicam.finished.connect(lambda *_: setattr(self, "multicam", None))
        self.player.pause()
        self.multicam.show()
        self.multicam.raise_()

    def load_physio_strip(self):
        """Affiche sous la ligne de temps les courbes de l'enregistrement physiologique lié au média ouvert."""
        self.physio_strip.setVisible(False)
        self.physio_strip_label.setVisible(False)
        if self.current_doc_kind != "media" or self.current_doc_id is None:
            return
        doc_id = self.current_doc_id

        def show(trace, offset_ms, name):
            if self.current_doc_id != doc_id or self.current_doc_kind != "media":
                return
            if trace is None:
                if name:
                    self.physio_strip_label.setText(trf("💓 Courbes physiologiques indisponibles : {0}", name))
                    self.physio_strip_label.setVisible(True)
                return
            series, dots = trace_series(trace)
            self.physio_strip.set_data(trace["t"], series, (), dots, offset_ms, max(self.timeline.duration, 1))
            self.physio_strip.set_view(self.timeline.v0, self.timeline.v1)
            self.physio_strip.set_position(self.player.position())
            self.physio_strip_label.setText(trf("<b>💓 {0}</b> (signal décalé de {1} s ; clic : aller à ce moment)",
                                                name, f"{offset_ms / 1000:g}"))
            self.physio_strip_label.setVisible(True)
            self.physio_strip.setVisible(True)
        self.physio_workspace.request_media_trace(doc_id, show)

    def open_media_time(self, doc_id, ms):
        """Ouvre un média dans l'onglet Multimédia à ce moment (sans lancer la lecture)."""
        if self.current_doc_id == doc_id and self.current_doc_kind == "media":
            self.tabs.setCurrentIndex(TAB_MEDIA)
            self._seek_to(ms)
        else:
            self._pending_seek = (int(ms), None)
            self.open_document(doc_id)
        self.raise_()
        self.activateWindow()

    def export_timeline_csv(self):
        if self.current_doc_kind != "media" or not (self._notes_cache or self._derived_cache):
            QMessageBox.information(self, tr("Ligne de temps de codage"),
                                    tr("Ouvrez un média qui contient des annotations."))
            return
        doc = self.db.get_document(self.current_doc_id)
        base = os.path.splitext(doc["name"])[0]
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter la ligne de temps"),
                                              trf("{0}_ligne_de_temps.csv", base), tr("CSV (*.csv)"))
        if not path:
            return
        cols = [tr("theme"), tr("debut_s"), tr("fin_s"), tr("duree_s"), tr("note"), tr("dessin"), tr("source")]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                wr = csv.writer(f)
                wr.writerow(cols)
                rows = [(r, 1 if r["drawing_data"] else 0, tr("annotation")) for r in self._notes_cache]
                rows += [(r, 0, tr("verbatim")) for r in self._derived_cache]
                rows.sort(key=lambda x: x[0]["timestamp"])
                for r, drawn, source in rows:
                    end = r["end_ms"]
                    wr.writerow([r["name"], f"{r['timestamp'] / 1000:.3f}",
                                 "" if end is None else f"{end / 1000:.3f}",
                                 "0" if end is None else f"{(end - r['timestamp']) / 1000:.3f}",
                                 r["note"] or "", drawn, source])
        except OSError as exc:
            QMessageBox.warning(self, tr("Exporter la ligne de temps"), str(exc))
            return
        self.statusBar().showMessage(trf("Ligne de temps exportée : {0}", path), 8000)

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
            self._seek_to(ts, self.db.get_video_code(note_id) if note_id is not None else None)
            if self._play_after_seek:
                self._play_after_seek = False
                self.player.play()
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
            if d["kind"] != "text":
                continue
            content = d["content"] or ""
            offset = 0
            for line in content.split("\n"):
                para = line.strip()
                if para and word.lower() in para.lower():
                    a = offset + len(line) - len(line.lstrip())
                    start, end = utf16_span(content, a, a + len(para))
                    if not self.db.code_exists(d["id"], theme, para, start):
                        self.db.add_code(d["id"], theme, para, start, end, "lexical")
                        count += 1
                offset += len(line) + 1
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
                    out.append(trf("<li>▶️ [{0}] {1}</li>", time_span(r['timestamp'], r['end_ms']),
                                   html.escape(r['note'] or '')))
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
            vals = [r["id"], r["citation_key"], r["authors"], r["year"], r["title"], r["journal"], r["doi"]]
            for j, v in enumerate(vals):
                item = QTableWidgetItem("" if v is None else str(v))
                if j == 0:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                t.setItem(i, j, item)
        t.blockSignals(False)
        t.resizeColumnsToContents()
        self.refresh_bib_preview()

    def _on_bib_changed(self, item):
        fields = {1: "citation_key", 2: "authors", 3: "year", 4: "title", 5: "journal", 6: "doi"}
        if item.column() not in fields:
            return
        entry_id = int(self.bib_table.item(item.row(), 0).text())
        try:
            self.db.update_bibliography_field(entry_id, fields[item.column()], item.text().strip())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, tr("Bibliographie"), tr("Cette clé de citation existe déjà."))
            self.refresh_bibliography()
            return
        self.refresh_bib_preview()

    # ---- assistant IA externe (MCP)
    def apply_mcp_config(self):
        """Transmet au serveur local l'état MCP du projet (désactivé par défaut)."""
        cfg = mcp_window.load_project_config(self.db)
        if cfg["enabled"]:
            self.api_worker.mcp = {"token": mcp_window.global_token(), "perms": cfg["perms"],
                                   "excluded": cfg["excluded"]}
        else:
            self.api_worker.mcp = None
        self.update_mcp_indicator()

    def update_mcp_indicator(self):
        if self.mcp_button is None:
            self.mcp_button = QPushButton()
            self.mcp_button.setFlat(True)
            self.mcp_button.clicked.connect(
                lambda: self.open_mcp_suggestions() if self.mcp_suggestions else self.open_mcp_settings())
            self.statusBar().addPermanentWidget(self.mcp_button)
        on = self.api_worker is not None and self.api_worker.mcp is not None
        text = tr("🤖 Accès IA externe activé") if on else ""
        if self.mcp_suggestions:
            text = trf("🤖 {0} suggestion(s) à valider", len(self.mcp_suggestions))
        self.mcp_button.setText(text)
        self.mcp_button.setToolTip(tr("Un assistant IA externe peut lire les données autorisées de ce projet. "
                                      "Cliquez pour les réglages."))
        self.mcp_button.setVisible(bool(text))

    def open_mcp_settings(self):
        mcp_window.McpSettingsDialog(self).exec()

    def open_mcp_suggestions(self):
        dlg = mcp_window.SuggestionsDialog(self)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.show()

    def _on_mcp_access(self, tool, args, is_error):
        mcp_window.append_log(self.db, {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                                        "tool": tool, "args": args, "error": is_error})
        self.statusBar().showMessage(trf("🤖 L'assistant IA a utilisé : {0}", tool), 6000)

    def _on_mcp_suggestion(self, s):
        if self.db.get_document(s["doc_id"]) is None:
            return
        self.mcp_suggestions.append(s)
        self.update_mcp_indicator()
        self.statusBar().showMessage(trf("🤖 Nouvelle suggestion de codage : {0} → {1}", s["doc_name"], s["theme"]),
                                     8000)

    def apply_mcp_suggestion(self, s):
        if self.db.get_document(s["doc_id"]) is None:
            return False
        segment = s["excerpt"]
        if self.db.code_exists(s["doc_id"], s["theme"], segment, s["start"]):
            return False
        self.db.add_code(s["doc_id"], s["theme"], segment, s["start"], s["end"], origin="ai")
        self.refresh_tree()
        self.refresh_theme_combos()
        if self.current_doc_id == s["doc_id"] and self.current_doc_kind == "text":
            self.apply_highlights()
        return True

    def show_mcp_suggestion(self, s):
        self.open_document(s["doc_id"])
        self.tabs.setCurrentIndex(TAB_TEXT)
        cur = self.editor.textCursor()
        cur.setPosition(min(s["start"], len(self.editor.toPlainText())))
        cur.setPosition(min(s["end"], len(self.editor.toPlainText())), QTextCursor.KeepAnchor)
        self.editor.setTextCursor(cur)
        self.editor.ensureCursorVisible()
        self.raise_()

    # ---- connecteur de navigateur
    def open_connector(self):
        dlg = connector_window.ConnectorDialog(self.api_worker, self)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.show()

    def _on_web_capture(self, item):
        """Article reçu de l'extension : référence (+ PDF importé comme document), puis complément Crossref."""
        doc_id = None
        if item.get("pdf_path"):
            try:
                pdf = fitz.open(item["pdf_path"])
                try:
                    text = "\n".join(p.get_text() for p in pdf)
                finally:
                    pdf.close()
                doc_id = self.db.add_document(os.path.basename(item["pdf_path"]), text)
            except (RuntimeError, ValueError, OSError) as exc:
                item["pdf_error"] = str(exc)
        entry_id = self.db.add_bibliography_entry(item["key"], item["title"], item["authors"], item["year"],
                                                  item["journal"], item["doi"] or None, item["url"] or None, doc_id)
        if item.get("abstract") and doc_id is None:     # sans PDF, le résumé est gardé dans un mémo
            self.db.add_memo(trf("Résumé – {0}", item["title"][:80]),
                             trf("{0}\n\n{1}", item["abstract"], item["url"] or item["doi"]))
            self.refresh_memos()
        if item["doi"]:
            worker = CrossrefWorker(entry_id, item["doi"])
            worker.found.connect(self._crossref_entry_found)
            worker.failed.connect(lambda _id, msg: self.statusBar().showMessage(msg, 8000))
            self.active_workers.append(worker)
            worker.finished.connect(lambda w=worker: self._forget_worker(w))
            worker.start()
        self.refresh_bibliography()
        if doc_id is not None:
            self.refresh_tree()
        msg = trf("🌐 Ajouté depuis le navigateur : {0}", item["title"] or item["doi"])
        if doc_id is not None:
            msg += " " + tr("(PDF importé)")
        elif item.get("pdf_error"):
            msg += " " + trf("(PDF non importé : {0})", item["pdf_error"])
        self.statusBar().showMessage(msg, 12000)

    def _crossref_entry_found(self, entry_id, fields):
        if self.db.get_bibliography_entry(entry_id) is None:
            return
        self.db.update_bibliography_entry(entry_id, **{k: v for k, v in fields.items() if v})
        self.refresh_bibliography()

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
            start, end = utf16_span(text, m.start(), m.end())
            if theme and not self.db.code_exists(doc_id, theme, seg, start):
                self.db.add_code(doc_id, theme, seg, start, end, "ai")
                added += 1
        self._chat_append("🤖", trf("Auto-codage terminé : {0} code(s) ajouté(s) ({1} rejeté(s) ou déjà présents).", added, len(codes) - added))
        self.refresh_tree()
        self.refresh_theme_combos()
        if self.current_doc_id == doc_id and self.current_doc_kind == "text":
            self.load_text_document(self.editor.toPlainText())

    # ================================================================== transcription
    def generate_verbatim(self, doc_id):
        doc = self.db.get_document(doc_id)
        if not doc or doc["kind"] not in ("video", "audio"):
            return
        path = doc["media_path"]
        if not os.path.exists(path):
            QMessageBox.warning(self, tr("Verbatim"), trf("Fichier introuvable :\n{0}", path))
            return
        w = TranscribeWorker(path, doc_id)
        w.status.connect(lambda m: self.statusBar().showMessage(m))
        w.error.connect(lambda e: QMessageBox.warning(self, tr("Transcription"), e))
        w.done.connect(lambda i, txt, ai, segs, n=doc["name"]: self._on_transcription_done(i, n, txt, ai, segs))
        self.statusBar().showMessage(tr("Transcription lancée en arrière-plan…"))
        self.start_worker(w)

    def _on_transcription_done(self, media_id, media_name, text, used_ai, segments=()):
        new_id = self.db.add_transcript(media_id, trf("Verbatim – {0}", media_name), text, segments)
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
        self.tabs.restyle()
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
        QApplication.instance().removeEventFilter(self)
        self.quant_workspace.flush()
        self.learning.auto_timer.stop()
        self.learning.highlighter.clear()
        self.player.stop()
        self.multimodal_workspace.stop()
        for ws in (self.eeg_workspace, self.eye_workspace, self.physio_workspace, self.multimodal_workspace):
            ws.wait_idle(5000)
        if self.api_worker is not None:
            self.api_worker.stop()
            self.api_worker.wait(2000)
        for w in list(self.active_workers):
            if w.isRunning():
                w.requestInterruption()
                w.wait(3000)
        self.db.close()
        super().closeEvent(event)
