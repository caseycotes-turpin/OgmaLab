# OgmaLab

**OgmaLab** is a desktop application for research data analysis. It brings together qualitative analysis (in the style of NVivo or ATLAS.ti), point-and-click statistics, EEG, eye tracking, physiological signals and randomized clinical trials in one project file. It also has a built-in tutorial and an AI tutor that runs locally.

It is written in Python with PySide6 (Qt 6). The interface is available in **French and English**, with a **light, dark or system** theme.

![Quantitative results](apercu_resultats_quantitatif.png)

> 🇫🇷 **En bref** — OgmaLab est un logiciel de bureau d'analyse de données de recherche : analyse qualitative (codage de textes, d'audio et de vidéo), statistiques par menus, EEG, oculométrie, signaux physiologiques (conductance de la peau, cœur, respiration) et essais cliniques randomisés, avec un tutoriel intégré et un tuteur IA local (Ollama). L'interface est en français ou en anglais, avec un thème clair ou sombre. Installation : `pip install -r requirements.txt`, puis `python main.py`.

## Features

### Interface
- A **workspace bar** on the far left: 🗂 Qualitative (Text, Multimedia, Queries, Visualizations), 📈 Quantitative, 🧬 Biosignals (EEG, Eye tracking, Physiological signals, Synchronized view), 🎲 Trials (Randomization) and 📚 Bibliography. Each workspace shows only its own row of sub-tabs.
- **Project workspaces**: a new, empty project asks what it will be used for and shows only those workspaces; change them at any time in **View › Project workspaces** (nothing is deleted). A lesson that needs a hidden workspace shows it again.
- **Quick search** (🔍 button or **Ctrl+P**): type a few letters to find any page, menu command, button or lesson, then press Enter.
- **Keyboard shortcuts** (full list in **Help › Keyboard shortcuts**, Ctrl+/): Ctrl+K codes the selection, Ctrl+1…9 codes it with a recent theme, Ctrl+Z undoes the last coding or annotation; Space, ←/→ (Shift: 1 s), comma/period (frame by frame), M (annotate) and I/O (interval) in the player; Ctrl+Shift+1…5 and Ctrl+Tab to move between workspaces and sub-tabs; Ctrl+M / Ctrl+S for memos.
- **Right-click on text** (Text tab and transcript): code the selection, code it again with a recent theme, pick any theme, or remove a coding.

### Qualitative and multimedia analysis
- Import documents (`.docx`, `.pdf`, `.txt`) and media (`.mp4`, `.avi`, `.mov`, `.mp3`, `.wav`, `.m4a`, `.aac`).
- Code text passages into a hierarchy of themes. Give a theme a **color** (right-click it in the Project explorer, or color all main themes at once): its passages are highlighted in that color, sub-themes inherit it, passages coded with several themes get a blended color with a dotted underline and the list of themes on hover, and the video timeline uses the same colors. Annotate media at precise timestamps and draw on video frames.
- **Coding timeline** under the player: one row per theme, moments and time intervals that you can drag, resize, zoom and export as CSV.
- **Synced transcript**: the verbatim scrolls with the video, the current line is highlighted, clicking a line jumps playback there, and passages coded in the transcript appear on the timeline.
- **Automatic tracking** (offline, OpenCV): draw a box around an object or a person and follow it through the video; export the path (time, position, speed) to the statistics module.
- **Synchronized multi-camera playback** (2–4 videos), aligned automatically by their sound or by hand, with a single clock and annotations on the reference video.
- Keep memos and a reflexive journal.
- Run queries: lexical auto-coding and theme co-occurrences, with a co-occurrence matrix.
- Transcribe recordings with **Whisper** on your own machine. Ollama can then label the speakers, with a safeguard that refuses any shortened (summarised) transcript.
- AI-assisted coding and questions about a document through a local **Ollama** model.

