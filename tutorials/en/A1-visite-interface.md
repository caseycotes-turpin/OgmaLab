---
id: A1-visite-interface
track: A
order: 1
title: Guided tour of the interface
duration: 5 min
---

## Welcome to OgmaLab

OgmaLab brings together in **a single window** everything you need to analyse research data:

- **documents** (interviews, field notes, articles in .docx, .pdf or .txt) that you code;
- **media** (video, audio) that you annotate and transcribe;
- **numeric data** (questionnaires, measurements) that you analyse statistically;
- a **bibliography** and a **research journal** (memos).

Everything is stored in a single `.qntq` project file, saved automatically.

:::beginner
Don't worry: each area will be highlighted in **orange** when we talk about it. You can click anywhere, nothing will be damaged: you are working on a practice project.
:::

:::advanced
The `.qntq` file is a self-contained SQLite database: it can be copied, archived and shared like any other file, which makes traceability (audit trail) and sharing with a co-researcher easier.
:::

## Step: The Project explorer
target: arbre

On the left, just next to the workspace bar, the **Project explorer** lists your **documents** and the **themes** (codes) you create.

- **Double-click** a document to open it.
- Themes are organised in a hierarchy (e.g. `Strategies/Sport`): you can move them by drag and drop.

## Step: The workspaces
target: onglets

On the far left, the **workspace bar** groups the main tasks. Each workspace has its own row of **sub-tabs** at the top:

- **🗂 Qualitative**: *Text* (read and code documents), *Multimedia* (watch, annotate and draw on videos), *Queries* and *Visualizations* (query and cross-reference your codes);
- **📈 Quantitative**: enter, import and analyse numeric data;
- **🧬 Biosignals**: EEG, eye tracking, physiological signals and a synchronized view that plays them together with a video;
- **🎲 Trials**: prepare and run the randomization of a clinical trial;
- **📚 Bibliography**: manage your references (APA, IEEE).

Not using everything? **View › Project workspaces** hides the ones this project doesn't need (nothing is deleted, and you can show them again at any time).

## Step: Find a tool
target: recherche

The **🔍 Search** button at the top of the bar (or **Ctrl+P**) finds any command, page or lesson: type “ICA”, “chi-square” or “import”, then **Enter**. OgmaLab opens the right workspace and runs the command.

All the keyboard shortcuts (code with **Ctrl+1 … 9**, play with **Space**, switch workspace with **Ctrl+Shift+1 … 5**…) are listed in **Help › ⌨️ Keyboard shortcuts** (**Ctrl+/**).

## Step: The research journal
target: memos

On the right, the **Journal (Memos)** is where you note your ideas, decisions and doubts as the analysis goes on. It is an essential methodological tool: it keeps a record of your reasoning.

## Step: Quantitative data
target: tab:Quantitative
check: tab Quantitative

In the left bar, click **📈 Quantitative**. You will find the **Data View**, the **Variable View**, the **Results**, and the **Analyze** and **Graphs** menus.

## Step: The Learning centre and the tutor
target: tuteur

You are here: the **Learning centre** contains the lessons. At the bottom, the **tutor** (a local AI model, Ollama) answers your questions, taking into account what is shown on the screen.

Try for example: “What is the difference between qualitative and quantitative analysis?”

You can reopen the Learning centre at any time with **F1** or the **Help** menu.

## Quiz

### Where is all the data of a project stored?
- [ ] In one folder per file type
- [x] In a single .qntq file
- [ ] On an online server
> The project is a single file, saved automatically, that you can copy or archive.

### What is the Journal (Memos) for?
- [ ] Storing the imported files
- [x] Keeping a record of your ideas and analysis decisions
- [ ] Exporting the bibliography
> Memos document your reasoning: they support the rigour and reflexivity of the analysis.
