# Analysis help – “When should I use this test?”

Each section has exactly the title of the matching dialog box. The “###” subheadings are free.
This file can be corrected without touching the code.

## Frequencies

### What is it for?
Counting how many times each value appears and giving the percentages. It is the first analysis to run on any variable, to spot entry errors, missing values and rare categories.

### When should I use it?
- **Nominal** variables (sex, programme) and **ordinal** ones (Likert scale).
- For a scale variable, prefer “Descriptives” or a histogram; the “Statistics” of this dialog remain useful (mean, median, quartiles).

### Watch out for
- Read the **valid percent** (without missing values) and say how many values are missing.
- A value without a label or outside the planned scale (e.g. 9 on a 1 to 5 scale) often signals an entry error or a non-response code to declare as missing.

### Reporting (APA) – example from the practice project
> Of 150 participants, 61 (40.7 %) followed the meditation programme.

## Descriptives

### What is it for?
Summarising scale variables: N, minimum, maximum, mean, standard deviation, skewness and kurtosis. The “Z-scores” option standardises the variables (mean 0, standard deviation 1).

### When should I use it?
- **Scale** variables (scores, age, durations).
- To describe the sample in the Method section, and before any parametric test.

### Assumptions
- The mean and standard deviation assume a roughly symmetrical distribution. If skewness exceeds ±1, the **median** and the **interquartile range** (Explore menu) describe the data better.

### Reporting (APA) – example from the practice project
> Stress after the programme averaged *M* = 57.67 (*SD* = 14.65).

## Explore

### What is it for?
Examining the distribution of a variable in detail, optionally by group: median, confidence interval of the mean, trimmed mean, extreme values, **normality tests** (Shapiro-Wilk, Kolmogorov-Smirnov), boxplots, histograms and Q-Q plots.

### When should I use it?
- Before a t test or an ANOVA, to check **normality in each group** (put the grouping variable in “Factor”).
- To spot outliers.

### How to read it
- Shapiro-Wilk *p* < .05: significant departure from normality. With large samples (n > 100), this test detects tiny departures: also look at the Q-Q plot.
- The isolated points of the boxplot are outliers: check them, do not delete them without a reason.

### If the assumptions are not met
Small non-normal samples: nonparametric tests (Mann-Whitney, Kruskal-Wallis, Wilcoxon) or a transformation (logarithm, square root).

### Reporting (APA) – example from the practice project
> Normality of the distributions was checked with the Shapiro-Wilk test (all *p* > .05).

## Crosstabs

### What is it for?
Crossing two categorical variables and testing their **association** with the chi-square test of independence. Cramér's V measures the strength of the association.

### When should I use it?
- Two **nominal or ordinal** variables (e.g. programme × study level).
- Each person counts only once in the table (independent observations).

### Assumptions
- **Expected** counts ≥ 5 in at least 80 % of cells, and none < 1 (see the note below the table).

### If the assumptions are not met
- 2 × 2 table: **Fisher's exact test**.
- Otherwise: merge rare categories.
- Repeated measures on the same people: McNemar (2 related samples) or Cochran's Q.

### Reading
Show the **row %** (or column %) to compare groups of different sizes, and the **adjusted residuals**: beyond ±1.96, the cell contributes to the association.

### Reporting (APA) – example from the practice project
> The association between sex and the programme followed was not significant, χ²(2, *N* = 150) = 0.36, *p* = .837, *V* = .05.

## Means

### What is it for?
Showing the mean, count and standard deviation of a scale variable for each group. The “ANOVA table and eta” option gives a first overall test.

### When should I use it?
For a quick descriptive table by group. For a real test with assumptions and post hoc tests, use “One-way ANOVA” or a t test.

## One-sample t test

### What is it for?
Comparing the mean of a sample with a **reference value** set in advance (published norm, midpoint of a scale, clinical threshold).

### Assumptions
- Scale variable, independent observations.
- Roughly normal distribution (less important beyond 30 observations).

### If the assumptions are not met
Wilcoxon test against a reference median, or a binomial test on a dichotomised variable.

### Reporting (APA) – example from the practice project
> Mean stress (*M* = 57.67, *SD* = 14.65) was significantly higher than the norm of 50, *t*(149) = 6.41, *p* < .001, *d* = 0.52.

## Independent-samples t test

### What is it for?
Comparing the means of **two different groups** (e.g. men and women) on a scale variable.

