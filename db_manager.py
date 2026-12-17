"""OgmaLab – couche d'accès SQLite (fichiers de projet .qntq).

Toute requête SQL de l'application passe par DatabaseManager : l'UI n'écrit jamais de SQL brut.
Contient aussi le formatage bibliographique (APA 7e / IEEE), partagé par l'UI et l'API Flask.
"""
from i18n import tr, trf  # noqa: E402,F401
import html
import logging
import re
import sqlite3

SCHEMA = "\nCREATE TABLE IF NOT EXISTS metadata (key TEXT, value TEXT);\nCREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, name TEXT, content TEXT);\nCREATE TABLE IF NOT EXISTS codes (id INTEGER PRIMARY KEY, doc_id INTEGER, name TEXT, segment TEXT);\nCREATE TABLE IF NOT EXISTS video_codes (\n    id INTEGER PRIMARY KEY, doc_id INTEGER, name TEXT, note TEXT,\n    timestamp INTEGER, drawing_data TEXT\n);\nCREATE TABLE IF NOT EXISTS memos (id INTEGER PRIMARY KEY, title TEXT, content TEXT);\nCREATE TABLE IF NOT EXISTS bibliography (\n    doc_id INTEGER PRIMARY KEY, citation_key TEXT UNIQUE,\n    title TEXT, authors TEXT, year TEXT, journal TEXT\n);\nCREATE TABLE IF NOT EXISTS quant_datasets (\n    id INTEGER PRIMARY KEY, name TEXT, data_json TEXT, variables_json TEXT, settings_json TEXT\n);\nCREATE TABLE IF NOT EXISTS quant_outputs (\n    id INTEGER PRIMARY KEY, created TEXT, title TEXT, content_json TEXT\n);\nCREATE TABLE IF NOT EXISTS eeg_recordings (\n    id INTEGER PRIMARY KEY, name TEXT, path TEXT, steps_json TEXT DEFAULT '[]', created TEXT\n);\nCREATE TABLE IF NOT EXISTS eye_recordings (\n    id INTEGER PRIMARY KEY, name TEXT, path TEXT, format TEXT, settings_json TEXT DEFAULT '{}', created TEXT\n);\nCREATE TABLE IF NOT EXISTS rct_trials (\n    id INTEGER PRIMARY KEY, name TEXT, settings_json TEXT, created TEXT\n);\nCREATE TABLE IF NOT EXISTS rct_slots (\n    id INTEGER PRIMARY KEY, trial_id INTEGER, stratum TEXT, seq INTEGER, block INTEGER, arm TEXT,\n    participant TEXT, strata_json TEXT, randomized_at TEXT, randomized_by TEXT, unblinded INTEGER DEFAULT 0\n);\nCREATE TABLE IF NOT EXISTS rct_log (\n    id INTEGER PRIMARY KEY, trial_id INTEGER, ts TEXT, user TEXT, action TEXT, participant TEXT, details TEXT\n);\n"

BIB_FIELDS = ("citation_key", "title", "authors", "year", "journal")


