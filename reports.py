"""OgmaLab – rapports Word, PDF et HTML.

Les trois formats sortent de la même liste de blocs, donc des mêmes nombres. Tableaux au style APA : numéro en gras,
titre en italique, filets horizontaux seulement, notes dessous.

Blocs : ("title", texte, lignes) · ("h", niveau, texte) · ("p", texte) · ("quote", texte, source) ·
("table", titre, colonnes, lignes, notes) · ("image", png base64, légende) · ("ref", html).
Dans les textes, les *astérisques* marquent l'italique.
"""
import base64
import html
import io
import json
import re
import struct

import agreement
from db_manager import format_citation
from i18n import lang, tr, trf
from ui_components import mmss, time_span

CORPUS, CODEBOOK, EXCERPTS, COOC, AGREEMENT, STATS, MEMOS, REFS = (
    "corpus", "codebook", "excerpts", "cooc", "agreement", "stats", "memos", "refs")
SECTIONS = {CORPUS: tr("Corpus"), CODEBOOK: tr("Livre de codes"), EXCERPTS: tr("Extraits"),
            COOC: tr("Co-occurrences des thèmes"), AGREEMENT: tr("Accord inter-codeurs"), STATS: tr("Résultats statistiques"),
            MEMOS: tr("Mémos"), REFS: tr("Références")}
KIND_NAMES = {"text": tr("Texte"), "video": tr("Vidéo"), "audio": tr("Audio")}
MAX_COLUMNS = 12
PDF_DPI = 300
_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")


def clean(text):
    """Texte sans caractères interdits dans un fichier Word (certains PDF importés en contiennent)."""
    return _BAD_XML.sub("", str(text or "").replace("\u2029", "\n").replace("\u2028", "\n"))


def runs(text):
    """[(texte, italique)] : *M* = 3 → M en italique. Un astérisque isolé reste tel quel."""
    out = []
    for part in re.split(r"(\*[^*\s](?:[^*\n]*[^*\s])?\*)", clean(text)):
        if part:
            italic = len(part) > 2 and part[0] == part[-1] == "*"
            out.append((part[1:-1] if italic else part, italic))
    return out


# ---------------------------------------------------------------------- contenu disponible
def excerpt_groups(db):
    """[(thème, [(clé, texte, source)])] : extraits textuels et annotations visibles, par thème exact."""
    several = db.show_all_coders() and len(db.get_coders()) > 1
    out = []
    for row in db.theme_code_counts():
        found = db.get_theme_excerpts(row["path"])
        items = []
        for r in found["text"]:
            if r["name"] == row["path"]:
                items.append((("t", r["id"]), clean(r["segment"]).strip(), r["doc_name"], r["coder"]))
        for r in found["media"]:
            if r["name"] == row["path"]:
                source = f"{r['doc_name']}, {time_span(r['timestamp'], r['end_ms'])}"
                items.append((("v", r["id"]), clean(r["note"]).strip() or tr("(annotation sans note)"), source, r["coder"]))
        if items:
            out.append((row["path"], [(k, t, trf("{0} (codé par {1})", s, c) if several and c else s)
                                      for k, t, s, c in items]))
    return out


def stats_entries(db):
    out = []
    for r in db.get_quant_outputs():
        entry = json.loads(r["content_json"])
        entry["id"], entry["created"] = r["id"], r["created"]
        out.append(entry)
    return out


def last_agreement(db):
    raw = db.get_metadata("agreement_last")
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def available(db):
    """Sections qui ont un contenu dans ce projet."""
    has = set()
    if db.count_documents():
        has.add(CORPUS)
    if db.theme_code_counts():
        has.add(CODEBOOK)
    if db.count_codes():
        has.add(EXCERPTS)
    if len(db.get_root_theme_docs()) > 1:
        has.add(COOC)
    if last_agreement(db):
        has.add(AGREEMENT)
    if db.get_quant_outputs():
        has.add(STATS)
    if db.count_memos():
        has.add(MEMOS)
    if db.get_bibliography():
        has.add(REFS)
    return has


