"""Format v4 : conversion des anciens projets et codages par personne. Lancer : python -m unittest"""
import glob
import os
import sqlite3
import tempfile
import unittest

import i18n
import db_manager
from db_manager import DatabaseManager, ProjectTooNewError

i18n.set_language("fr")
TEXT = "Léa parle de soutien. 🙂 Elle voit Paul.\nPaul dort mal.\nLéa revoit Paul."

V3 = """
CREATE TABLE metadata (key TEXT PRIMARY KEY NOT NULL, value TEXT) WITHOUT ROWID;
CREATE TABLE documents (id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, content TEXT,
    media_path TEXT, content_sha256 TEXT, source_id INTEGER, imported_at TEXT);
CREATE TABLE themes (id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE);
CREATE TABLE codes (id INTEGER PRIMARY KEY, doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    theme_id INTEGER NOT NULL REFERENCES themes(id) ON DELETE CASCADE, start_pos INTEGER, end_pos INTEGER,
    segment TEXT NOT NULL, origin TEXT NOT NULL DEFAULT 'manual', created_at TEXT);
CREATE TABLE video_codes (id INTEGER PRIMARY KEY, doc_id INTEGER NOT NULL, theme_id INTEGER NOT NULL, note TEXT,
    timestamp INTEGER NOT NULL, end_ms INTEGER, drawing_data TEXT, created_at TEXT);
INSERT INTO documents (id, name, kind, content) VALUES (1, 'a.txt', 'text', 'un deux trois');
INSERT INTO documents (id, name, kind, media_path) VALUES (2, 'v.mp4', 'video', 'v.mp4');
INSERT INTO themes VALUES (1, 'A'), (2, 'A/B');
INSERT INTO codes (id, doc_id, theme_id, start_pos, end_pos, segment) VALUES (7, 1, 1, 0, 2, 'un'), (9, 1, 2, 3, 7, 'deux');
INSERT INTO video_codes (id, doc_id, theme_id, note, timestamp, end_ms) VALUES (4, 2, 2, 'n', 100, 900);
PRAGMA user_version = 3;
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "p.qntq")
        self.db = None

    def tearDown(self):
        if self.db is not None:
            self.db.close()
        self.tmp.cleanup()

    def open(self):
        if self.db is not None:
            self.db.close()
        self.db = DatabaseManager(self.path)
        return self.db


class Conversion(Base):
    def make_v3(self):
        c = sqlite3.connect(self.path)
        c.executescript(V3)
        before = c.execute("SELECT id, doc_id, theme_id, start_pos, end_pos, segment FROM codes").fetchall()
        c.close()
        return before

    def test_v3_keeps_every_code_and_makes_one_backup(self):
        before = self.make_v3()
        db = self.open()
        self.assertEqual([tuple(r) for r in db.conn.execute(
            "SELECT id, doc_id, theme_id, start_pos, end_pos, segment FROM codes")], before)
        self.assertEqual([r["id"] for r in db.get_codes(1)], [7, 9])
        self.assertEqual([r["id"] for r in db.get_video_codes(2)], [4])
        self.assertEqual(db.adopted_codes, 0)
        self.assertTrue(db.upgrade_backup.endswith(".bak-v3"))
        old = sqlite3.connect(db.upgrade_backup)
        self.assertEqual(old.execute("PRAGMA user_version").fetchone()[0], 3)
        self.assertEqual(old.execute("SELECT COUNT(*) FROM codes").fetchone()[0], 2)
        old.close()
        self.assertIsNone(self.open().upgrade_backup)
        self.assertEqual(len(glob.glob(self.path + ".bak*")), 1)

    def test_codes_added_by_v12_are_given_to_first_coder(self):
        self.make_v3()
        db = self.open()
        db.set_active_coder(db.add_coder("Zoé"))
        c = sqlite3.connect(self.path)          # ce que fait OgmaLab 1.2 : pas d'auteur, numéro de format remis à 3
        c.execute("INSERT INTO codes (doc_id, theme_id, segment) VALUES (1, 1, 'trois')")
        c.execute("PRAGMA user_version = 3")
        c.commit()
        c.close()
        db = self.open()
        self.assertEqual((db.adopted_codes, db.upgrade_backup), (1, None))
        self.assertEqual(db.conn.execute("SELECT coder_id FROM codes WHERE segment='trois'").fetchone()[0],
                         db.get_coders()[0]["id"])

    def test_newer_project_is_refused_untouched(self):
        self.open().close()
        self.db = None
        c = sqlite3.connect(self.path)
        c.execute("PRAGMA user_version = 99")
        c.close()
        with self.assertRaises(ProjectTooNewError):
            DatabaseManager(self.path)
        c = sqlite3.connect(self.path)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 99)
        c.close()


class Coders(Base):
    def setUp(self):
        super().setUp()
        db = self.open()
        self.doc = db.add_document("t", TEXT)
        self.vid = db.add_media_document("v", "video", "v.mp4")
        self.first = db.active_coder()
        db.add_code(self.doc, "Soutien", "soutien")
        db.add_video_code(self.vid, "Geste", "", 0, None, 500)
        self.second = db.add_coder("  Zoé  B ")
        db.set_active_coder(self.second)

    def test_each_person_sees_only_their_codes(self):
        db = self.db
        self.assertEqual(db.coder_name(self.second), "Zoé B")
        self.assertEqual((db.get_codes(self.doc), db.get_video_codes(self.vid), db.count_codes()), ([], [], 0))
        self.assertEqual(db.get_theme_excerpts("Soutien"), {"text": [], "media": []})
        self.assertEqual((db.document_code_counts(), db.get_root_theme_docs(), db.get_video_theme_names()), ({}, {}, set()))
        self.assertEqual(db.get_theme_names(), ["Geste", "Soutien"])          # livre de codes commun
        self.assertFalse(db.code_exists(self.doc, "Soutien", "soutien"))
        db.add_code(self.doc, "Soutien", "Paul")
        self.assertEqual([tuple(r)[:4] for r in db.theme_code_counts()], [("Geste", 0, 0, 0), ("Soutien", 1, 0, 1)])
        db.set_show_all_coders(True)
        self.assertEqual({r["coder_id"] for r in db.get_codes(self.doc)}, {self.first, self.second})
        self.assertEqual(db.count_codes(), 3)
        other = DatabaseManager(self.path)                                     # connexion du serveur local
        self.assertEqual(other.count_codes(), 3)
        other.close()

    def test_shared_themes_survive_and_merge(self):
        db = self.db
        cid = db.add_code(self.doc, "Neuf", "Paul")
        db.delete_code(cid)
        self.assertNotIn("Neuf", db.get_theme_names())
        db.set_active_coder(self.first)
        db.delete_code(db.get_codes(self.doc)[0]["id"])
        self.assertIn("Soutien", db.get_theme_names())
        db.add_code(self.doc, "Neuf", "Paul")
        db.rename_theme_tree("Soutien", "Neuf")
        db.delete_code(db.get_codes(self.doc)[0]["id"])
        self.assertIn("Neuf", db.get_theme_names())

    def test_names_are_unique(self):
        for bad in ("", "   ", "zoé b"):
            with self.assertRaises(ValueError):
                self.db.add_coder(bad)
        self.db.rename_coder(self.second, "ZOÉ B")
        self.assertEqual(self.db.coder_name(self.second), "ZOÉ B")


class DemoProjects(Base):
    """Copies des projets de démonstration, quand ils sont présents sur ce poste."""

    def test_demo_projects_convert(self):
        root = os.path.dirname(os.path.abspath(db_manager.__file__))
        found = glob.glob(os.path.join(root, "demo_*.qntq"))
        if not found:
            self.skipTest("aucun projet de démonstration")
        for src in found:
            with self.subTest(src=os.path.basename(src)):
                self.path = os.path.join(self.tmp.name, os.path.basename(src))
                a = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
                b = sqlite3.connect(self.path)
                a.backup(b)
                n = a.execute("SELECT COUNT(*) FROM quant_datasets").fetchone()[0]
                a.close()
                b.close()
                db = self.open()
                self.assertEqual(len(db.get_quant_datasets()), n)
                self.assertEqual(db.conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