### Teamwork, anonymization and reports
- **Several coders**: every code belongs to a person (**Coding** menu). You see only your own codes until you choose to show everyone's, so each person codes blind. Prepare a copy to code for a colleague and import their codes back.
- **Inter-coder agreement**: percent agreement, Cohen's or Fleiss' kappa and Krippendorff's alpha, per theme, by sentence, paragraph or time slice, with the list of disagreements to discuss.
- **Text anonymization** (**File › Anonymize the project**): offline detection of names, places, organizations, dates, emails and phone numbers in French and English, a review of every hit, then a **new project file** with consistent pseudonyms. Codes stay on their passages. The key is saved in a separate password-protected file. Detection misses names: always review the documents.
- **Face blurring** (**Video › Blur faces**): offline detection, review, areas added by hand and followed, and a new video without sound unless you ask to keep it. Voices are not disguised.
- **Reports** in Word, PDF or HTML (**File › Create a report**): corpus, codebook, chosen excerpts, co-occurrences, agreement, statistics, memos and references, with APA-style tables.

### Quantitative statistics
- Data View and Variable View, with labels, value labels, missing values and level of measurement. Import and export `.sav`, Excel and CSV files.
- Data tools: compute and recode variables, select cases, split the file, restructure from wide to long format.
- Descriptive statistics, crosstabs and chi-square, t tests, one-way ANOVA, correlations, linear regression and nonparametric tests.
- Advanced models: factorial ANOVA and ANCOVA, MANOVA, repeated-measures and mixed ANOVA, linear mixed models and partial correlations.
- Regression and multivariate methods: binary, multinomial and ordinal logistic regression, reliability (Cronbach's α, McDonald's ω), factor analysis (PCA, EFA with parallel analysis), k-means and hierarchical clustering, and discriminant analysis.
- Chart builder. Results can be exported to Word or HTML.
- Under each result, **“Interpret this result”** gives a plain-language reading and APA-style sentences built from the exact values.

### Randomized clinical trials
- A **Randomization** page (🎲 Trials workspace) inspired by REDCap: allocation lists with simple or permuted-block randomization (fixed or random block sizes), allocation ratios and stratification factors, generated from a recorded seed.
- Randomize participants one by one with an eligibility check, blinded arm codes, emergency unblinding with a written reason, an audit log, a balance report and CSV export. The allocated participants can be sent to the Quantitative workspace.
- An **Analysis › Clinical trials** menu: sample size (means or proportions, superiority or non-inferiority, dropouts, cluster design effect), CONSORT flow diagram, Table 1 with standardized differences, continuous outcome (ANCOVA) and binary outcome (risk difference, relative risk, odds ratio, NNT), intention-to-treat or per-protocol populations, multiple imputation with Rubin's rules, longitudinal follow-up with a mixed model, survival analysis (Kaplan-Meier, log-rank, Cox), subgroup analysis with a forest plot, non-inferiority and equivalence, 2×2 crossover and cluster randomized trials.

### Biosignals
EEG, eye tracking and physiological signals are sub-tabs of the **🧬 Biosignals** workspace. A fourth sub-tab, **🎛 Synchronized view**, plays several recordings together with a reference video and its codes: each recording has its own offset (typed in, or computed with **Align on an event**), clicking any curve moves everything, the events of every source are marked on all the curves, and the aligned events can be exported to CSV.

### EEG (via MNE-Python)
- Open common EEG formats.
- Preprocessing steps (band-pass and notch filters, bad channels, interpolation, re-referencing, resampling, ICA artefact correction) are replayed from the original file, which is never modified.
- Analyses: event-related potentials (ERP), power by frequency band, and time-frequency.

### Eye tracking
- Import Tobii, EyeLink `.asc`, Pupil Labs and generic CSV recordings.
- Fixation detection with I-VT or I-DT, set up from the screen geometry.
- Areas of interest that you draw on the stimulus (TTFF, dwell time, visits), heatmaps, scanpaths and pupillometry.

### Physiological signals (via NeuroKit2)
- Import CSV/TSV files, Empatica E4 (folder or .zip), Shimmer (Consensys CSV), BIOPAC (AcqKnowledge text export) and BrainVision/EDF/BDF files. Channels are recognised by name and can be changed in the settings.
- Skin conductance (EDA): tonic level and phasic responses (SCR) with amplitude, latency and rise time. Heart rate from ECG or PPG, heart rate variability (RMSSD, SDNN, pNN50, LF/HF, Poincaré) and breathing rate.
- Event-related responses for file markers, imported events or the annotations of a linked video, and measures by phase or fixed window. Results go to the Results view and the measures can be sent to the Data View for group statistics.
- Link a recording to a project video with an offset: the curves appear under the video's coding timeline and follow playback.
- Quality warnings (flat signal, wrong unit, implausible heart rate). Physiological data are health data in most jurisdictions: you are responsible for consent, secure storage and compliance with the laws that apply to your study.

