---
id: A2-documents-et-donnees
track: A
order: 2
title: Opening documents and data
duration: 7 min
---

## What you can import

| Type | Formats | Where? |
|---|---|---|
| Texts | .docx, .pdf, .txt | File › Import documents (Ctrl+I) |
| Media | .mp4, .avi, .mov, .mp3, .wav, .m4a, .aac | same |
| Numeric data | .csv, .xlsx, .sav (SPSS) | 📈 Quantitative workspace › Import |

:::beginner
A **document** is a text that you will read and code (for example the transcript of an interview). A **dataset** is a table: one row per participant, one column per variable (age, score…).
:::

## Ethics: before importing

Before importing participants' data:

- **anonymise** names, places and identifying details (pseudonyms);
- check that the use is covered by the **consent** and your ethics approval;
- keep the `.qntq` file in a **secure** folder and make backup copies.

:::advanced
AI processing (Ollama) happens **locally**: no data leaves the computer, which is compatible with most ethics committee requirements. Say so in your “Method” section if you use AI auto-coding.
:::

## Step: Open an interview
target: arbre
check: document_open

In the **Project explorer**, double-click **“Interview 01 – Camille”**. The text appears in the **Text** sub-tab of the **🗂 Qualitative** workspace.

## Step: Import your own documents
target: bouton_importer

This button (or **Ctrl+I**) imports your own files. For a scientific PDF, OgmaLab also tries to find the bibliographic reference from the DOI.

No need to do it now: the practice documents are already there.

## Step: The practice dataset
target: tab:Quantitative
check: dataset_loaded

In the left bar, open the **📈 Quantitative** workspace. The “Student stress survey” dataset contains 150 participants: programme followed (control, meditation, sport), stress before and after, sleep, social support, satisfaction.

## Step: Import a data file
target: quant_jeu

The **Dataset** list lets you switch from one table to another; **Import…** adds a CSV, Excel or SPSS file (.sav, with its value labels and missing values).

You can also **paste** a table copied from Excel directly into the Data View (Ctrl+V).

## Quiz

### What must you do BEFORE importing real interviews?
- [ ] Convert them to PDF
- [x] Anonymise them and check consent
- [ ] Translate them into French
> Anonymisation and respect for consent are basic ethical obligations.

### In a dataset, what does a row usually represent?
- [x] A participant (a case)
- [ ] A variable
- [ ] A question in the questionnaire
> One row = one case (often a person); one column = one variable.