# ---------------------------------------------------------------------- construction
def _coder_note(db):
    names = [c["name"] for c in db.get_coders()]
    if len(names) < 2:
        return []
    if db.show_all_coders():
        return [trf("Codages de toutes les personnes : {0}.", ", ".join(names))]
    return [trf("Codages de {0} seulement.", db.coder_name(db.active_coder()))]


def _corpus(db):
    counts = db.document_code_counts()
    rows, kinds = [], {}
    for d in db.get_documents():
        kinds[d["kind"]] = kinds.get(d["kind"], 0) + 1
        if d["kind"] == "text":
            size = trf("{0} mots", len(re.findall(r"\w+(?:['’-]\w+)*", d["content"] or "")))
        else:
            ms = agreement.media_duration_ms(d["media_path"])
            size = mmss(ms) + " min" if ms else "—"
        rows.append([clean(d["name"]), KIND_NAMES.get(d["kind"], d["kind"]), size, str(sum(counts.get(d["id"], (0, 0))))])
    detail = ", ".join(f"{KIND_NAMES.get(k, k).lower()} : {n}" if lang() == "fr" else f"{KIND_NAMES.get(k, k).lower()}: {n}"
                       for k, n in kinds.items())
    notes = [tr("Codages = extraits de texte et annotations de médias.")] + _coder_note(db)
    if any(r[2] == "—" for r in rows):
        notes.append(tr("« — » : fichier multimédia introuvable, durée inconnue."))
    return [("p", trf("Le corpus compte {0} document(s) ({1}).", len(rows), detail)),
            ("table", tr("Documents du corpus"), [tr("Document"), tr("Type"), tr("Taille"), tr("Codages")], rows, notes)]


def _codebook(db):
    n = db.count_documents()
    rows = [[clean(r["path"]).replace("/", " › "), str(r["n_text"]), str(r["n_media"]), str(r["n_docs"]),
             agreement.fmt(r["n_docs"] / n if n else None, True)] for r in db.theme_code_counts()]
    return [("table", tr("Thèmes et fréquences"),
             [tr("Thème"), tr("Extraits"), tr("Annotations"), tr("Documents"), tr("% des documents")], rows,
             [tr("Chaque ligne compte les codages placés directement sous ce thème, sans ses sous-thèmes.")]
             + _coder_note(db))]


def _excerpts(db, chosen):
    out = []
    for theme, items in excerpt_groups(db):
        kept = [i for i in items if i[0] in chosen]
        if kept:
            out.append(("h", 2, clean(theme).replace("/", " › ")))
            out += [("quote", text, clean(source)) for _k, text, source in kept]
    return out


def _cooc(db):
    data = db.get_root_theme_docs()
    roots = sorted(data, key=str.casefold)
    rows = [[f"{i + 1}. {clean(a)}"] + [str(len(data[a] & data[b])) if j <= i else "" for j, b in enumerate(roots)]
            for i, a in enumerate(roots)]
    return [("table", tr("Nombre de documents où deux thèmes apparaissent ensemble"),
             [tr("Thème principal")] + [str(i + 1) for i in range(len(roots))], rows,
             [tr("Les numéros de colonne renvoient aux thèmes des lignes. La diagonale donne le nombre de documents où le "
                 "thème apparaît. Les sous-thèmes comptent pour leur thème principal.")] + _coder_note(db))]


def _agreement(db):
    result = last_agreement(db)
    if not result:
        return []
    cols, rows = agreement.table(result)
    return [("p", trf("Personnes comparées : {0}.", ", ".join(result["coders"]))),
            ("table", tr("Accord inter-codeurs par thème"), cols, rows, agreement.reading_notes(result))]


