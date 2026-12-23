"""Mesures d'accord (exemples publiés) et aller-retour d'une copie à coder."""
import os
import tempfile
import unittest

import i18n
import agreement as ag
from db_manager import DatabaseManager

i18n.set_language("fr")
N = None


class Measures(unittest.TestCase):
    def test_krippendorff_binary_example(self):
        """Krippendorff (2011), Computing Krippendorff's Alpha-Reliability, exemple A : alpha = 0,095."""
        a, b = [0, 1, 0, 0, 0, 0, 0, 0, 1, 0], [1, 1, 1, 0, 0, 1, 0, 0, 0, 0]
        self.assertAlmostEqual(ag.krippendorff_alpha(list(zip(a, b))), 0.095, 3)

    def test_krippendorff_nominal_with_missing(self):
        """Même document, exemple C : 4 observateurs, 12 unités, données manquantes, alpha nominal = 0,743."""
        rows = [[1, 2, 3, 3, 2, 1, 4, 1, 2, N, N, N], [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, N, 3],
                [N, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, N], [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, N]]
        self.assertAlmostEqual(ag.krippendorff_alpha(list(zip(*rows))), 0.743, 3)

    def test_cohen_textbook_example(self):
        """50 demandes, deux lecteurs : 20 oui/oui, 5 oui/non, 10 non/oui, 15 non/non : kappa = 0,40."""
        cols = [(1, 1)] * 20 + [(1, 0)] * 5 + [(0, 1)] * 10 + [(0, 0)] * 15
        self.assertAlmostEqual(ag.cohen_kappa(cols), 0.4, 6)
        self.assertAlmostEqual(ag.percent_agreement(cols), 0.7, 6)

    def test_fleiss_by_hand(self):
        """Pbar = (1 + 1 + 1/3 + 1/3) / 4 = 2/3, Pe = 1/2 : kappa = 1/3. L'unité incomplète est ignorée."""
        cols = [(1, 1, 1), (0, 0, 0), (1, 1, 0), (0, 0, 1), (1, N, 0)]
        self.assertAlmostEqual(ag.fleiss_kappa(cols), 1 / 3, 6)

    def test_undefined_when_constant(self):
        for v in (0, 1):
            cols = [(v, v)] * 5
            self.assertIsNone(ag.krippendorff_alpha(cols))
            self.assertIsNone(ag.cohen_kappa(cols))
            self.assertIsNone(ag.fleiss_kappa([(v, v, v)] * 5))
            self.assertEqual(ag.percent_agreement(cols), 1.0)


class Units(unittest.TestCase):
    def test_text_units_use_utf16(self):
        text = "🙂 Un. Deux ?\n\n  Trois"
        self.assertEqual(ag.text_units(text), [(0, 13, "🙂 Un. Deux ?"), (17, 22, "Trois")])
        self.assertEqual([u[2] for u in ag.text_units(text, ag.UNIT_SENTENCE)], ["🙂 Un.", "Deux ?", "Trois"])
        raw = text.encode("utf-16-le")
        for a, b, t in ag.text_units(text, ag.UNIT_SENTENCE):
            self.assertEqual(raw[2 * a:2 * b].decode("utf-16-le"), t)

    def test_small_overrun_is_not_a_disagreement(self):
        units = ag.time_units(5000, 1000)
        self.assertEqual(ag.units_of_interval(units, 1000, 0, 2040), [0, 1])
        self.assertEqual(ag.units_of_interval(units, 1000, 990, 3000), [1, 2])
        self.assertEqual(ag.units_of_interval(units, 1000, 2100, 2200), [2])
        self.assertEqual(ag.units_of_interval(units, 1000, 4000, None), [4])
        self.assertEqual(ag.units_of_interval(units, 1000, 9000, None), [4])

    def test_absent_person_is_missing_not_no(self):
        doc = {"kind": "text", "content": "a\nb", "codes": [{"coder_id": 1, "name": "T", "start": 0, "end": 1}]}
        docs = [{**doc, "id": 1, "name": "x"}, {**doc, "id": 2, "name": "y"}]
        people = [(1, "A"), (2, "B"), (3, "C")]
        r = ag.compare(docs, {(1, 1), (2, 1), (1, 2)}, people)
        self.assertEqual((r["coders"], r["n_docs"], r["n_units"]), (["A", "B"], 1, 2))
        self.assertEqual(r["rows"][0]["counts"], [1, 0])
        self.assertEqual(r["disagreements"][0]["codes"], [["T"], []])
        r = ag.compare(docs, {(1, 1), (2, 1), (1, 2), (3, 2)}, people)
        self.assertEqual(r["disagreements"][0]["codes"], [["T"], [], None])
        self.assertIsNone(r["rows"][0]["kappa"])           # aucun document codé par les trois
        self.assertIsNotNone(r["rows"][0]["alpha"])


