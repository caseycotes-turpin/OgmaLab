"""OgmaLab – couche d'accès SQLite (fichiers de projet .qntq).

Toute requête SQL de l'application passe par DatabaseManager : l'UI n'écrit jamais de SQL brut.
Contient aussi le formatage bibliographique (APA 7e / IEEE), partagé par l'UI et l'API Flask.
"""
from i18n import tr, trf  # noqa: E402,F401
import hashlib
import html
import json
import logging
import os
import re
import sqlite3

SCHEMA_VERSION = 3

# Tables du mode qualitatif (schéma v1) : positions de codage, clés étrangères, thèmes, métadonnées à clé unique.
SCHEMA_QUALI = """
CREATE TABLE IF NOT EXISTS metadata (
    key   TEXT PRIMARY KEY NOT NULL,
    value TEXT
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS documents (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    kind           TEXT NOT NULL CHECK (kind IN ('text', 'video', 'audio')),
    content        TEXT,
    media_path     TEXT,
    content_sha256 TEXT,
    source_id      INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    imported_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK ((kind = 'text' AND content IS NOT NULL AND media_path IS NULL) OR
           (kind <> 'text' AND media_path IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source_id);
CREATE TABLE IF NOT EXISTS transcript_segments (
    id       INTEGER PRIMARY KEY,
    doc_id   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    start_ms INTEGER NOT NULL CHECK (start_ms >= 0),
    end_ms   INTEGER,
    text     TEXT
);
CREATE INDEX IF NOT EXISTS idx_transcript_segments_doc ON transcript_segments(doc_id, start_ms);
CREATE TABLE IF NOT EXISTS themes (
    id   INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE CHECK (length(trim(path)) > 0)
);
CREATE TABLE IF NOT EXISTS codes (
    id         INTEGER PRIMARY KEY,
    doc_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    theme_id   INTEGER NOT NULL REFERENCES themes(id)    ON DELETE CASCADE,
    start_pos  INTEGER,
    end_pos    INTEGER,
    segment    TEXT NOT NULL,
    origin     TEXT NOT NULL DEFAULT 'manual' CHECK (origin IN ('manual', 'lexical', 'ai', 'migrated')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK ((start_pos IS NULL AND end_pos IS NULL) OR (start_pos >= 0 AND end_pos > start_pos))
);
CREATE INDEX IF NOT EXISTS idx_codes_doc   ON codes(doc_id, start_pos);
CREATE INDEX IF NOT EXISTS idx_codes_theme ON codes(theme_id);
CREATE TABLE IF NOT EXISTS video_codes (
    id           INTEGER PRIMARY KEY,
    doc_id       INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    theme_id     INTEGER NOT NULL REFERENCES themes(id)    ON DELETE CASCADE,
    note         TEXT,
    timestamp    INTEGER NOT NULL CHECK (timestamp >= 0),
    end_ms       INTEGER CHECK (end_ms IS NULL OR end_ms > timestamp),
    drawing_data TEXT CHECK (drawing_data IS NULL OR json_valid(drawing_data)),
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_video_codes_doc   ON video_codes(doc_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_video_codes_theme ON video_codes(theme_id);
CREATE TABLE IF NOT EXISTS video_tracks (
    id         INTEGER PRIMARY KEY,
    doc_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    label      TEXT NOT NULL,
    method     TEXT,
    color      TEXT,
    start_ms   INTEGER NOT NULL CHECK (start_ms >= 0),
    end_ms     INTEGER NOT NULL CHECK (end_ms > start_ms),
    data_json  TEXT NOT NULL CHECK (json_valid(data_json)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_video_tracks_doc ON video_tracks(doc_id);
CREATE TABLE IF NOT EXISTS media_groups (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS media_group_members (
    group_id   INTEGER NOT NULL REFERENCES media_groups(id) ON DELETE CASCADE,
    doc_id     INTEGER NOT NULL REFERENCES documents(id)    ON DELETE CASCADE,
    position   INTEGER NOT NULL,
    offset_ms  INTEGER NOT NULL DEFAULT 0,
    confidence REAL,
    PRIMARY KEY (group_id, doc_id)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS memos (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL DEFAULT '',
    content    TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS bibliography (
    id           INTEGER PRIMARY KEY,
    doc_id       INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    citation_key TEXT NOT NULL UNIQUE,
    title        TEXT,
    authors      TEXT,
    year         TEXT,
    journal      TEXT,
    doi          TEXT,
    url          TEXT
);
CREATE INDEX IF NOT EXISTS idx_bibliography_doc ON bibliography(doc_id);
"""

# Tables des autres modes (inchangées par le schéma v1).
SCHEMA_OTHER = """
CREATE TABLE IF NOT EXISTS quant_datasets (
    id INTEGER PRIMARY KEY, name TEXT, data_json TEXT, variables_json TEXT, settings_json TEXT
);
CREATE TABLE IF NOT EXISTS quant_outputs (
    id INTEGER PRIMARY KEY, created TEXT, title TEXT, content_json TEXT
);
CREATE TABLE IF NOT EXISTS eeg_recordings (
    id INTEGER PRIMARY KEY, name TEXT, path TEXT, steps_json TEXT DEFAULT '[]', created TEXT
);
CREATE TABLE IF NOT EXISTS eye_recordings (
    id INTEGER PRIMARY KEY, name TEXT, path TEXT, format TEXT, settings_json TEXT DEFAULT '{}', created TEXT
);
CREATE TABLE IF NOT EXISTS physio_recordings (
    id INTEGER PRIMARY KEY, name TEXT, path TEXT, format TEXT, settings_json TEXT DEFAULT '{}', created TEXT
);
CREATE TABLE IF NOT EXISTS rct_trials (
    id INTEGER PRIMARY KEY, name TEXT, settings_json TEXT, created TEXT
);
CREATE TABLE IF NOT EXISTS rct_slots (
    id INTEGER PRIMARY KEY, trial_id INTEGER, stratum TEXT, seq INTEGER, block INTEGER, arm TEXT,
    participant TEXT, strata_json TEXT, randomized_at TEXT, randomized_by TEXT, unblinded INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS rct_log (
    id INTEGER PRIMARY KEY, trial_id INTEGER, ts TEXT, user TEXT, action TEXT, participant TEXT, details TEXT
);
CREATE TABLE IF NOT EXISTS theme_colors (
    path TEXT PRIMARY KEY, color TEXT NOT NULL
);
"""

BIB_FIELDS = ("citation_key", "title", "authors", "year", "journal", "doi", "url")
UNTHEMED = "(Sans thème)"
LEGACY_MEDIA = {"VIDEO_FILE:": "video", "AUDIO_FILE:": "audio"}

_DOC_COLS = "id, name, kind, content, media_path, source_id"
_CODE_COLS = "c.id, c.doc_id, t.path AS name, c.segment, c.start_pos, c.end_pos, c.origin"
_VCODE_COLS = "v.id, v.doc_id, t.path AS name, v.note, v.timestamp, v.end_ms, v.drawing_data"


