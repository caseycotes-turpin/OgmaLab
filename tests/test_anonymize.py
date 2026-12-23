"""Remplacement des noms : les codages suivent leur passage et aucun nom accepté ne reste dans le fichier."""
import os
import random
import tempfile
import unicodedata
import unittest

import i18n
import anonymize as an
from db_manager import DatabaseManager, utf16_len

i18n.set_language("fr")
TEXT = ("[00:01] Paul : 🙂 Je m'appelle Paul Tremblay.\n[00:09] Paul : PAUL vit à Trois-Rivières, près d'une pierre.\n"
        "[00:20] Pierre et Jean-Paul aiment O’Brien ; Paulette aussi.")


def u16(text, a, b):
    return text.encode("utf-16-le")[2 * a:2 * b].decode("utf-16-le")


def terms(*rows):
    return [an.Term(t, an.PERSON, r, True, e) for t, r, e in rows]


class Replace(unittest.TestCase):
    def test_words_variants_and_case(self):
        r = an.Replacer(terms(("Paul Tremblay", "[P1]", False), ("Paul", "[P1]", False), ("Pierre", "[P2]", True),
                              ("O'Brien", "[P3]", False)))
        out, _ = r.apply("x", TEXT)
        self.assertEqual(out, "[00:01] [P1] : 🙂 Je m'appelle [P1].\n[00:09] [P1] : [P1] vit à Trois-Rivières, près d'une "
                              "pierre.\n[00:20] [P2] et Jean-[P1] aiment [P3] ; Paulette aussi.")
        self.assertEqual(r.apply("x", "Paul\n Tremblay, entretien_Paul_2.docx")[0], "[P1], entretien_[P1]_2.docx")
        self.assertTrue(an.is_common_word("Pierre", [TEXT]))
        self.assertFalse(an.is_common_word("Paul", [TEXT]))

    def test_decomposed_accents(self):
        r = an.Replacer(terms(("Zoé", "[P]", False), ("Léa", "[Q]", False)))
        self.assertEqual(r.apply("x", unicodedata.normalize("NFD", "Zoé, Léa"))[0], "[P], [Q]")
        self.assertEqual(an.Replacer(terms(("Zoe", "[P]", False))).apply("x", unicodedata.normalize("NFD", "Zoé"))[0],
                         unicodedata.normalize("NFD", "Zoé"))

    def test_skipped_occurrence_stays(self):
        r = an.Replacer(terms(("Paul", "X", False)), {("d", 5)})
        self.assertEqual(r.apply("d", "Paul Paul Paul")[0], "X Paul X")

    def test_positions_follow_random_texts(self):
        rnd = random.Random(5)
        r = an.Replacer(terms(("Léa", "[Personne 1]", False), ("Bob Roy", "[P2]", False), ("Al", "", False)))
        for _ in range(400):
            words = [rnd.choice(["Léa", "Bob Roy", "🙂", "mot", "très", "Al", "fin"]) for _ in range(rnd.randint(1, 14))]
            text = " ".join(words)
            new, pos = r.apply("x", text)
            at = 0
            for w in words:                       # chaque mot, puis son équivalent dans le nouveau texte
                a, b = at, at + utf16_len(w)
                at = b + 1
                want = {"Léa": "[Personne 1]", "Bob Roy": "[P2]", "Al": ""}.get(w, w)
                self.assertEqual(u16(new, pos.start(a), pos.end(b)), want, (text, w))
            self.assertEqual(u16(new, pos.start(0), pos.end(utf16_len(text))), new)

    def test_boundary_inside_a_name_covers_the_pseudonym(self):
        new, pos = an.Replacer(terms(("Paul Roy", "[P1]", False))).apply("x", "Oui Paul Roy dort")
        self.assertEqual(u16(new, pos.start(9), pos.end(17)), "[P1] dort")
        self.assertEqual(u16(new, pos.start(0), pos.end(6)), "Oui [P1]")


class Detect(unittest.TestCase):
    def test_rules_speakers_and_names(self):
        text = ("[00:01] Mehdi : Écrivez à m.roy@uqat.ca ou au 819-555-0123.\n[00:09] Intervieweuse : Le 12 mars 2024 ?\n"
                "[00:15] Mehdi : Oui, ou le 2024-03-15, avec Sophie Gagnon à Montréal.\n[00:20] Intervieweuse : Merci.")
        found = {t: k for k, t in an.detect([text])}
        for term, kind in (("Mehdi", an.PERSON), ("m.roy@uqat.ca", an.EMAIL), ("819-555-0123", an.PHONE),
                           ("12 mars 2024", an.DATE), ("2024-03-15", an.DATE), ("Sophie Gagnon", an.PERSON),
                           ("Montréal", an.PLACE)):
            self.assertEqual(found.get(term), kind, (term, found))
        self.assertNotIn("Intervieweuse", found)
        self.assertFalse(any(":" in t and t[0].isdigit() for t in found), found)

    def test_english(self):
        found = {t: k for k, t in an.detect(["She said that Sarah Connor was in Boston on March 3rd, 2019 and he agreed."])}
        self.assertEqual(found, {"Sarah Connor": an.PERSON, "Boston": an.PLACE, "March 3rd, 2019": an.DATE})

    def test_same_person_same_pseudonym(self):
        rows = [(an.PERSON, t) for t in ("Paul Tremblay", "Paul", "PAUL", "Léa Roy", "Léa Côté", "Léa")]
        p = an.propose_pseudonyms(rows)
        self.assertEqual(p["Paul"], p["Paul Tremblay"])
        self.assertEqual(p["PAUL"], p["Paul"])
        self.assertEqual(len({p["Léa Roy"], p["Léa Côté"], p["Léa"], p["Paul"]}), 4)