### Assumptions
- Scale dependent variable; two **independent** groups (each person in only one group).
- Normality in each group (less critical if each group has more than 30 people).
- Homogeneity of variances: checked with **Levene's test**. If it is significant, read the “equal variances not assumed” row (Welch). Many authors recommend Welch by default.

### If the assumptions are not met
**Mann-Whitney** U test (Analyze › Nonparametric tests).

### Reporting (APA) – example from the practice project
> Men (*M* = 58.96, *SD* = 13.75) and women (*M* = 56.39, *SD* = 15.48) did not differ significantly, *t*(148) = 1.07, *p* = .285, *d* = 0.18.

## Paired-samples t test

### What is it for?
Comparing **two measurements taken on the same people**: before / after, two conditions, two raters.

### Assumptions
- Two scale variables measured on the same people (one row per person).
- The **difference** between the two measurements must be roughly normal.

### If the assumptions are not met
**Wilcoxon** signed-rank test (2 related samples).

### Reporting (APA) – example from the practice project
> Stress decreased between the start (*M* = 62.58, *SD* = 11.30) and the end of the programme (*M* = 57.67, *SD* = 14.65), *t*(149) = 6.80, *p* < .001, *d*z = 0.56.

## One-way ANOVA

### What is it for?
Comparing the means of **three or more independent groups** (e.g. control, meditation, sport). With two groups, it is equivalent to the t test.

### Assumptions
- Scale dependent variable; independent groups.
- Normality in each group (robust if the groups are fairly large and of similar sizes).
- Homogeneity of variances (**Levene**). If it is not met: tick **Welch** and the **Games-Howell** post hoc test.

### After a significant F
The ANOVA only says that a difference exists. **Post hoc tests** say which one: **Tukey** (equal variances), **Games-Howell** (unequal variances), **Bonferroni** (few planned comparisons).

### If the assumptions are not met
**Kruskal-Wallis** with Dunn comparisons.

### Reporting (APA) – example from the practice project
> A one-way ANOVA showed an effect of the programme on stress, *F*(2, 147) = 3.17, *p* = .045, η² = .04. Tukey's test indicated lower stress in the meditation group than in the control group (*p* = .043).

## Bivariate correlations

### What is it for?
Measuring the strength and direction of the **relationship between two variables** (from −1 to +1).

### Which coefficient?
- **Pearson**: two scale variables, linear relationship, no marked extreme values.
- **Spearman** or **Kendall's tau-b**: ordinal variables, non-linear monotonic relationship, extreme values or skewed distributions. Kendall suits small samples with many ties better.

### Watch out for
- Always look at the **scatter plot** (Graphs): a zero correlation can hide a curved relationship.
- Correlation is not causation.
- Many correlations tested = risk of false positives; correct (Bonferroni) or state the hypotheses in advance.

### Reporting (APA) – example from the practice project
> Sleep was negatively correlated with stress after the programme, *r*(148) = −.48, *p* < .001.

## Linear regression

### What is it for?
**Predicting** a scale variable from one or more predictors, and estimating the specific contribution of each while controlling for the others.

### Assumptions
- Linear relationship between the predictors and the dependent variable.
- Residuals that are independent (Durbin-Watson between 1.5 and 2.5), normal (histogram, P-P) and of constant variance (ZRESID × ZPRED scatter without a funnel).
- No strong collinearity (VIF < 5, tolerance > 0.2).
- At least 10 to 20 observations per predictor.

### Method
“Enter” (all predictors chosen from theory) is recommended. Stepwise methods exploit the chance features of the sample: keep them for exploration.

### Reporting (APA) – example from the practice project
> The model explained 67 % of the variance in final stress, *F*(3, 146) = 100.53, *p* < .001, *R*² = .67. Initial stress (β = .72, *p* < .001) and sleep (β = −.21, *p* < .001) were significant predictors.

## Chi-square (goodness of fit)

### What is it for?
Testing whether the distribution of **one** categorical variable matches an expected distribution: equal across categories, or known proportions (e.g. population: 50;30;20).

### Assumptions
Expected counts ≥ 5 in each category; independent observations.

### Reporting (APA) – example from the practice project
> The distribution across the three programmes did not differ from an equal distribution, χ²(2, *N* = 150) = 3.72, *p* = .156.

## Binomial test

### What is it for?
Testing whether the proportion of one category in a **dichotomous** variable differs from a reference proportion (0.5 by default). For a scale variable, give a cut point.