def _stats(db, chosen):
    out = []
    for e in stats_entries(db):
        if e["id"] not in chosen:
            continue
        out.append(("h", 2, clean(e["title"])))
        apa = [("p", it["text"]) for it in e["items"] if it["kind"] == "interp" and it.get("role") == "apa"]
        body = []
        for it in e["items"]:
            if it["kind"] == "heading":
                body.append(("h", 3, clean(it["text"])))
            elif it["kind"] == "text":
                body.append(("p", it["text"].replace("*", "∗")))
            elif it["kind"] == "table":
                body.append(("table", it["title"], it["columns"], it["rows"], it.get("notes", [])))
            elif it["kind"] == "image":
                body.append(("image", it["png"], it.get("caption") or e["title"]))
        out += apa + body
    return out


def _memos(db, chosen):
    out = []
    for m in db.get_memos():
        if m["id"] in chosen:
            out.append(("h", 2, clean(m["title"]) or tr("(sans titre)")))
            full = db.get_memo(m["id"])
            out += [("p", p.replace("*", "∗")) for p in clean(full["content"]).split("\n") if p.strip()]
    return out


def _split_wide(block):
    """Tableau trop large : plusieurs tableaux qui répètent la première colonne."""
    _t, title, cols, rows, notes = block
    if len(cols) <= MAX_COLUMNS:
        return [block]
    step, out = MAX_COLUMNS - 1, []
    for a in range(1, len(cols), step):
        out.append(("table", title if a == 1 else trf("{0} (suite)", title), [cols[0]] + cols[a:a + step],
                    [[r[0]] + list(r[a:a + step]) for r in rows], notes if a + step >= len(cols) else []))
    return out


def build(db, sections, title, author="", date="", excerpts=(), stats=(), memos=(), style="APA 7e"):
    """Liste de blocs, tableaux et figures numérotés. `sections` : clés dans l'ordre voulu."""
    blocks = [("title", clean(title), [clean(x) for x in (author, date) if x])]
    make = {CORPUS: lambda: _corpus(db), CODEBOOK: lambda: _codebook(db), EXCERPTS: lambda: _excerpts(db, set(excerpts)),
            COOC: lambda: _cooc(db), AGREEMENT: lambda: _agreement(db), STATS: lambda: _stats(db, set(stats)),
            MEMOS: lambda: _memos(db, set(memos)),
            REFS: lambda: [("ref", clean(format_citation(r, style, i + 1))) for i, r in enumerate(db.get_bibliography())]}
    for key in sections:
        body = make[key]()
        if body:
            blocks.append(("h", 1, SECTIONS[key]))
            for b in body:
                blocks += _split_wide(b) if b[0] == "table" else [b]
    out, tables, figures = [], 0, 0
    for b in blocks:
        if b[0] == "table":
            tables += 1
            cols = [clean(c) for c in b[2]]
            rows = [[clean(c) for c in r][:len(cols)] + [""] * (len(cols) - len(r)) for r in b[3]]
            b = ("table", trf("Tableau {0}", tables), clean(b[1]), cols, rows, [clean(n) for n in b[4] if n])
        elif b[0] == "image":
            figures += 1
            b = ("image", trf("Figure {0}", figures), clean(b[2]), b[1])
        out.append(b)
    return out


# ---------------------------------------------------------------------- HTML
def _html_runs(text):
    return "".join(f"<i>{html.escape(t)}</i>" if it else html.escape(t) for t, it in runs(text)).replace("\n", "<br>")


CSS = """body{font-family:'Times New Roman',Times,serif;font-size:12pt;color:#000;background:#fff;line-height:1.45}
h1{font-size:15pt;margin:22pt 0 6pt}h2{font-size:12.5pt;margin:16pt 0 4pt}h3{font-size:12pt;font-style:italic;margin:12pt 0 3pt}
p{margin:0 0 7pt}.doc{font-size:22pt;font-weight:bold;text-align:center;margin:30pt 0 8pt}.by{text-align:center;margin:0 0 3pt}
.num{font-weight:bold;margin:14pt 0 0}.ttl{font-style:italic;margin:0 0 4pt}.note{font-size:9pt;margin:3pt 0 0}
.quote{margin:0 26pt 0 26pt}.src{margin:0 26pt 9pt 26pt;font-size:9.5pt;color:#444}
.ref{margin:0 0 6pt 26pt;text-indent:-26pt}table{border-collapse:collapse}img{max-width:100%}"""
_LINE = "1px solid #000000"


