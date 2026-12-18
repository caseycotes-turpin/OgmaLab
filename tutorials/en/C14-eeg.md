---
id: C14-eeg
track: C
order: 14
title: EEG – cleaning the signal and measuring a P300
duration: 30 min
---

## What EEG measures

The electroencephalogram records, on the surface of the scalp, very small voltages (a few microvolts) produced by the activity of millions of neurons. The practice project contains a **fictional** 4-minute recording: 32 electrodes placed according to the **10-20** system, an **EOG** channel (eye movements), and an “oddball” task in which a **standard** stimulus (80 %) alternates with a rare **target** stimulus (20 %).

Rare, task-relevant stimuli produce a positive wave around 300 ms over the back of the top of the head: the **P300**. That is what you are going to measure.

:::beginner
The raw signal contains many things that do not come from the brain: slow drifts, mains electrical noise, eye blinks (much larger than the EEG) and sometimes a badly placed electrode. **Preprocessing** removes all of this before any measurement.
:::

:::advanced
Each step is recorded in a pipeline replayed from the original file, which is never changed: you can remove the last step at any time. The recommended order here: bad channels → filters → ICA → interpolation → average reference.
:::

## Step: Open the recording
target: tab:EEG
check: eeg_loaded

In the left bar, click **🧬 Biosignals**, then the **🧠 EEG** sub-tab, and choose **Visual oddball (practice, fictional)** in the “Recording” list. Untick **Preprocessed signal** to see the raw signal; scroll through time with the bar at the bottom and through channels with the mouse wheel.

Spot the large peaks on **Fp1**, **Fp2** and **EOG**: these are blinks.

## Step: Mark the bad channel
target: eeg_signal
check: eeg_step bads

One electrode is much noisier than the others (the menu **EEG analysis › Recording information** flags it). Click its name to the left of the trace: it turns **red** and a “Bad channels” step appears on the right.

## Step: Filter
target: eeg_menus
check: eeg_step filter

Menu **Preprocessing › Filter (band-pass)…**: **0.1** to **40** Hz, then **Preprocessing › Notch filter (mains)…** at **50 Hz**. Tick **Preprocessed signal** again: the drifts and the fast noise have gone.

## Step: Correct blinks with ICA
target: eeg_menus
check: eeg_step ica

Menu **Preprocessing › Independent component analysis (ICA)…**: 15 components, **EOG** as the ocular reference channel, then **OK** (about one minute).

Look at the topographies in “Results”: the suggested component is concentrated at the front of the head. Confirm its removal.

## Step: Interpolate and re-reference
target: eeg_menus
check: eeg_step reref

Menu **Preprocessing › Interpolate bad channels**, then **Preprocessing › Re-reference…**: **Average of all electrodes**.

## Step: Measure the P300
target: eeg_menus
check: result "EEG – Event-related potentials (ERP)" Pz

Menu **EEG analysis › Event-related potentials (ERP)…**

- Conditions: **standard** and **target**; electrodes: **Pz** and **Fz**
- Epoch from −0.2 to 0.8 s, baseline ticked, rejection at 100 µV
- Measurement window: **0.25** to **0.50** s; tick **Send the trial-by-trial amplitudes to the Data View**, then **OK**.

## Step: Interpret
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”** below the ERP. Where is the difference between target and standard largest? How many trials were rejected?

## Interpret

At **Pz**, the target curve rises clearly between 250 and 500 ms while the standard curve stays close to zero, and the topographic map shows a centro-parietal maximum: this is a **P300**. Without the ICA correction, many trials would be rejected because of blinks.

The test provided compares the trials of **a single** participant. In a real study, you would measure each participant's mean amplitude and compare the conditions with a paired t test or a repeated-measures ANOVA (Analyze › General linear model). The amplitudes sent to the Data View are there for this.

APA template (with **your** values):

> The signal was filtered between 0.1 and 40 Hz, ocular artefacts were corrected with ICA and the data were re-referenced to the average. The mean amplitude between 250 and 500 ms at Pz was larger for targets (*M* = … µV) than for standards (*M* = … µV), *t*(…) = …, *p* … .

## Quiz

### Why correct blinks with ICA rather than reject the trials?
- [ ] because ICA increases the amplitude of the P300
- [x] to keep the trials while removing the ocular component
- [ ] because rejection is forbidden
> With many blinks, rejection would lose a large share of the trials.

### An ERP measurement window should be chosen…
- [x] in advance, from the literature or a preregistered plan
- [ ] after looking at where the difference is largest
- [ ] at random
> Choosing the window from your own data inflates the risk of false positives.

### What does a positive wave around 300 ms at Pz, larger for rare stimuli, show?
- [ ] a muscle artefact
- [ ] mains noise
- [x] a P300, linked to detecting a rare and relevant event
> The P300 (P3b) is largest over centro-parietal electrodes.
