---
id: C8-khi-carre
track: C
order: 8
title: Crosstabs and chi-square
duration: 15 min
---

## When both variables are categorical

To find out whether two **nominal** variables (or ordinal ones with few categories) are associated, you build a **crosstab** and apply the **chi-square test of independence**. The test compares the **observed** counts with those you would expect if the variables were **independent**.

- **Cramér's V** measures the strength of the association (0 = none, 1 = perfect).
- **Adjusted residuals** show which cells depart from independence (beyond ±1.96).

:::beginner
Always compare **percentages**, not raw counts: 20 people out of 40 (50 %) and 20 out of 100 (20 %) do not tell the same story.
:::

## Assumptions

- Each person appears in **only one** cell.
- At least 80 % of cells have an **expected** count ≥ 5, and none < 1. Otherwise: **Fisher's** exact test (2 × 2 table) or merge categories.

:::advanced
The chi-square tells you that an association exists, not its shape: read the adjusted residuals and the percentages. For two ordinal variables, add the ordinal measures (gamma, tau-b), which take order into account. For dichotomous repeated measures, use McNemar or Cochran's Q.
:::

## Step: Cross programme and study level
target: quant_menus
check: result "Crosstabs" group level

Menu **Analyze › Descriptive statistics › Crosstabs…**

- Row: **group**; Column: **level**
- Cells: **Observed counts**, **Row %** and **Adjusted residuals**
- Tick **Chi-square** and **Phi, Cramér's V**.

(If you did not follow the “Cleaning data” lesson, “master's” will appear as a separate column: correct it first.)

## Step: Check the assumptions
target: quant_resultats
check: interpretation_opened

Under the “Chi-square tests” table, the note gives the percentage of cells with an expected count < 5. Open **“🔎 Interpret this result”**: the interpretation says whether the test is reliable and reads Cramér's V.

## Step: A goodness-of-fit chi-square
target: quant_menus
check: result "Chi-square test (goodness of fit)" group

Did the three programmes attract as many participants? Menu **Analyze › Nonparametric tests › Chi-square (goodness of fit)…** with **group**, expected values left empty (equal split).

## Interpret

APA template (with **your** values):

> The association between the programme followed and study level was not significant / was significant, χ²(df, *N* = …) = …, *p* = …, *V* = … .

A non-significant association does not prove independence; with few cases per cell, power is low.

## Quiz

### The chi-square test of independence compares…
- [ ] two means
- [x] observed counts with the counts expected under independence
- [ ] two variances
> It deals with frequencies, not means.

### 40 % of cells have an expected count < 5 in a 2 × 2 table. What do you do?
- [ ] Ignore the note
- [x] Report Fisher's exact test
- [ ] Run a t test
> Fisher remains valid with small counts.

### Cramér's V = .05. The association is…
- [x] negligible
- [ ] strong
- [ ] impossible to interpret
> Even if p < .05 with a large sample, the strength of the association remains very weak.