### External AI assistants (optional, off by default)
- An **MCP server** (Model Context Protocol) lets Claude Desktop or other MCP-compatible software work with the open project: read documents and coded excerpts, search the texts, run OgmaLab's own statistics (aggregated results only, never data rows), search the bibliography, and suggest codes that you accept or reject one by one.
- It is **off by default**. You turn it on per project, after an information screen, under **File › External AI assistant (MCP)**. You choose the data categories and the documents to share, and every request is recorded in an access log.
- **The data the assistant reads leaves your computer** and is processed by the AI provider. You alone are responsible for complying with privacy laws, ethics approvals, participants' consent and your institution's policies. Read [AI-ASSISTANT-ACCESS.md](AI-ASSISTANT-ACCESS.md) before turning it on. For fully offline work, use the built-in Ollama tutor.

### Learning centre
- 43 interactive lessons in six tracks: getting started, qualitative analysis, statistics (including EEG, eye tracking and physiological signals), mixed methods, writing up results, and randomized clinical trials. The trials track ends with a knowledge base on trial designs (parallel, non-inferiority, crossover, cluster, factorial, stepped wedge, pilot, pragmatic, N-of-1, adaptive), randomization and risk of bias, and protocols and reporting (SPIRIT, CONSORT and its extensions).
- Lessons highlight the relevant part of the interface and check each step. Content adapts to the learner's level (beginner, intermediate, advanced).
- A practice project with interviews, a survey dataset, an audio testimony, a bibliography, an EEG recording, an eye-tracking recording, a physiological recording (skin conductance, ECG, breathing) and three fictional trials (parallel, crossover and cluster).
- A **“Which test?”** assistant, and a **“When should I use this test?”** sheet in every analysis dialog.
- An **Ollama tutor** that sees what is on screen, explains results and never invents numbers.

### Bibliography
- References in APA 7th or IEEE style, with automatic metadata from **Crossref** when a PDF contains a DOI. Export to `.docx`.
- A local Flask server (`http://127.0.0.1:8000/api/bibliography`) shares the references with other tools on the same computer.
- **Browser connector** for Chrome and Edge (folder [`browser_connector`](browser_connector)): on an article's page, one click reads its metadata (title, authors, journal, year, DOI), lets you check it, and adds it to the open project, with the PDF when your browser can access it. The extension pairs with OgmaLab once with a 6-digit code and only talks to `127.0.0.1`. To install it, open `chrome://extensions`, turn on Developer mode, click **Load unpacked** and choose the `browser_connector` folder.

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

Each project is a self-contained SQLite database with the `.qntq` extension. It holds the documents, codes, memos, bibliography, datasets, results and the settings for the EEG, eye-tracking and physiological recordings. Original media, EEG, eye-tracking and physiological files are referenced by path and are never modified.

## Code structure

