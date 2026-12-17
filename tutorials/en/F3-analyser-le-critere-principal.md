---
id: F3-analyser-le-critere-principal
track: F
order: 3
title: Analysing a trial's primary outcome
duration: 35 min
---

## Intention to treat

The SLEEP trial is over: 160 participants were randomized (80 per arm). Before any comparison, CONSORT asks you to show the **participant flow** and their **baseline characteristics**.

The main analysis is by **intention to treat** (ITT): each participant is analysed in the arm they were randomized to, **whether or not they followed the intervention**. Removing those who dropped the app would compare groups that are no longer randomized (the most motivated on one side).

For a continuous outcome measured at baseline and at the end, the recommended analysis is **ANCOVA**: the final scores are compared while adjusting for the baseline score.

:::beginner
Adjusting for the baseline score does not “correct” a bias: it removes variability due to starting differences between people, which makes the estimate more **precise** (narrower interval).
:::

:::advanced
Missing data matter: the complete-case analysis is only unbiased if the data are missing completely at random. **Multiple imputation** (chained equations, 20 datasets, pooled with Rubin's rules) only assumes they are missing at random conditional on the observed variables (MAR). Plan it in the analysis plan, with a per-protocol sensitivity analysis.
:::

## Step: Choose the trial data
target: quant_jeu
check: dataset_active SLEEP

In the **📈 Quantitative data** tab, choose the dataset **SLEEP trial – CBT-I app (practice, fictional)** in the “Dataset” list. Browse the variables: **arm**, **isi_baseline**, **isi_wk12**, **remission**, **adherence**.

## Step: The CONSORT diagram
target: quant_menus
check: result "Clinical trials – CONSORT diagram" isi_wk12

Menu **Analysis › Clinical trials › CONSORT diagram…**

- Randomization arm: **arm**; primary outcome: **isi_wk12**; adherence: **adherence**
- People assessed: **240**; excluded: **80**; reason: “ISI < 10 or declined”
- **OK**

How many participants were lost to follow-up in each arm?

## Step: Table 1
target: quant_menus
check: result "Clinical trials – Table 1 (baseline characteristics)" age

Menu **Analysis › Clinical trials › Table 1 (baseline characteristics)…**

- Arm: **arm**; characteristics: **site**, **sex**, **age**, **isi_baseline**; **OK**.

Notice there are no p-values, and read the **Std. difference** column.

## Step: The main analysis (ANCOVA)
target: quant_menus
check: result "Clinical trials – Continuous outcome" isi_baseline

Menu **Analysis › Clinical trials › Continuous outcome (ANCOVA)…**

- Outcome: **isi_wk12**; arm: **arm**; baseline measure: **isi_baseline**; other covariates: **site**
- Population: **Intention to treat**; missing data: **Complete cases**; **OK**.

Compare the **unadjusted** and **adjusted** analyses: which has the narrower interval?

## Step: Deal with missing data
target: quant_menus
check: result "Clinical trials – Continuous outcome" Rubin

Run the same analysis again, choosing **Missing data: Multiple imputation (20 datasets)**. Every randomized participant is now analysed: does the effect change much?

## Step: The binary outcome
target: quant_menus
check: result "Clinical trials – Binary outcome" remission

Menu **Analysis › Clinical trials › Binary outcome (risks)…**

- Outcome: **remission**; arm: **arm**; event value: **1**; the event is **favourable**; **OK**.

Read the risk difference, the relative risk and the **number needed to treat**.

## Step: Interpret the result
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”** below the last result.

## Interpret

The CONSORT diagram shows 27 participants lost to follow-up (12 and 15): moderate losses, similar between arms. Table 1 confirms that randomization produced comparable arms. By intention to treat, the ISI at 12 weeks is about **3.7 points** lower in the CBT-I arm after adjustment; the ANCOVA clearly reduces the standard error compared with the unadjusted comparison. Multiple imputation gives a very similar result, which makes the conclusion robust to missing data. About one participant in three is in remission with CBT-I versus one in seven with the advice: about **5 people** need to be treated for one more remission.

APA template (with **your** values):

> By intention to treat, after adjusting for the baseline score and site, the ISI score at 12 weeks was … points lower in the CBT-I arm (95% CI […], *p* …). Remission occurred in …% of participants in the CBT-I arm and …% in the control arm (risk difference …%, 95% CI […]; NNT = …).

## Quiz

### A participant in the CBT-I arm never opened the app. By intention to treat, they are…
- [ ] removed from the analysis
- [ ] analysed in the control arm
- [x] analysed in the CBT-I arm
> The analysis follows the randomization: this is what keeps the arms comparable.

### Why are there no p-values in Table 1?
- [x] because after randomization, baseline differences are by definition due to chance
- [ ] because the samples are too small
- [ ] because the variables are categorical
> The size of imbalances (standardized differences) is judged, not their significance.

### An NNT of 5 means…
- [ ] that 5% of participants recover
- [x] that 5 people need to be treated to get one more remission than with the reference
- [ ] that the effect is 5 times larger
> NNT = 1 / risk difference (1 / 0.19 ≈ 5).