### Reporting (APA) – example from the practice project
> The proportion of women (.50) did not differ from .50 (exact binomial test, *p* = 1.00).

## One-sample Kolmogorov-Smirnov

### What is it for?
Testing whether a variable follows a **normal** distribution. Read the **Lilliefors** column: since the parameters are estimated from the data, the classical significance is too optimistic.

### When should I use it?
For small samples, Shapiro-Wilk (Explore menu) is more powerful. For large samples, rely mainly on the Q-Q plot.

## Mann-Whitney (2 independent samples)

### What is it for?
Comparing **two independent groups** using **ranks**: the nonparametric alternative to the independent-samples t test.

### When should I use it?
- **Ordinal** dependent variable (Likert) or **non-normal** scale variable with small groups.
- When there are extreme values.

### Reporting (APA) – example from the practice project
> Stress did not differ between men (*Mdn* = 59.0) and women (*Mdn* = 57.8), *U* = 2576.5, *z* = −0.89, *p* = .375, *r* = .07.

## Kruskal-Wallis (K independent samples)

### What is it for?
Comparing **three or more independent groups** using ranks: the nonparametric alternative to one-way ANOVA. Tick **Dunn** to find out which groups differ (Bonferroni correction).

### Reporting (APA) – example from the practice project
> Stress differed by programme, *H*(2) = 9.00, *p* = .011, ε² = .06. Dunn comparisons indicated lower stress in the meditation group than in the control group (adjusted *p* = .014).

## 2 related samples

### What is it for?
Comparing **two measurements on the same people** without assuming normality.

### Which test?
- **Wilcoxon**: ordinal or non-normal scale measurements (takes into account the direction and size of the changes).
- **Sign**: only the direction of the changes; very few assumptions.
- **McNemar**: two **dichotomous** measurements (yes/no before and after).

### Reporting (APA) – example from the practice project
> Stress decreased between the start (*Mdn* = 62.6) and the end (*Mdn* = 58.4) of the programme, *z* = −6.14, *p* < .001, *r* = .50.

## K related samples

### What is it for?
Comparing **three or more measurements on the same people** (e.g. three time points).

### Which test?
- **Friedman**: ordinal or non-normal scale measurements; Kendall's W as the effect size.
- **Cochran's Q**: **dichotomous** measurements.

### After a significant result
Compare the pairs of measurements with Wilcoxon (or McNemar), correcting the threshold (Bonferroni: .05 / number of pairs).

## Univariate general linear model

### What is it for?
Studying the effect of **one or more factors** (factorial ANOVA, e.g. programme × sex) and, if needed, of **covariates** (ANCOVA, e.g. stress before the programme) on a scale dependent variable. Factorial ANOVA tests each main effect and their **interaction**; ANCOVA compares the groups “at an equal starting level”.

### When should I use it?
- Two or more crossed factors: **factorial ANOVA**.
- A before/after design with a control group: an **ANCOVA** on the after score, controlling for the before score, is often more powerful than comparing the differences.

### Assumptions
- Normality of residuals and homogeneity of variances (**Levene**).
- ANCOVA: linear relationship between the covariate and the dependent variable, and **homogeneous slopes** (the factor × covariate interaction must not be significant; the table is provided automatically).
- Sums of squares are **Type III** (as in SPSS): each effect is tested controlling for all the others.

### Reading
Start with the **interaction**: if it is significant, the effect of one factor depends on the other, and the profile plot shows how. With covariates, read the **estimated marginal means** (adjusted), not the raw means.

### If the assumptions are not met
Unequal variances: interpret p values close to .05 cautiously, or transform the variable. Heterogeneous slopes: do not interpret the ANCOVA; describe the relationship in each group.

### Reporting (APA) – example from the practice project
> An ANCOVA controlling for stress before the programme showed an effect of the programme on stress afterwards, *F*(2, 146) = 4.89, *p* = .009, η²p = .063. Initial stress was strongly related to final stress, *F*(1, 146) = 265.85, *p* < .001, η²p = .645.

## MANOVA

### What is it for?
Comparing groups on **several dependent variables at once** (e.g. stress afterwards and hours of sleep). It takes the correlations between these variables into account and limits the inflation of error risk that comes with multiple ANOVAs.

### When should I use it?
When the dependent variables are conceptually related and moderately correlated. If they are not, separate ANOVAs are enough.