def _like_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def normalise_text(text: str) -> str:
    """Fins de ligne telles que QTextDocument les voit après setPlainText : un seul \\n par saut."""
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").replace(" ", "\n").replace(" ", "\n")


def utf16_len(text: str) -> int:
    """Longueur en unités UTF-16 (celles de QTextCursor ; différent de len() pour les émojis)."""
    return len(text.encode("utf-16-le")) // 2


def utf16_span(text: str, start: int, end: int):
    """Convertit des indices Python (points de code) en positions QTextCursor (unités UTF-16)."""
    a = utf16_len(text[:start])
    return a, a + utf16_len(text[start:end])


def tolerant_pattern(segment: str):
    """Recherche tolérante aux sauts de ligne et espaces multiples des PDF (piège n° 2)."""
    pieces = [re.escape(p) for p in re.split(r"\s+", normalise_text(segment)) if p]
    return re.compile(r"\s+".join(pieces)) if pieces else None


def anchor_segment(content: str, segment: str):
    """(début, fin, nombre d'occurrences) en unités UTF-16 ; début et fin None si l'extrait est introuvable.
    Si l'extrait apparaît plusieurs fois, la première occurrence est retenue."""
    pattern = tolerant_pattern(segment)
    if pattern is None:
        return None, None, 0
    matches = list(pattern.finditer(content or ""))
    if not matches:
        return None, None, 0
    start, end = utf16_span(content, matches[0].start(), matches[0].end())
    return start, end, len(matches)


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest() if text is not None else None


