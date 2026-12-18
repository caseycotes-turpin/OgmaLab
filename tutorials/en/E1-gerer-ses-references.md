---
id: E1-gerer-ses-references
track: E
order: 1
title: Managing your references
duration: 12 min
---

## Why a reference manager?

Every borrowed idea must be cited, and every citation must point to a complete, correctly formatted reference. Managing references within the project avoids omissions, formatting errors and last-minute searching.

In OgmaLab, a reference is attached to a project document (a PDF article, reading notes). When you import a **PDF** that contains a **DOI** (Digital Object Identifier), OgmaLab queries the **Crossref** database to fill in the authors, year, title and journal automatically.

:::beginner
The DOI is an article's permanent identifier, for example `10.1191/1478088706qp063oa`. It usually appears on the first page of the PDF.
:::

:::advanced
OgmaLab also starts a small local server (`http://127.0.0.1:8000/api/bibliography`) that makes your references available to other tools on your computer, for example a word-processor add-in. Nothing is sent over the Internet, except the Crossref request when a PDF is imported.
:::

## APA 7th and IEEE

| | APA 7th | IEEE |
|---|---|---|
| In the text | (Braun & Clarke, 2006) | [1] |
| List | alphabetical order of authors | order of appearance, numbered |
| Disciplines | psychology, education, social and health sciences | engineering, computer science |

## Step: Open the bibliography
target: tab:Bibliography
check: tab Bibliography

In the left bar, open the **📚 Bibliography** workspace. The practice project contains four sets of reading notes with their reference. The preview below the table shows the formatted list.

## Step: Complete a reference
target: bibliographie
check: references_complete

The **Lincoln and Guba** reference has no year (it appears as “n.d.”, no date). Double-click its **Year** cell, type `1985` and press Enter. The preview updates.

Always check automatically imported references: capitals, accents, edition number.

## Step: Change style
target: bibliographie
check: bib_style IEEE

Below the table, choose the **IEEE** style in the **Style** list and look at the difference from APA (numbering, order of elements). Then go back to **APA 7th** if that is your discipline's style.

## Step: Export the list
target: bibliographie

The **“📄 Export to .docx”** button produces the reference list, ready to paste at the end of your text. Journal and book titles stay in italics.

## Add an article from the browser

The **OgmaLab connector** is an extension for Chrome and Edge. On an article's page (the journal's site, PubMed, arXiv…), one click on its icon reads the title, authors, journal, year and DOI, lets you correct them, then sends them to the open project. If your browser can access the **PDF** (open access or your institution's subscription), it is imported as a document, ready to code. OgmaLab then completes the reference with Crossref.

1. In the **📚 Bibliography** workspace, click **“🌐 Connect the browser…”** and follow the installation steps (once).
2. Click the OgmaLab icon in the browser and type the **6-digit code** shown by OgmaLab.
3. Then, on each article: OgmaLab icon, check the fields, **Save to OgmaLab**.

:::beginner
OgmaLab must be open to receive articles. A reference that is already there (same DOI, same address or same title) is flagged before it is added a second time.
:::

:::advanced
The extension only talks to OgmaLab's local server (`127.0.0.1:8000`); pairing with the code gives the extension a token, and without that token no website can write into your project. PDFs are stored in the `<project>_articles` folder, next to the `.qntq` file. Without a PDF, the article's abstract is kept in a memo.
:::

## Quiz

### What is the DOI used for when an article is imported?
- [ ] To translate the article
- [x] To retrieve its metadata automatically (authors, year, title, journal)
- [ ] To count citations
> OgmaLab queries Crossref from the DOI.

### In IEEE style, references are ordered…
- [ ] alphabetically
- [x] by order of appearance in the text, numbered
- [ ] by year
> APA orders by authors; IEEE numbers in citation order.

### An automatically imported reference should be…
- [ ] used without checking
- [x] reread and corrected if necessary
- [ ] deleted
> Online metadata sometimes contain errors or omissions.

### Why does the connector ask for a 6-digit code the first time?
- [ ] To check your licence
- [x] So that only your browser, once paired, can add references to the project
- [ ] To send your references to the Internet
> The code gives the extension a token; without it, a web page cannot write into OgmaLab.
