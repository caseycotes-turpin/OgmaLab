---
id: A3-enregistrer-et-exporter
track: A
order: 3
title: Saving, backing up and exporting
duration: 8 min
---

## Your work is saved automatically

OgmaLab has no “Save” button: every code, memo, annotation, data change or result is written **immediately** to the `.qntq` project file.

What is left for you to do:

- **back up**: regularly copy the `.qntq` file to another medium (external drive, institutional storage), with OgmaLab closed;
- **keep versions**: before an important step (merging codes, recoding), keep a dated copy, for example `project_2026-12-17.qntq`;
- **protect**: store the project in an encrypted or secure folder if the data are sensitive.

:::beginner
A simple rule: three copies, on two different media, one of them away from your computer (the “3-2-1” rule).
:::

:::advanced
Your data management plan (DMP) often states where and for how long to keep the raw data, the anonymised data and the analysis files. The `.qntq` file holds all three: plan an anonymised version if you have to deposit your data in a repository.
:::

## What you can export

| What | Where | Formats |
|---|---|---|
| Statistical results | Quantitative data › 📊 Results | Word (.docx), HTML |
| Dataset | Data file › Export the dataset… | SPSS (.sav), Excel, CSV, text |
| Bibliography | 📚 Bibliography workspace | Word (.docx), APA 7th or IEEE |

## Step: Produce a result to export
target: quant_menus
check: result "Descriptives" stress_pre

Open **📈 Quantitative data**, then the menu **Analyze › Descriptive statistics › Descriptives…**. Put **stress_pre** and **stress_post** in “Variables”, then **OK**.

## Step: Export the results to Word
target: quant_resultats

In **📊 Results**, click **“💾 Export to Word…”**. With nothing selected in the list on the left, all the results are exported; select one or more to export only those.

The tables arrive in Word as real tables, easy to format according to APA standards.

## Step: Export the dataset
target: quant_menus

Menu **Data file › Export the dataset…** The **.sav** format keeps the variable labels, value labels and missing values: it is the best choice for exchanging with other statistics software. **CSV** is the most durable format for archiving, but it loses the metadata.

No need to export now: just remember where the command is.

## Step: Export the bibliography
target: tab:Bibliography
check: tab Bibliography

In the left bar, open the **📚 Bibliography** workspace. The **“📄 Export to .docx”** button produces the reference list in the chosen style (APA 7th or IEEE).

## Quiz

### When is the project saved?
- [ ] Only when you quit OgmaLab
- [x] Automatically, at every change
- [ ] Every ten minutes
> Every action is written immediately to the .qntq file; you still need to make backup copies.

### Which export format keeps the value labels and missing values?
- [ ] CSV
- [x] SPSS (.sav)
- [ ] Tab-delimited text
> The .sav file keeps the variable metadata; the CSV only contains the values.

### Before merging many codes, it is wise to…
- [x] make a dated copy of the .qntq file
- [ ] delete the memos
- [ ] export the bibliography
> A dated copy lets you go back and documents how the analysis evolved.
