// OgmaLab connector – reads the bibliographic metadata of the current page.
// This function is injected into the tab by popup.js (chrome.scripting.executeScript), so it must be
// self-contained: no outside variables. It returns a plain object.
function ogmaExtractMetadata() {
  const metas = {};
  document.querySelectorAll("meta").forEach((m) => {
    const key = (m.getAttribute("name") || m.getAttribute("property") || "").toLowerCase().trim();
    const value = (m.getAttribute("content") || "").trim();
    if (key && value) (metas[key] = metas[key] || []).push(value);
  });
  const first = (...keys) => {
    for (const k of keys) if (metas[k] && metas[k][0]) return metas[k][0];
    return "";
  };
  const all = (...keys) => {
    for (const k of keys) if (metas[k] && metas[k].length) return metas[k];
    return [];
  };
  const scholarly = !!first("citation_title", "dc.title", "dcterms.title", "prism.doi", "citation_doi");

  const r = {
    title: first("citation_title", "dc.title", "dcterms.title", "prism.title", "eprints.title"),
    authors: all("citation_author", "dc.creator", "dcterms.creator", "eprints.creators_name"),
    date: first("citation_publication_date", "citation_date", "citation_online_date", "citation_year",
      "dc.date", "dcterms.issued", "dcterms.date", "prism.publicationdate", "eprints.date"),
    journal: first("citation_journal_title", "citation_conference_title", "citation_book_title",
      "citation_inbook_title", "prism.publicationname", "citation_dissertation_institution",
      "citation_technical_report_institution", "dc.source"),
    doi: first("citation_doi", "prism.doi", "bepress_citation_doi", "dc.identifier", "dcterms.identifier"),
    pdf_url: first("citation_pdf_url", "bepress_citation_pdf_url", "eprints.document_url"),
    abstract: first("citation_abstract", "dcterms.abstract", "dc.description"),
    url: first("citation_public_url", "citation_abstract_html_url", "citation_fulltext_html_url") || location.href,
    source: scholarly ? "meta" : "",
  };

  // JSON-LD (schema.org ScholarlyArticle, Article, Book, Thesis, Report…)
  const wanted = /ScholarlyArticle|Article|Book|Chapter|Thesis|Report|Dataset|CreativeWork/;
  const nodes = [];
  const walk = (o) => {
    if (!o || typeof o !== "object") return;
    if (Array.isArray(o)) return o.forEach(walk);
    const type = [].concat(o["@type"] || []).join(" ");
    if (wanted.test(type)) nodes.push(o);
    if (o["@graph"]) walk(o["@graph"]);
  };
  document.querySelectorAll('script[type="application/ld+json"]').forEach((s) => {
    try { walk(JSON.parse(s.textContent)); } catch (e) { /* invalid JSON-LD on the page: ignored */ }
  });
  const node = nodes.find((n) => /Scholarly/.test([].concat(n["@type"]).join(" "))) || nodes[0];
  if (node) {
    const name = (x) => (typeof x === "string" ? x : x && (x.name ||
      [x.givenName, x.familyName].filter(Boolean).join(" ")) || "");
    if (!r.title) r.title = node.headline || node.name || "";
    if (!r.authors.length && node.author) r.authors = [].concat(node.author).map(name).filter(Boolean);
    if (!r.date) r.date = node.datePublished || node.dateCreated || "";
    if (!r.journal) {
      const part = [].concat(node.isPartOf || [])[0];
      r.journal = name(part && (part.isPartOf || part)) || "";
    }
    if (!r.doi) {
      const ids = [].concat(node.identifier || [], node.sameAs || [], node["@id"] || []);
      for (const id of ids) {
        const v = typeof id === "string" ? id : id && (id.value || id["@id"] || "");
        if (/10\.\d{4,9}\//.test(v || "")) { r.doi = v; break; }
      }
    }
    if (!r.abstract && typeof node.description === "string") r.abstract = node.description;
    if (!r.source) r.source = "jsonld";
  }

  // COinS (span.Z3988), used by many library catalogues and blogs
  if (!r.title) {
    const span = document.querySelector("span.Z3988[title]");
    if (span) {
      const q = new URLSearchParams(span.getAttribute("title"));
      r.title = q.get("rft.atitle") || q.get("rft.btitle") || q.get("rft.title") || "";
      r.authors = q.getAll("rft.au");
      if (!r.authors.length && q.get("rft.aulast")) r.authors = [`${q.get("rft.aulast")}, ${q.get("rft.aufirst") || ""}`];
      r.date = q.get("rft.date") || r.date;
      r.journal = q.get("rft.jtitle") || q.get("rft.stitle") || r.journal;
      const id = q.getAll("rft_id").find((v) => /10\.\d{4,9}\//.test(v));
      if (id && !r.doi) r.doi = id;
      if (r.title) r.source = "coins";
    }
  }

  // A PDF opened directly in the browser
  if (document.contentType === "application/pdf") {
    r.pdf_url = location.href;
    if (!r.title) r.title = decodeURIComponent(location.pathname.split("/").pop() || "").replace(/\.pdf$/i, "");
    r.source = r.source || "pdf";
  }

  // DOI in the address (doi.org/10…, publisher paths)
  if (!r.doi) {
    const m = decodeURIComponent(location.href).match(/(10\.\d{4,9}\/[^\s?#&]+)/);
    if (m) r.doi = m[1];
  }

  // PDF link fallback: <link rel=alternate type=application/pdf> or a "PDF" link
  if (!r.pdf_url) {
    const alt = document.querySelector('link[rel="alternate"][type="application/pdf"]');
    if (alt) r.pdf_url = alt.href;
  }
  if (!r.pdf_url && r.source) {
    const a = [...document.querySelectorAll("a[href]")].find((x) =>
      /\.pdf(\?|#|$)|\/pdf\//i.test(x.getAttribute("href")) && /pdf/i.test(x.textContent + (x.title || "")));
    if (a) r.pdf_url = a.href;
  }

  if (!r.title) r.title = (document.title || "").trim();
  if (r.pdf_url) {
    try { r.pdf_url = new URL(r.pdf_url, location.href).href; } catch (e) { r.pdf_url = ""; }
  }
  r.authors = r.authors.map((a) => a.trim()).filter(Boolean).slice(0, 200);
  r.is_article = !!r.source;
  return r;
}

// Fetches a PDF from inside the page (with the reader's own access) and returns it as base64.
async function ogmaFetchPdf(url) {
  try {
    const resp = await fetch(url, { credentials: "include" });
    if (!resp.ok) return { error: `HTTP ${resp.status}` };
    const buf = new Uint8Array(await resp.arrayBuffer());
    if (buf.length > 80 * 1024 * 1024) return { error: "too_big" };
    const head = String.fromCharCode(...buf.subarray(0, 1024));
    if (head.trimStart().indexOf("%PDF") !== 0) return { error: "not_pdf" };
    let bin = "";
    for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
    return { data: btoa(bin) };
  } catch (e) {
    return { error: String(e) };
  }
}
