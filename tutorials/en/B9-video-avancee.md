---
id: B9-video-avancee
track: B
order: 9
title: Advanced video: automatic tracking and multi-camera
duration: 15 min
---

## When video becomes data

Filming a session (a class, a consultation, children playing, a meeting) produces rich data: gestures, movements, gazes, turns of speech. OgmaLab offers four tools to analyse it:

- the **coding timeline** (lesson B7): each theme on its own row, moments and intervals;
- the **synced verbatim** (lesson B7): the transcript scrolls along with the video;
- **automatic tracking** of an object or a person;
- synchronized **multi-camera playback**.

The last two run **offline**: no image leaves your computer.

:::beginner
This lesson is for reading: you need your own videos to try it. The commands are in the **Video** menu (menu bar) and below the player in the **🎬 Multimedia** sub-tab (🗂 Qualitative workspace).
:::

## Track an object or a person

1. Open a video and move playback to a moment where the object is clearly visible.
2. Click **“🎯 Track an object”**, then **draw a box** around the object on the image (click and drag).
3. Name the track, choose the method and the end time, then confirm.

**Methods**: **CSRT** is more accurate and copes better with changes in size; **KCF** is faster. A **tight box** around a contrasted object gives the best results.

During playback, a coloured box follows the object, with a trail of the last two seconds. The track also appears on the timeline and in the list below the player; right-click it to **export it as CSV** or **send it to quantitative data** (time, position, speed, cumulative distance).

## Limits of tracking

A tracker follows **pixels**, not a person: it can get lost during an **occlusion** (someone walks in front), a sudden change of lighting, a very fast movement or when leaving the frame. OgmaLab reports the **percentage of frames** where the object was found: below 80%, check the track by eye or restart tracking after the loss.

Positions are in **image pixels**: a distance in pixels is not a distance in metres. To compare sessions, keep the camera fixed in the same place, or calibrate (measure an object of known size).

:::advanced
Before analysing speeds, look at the “detected” column: rows at 0 are losses, not stops. Light smoothing (a moving average over 5 frames) reduces box jitter; it does not fix a tracking error.
:::

## Several cameras, one clock

With two to four cameras (a wide shot + a close-up, for example), recordings never start at exactly the same moment. **Video › Synchronized multi-camera…**:

1. **➕ New group**: tick the videos; the first one is the **reference** (sound and annotations).
2. **🔊 Align by sound**: OgmaLab compares the cameras' sound and computes each one's **offset**. The “Reliability” column flags a doubtful alignment (below 1.5).
3. Play: a single control drives all the cameras, kept in sync continuously.
4. **🔖 Annotate this moment** creates an annotation on the reference video, at the reference time: it appears on its timeline.

:::beginner
Filming tip: **a clapperboard** (or a hand clap) at the start of the recording, clearly heard by every camera, makes sound alignment very reliable.
:::

If a camera has no sound, set its offset **by hand** (in milliseconds) by spotting the same event in both images.

## Ethics of video analysis

Automatic tracking and multiple viewpoints increase the amount of information about the people filmed. Check that **consent** covers these analyses, store videos on secure media, and publish only blurred images or aggregated data.

## Quiz

### Tracking reports that the object was found in 62% of frames. What should you do?
- [ ] use the speeds as they are
- [x] check the track by eye and restart tracking after the losses (tighter box, CSRT method)
- [ ] switch to the faster KCF method
> Below 80%, losses are frequent: the computed speeds and distances would be misleading.

### Why clap at the start of a multi-camera shoot?
- [ ] to wake up the participants
- [x] to create a sharp sound shared by all cameras, which makes sound alignment reliable
- [ ] so that Whisper recognises the start of the session
> Alignment looks for the offset that makes the cameras' sounds coincide: a brief, loud sound event is ideal.

### Is a distance of 400 px covered by a child in two different videos comparable?
- [ ] yes, always
- [x] only if the camera is in the same place with the same framing (or after calibration)
- [ ] no, never
> Pixels depend on the distance to the camera, the zoom and the resolution.
