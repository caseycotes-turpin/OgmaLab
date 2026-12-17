"""OgmaLab – composants graphiques du mode tutoriel : Centre d'apprentissage, surlignage, tuteur Ollama,
assistant « Quel test choisir ? » et accueil du premier lancement."""
from i18n import tr, trf  # noqa: E402,F401
import html
import re

from PySide6.QtCore import QObject, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea,
    QSplitter, QStackedWidget, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

import tutorial as tut
from workers import TutorWorker, build_tutor_prompt
import theme

LEVEL_HELP = {
    "Débutant": tr("Je découvre la recherche ou l'analyse de données : explications pas à pas, vocabulaire défini."),
    "Intermédiaire": tr("Je connais les bases (cours de méthodologie) : je veux appliquer et justifier mes choix."),
    "Avancé": tr("Je mène déjà des recherches : je veux des nuances, des hypothèses et les limites des méthodes."),
}


# ====================================================================== surlignage d'une zone de l'interface
class Highlighter(QWidget):
    """Cadre animé dessiné par-dessus la fenêtre, transparent aux clics, autour d'une zone cible."""

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.target = None
        self.rect_ = QRect()
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self._tick)
        self.hide()

    def show_target(self, name):
        self.target = name
        if name:
            self.timer.start()
            self._tick()
        else:
            self.clear()

    def clear(self):
        self.target = None
        self.timer.stop()
        self.hide()

    def _tick(self):
        found = self.window_.tutorial_target(self.target) if self.target else None
        if not found:
            self.hide()
            return
        widget, local = found
        if widget is None or not widget.isVisible():
            self.hide()
            return
        local = local if local is not None else widget.rect()
        top_left = widget.mapTo(self.window_, local.topLeft())
        self.rect_ = QRect(top_left, local.size()).adjusted(-4, -4, 4, 4)
        self.setGeometry(self.window_.rect())
        self.phase = (self.phase + 1) % 20
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, event):
        if self.rect_.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        alpha = 120 + int(135 * abs(10 - self.phase) / 10)
        pen = QPen(QColor(theme.color("tutor_hl")))
        pen.setColor(QColor(pen.color().red(), pen.color().green(), pen.color().blue(), alpha))
        pen.setWidth(4)
        p.setPen(pen)
        fill = QColor(255, 165, 0, 28)
        p.setBrush(fill)
        p.drawRoundedRect(self.rect_, 8, 8)


# ====================================================================== tuteur
class TutorService(QObject):
    """Point unique d'accès au tuteur : historique partagé, niveau, contexte de l'écran, threads protégés."""
    busyChanged = Signal(bool)

    def __init__(self, window, settings):
        super().__init__(window)
        self.window_ = window
        self.settings = settings
        self.history = []
        self.busy = False

    def ask(self, question, extra_context, on_answer, on_error):
        if self.busy:
            on_error(tr("Le tuteur répond déjà à une question : patientez quelques secondes."))
            return
        context = ((extra_context + "\n\n") if extra_context else "") + self.window_.tutor_context()
        prompt = build_tutor_prompt(self.settings.level, context, self.history, question)
        worker = TutorWorker(prompt)

        def done(text):
            self.history.append(("user", question))
            self.history.append(("tutor", text))
            self.history[:] = self.history[-16:]
            on_answer(text)

        worker.answer.connect(done)
        worker.error.connect(on_error)
        worker.finished.connect(lambda: self._set_busy(False))
        self._set_busy(True)
        self.window_.start_worker(worker)

    def _set_busy(self, busy):
        self.busy = busy
        self.busyChanged.emit(busy)

    def reset(self):
        self.history.clear()


def md_to_html(text):
    """Mise en forme légère des réponses du modèle (gras, listes, paragraphes)."""
    esc = html.escape(text)
    esc = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc)
    lines, out, in_list = esc.splitlines(), [], False
    for line in lines:
        m = re.match(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)$", line)
        if m:
            if not in_list:
                out.append(tr("<ul>"))
                in_list = True
            out.append(trf("<li>{0}</li>", m.group(1)))
            continue
        if in_list:
            out.append(tr("</ul>"))
            in_list = False
        out.append(f"<p>{line}</p>" if line.strip() else "")
    if in_list:
        out.append(tr("</ul>"))
    return "".join(out)


