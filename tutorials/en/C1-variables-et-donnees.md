---
id: C1-variables-et-donnees
track: C
order: 1
title: Variables, levels of measurement and data preparation
duration: 15 min
---

## Variables and levels of measurement

A **variable** is a characteristic that varies from one person to another. Its **level of measurement** determines the analyses you can run:

| Level | Definition | Examples (project) | Suitable statistics |
|---|---|---|---|
| Nominal | Unordered categories | sex, programme followed | counts, %, mode, chi-square |
| Ordinal | Ordered categories | support (1 to 5), satisfaction | median, ranks, Spearman |
| Scale | Numbers with equal intervals | age, stress, sleep | mean, standard deviation, t, ANOVA, Pearson |

:::beginner
Tip: if “twice as much” makes sense (8 h of sleep = 2 × 4 h), it is a scale variable. If they are categories coded with numbers (1 = Man, 2 = Woman), it is nominal: the mean of “sex” makes no sense!
:::

:::advanced
Likert scales are ordinal item by item; a composite score (the sum of several items) is often treated as a scale, provided its reliability has been checked (Cronbach's alpha, next phase) and the choice is justified.
:::

## Step: The Variable View
target: quant_tab:variable
check: quant_tab variable

In the **📈 Quantitative** workspace, open the **🧾 Variable View** sub-tab. Each row describes a variable: name, type, label, **values** (labels), **missing** and **measure**.

## Step: Add a value label
target: quant_variables
check: label satisfaction 3

The variable **satisfaction** has no label for the value 3. Double-click its **Values** cell and add `3=Neutral` at the end (separated by a semicolon), then press Enter.

## Step: Spot the missing values
target: quant_tab:data

Open **📋 Data View**. For the variable **age**, the value `999` is declared **missing** (Missing column): it is shown in red and will be excluded from calculations.

:::beginner
Coding a non-response as 999 avoids confusing it with a real value; but you absolutely must declare it as missing, otherwise the mean age would be wrong.
:::

Tick **“Value labels”** at the top to see “Meditation” instead of “2”.

## Step: Compute a new variable
target: quant_menus
check: variable_exists diff_stress

Create the change in stress: menu **Transform › Compute variable…**

- Target variable: `diff_stress`
- Expression: `stress_post - stress_pre`

A negative value will mean that stress **decreased**.

## Interpret

Preparing the data is often the biggest part of the work: checking outliers, declaring missing values, labelling categories and creating scores. Note every transformation (in a memo) so that it is reproducible.

## Quiz

### “Programme followed” (control, meditation, sport) is a…
- [x] nominal variable
- [ ] ordinal variable
- [ ] scale variable
> The categories have no natural order.

### Why declare 999 as a missing value?
- [ ] To show it in bold
- [x] So that it is not included in calculations (e.g. the mean age)
- [ ] Because the software forbids it
> An undeclared missing value distorts every statistic.

### What does a negative value of diff_stress mean?
- [x] Stress decreased after the programme
- [ ] Stress increased
- [ ] The value is missing
> diff_stress = after − before: negative = a decrease.
