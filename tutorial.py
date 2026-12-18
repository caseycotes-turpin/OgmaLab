"""OgmaLab – moteur du mode tutoriel (sans interface) : leçons, niveaux, progression, vérifications, projet
d'entraînement et assistant « Quel test choisir ? ».

Les leçons sont des fichiers Markdown du dossier tutorials/ (modifiables sans toucher au code) :

    ---
    id: B1-codage
    parcours: B
    ordre: 1
    titre: Coder un entretien
    durée: 15 min
    ---
    ## Comprendre
    Texte… (blocs réservés à un niveau : « :::débutant » … « ::: », idem :::intermédiaire et :::avancé)
    ## Étape : Ouvrez un entretien
    cible: arbre
    vérifier: document_ouvert
    indice: Double-cliquez sur un document dans l'Explorateur de projet.
    Texte de la consigne…
    ## Interpréter
    Texte…
    ## Quiz
    ### Question ?
    - [ ] Mauvaise réponse
    - [x] Bonne réponse
    > Explication affichée après la réponse.
"""
from i18n import tr, trf  # noqa: E402,F401
import json
import os
import re
import shutil
import sys

from PySide6.QtCore import QSettings

import i18n

LEVELS = ["Débutant", "Intermédiaire", "Avancé"]
TRACKS = {"A": tr("Prise en main du logiciel"), "B": tr("Analyse qualitative"), "C": tr("Analyse quantitative"),
          "D": tr("Méthodes mixtes"), "E": tr("Littérature et rédaction"),
          "F": tr("Essais cliniques randomisés")}
_LEVEL_TAGS = {"débutant": "Débutant", "debutant": "Débutant", "intermédiaire": "Intermédiaire",
               "intermediaire": "Intermédiaire", "avancé": "Avancé", "avance": "Avancé",
               "beginner": "Débutant", "intermediate": "Intermédiaire", "advanced": "Avancé"}


def tutorials_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "tutorials")


# ====================================================================== réglages et progression
class TutorialSettings:
    """Niveau, leçons terminées et premier lancement : propres à l'utilisateur, pas au projet."""

    def __init__(self):
        self.s = QSettings("OgmaLab", "OgmaLab")

    @property
    def level(self):
        lv = self.s.value("tutorial/level", "Intermédiaire")
        return lv if lv in LEVELS else "Intermédiaire"

    @level.setter
    def level(self, value):
        self.s.setValue("tutorial/level", value)

    @property
    def first_run_done(self):
        return str(self.s.value("tutorial/first_run_done", "false")).lower() == "true"

    def mark_first_run_done(self):
        self.s.setValue("tutorial/first_run_done", "true")

    def done(self):
        raw = self.s.value("tutorial/done", "")
        return set(x for x in str(raw).split("|") if x)

    def mark_done(self, lesson_id):
        d = self.done()
        d.add(lesson_id)
        self.s.setValue("tutorial/done", "|".join(sorted(d)))

    def reset_progress(self):
        self.s.setValue("tutorial/done", "")


# ====================================================================== leçons
class Page:
    def __init__(self, kind, title, body, target=None, check=None, hint=None):
        self.kind = kind            # "understand" | "step" | "interpret" | "quiz"
        self.title = title
        self.body = body            # Markdown (déjà filtré par niveau à l'affichage)
        self.target = target
        self.check = check
        self.hint = hint
        self.questions = []         # pour le quiz : [{"q", "options": [(texte, bon)], "explain"}]


class Lesson:
    def __init__(self, meta, pages, path):
        self.meta = meta
        self.pages = pages
        self.path = path

    @property
    def id(self):
        return self.meta.get("id", os.path.splitext(os.path.basename(self.path))[0])

    @property
    def title(self):
        return self.meta.get("titre", self.meta.get("title", self.id))

    @property
    def track(self):
        return self.meta.get("parcours", self.meta.get("track", "A"))

    @property
    def order(self):
        try:
            return int(self.meta.get("ordre", self.meta.get("order", 99)))
        except ValueError:
            return 99

    @property
    def duration(self):
        return self.meta.get("durée", self.meta.get("duree", self.meta.get("duration", "")))


def filter_level(markdown, level):
    """Garde le texte commun + les blocs « :::niveau » correspondant au niveau choisi."""
    out, keep, inside = [], True, False
    for line in markdown.splitlines():
        m = re.match(r"^:::\s*([\wéèàç]+)\s*$", line.strip(), re.I)
        if m and not inside:
            tag = _LEVEL_TAGS.get(m.group(1).lower())
            inside, keep = True, (tag == level)
            continue
        if line.strip() == ":::" and inside:
            inside, keep = False, True
            continue
        if keep:
            out.append(line)
    return "\n".join(out).strip()


