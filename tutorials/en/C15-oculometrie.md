---
id: C15-oculometrie
track: C
order: 15
title: Eye tracking – where do people look in an advert?
duration: 25 min
---

## What an eye tracker measures

An eye tracker films the eyes and computes, 60 to 1,000 times per second, the point on the screen being looked at. The practice project contains a **fictional** recording: a person looks at 16 adverts for a herbal tea, 5 seconds each. In half of the adverts, the face **looks at the product**; in the other half, it **looks at the viewer**.

The study question: does the direction of the face's gaze steer attention towards the product?

:::beginner
The eyes do not sweep the image continuously: they stop (**fixations**, about 250 ms) and then jump (**saccades**). Information is processed only during fixations, so those are what we measure.
:::

:::advanced
The file is in the generic CSV format (`time`, `x`, `y`, `pupil`, `trial`, `condition`) at 120 Hz. The same analyses work on a Tobii export, an EyeLink .asc file or a Pupil Labs export.
:::

## Step: Open the recording
target: tab:Eye tracking
check: eye_loaded

In the left bar, click **🧬 Biosignals**, then the **👁 Eye tracking** sub-tab, and choose **Advertisements (practice, fictional)** in the “Recording” list. Browse the trials with the “Trial” list: the fixations are shown on the advert, numbered in order.

## Step: Check the quality
target: oculo_menus
check: result "Eye tracking – Fixations and saccades"

Menu **Eye-tracking analysis › Fixations and saccades**. In “Results”, look at the share of **lost data** and the **mean fixation duration**.

## Step: Draw the “Price” area
target: oculo_stimulus
check: eye_area Price

Three areas already exist (Face, Slogan, Product). Tick **✏️ Draw an area**, draw a rectangle around the **€4.90** label at the bottom right, leaving a small margin, and name it **Price**. Keep “Areas shared by all trials”.

## Step: Measure the areas
target: oculo_menus
check: result "Eye tracking – Areas of interest (AOI)" Product

Menu **Eye-tracking analysis › Areas of interest (AOI)…**, tick **Send the measures… to the Data View**, then **OK**.

## Step: Heatmap
target: oculo_menus
check: result "Eye tracking – Heatmap"

Menu **Eye-tracking analysis › Heatmap…**, then **OK**. Compare the two adverts.

## Step: Interpret
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”** below the areas of interest. Which area is looked at first? In which condition is the product looked at most?

## Interpret

The face catches the eye first (shortest TTFF): faces attract attention. But when the face **looks at the product**, the viewer spends much less time on the face and more on the product and the price: they follow the direction of gaze (**joint attention**). When the face looks at the viewer, it holds attention on itself.

As with EEG, these tests compare the trials of **a single** person. In a real study, compute the time on the product per participant and per condition (the measures sent to the Data View are there for this), then compare the conditions with a paired t test.

APA template (with **your** values):

> Total fixation time on the product was longer when the face looked at the product (*M* = … ms) than when it looked at the viewer (*M* = … ms), *t*(…) = …, *p* … .

## Quiz

### What does TTFF measure?
- [x] the time before the first look at an area
- [ ] the total time spent on an area
- [ ] the number of returns to an area
> A short TTFF shows that an area catches attention quickly.

### Why leave a margin around an area of interest?
- [ ] to artificially increase fixation time
- [x] because the eye tracker has limited accuracy (0.5 to 1°)
- [ ] because all areas must be the same size
> An area that is too tight loses fixations that were actually on the object.

### Is a heatmap enough to conclude that two adverts differ?
- [ ] yes, if the colours are different
- [x] no, it describes; you need measures per area and a statistical test
- [ ] yes, if it covers more than 10 trials
> Heatmaps hide variability and the order of gaze.