def to_html(blocks, for_pdf=False):
    out = []
    for b in blocks:
        kind = b[0]
        if kind == "title":
            out.append(f'<p class="doc">{html.escape(b[1])}</p>')
            out += [f'<p class="by">{html.escape(x)}</p>' for x in b[2]]
        elif kind == "h":
            out.append(f"<h{b[1]}>{html.escape(b[2])}</h{b[1]}>")
        elif kind == "p":
            out.append(f"<p>{_html_runs(b[1])}</p>")
        elif kind == "quote":
            text = html.escape(b[1]).replace("\n", "<br>")
            out.append(f'<p class="quote">{text}</p><p class="src">— {html.escape(b[2])}</p>')
        elif kind == "ref":
            out.append(f'<p class="ref">{b[1]}</p>')
        elif kind == "table":
            _k, num, title, cols, rows, notes = b
            size = "10pt" if len(cols) <= 7 else "8pt"
            label = f'<p class="num">{html.escape(num)}</p><p class="ttl">{html.escape(title)}</p>'
            above = ""
            if for_pdf:                           # dans l'en-tête : jamais séparé du tableau, répété à chaque page
                above = f'<tr><td colspan="{len(cols)}">{label}</td></tr>'
            else:
                out.append(label)

            def cell(tag, j, text, borders):
                align = "left" if j == 0 else "center"
                css = f"padding:3px 6px;font-size:{size};font-weight:normal;text-align:{align};{borders}"
                return f'<{tag} align="{align}" style="{css}">{html.escape(text)}</{tag}>'
            head = "".join(cell("th", j, c, f"border-top:{_LINE};border-bottom:{_LINE};") for j, c in enumerate(cols))
            out.append(f'<table cellspacing="0" width="100%"><thead>{above}<tr>{head}</tr></thead><tbody>')
            for i, r in enumerate(rows):
                line = f"border-bottom:{_LINE};" if i == len(rows) - 1 else ""
                out.append("<tr>" + "".join(cell("td", j, c, line) for j, c in enumerate(r)) + "</tr>")
            out.append("</tbody></table>")
            if notes:
                out.append(f'<p class="note"><i>Note.</i> {_html_runs(" ".join(n.replace("*", "∗") for n in notes))}</p>')
            out.append("<p></p>")
        elif kind == "image":
            _k, num, title, png = b
            out.append(f'<p class="num">{html.escape(num)}</p><p class="ttl">{html.escape(title)}</p>')
            src = f"fig:{num}" if for_pdf else f"data:image/png;base64,{png}"
            w, h = struct.unpack(">II", base64.b64decode(png)[16:24])      # dimensions, dans l'en-tête PNG
            wide = min(460, 560 * w / max(h, 1)) if for_pdf else 620
            size = f' height="{wide * h / max(w, 1):.0f}"' if for_pdf else ""
            out.append(f'<p><img src="{html.escape(src)}" width="{wide:.0f}"{size} alt="{html.escape(title)}"></p>')
    css = CSS
    if for_pdf:                                   # QTextDocument ne met pas les marges à l'échelle, et les additionne
        css = re.sub(r"(margin|text-indent):([^;}]+)", lambda m: m.group(1) + ":" + re.sub(
            r"(-?[\d.]+)pt", lambda n: f"{float(n.group(1)) * PDF_DPI / 72 * 0.6:.0f}px", m.group(2)), CSS)
    width = "" if for_pdf else "body{max-width:52em;margin:2em auto;padding:0 1.2em}"
    return (f'<!DOCTYPE html><html lang="{lang()}"><head><meta charset="utf-8"><title>{html.escape(blocks[0][1])}</title>'
            f"<style>{css}{width}</style></head><body>" + "\n".join(out) + "</body></html>")


