---
id: C9-tests-non-parametriques
track: C
order: 9
title: Nonparametric tests
duration: 20 min
---

## When the assumptions are not met

**Nonparametric** tests do not assume a normal distribution: they work on the **ranks** of the observations. They are used:

- for **ordinal** variables (Likert scales item by item);
- for **very skewed** scale variables or ones with extreme values, especially with small samples.

| Situation | Parametric | Nonparametric |
|---|---|---|
| 2 independent groups | t test | **Mann-Whitney** |
| 3+ independent groups | ANOVA | **Kruskal-Wallis** (+ Dunn) |
| 2 paired measurements | Paired t test | **Wilcoxon** (or sign test) |
| 3+ repeated measurements | Repeated-measures ANOVA | **Friedman** |

:::beginner
With these tests, you report **medians** (*Mdn*) rather than means, and a suitable effect size: r for Mann-Whitney and Wilcoxon, ε² for Kruskal-Wallis, Kendall's W for Friedman.
:::

:::advanced
Mann-Whitney compares distributions, not strictly medians: it only tests a difference in medians if both distributions have the same shape. When the t test assumptions are met, rank tests are slightly less powerful (relative efficiency of about 95 % for Mann-Whitney under a normal distribution).
:::

## Step: An ordinal variable between two groups
target: quant_menus
check: result "Mann-Whitney U test" satisfaction

Menu **Analyze › Nonparametric tests › 2 independent samples (Mann-Whitney)…**: **satisfaction** in “Test variables”, **sex** as the grouping variable, Group 1 = `1`, Group 2 = `2`.

## Step: Three groups with Kruskal-Wallis
target: quant_menus
check: result "Kruskal-Wallis H test" stress_post

Menu **Analyze › Nonparametric tests › K independent samples (Kruskal-Wallis)…**: **stress_post**, grouping variable **group**, Dunn ticked.

Compare with the ANOVA from the “Comparing groups” lesson: is the conclusion the same?

## Step: Before / after with Wilcoxon
target: quant_menus
check: result "Wilcoxon signed-rank test" stress_pre

Menu **Analyze › Nonparametric tests › 2 related samples…**: **stress_pre** as Variable 1, **stress_post** as Variable 2, **Wilcoxon** test.

## Step: Read the interpretation
target: quant_resultats
check: interpretation_opened

Open **“🔎 Interpret this result”** below the Wilcoxon test: how many people saw their stress go down? What is the effect size r?

## Interpret

When a parametric test and its nonparametric equivalent reach the same conclusion, the result is **robust** to distributional assumptions: you can say so in the article. If they diverge, examine the distributions (extreme values, skewness) before choosing, and say which one you had planned to use.

## Quiz

### Satisfaction on a 1 to 5 scale, two independent groups: which test?
- [x] Mann-Whitney
- [ ] Paired t test
- [ ] Friedman
> Ordinal variable, independent groups.

### After a significant Kruskal-Wallis, you run…
- [ ] a Levene test
- [x] corrected pairwise comparisons (Dunn)
- [ ] a regression
> As after an ANOVA, you locate the differences while controlling Type I error.

### What do you report with a Wilcoxon test?
- [ ] The means and Cohen's d
- [x] The medians, z, p and r
- [ ] R²
> Medians and the effect size r = |z| / √N.