def parse_lesson(text, path=""):
    meta, body = {}, text
    m = re.match(r"^﻿?---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        body = m.group(2)
    pages = []
    sections = re.split(r"^##\s+", body, flags=re.M)
    for sec in sections:
        if not sec.strip():
            continue
        head, _, content = sec.partition("\n")
        head = head.strip()
        low = head.lower()
        if low.startswith(("étape", "etape", "step")):
            title = head.split(":", 1)[1].strip() if ":" in head else head
            target = check = hint = None
            lines = content.strip("\n").splitlines()
            while lines and re.match(r"^(cible|vérifier|verifier|indice|target|check|hint)\s*:", lines[0].strip(),
                                     re.I):
                k, v = lines.pop(0).split(":", 1)
                k = k.strip().lower()
                if k in ("cible", "target"):
                    target = v.strip()
                elif k.startswith(("v", "check")):
                    check = v.strip()
                else:
                    hint = v.strip()
            pages.append(Page("step", title, "\n".join(lines).strip(), target, check, hint))
        elif low.startswith("quiz"):
            page = Page("quiz", tr("Quiz"), "")
            for q in re.split(r"^###\s+", content, flags=re.M):
                if not q.strip():
                    continue
                qhead, _, qbody = q.partition("\n")
                opts, explain = [], []
                for line in qbody.splitlines():
                    om = re.match(r"^\s*-\s*\[( |x|X)\]\s*(.+)$", line)
                    if om:
                        opts.append((om.group(2).strip(), om.group(1).lower() == "x"))
                    elif line.strip().startswith(">"):
                        explain.append(line.strip()[1:].strip())
                if opts:
                    page.questions.append({"q": qhead.strip(), "options": opts, "explain": " ".join(explain)})
            if page.questions:
                pages.append(page)
        elif low.startswith(("interpr", "interpret")):
            pages.append(Page("interpret", head, content.strip()))
        else:
            pages.append(Page("understand", head, content.strip()))
    return Lesson(meta, pages, path)


def load_lessons(folder=None):
    folder = folder or i18n.tutorials_subdir(tutorials_dir())
    lessons = []
    if not os.path.isdir(folder):
        return lessons
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(".md"):
            p = os.path.join(folder, name)
            with open(p, encoding="utf-8") as fh:
                lesson = parse_lesson(fh.read(), p)
            if lesson.pages:
                lessons.append(lesson)
    lessons.sort(key=lambda l: (l.track, l.order, l.title))
    return lessons


def load_help(folder=None):
    """Aide « Quand utiliser ce test ? » : {titre de la boîte de dialogue: Markdown}, lue dans tutorials/aide/*.md."""
    folder = os.path.join(folder or i18n.tutorials_subdir(tutorials_dir()), "aide")
    out = {}
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if not name.lower().endswith(".md"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            text = fh.read()
        for sec in re.split(r"^##\s+", text, flags=re.M)[1:]:
            head, _, body = sec.partition("\n")
            if head.strip() and body.strip():
                out[head.strip()] = body.strip()
    return out


# ====================================================================== vérifications d'étapes
CHECK_HINTS = {
    "document_ouvert": tr("Ouvrez un document en double-cliquant dessus dans l'Explorateur de projet."),
    "documents_min": tr("Importez des documents (Fichier › Importer des documents…)."),
    "theme_colore": tr("Clic droit sur un thème dans l'Explorateur de projet › « 🎨 Couleur du thème… », puis choisissez une couleur."),
    "codes_nouveaux": tr("Sélectionnez un passage dans le sous-onglet Texte (espace 🗂 Qualitatif) puis cliquez sur « Coder la sélection » (Ctrl+K)."),
    "memos_nouveaux": tr("Dans le Journal (Mémos), cliquez sur « Nouveau », écrivez un titre et un texte, puis « Sauver »."),
    "onglet": tr("Cliquez sur l'espace de travail indiqué dans la barre de gauche, puis, s'il y en a, sur le sous-onglet indiqué en haut."),
    "onglet_quant": tr("Dans l'espace « 📈 Quantitatif », cliquez sur le sous-onglet indiqué."),
    "jeu_charge": tr("Choisissez ou importez un jeu de données dans l'espace « 📈 Quantitatif »."),
    "variable_existe": tr("Créez la variable demandée (Transformer › Calculer la variable…)."),
    "etiquette": tr("Dans « Affichage des variables », colonne « Valeurs », ajoutez l'étiquette demandée (ex. 3=Neutre)."),
    "resultat": tr("Lancez l'analyse demandée depuis le menu Analyse ou Graphiques, avec les variables indiquées."),
    "filtre_actif": tr("Utilisez Données › Sélectionner des observations…"),
    "valeurs_distinctes": tr("Repérez les variantes d'écriture avec Analyse › Fréquences, puis corrigez-les (Transformer › Recoder…)."),
    "media_ouvert": tr("Double-cliquez sur le témoignage audio dans l'Explorateur de projet."),
    "intervalle_media": tr("Glissez sur la ligne de temps pour sélectionner un passage, puis cliquez sur « 🔖 Annoter »."),
    "document_nom": tr("Le document attendu n'existe pas encore dans le projet."),
    "references_min": tr("Importez un PDF d'article (avec DOI) pour créer une référence."),
    "references_completes": tr("Dans l'espace « 📚 Bibliographie », double-cliquez sur la case vide (année ou auteurs) et complétez-la."),
    "style_biblio": tr("Choisissez le style demandé dans la liste « Style » sous le tableau."),
    "eeg_charge": tr("Ouvrez l'espace « 🧬 Biosignaux » (barre de gauche), sous-onglet « 🧠 EEG », et choisissez l'enregistrement dans la liste (attendez la fin du chargement)."),
    "eeg_etape": tr("Ajoutez l'étape demandée avec le menu Prétraitement du sous-onglet « 🧠 EEG » (espace « 🧬 Biosignaux »)."),
    "oculo_charge": tr("Ouvrez l'espace « 🧬 Biosignaux » (barre de gauche), sous-onglet « 👁 Oculométrie », et choisissez l'enregistrement dans la liste (attendez la fin du chargement)."),
    "oculo_zone": tr("Cochez « ✏️ Dessiner une zone », tracez un rectangle sur l'image puis donnez-lui le nom demandé."),
    "physio_charge": tr("Ouvrez l'espace « 🧬 Biosignaux » (barre de gauche), sous-onglet « 💓 Signaux physiologiques », et choisissez l'enregistrement dans la liste (attendez la fin du traitement)."),
    "interpretation_ouverte": tr("Dans « 📊 Résultats », cliquez sur « 🔎 Interpréter ce résultat » sous le résultat."),
    "aide_ouverte": tr("Dans la boîte d'analyse, cliquez sur « ❓ Quand utiliser ce test ? »."),
    "theme_existe": tr("Créez le thème demandé en codant un passage avec ce nom."),
    "jeu_actif": tr("Choisissez le jeu de données indiqué dans la liste « Jeu de données » de l'espace « 📈 Quantitatif »."),
    "rando_essai": tr("Dans l'espace « 🎲 Essais » (barre de gauche), cliquez sur « ➕ Nouvel essai… » et remplissez le plan."),
    "rando_participants": tr("Cliquez sur « 🎲 Randomiser un participant… » autant de fois que demandé."),
    "rando_levee": tr("Cliquez sur « 🔓 Levée d'aveugle… », choisissez un participant et écrivez un motif."),
}


class StepChecker:
    """Évalue une ligne « vérifier: » contre l'état de la fenêtre principale.

    Les vérifications « *_nouveaux » et « resultat » comparent à l'état mémorisé à l'ouverture de l'étape.
    """

    def __init__(self, window):
        self.w = window
        self.baseline = {}

    def snapshot(self):
        db = self.w.db
        self.baseline = {"codes": db.count_codes(), "memos": db.count_memos(), "docs": db.count_documents(),
                         "out": db.max_quant_output_id(), "interp": self.w.quant_workspace.interpret_count,
                         "help": self._help_opened()}

    def _help_opened(self):
        hp = getattr(self.w, "help_provider", None)
        return hp.opened if hp is not None else 0

    @staticmethod
    def _split(spec):
        return [t.strip('"') for t in re.findall(r'"[^"]*"|\S+', spec)]

    def check(self, spec):
        """Retourne (réussi, message)."""
        if not spec:
            return True, ""
        parts = self._split(spec)
        kind, args = check_kind(parts[0]), parts[1:]
        db, w = self.w.db, self.w
        ws = w.quant_workspace
        try:
            if kind == "aucun":
                return True, ""
            if kind == "document_ouvert":
                return w.current_doc_id is not None, ""
            if kind == "documents_min":
                return db.count_documents() >= int(args[0]), ""
            if kind == "codes_nouveaux":
                n = db.count_codes() - self.baseline.get("codes", 0)
                return n >= int(args[0]), trf("{0} sur {1} codage(s) réalisé(s) dans cette étape.", max(n, 0), args[0])
            if kind == "theme_colore":
                n = len(db.get_theme_colors())
                return n >= 1, trf("{0} thème(s) avec une couleur.", n)
            if kind == "memos_nouveaux":
                n = db.count_memos() - self.baseline.get("memos", 0)
                return n >= int(args[0]), trf("{0} sur {1} mémo(s) enregistré(s) dans cette étape.", max(n, 0), args[0])
            if kind == "onglet":
                cur = w.current_tab_text() if hasattr(w, "current_tab_text") else w.tabs.tabText(w.tabs.currentIndex())
                return " ".join(args).lower() in cur.lower(), ""
            if kind == "onglet_quant":
                cur = ws.tabs.tabText(ws.tabs.currentIndex())
                return " ".join(args).lower() in cur.lower(), ""
            if kind == "jeu_charge":
                return ws.ds is not None and ws.ds.n_rows > 0, ""
            if kind == "variable_existe":
                return ws.ds is not None and args[0] in ws.ds.names(), ""
            if kind == "etiquette":
                if ws.ds is None or args[0] not in ws.ds.names():
                    return False, ""
                return args[1] in ws.ds.var(args[0])["values"], ""
            if kind == "interpretation_ouverte":
                return ws.interpret_count > self.baseline.get("interp", 0), ""
            if kind == "aide_ouverte":
                return self._help_opened() > self.baseline.get("help", 0), ""
            if kind == "valeurs_distinctes":
                if ws.ds is None or args[0] not in ws.ds.names():
                    return False, ""
                col = ws.ds.df[args[0]].dropna().astype(str).str.strip()
                n = col[col != ""].nunique()
                return n == int(args[1]), trf("{0} compte actuellement {1} valeurs différentes (attendu : {2}).", args[0], n, args[1])
            if kind == "media_ouvert":
                return w.current_doc_id is not None and w.current_doc_kind == "media", ""
            if kind == "intervalle_media":
                n = sum(1 for d in db.get_documents() if d["kind"] != "text"
                        for r in db.get_video_codes(d["id"]) if r["end_ms"] is not None)
                return n >= (int(args[0]) if args else 1), ""
            if kind == "document_nom":
                key = " ".join(args).lower()
                return any(key in (d["name"] or "").lower() for d in db.get_documents()), ""
            if kind == "references_min":
                return len(db.get_bibliography()) >= int(args[0]), ""
            if kind == "references_completes":
                bad = [r["citation_key"] for r in db.get_bibliography() if not (r["year"] or "").strip()
                       or not (r["authors"] or "").strip()]
                return not bad, (trf("Référence(s) incomplète(s) : {0}.", ', '.join(bad)) if bad else "")
            if kind == "style_biblio":
                return " ".join(args).lower() in w.bib_style.currentText().lower(), ""
            if kind == "filtre_actif":
                return ws.ds is not None and bool(ws.ds.settings.get("filter")), ""
            if kind == "theme_existe":
                name = " ".join(args).lower()
                return any(t.lower() == name or t.lower().startswith(name + "/") for t in db.get_theme_names()), ""
            if kind == "eeg_charge":
                eeg = getattr(w, "eeg_workspace", None)
                return eeg is not None and eeg.raw_orig is not None, ""
            if kind == "eeg_etape":
                eeg = getattr(w, "eeg_workspace", None)
                ops = [st["op"] for st in (eeg.steps if eeg is not None else [])]
                ok = args[0] in ops and (args[0] != "bads" or bool(eeg._current_bads()) or "interpolate" in ops)
                return ok, "" if ok else trf("Étapes actuelles : {0}.", ', '.join(ops) or tr('aucune'))
            if kind == "oculo_charge":
                eye = getattr(w, "eye_workspace", None)
                return eye is not None and eye.rec is not None, ""
            if kind == "physio_charge":
                phys = getattr(w, "physio_workspace", None)
                return phys is not None and phys.rec is not None and phys.trace is not None, ""
            if kind == "oculo_zone":
                eye = getattr(w, "eye_workspace", None)
                name = " ".join(args).lower()
                names = [a["name"].lower() for st in ((eye.settings.get("stimuli") or {}).values() if eye else [])
                         for a in (st.get("aois") or [])]
                ok = name in names
                return ok, "" if ok else trf("Zones actuelles : {0}.", ', '.join(sorted(set(names))) or tr('aucune'))
            if kind == "jeu_actif":
                key = " ".join(args).lower()
                return ws.ds is not None and key in ws.ds.name.lower(), (
                    "" if ws.ds is not None and key in ws.ds.name.lower() else trf("Jeu de données actif : {0}.", ws.ds.name if ws.ds else tr('aucun')))
            if kind in ("rando_essai", "rando_participants", "rando_levee"):
                rct = getattr(w, "rct_workspace", None)
                if rct is None or rct.settings is None:
                    return False, tr("Aucun essai sélectionné dans l'espace « 🎲 Essais ».")
                if kind == "rando_essai":
                    need_strata = bool(args) and args[0].lower() in ("strates", "strata")
                    ok = not need_strata or bool(rct.settings.get("strata"))
                    return ok, "" if ok else tr("L'essai n'a pas de facteur de stratification.")
                if kind == "rando_participants":
                    n = rct.allocated_count()
                    return n >= int(args[0]), trf("{0} sur {1} participant(s) randomisé(s).", n, args[0])
                ok = any(row["action"] == "unblind" for row in db.get_rct_log(rct.trial_id))
                return ok, ""
            if kind == "resultat":
                title, words = args[0], args[1:]
                for row in db.get_quant_outputs_since(self.baseline.get("out", 0)):
                    if row["title"] != title:
                        continue
                    content = json.dumps(json.loads(row["content_json"]), ensure_ascii=False)
                    ok = True
                    for word in words:
                        label = ws.ds.label(word) if ws.ds is not None and word in ws.ds.names() else word
                        if word not in content and label not in content:
                            ok = False
                    if ok:
                        return True, ""
                return False, trf("Aucun nouveau résultat « {0} » avec : {1}.", title, ', '.join(words) or '—')
        except (IndexError, ValueError, KeyError) as e:
            return False, trf("Vérification mal écrite dans la leçon ({0}) : {1}", spec, e)
        return False, trf("Type de vérification inconnu : {0}", kind)

    @staticmethod
    def default_hint(spec):
        if not spec:
            return ""
        return CHECK_HINTS.get(check_kind(spec.split()[0]), "")


# ====================================================================== « Quel test choisir ? »
# Nœuds : {"q": question, "help": aide, "options": [(libellé, nœud_suivant)]} ; feuilles : {"test", "why", "action"}
CHOOSER = {
    "start": {"q": tr("Quel est l'objectif de votre analyse ?"),
              "help": tr("Partez de votre question de recherche : décrire, comparer, mettre en relation ou prédire."),
              "options": [(tr("Décrire une variable (distribution, tendance centrale, dispersion)"), "describe"),
                          (tr("Comparer des groupes ou des conditions"), "cmp_dv"),
                          (tr("Étudier la relation entre deux variables"), "rel"),
                          (tr("Prédire une variable à partir d'une ou plusieurs autres"), "pred"),
                          (tr("Comparer une répartition observée à une répartition attendue"), "fit"),
                          (tr("Vérifier un questionnaire (fiabilité, dimensions)"), "scale"),
                          (tr("Regrouper des participants en profils ou distinguer des groupes"), "classify"),
                          (tr("Analyser un enregistrement EEG"), "eeg"),
                          (tr("Analyser des données d'oculométrie (eye-tracking)"), "eye"),
                          (tr("Analyser des signaux physiologiques (conductance de la peau, cœur, respiration)"), "physio"),
                          (tr("Planifier, randomiser ou analyser un essai clinique randomisé"), "rct")]},
    "rct": {"q": tr("Où en est votre essai ?"),
            "help": tr("Un essai randomisé se planifie (taille d'échantillon, randomisation) avant d'être analysé selon le plan prévu au protocole."),
            "options": [(tr("Je calcule le nombre de participants nécessaires"), "R_rct_n"),
                        (tr("Je prépare la liste de randomisation ou je randomise des participants"), "R_rct_rand"),
                        (tr("Je décris le flux des participants (CONSORT) ou leurs caractéristiques initiales"), "rct_desc"),
                        (tr("J'analyse le critère principal"), "rct_out"),
                        (tr("Mon essai a un plan particulier (croisé, en grappes, non-infériorité)"), "rct_design")]},
    "rct_desc": {"q": tr("Que voulez-vous décrire ?"), "help": tr("Ces deux éléments sont exigés par CONSORT."),
                 "options": [(tr("Le parcours des participants, de l'éligibilité à l'analyse"), "R_rct_consort"),
                             (tr("Les caractéristiques des bras au départ (tableau 1)"), "R_rct_t1")]},
    "rct_out": {"q": tr("Quel est le type de critère principal ?"),
                "help": tr("Analysez en intention de traiter : chaque participant dans le bras où il a été randomisé."),
                "options": [(tr("Continu, mesuré une fois après l'intervention (avec ou sans mesure initiale)"), "R_rct_cont"),
                            (tr("Continu, mesuré plusieurs fois pendant le suivi"), "R_rct_long"),
                            (tr("Binaire (oui/non : rémission, décès…)"), "R_rct_bin"),
                            (tr("Délai jusqu'à un événement (rechute, décès), avec des suivis incomplets"), "R_rct_surv"),
                            (tr("L'effet diffère-t-il selon le sexe, l'âge, le site… ?"), "R_rct_sub")]},
    "rct_design": {"q": tr("Quel est le plan ?"), "help": tr("Chaque plan demande une analyse qui respecte sa structure."),
                   "options": [(tr("Chaque participant reçoit les deux traitements, dans un ordre tiré au sort"), "R_rct_cross"),
                               (tr("Des groupes entiers (écoles, cliniques) sont randomisés"), "R_rct_cluster"),
                               (tr("Je veux montrer qu'un traitement n'est pas moins bon (ou équivalent)"), "R_rct_ni")]},
    "eye": {"q": tr("Que voulez-vous savoir sur le regard ?"),
            "help": tr("Importez l'enregistrement dans Biosignaux › Oculométrie, renseignez la géométrie de l'écran et ajoutez l'image du stimulus."),
            "options": [(tr("Combien de temps et à quel moment une partie de l'image est regardée"), "R_aoi"),
                        (tr("Où le regard se concentre (vue d'ensemble)"), "R_heat"),
                        (tr("Dans quel ordre le regard parcourt l'image"), "R_scan"),
                        (tr("L'effort mental ou l'éveil (taille de la pupille)"), "R_pupil"),
                        (tr("Contrôler la qualité et décrire fixations et saccades"), "R_fix")]},
    "physio": {"q": tr("Que voulez-vous savoir à partir des signaux physiologiques ?"),
               "help": tr("Importez l'enregistrement dans Biosignaux › Signaux physiologiques et vérifiez les canaux (Réglages › Signaux et détection)."),
               "options": [(tr("Contrôler la qualité et décrire le niveau d'éveil sur toute la séance"), "R_phys_ov"),
                           (tr("La réaction à des stimuli ou à des moments précis (images, sons, scènes codées)"), "R_phys_ev"),
                           (tr("Comparer des phases (repos, tâche, récupération) ou suivre l'évolution dans le temps"), "R_phys_per"),
                           (tr("La variabilité de la fréquence cardiaque (stress, récupération)"), "R_phys_hrv")]},
    "eeg": {"q": tr("Que voulez-vous étudier dans le signal EEG ?"),
            "help": tr("Nettoyez d'abord le signal (Biosignaux › EEG › Prétraitement : filtre, canaux défectueux, ICA)."),
            "options": [(tr("La réponse moyenne à un événement (P300, N400…)"), "R_erp"),
                        (tr("Les rythmes cérébraux (alpha, thêta…) sur tout l'enregistrement"), "R_band"),
                        (tr("L'évolution des rythmes juste après un événement"), "R_tfr"),
                        (tr("Retirer les clignements et mouvements des yeux"), "R_ica")]},
    "describe": {"q": tr("Quel est le niveau de mesure de la variable ?"),
                 "help": tr("Nominale = catégories sans ordre (ville) ; ordinale = catégories ordonnées (Likert) ; échelle = mesure numérique (âge, score)."),
                 "options": [(tr("Nominale ou ordinale"), "R_freq"), (tr("Échelle (quantitative)"), "R_desc")]},
    "cmp_dv": {"q": tr("Quel est le niveau de mesure de la variable que vous comparez (variable dépendante) ?"),
               "help": tr("La variable dépendante est celle que vous mesurez et comparez entre les groupes."),
               "options": [(tr("Échelle (quantitative)"), "cmp_k_scale"), (tr("Ordinale"), "cmp_k_ord"),
                           (tr("Nominale (catégories)"), "cmp_nom")]},
    "cmp_k_scale": {"q": tr("Combien de groupes ou de conditions comparez-vous ?"),
                    "options": [(tr("Un seul groupe, comparé à une valeur de référence"), "R_t1"),
                                (tr("Deux"), "two_scale"), (tr("Trois ou plus"), "k_scale"),
                                (tr("Plusieurs facteurs croisés, ou en contrôlant une covariable"), "R_glm"),
                                (tr("Plusieurs variables dépendantes à la fois"), "R_manova")]},
    "two_scale": {"q": tr("Les deux mesures viennent-elles des mêmes participants ?"),
                  "help": tr("Mesures répétées (avant / après) ou paires appariées = échantillons liés."),
                  "options": [(tr("Non, deux groupes différents (indépendants)"), "two_ind_norm"),
                              (tr("Oui, mêmes participants (appariés)"), "two_pair_norm")]},
    "two_ind_norm": {"q": tr("La variable est-elle à peu près normale dans chaque groupe (ou n ≥ 30 par groupe) ?"),
                     "help": tr("Vérifiez-le avec Analyse › Statistiques descriptives › Explorer (tests de normalité, Q-Q)."),
                     "options": [(tr("Oui"), "R_tind"), (tr("Non, et les effectifs sont petits"), "R_mw"),
                                 (tr("Je ne sais pas"), "R_explore")]},
    "two_pair_norm": {"q": tr("Les différences entre les deux mesures sont-elles à peu près normales (ou n ≥ 30) ?"),
                      "options": [(tr("Oui"), "R_tpair"), (tr("Non, et l'effectif est petit"), "R_wil"),
                                  (tr("Je ne sais pas"), "R_explore")]},
    "k_scale": {"q": tr("Les mesures viennent-elles des mêmes participants ?"),
                "options": [(tr("Non, groupes indépendants"), "k_ind_norm"), (tr("Oui, mesures répétées"), "k_rm")]},
    "k_rm": {"q": tr("Vos mesures répétées sont-elles complètes et à peu près normales ?"),
             "help": tr("L'ANOVA à mesures répétées exige que chaque participant ait toutes les mesures. Le modèle mixte accepte des mesures manquantes ; Friedman convient aux petits échantillons non normaux."),
             "options": [(tr("Oui, chaque participant a toutes les mesures"), "R_rm"),
                         (tr("Il manque des mesures, ou les moments varient"), "R_mixed"),
                         (tr("Non normales, et l'effectif est petit"), "R_fried")]},
    "k_ind_norm": {"q": tr("La variable est-elle à peu près normale dans chaque groupe (ou n ≥ 30 par groupe) ?"),
                   "options": [(tr("Oui"), "R_anova"), (tr("Non, et les effectifs sont petits"), "R_kw"),
                               (tr("Je ne sais pas"), "R_explore")]},
    "cmp_k_ord": {"q": tr("Combien de groupes et de quel type ?"),
                  "options": [(tr("Deux groupes indépendants"), "R_mw"), (tr("Deux mesures appariées"), "R_wil"),
                              (tr("Trois groupes indépendants ou plus"), "R_kw"), (tr("Trois mesures répétées ou plus"), "R_fried")]},
    "cmp_nom": {"q": tr("Les groupes sont-ils indépendants ?"),
                "options": [(tr("Oui, groupes différents"), "R_chi2"), (tr("Non, deux mesures dichotomiques appariées"), "R_mcn"),
                            (tr("Non, trois mesures dichotomiques répétées ou plus"), "R_cochran")]},
    "rel": {"q": tr("Quel est le niveau de mesure des deux variables ?"),
            "options": [(tr("Les deux sont à échelle"), "rel_norm"), (tr("Au moins une est ordinale"), "R_spearman"),
                        (tr("Les deux sont nominales"), "R_chi2"),
                        (tr("Deux variables à échelle, en contrôlant une troisième"), "R_partial")]},
    "rel_norm": {"q": tr("La relation est-elle à peu près linéaire, sans valeurs extrêmes marquées ?"),
                 "help": tr("Regardez d'abord un nuage de points (Graphiques › Générateur de graphiques)."),
                 "options": [(tr("Oui"), "R_pearson"), (tr("Non ou je ne suis pas sûr·e"), "R_spearman")]},
    "pred": {"q": tr("Quel est le niveau de mesure de la variable à prédire ?"),
             "options": [(tr("Échelle (quantitative)"), "R_reg"), (tr("Binaire (deux modalités)"), "R_logit"),
                         (tr("Nominale à trois modalités ou plus"), "R_mnlogit"), (tr("Ordinale (catégories ordonnées)"),
                                                                              "R_ordinal")]},
    "scale": {"q": tr("Que voulez-vous vérifier ?"),
              "options": [(tr("La cohérence interne d'une échelle (les items mesurent-ils la même chose ?)"), "R_alpha"),
                          (tr("Les dimensions d'un questionnaire (quels items vont ensemble ?)"), "R_fa")]},
    "classify": {"q": tr("Les groupes sont-ils déjà connus ?"),
                 "help": tr("Former des profils à partir des données = classification ; expliquer des groupes existants = analyse discriminante (ou régression logistique)."),
                 "options": [(tr("Non, je veux former des profils (grand échantillon, nombre de classes à peu près connu)"),
                              "R_kmeans"),
                             (tr("Non, je veux former des profils (petit échantillon, nombre de classes inconnu)"),
                              "R_hclust"),
                             (tr("Oui, je veux savoir ce qui distingue des groupes connus"), "R_disc")]},
    "fit": {"q": tr("Combien de catégories la variable comporte-t-elle ?"),
            "options": [(tr("Deux"), "R_binom"), (tr("Trois ou plus"), "R_chi2fit")]},

    "R_freq": {"test": tr("Fréquences"), "action": "_dlg_frequencies",
               "why": tr("Pour une variable catégorielle, on décrit la répartition des effectifs et des pourcentages. Le mode (et la médiane si elle est ordinale) résume la tendance centrale.")},
    "R_desc": {"test": tr("Descriptives / Explorer"), "action": "_dlg_explore",
               "why": tr("Pour une variable à échelle : moyenne, écart type, médiane, asymétrie et aplatissement. Explorer ajoute les tests de normalité et les graphiques (boîte, histogramme, Q-Q).")},
    "R_explore": {"test": tr("Explorer (vérifier la normalité d'abord)"), "action": "_dlg_explore",
                  "why": tr("Avant de choisir entre test paramétrique et non paramétrique, examinez la distribution dans chaque groupe (facteur = variable de groupe) : Shapiro-Wilk, Q-Q normal, boîtes. Revenez ensuite à cet assistant.")},
    "R_t1": {"test": tr("Test t pour échantillon unique"), "action": "_dlg_t_one",
             "why": tr("Compare la moyenne d'un groupe à une valeur de référence (norme, point milieu d'échelle). Hypothèse : distribution à peu près normale ou n ≥ 30.")},
    "R_tind": {"test": tr("Test t pour échantillons indépendants"), "action": "_dlg_t_ind",
               "why": tr("Compare les moyennes de deux groupes indépendants. Si le test de Levene est significatif, lisez la ligne « variances inégales » (Welch). Rapportez le d de Cohen.")},
    "R_tpair": {"test": tr("Test t pour échantillons appariés"), "action": "_dlg_t_paired",
                "why": tr("Compare deux mesures des mêmes participants (avant / après). Hypothèse : les différences sont à peu près normales. Rapportez le dz de Cohen.")},
    "R_mw": {"test": tr("Test U de Mann-Whitney"), "action": "_dlg_np_mw",
             "why": tr("Alternative non paramétrique au t indépendant : compare les rangs de deux groupes indépendants. Convient aux variables ordinales et aux petits échantillons non normaux.")},
    "R_wil": {"test": tr("Test des rangs signés de Wilcoxon"), "action": "_dlg_np_two_related",
              "why": tr("Alternative non paramétrique au t apparié : compare deux mesures liées à partir des rangs des différences.")},
    "R_anova": {"test": tr("ANOVA à 1 facteur (+ post hoc)"), "action": "_dlg_anova",
                "why": tr("Compare les moyennes de trois groupes indépendants ou plus. Si Levene est significatif, demandez Welch et Games-Howell ; sinon Tukey. Rapportez l'êta carré.")},
    "R_kw": {"test": tr("Test H de Kruskal-Wallis"), "action": "_dlg_np_kw",
             "why": tr("Alternative non paramétrique à l'ANOVA : compare les rangs de trois groupes indépendants ou plus, avec comparaisons de Dunn corrigées (Bonferroni).")},
    "R_fried": {"test": tr("Test de Friedman"), "action": "_dlg_np_k_related",
                "why": tr("Compare trois mesures répétées ou plus à partir des rangs (W de Kendall comme taille d'effet).")},
    "R_rm": {"test": tr("ANOVA à mesures répétées"), "action": "_dlg_rm",
             "why": tr("Compare trois mesures répétées ou plus des mêmes participants ; ajoutez un facteur inter-sujets pour un plan mixte (temps × groupe). Vérifiez la sphéricité (Mauchly) et lisez Greenhouse-Geisser si elle est violée. Rapportez l'êta carré partiel.")},
    "R_mixed": {"test": tr("Modèle linéaire mixte"), "action": "_dlg_mixed",
                "why": tr("Analyse les mesures répétées même incomplètes, avec une constante aléatoire par participant. Les données doivent être au format long : Données › Restructurer (format large → long).")},
    "R_glm": {"test": tr("Modèle linéaire général univarié (ANOVA factorielle, ANCOVA)"), "action": "_dlg_glm",
              "why": tr("Teste plusieurs facteurs et leur interaction, ou compare des groupes en contrôlant une covariable (ex. le score avant). Vérifiez Levene et, en ANCOVA, l'homogénéité des pentes.")},
    "R_manova": {"test": "MANOVA", "action": "_dlg_manova",
                 "why": tr("Compare des groupes sur plusieurs variables dépendantes liées à la fois. Rapportez le lambda de Wilks (ou la trace de Pillai si M de Box est significatif), puis les ANOVA univariées.")},
    "R_partial": {"test": tr("Corrélation partielle"), "action": "_dlg_partial",
                  "why": tr("Mesure la relation entre deux variables à échelle en retirant l'effet d'une ou plusieurs variables de contrôle. Comparez-la à la corrélation simple.")},
    "R_mnlogit": {"test": tr("Régression logistique multinomiale"), "action": "_dlg_mnlogit",
                  "why": tr("Prédit une variable nominale à trois modalités ou plus ; chaque modalité est comparée à une modalité de référence.")},
    "R_ordinal": {"test": tr("Régression ordinale"), "action": "_dlg_ordinal",
                  "why": tr("Prédit une variable à catégories ordonnées (ex. Likert). Vérifiez le test des droites parallèles (il doit être non significatif).")},
    "R_alpha": {"test": tr("Analyse de fiabilité (alpha de Cronbach)"), "action": "_dlg_reliability",
                "why": tr("Vérifie la cohérence interne d'une échelle avant d'en faire un score. Repérez les items à inverser (corrélation élément-total négative). α ≥ ,70 est généralement acceptable.")},
    "R_fa": {"test": tr("Analyse factorielle (ACP, AFE)"), "action": "_dlg_factor",
             "why": tr("Découvre combien de dimensions mesurent vos items et lesquels vont ensemble. Vérifiez KMO et Bartlett, choisissez le nombre de facteurs avec l'analyse parallèle, préférez une rotation oblique (Oblimin) si les dimensions sont liées.")},
    "R_kmeans": {"test": tr("Classification en k-moyennes"), "action": "_dlg_kmeans",
                 "why": tr("Répartit les participants en k profils homogènes. Standardisez les variables, comparez plusieurs valeurs de k (silhouette) et décrivez chaque profil.")},
    "R_hclust": {"test": tr("Classification hiérarchique"), "action": "_dlg_hclust",
                 "why": tr("Construit un arbre de regroupement (méthode de Ward) ; le grand saut du coefficient d'agrégation suggère le nombre de classes.")},
    "R_disc": {"test": tr("Analyse discriminante"), "action": "_dlg_discriminant",
               "why": tr("Trouve les combinaisons de variables qui séparent le mieux des groupes connus et évalue le classement (validation croisée). La régression logistique est une alternative moins exigeante.")},
    "R_chi2": {"test": tr("Tableaux croisés + khi-carré"), "action": "_dlg_crosstabs",
               "why": tr("Teste l'association entre deux variables catégorielles. Vérifiez la note sur les effectifs théoriques < 5 (test exact de Fisher pour un 2 × 2). Rapportez le V de Cramer.")},
    "R_mcn": {"test": tr("Test de McNemar"), "action": "_dlg_np_two_related",
              "why": tr("Compare deux mesures dichotomiques des mêmes participants (ex. oui/non avant et après).")},
    "R_cochran": {"test": tr("Test Q de Cochran"), "action": "_dlg_np_k_related",
                  "why": tr("Généralise McNemar à trois mesures dichotomiques répétées ou plus.")},
    "R_pearson": {"test": tr("Corrélation de Pearson"), "action": "_dlg_corr",
                  "why": tr("Mesure la force d'une relation linéaire entre deux variables à échelle. Une corrélation n'implique pas de causalité ; regardez toujours le nuage de points.")},
    "R_spearman": {"test": tr("Corrélation de Spearman (ou tau-b de Kendall)"), "action": "_dlg_corr",
                   "why": tr("Corrélation sur les rangs : adaptée aux variables ordinales, aux relations monotones non linéaires et aux valeurs extrêmes. Cochez Spearman ou Kendall dans la boîte.")},
    "R_reg": {"test": tr("Régression linéaire"), "action": "_dlg_regression",
              "why": tr("Prédit une variable à échelle à partir d'un ou plusieurs prédicteurs. Vérifiez les résidus (normalité, homoscédasticité) et la colinéarité (VIF < 10).")},
    "R_logit": {"test": tr("Régression logistique binaire"), "action": "_dlg_logit",
                "why": tr("Prédit une variable à deux modalités ; les effets s'expriment en rapports de cotes (Exp(B)). Visez environ 10 événements par prédicteur et vérifiez Hosmer-Lemeshow.")},
    "R_erp": {"test": tr("Potentiels évoqués (ERP)"), "action": "eeg:dlg_erp",
              "why": tr("Moyenne les essais alignés sur un événement. Fixez la fenêtre de mesure à l'avance (ex. P300 : 250 – 500 ms à Pz) et rejetez les essais trop amples après correction ICA.")},
    "R_band": {"test": tr("Puissance par bande de fréquences"), "action": "eeg:dlg_band",
               "why": tr("Mesure la puissance delta, thêta, alpha, bêta, gamma par électrode (méthode de Welch). La puissance relative réduit les différences individuelles.")},
    "R_tfr": {"test": tr("Temps-fréquence"), "action": "eeg:dlg_tfr",
              "why": tr("Montre les hausses et baisses de puissance par fréquence autour d'un événement (ERS/ERD), avec une correction de ligne de base.")},
    "R_ica": {"test": tr("Analyse en composantes indépendantes (ICA)"), "action": "eeg:dlg_ica",
              "why": tr("Sépare les artefacts oculaires du signal cérébral ; filtrez d'abord et indiquez le canal EOG.")},
    "R_rct_n": {"test": tr("Taille d'échantillon"), "action": "rctm:sample_size",
                "why": tr("Fixez l'effet minimal cliniquement important, la variabilité, α et la puissance ; ajoutez les abandons et l'effet de plan des grappes.")},
    "R_rct_rand": {"test": tr("Plan de randomisation"), "action": "rct:new_trial",
                   "why": tr("Blocs permutés de taille variable, stratifiés sur les facteurs pronostiques majeurs ; allocation dissimulée et journal d'audit.")},
    "R_rct_consort": {"test": tr("Diagramme CONSORT"), "action": "rctm:consort",
                      "why": tr("Montre combien de personnes ont été évaluées, randomisées, perdues de vue et analysées dans chaque bras.")},
    "R_rct_t1": {"test": tr("Tableau 1 (caractéristiques initiales)"), "action": "rctm:table1",
                 "why": tr("Décrit les bras au départ avec des différences standardisées, sans valeurs p.")},
    "R_rct_cont": {"test": tr("Critère continu (ANCOVA)"), "action": "rctm:continuous",
                   "why": tr("Différence de moyennes ajustée sur la mesure initiale : plus précise que la comparaison des moyennes finales ou des changements.")},
    "R_rct_long": {"test": tr("Suivi longitudinal (bras × temps)"), "action": "rctm:longitudinal",
                   "why": tr("Le modèle mixte utilise toutes les mesures disponibles et estime l'écart entre bras à chaque temps.")},
    "R_rct_bin": {"test": tr("Critère binaire (risques)"), "action": "rctm:binary",
                  "why": tr("Différence de risques, risque relatif, rapport de cotes et nombre de sujets à traiter, avec leurs IC.")},
    "R_rct_surv": {"test": tr("Analyse de survie (Kaplan-Meier, Cox)"), "action": "rctm:survival",
                   "why": tr("Tient compte des suivis incomplets (censure) : courbes de Kaplan-Meier, test du log-rank et rapport de risques de Cox.")},
    "R_rct_sub": {"test": tr("Analyse en sous-groupes"), "action": "rctm:subgroups",
                  "why": tr("Le test d'interaction et le graphique en forêt disent si l'effet varie ; à interpréter avec prudence.")},
    "R_rct_cross": {"test": tr("Essai croisé 2×2"), "action": "rctm:crossover",
                    "why": tr("Chaque participant est son propre témoin ; vérifiez l'effet de report et la période de sevrage.")},
    "R_rct_cluster": {"test": tr("Essai randomisé en grappes"), "action": "rctm:cluster",
                      "why": tr("Le modèle mixte tient compte de la ressemblance des membres d'une grappe (CCI).")},
    "R_rct_ni": {"test": tr("Non-infériorité / équivalence"), "action": "rctm:noninferiority",
                 "why": tr("On compare l'intervalle de confiance de la différence à une marge fixée à l'avance.")},
    "R_phys_ov": {"test": tr("Vue d'ensemble et qualité du signal"), "action": "physio:do_overview",
                  "why": tr("Niveau tonique, nombre de réponses électrodermales, fréquence cardiaque et respiration : regardez la figure pour repérer les artefacts avant toute autre analyse.")},
    "R_phys_ev": {"test": tr("Réponses aux événements"), "action": "physio:dlg_events",
                  "why": tr("Pour chaque événement : réponse électrodermale dans la fenêtre de latence (1 à 4 s), variation de la fréquence cardiaque et de la respiration ; comparez ensuite les conditions par participant.")},
    "R_phys_per": {"test": tr("Mesures par période"), "action": "physio:dlg_periods",
                   "why": tr("Moyennes par phase ou par fenêtre : niveau tonique, réponses par minute, fréquence cardiaque, RMSSD et respiration.")},
    "R_phys_hrv": {"test": tr("Variabilité cardiaque (VFC)"), "action": "physio:dlg_hrv",
                   "why": tr("RMSSD, SDNN, puissances LF et HF sur une période d'au moins 2 minutes (5 minutes de préférence), avec un ECG de préférence.")},
    "R_aoi": {"test": tr("Zones d'intérêt (AOI)"), "action": "eye:dlg_aoi",
              "why": tr("Délai avant la première fixation, temps total et nombre de fixations par zone. Définissez les zones avant de voir les données et gardez une marge d'environ 1° autour des objets.")},
    "R_heat": {"test": tr("Carte de chaleur"), "action": "eye:dlg_heatmap",
               "why": tr("Vue descriptive de la répartition du regard ; utile pour illustrer, pas pour tester.")},
    "R_scan": {"test": tr("Parcours oculaire"), "action": "eye:do_scanpath",
               "why": tr("Montre l'ordre des fixations sur l'essai affiché et la séquence des zones visitées.")},
    "R_pupil": {"test": tr("Pupillométrie"), "action": "eye:dlg_pupil",
                "why": tr("Variation du diamètre pupillaire par rapport à une ligne de base ; n'utilisez que des stimuli de même luminance.")},
    "R_fix": {"test": tr("Fixations et saccades"), "action": "eye:do_summary",
              "why": tr("Nombre et durée des fixations, amplitude des saccades, clignements et données perdues : à regarder avant toute autre analyse.")},
    "R_binom": {"test": tr("Test binomial"), "action": "_dlg_np_binom",
                "why": tr("Compare la proportion observée d'une variable dichotomique à une proportion attendue.")},
    "R_chi2fit": {"test": tr("Khi-carré d'ajustement"), "action": "_dlg_np_chi",
                  "why": tr("Compare la répartition observée des catégories à une répartition attendue (égale ou définie par vous).")},
}


# ====================================================================== projet d'entraînement
INTERVIEWS = [
    (tr("Entretien 01 – Camille (licence, psychologie)"), tr("Intervieweuse : Pour commencer, comment décrirais-tu ton niveau de stress ce semestre ?\n\nCamille : Honnêtement, élevé. Surtout pendant la période des examens. Je dors mal, je me réveille la nuit en pensant à tout ce que je n'ai pas fini. J'ai l'impression que les travaux s'empilent et que je n'arrive jamais à rattraper mon retard.\n\nIntervieweuse : Qu'est-ce qui contribue le plus à ce stress ?\n\nCamille : Les échéances qui tombent toutes en même temps. Et aussi l'argent : je travaille vingt heures par semaine dans un café pour payer mon loyer, donc j'ai moins de temps pour étudier que les autres. Parfois je me sens coupable de ne pas être assez présente pour mes amis.\n\nIntervieweuse : Qu'est-ce que tu fais pour faire face ?\n\nCamille : J'ai commencé la méditation avec une application il y a deux mois. Dix minutes le matin. Au début je trouvais ça inutile, mais maintenant je remarque que je respire mieux avant un examen. Je parle aussi beaucoup avec ma sœur, elle me rassure. Le soutien de ma famille, c'est vraiment ce qui me tient.\n\nIntervieweuse : Et l'université, est-ce qu'elle t'aide ?\n\nCamille : Il y a un service d'aide psychologique, mais il faut attendre trois semaines pour un rendez-vous. Ça décourage. J'aimerais que les profs coordonnent mieux les dates de remise.")),
    (tr("Entretien 02 – Mehdi (master, génie)"), tr("Intervieweur : Comment vis-tu la charge de travail en master ?\n\nMehdi : C'est intense mais je le savais en m'inscrivant. Le plus dur, c'est le projet de recherche : il n'y a pas de cadre, tu dois t'organiser seul. Je procrastine beaucoup et après je panique.\n\nIntervieweur : Comment se manifeste ce stress ?\n\nMehdi : Des maux de tête, de l'irritabilité. Je deviens impatient avec ma copine. Et je mange n'importe comment quand une échéance approche.\n\nIntervieweur : As-tu des stratégies pour le gérer ?\n\nMehdi : Le sport, clairement. Je cours trois fois par semaine. Après une course, j'ai la tête vidée, je retrouve de l'énergie pour coder. Quand j'arrête de courir pendant les examens, je le regrette tout de suite. J'utilise aussi une liste de tâches avec des petits objectifs, ça m'aide à voir que j'avance.\n\nIntervieweur : Et le soutien autour de toi ?\n\nMehdi : Mon directeur est disponible mais je n'ose pas toujours lui écrire, j'ai peur de paraître incompétent. Entre étudiants du labo, on s'entraide, on se partage nos codes. Ça, c'est précieux.")),
    (tr("Entretien 03 – Sofia (licence, sciences infirmières)"), tr("Intervieweuse : Peux-tu me parler de ton expérience des stages ?\n\nSofia : Les stages à l'hôpital, c'est là que je stresse le plus. On a peur de faire une erreur avec un patient. Les gardes sont longues, et après il faut encore rédiger les rapports de stage.\n\nIntervieweuse : Comment cela affecte-t-il ton quotidien ?\n\nSofia : Je suis épuisée. Je n'ai plus d'énergie pour voir mes amis, je m'isole un peu. Certains matins, j'ai une boule au ventre avant de partir.\n\nIntervieweuse : Qu'est-ce qui t'aide ?\n\nSofia : J'ai essayé la méditation mais je n'arrive pas à rester assise sans penser à tout ce que j'ai à faire, ça m'énerve plus qu'autre chose. Ce qui marche pour moi, c'est la danse : deux soirs par semaine, je ne pense à rien d'autre. Et parler avec les autres stagiaires : on vit la même chose, on se comprend sans expliquer.\n\nIntervieweuse : As-tu déjà pensé à abandonner ?\n\nSofia : Une fois, en deuxième année. Une infirmière de mon unité m'a beaucoup encouragée, elle m'a dit que tout le monde passe par là. Ce soutien m'a fait rester.")),
    (tr("Entretien 04 – Thomas (doctorat, sociologie)"), tr("Intervieweur : Comment décrirais-tu le stress propre au doctorat ?\n\nThomas : C'est un stress diffus, permanent. Il n'y a pas d'examen, mais il y a l'incertitude : est-ce que ma thèse est assez bonne, est-ce que j'aurai un poste après ? Je compare beaucoup mon avancement à celui des autres sur les réseaux sociaux, et c'est toxique.\n\nIntervieweur : Quelles stratégies as-tu développées ?\n\nThomas : J'ai mis des limites : je ne travaille plus le dimanche. J'ai commencé un groupe d'écriture avec d'autres doctorants, on écrit ensemble deux heures le mardi. Ça brise l'isolement et ça crée une routine. Je fais aussi du vélo pour aller au campus, c'est mon moment à moi.\n\nIntervieweur : Et la méditation, as-tu essayé ?\n\nThomas : Oui, un programme de huit semaines proposé par l'université. Ça m'a appris à remarquer quand je rumine. Je ne médite plus tous les jours, mais je garde des réflexes de respiration.\n\nIntervieweur : Que changerais-tu dans l'institution ?\n\nThomas : Plus de transparence sur les débouchés, et une meilleure reconnaissance du travail d'enseignement des doctorants. On se sent parfois comme une main-d'œuvre bon marché.")),
]


# Fiches de lecture d'entraînement : références réelles, résumés rédigés pour OgmaLab. L'année de Lincoln et Guba
# est volontairement absente (exercice de la leçon E1).
READINGS = [
    (tr("Fiche de lecture – Braun et Clarke (2006)"),
     tr("Fiche de lecture (entraînement)\n\nArticle fondateur qui décrit l'analyse thématique comme une méthode à part entière et en propose six phases : familiarisation, codes initiaux, recherche de thèmes, révision, définition et nommage, rédaction. Les autrices insistent sur la transparence des choix d'analyse.\n\nÀ retenir pour mon projet : situer ma démarche (inductive ou déductive, sémantique ou latente)."),
     "Braun2006", tr("Using thematic analysis in psychology"), tr("Braun, V.; Clarke, V."), "2006",
     tr("Qualitative Research in Psychology")),
    (tr("Fiche de lecture – Cohen (1988)"),
     tr("Fiche de lecture (entraînement)\n\nOuvrage de référence sur la puissance statistique. Il propose des repères pour interpréter les tailles d'effet (d de 0,2, 0,5 et 0,8 ; r de 0,1, 0,3 et 0,5) et des tables pour calculer la taille d'échantillon nécessaire.\n\nÀ retenir : ces repères sont des conventions, à interpréter selon le domaine."),
     "Cohen1988", tr("Statistical power analysis for the behavioral sciences (2e éd.)"), tr("Cohen, J."), "1988",
     tr("Lawrence Erlbaum Associates")),
    (tr("Fiche de lecture – Creswell et Plano Clark (2018)"),
     tr("Fiche de lecture (entraînement)\n\nManuel des méthodes mixtes. Il décrit trois devis de base : convergent, séquentiel explicatif et séquentiel exploratoire, et insiste sur l'intégration des volets qualitatif et quantitatif, par exemple avec des tableaux conjoints (joint displays)."),
     "Creswell2018", tr("Designing and conducting mixed methods research (3e éd.)"), tr("Creswell, J. W.; Plano Clark, V. L."),
     "2018", "SAGE"),
    (tr("Fiche de lecture – Lincoln et Guba"),
     tr("Fiche de lecture (entraînement)\n\nOuvrage qui propose des critères de qualité pour la recherche naturaliste : crédibilité, transférabilité, fiabilité et confirmabilité, avec des techniques comme la piste d'audit et la vérification auprès des participant·es."),
     "LincolnGuba", tr("Naturalistic inquiry"), tr("Lincoln, Y. S.; Guba, E. G."), "", "SAGE"),
]


def _lang_suffix():
    """Suffixe des fichiers d'entraînement générés (conditions et événements nommés dans la langue de l'interface)."""
    return "" if i18n.is_source() else "_" + i18n.lang()


# Noms anglais des types de vérification (les leçons anglaises peuvent les employer) → identifiant interne.
CHECK_ALIASES = {"none": "aucun", "document_open": "document_ouvert", "new_codes": "codes_nouveaux", "theme_colored": "theme_colore",
                 "new_memos": "memos_nouveaux", "tab": "onglet", "quant_tab": "onglet_quant", "dataset_loaded": "jeu_charge",
                 "variable_exists": "variable_existe", "label": "etiquette",
                 "interpretation_opened": "interpretation_ouverte", "help_opened": "aide_ouverte",
                 "distinct_values": "valeurs_distinctes", "media_open": "media_ouvert", "media_interval": "intervalle_media", "document_name": "document_nom",
                 "references_complete": "references_completes", "bib_style": "style_biblio", "filter_active": "filtre_actif",
                 "theme_exists": "theme_existe", "eeg_loaded": "eeg_charge", "eeg_step": "eeg_etape",
                 "eye_loaded": "oculo_charge", "eye_area": "oculo_zone", "physio_loaded": "physio_charge", "result": "resultat",
                 "dataset_active": "jeu_actif", "rct_trial": "rando_essai", "rct_participants": "rando_participants",
                 "rct_unblinded": "rando_levee"}


def check_kind(word):
    """Identifiant interne d'un type de vérification, qu'il soit écrit en français ou en anglais."""
    w = word.lower()
    return CHECK_ALIASES.get(w, w)


# Noms des variables de l'enquête d'entraînement dans les autres langues (les leçons de chaque langue les utilisent).
PRACTICE_VAR_NAMES = {"en": {"sexe": "sex", "groupe": "group", "sommeil": "sleep", "soutien": "support",
                             "stress_suivi": "stress_followup", "cycle": "level"}}


def create_practice_project(path):
    """Crée un projet d'entraînement : 4 entretiens (qualitatif) + l'enquête sur le stress (quantitatif)."""
    import numpy as np
    import pandas as pd

    import quant_data as qd
    from db_manager import DatabaseManager

    if os.path.exists(path):
        os.remove(path)
    db = DatabaseManager(path)
    try:
        db.set_metadata("tutorial_project", "1")
        for name, text in INTERVIEWS:
            db.add_document(name, text)
        audio_src = os.path.join(tutorials_dir(), "media", f"temoignage_lea{_lang_suffix()}.wav")
        if not os.path.exists(audio_src):
            audio_src = os.path.join(tutorials_dir(), "media", "temoignage_lea.wav")
        if os.path.exists(audio_src):
            audio_dst = os.path.join(os.path.dirname(os.path.abspath(path)), f"OgmaLab_temoignage_lea{_lang_suffix()}.wav")
            if not os.path.exists(audio_dst):
                shutil.copyfile(audio_src, audio_dst)
            db.add_media_document(tr("Témoignage audio – Léa (fictif).wav"), "audio", audio_dst)
        for name, text, key, title, authors, year, source in READINGS:
            doc_id = db.add_document(name, text)
            db.upsert_bibliography(doc_id, key, title, authors, year, source)
        rng = np.random.default_rng(2026)
        n = 150
        groupe = rng.integers(1, 4, n)
        sexe = rng.integers(1, 3, n)
        age = rng.normal(23, 4, n).round().clip(18, 45)
        stress_pre = rng.normal(62, 11, n).round(1)
        stress_post = (stress_pre - np.choose(groupe - 1, [1.0, 7.0, 5.0]) + rng.normal(0, 8, n)).round(1)
        sommeil = (7.5 - 0.03 * stress_post + rng.normal(0, 0.8, n)).round(1)
        soutien = rng.integers(1, 6, n)
        satisfaction = np.clip(np.round(3 + 0.4 * (soutien - 3) + rng.normal(0, 1, n)), 1, 5)
        df = pd.DataFrame({"id": np.arange(1, n + 1), "sexe": sexe, "groupe": groupe, "age": age,
                           "stress_pre": stress_pre, "stress_post": stress_post, "sommeil": sommeil,
                           "soutien": soutien, "satisfaction": satisfaction,
                           "cycle": rng.choice([tr("Licence"), tr("Master"), tr("Doctorat")], n, p=[.6, .3, .1])})
        df["cycle"] = df["cycle"].astype(object)
        # variables de la phase 2 (générateur séparé : les valeurs ci-dessus restent identiques)
        rng2 = np.random.default_rng(2027)
        z_stress = (stress_post - stress_post.mean()) / stress_post.std()
        df["stress_suivi"] = (stress_post - np.choose(groupe - 1, [0.0, 3.0, 1.0]) + rng2.normal(0, 6, n)).round(1)
        f_deb = 0.7 * z_stress + rng2.normal(0, 0.7, n)
        f_ctl = 0.4 * z_stress + 0.4 * f_deb + rng2.normal(0, 0.8, n)
        for i, (fac, w) in enumerate([(f_deb, .8), (f_deb, .75), (f_deb, .7), (f_deb, .65),
                                      (f_ctl, .8), (f_ctl, .7), (f_ctl, -.7), (f_ctl, .6)]):
            raw = w * fac + rng2.normal(0, 0.65, n)
            df[f"pss{i + 1}"] = np.clip(np.round(3 + raw), 1, 5)
        logit = -0.4 + 1.1 * z_stress - 0.45 * (soutien - 3) + 0.4 * (sexe == 2)
        df["consultation"] = (rng2.random(n) < 1 / (1 + np.exp(-logit))).astype(float)
        df.loc[[7, 61], "age"] = 999
        df.loc[[12, 45, 101], "cycle"] = tr("Master").lower()   # erreurs de saisie volontaires (leçon « Nettoyer »)
        names = PRACTICE_VAR_NAMES.get(i18n.lang(), {})
        df = df.rename(columns=names)
        ds = qd.Dataset(df, name=tr("Enquête stress étudiant (entraînement)"))
        meta = {"id": (tr("Identifiant"), {}, 0, "nominal"),
                "sexe": (tr("Sexe"), {"1": tr("Homme"), "2": tr("Femme")}, 0, "nominal"),
                "groupe": (tr("Programme suivi"), {"1": tr("Aucun (contrôle)"), "2": tr("Méditation"), "3": tr("Sport")}, 0, "nominal"),
                "age": (tr("Âge (années)"), {}, 0, "scale"),
                "stress_pre": (tr("Stress avant le programme (0-100)"), {}, 1, "scale"),
                "stress_post": (tr("Stress après le programme (0-100)"), {}, 1, "scale"),
                "sommeil": (tr("Heures de sommeil par nuit"), {}, 1, "scale"),
                "soutien": (tr("Soutien social perçu (1-5)"), {"1": tr("Très faible"), "5": tr("Très fort")}, 0, "ordinal"),
                "satisfaction": (tr("Satisfaction envers les études (1-5)"),
                                 {"1": tr("Très insatisfait·e"), "2": tr("Insatisfait·e"), "4": tr("Satisfait·e"),
                                  "5": tr("Très satisfait·e")}, 0, "ordinal")}
        likert = {"1": tr("Jamais"), "2": tr("Rarement"), "3": tr("Parfois"), "4": tr("Souvent"), "5": tr("Très souvent")}
        items = [tr("Je me suis senti·e débordé·e par tout ce que j'avais à faire"),
                 tr("J'ai eu l'impression que les difficultés s'accumulaient"),
                 tr("Je me suis senti·e nerveux·se et tendu·e"),
                 tr("J'ai eu du mal à me détendre"),
                 tr("J'ai senti que je ne contrôlais pas les choses importantes de ma vie"),
                 tr("Je me suis senti·e incapable de faire face à mes obligations"),
                 tr("J'ai eu le sentiment de maîtriser la situation"),
                 tr("Je me suis énervé·e de choses qui échappaient à mon contrôle")]
        for i, lab in enumerate(items):
            meta[f"pss{i + 1}"] = (trf("PSS{0} – {1}", i + 1, lab), likert, 0, "ordinal")
        meta["stress_suivi"] = (tr("Stress au suivi, 3 mois après (0-100)"), {}, 1, "scale")
        meta["consultation"] = (tr("A consulté un service d'aide psychologique"), {"0": tr("Non"), "1": tr("Oui")}, 0, "nominal")
        for k, (lab, vals, dec, ms) in meta.items():
            ds.var(names.get(k, k)).update({"label": lab, "values": vals, "decimals": dec, "measure": ms})
        ds.var(names.get("cycle", "cycle"))["label"] = tr("Cycle d'études")
        ds.var("age")["missing"] = {"discrete": [999.0], "range": None}
        db.add_quant_dataset(ds.name, *ds.to_json())
        import rct_practice
        rct_practice.add_to_project(db)
        try:
            import datetime

            import eeg_core
            eeg_path = os.path.join(os.path.dirname(os.path.abspath(path)), f"OgmaLab_eeg_oddball{_lang_suffix()}_raw.fif")
            if not os.path.exists(eeg_path):
                eeg_core.make_practice_recording(eeg_path)
            db.add_eeg_recording(tr("Oddball visuel (entraînement, fictif)"), eeg_path,
                                 datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
        except ImportError as e:
            print("Enregistrement EEG d'entraînement non créé :", e)
        import datetime
        import json

        import eye_core
        folder = os.path.dirname(os.path.abspath(path))
        eye_path = os.path.join(folder, f"OgmaLab_oculo_publicites{_lang_suffix()}.csv")
        if not os.path.exists(eye_path):
            eye_core.make_practice_recording(eye_path)
        stimuli = eye_core.make_practice_stimuli(folder)
        db.add_eye_recording(tr("Publicités (entraînement, fictif)"), eye_path, tr("CSV générique"),
                             json.dumps(eye_core.practice_settings(stimuli)),
                             datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
        from quant_stats import AnalysisError
        try:
            import physio_core
            phys_path = os.path.join(folder, f"OgmaLab_physio_images{_lang_suffix()}.csv")
            if not os.path.exists(phys_path):
                physio_core.make_practice_recording(phys_path)
            db.add_physio_recording(tr("Images stressantes (entraînement, fictif)"), phys_path, physio_core.F_CSV,
                                    json.dumps(physio_core.practice_settings()),
                                    datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
        except (ImportError, AnalysisError) as e:
            print("Enregistrement physiologique d'entraînement non créé :", e)
    finally:
        db.close()
    return path
