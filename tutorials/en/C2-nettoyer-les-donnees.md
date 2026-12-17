---
id: C2-nettoyer-les-donnees
track: C
order: 2
title: Cleaning data and handling missing values
duration: 20 min
---

## Why clean?

A data entry error can distort a whole analysis: an age of 250 years, a category spelled two ways, a non-response code (999) taken for a real value. Before any analysis, systematically check:

1. **impossible** or out-of-range values (minimum and maximum of each variable);
2. **spelling inconsistencies** in text variables (“Master's” and “master's”);
3. **missing values**: how many, where, and why;
4. **extreme values** that are plausible but unusual.

:::beginner
You never correct a value “by feel”: you go back to the source (paper questionnaire, original file) or declare it missing, and note the decision in a memo.
:::

## Missing values

Not all missing values are the same:

- **system-missing**: the cell is empty;
- **user-missing**: a coded value (999, -1) declared as missing in the **Missing** column of the Variable View.

OgmaLab excludes missing values **analysis by analysis**: each test uses all the complete cases for the variables involved.

:::advanced
What matters is the **mechanism**: missing completely at random (MCAR), at random conditional on other variables (MAR) or related to the value itself (MNAR, for example very stressed people who do not answer). Beyond 5 % missing, describe them and compare respondents with non-respondents; multiple imputation is often preferable to deletion.
:::

## Step: Spot a spelling inconsistency
target: quant_menus
check: result "Frequencies" level

Menu **Analyze › Descriptive statistics › Frequencies…**: put **level** in “Variables”, then **OK**.

The table shows **four** categories instead of three: “master's” was entered in lower case for a few people.

## Step: Correct it with Recode
target: quant_menus
check: distinct_values level 3

Menu **Transform › Recode…**

- Source variable: **level**; Target variable: leave empty (recode into the same variable)
- Result type: **String**
- Rules:

```
master's = Master's
ELSE = COPY
```

`ELSE = COPY` keeps the other values as they are. Run Frequencies again to check: only three categories remain.

## Step: Check the minimums and maximums
target: quant_menus
check: result "Descriptives" age

Menu **Analyze › Descriptive statistics › Descriptives…** with **age**, **sleep** and **stress_post**. Is the maximum age plausible? Are the two 999 codes properly excluded (N = 148)?

## Step: Spot extreme values
target: quant_menus
check: result "Explore" sleep

Menu **Analyze › Descriptive statistics › Explore…** with **sleep**. In the boxplot, the isolated points are outliers. Plausible? Keep them, and check later that the results do not depend on them.

## Step: Analyse a subgroup
target: quant_menus
check: filter_active

Menu **Data › Select cases…**: type `group == 2` to keep only the meditation group. The row number of the excluded cases is struck through (they are not deleted) and the status bar shows how many are kept.

When you have finished, go back to all cases: **Data › All cases (turn the filter off)**.

## Interpret

Keep a record of every correction: the variable, the rule, the number of cases affected and the reason. In the article, the Method section summarises these choices (“Three inconsistent entries of study level were harmonised; two ages coded 999 were treated as missing.”).

## Quiz

### A text variable contains “Master's” and “master's”. What happens in the analyses?
- [ ] OgmaLab groups them automatically
- [x] They count as two different categories
- [ ] The analysis refuses to run
> The spelling must be harmonised before analysing.

### An extreme but plausible value should…
- [ ] always be deleted
- [x] be checked, kept if it is correct, and its influence examined
- [ ] be replaced by the mean
> Deleting true values biases the results; document it and test the robustness.

### Selecting cases…
- [ ] permanently deletes the other rows
- [x] temporarily filters the analyses without deleting anything
- [ ] sorts the file
> The filter can be turned off at any time.