def _like_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class DatabaseManager:
    def __init__(self, path: str):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self):
        try:
            self.conn.close()
        except sqlite3.Error as exc:     # fermeture à la sortie : rien à sauver de plus, on le journalise
            logging.getLogger("ogmalab").warning("Fermeture de la base impossible : %s", exc)

    # ------------------------------------------------------------------ métadonnées
    def set_metadata(self, key, value):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM metadata WHERE key=?", (key,))
        cur.execute("INSERT INTO metadata (key, value) VALUES (?, ?)", (key, value))
        self.conn.commit()

    def get_metadata(self, key, default=None):
        row = self.conn.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    # ------------------------------------------------------------------ documents
    def add_document(self, name, content) -> int:
        cur = self.conn.execute("INSERT INTO documents (name, content) VALUES (?, ?)", (name, content))
        self.conn.commit()
        return cur.lastrowid

    def get_documents(self):
        return self.conn.execute("SELECT id, name, content FROM documents ORDER BY name COLLATE NOCASE").fetchall()

    def get_document(self, doc_id):
        return self.conn.execute("SELECT id, name, content FROM documents WHERE id=?", (doc_id,)).fetchone()

    def update_document_content(self, doc_id, content):
        self.conn.execute("UPDATE documents SET content=? WHERE id=?", (content, doc_id))
        self.conn.commit()

    def delete_document(self, doc_id):
        """Supprime le document et cascade sur codes, video_codes et bibliography."""
        with self.conn:
            self.conn.execute("DELETE FROM codes WHERE doc_id=?", (doc_id,))
            self.conn.execute("DELETE FROM video_codes WHERE doc_id=?", (doc_id,))
            self.conn.execute("DELETE FROM bibliography WHERE doc_id=?", (doc_id,))
            self.conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))

    # ------------------------------------------------------------------ codes texte
    def add_code(self, doc_id, name, segment) -> int:
        cur = self.conn.execute("INSERT INTO codes (doc_id, name, segment) VALUES (?, ?, ?)", (doc_id, name, segment))
        self.conn.commit()
        return cur.lastrowid

    def code_exists(self, doc_id, name, segment) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM codes WHERE doc_id=? AND name=? AND segment=?", (doc_id, name, segment)
        ).fetchone() is not None

    def get_codes(self, doc_id):
        return self.conn.execute("SELECT id, name, segment FROM codes WHERE doc_id=? ORDER BY id", (doc_id,)).fetchall()

    # ------------------------------------------------------------------ codes vidéo / audio
    def add_video_code(self, doc_id, name, note, timestamp, drawing_data=None) -> int:
        cur = self.conn.execute(
            "INSERT INTO video_codes (doc_id, name, note, timestamp, drawing_data) VALUES (?, ?, ?, ?, ?)",
            (doc_id, name, note, int(timestamp), drawing_data),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_video_codes(self, doc_id):
        return self.conn.execute(
            "SELECT id, doc_id, name, note, timestamp, drawing_data FROM video_codes "
            "WHERE doc_id=? ORDER BY timestamp, id", (doc_id,)
        ).fetchall()

    def get_video_code(self, note_id):
        return self.conn.execute(
            "SELECT id, doc_id, name, note, timestamp, drawing_data FROM video_codes WHERE id=?", (note_id,)
        ).fetchone()

    def delete_video_code(self, note_id):
        self.conn.execute("DELETE FROM video_codes WHERE id=?", (note_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ thèmes
    def get_theme_names(self):
        rows = self.conn.execute(
            "SELECT name FROM codes UNION SELECT name FROM video_codes"
        ).fetchall()
        return sorted({r["name"].strip("/") for r in rows if r["name"] and r["name"].strip("/")},
                      key=str.casefold)

    def get_video_theme_names(self):
        rows = self.conn.execute("SELECT DISTINCT name FROM video_codes").fetchall()
        return {r["name"] for r in rows if r["name"]}

    def rename_theme_tree(self, old_path, new_path):
        """Renomme le thème exact ET tous ses sous-thèmes (name LIKE 'old/%')."""
        pattern = _like_escape(old_path) + "/%"
        with self.conn:
            for table in ("codes", "video_codes"):
                self.conn.execute(f"UPDATE {table} SET name=? WHERE name=?", (new_path, old_path))
                self.conn.execute(
                    f"UPDATE {table} SET name = ? || substr(name, ?) WHERE name LIKE ? ESCAPE '\\'",
                    (new_path, len(old_path) + 1, pattern),
                )

    def get_theme_excerpts(self, theme, doc_id=None):
        """Extraits d'un thème (et de ses sous-thèmes). Retourne {'text': [...], 'media': [...]}."""
        pattern = _like_escape(theme) + "/%"
        extra = " AND c.doc_id=?" if doc_id is not None else ""
        params = [theme, pattern] + ([doc_id] if doc_id is not None else [])
        text = self.conn.execute(
            "SELECT c.id, c.doc_id, d.name AS doc_name, c.name, c.segment FROM codes c "
            "JOIN documents d ON d.id=c.doc_id "
            "WHERE (c.name=? OR c.name LIKE ? ESCAPE '\\')" + extra + " ORDER BY d.name, c.id", params
        ).fetchall()
        extra_v = extra.replace("c.doc_id", "v.doc_id")
        media = self.conn.execute(
            "SELECT v.id, v.doc_id, d.name AS doc_name, v.name, v.note, v.timestamp FROM video_codes v "
            "JOIN documents d ON d.id=v.doc_id "
            "WHERE (v.name=? OR v.name LIKE ? ESCAPE '\\')" + extra_v + " ORDER BY d.name, v.timestamp", params
        ).fetchall()
        return {"text": text, "media": media}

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
            "SELECT doc_id, name FROM codes UNION SELECT doc_id, name FROM video_codes"
        ).fetchall()
        for r in rows:
            if not r["name"]:
                continue
            root = r["name"].strip("/").split("/")[0]
            if root:
                result.setdefault(root, set()).add(r["doc_id"])
        return result

    # ------------------------------------------------------------------ mémos
    def get_memos(self):
        return self.conn.execute("SELECT id, title, content FROM memos ORDER BY id DESC").fetchall()

    def get_memo(self, memo_id):
        return self.conn.execute("SELECT id, title, content FROM memos WHERE id=?", (memo_id,)).fetchone()

    def add_memo(self, title, content) -> int:
        cur = self.conn.execute("INSERT INTO memos (title, content) VALUES (?, ?)", (title, content))
        self.conn.commit()
        return cur.lastrowid

    def update_memo(self, memo_id, title, content):
        self.conn.execute("UPDATE memos SET title=?, content=? WHERE id=?", (title, content, memo_id))
        self.conn.commit()

    def delete_memo(self, memo_id):
        self.conn.execute("DELETE FROM memos WHERE id=?", (memo_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ bibliographie
    def make_unique_key(self, key, doc_id):
        base, n = key, 1
        while True:
            row = self.conn.execute(
                "SELECT doc_id FROM bibliography WHERE citation_key=? AND doc_id<>?", (key, doc_id)
            ).fetchone()
            if not row:
                return key
            n += 1
            key = f"{base}_{n}"

    def upsert_bibliography(self, doc_id, citation_key, title, authors, year, journal):
        key = self.make_unique_key(citation_key, doc_id)
        self.conn.execute(
            "INSERT OR REPLACE INTO bibliography (doc_id, citation_key, title, authors, year, journal) "
            "VALUES (?, ?, ?, ?, ?, ?)", (doc_id, key, title, authors, year, journal))
        self.conn.commit()

    def get_bibliography(self):
        return self.conn.execute(
            "SELECT doc_id, citation_key, title, authors, year, journal FROM bibliography ORDER BY authors, year"
        ).fetchall()

    def update_bibliography_field(self, doc_id, field, value):
        if field not in BIB_FIELDS:
            raise ValueError(trf("Champ inconnu : {0}", field))
        self.conn.execute(f"UPDATE bibliography SET {field}=? WHERE doc_id=?", (value, doc_id))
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
    return f"{auth or tr("Anonyme")} ({year}). {title}.{src}"