class Key(unittest.TestCase):
    def test_round_trip_and_wrong_password(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "k.ogmakey")
            rows = terms(("Zoé", "[P1]", False)) + [an.Term("Bob", accepted=False)]
            self.assertRaises(ValueError, an.save_key, path, "court", rows, "p", "d")
            an.save_key(path, "très long mot", rows, "p", "d")
            with open(path, "rb") as fh:
                self.assertNotIn("Zo".encode(), fh.read().split(b'"data"')[0])
            self.assertEqual(an.open_key(path, unicodedata.normalize("NFD", "très long mot"))["terms"],
                             [{"text": "Zoé", "kind": "person", "replacement": "[P1]"}])
            self.assertRaises(an.WrongPassword, an.open_key, path, "autre mot long")
            with open(path, "w") as fh:
                fh.write("{}")
            self.assertRaises(ValueError, an.open_key, path, "très long mot")


class Export(unittest.TestCase):
    def test_nothing_left_and_codes_follow(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = os.path.join(tmp, "Tremblay.qntq"), os.path.join(tmp, "b.qntq")
            db = DatabaseManager(a)
            vid = db.add_media_document("Tremblay.mp4", "video", "C:/Tremblay/v.mp4")
            doc = db.add_transcript(vid, "Entretien_Tremblay", TEXT, [(1000, 9000, "Je m'appelle Paul Tremblay.")])
            for seg in ("Je m'appelle Paul Tremblay.", "vit à Trois-Rivières", "Tremblay"):
                db.add_code(doc, "Vie de Tremblay/Lieu", seg)
            db.add_code(doc, "Vie de Paul", "phrase perdue de Tremblay")
            db.add_video_code(vid, "Geste", "Tremblay rit", 10, None, 20)
            db.add_video_track(vid, "Tremblay", "KCF", "#fff", 0, 10, {"points": []})
            db.save_media_group("Tremblay", [(vid, 0, 1.0)])
            db.add_memo("Tremblay", "Tremblay m'a écrit")
            db.rename_coder(db.active_coder(), "Tremblay")
            db.set_theme_color("Vie de Tremblay", "#112233")
            db.set_metadata("mcp_log", "Tremblay")
            db.add_quant_output("d", "Tremblay", "{}")
            db.upsert_bibliography(None, "Tremblay2020", "T", "Tremblay", "2020", "")
            rows = terms(("Paul Tremblay", "[Personne 1]", False), ("Tremblay", "[Personne 1]", False),
                         ("Paul", "[Personne 1]", False), ("Trois-Rivières", "[Lieu 1]", False))
            before = [tuple(r) for r in db.conn.execute("SELECT * FROM codes")]
            fields = db.anonymizable_fields()
            self.assertEqual({f[0][0] for f in fields}, {"doc_name", "doc", "segment", "note", "track", "group",
                                                         "memo_title", "memo", "theme", "coder"})
            db.export_anonymized(b, an.Replacer(rows))
            self.assertEqual([tuple(r) for r in db.conn.execute("SELECT * FROM codes")], before)
            with open(b, "rb") as fh:
                data = fh.read().lower()
            for name in ("Tremblay", "Trois-Rivières"):
                self.assertNotIn(name.lower().encode(), data)
            new = DatabaseManager(b)
            self.assertTrue(new.is_anonymized())
            content = new.get_document(doc)["content"]
            codes = {r["segment"]: r for r in new.get_codes(doc)}
            self.assertEqual(set(codes), {"Je m'appelle [Personne 1].", "vit à [Lieu 1]", "[Personne 1]",
                                          "phrase perdue de [Personne 1]"})
            for seg, r in codes.items():
                if r["start_pos"] is not None:
                    self.assertEqual(u16(content, r["start_pos"], r["end_pos"]), seg)
            self.assertEqual(codes["vit à [Lieu 1]"]["name"], "Vie de [Personne 1]/Lieu")
            self.assertEqual(new.get_theme_colors(), {"Vie de [Personne 1]": "#112233"})
            self.assertEqual(new.get_transcript_segments(doc), [(1000, 9000)])
            self.assertEqual(new.get_document(vid)["media_path"], "")
            self.assertEqual((new.get_quant_outputs(), new.get_bibliography()), ([], []))
            self.assertEqual(new.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            new.close()
            db.export_anonymized(b, an.Replacer(rows), ("data", "bibliography"))
            new = DatabaseManager(b)
            self.assertEqual((len(new.get_quant_outputs()), len(new.get_bibliography())), (1, 1))
            new.close()
            db.close()


if __name__ == "__main__":
    unittest.main()