def save_html(blocks, path):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(to_html(blocks))


# ---------------------------------------------------------------------- PDF
def _page_size():
    from PySide6.QtCore import QLocale
    from PySide6.QtGui import QPageSize
    C = QLocale.Country
    letter = QLocale.system().territory() in (C.Canada, C.UnitedStates, C.Mexico)
    return QPageSize(QPageSize.PageSizeId.Letter if letter else QPageSize.PageSizeId.A4)


def save_pdf(blocks, path):
    from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt, QUrl
    from PySide6.QtGui import QFont, QImage, QPageLayout, QPainter, QPdfWriter, QTextDocument
    writer = QPdfWriter(path)
    writer.setPageSize(_page_size())
    writer.setResolution(PDF_DPI)
    writer.setPageMargins(QMarginsF(25, 22, 25, 22), QPageLayout.Unit.Millimeter)
    writer.setTitle(blocks[0][1])
    writer.setCreator("OgmaLab")
    doc = QTextDocument()
    doc.documentLayout().setPaintDevice(writer)
    doc.setDocumentMargin(0)
    for b in blocks:
        if b[0] == "image":
            doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(f"fig:{b[1]}"),
                            QImage.fromData(base64.b64decode(b[3]), "PNG"))
    foot = 70                                     # hauteur du pied de page, en points de 1/300 pouce
    page = QSizeF(writer.width(), writer.height() - foot)
    doc.setHtml(to_html(blocks, for_pdf=True))
    doc.setPageSize(page)
    painter = QPainter()
    if not painter.begin(writer):
        raise OSError(trf("Impossible d'écrire le fichier {0}.", path))
    try:
        for n in range(doc.pageCount()):
            if n:
                writer.newPage()
            painter.save()
            painter.translate(0, -n * page.height())
            doc.drawContents(painter, QRectF(0, n * page.height(), page.width(), page.height()))
            painter.restore()
            painter.setFont(QFont("Times New Roman", 9))
            painter.drawText(QRectF(0, page.height(), page.width(), foot),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, str(n + 1))
    finally:
        painter.end()


