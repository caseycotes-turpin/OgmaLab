# OgmaLab

**OgmaLab** is a desktop application for research data analysis. It brings together qualitative analysis (in the style of NVivo or ATLAS.ti), SPSS-style statistics, EEG, eye tracking and randomized clinical trials in one project file. It also has a built-in tutorial and an AI tutor that runs locally.

It is written in Python with PySide6 (Qt 6). The interface is available in **French and English**, with a **light, dark or system** theme.

![Quantitative results](apercu_resultats_quantitatif.png)

> 🇫🇷 **En bref** — OgmaLab est un logiciel de bureau d'analyse de données de recherche : analyse qualitative (codage de textes, d'audio et de vidéo), statistiques de type SPSS, EEG, oculométrie et essais cliniques randomisés, avec un tutoriel intégré et un tuteur IA local (Ollama). L'interface est en français ou en anglais, avec un thème clair ou sombre. Installation : `pip install -r requirements.txt`, puis `python main.py`.

## Features

### Qualitative and multimedia analysis
- Import documents (`.docx`, `.pdf`, `.txt`) and media (`.mp4`, `.avi`, `.mov`, `.mp3`, `.wav`, `.m4a`, `.aac`).
- Code text passages into a hierarchy of themes. Annotate media at precise timestamps and draw on video frames.
- Keep memos and a reflexive journal.
- Run queries: lexical auto-coding and theme co-occurrences, with a co-occurrence matrix.
- Transcribe recordings with **Whisper** on your own machine. Ollama can then label the speakers, with a safeguard that refuses any shortened (summarised) transcript.
- AI-assisted coding and questions about a document through a local **Ollama** model.

### Quantitative statistics (SPSS-style)
- Data View and Variable View, with labels, value labels, missing values and level of measurement. Import and export SPSS `.sav`, Excel and CSV files.
- Data tools: compute and recode variables, select cases, split the file, restructure from wide to long format.
- Descriptive statistics, crosstabs and chi-square, t tests, one-way ANOVA, correlations, linear regression and nonparametric tests.
- Advanced models: factorial ANOVA and ANCOVA, MANOVA, repeated-measures and mixed ANOVA, linear mixed models and partial correlations.
- Regression and multivariate methods: binary, multinomial and ordinal logistic regression, reliability (Cronbach's α, McDonald's ω), factor analysis (PCA, EFA with parallel analysis), k-means and hierarchical clustering, and discriminant analysis.
- Chart builder. Results can be exported to Word or HTML.
- Under each result, **“Interpret this result”** gives a plain-language reading and APA-style sentences built from the exact values.

### Randomized clinical trials
- A **Randomization** tab inspired by REDCap: allocation lists with simple or permuted-block randomization (fixed or random block sizes), allocation ratios and stratification factors, generated from a recorded seed.
- Randomize participants one by one with an eligibility check, blinded arm codes, emergency unblinding with a written reason, an audit log, a balance report and CSV export. The allocated participants can be sent to the quantitative data tab.
- An **Analysis › Clinical trials** menu: sample size (means or proportions, superiority or non-inferiority, dropouts, cluster design effect), CONSORT flow diagram, Table 1 with standardized differences, continuous outcome (ANCOVA) and binary outcome (risk difference, relative risk, odds ratio, NNT), intention-to-treat or per-protocol populations, multiple imputation with Rubin's rules, longitudinal follow-up with a mixed model, survival analysis (Kaplan-Meier, log-rank, Cox), subgroup analysis with a forest plot, non-inferiority and equivalence, 2×2 crossover and cluster randomized trials.

### EEG (via MNE-Python)
- Open common EEG formats.
- Preprocessing steps (band-pass and notch filters, bad channels, interpolation, re-referencing, resampling, ICA artefact correction) are replayed from the original file, which is never modified.
- Analyses: event-related potentials (ERP), power by frequency band, and time-frequency.

### Eye tracking
- Import Tobii, EyeLink `.asc`, Pupil Labs and generic CSV recordings.
- Fixation detection with I-VT or I-DT, set up from the screen geometry.
- Areas of interest that you draw on the stimulus (TTFF, dwell time, visits), heatmaps, scanpaths and pupillometry.

### Learning centre
- 35 interactive lessons in six tracks: getting started, qualitative analysis, statistics (including EEG and eye tracking), mixed methods, writing up results, and randomized clinical trials.
- Lessons highlight the relevant part of the interface and check each step. Content adapts to the learner's level (beginner, intermediate, advanced).
- A practice project with interviews, a survey dataset, an audio testimony, a bibliography, an EEG recording, an eye-tracking recording and three fictional trials (parallel, crossover and cluster).
- A **“Which test?”** assistant, and a **“When should I use this test?”** sheet in every analysis dialog.
- An **Ollama tutor** that sees what is on screen, explains results and never invents numbers.

### Bibliography
- References in APA 7th or IEEE style, with automatic metadata from **Crossref** when a PDF contains a DOI. Export to `.docx`.
- A local Flask server (`http://127.0.0.1:8000/api/bibliography`) shares the references with other tools on the same computer.

## Download (Windows)

