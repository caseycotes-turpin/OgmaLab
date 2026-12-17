---
id: B7-video-et-audio
track: B
order: 7
title: Analysing audio and video
duration: 15 min
---

## Media as data

A recording keeps what a transcript loses: tone, hesitations, silences, gestures, interaction. Two ways of working, often combined:

- **annotate the media directly**: you place coded notes at precise moments (timestamps);
- **transcribe** and then code the text like a written interview.

In OgmaLab, transcription uses **Whisper**, a speech recognition model that runs **on your computer**: the recording is not sent anywhere.

:::beginner
An automatic transcript is never perfect: proper names, technical words, overlapping voices. Always reread it while listening to the recording again.
:::

:::advanced
Choose and describe your **transcription conventions**: full verbatim (hesitations, laughter, timed pauses) for conversation analysis, or “clean” verbatim for thematic analysis. Transcription is already an interpretation: document your choices in a methodological memo.
:::

## Ethics

Voice and face are **identifying** data. Check that consent covers the recording and its analysis, keep the files in a secure location and use only anonymised (transcribed) excerpts in your publications.

## Step: Open the recording
target: arbre
check: media_open

In the Explorer, double-click **“Audio testimony – Léa (fictional).wav”**. The **🎬 Multimedia** tab opens. Click **▶️** to listen (about one minute; the testimony is fictional and read by a synthetic voice).

## Step: Annotate a moment
target: media
check: new_codes 1

When Léa talks about running, pause and click **“🔖 Annotate this moment”**. Choose or type the theme `Coping strategies/Sport`, add a short note (“runs along the canal, clearer head”) and confirm.

The annotation is timestamped and attached to the theme, like a coded passage of text.

## Step: Find an annotation again
target: notes_media

The list below the player gathers the annotations. **Double-click** an annotation: playback jumps to the right moment. In the Explorer, the theme now also contains this audio excerpt.

:::advanced
On a **video**, the **“🖍️ Draw”** button lets you circle an area of the image (a gesture, an object): the drawing is saved with the annotation and shown again at the same moment.
:::

## Step: Transcribe with Whisper
target: arbre
check: document_name Verbatim

In the Explorer, **right-click** the audio testimony and then **“📝 Generate verbatim”**. Transcription runs in the background (one to a few minutes the first time, while the model loads). A new document **“Verbatim – …”** then appears.

If Ollama is running, it adds the speakers' names. If transcription does not start on your computer, click **Skip**.

## Step: Reread and code the transcript
target: editeur

Open the verbatim and compare it with the audio: spot any errors. Then code a passage, for example the flatmates: `Social support/Peers`.

## Quiz

### What does a recording keep that a transcript often loses?
- [ ] The number of words
- [x] Tone, pauses, hesitations and interaction
- [ ] The file name
> Annotating the media directly lets you analyse these dimensions.

### Where does Whisper transcription run in OgmaLab?
- [x] On your computer
- [ ] On an online server
- [ ] In Word
> The data stay local, which makes ethical compliance easier.

### An automatic transcript should be…
- [ ] used as is
- [x] reread while listening to the recording again
- [ ] deleted after coding
> Recognition errors can change the meaning of a passage.
