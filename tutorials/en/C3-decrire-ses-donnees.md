---
id: C3-decrire-ses-donnees
track: C
order: 3
title: Describing your data
duration: 15 min
---

## Descriptive statistics

Before any test, you **describe** the data. Three questions:

- **Where is the centre?** mean (scale), median (ordinal or skewed distribution), mode (nominal).
- **How spread out is it?** standard deviation, range, interquartile range.
- **What is the shape?** skewness, kurtosis, extreme values, normality.

:::beginner
The **standard deviation** tells you how far, on average, values are from the mean. Mean 50 and standard deviation 2: almost everyone is between 46 and 54. Standard deviation 20: the answers are very spread out.
:::

:::advanced
Normality tests (Shapiro-Wilk, Kolmogorov-Smirnov with the Lilliefors correction) are very sensitive to sample size: with a large n, they become significant for negligible departures. Also rely on the Q-Q plot and the skewness indices (|skewness / std. error| > 2 to 3).
:::

## Step: Frequencies of the categorical variables
target: quant_menus
check: result "Frequencies" group

Menu **Analyze › Descriptive statistics › Frequencies…**: put **group** (Programme followed) and **support** in “Variables”, choose the “Bars” chart, then **OK**.

The result appears in **📊 Results**.

## Step: Explore stress by programme
target: quant_menus
check: result "Explore" stress_post

Menu **Analyze › Descriptive statistics › Explore…**:

- Dependent variables: **stress_post**
- Factor: **group**
- Keep the charts and normality tests ticked.

Look at the mean, the median, the standard deviation and the normality tests of each group.

## Step: A histogram
target: quant_menus
check: result "Chart"

Menu **Graphs › Chart builder…**: type **Histogram**, variable **sleep** in “X axis”. Keep the normal curve.

## Interpret

In an article (APA style), descriptives are reported like this:

> In the control group, stress after the programme averaged *M* = … (*SD* = …).

(Fill in **your** values, read from the results, rounded to two decimals.) A descriptive table by group is often easier to read than a list of numbers in the text.

Click **“🎓 Explain with the tutor”** in the Results tab to have a specific result commented on.

## Quiz

### For a very skewed variable (e.g. income), which measure of central tendency is the most representative?
- [ ] The mean
- [x] The median
- [ ] The mode
> The median is not very sensitive to extreme values.

### What does the standard deviation measure?
- [ ] The most frequent value
- [x] The spread of the values around the mean
- [ ] The difference between two groups
> The larger the standard deviation, the more spread out the values.

### With 500 participants, a significant Shapiro-Wilk means…
- [ ] that the data are necessarily unusable
- [x] that you should look at the Q-Q plot: the departure may be negligible
- [ ] that you should delete participants
> With large samples, normality tests detect tiny departures; t and F tests remain robust.
