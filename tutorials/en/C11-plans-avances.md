---
id: C11-plans-avances
track: C
order: 11
title: ANCOVA, repeated measures and mixed model
duration: 30 min
---

## Beyond one-way ANOVA

In the survey, each student was measured **three times**: before the programme (stress_pre), just after (stress_post) and three months later (stress_followup). So the real question is not “do the groups differ afterwards?”, but “**did stress change differently depending on the programme?**”. Three tools answer it:

- **ANCOVA** compares stress afterwards while **controlling for** stress before (groups put “on an equal footing” at the start);
- the **mixed repeated-measures ANOVA** follows the three measurements and tests the **time × programme interaction**;
- the **linear mixed model** does the same on long-format data and tolerates missing measurements.

:::beginner
An **interaction** means that the effect of one variable depends on another: here, that the drop in stress is not the same in the three programmes. In a before/after design with a control group, it is usually the central result.
:::

:::advanced
Without randomisation, ANCOVA adjusts for initial differences but does not make the groups comparable on other unmeasured variables. Sums of squares are Type III, as in SPSS. In repeated measures, sphericity (Mauchly) determines how the univariate tests are read: with a Greenhouse-Geisser ε < .75, use the correction or the multivariate tests.
:::

## Step: An ANCOVA
target: quant_menus
check: result "General linear model – univariate" stress_post stress_pre

Menu **Analyze › General linear model › Univariate (factorial ANOVA, ANCOVA)…**

- Dependent variable: **stress_post**
- Fixed factors: **group**
- Covariates: **stress_pre**
- Keep the estimated marginal means and the profile plot, then **OK**.

Look at the **Homogeneity of regression slopes** table: the group × stress_pre interaction must be non-significant for the ANCOVA to be interpretable.

## Step: The mixed repeated-measures ANOVA
target: quant_menus
check: result "Repeated-measures ANOVA" stress_followup group

Menu **Analyze › General linear model › Repeated measures…**

- Levels of the within-subjects factor, **in order**: **stress_pre**, **stress_post**, **stress_followup**
- Between-subjects factor: **group**
- Tick **Simple effects in each group**, then **OK**.

First read **Mauchly's** test, then the corrected row of the time × programme interaction.

## Step: Switch to long format
target: quant_menus
check: variable_exists score

Menu **Data › Restructure (wide → long)…**

- Variables measured repeatedly: **stress_pre**, **stress_post**, **stress_followup** (in this order)
- Subject identifier: **id**; fixed variables to copy: **group**
- Keep the suggested names (**score** and **time**), then **OK**.

A new dataset of 450 rows opens (150 people × 3 measurements). The original dataset remains available in the **Dataset** list.

## Step: The linear mixed model
target: quant_menus
check: result "Linear mixed model" score

In the long-format dataset, menu **Analyze › Mixed models › Linear…**

- Dependent variable: **score**; subjects: **id**
- Factors: **time** and **group**; **REML** estimation, interactions ticked, then **OK**.

Compare the interaction with the one from the mixed ANOVA, and find the **intraclass correlation**.

## Step: Interpret
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”** below the repeated-measures ANOVA or the mixed model. In which group does stress drop the most? Is the effect maintained at follow-up?

## Interpret

The three analyses tell the same story: stress drops mainly in the **meditation** group, a little in the sport group and hardly at all in the control group. ANCOVA shows it at a single moment; the mixed ANOVA and the mixed model show **the whole trajectory**. The mixed model becomes essential as soon as measurements are missing: the repeated-measures ANOVA would exclude every incomplete person.

APA template (with **your** values):

> A mixed ANOVA (Greenhouse-Geisser correction) showed a time × programme interaction, *F*(…, …) = …, *p* …, η²p = …: stress dropped by … points in the meditation group versus … in the control group.

## Quiz

### Why an ANCOVA with stress_pre as a covariate?
- [ ] to increase the number of groups
- [x] to compare the groups at equal initial stress and reduce error variance
- [ ] because stress_post is not normal
> The covariate adjusts for starting differences and often makes the test more powerful.

### Mauchly's test is significant. What do you do?
- [ ] abandon the analysis
- [x] read the corrected row (Greenhouse-Geisser) or the multivariate tests
- [ ] delete one of the measurements
> The correction reduces the degrees of freedom to compensate for the violation of sphericity.

### What is the main advantage of the linear mixed model?
- [ ] it requires no assumptions
- [ ] it uses the wide format
- [x] it keeps all the available measurements, even when some are missing
> The repeated-measures ANOVA excludes anyone missing a measurement.
