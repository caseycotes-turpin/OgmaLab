---
id: C6-comparer-des-groupes
track: C
order: 6
title: Comparing groups: t test and ANOVA
duration: 20 min
---

## A reminder before comparing

This lesson applies the logic seen in **“The logic of statistical tests”**: you state H₀ (“the groups have the same mean”), read the *p* value, then always report an **effect size** and, if possible, a **confidence interval**.

- **t test**: two groups; **ANOVA**: three or more groups.
- Both assume a scale variable that is roughly normal in each group and comparable variances (**Levene's** test).

:::beginner
*p* = .03 does not mean “a 3 % chance that H₀ is true”. It means: if the groups were really identical, a difference this large would be seen in only 3 % of samples.
:::

:::advanced
Running many tests inflates the risk of a Type I error: hence post hoc corrections (Tukey, Bonferroni) after an ANOVA rather than a series of t tests.
:::

## Step: Choose the right test
target: apprentissage

Click **“🧭 Which test?”** at the top of this panel and answer: *compare groups* › *scale* › *two* › *independent*. The assistant recommends the **independent-samples t test**. Then close it.

## Step: t test – stress by sex
target: quant_menus
check: result "Independent-samples t test" stress_post sex

Menu **Analyze › Compare means › Independent-samples t test…**

- Test variables: **stress_post**
- Grouping variable: **sex**; Group 1 = `1`, Group 2 = `2`

First read **Levene's test**: if it is significant (*p* < .05), use the “equal variances not assumed” row (Welch).

## Step: ANOVA – stress by programme
target: quant_menus
check: result "One-way ANOVA" stress_post Tukey

Menu **Analyze › Compare means › One-way ANOVA…**

- Dependent variables: **stress_post**; Factor: **group**
- Tick **Welch** and the **Tukey** post hoc test (and **Games-Howell** if Levene is significant).

## Step: Read the automatic interpretation
target: quant_resultats
check: interpretation_opened

In **📊 Results**, click **“🔎 Interpret this result”** below the ANOVA. The reading is produced by rules from the exact values: Levene, F, η², post hoc comparisons and an APA sentence ready to adapt.

To go further, click **“🎓 Ask the tutor”** and ask it a question about this result.

## Interpret

Reading an ANOVA:

1. **Levene**: are the variances homogeneous? If not, read Welch.
2. **F and *p***: is there at least one difference between the groups?
3. **Eta squared**: what share of the variance in stress is explained by the programme? (≈ .01 small, .06 medium, .14 large)
4. **Post hoc**: which groups differ (asterisks)?

APA template (fill in with **your** values):

> A one-way ANOVA showed an effect of the programme on stress, *F*(df₁, df₂) = …, *p* = …, η² = … . Tukey comparisons indicated that … .

:::advanced
This design compares **non-randomised** groups if participants chose their programme: a difference does not prove that the programme **causes** the drop in stress. Controlling for initial stress (ANCOVA with stress_pre as a covariate, next phase) or analysing diff_stress would be more accurate.
:::

## Quiz

### p = .03 means…
- [ ] a 3 % chance that the null hypothesis is true
- [x] a difference this large would be rare (3 %) if H₀ were true
- [ ] the effect is large
> The p value is computed assuming H₀ is true; it says nothing about the size of the effect.

### Levene's test is significant. Which row of the t test do you read?
- [ ] Equal variances assumed
- [x] Equal variances not assumed (Welch)
- [ ] Neither, the test is invalid
> Welch does not assume equal variances.

### Why run post hoc tests after a significant ANOVA?
- [x] To find out which groups differ, while controlling Type I errors
- [ ] To increase the F value
- [ ] To check normality
> The ANOVA says there is a difference; the post hoc test says where it is.