A ready-to-run Windows build is attached to each [release](https://github.com/caseycotes-turpin/OgmaLab/releases). Unzip `OgmaLab-<version>-windows.zip` and run `OgmaLab\OgmaLab.exe`. No Python install is needed.

The Windows build does not include Whisper transcription, because PyTorch would add several gigabytes. To transcribe recordings, run OgmaLab from source (below). The AI tutor still needs [Ollama](https://ollama.com) to be installed separately.

## Requirements

- **Python 3.12**. Windows is the main tested platform.
- The Python packages in [`requirements.txt`](requirements.txt).
- **FFmpeg** on the `PATH`, needed for Whisper transcription.
- Optional: **[Ollama](https://ollama.com)** with the `llama3` model, for the tutor, AI coding and speaker labelling. Everything else works without it.

## Installation

```bash
git clone https://github.com/caseycotes-turpin/OgmaLab.git
cd OgmaLab
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt
```

Optional, for the AI tutor:

```bash
ollama pull llama3
ollama serve
```

The Whisper `small` model is downloaded automatically the first time you transcribe a recording.

## Running

```bash
python main.py                 # opens the welcome screen
python main.py my_project.qntq # opens a project directly
```

On first launch, OgmaLab offers to open the learning centre and create a practice project. You can reach it later with **F1** or the **Help** menu.

- **Language:** use the **Langue / Language** menu. The app restarts and reopens the project.
- **Theme:** use **View › Interface theme** (Light, Dark or System).

## Building the Windows version

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm OgmaLab.spec
```

The app is created in `dist/OgmaLab/` (`OgmaLab.exe` plus an `_internal` folder). Zip that folder to publish it as a release. The spec bundles the translations and lessons, and leaves out PyTorch and Whisper. Before tagging a release, update `APP_VERSION` in `workers.py`: the app compares it with the latest GitHub release to announce updates.

## Project files

Each project is a self-contained SQLite database with the `.qntq` extension. It holds the documents, codes, memos, bibliography, datasets, results and the settings for the EEG and eye-tracking recordings. Original media, EEG and eye-tracking files are referenced by path and are never modified.

## Code structure

| File | Role |
|---|---|
| `main.py` | Entry point, welcome screen |
| `main_window.py` | Main window and orchestration |
| `db_manager.py` | All SQLite access (`.qntq` schema) |
| `ui_components.py` | Reusable widgets (editor, video view, charts) |
| `workers.py` | Background threads: Ollama, Whisper, Flask server, long computations |
| `quant_data.py` | Dataset model, variable metadata, import/export, transformations |
| `quant_stats.py` | Core statistics, result model, automatic interpretation |
| `quant_advanced.py` | Advanced models (GLM, mixed models, logistic regression, factor analysis, clustering…) |
| `quant_window.py` | Quantitative data tab: data/variable views, menus, dialogs, results viewer |
| `rct_random.py` / `rct_window.py` | Randomization engine (blocks, strata, seed) and Randomization tab |
| `rct_stats.py` / `rct_menu.py` | Clinical trial analyses and the Analysis › Clinical trials menu |
| `rct_practice.py` | Fictional practice trials |
| `eeg_core.py` / `eeg_window.py` | EEG processing (MNE) and EEG tab |
| `eye_core.py` / `eye_window.py` | Eye-tracking processing and eye-tracking tab |
| `tutorial.py` / `tutorial_ui.py` | Lessons, step checks, practice project, learning centre, tutor |
| `i18n.py` | Translation functions (`tr`, `trf`) and language setting |
| `theme.py` | Light / dark / system themes |
| `translations/` | Translation catalogues (`en.json`) |
| `tutorials/` | French lessons and help sheets; `tutorials/en/` for English; `tutorials/media/` for practice audio |

## Adding a language

The French text is the source, and each French string is its own translation key. To add a language:

1. Copy `translations/en.json` to `translations/<code>.json` and translate the values.
2. Add the code and the language name to `LANGUAGES` in `i18n.py`.
3. Create `tutorials/<code>/` with the 30 lessons and `aide/analyses.md`. Keep the same file names and lesson ids. Each `##` heading in the help file must match the translated dialog title.
4. Optionally, add variable names for the practice data to `PRACTICE_VAR_NAMES` in `tutorial.py`, and a recorded testimony `tutorials/media/temoignage_lea_<code>.wav`.

Missing translations fall back to French.

## Privacy

Everything runs locally. Documents, recordings and data never leave your computer. The only exceptions are the Crossref lookup when you import a PDF with a DOI, the check for a new version on GitHub at startup, and the requests to your own local Ollama server.

## How to cite

If OgmaLab helps your research, please cite it in your articles, theses and conference papers. GitHub's **Cite this repository** button (from [`CITATION.cff`](CITATION.cff)) gives the reference in APA and BibTeX formats. For example:

> Cotes-Turpin, C. (2026). *OgmaLab* (Version 1.1.0) [Computer software]. https://github.com/caseycotes-turpin/OgmaLab

If a formal citation doesn't fit, a short acknowledgement in the methods section is welcome, for example: "Analyses were carried out with OgmaLab 1.1.0 (https://github.com/caseycotes-turpin/OgmaLab)."

## License

OgmaLab is free software, released under the [GNU General Public License v3.0](LICENSE) (GPL-3.0-or-later). You may use, study, share and modify it. If you distribute a modified version, it must stay under the same license and come with its source code.

Copyright © 2026 Casey Cotes-Turpin.