class DatabaseManager:
    def __init__(self, path: str):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.migration_report = None
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version < SCHEMA_VERSION and self._is_legacy_project():
            self.migration_report = self._migrate_v0_to_v1()
        elif 1 <= version < SCHEMA_VERSION:
            self._upgrade_v1_to_v2()          # chaque étape vérifie les colonnes : sans effet si déjà faite
            self._upgrade_v2_to_v3()
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA_QUALI + SCHEMA_OTHER)
        self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self.conn.commit()

    def close(self):
        try:
            self.conn.close()
        except sqlite3.Error as exc:     # fermeture à la sortie : rien à sauver de plus, on le journalise
            logging.getLogger("ogmalab").warning("Fermeture de la base impossible : %s", exc)

    # ------------------------------------------------------------------ migration v0 → v1
    def _table_exists(self, table):
        return self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                                 (table,)).fetchone() is not None

    def _columns(self, table):
        return {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}

    def _upgrade_v1_to_v2(self):
        """v2 : annotations vidéo sur un intervalle (end_ms) et verbatims rattachés à leur média (source_id)."""
        if self._table_exists("video_codes") and "end_ms" not in self._columns("video_codes"):
            self.conn.execute("ALTER TABLE video_codes ADD COLUMN end_ms INTEGER "
                              "CHECK (end_ms IS NULL OR end_ms > timestamp)")
        if self._table_exists("documents") and "source_id" not in self._columns("documents"):
            self.conn.execute("ALTER TABLE documents ADD COLUMN source_id INTEGER "
                              "REFERENCES documents(id) ON DELETE SET NULL")
        self.conn.commit()

    def _upgrade_v2_to_v3(self):
        """v3 : adresse web des références (connecteur de navigateur)."""
        if self._table_exists("bibliography") and "url" not in self._columns("bibliography"):
            self.conn.execute("ALTER TABLE bibliography ADD COLUMN url TEXT")
        self.conn.commit()

    def _is_legacy_project(self):
        """Projet créé avant le schéma v1 : la table codes porte encore le nom du thème en texte."""
        return self._table_exists("codes") and "name" in self._columns("codes")

    def _migrate_v0_to_v1(self):
        """Convertit un projet v0 en v1 dans une seule transaction, après une copie de sauvegarde « .bak-v0 ».

        Les extraits sont retrouvés par la recherche tolérante et enregistrés par position (première occurrence
        en cas de doublon ; extrait introuvable conservé sans position). Les lignes qui pointent vers un document
        supprimé sont abandonnées. Les identifiants sont conservés (liens media:doc_id:timestamp:note_id)."""
        report = {"backup": "", "metadata_duplicates_dropped": 0, "documents": {"text": 0, "video": 0, "audio": 0},
                  "themes": 0, "codes_anchored": 0, "codes_ambiguous": 0, "codes_orphaned": 0,
                  "codes_dropped_missing_document": 0, "video_codes_dropped_missing_document": 0,
                  "video_codes_bad_drawing_json": 0, "bibliography_entries": 0,
                  "bibliography_dropped_missing_document": 0}
        backup_path = self.path + ".bak-v0"
        n = 2
        while os.path.exists(backup_path):
            backup_path, n = f"{self.path}.bak-v0-{n}", n + 1
        with sqlite3.connect(backup_path) as backup:
            self.conn.backup(backup)
        report["backup"] = backup_path

        conn = self.conn
        conn.commit()
        conn.execute("PRAGMA foreign_keys = OFF")          # doit être réglé hors transaction
        conn.isolation_level = None
        try:
            conn.execute("BEGIN IMMEDIATE")
            old_tables = ["metadata", "documents", "codes", "video_codes", "memos", "bibliography"]
            legacy_defs = {
                "metadata": "key TEXT, value TEXT",
                "documents": "id INTEGER PRIMARY KEY, name TEXT, content TEXT",
                "codes": "id INTEGER PRIMARY KEY, doc_id INTEGER, name TEXT, segment TEXT",
                "video_codes": "id INTEGER PRIMARY KEY, doc_id INTEGER, name TEXT, note TEXT, timestamp INTEGER, "
                               "drawing_data TEXT",
                "memos": "id INTEGER PRIMARY KEY, title TEXT, content TEXT",
                "bibliography": "doc_id INTEGER PRIMARY KEY, citation_key TEXT, title TEXT, authors TEXT, "
                                "year TEXT, journal TEXT",
            }
            for table in old_tables:
                if self._table_exists(table):
                    conn.execute(f"ALTER TABLE {table} RENAME TO old_{table}")
                else:
                    conn.execute(f"CREATE TABLE old_{table} ({legacy_defs[table]})")
            # Les anciens index portent les mêmes noms que les nouveaux : on les retire avant de recréer.
            for idx in ("idx_codes_doc", "idx_codes_theme", "idx_video_codes_doc", "idx_video_codes_theme",
                        "idx_bibliography_doc"):
                conn.execute(f"DROP INDEX IF EXISTS {idx}")
            for stmt in [x for x in SCHEMA_QUALI.split(";") if x.strip()]:
                conn.execute(stmt)

            rows = conn.execute("SELECT key, value FROM old_metadata WHERE key IS NOT NULL ORDER BY rowid").fetchall()
            latest = {}
            for r in rows:
                latest[r["key"]] = r["value"]
            report["metadata_duplicates_dropped"] = len(rows) - len(latest)
            conn.executemany("INSERT INTO metadata (key, value) VALUES (?, ?)", latest.items())

            texts = {}
            for r in conn.execute("SELECT id, name, content FROM old_documents").fetchall():
                content = r["content"] or ""
                kind, media, text = "text", None, None
                for prefix, k in LEGACY_MEDIA.items():
                    if content.startswith(prefix):
                        kind, media = k, content[len(prefix):]
                if kind == "text":
                    text = normalise_text(content)
                    texts[r["id"]] = text
                conn.execute("INSERT INTO documents (id, name, kind, content, media_path, content_sha256) "
                             "VALUES (?, ?, ?, ?, ?, ?)",
                             (r["id"], r["name"] or trf("Document {0}", r["id"]), kind, text, media, _sha(text)))
                report["documents"][kind] += 1
            known = {r[0] for r in conn.execute("SELECT id FROM documents")}

            def theme_id(name):
                path = (name or "").strip().strip("/") or UNTHEMED
                conn.execute("INSERT OR IGNORE INTO themes (path) VALUES (?)", (path,))
                return conn.execute("SELECT id FROM themes WHERE path=?", (path,)).fetchone()[0]

            for r in conn.execute("SELECT id, doc_id, name, segment FROM old_codes ORDER BY id").fetchall():
                if r["doc_id"] not in known:
                    report["codes_dropped_missing_document"] += 1
                    continue
                segment = normalise_text(r["segment"] or "").strip()
                start, end, hits = anchor_segment(texts.get(r["doc_id"], ""), segment)
                if hits == 0:
                    report["codes_orphaned"] += 1
                else:
                    report["codes_anchored"] += 1
                    if hits > 1:
                        report["codes_ambiguous"] += 1
                conn.execute("INSERT INTO codes (id, doc_id, theme_id, start_pos, end_pos, segment, origin) "
                             "VALUES (?, ?, ?, ?, ?, ?, 'migrated')",
                             (r["id"], r["doc_id"], theme_id(r["name"]), start, end, segment))

            for r in conn.execute("SELECT id, doc_id, name, note, timestamp, drawing_data FROM old_video_codes "
                                  "ORDER BY id").fetchall():
                if r["doc_id"] not in known:
                    report["video_codes_dropped_missing_document"] += 1
                    continue
                drawing = r["drawing_data"] or None
                if drawing:
                    try:
                        json.loads(drawing)
                    except (TypeError, ValueError):
                        drawing = None
                        report["video_codes_bad_drawing_json"] += 1
                conn.execute("INSERT INTO video_codes (id, doc_id, theme_id, note, timestamp, drawing_data) "
                             "VALUES (?, ?, ?, ?, ?, ?)",
                             (r["id"], r["doc_id"], theme_id(r["name"]), r["note"], max(int(r["timestamp"] or 0), 0),
                              drawing))
            report["themes"] = conn.execute("SELECT COUNT(*) FROM themes").fetchone()[0]

            conn.execute("INSERT INTO memos (id, title, content) "
                         "SELECT id, COALESCE(title, ''), COALESCE(content, '') FROM old_memos")

            used = set()
            for r in conn.execute("SELECT doc_id, citation_key, title, authors, year, journal FROM old_bibliography "
                                  "ORDER BY doc_id").fetchall():
                if r["doc_id"] is not None and r["doc_id"] not in known:
                    report["bibliography_dropped_missing_document"] += 1
                    continue
                base = (r["citation_key"] or f"Ref_{r['doc_id']}").strip()
                key, k = base, 2
                while key in used:
                    key, k = f"{base}_{k}", k + 1
                used.add(key)
                conn.execute("INSERT INTO bibliography (doc_id, citation_key, title, authors, year, journal) "
                             "VALUES (?, ?, ?, ?, ?, ?)",
                             (r["doc_id"], key, r["title"], r["authors"], r["year"], r["journal"]))
                report["bibliography_entries"] += 1

            for table in old_tables:
                conn.execute(f"DROP TABLE old_{table}")
            problems = conn.execute("PRAGMA foreign_key_check").fetchall()
            if problems:
                raise sqlite3.IntegrityError(trf("Vérification des clés étrangères échouée : {0}",
                                                 [tuple(p) for p in problems[:5]]))
            conn.execute("INSERT OR REPLACE INTO metadata (key, value) VALUES ('migration_v1_report', ?)",
                         (json.dumps(report, ensure_ascii=False),))
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.isolation_level = ""
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError(tr("La vérification d'intégrité a échoué après la conversion du projet."))
        logging.getLogger("ogmalab").info("Projet converti au schéma v1 : %s", report)
        return report

    # ------------------------------------------------------------------ métadonnées
    def set_metadata(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)", (key, value))
        self.conn.commit()

    def module_content(self):
        """Nombre d'éléments par module de l'application (pour savoir quels espaces de travail un projet utilise)."""
        tables = {"qual": ("documents", "themes"), "quant": ("quant_outputs",),
                  "bio": ("eeg_recordings", "eye_recordings", "physio_recordings"), "trial": ("rct_trials",),
                  "bib": ("bibliography",)}
        out = {k: sum(self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ts)
               for k, ts in tables.items()}
        # le jeu de données vide créé d'office ne compte pas
        out["quant"] += self.conn.execute("SELECT COUNT(*) FROM quant_datasets WHERE COALESCE(variables_json, '[]') "
                                          "NOT IN ('[]', '')").fetchone()[0]
        return out

    def get_metadata(self, key, default=None):
        row = self.conn.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    # ------------------------------------------------------------------ documents
    def add_document(self, name, content) -> int:
        """Document texte : le contenu est enregistré tel que l'éditeur l'affichera (fins de ligne normalisées)."""
        text = normalise_text(content)
        cur = self.conn.execute("INSERT INTO documents (name, kind, content, content_sha256) VALUES (?, 'text', ?, ?)",
                                (name, text, _sha(text)))
        self.conn.commit()
        return cur.lastrowid

    def add_media_document(self, name, kind, media_path) -> int:
        if kind not in ("video", "audio"):
            raise ValueError(trf("Type de média inconnu : {0}", kind))
        cur = self.conn.execute("INSERT INTO documents (name, kind, media_path) VALUES (?, ?, ?)",
                                (name, kind, media_path))
        self.conn.commit()
        return cur.lastrowid

    def get_documents(self):
        return self.conn.execute(f"SELECT {_DOC_COLS} FROM documents ORDER BY name COLLATE NOCASE").fetchall()

    def get_document(self, doc_id):
        return self.conn.execute(f"SELECT {_DOC_COLS} FROM documents WHERE id=?", (doc_id,)).fetchone()

    def update_document_content(self, doc_id, content):
        """Remplace le texte d'un document et recale chaque codage sur le nouveau texte (sans position s'il a disparu)."""
        text = normalise_text(content)
        with self.conn:
            self.conn.execute("UPDATE documents SET content=?, content_sha256=? WHERE id=? AND kind='text'",
                              (text, _sha(text), doc_id))
            for r in self.conn.execute("SELECT id, segment FROM codes WHERE doc_id=?", (doc_id,)).fetchall():
                start, end, _ = anchor_segment(text, r["segment"])
                self.conn.execute("UPDATE codes SET start_pos=?, end_pos=? WHERE id=?", (start, end, r["id"]))

    # ------------------------------------------------------------------ verbatims synchronisés
    def add_transcript(self, media_id, name, text, segments=()) -> int:
        """Verbatim rattaché à son média ; segments = [(start_ms, end_ms, texte)] de Whisper."""
        text = normalise_text(text)
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO documents (name, kind, content, content_sha256, source_id) VALUES (?, 'text', ?, ?, ?)",
                (name, text, _sha(text), media_id))
            doc_id = cur.lastrowid
            self.conn.executemany(
                "INSERT INTO transcript_segments (doc_id, start_ms, end_ms, text) VALUES (?, ?, ?, ?)",
                [(doc_id, max(int(a), 0), None if b is None else int(b), t) for a, b, t in segments])
        return doc_id

    def get_transcript_segments(self, doc_id):
        return [(r["start_ms"], r["end_ms"]) for r in self.conn.execute(
            "SELECT start_ms, end_ms FROM transcript_segments WHERE doc_id=? ORDER BY start_ms", (doc_id,))]

    def find_transcript(self, media_id, name_candidates=()):
        """Verbatim le plus récent de ce média ; à défaut (projets antérieurs), un document nommé « Verbatim – … »."""
        row = self.conn.execute(f"SELECT {_DOC_COLS} FROM documents WHERE source_id=? AND kind='text' "
                                "ORDER BY id DESC LIMIT 1", (media_id,)).fetchone()
        if row is None and name_candidates:
            marks = ",".join("?" * len(name_candidates))
            row = self.conn.execute(f"SELECT {_DOC_COLS} FROM documents WHERE kind='text' AND name IN ({marks}) "
                                    "ORDER BY id DESC LIMIT 1", list(name_candidates)).fetchone()
        return row

    def find_media_by_name(self, name):
        return self.conn.execute(f"SELECT {_DOC_COLS} FROM documents WHERE kind<>'text' AND name=? "
                                 "ORDER BY id LIMIT 1", (name,)).fetchone()

    def delete_document(self, doc_id):
        """Supprime le document ; les clés étrangères suppriment ses codes, annotations et références."""
        with self.conn:
            self.conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            self._prune_themes()

    # ------------------------------------------------------------------ thèmes (table themes)
    def _theme_id(self, path):
        path = (path or "").strip().strip("/") or UNTHEMED
        self.conn.execute("INSERT OR IGNORE INTO themes (path) VALUES (?)", (path,))
        return self.conn.execute("SELECT id FROM themes WHERE path=?", (path,)).fetchone()["id"]

    def _prune_themes(self):
        """Retire les thèmes qui ne codent plus rien (l'arbre n'affiche que les thèmes utilisés)."""
        self.conn.execute("DELETE FROM themes WHERE id NOT IN (SELECT theme_id FROM codes) "
                          "AND id NOT IN (SELECT theme_id FROM video_codes)")

    def get_theme_names(self):
        rows = self.conn.execute(
            "SELECT path FROM themes WHERE id IN (SELECT theme_id FROM codes UNION SELECT theme_id FROM video_codes)"
        ).fetchall()
        return sorted({r["path"] for r in rows}, key=str.casefold)

    def get_theme_colors(self):
        """Couleurs choisies par thème : {chemin: "#rrggbb"} (un sous-thème sans couleur prend celle de son parent)."""
        return {r["path"]: r["color"] for r in self.conn.execute("SELECT path, color FROM theme_colors")}

    def set_theme_color(self, path, color):
        """Fixe (ou retire, si color est None) la couleur d'un thème. Gardée même si le thème n'est plus utilisé."""
        with self.conn:
            if color:
                self.conn.execute("INSERT OR REPLACE INTO theme_colors (path, color) VALUES (?, ?)", (path, color))
            else:
                self.conn.execute("DELETE FROM theme_colors WHERE path=?", (path,))

    def get_video_theme_names(self):
        rows = self.conn.execute("SELECT DISTINCT t.path FROM video_codes v JOIN themes t ON t.id=v.theme_id").fetchall()
        return {r["path"] for r in rows}

    def rename_theme_tree(self, old_path, new_path):
        """Renomme le thème exact ET tous ses sous-thèmes ; fusionne avec un thème existant du même nom."""
        pattern = _like_escape(old_path) + "/%"
        with self.conn:
            rows = self.conn.execute("SELECT id, path FROM themes WHERE path=? OR path LIKE ? ESCAPE '\\' "
                                     "ORDER BY length(path)", (old_path, pattern)).fetchall()
            for r in rows:
                target = new_path + r["path"][len(old_path):]
                if target == r["path"]:
                    continue
                existing = self.conn.execute("SELECT id FROM themes WHERE path=?", (target,)).fetchone()
                if existing:
                    for table in ("codes", "video_codes"):
                        self.conn.execute(f"UPDATE {table} SET theme_id=? WHERE theme_id=?", (existing["id"], r["id"]))
                    self.conn.execute("DELETE FROM themes WHERE id=?", (r["id"],))
                else:
                    self.conn.execute("UPDATE themes SET path=? WHERE id=?", (target, r["id"]))
            for r in self.conn.execute("SELECT path, color FROM theme_colors WHERE path=? OR path LIKE ? ESCAPE '\\'",
                                       (old_path, pattern)).fetchall():   # la couleur suit le thème
                target = new_path + r["path"][len(old_path):]
                self.conn.execute("DELETE FROM theme_colors WHERE path=?", (r["path"],))
                self.conn.execute("INSERT OR IGNORE INTO theme_colors (path, color) VALUES (?, ?)", (target, r["color"]))

    def get_theme_excerpts(self, theme, doc_id=None):
        """Extraits d'un thème (et de ses sous-thèmes). Retourne {'text': [...], 'media': [...]}."""
        pattern = _like_escape(theme) + "/%"
        where = "(t.path=? OR t.path LIKE ? ESCAPE '\\')"
        params = [theme, pattern]
        if doc_id is not None:
            params.append(doc_id)
        text = self.conn.execute(
            f"SELECT {_CODE_COLS}, d.name AS doc_name FROM codes c JOIN themes t ON t.id=c.theme_id "
            f"JOIN documents d ON d.id=c.doc_id WHERE {where}" + (" AND c.doc_id=?" if doc_id is not None else "") +
            " ORDER BY d.name, c.start_pos IS NULL, c.start_pos, c.id", params).fetchall()
        media = self.conn.execute(
            f"SELECT {_VCODE_COLS}, d.name AS doc_name FROM video_codes v JOIN themes t ON t.id=v.theme_id "
            f"JOIN documents d ON d.id=v.doc_id WHERE {where}" + (" AND v.doc_id=?" if doc_id is not None else "") +
            " ORDER BY d.name, v.timestamp", params).fetchall()
        return {"text": text, "media": media}

    def theme_code_counts(self):
        """[(chemin du thème, nb d'extraits texte, nb d'annotations média, nb de documents)] pour tous les thèmes."""
        return self.conn.execute(
            "SELECT t.path AS path, "
            "(SELECT COUNT(*) FROM codes c WHERE c.theme_id=t.id) AS n_text, "
            "(SELECT COUNT(*) FROM video_codes v WHERE v.theme_id=t.id) AS n_media, "
            "(SELECT COUNT(DISTINCT x.doc_id) FROM (SELECT doc_id FROM codes WHERE theme_id=t.id UNION ALL "
            " SELECT doc_id FROM video_codes WHERE theme_id=t.id) x) AS n_docs "
            "FROM themes t ORDER BY t.path").fetchall()

    def document_code_counts(self):
        """{doc_id: (nb d'extraits texte, nb d'annotations média)}."""
        out = {}
        for r in self.conn.execute("SELECT doc_id, COUNT(*) AS n FROM codes GROUP BY doc_id"):
            out[r["doc_id"]] = [r["n"], 0]
        for r in self.conn.execute("SELECT doc_id, COUNT(*) AS n FROM video_codes GROUP BY doc_id"):
            out.setdefault(r["doc_id"], [0, 0])[1] = r["n"]
        return out

    def doc_ids_for_theme(self, theme):
        ex = self.get_theme_excerpts(theme)
        return {r["doc_id"] for r in ex["text"]} | {r["doc_id"] for r in ex["media"]}

    def docs_with_both(self, theme_a, theme_b):
        ids = self.doc_ids_for_theme(theme_a) & self.doc_ids_for_theme(theme_b)
        return [self.get_document(i) for i in sorted(ids)]

    def get_root_theme_docs(self):
        """{thème racine: {doc_id, ...}} pour la matrice de co-occurrence."""
        result = {}
        rows = self.conn.execute(
            "SELECT c.doc_id, t.path FROM codes c JOIN themes t ON t.id=c.theme_id "
            "UNION SELECT v.doc_id, t.path FROM video_codes v JOIN themes t ON t.id=v.theme_id").fetchall()
        for r in rows:
            root = r["path"].split("/")[0]
            if root:
                result.setdefault(root, set()).add(r["doc_id"])
        return result

    # ------------------------------------------------------------------ codes texte (par position)
    def add_code(self, doc_id, theme, segment, start_pos=None, end_pos=None, origin="manual") -> int:
        """Code un extrait. start_pos / end_pos : positions QTextCursor (unités UTF-16, fin exclue) dans le texte
        du document ; si elles manquent, l'extrait est localisé par recherche tolérante (première occurrence)."""
        segment = normalise_text(segment).strip()
        if start_pos is None or end_pos is None:
            doc = self.get_document(doc_id)
            start_pos, end_pos, _ = anchor_segment(doc["content"] if doc else "", segment)
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO codes (doc_id, theme_id, start_pos, end_pos, segment, origin) VALUES (?, ?, ?, ?, ?, ?)",
                (doc_id, self._theme_id(theme), start_pos, end_pos, segment, origin))
        return cur.lastrowid

    def code_exists(self, doc_id, theme, segment, start_pos=None) -> bool:
        """Le même thème code-t-il déjà cet extrait (à cette position si elle est donnée) ?"""
        segment = normalise_text(segment).strip()
        sql = "SELECT 1 FROM codes c JOIN themes t ON t.id=c.theme_id WHERE c.doc_id=? AND t.path=? AND c.segment=?"
        params = [doc_id, (theme or "").strip().strip("/"), segment]
        if start_pos is not None:
            sql += " AND (c.start_pos=? OR c.start_pos IS NULL)"
            params.append(start_pos)
        return self.conn.execute(sql, params).fetchone() is not None

    def get_codes(self, doc_id):
        return self.conn.execute(
            f"SELECT {_CODE_COLS} FROM codes c JOIN themes t ON t.id=c.theme_id WHERE c.doc_id=? "
            "ORDER BY c.start_pos IS NULL, c.start_pos, c.id", (doc_id,)).fetchall()

    def delete_code(self, code_id):
        with self.conn:
            self.conn.execute("DELETE FROM codes WHERE id=?", (code_id,))
            self._prune_themes()

    # ------------------------------------------------------------------ codes vidéo / audio
    def add_video_code(self, doc_id, theme, note, timestamp, drawing_data=None, end_ms=None) -> int:
        """Annotation d'un instant (end_ms None) ou d'un intervalle [timestamp, end_ms[ en millisecondes."""
        start = max(int(timestamp), 0)
        end = int(end_ms) if end_ms is not None and int(end_ms) > start else None
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO video_codes (doc_id, theme_id, note, timestamp, end_ms, drawing_data) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (doc_id, self._theme_id(theme), note, start, end, drawing_data or None))
        return cur.lastrowid

    def update_video_code_span(self, note_id, timestamp, end_ms=None):
        """Déplace ou redimensionne une annotation sur la ligne de temps."""
        start = max(int(timestamp), 0)
        end = int(end_ms) if end_ms is not None and int(end_ms) > start else None
        self.conn.execute("UPDATE video_codes SET timestamp=?, end_ms=? WHERE id=?", (start, end, note_id))
        self.conn.commit()

    def update_video_code(self, note_id, theme, note):
        with self.conn:
            self.conn.execute("UPDATE video_codes SET theme_id=?, note=? WHERE id=?",
                              (self._theme_id(theme), note, note_id))
            self._prune_themes()

    def get_video_codes(self, doc_id):
        return self.conn.execute(
            f"SELECT {_VCODE_COLS} FROM video_codes v JOIN themes t ON t.id=v.theme_id "
            "WHERE v.doc_id=? ORDER BY v.timestamp, v.id", (doc_id,)).fetchall()

    def get_video_code(self, note_id):
        return self.conn.execute(
            f"SELECT {_VCODE_COLS} FROM video_codes v JOIN themes t ON t.id=v.theme_id WHERE v.id=?",
            (note_id,)).fetchone()

    def delete_video_code(self, note_id):
        with self.conn:
            self.conn.execute("DELETE FROM video_codes WHERE id=?", (note_id,))
            self._prune_themes()

    # ------------------------------------------------------------------ pistes de suivi automatique
    def add_video_track(self, doc_id, label, method, color, start_ms, end_ms, data) -> int:
        cur = self.conn.execute(
            "INSERT INTO video_tracks (doc_id, label, method, color, start_ms, end_ms, data_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (doc_id, label, method, color, int(start_ms), int(end_ms), json.dumps(data, separators=(",", ":"))))
        self.conn.commit()
        return cur.lastrowid

    def _track_row(self, r):
        d = dict(r)
        d["data"] = json.loads(d.pop("data_json"))
        return d

    def get_video_tracks(self, doc_id):
        return [self._track_row(r) for r in self.conn.execute(
            "SELECT id, doc_id, label, method, color, start_ms, end_ms, data_json FROM video_tracks "
            "WHERE doc_id=? ORDER BY start_ms, id", (doc_id,))]

    def get_video_track(self, track_id):
        r = self.conn.execute("SELECT id, doc_id, label, method, color, start_ms, end_ms, data_json "
                              "FROM video_tracks WHERE id=?", (track_id,)).fetchone()
        return self._track_row(r) if r else None

    def rename_video_track(self, track_id, label):
        self.conn.execute("UPDATE video_tracks SET label=? WHERE id=?", (label, track_id))
        self.conn.commit()

    def delete_video_track(self, track_id):
        self.conn.execute("DELETE FROM video_tracks WHERE id=?", (track_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ groupes multi-caméras
    def save_media_group(self, name, members, group_id=None) -> int:
        """members = [(doc_id, offset_ms, confiance)] dans l'ordre d'affichage ; le premier sert de référence."""
        with self.conn:
            if group_id is None:
                group_id = self.conn.execute("INSERT INTO media_groups (name) VALUES (?)", (name,)).lastrowid
            else:
                self.conn.execute("UPDATE media_groups SET name=? WHERE id=?", (name, group_id))
                self.conn.execute("DELETE FROM media_group_members WHERE group_id=?", (group_id,))
            self.conn.executemany(
                "INSERT INTO media_group_members (group_id, doc_id, position, offset_ms, confidence) "
                "VALUES (?, ?, ?, ?, ?)",
                [(group_id, d, i, int(off), None if conf is None or conf != conf or conf == float("inf") else conf)
                 for i, (d, off, conf) in enumerate(members)])
        return group_id

    def get_media_groups(self):
        return self.conn.execute(
            "SELECT g.id, g.name, COUNT(m.doc_id) AS n FROM media_groups g "
            "LEFT JOIN media_group_members m ON m.group_id=g.id GROUP BY g.id ORDER BY g.name COLLATE NOCASE").fetchall()

    def get_media_group_members(self, group_id):
        return self.conn.execute(
            "SELECT m.doc_id, m.position, m.offset_ms, m.confidence, d.name, d.media_path, d.kind "
            "FROM media_group_members m JOIN documents d ON d.id=m.doc_id WHERE m.group_id=? ORDER BY m.position",
            (group_id,)).fetchall()

    def delete_media_group(self, group_id):
        self.conn.execute("DELETE FROM media_groups WHERE id=?", (group_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ mémos
    def get_memos(self):
        return self.conn.execute("SELECT id, title, content FROM memos ORDER BY id DESC").fetchall()

    def get_memo(self, memo_id):
        return self.conn.execute("SELECT id, title, content FROM memos WHERE id=?", (memo_id,)).fetchone()

    def add_memo(self, title, content) -> int:
        cur = self.conn.execute("INSERT INTO memos (title, content) VALUES (?, ?)", (title or "", content or ""))
        self.conn.commit()
        return cur.lastrowid

    def update_memo(self, memo_id, title, content):
        self.conn.execute("UPDATE memos SET title=?, content=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
                          "WHERE id=?", (title or "", content or "", memo_id))
        self.conn.commit()

    def delete_memo(self, memo_id):
        self.conn.execute("DELETE FROM memos WHERE id=?", (memo_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ bibliographie (une entrée = un id)
    def make_unique_key(self, key, entry_id=None):
        base, n = key, 1
        while True:
            row = self.conn.execute("SELECT id FROM bibliography WHERE citation_key=? AND id IS NOT ?",
                                    (key, entry_id)).fetchone()
            if not row:
                return key
            n += 1
            key = f"{base}_{n}"

    def upsert_bibliography(self, doc_id, citation_key, title, authors, year, journal) -> int:
        """Crée ou met à jour la référence rattachée à un document importé ; retourne l'id de l'entrée."""
        row = self.conn.execute("SELECT id FROM bibliography WHERE doc_id=? ORDER BY id LIMIT 1", (doc_id,)).fetchone()
        entry_id = row["id"] if row else None
        key = self.make_unique_key(citation_key, entry_id)
        with self.conn:
            if entry_id is None:
                cur = self.conn.execute(
                    "INSERT INTO bibliography (doc_id, citation_key, title, authors, year, journal) "
                    "VALUES (?, ?, ?, ?, ?, ?)", (doc_id, key, title, authors, year, journal))
                entry_id = cur.lastrowid
            else:
                self.conn.execute("UPDATE bibliography SET citation_key=?, title=?, authors=?, year=?, journal=? "
                                  "WHERE id=?", (key, title, authors, year, journal, entry_id))
        return entry_id

    def get_bibliography(self):
        return self.conn.execute(
            "SELECT id, doc_id, citation_key, title, authors, year, journal, doi, url FROM bibliography "
            "ORDER BY authors, year").fetchall()

    def add_bibliography_entry(self, citation_key, title, authors, year, journal, doi=None, url=None,
                               doc_id=None) -> int:
        """Ajoute une référence (avec ou sans document rattaché) ; retourne son id."""
        key = self.make_unique_key(citation_key, None)
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO bibliography (doc_id, citation_key, title, authors, year, journal, doi, url) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (doc_id, key, title, authors, year, journal, doi, url))
        return cur.lastrowid

    def get_bibliography_entry(self, entry_id):
        return self.conn.execute(
            "SELECT id, doc_id, citation_key, title, authors, year, journal, doi, url FROM bibliography WHERE id=?",
            (entry_id,)).fetchone()

    def find_bibliography(self, doi=None, url=None, title=None):
        """Référence déjà présente : même DOI, même adresse ou même titre (casse et espaces ignorés)."""
        if doi:
            row = self.conn.execute("SELECT id, title FROM bibliography WHERE lower(doi)=lower(?)", (doi,)).fetchone()
            if row:
                return row
        if url:
            row = self.conn.execute("SELECT id, title FROM bibliography WHERE url=?", (url,)).fetchone()
            if row:
                return row
        if title and len(title) > 15:
            norm = " ".join(title.lower().split())
            for row in self.conn.execute("SELECT id, title FROM bibliography WHERE title IS NOT NULL"):
                if " ".join(row["title"].lower().split()) == norm:
                    return row
        return None

    def search_bibliography(self, query, limit=50):
        """Références dont le titre, les auteurs, la revue, l'année ou le DOI contiennent tous les mots cherchés."""
        words = [w for w in (query or "").split() if w]
        sql = "SELECT id, doc_id, citation_key, title, authors, year, journal, doi, url FROM bibliography"
        params = []
        if words:
            field = "lower(coalesce(title,'')||' '||coalesce(authors,'')||' '||coalesce(journal,'')||' '||" \
                    "coalesce(year,'')||' '||coalesce(doi,''))"
            sql += " WHERE " + " AND ".join(f"instr({field}, lower(?)) > 0" for _ in words)
            params = words
        sql += " ORDER BY authors, year LIMIT ?"
        return self.conn.execute(sql, (*params, int(limit))).fetchall()

    def update_bibliography_entry(self, entry_id, **fields):
        """Met à jour plusieurs champs d'une référence (titre, auteurs, année, source, doi, url, doc_id)."""
        allowed = {"title", "authors", "year", "journal", "doi", "url", "doc_id"}
        bad = set(fields) - allowed
        if bad:
            raise ValueError(trf("Champ inconnu : {0}", ", ".join(sorted(bad))))
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        with self.conn:
            self.conn.execute(f"UPDATE bibliography SET {cols} WHERE id=?", (*fields.values(), entry_id))

    def update_bibliography_field(self, entry_id, field, value):
        if field not in BIB_FIELDS:
            raise ValueError(trf("Champ inconnu : {0}", field))
        self.conn.execute(f"UPDATE bibliography SET {field}=? WHERE id=?", (value, entry_id))
        self.conn.commit()

    # ------------------------------------------------------------------ données quantitatives
    def get_quant_datasets(self):
        return self.conn.execute("SELECT id, name FROM quant_datasets ORDER BY id").fetchall()

    def get_quant_dataset(self, ds_id):
        return self.conn.execute(
            "SELECT id, name, data_json, variables_json, settings_json FROM quant_datasets WHERE id=?", (ds_id,)
        ).fetchone()

    def add_quant_dataset(self, name, data_json, variables_json, settings_json) -> int:
        cur = self.conn.execute(
            "INSERT INTO quant_datasets (name, data_json, variables_json, settings_json) VALUES (?, ?, ?, ?)",
            (name, data_json, variables_json, settings_json))
        self.conn.commit()
        return cur.lastrowid

    def update_quant_dataset(self, ds_id, data_json, variables_json, settings_json):
        self.conn.execute(
            "UPDATE quant_datasets SET data_json=?, variables_json=?, settings_json=? WHERE id=?",
            (data_json, variables_json, settings_json, ds_id))
        self.conn.commit()

    def rename_quant_dataset(self, ds_id, name):
        self.conn.execute("UPDATE quant_datasets SET name=? WHERE id=?", (name, ds_id))
        self.conn.commit()

    def delete_quant_dataset(self, ds_id):
        self.conn.execute("DELETE FROM quant_datasets WHERE id=?", (ds_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ enregistrements EEG
    def get_eeg_recordings(self):
        return self.conn.execute("SELECT id, name, path, steps_json, created FROM eeg_recordings ORDER BY id").fetchall()

    def get_eeg_recording(self, rec_id):
        return self.conn.execute("SELECT id, name, path, steps_json, created FROM eeg_recordings WHERE id=?",
                                 (rec_id,)).fetchone()

    def add_eeg_recording(self, name, path, created) -> int:
        cur = self.conn.execute("INSERT INTO eeg_recordings (name, path, steps_json, created) VALUES (?, ?, '[]', ?)",
                                (name, path, created))
        self.conn.commit()
        return cur.lastrowid

    def update_eeg_steps(self, rec_id, steps_json):
        self.conn.execute("UPDATE eeg_recordings SET steps_json=? WHERE id=?", (steps_json, rec_id))
        self.conn.commit()

    def update_eeg_path(self, rec_id, path):
        self.conn.execute("UPDATE eeg_recordings SET path=? WHERE id=?", (path, rec_id))
        self.conn.commit()

    def rename_eeg_recording(self, rec_id, name):
        self.conn.execute("UPDATE eeg_recordings SET name=? WHERE id=?", (name, rec_id))
        self.conn.commit()

    def delete_eeg_recording(self, rec_id):
        self.conn.execute("DELETE FROM eeg_recordings WHERE id=?", (rec_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ enregistrements oculométriques
    def get_eye_recordings(self):
        return self.conn.execute("SELECT id, name, path, format, settings_json, created FROM eye_recordings "
                                 "ORDER BY id").fetchall()

    def get_eye_recording(self, rec_id):
        return self.conn.execute("SELECT id, name, path, format, settings_json, created FROM eye_recordings WHERE id=?",
                                 (rec_id,)).fetchone()

    def add_eye_recording(self, name, path, fmt, settings_json, created) -> int:
        cur = self.conn.execute("INSERT INTO eye_recordings (name, path, format, settings_json, created) "
                                "VALUES (?, ?, ?, ?, ?)", (name, path, fmt, settings_json, created))
        self.conn.commit()
        return cur.lastrowid

    def update_eye_settings(self, rec_id, settings_json):
        self.conn.execute("UPDATE eye_recordings SET settings_json=? WHERE id=?", (settings_json, rec_id))
        self.conn.commit()

    def update_eye_path(self, rec_id, path):
        self.conn.execute("UPDATE eye_recordings SET path=? WHERE id=?", (path, rec_id))
        self.conn.commit()

    def rename_eye_recording(self, rec_id, name):
        self.conn.execute("UPDATE eye_recordings SET name=? WHERE id=?", (name, rec_id))
        self.conn.commit()

    def delete_eye_recording(self, rec_id):
        self.conn.execute("DELETE FROM eye_recordings WHERE id=?", (rec_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ signaux physiologiques
    def get_physio_recordings(self):
        return self.conn.execute("SELECT id, name, path, format, settings_json, created FROM physio_recordings "
                                 "ORDER BY id").fetchall()

    def get_physio_recording(self, rec_id):
        return self.conn.execute("SELECT id, name, path, format, settings_json, created FROM physio_recordings "
                                 "WHERE id=?", (rec_id,)).fetchone()

    def add_physio_recording(self, name, path, fmt, settings_json, created) -> int:
        cur = self.conn.execute("INSERT INTO physio_recordings (name, path, format, settings_json, created) "
                                "VALUES (?, ?, ?, ?, ?)", (name, path, fmt, settings_json, created))
        self.conn.commit()
        return cur.lastrowid

    def update_physio_settings(self, rec_id, settings_json):
        self.conn.execute("UPDATE physio_recordings SET settings_json=? WHERE id=?", (settings_json, rec_id))
        self.conn.commit()

    def update_physio_path(self, rec_id, path):
        self.conn.execute("UPDATE physio_recordings SET path=? WHERE id=?", (path, rec_id))
        self.conn.commit()

    def rename_physio_recording(self, rec_id, name):
        self.conn.execute("UPDATE physio_recordings SET name=? WHERE id=?", (name, rec_id))
        self.conn.commit()

    def delete_physio_recording(self, rec_id):
        self.conn.execute("DELETE FROM physio_recordings WHERE id=?", (rec_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ randomisation (essais cliniques)
    def get_rct_trials(self):
        return self.conn.execute("SELECT id, name, settings_json, created FROM rct_trials ORDER BY id").fetchall()

    def get_rct_trial(self, trial_id):
        return self.conn.execute("SELECT id, name, settings_json, created FROM rct_trials WHERE id=?",
                                 (trial_id,)).fetchone()

    def add_rct_trial(self, name, settings_json, created) -> int:
        cur = self.conn.execute("INSERT INTO rct_trials (name, settings_json, created) VALUES (?, ?, ?)",
                                (name, settings_json, created))
        self.conn.commit()
        return cur.lastrowid

    def update_rct_trial(self, trial_id, name, settings_json):
        self.conn.execute("UPDATE rct_trials SET name=?, settings_json=? WHERE id=?", (name, settings_json, trial_id))
        self.conn.commit()

    def delete_rct_trial(self, trial_id):
        with self.conn:
            self.conn.execute("DELETE FROM rct_slots WHERE trial_id=?", (trial_id,))
            self.conn.execute("DELETE FROM rct_log WHERE trial_id=?", (trial_id,))
            self.conn.execute("DELETE FROM rct_trials WHERE id=?", (trial_id,))

    def replace_rct_slots(self, trial_id, slots):
        """Remplace la liste d'allocation (avant toute randomisation) : slots = [(strate, rang, bloc, bras)]."""
        with self.conn:
            self.conn.execute("DELETE FROM rct_slots WHERE trial_id=?", (trial_id,))
            self.conn.executemany("INSERT INTO rct_slots (trial_id, stratum, seq, block, arm) VALUES (?, ?, ?, ?, ?)",
                                  [(trial_id, st, seq, blk, arm) for st, seq, blk, arm in slots])

    def get_rct_slots(self, trial_id):
        return self.conn.execute("SELECT id, stratum, seq, block, arm, participant, strata_json, randomized_at, "
                                 "randomized_by, unblinded FROM rct_slots WHERE trial_id=? ORDER BY stratum, seq",
                                 (trial_id,)).fetchall()

    def get_rct_allocated(self, trial_id):
        return self.conn.execute("SELECT id, stratum, seq, block, arm, participant, strata_json, randomized_at, "
                                 "randomized_by, unblinded FROM rct_slots WHERE trial_id=? AND participant IS NOT NULL "
                                 "ORDER BY randomized_at, id", (trial_id,)).fetchall()

    def find_rct_participant(self, trial_id, participant):
        return self.conn.execute("SELECT id, stratum, seq, arm, randomized_at, unblinded FROM rct_slots "
                                 "WHERE trial_id=? AND participant=?", (trial_id, participant)).fetchone()

    def allocate_rct_slot(self, trial_id, stratum, participant, strata_json, when, user):
        """Attribue le prochain rang libre de la strate ; retourne la ligne attribuée ou None si la liste est épuisée."""
        with self.conn:
            row = self.conn.execute("SELECT id FROM rct_slots WHERE trial_id=? AND stratum=? AND participant IS NULL "
                                    "ORDER BY seq LIMIT 1", (trial_id, stratum)).fetchone()
            if row is None:
                return None
            self.conn.execute("UPDATE rct_slots SET participant=?, strata_json=?, randomized_at=?, randomized_by=? "
                              "WHERE id=?", (participant, strata_json, when, user, row["id"]))
        return self.conn.execute("SELECT id, stratum, seq, block, arm, participant, randomized_at FROM rct_slots "
                                 "WHERE id=?", (row["id"],)).fetchone()

    def set_rct_unblinded(self, slot_id):
        self.conn.execute("UPDATE rct_slots SET unblinded=1 WHERE id=?", (slot_id,))
        self.conn.commit()

    def add_rct_log(self, trial_id, ts, user, action, participant, details):
        self.conn.execute("INSERT INTO rct_log (trial_id, ts, user, action, participant, details) VALUES (?, ?, ?, ?, ?, ?)",
                          (trial_id, ts, user, action, participant, details))
        self.conn.commit()

    def get_rct_log(self, trial_id):
        return self.conn.execute("SELECT id, ts, user, action, participant, details FROM rct_log WHERE trial_id=? "
                                 "ORDER BY id", (trial_id,)).fetchall()

    def add_quant_output(self, created, title, content_json) -> int:
        cur = self.conn.execute("INSERT INTO quant_outputs (created, title, content_json) VALUES (?, ?, ?)",
                                (created, title, content_json))
        self.conn.commit()
        return cur.lastrowid

    def get_quant_outputs(self):
        return self.conn.execute("SELECT id, created, title, content_json FROM quant_outputs ORDER BY id").fetchall()

    def delete_quant_output(self, out_id):
        self.conn.execute("DELETE FROM quant_outputs WHERE id=?", (out_id,))
        self.conn.commit()

    def clear_quant_outputs(self):
        self.conn.execute("DELETE FROM quant_outputs")
        self.conn.commit()

    def get_quant_outputs_since(self, out_id):
        return self.conn.execute(
            "SELECT id, created, title, content_json FROM quant_outputs WHERE id>? ORDER BY id", (out_id,)
        ).fetchall()

    def max_quant_output_id(self) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM quant_outputs").fetchone()
        return int(row["m"])

    # ------------------------------------------------------------------ compteurs (tutoriel)
    def count_documents(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"])

    def count_codes(self) -> int:
        a = self.conn.execute("SELECT COUNT(*) AS n FROM codes").fetchone()["n"]
        b = self.conn.execute("SELECT COUNT(*) AS n FROM video_codes").fetchone()["n"]
        return int(a) + int(b)

    def count_memos(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) AS n FROM memos").fetchone()["n"])


# ---------------------------------------------------------------------- formatage bibliographique
def _split_authors(authors):
    return [a.strip() for a in (authors or "").split(";") if a.strip()]


def _ieee_name(name):
    """'Dupont, J.' -> 'J. Dupont'."""
    if "," in name:
        family, given = [p.strip() for p in name.split(",", 1)]
        return f"{given} {family}".strip()
    return name


def format_citation(entry, style="APA 7e", index=1):
    """Retourne une référence en HTML (<i> pour le titre de la source)."""
    e = dict(entry)
    names = _split_authors(e.get("authors"))
    title = html.escape(e.get("title") or tr("Sans titre"))
    year = html.escape(e.get("year") or tr("s.d."))
    journal = html.escape(e.get("journal") or "")
    if style.upper().startswith("IEEE"):
        ieee = [html.escape(_ieee_name(n)) for n in names]
        if len(ieee) > 2:
            auth = ", ".join(ieee[:-1]) + ", and " + ieee[-1]
        else:
            auth = " and ".join(ieee)
        src = f" <i>{journal}</i>," if journal else ""
        return f'[{index}] {auth or tr("Anonyme")}, "{title},"{src} {year}.'
    # APA 7e
    esc = [html.escape(n) for n in names]
    if len(esc) > 2:
        auth = ", ".join(esc[:-1]) + ", &amp; " + esc[-1]
    else:
        auth = " &amp; ".join(esc)
    src = f" <i>{journal}</i>." if journal else ""
    link = ""
    if e.get("doi"):
        link = " https://doi.org/" + html.escape(e["doi"])
    elif e.get("url"):
        link = " " + html.escape(e["url"])
    return f"{auth or tr("Anonyme")} ({year}). {title}.{src}{link}"