# ---------------------------------------------------------------------- Word
def save_docx(blocks, path):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
    doc = Document()
    page = _page_size().size(_page_size().Unit.Millimeter)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(page.width() / 10), Cm(page.height() / 10)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.54)
    usable = page.width() / 10 - 5.08
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(12)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
    language = OxmlElement("w:lang")
    language.set(qn("w:val"), "fr-CA" if lang() == "fr" else "en-CA")
    normal.element.get_or_add_rPr().append(language)
    for name, size in (("Title", 22), ("Heading 1", 15), ("Heading 2", 12.5), ("Heading 3", 12)):
        st = doc.styles[name]
        st.font.name, st.font.size, st.font.color.rgb = "Times New Roman", Pt(size), RGBColor(0, 0, 0)
        fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
        for key in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if fonts.get(qn(key)) is not None:
                del fonts.attrib[qn(key)]
        fonts.set(qn("w:hAnsi"), "Times New Roman")
    doc.styles["Heading 3"].font.italic = True
    doc.styles["Title"].font.bold = True
    for rule in doc.styles["Title"].element.findall(".//" + qn("w:pBdr")):       # filet bleu du modèle
        rule.getparent().remove(rule)
    doc.core_properties.title, doc.core_properties.author = blocks[0][1], (blocks[0][2] or [""])[0]
    doc.core_properties.comments = "OgmaLab"

    def para(text="", italic=False, bold=False, size=None, after=6, keep=False, left=0):
        p = doc.add_paragraph()
        for t, it in (runs(text) if not italic else [(clean(text), True)]):
            r = p.add_run(t)
            r.italic, r.bold = it or None, bold or None
            if size:
                r.font.size = Pt(size)
        f = p.paragraph_format
        f.space_after, f.keep_with_next, f.left_indent = Pt(after), keep, Cm(left)
        return p

    def border(cell, *edges):
        box = OxmlElement("w:tcBorders")
        for e in ("top", "bottom"):
            if e in edges:
                line = OxmlElement(f"w:{e}")
                for k, v in (("val", "single"), ("sz", "6"), ("space", "0"), ("color", "000000")):
                    line.set(qn(f"w:{k}"), v)
                box.append(line)
        cell._tc.get_or_add_tcPr().append(box)

    def fill(cell, text, j, size, keep):
        p = cell.paragraphs[0]
        p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(1), keep
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j else WD_ALIGN_PARAGRAPH.LEFT
        p.add_run(text).font.size = Pt(size)

    for b in blocks:
        kind = b[0]
        if kind == "title":
            doc.add_heading(b[1], 0).alignment = WD_ALIGN_PARAGRAPH.CENTER
            for x in b[2]:
                para(x.replace("*", "∗"), after=2).alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif kind == "h":
            doc.add_heading(b[2], b[1])
        elif kind == "p":
            para(b[1])
        elif kind == "quote":
            p = para(after=0, keep=True, left=1)
            p.add_run(b[1])
            p.paragraph_format.right_indent = Cm(1)
            p = para(size=9.5, after=9, left=1)
            p.add_run("— " + b[2]).font.size = Pt(9.5)
        elif kind == "ref":
            p = para(left=1)
            p.paragraph_format.first_line_indent = Cm(-1)
            for part in re.split(r"(<i>.*?</i>)", b[1]):
                if part:
                    italic = part.startswith("<i>")
                    p.add_run(html.unescape(part[3:-4] if italic else part)).italic = italic or None
        elif kind == "table":
            _k, num, title, cols, rows, notes = b
            size = 10 if len(cols) <= 7 else 8
            para(num, bold=True, after=0, keep=True)
            para(title, italic=True, after=4, keep=True)
            t = doc.add_table(rows=1 + len(rows), cols=len(cols))
            first = max(1 / len(cols), 0.26)      # première colonne plus large : elle porte les libellés
            t.autofit = False
            for j, column in enumerate(t.columns):
                column.width = Cm(usable * (first if j == 0 else (1 - first) / max(len(cols) - 1, 1)))
            grid = list(t._cells)                 # t.cell() relit tout le tableau à chaque appel
            for k, cell in enumerate(grid):
                cell.width = t.columns[k % len(cols)].width
            for j, c in enumerate(cols):
                fill(grid[j], c, j, size, True)
                border(grid[j], "top", "bottom")
            header = OxmlElement("w:tblHeader")
            header.set(qn("w:val"), "true")
            t.rows[0]._tr.get_or_add_trPr().append(header)
            for i, r in enumerate(rows):
                for j, c in enumerate(r):
                    cell = grid[(i + 1) * len(cols) + j]
                    fill(cell, c, j, size, i == len(rows) - 1 and bool(notes))
                    if i == len(rows) - 1:
                        border(cell, "bottom")
            if notes:
                p = para(after=10)
                p.paragraph_format.space_before = Pt(3)
                r = p.add_run("Note. ")
                r.italic, r.font.size = True, Pt(9)
                p.add_run(" ".join(notes)).font.size = Pt(9)
            else:
                para()
        elif kind == "image":
            _k, num, title, png = b
            para(num, bold=True, after=0, keep=True)
            para(title, italic=True, after=4, keep=True)
            doc.add_picture(io.BytesIO(base64.b64decode(png)), width=Cm(min(usable, 14)))
    doc.save(path)


SAVERS = {"docx": save_docx, "pdf": save_pdf, "html": save_html}