class CodingCopy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "a.qntq")
        self.copy_path = os.path.join(self.tmp.name, "b.qntq")
        self.db = DatabaseManager(self.path)
        self.doc = self.db.add_document("t", "Léa dort.\nPaul mange.\nZoé lit.")
        self.vid = self.db.add_media_document("v.mp4", "video", "C:/x/v.mp4")
        self.tr = self.db.add_transcript(self.vid, "verbatim", "[00:01] Bonjour", [(1000, 2000, "Bonjour")])
        self.db.add_code(self.doc, "Repos", "Léa dort.")
        self.db.add_video_code(self.vid, "Geste/Main", "note privée", 1000, None, 2000)
        self.db.add_memo("secret", "secret")
        self.db.set_theme_color("Repos", "#112233")
        self.db.set_metadata("mcp_log", "secret")
        self.db.export_coding_copy(self.copy_path, "Zoé")
        self.copy = DatabaseManager(self.copy_path)

    def tearDown(self):
        self.db.close()
        self.copy.close()
        self.tmp.cleanup()

    def test_copy_has_codebook_but_no_codings(self):
        c = self.copy
        self.assertEqual(c.get_theme_names(), ["Geste/Main", "Repos"])
        self.assertEqual([r["name"] for r in c.get_coders()], ["Zoé"])
        self.assertEqual((c.count_codes(), c.count_memos(), c.get_metadata("mcp_log")), (0, 0, None))
        self.assertEqual(c.get_transcript_segments(self.tr), [(1000, 2000)])
        self.assertEqual(c.get_document(self.tr)["source_id"], self.vid)
        with open(self.copy_path, "rb") as fh:
            data = fh.read()
        for secret in (b"secret", "note privée".encode()):
            self.assertNotIn(secret, data)
        self.assertFalse(os.path.exists(self.copy_path + ".partiel"))
        with self.assertRaises(ValueError):
            self.db.export_coding_copy(self.path, "X")

    def test_round_trip_and_update(self):
        c = self.copy
        c.add_code(self.doc, "Repos", "Léa dort.")
        c.add_code(self.doc, "Nouveau", "Paul mange.")
        c.add_video_code(self.vid, "Geste/Main", "", 1000, None, 2040)
        extra = c.add_document("autre", "Texte inconnu")
        c.add_code(extra, "Repos", "inconnu")
        texts, media, unmatched = self.db.match_documents(c)
        self.assertEqual((texts, media), ({self.doc: self.doc, self.tr: self.tr}, {self.vid: self.vid}))
        self.assertEqual([u[0] for u in unmatched], ["autre"])
        who, n = self.db.import_codings(c, c.active_coder(), "Zoé", {**texts, **media})
        self.assertEqual((n, self.db.count_codes()), (3, 2))          # les siens restent seuls affichés
        self.db.import_codings(c, c.active_coder(), "Zoé", {**texts, **media}, replace_coder=who)
        self.assertEqual(self.db.coder_code_counts()[who], 3)
        docs = [{**dict(self.db.get_document(i)), "duration_ms": 5000, "codes": self.db.comparison_codes(i)}
                for i in (self.doc, self.vid)]
        people = [(r["id"], r["name"]) for r in self.db.get_coders()]
        r = ag.compare(docs, {(p, d["id"]) for p, _n in people for d in docs}, people)
        by = {x["theme"]: x for x in r["rows"]}
        self.assertEqual((by["Repos"]["alpha"], by["Geste/Main"]["kappa"]), (1.0, 1.0))
        self.assertEqual([d["themes"] for d in r["disagreements"]], [["Nouveau"]])
        self.db.remove_coder(who)
        self.assertEqual(len(self.db.get_coders()), 1)
        with self.assertRaises(ValueError):
            self.db.remove_coder(self.db.active_coder())

    def test_changed_text_is_refused(self):
        self.copy.update_document_content(self.doc, "Autre texte")
        self.copy.add_code(self.doc, "Repos", "Autre")
        texts, _media, unmatched = self.db.match_documents(self.copy)
        self.assertNotIn(self.doc, texts)
        self.assertEqual(unmatched[0][0], "t")

    def test_forget_unused_theme(self):
        self.assertFalse(self.db.forget_theme("Geste"))
        self.assertTrue(self.copy.forget_theme("Geste"))
        self.assertEqual(self.copy.get_theme_names(), ["Repos"])


if __name__ == "__main__":
    unittest.main()