| File | Role |
|---|---|
| `main.py` | Entry point, welcome screen |
| `main_window.py` | Main window and orchestration |
| `db_manager.py` | All SQLite access (`.qntq` schema) |
| `ui_components.py` | Reusable widgets (editor, video view, coding timeline, synced transcript, charts) |
| `transcript.py` | Timing of verbatim lines (transcript ↔ video synchronisation) |
| `video_track.py` / `video_sync.py` | Offline object tracking (OpenCV) and sound-based camera alignment (ffmpeg) |
| `multicam_window.py` | Synchronized multi-camera player |
| `mcp_tools.py` / `mcp_window.py` / `ogmalab_mcp.py` | External AI assistant access: tools and permissions, consent and settings window, stdio MCP bridge |
| `web_capture.py` / `connector_window.py` / `browser_connector/` | Browser connector: metadata clean-up, pairing window, Chrome/Edge extension |
| `agreement.py` / `agreement_window.py` | Inter-coder agreement measures, coding copies, import and comparison window |
| `anonymize.py` / `anonymize_window.py` | Name detection (spaCy), replacement that keeps code positions, encrypted key, review window |
| `face_blur.py` / `face_window.py` | Face detection (YuNet), blurring (ffmpeg), review window |
| `reports.py` / `report_window.py` | Word, PDF and HTML reports built from the same content |
| `tests/` | Automated tests: `python -m unittest` |
| `workers.py` | Background threads: Ollama, Whisper, Flask server, long computations |
| `quant_data.py` | Dataset model, variable metadata, import/export, transformations |
| `quant_stats.py` | Core statistics, result model, automatic interpretation |
| `quant_advanced.py` | Advanced models (GLM, mixed models, logistic regression, factor analysis, clustering…) |
| `quant_window.py` | Quantitative workspace: data/variable views, menus, dialogs, results viewer |
| `rct_random.py` / `rct_window.py` | Randomization engine (blocks, strata, seed) and Randomization page |
| `rct_stats.py` / `rct_menu.py` | Clinical trial analyses and the Analysis › Clinical trials menu |
| `rct_practice.py` | Fictional practice trials |
| `eeg_core.py` / `eeg_window.py` | EEG processing (MNE) and EEG sub-tab |
| `eye_core.py` / `eye_window.py` | Eye-tracking processing and eye-tracking sub-tab |
| `physio_core.py` / `physio_window.py` | Physiological signals (NeuroKit2) and their sub-tab |
| `multimodal_core.py` / `multimodal_window.py` | Synchronized view of all biosignals with a reference video |
| `tutorial.py` / `tutorial_ui.py` | Lessons, step checks, practice project, learning centre, tutor |
| `i18n.py` | Translation functions (`tr`, `trf`) and language setting |
| `theme.py` | Light / dark / system themes |
| `translations/` | Translation catalogues (`en.json`) |
| `tutorials/` | French lessons and help sheets; `tutorials/en/` for English; `tutorials/media/` for practice audio |

## Adding a language

The French text is the source, and each French string is its own translation key. To add a language:

1. Copy `translations/en.json` to `translations/<code>.json` and translate the values.
2. Add the code and the language name to `LANGUAGES` in `i18n.py`.
3. Create `tutorials/<code>/` with all the lessons and the help files in `aide/`. Keep the same file names and lesson ids. Each `##` heading in the help file must match the translated dialog title.
4. Optionally, add variable names for the practice data to `PRACTICE_VAR_NAMES` in `tutorial.py`, and a recorded testimony `tutorials/media/temoignage_lea_<code>.wav`.

Missing translations fall back to French.

## Privacy

Everything runs locally. Documents, recordings and data never leave your computer, unless you turn on the optional external AI assistant access (MCP) for a project: what the assistant reads is then sent to the AI provider (see [AI-ASSISTANT-ACCESS.md](AI-ASSISTANT-ACCESS.md)). The only other exceptions are the Crossref lookup when you import a PDF or an article with a DOI, the PDF download when you ask the browser connector for an open-access PDF, the check for a new version on GitHub at startup, and the requests to your own local Ollama server.

## How to cite

If OgmaLab helps your research, please cite it in your articles, theses and conference papers. GitHub's **Cite this repository** button (from [`CITATION.cff`](CITATION.cff)) gives the reference in APA and BibTeX formats. For example:

> Cotes-Turpin, C. (2026). *OgmaLab* (Version 1.3.0) [Computer software]. https://github.com/caseycotes-turpin/OgmaLab

If a formal citation doesn't fit, a short acknowledgement in the methods section is welcome, for example: "Analyses were carried out with OgmaLab 1.3.0 (https://github.com/caseycotes-turpin/OgmaLab)."

## License

OgmaLab's source code is released under the [MIT License](LICENSE). Copyright © 2026 Casey Cotes-Turpin.

The Windows build bundles third-party libraries that keep their own licenses, listed in `THIRD-PARTY-NOTICES.txt` inside the download. In particular, PDF import uses [PyMuPDF](https://github.com/pymupdf/PyMuPDF), which is licensed under the GNU AGPL v3.0, the interface uses Qt for Python (PySide6) under the GNU LGPL v3.0, the multi-camera sound alignment and the face blurring run the ffmpeg program (GNU GPL v3.0 build shipped by imageio-ffmpeg) as a separate process, and factor analysis uses [factor_analyzer](https://github.com/EducationalTestingService/factor_analyzer), which is licensed under the GNU GPL v2.0 or later. Name detection uses [spaCy](https://spacy.io) (MIT) with the French model fr_core_news_md (LGPL-LR) and the English model en_core_web_md (MIT); face detection uses the YuNet model (MIT).
