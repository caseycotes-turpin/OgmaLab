---
id: F5-autres-plans-d-essai
track: F
order: 5
title: Other trial designs: non-inferiority, crossover, cluster
duration: 30 min
---

## One design, one analysis

Not every trial compares two parallel groups to show superiority:

- **Non-inferiority**: the aim is to show that a simpler or cheaper intervention **is not worse** than the reference by more than a **margin** set in advance.
- **Crossover trial**: each participant receives **both treatments**, in a random order (AB or BA), separated by a washout period. Each person is their own control.
- **Cluster trial**: **groups** (schools, clinics) are randomized. Members of a cluster are alike (**intracluster correlation**), which reduces the information.

:::beginner
For non-inferiority, the lack of a significant difference is not enough: **the whole confidence interval** must stay on the right side of the margin.
:::

:::advanced
Design effect of a cluster trial: 1 + (m − 1) × ICC. With clusters of 25 and an ICC of 0.13, each cluster is worth barely more than 6 independent people. In a crossover trial, the carryover test (sum of both periods) has little power: it is the length of the washout that protects against carryover.
:::

## Step: Test non-inferiority
target: quant_menus
check: result "Clinical trials – Non-inferiority / equivalence" isi_wk12

Keep the **SLEEP trial** dataset. Suppose we only want to show that the app is not worse than the advice. Menu **Analysis › Clinical trials › Non-inferiority / equivalence…**

- Outcome: **isi_wk12**; arm: **arm**; hypothesis: **Non-inferiority**; type: **Mean**
- Control arm: **1**; tested arm: **2**; margin: **2**
- Which value is better? **A lower value** (less insomnia); **OK**.

Where is the interval compared with the margin (dashed line)?

## Step: Analyse a crossover trial
target: quant_jeu
check: result "Clinical trials – 2×2 crossover trial" pain_p1

Choose the dataset **Crossover trial – pain (practice, fictional)**. Menu **Analysis › Clinical trials › 2×2 crossover trial…**

- Sequence: **sequence**; period 1: **pain_p1**; period 2: **pain_p2**
- Value of the “A then B” sequence: **1**; treatment A: **Analgesic**; treatment B: **Placebo**; **OK**.

## Step: Analyse a cluster trial
target: quant_jeu
check: result "Clinical trials – Cluster randomized trial" school

Choose the dataset **Cluster trial – schools (practice, fictional)**. Menu **Analysis › Clinical trials › Cluster randomized trial…**

- Outcome: **wellbeing**; arm: **arm**; cluster: **school**; **OK**.

Compare the mixed model's standard error with that of the regression that ignores schools.

## Interpret

In the SLEEP trial, the interval of the difference stays well within the 2-point margin: non-inferiority is shown, and since it also excludes 0, so is superiority. In the crossover trial, pain drops by about **1.3 points** with the analgesic, with no carryover detected, using only 24 participants. In the cluster trial, the ICC of about 0.13 multiplies the variance by 4: ordinary regression would give a standard error almost half as large as it should be, hence the importance of the mixed model.

APA template (with **your** values):

> With a non-inferiority margin of … points, the upper bound of the 95% CI (…) was below the margin. In the 2×2 crossover trial (n = …), the difference between treatments was … (95% CI […], *t*(…) = …, *p* …). In the cluster trial (… schools, ICC = …), the programme increased well-being by … points (95% CI […], *p* …).

## Quiz

### Does a non-significant superiority trial show that the treatments are equivalent?
- [ ] yes, since p > .05
- [x] no: only an equivalence trial, with a set margin, can show it
- [ ] yes, if the sample is large
> Absence of evidence of a difference is not evidence of absence of a difference.

### When is a crossover trial unsuitable?
- [ ] for stable chronic pain
- [x] for a condition that heals or a treatment with a lasting effect
- [ ] when the sample is small
> The participant must return to their starting state before the second period.

### Why is ignoring clusters a mistake?
- [ ] because the estimated effect is always wrong
- [x] because the standard error is underestimated, which gives p-values that are too small
- [ ] because the model does not converge
> The effect estimate changes little, but the precision is overestimated.
