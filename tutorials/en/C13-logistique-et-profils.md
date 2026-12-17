---
id: C13-logistique-et-profils
track: C
order: 13
title: Logistic regression and profiles
duration: 25 min
---

## Predicting a yes or a no

The variable **consultation** shows whether the student consulted a counselling service (0 = no, 1 = yes). A linear regression is not suited to a two-category variable: **logistic regression** predicts the **probability** of “yes” and expresses each effect as an **odds ratio** (Exp(B)).

- Exp(B) > 1: the predictor increases the probability of “yes”;
- Exp(B) < 1: it decreases it;
- Exp(B) = 1: no effect.

:::beginner
The **odds** are the ratio “probability of yes / probability of no”. An Exp(B) of 1.09 for stress means that each extra point of stress multiplies these odds by 1.09, i.e. +9 %. Over 10 points, the effect compounds: 1.09¹⁰ ≈ 2.4.
:::

:::advanced
Allow about 10 events (the least frequent category) per predictor. The Hosmer-Lemeshow test should be non-significant (good fit). For a variable with more than two categories: multinomial regression; for ordered categories: ordinal regression (check the parallel lines assumption).
:::

## Step: Binary logistic regression
target: quant_menus
check: result "Binary logistic regression" consultation support

Menu **Analyze › Regression › Binary logistic…**

- Dependent variable: **consultation**
- Covariates: **stress_post**, **support**, **sex**; categorical covariates: **sex**
- Keep Hosmer-Lemeshow and the 95 % CIs, then **OK**.

Read the **omnibus test**, **Nagelkerke's R²**, the classification table and the **Exp(B)** values.

## Step: Interpret the odds ratios
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”**. Which factors increase or decrease the probability of consulting?

## Step: Form profiles
target: quant_menus
check: result "K-means cluster analysis" sleep

Cluster analysis looks for **groups of people** who resemble each other, without knowing them in advance.

Menu **Analyze › Classify › K-means cluster…**

- Variables: **stress_post**, **sleep**, **support**
- Number of clusters: **3**; standardisation ticked; tick **Compare 2 to 8 clusters**, then **OK**.

Describe each cluster using the table of centres in Z-scores.

## Interpret

Stress clearly increases the probability of consulting, and social support decreases it: well-supported students seek less professional help at equal stress. Cluster analysis brings out profiles (for example “high stress and short sleep”) that can guide a targeted intervention; it remains descriptive and must be validated with other variables.

APA template (with **your** values):

> A logistic regression predicted consultation, χ²(…, *N* = …) = …, *p* …, Nagelkerke *R*² = … . Stress increased the probability of consulting (OR = …, 95 % CI […], *p* …) and social support decreased it (OR = …, 95 % CI […], *p* …).

## Quiz

### Exp(B) = 0.58 for support means…
- [ ] that 58 % of students consulted
- [x] that each extra point of support reduces the odds of consulting by about 42 %
- [ ] that support has no effect
> 1 − 0.58 = 0.42: the odds drop by 42 % per point.

### When should you prefer ordinal regression to multinomial logistic regression?
- [x] when the categories of the variable to predict are ordered
- [ ] when there are only two categories
- [ ] when the predictors are categorical
> It uses the order and estimates a single effect per predictor.

### In k-means, why standardise the variables?
- [ ] to get more clusters
- [x] so that variables with large units (stress out of 100) do not dominate the distances
- [ ] because it is required for the silhouette
> Without standardisation, stress (0-100) would weigh far more than support (1-5).
