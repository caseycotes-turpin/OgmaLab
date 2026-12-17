---
id: C5-choisir-un-test
track: C
order: 5
title: Choosing the right test
duration: 15 min
---

## Four questions to choose

1. **What are you looking for?** Describe, compare groups, relate two variables, predict.
2. **What is the level of measurement** of the variable studied (dependent)? Nominal, ordinal or scale.
3. **How many groups** or measurements? Two, or three or more.
4. **Are the groups independent** (different people) or **paired** (the same people measured several times)?

Then you check the **assumptions** (normality, homogeneity of variances, sufficient sample sizes).

## The decision table

| Goal | Variable studied | Groups | Parametric test | Nonparametric alternative |
|---|---|---|---|---|
| Compare | Scale | 2 independent | Independent t test | Mann-Whitney |
| Compare | Scale | 2 paired | Paired t test | Wilcoxon |
| Compare | Scale | 3+ independent | One-way ANOVA | Kruskal-Wallis |
| Compare | Scale | 3+ paired | Repeated-measures ANOVA | Friedman |
| Compare | Ordinal | 2 or 3+ | — | Mann-Whitney, Kruskal-Wallis, Wilcoxon, Friedman |
| Associate | Nominal × nominal | — | — | Chi-square (Fisher for small counts) |
| Relate | Scale × scale | — | Pearson | Spearman, Kendall |
| Predict | Scale | — | Linear regression | — |

:::beginner
**Nonparametric** tests work on ranks rather than values. They require fewer assumptions, but they are slightly less powerful when the assumptions of parametric tests are met.
:::

:::advanced
The test is chosen **before** seeing the results, from the question and the study design. Switching tests because the first one is not significant is a form of p-hacking. If the assumptions are doubtful, announce a robust test in advance (Welch, nonparametric tests or bootstrap).
:::

## Step: Use the assistant
target: apprentissage

Click **“🧭 Which test?”** at the top of the panel. Question: *do students in the three programmes have different levels of satisfaction?* (satisfaction: a 1 to 5 scale, **ordinal**). Answer the questions: the assistant should recommend **Kruskal-Wallis**.

## Step: Read the “When should I use this test?” sheet
target: quant_menus
check: help_opened

Open **Analyze › Nonparametric tests › K independent samples (Kruskal-Wallis)…** then click **“❓ When should I use this test?”** at the bottom of the dialog. The sheet summarises the purpose, the assumptions, the alternatives and an APA reporting template.

Every analysis dialog has its own sheet.

## Step: Run the chosen test
target: quant_menus
check: result "Kruskal-Wallis H test" satisfaction

In the same dialog: **satisfaction** in “Test variables”, **group** in “Grouping variable”, keep Dunn ticked, then **OK**. Then read the automatic interpretation.

## Quiz

### Comparing stress (scale) between men and women, normal distributions: which test?
- [x] Independent-samples t test
- [ ] Paired t test
- [ ] Chi-square
> Two independent groups, scale variable, assumptions met.

### Comparing the sleep of the same people before and after the programme, very skewed differences and n = 20: which test?
- [ ] ANOVA
- [x] Wilcoxon
- [ ] Mann-Whitney
> Paired measurements and doubtful t test assumptions.

### Is the programme followed associated with study level (two nominal variables)?
- [ ] Pearson
- [x] Chi-square test of independence
- [ ] Linear regression
> Two nominal variables: crosstab and chi-square.

### Does sleep predict stress, taking initial stress into account?
- [ ] Spearman correlation
- [ ] Kruskal-Wallis
- [x] Multiple linear regression
> Predicting a scale variable from several predictors.
