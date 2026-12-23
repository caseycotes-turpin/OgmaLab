"""OgmaLab – threads d'arrière-plan (IA, transcription, serveur Flask, mise à jour)."""
from i18n import tr, trf  # noqa: E402,F401
import hmac
import json
import logging
import os
import re
import time

import requests
from PySide6.QtCore import QThread, Signal

from db_manager import DatabaseManager, format_citation
from transcript import format_stamp
import web_capture
import mcp_tools

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3"
APP_VERSION = "1.3.0"
# Adresse de vérification des mises à jour. Vide = aucune vérification. Deux formats acceptés :
# l'API GitHub « releases/latest » (tag_name, html_url) ou un JSON {"version": "1.2.0", "url": "..."}.
UPDATE_URL = "https://api.github.com/repos/caseycotes-turpin/OgmaLab/releases/latest"
CROSSREF_URL = "https://api.crossref.org/works/{0}"
log = logging.getLogger("ogmalab")


def _ollama(prompt, as_json=False, num_ctx=8192, timeout=600):
    payload = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"num_ctx": num_ctx}}
    if as_json:
        payload["format"] = "json"
    r = requests.post(OLLAMA_URL, json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json().get("response", "")


def parse_codes_json(raw):
    """Extrait une liste [{'theme':..., 'quote':...}] d'une réponse JSON (tolérante)."""
    data = None
    try:
        data = json.loads(raw)
    except ValueError:
        m = re.search(r"[\[{].*[\]}]", raw, re.S)
        if m:
            try:
                data = json.loads(m.group(0))
            except ValueError:
                data = None
    if isinstance(data, dict):
        lst = next((v for v in data.values() if isinstance(v, list)), None)
        data = lst if lst is not None else ([data] if "theme" in data else [])
    out = []
    for item in data or []:
        if isinstance(item, dict):
            theme = str(item.get("theme") or item.get("theme_name") or "").strip()
            quote = str(item.get("quote") or item.get("citation") or "").strip()
            if theme and quote:
                out.append({"theme": theme, "quote": quote})
    return out


# ====================================================================== IA (Ollama)
class AIWorker(QThread):
    result = Signal(str)             # réponse du chat
    codes_ready = Signal(list)       # auto-codage : [{'theme','quote'}]
    progress = Signal(int, int)      # bloc courant, total
    error = Signal(str)

    def __init__(self, mode, text="", question="", parent=None):
        super().__init__(parent)
        self.mode, self.text, self.question = mode, text, question

    def run(self):
        try:
            if self.mode == "chat":
                prompt = (trf("Tu es un assistant d'analyse qualitative pour la recherche académique. Réponds en français, en t'appuyant uniquement sur le document.\n\n--- DOCUMENT ---\n{0}\n--- FIN ---\n\nQuestion : {1}", self.text[:12000], self.question))
                self.result.emit(_ollama(prompt))
            else:
                self._autocode()
        except Exception as exc:  # réseau, Ollama absent, etc.
            self.error.emit(trf("Ollama : {0}", exc))

    def _autocode(self):
        chunks = [self.text[i:i + 1500] for i in range(0, len(self.text), 1500)]
        all_codes = []
        for idx, chunk in enumerate(chunks):
            if self.isInterruptionRequested():
                break
            prompt = (
                trf("Tu es un codeur qualitatif. Analyse l'extrait et identifie les thèmes principaux. Pour chaque thème, donne une citation EXACTE, copiée mot pour mot de l'extrait (sans la modifier ni la reformuler). Réponds UNIQUEMENT avec un JSON strict de la forme : [{{\"theme\": \"Nom du thème\", \"citation\": \"citation exacte\"}}]\n\nEXTRAIT :\n{0}", chunk)
            )
            try:
                all_codes.extend(parse_codes_json(_ollama(prompt, as_json=True)))
            except requests.RequestException as exc:
                self.error.emit(trf("Ollama : {0}", exc))
                return
            self.progress.emit(idx + 1, len(chunks))
        self.codes_ready.emit(all_codes)


# ====================================================================== Tuteur pédagogique (Ollama)
TUTOR_LEVELS = {
    "Débutant": tr("un·e débutant·e en recherche : vocabulaire simple, définitions des termes techniques, exemples concrets, une idée à la fois"),
    "Intermédiaire": tr("un·e étudiant·e qui connaît les bases de la méthodologie : vocabulaire disciplinaire, justification des choix méthodologiques"),
    "Avancé": tr("un·e chercheur·se expérimenté·e : réponses précises et nuancées, hypothèses, limites, alternatives et références méthodologiques"),
}


def build_tutor_prompt(level, context, history, question):
    """Prompt du tuteur : pédagogie adaptée au niveau, aucun chiffre inventé, français uniquement."""
    hist = "\n".join(f"{'Apprenant' if who == 'user' else 'Tuteur'} : {txt}" for who, txt in history[-8:])
    return (
        trf("Tu es le tuteur pédagogique intégré au logiciel OgmaLab (analyse qualitative, multimédia et quantitative). Tu aides la personne à apprendre à utiliser le logiciel ET à mener une analyse de données de recherche rigoureuse.\nAdapte tes explications à {0}.\nRègles impératives :\n1. Réponds toujours en français, en 250 mots au maximum sauf si on te demande plus de détails.\n2. N'invente JAMAIS de chiffres : tout nombre cité (moyenne, p, F, t, r, N…) doit figurer tel quel dans le CONTEXTE ci-dessous. S'il manque une information, dis-le et indique où la trouver dans OgmaLab.\n3. Enseigne plutôt que de faire à la place : explique le raisonnement, pose au besoin une question de réflexion, et indique l'étape suivante dans OgmaLab (menus, onglets, boutons).\n4. Signale les hypothèses à vérifier et les limites d'interprétation (corrélation ≠ causalité, significativité ≠ importance, taille d'effet, saturation, réflexivité…).\n5. Si la question sort du champ de la recherche ou du logiciel, recentre poliment.\n\n--- CONTEXTE (ce que la personne voit dans OgmaLab) ---\n{1}\n--- FIN DU CONTEXTE ---\n\n", TUTOR_LEVELS.get(level, TUTOR_LEVELS['Intermédiaire']), context[:9000])
        + (trf("--- ÉCHANGES PRÉCÉDENTS ---\n{0}\n--- FIN ---\n\n", hist) if hist else "")
        + trf("Question de l'apprenant : {0}\n\nRéponse du tuteur :", question)
    )


class TutorWorker(QThread):
    answer = Signal(str)
    error = Signal(str)

    def __init__(self, prompt, parent=None):
        super().__init__(parent)
        self.prompt = prompt

    def run(self):
        try:
            text = _ollama(self.prompt, num_ctx=8192, timeout=300).strip()
            self.answer.emit(text or tr("(Le modèle n'a renvoyé aucune réponse.)"))
        except requests.ConnectionError:
            self.error.emit(trf("Ollama ne répond pas. Lancez Ollama (http://localhost:11434) avec le modèle « {0} », ou consultez la leçon écrite en attendant.", OLLAMA_MODEL))
        except Exception as exc:
            self.error.emit(trf("Tuteur indisponible : {0}", exc))


# ====================================================================== EEG (calculs longs)
class EEGWorker(QThread):
    """Exécute une fonction de calcul EEG (lecture + prétraitement + analyse) hors du fil de l'interface."""
    done = Signal(object)
    error = Signal(str)

    def __init__(self, func, parent=None):
        super().__init__(parent)
        self.func = func

    def run(self):
        try:
            self.done.emit(self.func())
        except Exception as exc:     # message affiché à l'utilisateur, la pile reste dans la console
            import traceback
            traceback.print_exc()
            self.error.emit(str(exc) or exc.__class__.__name__)


AnalysisWorker = EEGWorker      # même mécanisme pour l'oculométrie


# ====================================================================== Transcription + diarisation
class TranscribeWorker(QThread):
    status = Signal(str)
    done = Signal(int, str, bool, list)    # doc_id, texte, diarisation_utilisée, segments [(début_ms, fin_ms, texte)]
    error = Signal(str)

    def __init__(self, media_path, doc_id, parent=None):
        super().__init__(parent)
        self.media_path, self.doc_id = media_path, doc_id

    def run(self):
        try:
            import whisper
        except ImportError:
            self.error.emit(tr("La transcription n'est pas incluse dans cette version de OgmaLab (Whisper non installé). Installez OgmaLab depuis le code source avec « pip install openai-whisper » pour l'utiliser."))
            return
        try:
            self.status.emit(tr("Chargement du modèle Whisper (small)…"))
            model = whisper.load_model("small")
            self.status.emit(tr("Transcription en cours…"))
            result = model.transcribe(self.media_path, verbose=False)
            lines, segments = [], []
            for seg in result.get("segments", []):
                start_ms, end_ms = int(round(seg["start"] * 1000)), int(round(seg["end"] * 1000))
                lines.append(f"{format_stamp(start_ms)} {seg['text'].strip()}")
                segments.append((start_ms, max(end_ms, start_ms + 1), seg["text"].strip()))
            raw_transcript = "\n".join(lines)
            if not raw_transcript.strip():
                self.error.emit(tr("Aucun contenu parlé détecté."))
                return
        except Exception as exc:
            self.error.emit(trf("Whisper : {0}", exc))
            return

        used_ai = False
        final_text = raw_transcript
        try:
            self.status.emit(tr("Identification des locuteurs (Ollama)…"))
            prompt = (
                trf("Voici une transcription horodatée. Ta SEULE tâche est d'ajouter, au début de chaque ligne après l'horodatage, l'étiquette du locuteur (Locuteur 1, Locuteur 2, …).\nRÈGLES STRICTES : n'effectue AUCUN résumé, ne raccourcis RIEN, ne reformule RIEN, ne supprime aucune ligne, conserve tous les horodatages [MM:SS] et chaque mot exactement. Retourne la transcription COMPLÈTE, sans commentaire ni introduction.\n\n{0}", raw_transcript)
            )
            processed_text = _ollama(prompt, num_ctx=16384).strip()
            # Sécurité anti-résumé : une réponse trop courte est rejetée -> zéro perte de données.
            if len(processed_text) < len(raw_transcript) * 0.8:
                final_text = raw_transcript
            else:
                final_text, used_ai = processed_text, True
        except Exception:
            final_text = raw_transcript
        self.done.emit(self.doc_id, final_text, used_ai, segments)


# ====================================================================== Serveur Flask local
class APIServerWorker(QThread):
    """Serveur local (127.0.0.1) : bibliographie pour les outils de rédaction et connecteur de navigateur.

    Le connecteur s'appaire une fois avec un code à 6 chiffres affiché dans OgmaLab ; il reçoit alors un jeton
    à joindre à chaque capture (en-tête X-OgmaLab-Token). Sans jeton valide, aucun site ne peut écrire dans le projet.
    """
    error = Signal(str)
    captured = Signal(dict)       # article reçu (champs normalisés + pdf_path éventuel)
    paired = Signal(str)          # nouveau jeton à mémoriser
    mcpAccess = Signal(str, str, bool)   # outil, paramètres résumés, erreur ?
    mcpSuggestion = Signal(dict)         # suggestion de codage à valider par l'utilisateur

    PAIR_SECONDS = 600
    PAIR_MAX_TRIES = 5

    def __init__(self, db_path, host="127.0.0.1", port=8000, tokens=(), pdf_folder=None, parent=None):
        super().__init__(parent)
        self.db_path, self.host, self.port = db_path, host, port
        self.tokens = list(tokens)
        self.pdf_folder = pdf_folder or os.path.splitext(db_path)[0] + "_articles"
        self._pair_code, self._pair_until, self._pair_tries = None, 0.0, 0
        self.mcp = None               # {"token", "perms", "excluded"} quand l'accès MCP est activé pour ce projet
        self._server = None

    def start_pairing(self):
        """Nouveau code d'appairage, valable 10 minutes et 5 essais."""
        self._pair_code = web_capture.new_pair_code()
        self._pair_until = time.monotonic() + self.PAIR_SECONDS
        self._pair_tries = 0
        return self._pair_code

    def stop_pairing(self):
        self._pair_code = None

    def pairing_active(self):
        return self._pair_code is not None and time.monotonic() <= self._pair_until

    def _authorized(self, request):
        given = request.headers.get("X-OgmaLab-Token", "")
        return bool(given) and any(hmac.compare_digest(given, t) for t in self.tokens)

    def run(self):
        try:
            from flask import Flask, jsonify, request
            from flask_cors import CORS
            from werkzeug.serving import make_server
        except ImportError as exc:
            self.error.emit(trf("Flask indisponible : {0}", exc))
            return

        app = Flask(__name__)
        app.config["MAX_CONTENT_LENGTH"] = 120 * 1024 * 1024     # PDF en base64 compris
        CORS(app)

        def load_entries(keys=None):
            db = DatabaseManager(self.db_path)   # connexion propre à ce thread
            try:
                rows = [dict(r) for r in db.get_bibliography()]
            finally:
                db.close()
            if keys:
                rows = [r for r in rows if r["citation_key"] in keys]
            return rows

        @app.get("/api/connector/ping")
        def connector_ping():
            return jsonify({"app": "OgmaLab", "version": APP_VERSION})

        @app.post("/api/connector/pair")
        def connector_pair():
            code = str((request.get_json(silent=True) or {}).get("code", "")).strip()
            if not self._pair_code or time.monotonic() > self._pair_until:
                return jsonify({"error": "no_pairing", "message": tr("Aucun appairage en cours : dans OgmaLab, "
                                                                     "ouvrez Bibliographie › Connecter le navigateur.")}), 403
            self._pair_tries += 1
            if not hmac.compare_digest(code, self._pair_code):
                if self._pair_tries >= self.PAIR_MAX_TRIES:
                    self._pair_code = None
                return jsonify({"error": "bad_code", "message": tr("Code incorrect.")}), 403
            self._pair_code = None
            token = web_capture.new_token()
            self.tokens.append(token)
            self.paired.emit(token)
            return jsonify({"token": token, "project": os.path.basename(self.db_path)})

        @app.get("/api/connector/status")
        def connector_status():
            if not self._authorized(request):
                return jsonify({"error": "unauthorized"}), 401
            return jsonify({"app": "OgmaLab", "version": APP_VERSION, "project": os.path.basename(self.db_path)})

        @app.post("/api/connector/capture")
        def connector_capture():
            if not self._authorized(request):
                return jsonify({"error": "unauthorized", "message": tr("Connecteur non appairé.")}), 401
            payload = request.get_json(silent=True) or {}
            item = web_capture.normalize_capture(payload)
            if not (item["title"] or item["doi"]):
                return jsonify({"error": "empty", "message": tr("Ni titre ni DOI : rien à enregistrer.")}), 400
            db = DatabaseManager(self.db_path)
            try:
                dup = db.find_bibliography(item["doi"], item["url"], item["title"])
            finally:
                db.close()
            if dup is not None and not payload.get("force"):
                return jsonify({"status": "duplicate", "title": dup["title"],
                                "message": tr("Cette référence est déjà dans le projet.")}), 409
            item["pdf_path"], item["pdf_error"] = None, None
            if item["import_pdf"]:
                try:
                    if payload.get("pdf_base64"):
                        data = web_capture.decode_pdf(payload["pdf_base64"])
                    elif item["pdf_url"]:
                        data = web_capture.download_pdf(item["pdf_url"], f"OgmaLab/{APP_VERSION}")
                    else:
                        data = None
                    if data:
                        path = web_capture.unique_path(self.pdf_folder, web_capture.safe_filename(item["title"]))
                        with open(path, "wb") as fh:
                            fh.write(data)
                        item["pdf_path"] = path
                except (ValueError, OSError) as exc:
                    item["pdf_error"] = str(exc)
            self.captured.emit(item)
            return jsonify({"status": "ok", "title": item["title"], "pdf": bool(item["pdf_path"]),
                            "pdf_error": item["pdf_error"], "project": os.path.basename(self.db_path)})

        def mcp_guard():
            cfg = self.mcp
            given = request.headers.get("X-OgmaLab-Token", "")
            if cfg is None:
                return None, (jsonify({"error": "disabled", "message": tr(
                    "L'accès des assistants IA est désactivé pour ce projet. Dans OgmaLab : Fichier › Assistant IA "
                    "externe (MCP).")}), 403)
            if not given or not hmac.compare_digest(given, cfg["token"]):
                return None, (jsonify({"error": "unauthorized", "message": tr(
                    "Jeton MCP invalide : recopiez la configuration affichée par OgmaLab.")}), 401)
            return cfg, None

        @app.get("/api/mcp/tools")
        def mcp_tools_list():
            cfg, err = mcp_guard()
            if err:
                return err
            return jsonify({"project": os.path.basename(self.db_path), "tools": mcp_tools.mcp_tool_list(cfg["perms"]),
                            "instructions": mcp_tools.server_instructions()})

        @app.post("/api/mcp/call")
        def mcp_tools_call():
            cfg, err = mcp_guard()
            if err:
                return err
            data = request.get_json(silent=True) or {}
            name, args = str(data.get("name", "")), data.get("arguments") or {}
            db = DatabaseManager(self.db_path)
            try:
                runner = mcp_tools.ToolRunner(db, cfg["perms"], cfg["excluded"])
                text, is_error = runner.run(name, args), False
            except mcp_tools.ToolError as exc:
                text, is_error = str(exc), True
            except Exception as exc:          # erreur inattendue : renvoyée à l'assistant et notée au journal
                logging.getLogger("ogmalab").exception("Outil MCP %s", name)
                text, is_error = trf("Erreur interne d'OgmaLab : {0}", exc), True
            finally:
                db.close()
            self.mcpAccess.emit(name, json.dumps(args, ensure_ascii=False)[:300], is_error)
            if not is_error and runner.suggestion:
                self.mcpSuggestion.emit(runner.suggestion)
            return jsonify({"content": text, "isError": is_error})

        @app.get("/api/bibliography")
        def bibliography():
            return jsonify(load_entries())

        @app.post("/api/generate_bib")
        def generate_bib():
            data = request.get_json(silent=True) or {}
            style = data.get("style", "APA 7e")
            entries = load_entries(data.get("keys"))
            items = [format_citation(e, style, i + 1) for i, e in enumerate(entries)]
            return jsonify({"style": style, "count": len(items), "references": items,
                            "html": "".join(f"<p>{i}</p>" for i in items)})

        try:
            self._server = make_server(self.host, self.port, app, threaded=True)
        except OSError as exc:
            self.error.emit(trf("Serveur API non démarré ({0}:{1}) : {2}", self.host, self.port, exc))
            return
        self._server.serve_forever()

    def stop(self):
        if self._server is not None:
            self._server.shutdown()


# ====================================================================== Mise à jour
class UpdateCheckerWorker(QThread):
    updateAvailable = Signal(str, str)   # version, url

    @staticmethod
    def _tuple(v):
        return tuple(int(x) for x in re.findall(r"\d+", v))

    def run(self):
        if not UPDATE_URL:
            return
        try:
            r = requests.get(UPDATE_URL, timeout=5, headers={"Accept": "application/vnd.github+json"})
            r.raise_for_status()
            data = r.json()
        except (requests.RequestException, ValueError) as exc:
            # Hors ligne ou adresse indisponible : l'utilisateur n'a rien à faire, on le note seulement.
            log.warning("Vérification des mises à jour impossible : %s", exc)
            return
        version = str(data.get("version") or data.get("tag_name") or "")
        url = str(data.get("url") if "version" in data else data.get("html_url") or "")
        if version and self._tuple(version) > self._tuple(APP_VERSION):
            self.updateAvailable.emit(version, url)


# ====================================================================== Métadonnées Crossref
class CrossrefWorker(QThread):
    """Interroge Crossref pour un DOI hors du fil de l'interface ; émet (doc_id, champs) ou (doc_id, message)."""
    found = Signal(int, dict)
    failed = Signal(int, str)

    def __init__(self, doc_id, doi, parent=None):
        super().__init__(parent)
        self.doc_id, self.doi = doc_id, doi

    def run(self):
        try:
            r = requests.get(CROSSREF_URL.format(self.doi), timeout=10, headers={"User-Agent": f"OgmaLab/{APP_VERSION}"})
            r.raise_for_status()
            msg = r.json().get("message", {})
        except (requests.RequestException, ValueError) as exc:
            self.failed.emit(self.doc_id, trf("Crossref ({0}) : {1}", self.doi, exc))
            return
        names = []
        for a in msg.get("author", []):
            given = a.get("given", "")
            initials = " ".join(f"{g[0]}." for g in re.split(r"[\s-]+", given) if g)
            names.append(f"{a.get('family', '')}, {initials}".strip(", "))
        parts = (msg.get("issued", {}).get("date-parts") or [[None]])[0]
        fields = {"title": (msg.get("title") or [""])[0],
                  "journal": (msg.get("container-title") or [""])[0],
                  "year": str(parts[0]) if parts and parts[0] else "",
                  "authors": "; ".join(n for n in names if n)}
        if fields["title"] or fields["authors"]:
            self.found.emit(self.doc_id, fields)
        else:
            self.failed.emit(self.doc_id, trf("Crossref ({0}) : aucune métadonnée.", self.doi))


# ====================================================================== Vidéo : suivi et synchronisation
class TrackWorker(QThread):
    """Suivi automatique d'un objet (OpenCV) en arrière-plan ; annulable."""
    progress = Signal(int, int)
    done = Signal(dict)
    error = Signal(str)

    def __init__(self, path, start_ms, box, end_ms, method, parent=None):
        super().__init__(parent)
        self.path, self.start_ms, self.box, self.end_ms, self.method = path, start_ms, box, end_ms, method
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        import video_track
        try:
            result = video_track.track_object(self.path, self.start_ms, self.box, self.end_ms, self.method,
                                              progress=self.progress.emit, cancelled=lambda: self._cancel)
        except Exception as exc:          # OpenCV absent, fichier illisible, codec : message à l'utilisateur
            self.error.emit(str(exc))
            return
        result["cancelled"] = self._cancel
        self.done.emit(result)


class CancellableWorker(QThread):
    """Exécute func(progress, cancelled) hors du fil de l'interface. Un calcul arrêté émet `cancelled`, pas `done`."""
    progress = Signal(int, int)
    done = Signal(object)
    error = Signal(str)
    cancelled = Signal()

    def __init__(self, func, parent=None):
        super().__init__(parent)
        self.func, self._stop = func, False

    def cancel(self):
        self._stop = True

    def _stopped(self):
        return self._stop or self.isInterruptionRequested()

    def run(self):
        try:
            result = self.func(self.progress.emit, self._stopped)
        except Exception as exc:          # message à l'utilisateur ; un arrêt demandé n'est pas une erreur
            if self._stopped():
                self.cancelled.emit()
            else:
                self.error.emit(str(exc) or exc.__class__.__name__)
            return
        if self._stopped():
            self.cancelled.emit()
        else:
            self.done.emit(result)


class SyncWorker(QThread):
    """Alignement de plusieurs vidéos par corrélation de leur son (ffmpeg + FFT)."""
    progress = Signal(int, int)
    done = Signal(list)
    error = Signal(str)

    def __init__(self, paths, parent=None):
        super().__init__(parent)
        self.paths = list(paths)

    def run(self):
        import video_sync
        try:
            self.done.emit(video_sync.align(self.paths, progress=self.progress.emit))
        except Exception as exc:          # ffmpeg absent, fichier sans son, etc.
            self.error.emit(str(exc))