### Assumptions
- Multivariate normality, no multivariate outliers.
- Homogeneity of covariance matrices (**Box's M**; judged at the .001 level because it is very sensitive).
- More observations than dependent variables in each group.

### Reading
**Wilks' Λ** is the most reported statistic; **Pillai's trace** is the most robust if Box's M is significant or if group sizes are unequal. If the multivariate effect is significant, look at the univariate ANOVAs (between-subjects effects table) to see which variables differ.

### Reporting (APA) – example from the practice project
> A MANOVA showed an effect of the programme on the combination of stress afterwards and sleep, Wilks' Λ = 0.937, *F*(4, 292) = 2.43, *p* = .048, η²p = .032.

## Repeated-measures ANOVA

### What is it for?
Comparing the means **of the same person measured several times** (e.g. stress before, after and 3 months later). With a **between-subjects factor** (e.g. programme), it is a **mixed design**: the time × group interaction tells you whether the change differs between groups.

### When should I use it?
Three or more repeated measurements (with two, a paired t test is enough), complete data, one row per person (wide format).

### Assumptions
- Normality of the differences between measurements.
- **Sphericity** (Mauchly's test): if it is violated, read the **Greenhouse-Geisser** row (or Huynh-Feldt if ε > 0.75). The multivariate tests (Pillai, Wilks) do not require sphericity.
- Mixed design: homogeneity of variances (Levene) and covariances (Box's M) across groups.

### After a significant result
Pairwise comparisons (Bonferroni) between measurements; in a mixed design, **simple effects** of time in each group to describe the interaction.

### If the assumptions are not met
Missing data or irregularly spaced measurements: **linear mixed model**. Marked non-normality with a single group: **Friedman**.

### Reporting (APA) – example from the practice project
> A mixed ANOVA (Greenhouse-Geisser correction) showed an effect of time, *F*(1.47, 215.77) = 33.89, *p* < .001, η²p = .187, and a time × programme interaction, *F*(2.94, 215.77) = 8.94, *p* < .001, η²p = .108: stress dropped clearly in the meditation group and very little in the control group.

## Linear mixed model

### What is it for?
Analysing **repeated measures** or **nested data** (pupils in classes, patients in hospitals) by separating the **fixed** effects (what you want to estimate: time, programme) from the **random** effects (differences between subjects or between classes).

### When should I use it?
- Repeated measures with **missing data**: unlike repeated-measures ANOVA, the model keeps all the available measurements.
- Number or timing of measurements differing between people; time treated as a continuous variable.
- Hierarchical data (groups of participants).

### Data format
One row **per measurement** (long format): subject identifier, measurement number, value. If your data have one column per measurement, use **Data › Restructure (wide → long)**.

### Choosing the model
- **Random intercept**: each subject has their own mean level (the most common case).
- **Random slope**: the effect of a covariate (e.g. continuous time) varies from one subject to another.
- **REML** to estimate variances; **ML** to compare models with different fixed effects (AIC, BIC).

### Reading
The Type III tests give the overall effect of each factor; the **intraclass correlation** (ICC) shows the share of variance due to differences between subjects. A random variance close to 0 signals an unnecessary random effect.

### Reporting (APA) – example from the practice project
> A linear mixed model (REML) with a random intercept per participant (450 measurements, 150 participants) showed an effect of measurement time, χ²(2) = 67.78, *p* < .001, and a time × programme interaction, χ²(4) = 35.75, *p* < .001; ICC = .795.

## Restructure the data

### What is it for?
Going from **wide format** (one row per person, one column per measurement: stress_pre, stress_post, stress_followup) to **long format** (one row per person and per measurement), needed for **mixed models** and for some charts.

### How?
1. Put the repeated variables **in chronological order**.
2. Give the subject identifier (otherwise an identifier is created).
3. Add the fixed variables to copy onto each row (group, sex…).
A **new dataset** is created; the original is not changed.

## Partial correlations

### What is it for?
Measuring the relationship between two variables **while removing the influence of one or more control variables** (e.g. stress afterwards and sleep, at equal initial stress).

### When should I use it?
When a third variable could explain all or part of a correlation. Compare the partial correlation with the zero-order correlation: if it drops clearly, the control variable explains part of the relationship.

### Assumptions
Those of Pearson: linear relationships, scale variables, no extreme values.

### Reporting (APA) – example from the practice project
> Controlling for stress before the programme, the partial correlation between stress afterwards and hours of sleep was *r*(147) = −.314, *p* < .001 (simple correlation: −.475).

## Binary logistic regression

### What is it for?
Predicting a **two-category** dependent variable (yes/no, pass/fail) from continuous or categorical predictors. Results are expressed as **odds ratios** (Exp(B)).

### When should I use it?
When the variable to explain is dichotomous (e.g. having consulted a counselling service). For more than two categories: **multinomial**; for ordered categories: **ordinal**.

### Assumptions
- Independent observations; linear relationship between continuous predictors and the logit.
- No strong multicollinearity.
- Sufficient numbers: about **10 events per predictor** in the least frequent category.

### Reading
The **omnibus test** tells you whether the model predicts better than chance; **Nagelkerke's R²** gives an idea of quality; a **non-significant Hosmer-Lemeshow** = good fit. An Exp(B) of 1.09 means that each extra unit multiplies the odds by 1.09 (+9 %); an Exp(B) < 1 reduces them.

### Reporting (APA) – example from the practice project
> A logistic regression predicted consulting a counselling service, χ²(3, *N* = 150) = 50.20, *p* < .001, Nagelkerke *R*² = .382, 75.3 % correctly classified. Stress (OR = 1.09, 95 % CI [1.06, 1.13], *p* < .001) increased the probability of consulting and social support decreased it (OR = 0.58, 95 % CI [0.43, 0.78], *p* < .001).

## Multinomial logistic regression

### What is it for?
Predicting a **nominal variable with more than two categories** (e.g. the programme chosen): each category is compared with a **reference category**.

### When should I use it?
Unordered categorical dependent variable. If the categories are ordered, **ordinal regression** is simpler and more powerful.

### Reading
The **likelihood ratio tests** tell you whether each predictor contributes overall; the parameter estimates table gives the odds ratios for each category compared with the reference.

### Watch out for
Many parameters (one set per category): you need a sufficient sample in each category. Avoid empty cells (categorical predictors × categories).

### Reporting (APA) – example from the practice project
> A multinomial logistic regression (reference: sport) showed that the model predicted the programme followed, χ²(4, *N* = 150) = 9.82, *p* = .044, Nagelkerke *R*² = .072; only stress afterwards contributed, χ²(2) = 9.62, *p* = .008.

## Ordinal regression

### What is it for?
Predicting a variable whose categories are **ordered** (e.g. satisfaction from 1 to 5) without treating it as a continuous scale.

### Assumptions
- **Parallel lines assumption**: the effect of the predictors is the same at each threshold. The test must be **non-significant**; otherwise, consider a multinomial regression.
- No almost-empty categories.

### Reading
A positive coefficient means that higher values of the predictor go with higher categories of the dependent variable. The **thresholds** are the cut points between categories and are rarely interpreted.

### Reporting (APA) – example from the practice project
> An ordinal regression (logit link) predicted satisfaction with studies, χ²(2, *N* = 150) = 39.90, *p* < .001, Nagelkerke *R*² = .245. Social support was positively associated with it (β = 0.69, OR = 1.99, 95 % CI [1.59, 2.50], *p* < .001).

## Reliability analysis

### What is it for?
Checking that the items of a scale (questionnaire) measure **the same thing**: internal consistency with **Cronbach's α** and **McDonald's ω**.

### When should I use it?
Before computing a total or mean score from several items, and for each subscale separately if the questionnaire has several dimensions (see factor analysis).

### Reading
- Benchmarks: α ≥ .70 acceptable, ≥ .80 good, ≥ .90 excellent (beyond .95, items may be redundant).
- A **negative item-total correlation** signals an item worded the other way round: recode it (Transform › Recode, 1 = 5, 2 = 4…) before computing again.
- “Cronbach's alpha if item deleted” shows the items that weaken the scale.

### Reporting (APA) – example from the practice project
> After reversing item 7, the internal consistency of the perceived stress scale was good (Cronbach's α = .845, McDonald's ω = .844, 8 items). Without this reversal, α was only .635.

## Factor analysis

### What is it for?
Discovering the **structure** of a set of variables: how many dimensions (factors) they measure and which items go together. **PCA** (principal components) summarises the data; **exploratory factor analysis** (principal axis, maximum likelihood) looks for common latent factors.

### When should I use it?
Building or checking a questionnaire, reducing a large number of variables. Aim for at least 5 to 10 observations per variable (150 or more).

### Steps
1. **KMO** ≥ .60 and a significant **Bartlett** test: the data are suitable.
2. Number of factors: **parallel analysis** is the most reliable criterion; eigenvalues > 1 (Kaiser) often overestimate.
3. Rotation: **Varimax** (independent factors) or **Oblimin / Promax** (correlated factors, more realistic in the human sciences). With an oblique rotation, read the **pattern matrix**.
4. Name each factor from the items that load strongly on it (≥ .40); spot items that load on several factors.

### Reporting (APA) – example from the practice project
> A principal component analysis with oblimin rotation was run on the 8 perceived stress items (KMO = .860; Bartlett χ²(28) = 442.49, *p* < .001). Parallel analysis retained two components explaining 65.4 % of the variance: a sense of loss of control (items 5 to 8, item 7 reversed) and a sense of being overwhelmed (items 1 to 4), correlated at .47.

## K-means cluster analysis

### What is it for?
Grouping observations into **k** homogeneous **clusters** from several variables (e.g. profiles of stress, sleep and support).

### When should I use it?
Medium to large samples, scale variables, number of clusters roughly known. To explore that number, tick **Compare 2 to 8 clusters** (elbow, silhouette) or run a hierarchical cluster analysis first.

### Watch out for
- **Standardise** the variables if their units differ.
- The solution depends on the choice of k and of the variables: describe the clusters by their **profiles** and check that they make sense.
- The F tests in the ANOVA table are descriptive only.

### Reporting (APA) – example from the practice project
> A k-means cluster analysis (k = 3, standardised variables) on stress afterwards, sleep and social support produced three profiles of 59, 50 and 41 students (mean silhouette = 0.29): low support; high stress and short sleep; high support.

## Hierarchical cluster analysis

### What is it for?
Building a **clustering tree** (dendrogram) by merging the closest observations or clusters step by step; useful for choosing the number of clusters.

### When should I use it?
Small to medium samples (up to a few hundred observations), or to group variables or named cases.

### Choosing the method
**Ward** (the most common, compact clusters of similar sizes); **average linkage** (a compromise); **single linkage** often creates a chaining effect. Standardise variables with different units.

### Reading
Cut the tree where the **agglomeration coefficient makes a big jump**: beyond it, very different clusters are being merged. The solution chosen can serve as a starting point for k-means.

### Reporting (APA) – example from the practice project
> An agglomerative hierarchical cluster analysis (Ward's method, standardised variables) on stress afterwards, sleep and social support for 150 students suggested a two-cluster solution.

## Discriminant analysis

### What is it for?
Finding the combinations of variables that **best distinguish known groups** and **classifying** observations into these groups.

### When should I use it?
Categorical grouping variable, scale predictors. **Logistic regression** (binary or multinomial) requires fewer assumptions and is often preferred for prediction; discriminant analysis remains useful for describing what separates the groups.

### Assumptions
Multivariate normality, homogeneity of covariance matrices (**Box's M**, judged at the .001 level), no multicollinearity, at least 5 observations per variable in the smallest group.

### Reading
**Wilks' Λ** tests the separation; the **structure matrix** names the functions; the **group centroids** show which groups each function contrasts; the **cross-validated** classification rate is the real measure of predictive quality (compare it with chance).

### Reporting (APA) – example from the practice project
> A discriminant analysis on stress afterwards, sleep and stress at follow-up distinguished the programmes, Wilks' Λ = 0.844, χ²(6) = 24.73, *p* < .001, canonical correlation = .394; the function, defined mainly by stress at follow-up, contrasted the meditation group with the control group. The model correctly classified 50.0 % of students (45.3 % cross-validated; chance: 34.2 %).

## Filter the EEG signal

### What is it for?
Removing frequencies that do not come from the brain: **slow drifts** (sweat, electrode movements) with the low cut-off, **fast noise** (muscles, electricity) with the high cut-off.

### Which settings?
- **ERP**: 0.1 – 30 or 40 Hz. A high-pass above 0.5 Hz distorts slow components (P300, N400).
- **Frequency analysis** and **ICA**: 1 – 45 Hz.
- Add a **notch filter** at 50 Hz (Europe) or 60 Hz (the Americas) if a mains peak is still visible.

### Watch out for
Filter before cutting into epochs, and always report the cut-off frequencies.

### Reporting (APA) – example from the practice project
> The signal was filtered between 0.1 and 40 Hz (zero-phase FIR filter), then a 50 Hz notch filter was applied.

## Notch filter

### What is it for?
Removing **mains electricity** noise (50 Hz in Europe, 60 Hz in America) and its harmonics, visible as a narrow peak in the spectrum.

## Bad channels

### What is it for?
Excluding electrodes with a **flat** (poor contact) or **very noisy** signal. To spot them: in the viewer (abnormal trace) and in “Recording information”, which flags suspicious channels. Clicking a channel's name also marks it.

### Next
Interpolate them (Preprocessing › Interpolate) to keep the same number of electrodes, especially before an average reference. Beyond about 10 % bad electrodes, the quality of the recording is questionable.

## Re-reference

### What is it for?
Each EEG voltage is measured relative to a reference electrode. The choice of reference changes the shape of the signals.

### Which choice?
- **Average reference**: the most common with 32 electrodes or more (interpolate bad channels first).
- **Mastoids** (TP9/TP10, M1/M2): classic for some ERPs (N400, P300); use the same reference as the studies you compare yourself with.

## Resample

### What is it for?
Reducing the sampling rate (e.g. from 1,000 to 250 Hz) to speed up calculations. Keep at least three times the highest frequency analysed.

## Independent component analysis

### What is it for?
Separating the signal into independent sources to remove **artefacts** (blinks, eye movements, heartbeat) without discarding the contaminated trials.

### How?
1. Filter first (the decomposition is computed on a copy filtered at 1 Hz) and mark bad channels.
2. Give the **EOG** channel (or Fp1/Fp2 if there is none): components highly correlated with it are suggested for removal.
3. Check in “Results”: a blink component has a **frontal topography** and a time course made of **brief, large peaks**.
4. Confirm the components to remove: an “ICA correction” step is added to the pipeline.

### Watch out for
You need enough data (several minutes). Only remove clearly artefactual components: removing a brain component also removes useful signal.

### Reporting (APA) – example from the practice project
> Ocular artefacts were corrected with independent component analysis (FastICA, 15 components); one component correlated with the EOG (*r* = .99) was removed.

## Event-related potentials (ERP)

### What is it for?
Averaging the trials time-locked to an event (stimulus, response) to reveal the brain response: P1, N1, **P300**, N400…

### Settings
- **Epoch**: e.g. −200 to 800 ms, with a **baseline** over the pre-stimulus period.
- **Rejection**: trials exceeding 100 µV peak to peak (after ICA correction of blinks).
- **Measurement window**: chosen **in advance** from the literature (P300: 250 – 500 ms at Pz), not from your data.

### Reading
Compare the condition curves, the mean amplitude in the window and the topographic map. The test provided compares the trials of **one** participant; for a group, send the amplitudes to the Data View and use a paired t test or a repeated-measures ANOVA.

### Reporting (APA) – example from the practice project
> The mean amplitude between 250 and 500 ms at Pz was larger for targets (*M* = 6.56 µV) than for standard stimuli (*M* = 1.04 µV), *t*(27.8) = 3.10, *p* = .004, *d* = 0.86, consistent with a P300.

## Power by frequency band

### What is it for?
Describing oscillatory activity: what share of the power lies in **delta, theta, alpha, beta, gamma**, and where on the head.

### When should I use it?
Resting recordings (eyes open / closed), comparisons of states or groups, frontal alpha asymmetry. Tick **By condition** to compute the power after each event.

### Reading
**Relative** power (% of total) reduces individual differences in amplitude; **absolute** power (µV²) keeps the physical scale. A dominant posterior alpha around 10 Hz is the sign of wakeful rest. High gamma often signals muscle artefacts.

### Reporting (APA) – example from the practice project
> Spectral power was estimated with Welch's method (2 s windows); relative alpha power (8–13 Hz) was largest over parieto-occipital electrodes, with a peak at 10 Hz.

## Time-frequency

### What is it for?
Seeing how the power of each frequency **changes around an event**: desynchronisation (decrease, ERD) or synchronisation (increase, ERS). Unlike the ERP, it captures induced activity that is not phase-locked.

### Settings
Morlet wavelets; **baseline** correction as a log-ratio or a percentage, otherwise the map mostly shows the background spectrum. Take an epoch wider than the period you interpret (edge effects).

### Reporting (APA) – example from the practice project
> A Morlet wavelet time-frequency analysis (4–30 Hz) at Pz, expressed as a log-ratio relative to baseline, showed alpha-beta desynchronisation after targets.

## Import an eye-tracking recording

### Accepted formats
- **Tobii Pro Lab**: raw data export (TSV) with “Recording timestamp”, “Gaze point X/Y” and, if possible, pupil diameter and “Presented Stimulus name” (one trial per stimulus).
- **EyeLink**: **.asc** file converted with `edf2asc` (keep the samples). `TRIALID` messages split the trials; `!V TRIAL_VAR condition …` gives the condition.
- **Pupil Labs**: `gaze_positions.csv` (Pupil Player, normalised coordinates converted to pixels) or `gaze.csv` (Pupil Cloud / Neon).
- **Generic CSV**: columns `time` (ms), `x`, `y` (pixels, origin at the top left), and optionally `pupil`, `trial`, `condition`.

### Screen geometry
The screen size (pixels and centimetres) and the **eye-to-screen distance** are used to convert pixels into **degrees of visual angle**. Detection thresholds and the recommended area size are expressed in degrees: a wrong distance distorts the fixations.

## Screen geometry

### What is it for?
Converting distances on the screen into degrees of visual angle (1° ≈ the width of a thumb at arm's length). Measure the **visible width** of the image (without the frame) and the distance between the eyes and the screen at the time of recording.

## Fixation detection

### I-VT or I-DT?
- **I-VT (velocity)**: a sample belongs to a fixation if the gaze moves more slowly than the threshold (30 °/s by default, as in Tobii). Recommended from 120 Hz.
- **I-DT (dispersion)**: a fixation is a run of samples that stay within a small area (1° by default) for at least the minimum duration. More robust for slow eye trackers (30 to 60 Hz).

### Minimum duration
60 to 100 ms. Very short fixations are often noise; fixations close in time and space are merged.

### Reporting (APA)
> Fixations were identified with the I-VT algorithm (30 °/s threshold, 60 ms minimum duration).

## Areas of interest (AOI)

### What is it for?
Measuring, for each defined part of a stimulus (face, text, product, price):
- **TTFF** (time to first fixation): the delay before the first look, an index of **attention capture**;
- **first fixation duration**;
- **total fixation time** (dwell time) and **% of trial time**: interest or processing difficulty;
- **number of fixations**, **visits** and **revisits**.

### Good practice
- Define the areas **before** looking at the data, from your hypotheses.
- Leave a **margin** of about 1° around objects (eye-tracker accuracy: 0.5 to 1°).
- Areas can be shared by all trials, specific to a condition or to a trial.

### For a group
The table by condition compares the trials **of one participant**. For a study, send the measures to the Data View, compute the mean per participant, then use a paired t test or a repeated-measures ANOVA.

### Reporting (APA) – example from the practice project
> Total fixation time on the face was longer when the face looked at the viewer (*M* = 1829 ms) than when it looked at the product (*M* = 760 ms), whereas the product was looked at more in the latter case.

## Heatmap

### What is it for?
Showing where the gaze **lingered**, by adding up the fixations weighted by their duration and then smoothing them (1.5° by default). One map per stimulus image.

### Limitations
It is a **description**: it hides the order of gaze, the number of participants and the variability. To compare conditions, use the measures per area of interest.

## Pupillometry

### What is it for?
The pupil dilates with **mental effort**, **emotional arousal** and surprise, with a 0.5 to 2 s delay. You measure the **change** relative to a baseline taken at the start of each trial.

### Settings
- **Baseline**: 200 ms at the start of the trial (subtractive correction).
- **Measurement window**: where the response is expected (500 to 3000 ms by default).
- Blinks are interpolated.

### Precautions
The pupil responds first to **light**: only compare stimuli of the same luminance and contrast, under constant lighting. Never compare absolute sizes between people.

### Reporting (APA)
> Pupil diameter, corrected with a 200 ms baseline, increased more between 500 and 3000 ms in condition A (*M* = … mm) than in condition B (*M* = … mm), *t*(…) = …, *p* … .

## Chart builder

### Which chart?
- **Histogram**: distribution of a scale variable.
- **Boxplot**: median, spread and outliers, ideal for comparing groups.
- **Scatter plot**: relationship between two scale variables (before a correlation or a regression).
- **Bars**: counts of a categorical variable or means by group.
- **Error bars**: means by group with their 95 % confidence interval.
- **Lines**: change across an ordered variable (time).
- **Pie**: parts of a whole, with 5 categories at most.

### Good practice
Axes titled with units, the vertical axis of bars starting at 0, no 3D effects. A chart describes; a test concludes.