class TutorChat(QWidget):
    def __init__(self, service, extra_context="", context_label="", parent=None):
        super().__init__(parent)
        self.service = service
        self.extra_context = extra_context
        self.messages = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        head = QLabel(tr("🎓 <b>Demander au tuteur</b> (Ollama, local)") +
                      (trf("<br><span style='color:{0}'>À propos de : {1}</span>", theme.color('faint'), html.escape(context_label))
                       if context_label else ""))
        head.setWordWrap(True)
        lay.addWidget(head)
        self.log = QTextBrowser()
        self.log.setOpenExternalLinks(True)
        self.log.setPlaceholderText(tr("Posez une question sur la leçon, une méthode, un résultat ou le logiciel. Le tuteur voit ce qui est affiché à l'écran."))
        lay.addWidget(self.log, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText(tr("Votre question… (ex. : pourquoi utiliser Welch ?)"))
        self.input.returnPressed.connect(self.send)
        self.btn = QPushButton(tr("Envoyer"))
        self.btn.clicked.connect(self.send)
        row.addWidget(self.input, 1)
        row.addWidget(self.btn)
        lay.addLayout(row)
        note = QLabel(trf("<span style='color:{0}; font-size:8pt'>Réponses générées par IA : vérifiez-les avec la leçon et vos références méthodologiques.</span>", theme.color('faint')))
        note.setWordWrap(True)
        lay.addWidget(note)
        service.busyChanged.connect(self._busy)

    def _busy(self, busy):
        self.btn.setEnabled(not busy)
        self.btn.setText("…" if busy else tr("Envoyer"))

    def _render(self):
        self.log.setHtml("".join(f"<div style='margin:4px 0'><b style='color:{c}'>{tr(w)}</b>{h}</div>"
                                 for w, h, c in self.messages))
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def send(self, question=None):
        q = (question if isinstance(question, str) else self.input.text()).strip()
        if not q or self.service.busy:
            return
        self.input.clear()
        self.messages.append(("Vous", f"<p>{html.escape(q)}</p>", theme.color("title")))
        self.messages.append(("Tuteur", tr("<p style='color:#888'><i>réfléchit…</i></p>"), theme.color("ok")))
        self._render()
        self.service.ask(q, self.extra_context, self._answer, self._error)

    def _replace_thinking(self, body):
        if self.messages and self.messages[-1][0] == "Tuteur" and self.messages[-1][1] == tr("<p style='color:#888'><i>réfléchit…</i></p>"):
            self.messages.pop()
        self.messages.append(("Tuteur", body, theme.color("ok")))
        self._render()

    def _answer(self, text):
        self._replace_thinking(md_to_html(text))

    def _error(self, message):
        self._replace_thinking(f"<p style='color:{theme.color("error")}'>{html.escape(message)}</p>")


class TutorDialog(QDialog):
    """Fenêtre de tuteur ouverte depuis une boîte d'analyse ou un résultat (contexte supplémentaire)."""

    def __init__(self, service, label, context, question=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(trf("Tuteur – {0}", label))
        self.resize(560, 520)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        lay = QVBoxLayout(self)
        self.chat = TutorChat(service, context, label, self)
        lay.addWidget(self.chat)
        if question:
            self.chat.input.setText(question)


# ====================================================================== « Quel test choisir ? »
class TestChooserDialog(QDialog):
    def __init__(self, open_action, ask_tutor, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Quel test choisir ?"))
        self.resize(560, 420)
        self.open_action = open_action
        self.ask_tutor = ask_tutor
        self.path = ["start"]
        lay = QVBoxLayout(self)
        self.crumb = QLabel()
        self.crumb.setStyleSheet(f"color:{theme.color('faint')}")
        lay.addWidget(self.crumb)
        self.question = QLabel()
        self.question.setWordWrap(True)
        self.question.setStyleSheet("font-size:12pt; font-weight:600")
        lay.addWidget(self.question)
        self.help = QLabel()
        self.help.setWordWrap(True)
        self.help.setStyleSheet(f"color:{theme.color('muted')}")
        lay.addWidget(self.help)
        self.opts = QVBoxLayout()
        lay.addLayout(self.opts)
        lay.addStretch(1)
        nav = QHBoxLayout()
        self.b_back = QPushButton(tr("← Retour"))
        self.b_back.clicked.connect(self.back)
        self.b_restart = QPushButton(tr("Recommencer"))
        self.b_restart.clicked.connect(self.restart)
        nav.addWidget(self.b_back)
        nav.addWidget(self.b_restart)
        nav.addStretch(1)
        lay.addLayout(nav)
        self.render()

    def _clear(self):
        while self.opts.count():
            it = self.opts.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()

    def render(self):
        self._clear()
        node_id = self.path[-1]
        node = tut.CHOOSER[node_id]
        self.b_back.setEnabled(len(self.path) > 1)
        self.crumb.setText(trf("Étape {0}", len(self.path)))
        if "test" in node:
            self.question.setText(trf("✅ Analyse recommandée : {0}", node['test']))
            self.help.setText(node["why"])
            if node.get("action"):
                b = QPushButton(trf("Ouvrir « {0} »", node['test']))
                b.clicked.connect(lambda: (self.accept(), self.open_action(node["action"])))
                self.opts.addWidget(b)
            t = QPushButton(tr("🎓 Demander au tuteur d'expliquer ce choix"))
            t.clicked.connect(lambda: self.ask_tutor(
                self, trf("Choix du test : {0}", node['test']),
                tr("Parcours de l'assistant « Quel test choisir ? » : ") + " → ".join(
                    tut.CHOOSER[p].get("q", "") for p in self.path[:-1]) + f"\nRecommandation : {node['test']}. "
                + node["why"],
                trf("Pourquoi le test « {0} » convient-il à ma situation, et quelles hypothèses dois-je vérifier ?", node['test'])))
            self.opts.addWidget(t)
            return
        self.question.setText(node["q"])
        self.help.setText(node.get("help", ""))
        for label, nxt in node["options"]:
            b = QPushButton(label)
            b.setStyleSheet("text-align:left; padding:6px")
            b.clicked.connect(lambda _=False, n=nxt: self.go(n))
            self.opts.addWidget(b)

    def go(self, node_id):
        self.path.append(node_id)
        self.render()

    def back(self):
        if len(self.path) > 1:
            self.path.pop()
            self.render()

    def restart(self):
        self.path = ["start"]
        self.render()


# ====================================================================== accueil (premier lancement / niveau)
class HelpProvider:
    """Aide contextuelle des boîtes d'analyse (fichier tutorials/aide/analyses.md)."""

    def __init__(self, window):
        self.w = window
        self.sections = tut.load_help()
        self.opened = 0

    def has(self, title):
        return title in self.sections

    def text(self, title):
        return self.sections.get(title, "")

    def show(self, parent, title):
        self.opened += 1
        TestHelpDialog(parent, self.w, title, self.text(title)).exec()


class TestHelpDialog(QDialog):
    def __init__(self, parent, window, title, body):
        super().__init__(parent)
        self.setWindowTitle(trf("Quand utiliser : {0}", title))
        self.resize(640, 600)
        lay = QVBoxLayout(self)
        view = QTextBrowser()
        view.setOpenExternalLinks(True)
        view.setMarkdown(f"## ❓ {title}\n\n{body}")
        lay.addWidget(view, 1)
        row = QHBoxLayout()
        b_tut = QPushButton(tr("🎓 Demander au tuteur"))
        b_tut.clicked.connect(lambda: window.open_tutor_popup(
            self, trf("Aide « {0} »", title), trf("Fiche d'aide affichée :\n{0}", body[:3000]),
            trf("J'hésite à utiliser « {0} ». Aide-moi à vérifier si c'est le bon choix pour mes données.", title)))
        b_choose = QPushButton(tr("🧭 Quel test choisir ?"))
        b_choose.clicked.connect(window.open_test_chooser)
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.accept)
        row.addWidget(b_tut)
        row.addWidget(b_choose)
        row.addStretch(1)
        row.addWidget(b_close)
        lay.addLayout(row)


class LevelDialog(QDialog):
    """Choix du niveau ; au premier lancement, propose aussi de démarrer le tutoriel."""

    def __init__(self, current="Intermédiaire", first_run=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("OgmaLab – Tutoriel") if first_run else tr("Niveau du tutoriel"))
        self.setMinimumWidth(520)
        self.start_tutorial = False
        lay = QVBoxLayout(self)
        if first_run:
            intro = QLabel(tr("<h2>Bienvenue dans OgmaLab 👋</h2><p>Un tutoriel interactif vous apprend à utiliser le logiciel <b>et</b> à mener une analyse de données de recherche (qualitative, quantitative et mixte), sur un projet d'entraînement. Un tuteur IA local répond à vos questions à tout moment.</p><p>Vous pourrez le rouvrir plus tard avec <b>F1</b> ou le menu <b>Aide</b>.</p>"))
            intro.setWordWrap(True)
            lay.addWidget(intro)
        lay.addWidget(QLabel(tr("<b>Quel est votre niveau ?</b> Les explications et le tuteur s'y adaptent.")))
        self.group = QButtonGroup(self)
        for lv in tut.LEVELS:
            rb = QRadioButton(f"{tr(lv)} — {tr(LEVEL_HELP[lv])}")
            rb.setChecked(lv == current)
            rb.level = lv
            self.group.addButton(rb)
            lay.addWidget(rb)
        row = QHBoxLayout()
        row.addStretch(1)
        if first_run:
            later = QPushButton(tr("Plus tard"))
            later.clicked.connect(self.accept)
            go = QPushButton(tr("🎓 Démarrer le tutoriel"))
            go.setDefault(True)
            go.clicked.connect(self._start)
            row.addWidget(later)
            row.addWidget(go)
        else:
            ok = QPushButton(tr("OK"))
            ok.clicked.connect(self.accept)
            row.addWidget(ok)
        lay.addLayout(row)

    def _start(self):
        self.start_tutorial = True
        self.accept()

    def level(self):
        b = self.group.checkedButton()
        return b.level if b else "Intermédiaire"


# ====================================================================== Centre d'apprentissage
class LearningPanel(QWidget):
    def __init__(self, window, settings, service):
        super().__init__(window)
        self.w = window
        self.settings = settings
        self.service = service
        self.lessons = tut.load_lessons()
        self.lesson = None
        self.page_idx = 0
        self.checker = tut.StepChecker(window)
        self.highlighter = Highlighter(window)
        self.step_ok = False
        self.quiz_groups = []
        self.auto_timer = QTimer(self)
        self.auto_timer.setInterval(1500)
        self.auto_timer.timeout.connect(lambda: self.verify(silent=True))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("Niveau :")))
        self.level_combo = QComboBox()
        for lv in tut.LEVELS:
            self.level_combo.addItem(tr(lv), lv)
        self.level_combo.setCurrentIndex(max(0, tut.LEVELS.index(settings.level)))
        self.level_combo.currentIndexChanged.connect(
            lambda i: self._level_changed(self.level_combo.itemData(i)))
        top.addWidget(self.level_combo, 1)
        b_choose = QPushButton(tr("🧭 Quel test ?"))
        b_choose.setToolTip(tr("Assistant pour choisir l'analyse statistique adaptée"))
        b_choose.clicked.connect(self.w.open_test_chooser)
        top.addWidget(b_choose)
        lay.addLayout(top)

        split = QSplitter(Qt.Orientation.Vertical)
        lay.addWidget(split, 1)
        self.stack = QStackedWidget()
        split.addWidget(self.stack)

        # page 0 : sommaire
        p0 = QWidget()
        l0 = QVBoxLayout(p0)
        l0.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemDoubleClicked.connect(self._open_item)
        l0.addWidget(self.tree, 1)
        r0 = QHBoxLayout()
        b_open = QPushButton(tr("▶ Ouvrir la leçon"))
        b_open.clicked.connect(lambda: self._open_item(self.tree.currentItem()))
        b_proj = QPushButton(tr("🧪 Projet d'entraînement…"))
        b_proj.clicked.connect(self.w.create_practice_project)
        r0.addWidget(b_open)
        r0.addWidget(b_proj)
        l0.addLayout(r0)
        self.stack.addWidget(p0)

        # page 1 : leçon
        p1 = QWidget()
        l1 = QVBoxLayout(p1)
        l1.setContentsMargins(0, 0, 0, 0)
        self.l_title = QLabel()
        self.l_title.setWordWrap(True)
        self.l_title.setStyleSheet(f"font-weight:600; color:{theme.color('title')}")
        self.l_step = QLabel()
        self.l_step.setStyleSheet(f"color:{theme.color('faint')}")
        l1.addWidget(self.l_title)
        l1.addWidget(self.l_step)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        l1.addWidget(self.view, 1)
        self.quiz_area = QScrollArea()
        self.quiz_area.setWidgetResizable(True)
        self.quiz_area.hide()
        l1.addWidget(self.quiz_area, 1)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        l1.addWidget(self.feedback)
        nav = QHBoxLayout()
        self.b_home = QPushButton("☰")
        self.b_home.setToolTip(tr("Retour au sommaire"))
        self.b_home.clicked.connect(self.close_lesson)
        self.b_prev = QPushButton("◀")
        self.b_prev.clicked.connect(lambda: self.show_page(self.page_idx - 1))
        self.b_check = QPushButton(tr("✔ Vérifier"))
        self.b_check.clicked.connect(lambda: self.verify(silent=False))
        self.b_skip = QPushButton(tr("Passer"))
        self.b_skip.setToolTip(tr("Passer cette vérification"))
        self.b_skip.clicked.connect(self._skip)
        self.b_next = QPushButton(tr("Suivant ▶"))
        self.b_next.clicked.connect(self.next_page)
        for b in (self.b_home, self.b_prev, self.b_check, self.b_skip, self.b_next):
            nav.addWidget(b)
        l1.addLayout(nav)
        self.stack.addWidget(p1)

        self.chat = TutorChat(service, "", "", self)
        split.addWidget(self.chat)
        split.setSizes([480, 360])
        self.refresh_tree()

    # ---------------------------------------------------------------- sommaire
    def refresh_tree(self):
        done = self.settings.done()
        self.tree.clear()
        groups = {}
        for lesson in self.lessons:
            if lesson.track not in groups:
                g = QTreeWidgetItem([f"{lesson.track}. {tut.TRACKS.get(lesson.track, lesson.track)}"])
                f = g.font(0)
                f.setBold(True)
                g.setFont(0, f)
                self.tree.addTopLevelItem(g)
                groups[lesson.track] = g
            mark = "✅" if lesson.id in done else "⬜"
            it = QTreeWidgetItem([f"{mark} {lesson.title}" + (f"  ({lesson.duration})" if lesson.duration else "")])
            it.setData(0, Qt.ItemDataRole.UserRole, lesson.id)
            groups[lesson.track].addChild(it)
        self.tree.expandAll()
        if not self.lessons:
            self.tree.addTopLevelItem(QTreeWidgetItem([trf("Aucune leçon trouvée dans {0}", tut.tutorials_dir())]))

    def _open_item(self, item):
        if item is None:
            return
        lid = item.data(0, Qt.ItemDataRole.UserRole)
        if lid:
            self.open_lesson(lid)

    def _level_changed(self, lv):
        self.settings.level = lv
        if self.lesson:
            self.show_page(self.page_idx)

    def set_level(self, lv):
        self.level_combo.setCurrentIndex(tut.LEVELS.index(lv) if lv in tut.LEVELS else 1)

    # ---------------------------------------------------------------- leçon
    def open_lesson(self, lesson_id):
        lesson = next((l for l in self.lessons if l.id == lesson_id), None)
        if lesson is None:
            return
        self.lesson = lesson
        self.stack.setCurrentIndex(1)
        self.show_page(0)

    def close_lesson(self):
        self.auto_timer.stop()
        self.highlighter.clear()
        self.lesson = None
        self.refresh_tree()
        self.stack.setCurrentIndex(0)

    def current_page_text(self):
        if not self.lesson:
            return ""
        page = self.lesson.pages[self.page_idx]
        return f"{self.lesson.title} – {page.title}\n{tut.filter_level(page.body, self.settings.level)}"

    def show_page(self, idx):
        if not self.lesson:
            return
        idx = max(0, min(idx, len(self.lesson.pages) - 1))
        self.page_idx = idx
        page = self.lesson.pages[idx]
        n = len(self.lesson.pages)
        self.l_title.setText(self.lesson.title)
        kinds = {"understand": tr("Comprendre"), "step": tr("À vous"), "interpret": tr("Interpréter"), "quiz": tr("Quiz")}
        self.l_step.setText(trf("{0} · page {1} / {2}", kinds[page.kind], idx + 1, n))
        self.feedback.clear()
        self.auto_timer.stop()
        self.highlighter.clear()
        level = self.settings.level
        if page.kind == "quiz":
            self.view.hide()
            self._build_quiz(page)
            self.quiz_area.show()
        else:
            self.quiz_area.hide()
            self.view.show()
            prefix = "## " + page.title + "\n\n" if page.kind != "step" else "## 👉 " + page.title + "\n\n"
            self.view.setMarkdown(prefix + tut.filter_level(page.body, level))
        self.b_prev.setEnabled(idx > 0)
        is_step_check = page.kind == "step" and bool(page.check) and page.check.split()[0].lower() != "aucun"
        self.b_check.setVisible(is_step_check)
        self.b_skip.setVisible(is_step_check)
        self.step_ok = not is_step_check
        if page.kind == "step":
            self.checker.snapshot()
            if page.target:
                self.highlighter.show_target(page.target)
            if is_step_check:
                self.feedback.setText(trf("<span style='color:{0}'>Faites l'action dans OgmaLab : la leçon la détecte automatiquement (ou cliquez sur « Vérifier »).</span>", theme.color('faint')))
                self.auto_timer.start()
        self._update_next()

    def _update_next(self):
        page = self.lesson.pages[self.page_idx]
        last = self.page_idx == len(self.lesson.pages) - 1
        self.b_next.setText(tr("Terminer ✓") if last else tr("Suivant ▶"))
        self.b_next.setEnabled(self.step_ok and (page.kind != "quiz" or self._quiz_complete()))

    def verify(self, silent=False):
        if not self.lesson:
            return
        page = self.lesson.pages[self.page_idx]
        if page.kind != "step" or not page.check:
            return
        ok, msg = self.checker.check(page.check)
        if ok:
            self.step_ok = True
            self.auto_timer.stop()
            self.highlighter.clear()
            self.feedback.setText(trf("<span style='color:{0}; font-weight:600'>✓ Bravo, étape réussie ! Cliquez sur « Suivant ».</span>", theme.color('ok')))
        elif not silent:
            hint = page.hint or self.checker.default_hint(page.check)
            self.feedback.setText(trf("<span style='color:{0}'>Pas encore. {1}</span>", theme.color('error'), html.escape(msg))
                                  + (trf("<br><span style='color:{0}'>💡 {1}</span>", theme.color('muted'), html.escape(hint)) if hint else ""))
        self._update_next()

    def _skip(self):
        self.step_ok = True
        self.auto_timer.stop()
        self.highlighter.clear()
        self.feedback.setText(trf("<span style='color:{0}'>Étape passée.</span>", theme.color('faint')))
        self._update_next()

    def next_page(self):
        if self.page_idx >= len(self.lesson.pages) - 1:
            self.settings.mark_done(self.lesson.id)
            title = self.lesson.title
            nxt = self._next_lesson()
            self.close_lesson()
            if nxt:
                self.feedback.setText("")
                self.w.statusBar().showMessage(trf("Leçon « {0} » terminée. Suivante : « {1} ».", title, nxt.title), 10000)
            return
        self.show_page(self.page_idx + 1)

    def _next_lesson(self):
        if not self.lesson:
            return None
        ids = [l.id for l in self.lessons]
        i = ids.index(self.lesson.id)
        return self.lessons[i + 1] if i + 1 < len(self.lessons) else None

    # ---------------------------------------------------------------- quiz
    def _build_quiz(self, page):
        box = QWidget()
        lay = QVBoxLayout(box)
        self.quiz_groups = []
        for i, q in enumerate(page.questions, 1):
            lab = QLabel(f"<b>{i}. {html.escape(q['q'])}</b>")
            lab.setWordWrap(True)
            lay.addWidget(lab)
            grp = QButtonGroup(box)
            for j, (text, _) in enumerate(q["options"]):
                rb = QRadioButton(text)
                grp.addButton(rb, j)
                lay.addWidget(rb)
            res = QLabel()
            res.setWordWrap(True)
            lay.addWidget(res)
            grp.idClicked.connect(lambda j, q=q, res=res, grp=grp: self._answer(q, j, res, grp))
            self.quiz_groups.append((grp, q))
        lay.addStretch(1)
        self.quiz_area.setWidget(box)

    def _answer(self, q, j, res, grp):
        good = q["options"][j][1]
        right = next(t for t, ok in q["options"] if ok)
        color = theme.color("ok") if good else theme.color("error")
        msg = "✓ Exact." if good else trf("✗ La bonne réponse : « {0} ».", right)
        res.setText(trf("<span style='color:{0}'>{1}</span> <span style='color:{2}'>{3}</span>", color, html.escape(msg), theme.color('muted'), html.escape(q['explain'])))
        for b in grp.buttons():
            b.setEnabled(False)
        self._update_next()

    def _quiz_complete(self):
        return all(grp.checkedId() >= 0 for grp, _ in self.quiz_groups)
