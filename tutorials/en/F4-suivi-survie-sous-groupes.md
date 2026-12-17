---
id: F4-suivi-survie-sous-groupes
track: F
order: 4
title: Repeated follow-up, survival and subgroups
duration: 30 min
---

## Beyond the primary outcome

A trial often measures the outcome **several times**, follows participants **until an event** and asks whether the effect is the same **for everyone**. Each question needs a suitable method:

- **Longitudinal follow-up**: a linear mixed model with the **arm × time** interaction uses every available measurement, even from participants who missed a visit.
- **Survival**: when the outcome is a **time** (time to relapse), some participants end their follow-up without the event; they are said to be **censored**. Kaplan-Meier, the log-rank test and the Cox model take this into account.
- **Subgroups**: only the **interaction test** says whether the effect varies; one “significant” subgroup and another “non-significant” one prove nothing.

:::beginner
A **censored** participant did not relapse during their 30 weeks of follow-up: we don't know whether they will relapse later. Excluding them or counting them as “no relapse” would distort the result; survival analysis uses exactly the information available.
:::

:::advanced
The Cox **hazard ratio** (HR) assumes proportional hazards: check that the curves do not cross (a warning appears if the Schoenfeld residuals vary with time). For subgroups, stick to those planned in the protocol and report them all, with their interaction test.
:::

## Step: Repeated follow-up
target: quant_menus
check: result "Clinical trials – Longitudinal follow-up (arm × time)" isi_wk6

Keep the **SLEEP trial** dataset. Menu **Analysis › Clinical trials › Longitudinal follow-up (arm × time)…**

- Repeated measures: **isi_baseline**, **isi_wk6**, **isi_wk12** (in that order); arm: **arm**
- Time point names: `Baseline;6 wk;12 wk`; **OK**.

When does the gap between the arms appear?

## Step: Time to relapse
target: quant_menus
check: result "Clinical trials – Survival analysis" relapse

Menu **Analysis › Clinical trials › Survival analysis (Kaplan-Meier, Cox)…**

- Follow-up time: **weeks_followup**; event: **relapse**; arm: **arm**; event value: **1**; **OK**.

Read the curves, the median times, the log-rank test and the **HR**.

## Step: Read the help on subgroups
target: quant_menus
check: help_opened

Open **Analysis › Clinical trials › Subgroup analysis…** and click **“❓ When should I use this test?”**. Read the “Watch out for” part.

## Step: The subgroup analysis
target: quant_menus
check: result "Clinical trials – Subgroup analysis" sex

In the same dialog:

- Outcome: **isi_wk12**; arm: **arm**; subgroups: **sex**, **site**
- Outcome type: **Mean**; **OK**.

Look at the forest plot and the **Interaction sig.** column.

## Interpret

Both arms start at the same level; the gap appears by 6 weeks (about −2.4 points) and grows at 12 weeks (about −3.5): the arm × time interaction is clearly significant. Relapse happens later with CBT-I: the median relapse-free time goes from about 26 to 52 weeks and the HR is about **0.5** (the instantaneous risk of relapse is halved). Finally, the effect varies neither by sex nor by site: the intervals overlap around the overall effect.

APA template (with **your** values):

> A linear mixed model showed an arm × time interaction (χ²(…) = …, *p* …). Relapse was less frequent in the CBT-I arm (log-rank χ²(1) = …, *p* …; HR = …, 95% CI […]). The effect did not differ by sex (interaction *p* = …) or by site (*p* = …).

## Quiz

### Why prefer the mixed model to repeated-measures ANOVA here?
- [ ] because it is simpler
- [x] because it keeps participants who missed a visit
- [ ] because it always gives smaller p-values
> Repeated-measures ANOVA excludes anyone who is missing a measurement.

### An HR of 0.52 means…
- [x] that at any moment, the risk of relapse is about half as high in the CBT-I arm
- [ ] that 52% of participants relapse
- [ ] that relapse happens 52 weeks later
> The HR compares the instantaneous risks of the event between arms.

### The effect is significant in women but not in men, and the interaction is not significant. You conclude…
- [ ] that the intervention only works in women
- [x] that nothing suggests a different effect by sex
- [ ] that the trial should be repeated in men
> The male subgroup is smaller, so it has less power; only the interaction tests the difference in effect.
