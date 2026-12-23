---
id: B10-anonymiser
track: B
order: 10
title: Anonymizing a project
duration: 20 min
---

## Anonymize, pseudonymize

Before you share data (with a colleague, a committee, an open archive), you must remove what makes people recognizable. There are two kinds of identifiers:

- **direct identifiers**: name, address, phone, email, face, voice;
- **indirect identifiers**: details that point to someone when put together (“the only midwife in the village”, a date, an accident reported in the newspaper).

Replacing “Camille” with “[Person 1]” while keeping a key is **pseudonymization**: as long as the key exists, the data can be linked back to the person and remain personal information. Your ethics committee and the law that applies to your study say what is required.

:::beginner
The main point: replacing a name is not enough. Always reread the text and ask yourself “would someone who knows this person recognize them?”.
:::

## What OgmaLab does

**File › 🕶 Anonymize the project (copy)…** creates a **new project file**. Your project is never changed. Everything happens on your computer, without the internet.

The copy contains the documents, transcripts, codes, annotations and memos, with the pseudonyms. Codes stay on the same passages. Links to videos and sounds are removed. Quantitative data, biosignals, trials and the bibliography are included only if you tick them, and they are **not checked**.

:::advanced
Detection uses language models (spaCy) for people, places and organizations, and rules for dates, emails and phone numbers. On reference texts, these models find roughly four to five names out of six; a spoken interview, with its nicknames and transcription errors, is harder. That is why the review is not optional.
:::

## Step: Open an interview
target: arbre
check: document_open

Open an interview from the practice project and note two or three elements that could identify the person, directly or indirectly.

## Step: Detect and review
target: editeur

1. Open **File › 🕶 Anonymize the project (copy)…**, then click **“🔍 Find names, places, dates and contact details”**.
2. Go through the list. Untick what identifies nobody (a cited author, for example) and change the pseudonyms if you wish.
3. In **“Review”**, read each document. Select a missed name, then **“➕ Replace the selected text everywhere”**.
4. A first name that is also an ordinary word (“Rose”)? Tick **“Match case”**, or untick a specific occurrence in **“Occurrences”**.

## Step: Create the copy and the key
target: editeur

Click **“Create the anonymized copy…”**. OgmaLab asks for a **password** for the key. Store the key somewhere other than the copy, and never send them together. A forgotten password cannot be recovered.

Then open the copy and reread it one last time before sharing it.

## Faces and voices

**Video › 😶 Blur faces…** finds the faces and creates a **new**, blurred video. Watch all of it: a face seen from the side, in the shade or very small can be missed. To add an area, draw a box on the picture, then choose whether it should follow the movement.

The sound is removed unless you ask to keep it. OgmaLab does not disguise voices: a voice can be enough to recognize someone. In the anonymized copy, open the video and choose the blurred file: the annotations keep their timing.

## Interpret

Good anonymization is a **balance**: remove enough to protect, keep enough for the data to make sense. Record your decisions (what was replaced, why, by whom) in a memo: they are part of your method.

## Quiz

### Is an interview in which every name has been replaced necessarily anonymous?
- [ ] Yes, the name is the only identifying element
- [x] No, indirect details can still point to the person
- [ ] Yes, if the key is protected by a password
> A rare job, a place and a date can be enough together. Protecting the key does not change the content of the text.

### Where should you keep the anonymization key?
- [ ] In the same folder as the anonymized copy
- [x] In a secure place, separate from the copy
- [ ] In the email that comes with the copy
> Putting the key and the copy together amounts to sharing the names.

### Automatic detection found nothing in a document. What should you do?
- [ ] Share it as it is
- [x] Reread it anyway
- [ ] Run the detection again until it finds something
> Detection misses names. Human review is the real check.
