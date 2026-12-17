---
id: C7-correlation-et-regression
track: C
order: 7
title: Correlation and linear regression
duration: 25 min
---

## Correlation

The correlation coefficient measures the **strength** and **direction** of the relationship between two variables, from −1 to +1:

- positive: both variables increase together;
- negative: when one increases, the other decreases;
- close to 0: no **linear** relationship (there may be a curved one).

Cohen's benchmarks for |r|: .10 weak; .30 moderate; .50 strong. **Pearson** assumes two scale variables and a linear relationship; **Spearman** works on ranks (ordinal variables, monotonic relationships, extreme values).

:::beginner
Correlation is not causation: sleep and stress may be related because stress disturbs sleep, because lack of sleep increases stress, or because a third factor (workload) acts on both.
:::

## Linear regression

Regression **predicts** a dependent variable (DV) from one or more predictors. It estimates:

- **R²**: the share of the DV's variance explained by the model;
- for each predictor, **B**: how much the DV changes when the predictor increases by one unit, **holding the other predictors constant**;
- **β** (beta): the same effect in standard deviations, to compare predictors with each other.

:::advanced
Assumptions: linearity, independence of residuals (Durbin-Watson close to 2), normality and homoscedasticity of residuals (plots), no strong collinearity (VIF < 5), no overly influential case (Cook's distance). With non-randomised groups, a regression controlling for initial stress (here stress_pre) is a way of approaching the specific effect of a variable, without allowing a causal conclusion.
:::

## Step: Look before computing
target: quant_menus
check: result "Chart"

Menu **Graphs › Chart builder…**: type **Scatter plot**, **sleep** on the “X axis”, **stress_post** on the “Y axis”, fit line ticked.

Is the relationship roughly linear? Are there isolated points?

## Step: The correlations
target: quant_menus
check: result "Correlations" sleep

Menu **Analyze › Correlation › Bivariate…**: **stress_pre**, **stress_post**, **sleep** and **support** in “Variables”, Pearson ticked, then **OK**.

The matrix is symmetrical: read only the half above the diagonal.

## Step: A multiple regression
target: quant_menus
check: result "Linear regression" sleep

Menu **Analyze › Regression › Linear…**

- Dependent variable: **stress_post**
- Independent variables: **stress_pre**, **sleep**, **support**
- Method: **Enter**; keep collinearity and Durbin-Watson; tick the **Histogram of residuals** and **ZRESID × ZPRED** plots.

## Step: Interpret the model
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”** below the regression. Find R², the significant predictors and their direction, then any warnings (collinearity, influential cases).

## Interpret

Compare the simple correlation between sleep and stress with sleep's β in the regression: it is weaker, because part of the relationship goes through initial stress. That is the point of multiple regression: estimating the **specific** contribution of each predictor.

APA template (with **your** values):

> The model explained … % of the variance in stress, *F*(…, …) = …, *p* … . Sleep predicted lower stress (β = …, *p* …), over and above initial stress.

## Quiz

### r = −.48 between sleep and stress means…
- [x] a moderate relationship: more sleep goes with less stress
- [ ] that sleep causes a drop in stress
- [ ] no relationship
> The sign gives the direction; |r| ≈ .5 is a moderate to strong relationship. Causality cannot be established.

### In a multiple regression, a predictor's B shows…
- [ ] the simple correlation with the DV
- [x] the mean change in the DV for +1 unit of the predictor, the others held constant
- [ ] the share of variance explained
> It is a partial effect, “all else being equal”.

### A VIF of 12 signals…
- [ ] an excellent model
- [x] strong collinearity between predictors
- [ ] normal residuals
> The coefficients become unstable; remove or combine predictors.
