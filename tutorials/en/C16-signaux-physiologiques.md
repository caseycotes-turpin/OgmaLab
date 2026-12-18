---
id: C16-signaux-physiologiques
track: C
order: 16
title: Physiological signals – do the skin and heart react to stress?
duration: 30 min
---

## What these sensors measure

The body reacts to emotions and effort even before we are aware of it. Three signals that are simple to record show this:

- **electrodermal activity (EDA)**, or skin conductance: two electrodes on the fingers or wrist measure the sweat produced by the skin's glands;
- **the heart**, with an ECG (electrodes on the chest) or a PPG (the optical sensor of a watch or wristband);
- **breathing**, with a belt around the chest.

The practice project contains a **fictional** 6-minute session: 2 minutes of **rest**, 3 minutes of **task** during which the person sees 20 images (10 **neutral**, 10 **stressful**), then one minute of **recovery**.

The study question: do stressful images trigger a stronger bodily reaction than neutral images?

:::beginner
Sweat on the hands and fingers is not mainly about heat: it is controlled by the **sympathetic nervous system**, the system of arousal and mobilisation ("fight or flight"). When something surprises, worries or interests us, the skin conducts electricity a little better for a few seconds. This signal does not tell whether the emotion is **positive or negative**: only that the body has been **activated**.
:::

:::advanced
The file is a CSV (`time`, `EDA` in µS, `ECG`, `RESP`, `event`) at 128 Hz. The same analyses work on an Empatica E4 export (folder or .zip), Shimmer (Consensys), BIOPAC (text export from AcqKnowledge) or a BrainVision/EDF/BDF file whose channels are typed `gsr`, `ecg` or `resp`. Processing relies on NeuroKit2 (Makowski et al., 2021).
:::

## Tonic and phasic: the two parts of EDA

The EDA signal splits into two parts:

- the **tonic level** (SCL, *skin conductance level*): the baseline, which rises and falls slowly over tens of seconds. It reflects **general arousal** (fatigue, concentration, lasting stress);
- the **phasic responses** (SCR, *skin conductance responses*): small, fast "bumps". A response **starts 1 to 4 seconds after** the event that triggered it, rises over 1 to 3 seconds, then falls slowly.

Each response is measured by its **amplitude** (in microsiemens, µS): it is only counted if it exceeds a threshold, often **0.01 µS**. There are also **spontaneous** responses, with no event: that is why we only look at those that start within the **latency window**.

:::beginner
Think of the tonic level as the sea level and the phasic responses as the waves. A high tide (high SCL) does not stop you from counting the waves.
:::

:::advanced
OgmaLab separates the two components with a 0.05 Hz high-pass filter, then detects all responses and applies an absolute amplitude threshold (adjustable in Settings › Signals and detection). The mean **magnitude** counts 0 for trials without a response; the mean **amplitude** only covers trials with a response (Boucsein, 2012; Dawson, Schell & Filion, 2017).
:::

## The heart and breathing

From the detected beats, OgmaLab computes the **heart rate** (in beats per minute, bpm) and **heart rate variability** (HRV): the interval between two beats changes all the time, and these small variations are **larger at rest** than under stress. **RMSSD** (in ms) is the simplest HRV index: it drops with stress or mental effort.

Just after a stimulus, the heart may briefly **slow down** (attention is being oriented) or **speed up** (threat, effort). Breathing itself changes the heart rhythm: it speeds up on the in-breath and slows down on the out-breath.

:::advanced
RMSSD and HF power (0.15–0.4 Hz) mainly reflect vagal activity. The LF/HF ratio is **not** a reliable measure of "sympathovagal balance". Frequency-domain indices need at least 2 minutes, 5 minutes being the norm (Task Force, 1996; Laborde, Mosley & Thayer, 2017).
:::

## Step: Open the recording
target: tab:Physiological signals
check: physio_loaded

In the left bar, click **🧬 Biosignals**, then the **💓 Physiological signals** sub-tab, and choose **Stressful images (practice, fictional)** in the "Recording" list. The signal is processed in a few seconds: four curves appear (conductance, tonic level, heart rate, breathing). The small dots on the conductance are the detected responses; the dotted lines are the events.

## Step: Explore the signal
target: physio_evenements
check: none

In the **Events** list on the right, double-click a **stressful** image: the view jumps to that moment. One to three seconds after the dotted line, the conductance rises then falls, and the heart rate speeds up. Do the same with a **neutral** image. Ctrl + wheel to zoom, **↔ Show all** to go back.

