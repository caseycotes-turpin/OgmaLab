"""Rapports : les fichiers Word, PDF et HTML contiennent les mêmes tableaux, avec les nombres du projet."""
import base64
import html
import io
import json
import os
import re
import tempfile
import unittest

import fitz
from docx import Document
from docx.oxml.ns import qn
from PySide6.QtWidgets import QApplication

import i18n

i18n.set_language("fr")
import reports as rp  # noqa: E402
from db_manager import DatabaseManager  # noqa: E402

APP = QApplication.instance() or QApplication([])


def png():
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (400, 200), "navy").save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def flat(text):
    return re.sub(r"\s+", "", text)


class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        db = cls.db = DatabaseManager(os.path.join(cls.tmp.name, "p.qntq"))
        a = db.add_document("Entretien A", "Je dors mal. J'ai du soutien <ici> & là. Fin.")
        b = db.add_document("Entretien B", "Mon horaire est lourd.")
        v = db.add_media_document("film.mp4", "video", "C:/absent.mp4")
        db.add_code(a, "Stress/Sommeil", "Je dors mal")
        db.add_code(a, "Soutien", "J'ai du soutien <ici> & là")
        db.add_code(b, "Stress", "Mon horaire est lourd")
        db.add_video_code(v, "Stress", "Soupir\x0b", 1000, None, 5000)
        for i in range(14):
            db.add_code(b, f"Thème {i:02d}", "horaire")
        items = [{"kind": "heading", "text": "Score", "level": 3},
                 {"kind": "table", "title": "Test t", "columns": ["", "t", "p"], "rows": [["score*", "2,41", "0,019"]],
                  "notes": ["n = 62"]},
                 {"kind": "image", "png": png(), "caption": "Moyennes"},
                 {"kind": "interp", "role": "apa", "text": "*t*(60) = 2,41, *p* = 0,019"},
                 {"kind": "interp", "role": "learn", "text": "PAS DANS LE RAPPORT"}]
        db.add_quant_output("2026-12-22", "Test t indépendant", json.dumps({"title": "Test t indépendant", "items": items}))
        db.add_quant_output("2026-12-22", "NON CHOISI", json.dumps({"title": "NON CHOISI", "items": []}))
        db.add_memo("Mémo 1", "Une idée\nautre ligne")
        db.upsert_bibliography(None, "braun2006", "Using thematic analysis", "Braun, V., Clarke, V.", "2006", "QRP")
        db.set_metadata("agreement_last", json.dumps({
            "coders": ["Ana", "Bob"], "kappa_name": "cohen", "text_unit": "paragraph", "step_ms": 1000, "n_text_units": 9,
            "n_media_units": 0, "n_docs": 2, "notes": [], "overall": None,
            "rows": [{"theme": "Stress", "counts": [4, 5], "percent": 0.889, "kappa": 0.77, "alpha": 0.78}]}))
        cls.groups = rp.excerpt_groups(db)
        cls.keys = [i[0] for _t, items in cls.groups for i in items if "horaire" != i[1]]
        cls.blocks = rp.build(db, list(rp.SECTIONS), "Mon rapport", "A. Teur", "22 décembre 2026", cls.keys, [1],
                              [m["id"] for m in db.get_memos()])

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.tmp.cleanup()

    def tables(self):
        return [b for b in self.blocks if b[0] == "table"]

    def test_numbers_come_from_the_project(self):
        t = {b[2]: b for b in self.tables()}
        self.assertEqual([b[1] for b in self.tables()], [f"Tableau {i + 1}" for i in range(len(self.tables()))])
        self.assertEqual(t["Documents du corpus"][4][0], ["Entretien A", "Texte", "9 mots", "2"])
        self.assertIn(["Stress", "1", "1", "2", "66,7 %"], t["Thèmes et fréquences"][4])
        cooc = t["Nombre de documents où deux thèmes apparaissent ensemble"]
        self.assertEqual([r for r in cooc[4] if r[0] == "2. Stress"], [["2. Stress", "1", "3"] + [""] * 9])
        self.assertIn("Nombre de documents où deux thèmes apparaissent ensemble (suite)", t)
        self.assertEqual(t["Accord inter-codeurs par thème"][4], [["Stress", "4", "5", "88,9 %", "0,77", "0,78"]])

    def test_same_content_in_the_three_formats(self):
        paths = {k: os.path.join(self.tmp.name, "r." + k) for k in rp.SAVERS}
        for k, saver in rp.SAVERS.items():
            saver(self.blocks, paths[k])
        doc = Document(paths["docx"])
        word = flat("".join(t for t in doc.element.body.itertext()))
        pdf = fitz.open(paths["pdf"])
        pdf_text = flat("".join(p.get_text() for p in pdf))
        with open(paths["html"], encoding="utf-8") as fh:
            raw = fh.read()
        web = flat(html.unescape(re.sub(r"<style>.*?</style>|<[^>]+>", "", raw, flags=re.S)))
        wanted = ["Mon rapport", "A. Teur", "t(60) = 2,41, p = 0,019", "J'ai du soutien <ici> & là", "film.mp4, 00:01–00:05",
                  "Soupir", "Using thematic analysis", "autre ligne", "Figure 1"]
        for b in self.tables():
            wanted += [b[1], b[2], *b[3], *(c for r in b[4] for c in r), *b[5]]
        for text in wanted:
            for name, where in (("docx", word), ("pdf", pdf_text), ("html", web)):
                self.assertIn(flat(text), where, (name, text))
        for where in (word, pdf_text, web):
            self.assertNotIn("PASDANSLERAPPORT", where)
            self.assertNotIn("NONCHOISI", where)
        self.assertEqual([[[c.text for c in r.cells] for r in t.rows] for t in doc.tables],
                         [[b[3], *b[4]] for b in self.tables()])
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual(sum(len(p.get_images()) for p in pdf), 1)
        self.assertGreater(len(pdf), 1)
        pdf.close()

    def test_apa_tables_have_only_horizontal_rules(self):
        path = os.path.join(self.tmp.name, "apa.docx")
        rp.save_docx(self.blocks, path)
        for t in Document(path).tables:
            edges = {e.tag for b in t._tbl.iter(qn("w:tcBorders")) for e in b}
            self.assertEqual(edges, {qn("w:top"), qn("w:bottom")})

    def test_italics(self):
        self.assertEqual(rp.runs("*M* = 2 * 3 * 4"), [("M", True), (" = 2 * 3 * 4", False)])


if __name__ == "__main__":
    unittest.main()