## Step: Check the quality
target: physio_menus
check: result "Physiological signals – Overview"

Menu **Physiological analysis › Overview and signal quality**. In "Results", look at the figure: the signal should be neither flat nor broken by sudden jumps. Note the **mean tonic level** and the number of **responses per minute**.

:::beginner
A tonic level between 1 and 20 µS is common. Values close to zero often mean an electrode has come loose; values of several hundred mean the sensor records a **resistance** (kΩ) rather than a conductance: change the unit in Settings › Signals and detection.
:::

## Step: Measure the responses to the images
target: physio_menus
check: result "Physiological signals – Event-related responses" stressful

Menu **Physiological analysis › Event-related responses…**

- Events: select only **neutral** and **stressful** (click the others to deselect them)
- Baseline **1 s**, duration **6 s**, latency window **1 to 4 s**
- Tick **Send the measures… to the Data View**, then **OK**.

## Step: Compare the phases
target: physio_menus
check: result "Physiological signals – Measures by period"

Menu **Physiological analysis › Measures by period…**: split **From one marker to the next**, markers **rest**, **task** and **recovery**, then **OK**. Do the tonic level and heart rate rise during the task? Do they come down during recovery?

## Step: Interpret
target: quant_resultats
check: interpretation_opened

Click **"🔎 Interpret this result"** under the event-related responses. What share of stressful images triggers an electrodermal response? And of neutral images?

## Interpret

Almost every **stressful** image triggers a clear electrodermal response (about 0.5 µS) and a heart rate increase of a few beats per minute; **neutral** images trigger responses less often, and much smaller ones. Over the session, the tonic level and heart rate rise during the task and partly come down during recovery, while RMSSD drops during the task.

As with EEG, these means describe the trials of **a single** person. In a real study, compute the mean magnitude per participant and per condition (the measures sent to the Data View are for this), often transform it with log(1 + x), then compare the conditions with a **paired t-test**.

APA template (with **your** values):

> Skin conductance response magnitude was larger after stressful images (*M* = … µS) than after neutral images (*M* = … µS), *t*(…) = …, *p* … .

## Ethics and precautions

- These signals are **health data** under most legislation: informed consent, secure storage, pseudonymisation. You remain responsible for complying with the laws that apply to your study.
- They do **not** let you read a specific emotion or detect a lie.
- Note the room temperature, time of day, caffeine and medication: they change EDA and the heart.
- Allow 5 to 10 minutes of adaptation before measuring a baseline, and counterbalance the order of conditions across participants.

## Synchronise with a video

If you filmed the session, add the video to the project, then in the Physiological signals sub-tab use **Settings › Link to a project video…**: enter the moment in the video when the recording started. The curves then appear **under the video's coding timeline**, and your annotations become events (🎬 prefix) for event-related or period analyses.

To see **several recordings at once** (for example EEG, gaze and skin conductance from the same session) with the video and its codes, open the **🎛 Synchronized view** sub-tab: choose the reference video, add the recordings, then set each one's offset (or use **⏱ Align on an event…**). Everything plays together, and each source's events are marked on every curve.

:::beginner
To find the offset easily, ask the participant to tap the sensor twice at the start of the session: the gesture is visible on the video and makes a spike in the signal.
:::

## Quiz

### An electrodermal response to a stimulus usually starts…
- [ ] immediately, in less than 0.2 s
- [x] 1 to 4 seconds after the stimulus
- [ ] 10 to 20 seconds after the stimulus
> Sweating depends on a slow nervous command: only responses that start within this latency window are counted.

### What does the tonic level (SCL) reflect?
- [x] general arousal, which changes slowly
- [ ] the response to a specific stimulus
- [ ] the valence (positive or negative) of an emotion
> Phasic responses (SCR) respond to events; the tonic level follows background arousal.

### An RMSSD that drops during a task suggests…
- [ ] better recovery
- [x] more stress or mental effort
- [ ] a beat detection error, for sure
> Beat-to-beat variability decreases when parasympathetic (vagal) activity drops.

### Can you say, from EDA alone, that an image caused fear?
- [ ] yes, if the response is large
- [x] no, EDA shows activation, not a specific emotion
- [ ] yes, if the heart also speeds up
> Surprise, interest or effort produce the same responses: other measures (questionnaires, expressions) are needed to qualify the emotion.
