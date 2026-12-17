# Help – Randomized clinical trials

Each section has the exact title of the matching dialog box.

## Randomization plan

### What is it for?
Preparing a randomized trial's **allocation list**, then assigning an arm to each participant when they enrol, like REDCap's randomization module. The list is generated once from a recorded **seed**, so it can be reproduced exactly.

### When should I use it?
Before recruiting the first participant. Choose:
- **the arms and the ratio** (usually 1:1; 2:1 if you want more information on the intervention);
- **the method**: simple randomization suits large trials; **permuted blocks** keep the arms balanced at all times, which is better in small trials;
- **variable block sizes** (e.g. 4 and 6), so the team cannot guess the next arm;
- **stratification** on one or two strongly prognostic factors (site, severity). Too many strata leave blocks unfilled and cancel the benefit of the method.

### Watch out for
- **Concealed allocation**: the person recruiting must not know the next arm. Only the person in charge of randomization exports the full list (the export is logged).
- Randomization is **final**: a participant is never randomized twice.
- In a blinded trial, the team only sees the **codes** (A, B). **Unblinding** is reserved for emergencies, with a written reason in the audit log.

### Reading
The left panel summarizes the plan and the slots left per stratum. The **balance report** (Reports menu) counts participants by arm and stratum; with blocks, the gap within a stratum never exceeds half the largest block size.

### Reporting (APA) – example from the practice project
> Participants were allocated 1:1 to the CBT-I app or sleep hygiene advice by computer-generated permuted-block randomization (blocks of 4 or 6), stratified by site (seed recorded). Allocation was concealed until enrolment.

## Sample size

### What is it for?
Working out **how many participants** you need for a good chance (the **power**, often 80 or 90%) of detecting the target effect at the chosen α level.

### When should I use it?
When writing the protocol, before any recruitment. You need to set:
- the **minimal clinically important effect** (difference in means, or expected proportions in each arm);
- the outcome's **variability** (standard deviation, from previous studies);
- α (0.05 two-sided for superiority; 0.025 one-sided for non-inferiority) and the power;
- the expected **dropout** rate and, for a cluster trial, the cluster size and the **ICC**.

### Watch out for
The calculation rests on assumptions: an underestimated standard deviation or an overestimated effect gives a trial that is too small. Vary the assumptions (power curve) and justify them in the protocol (CONSORT, item 7a).

### Reading
The table gives the number to analyse, then the number to **recruit** once dropouts (and the cluster design effect) are taken into account. The curve shows the power reached with other sample sizes.

### Reporting (APA) – example from the practice project
> To detect a 3-point difference on the ISI (SD 6) with 80% power (α = .05, two-sided), 64 participants per arm were needed; allowing for 15% expected dropouts, the recruitment target was 152 participants.

## CONSORT diagram

### What is it for?
Showing the **participants' path**: assessed for eligibility, excluded, randomized, received the allocated intervention, lost to follow-up and analysed in each arm. Most journals require it.

### When should I use it?
For any randomized trial, when writing up the results. Enter the number of people assessed and excluded (from the recruitment log), the arm, the primary outcome (a missing value = lost to follow-up) and, if you have one, an adherence variable (1 = intervention received).

### Watch out for
The numbers must match those of the analyses exactly. Give the reasons for exclusions and losses to follow-up.

### Reading
Losses to follow-up that **differ between arms** are a warning sign: they can bias the comparison. In that case, compare those lost with the others and consider multiple imputation.

### Reporting (APA) – example from the practice project
> Of 240 people assessed, 80 were excluded and 160 randomized (80 per arm). Twelve participants in the control arm and 15 in the CBT-I arm did not provide the primary outcome at 12 weeks (Figure 1).

## Table 1 (baseline characteristics)

### What is it for?
Describing the participants of each arm **at baseline** (age, sex, initial severity…), so readers can judge who the results apply to and whether the arms are comparable.

### When should I use it?
In every randomized trial paper. Choose demographic characteristics and the prognostic factors of the primary outcome.

### Watch out for
- **No p-values**: after randomization, baseline differences are by definition due to chance; a test tells you nothing useful (CONSORT, item 15).
- The **size** of an imbalance is judged with the **standardized difference**; above |0.10|, a prognostic factor deserves adjustment.

### Reading
Mean (SD) for symmetric variables, median [interquartile range] for skewed variables, n (%) for categorical variables.

### Reporting (APA) – example from the practice project
> Baseline characteristics were similar between arms (Table 1); the largest standardized difference was for age (d = −0.17).

## Continuous outcome (ANCOVA)

### What is it for?
Estimating the **intervention effect** on a continuous outcome (a score, a biological measure): the difference in means between arms, with its confidence interval.

### When should I use it?
For the primary outcome of a parallel-group trial. If the outcome was measured **before** the intervention, enter that measure as a covariate: **ANCOVA** is more precise than comparing final means or change scores. Add the randomization stratification factors.

### Watch out for
- **Intention to treat** (main analysis): all randomized participants, in their original arm. The **per-protocol** analysis is only a sensitivity analysis.
- **Missing data**: the complete-case analysis assumes they are missing at random; **multiple imputation** (20 datasets, chained equations) uses the other variables to fill them in and keeps every participant.
- Approximately normal residuals; a linear relation between the baseline measure and the outcome.

### Reading
Read the **adjusted difference** and its CI: the interval gives the effects compatible with the data. The d expresses the effect in standard deviations.

### Reporting (APA) – example from the practice project
> In the intention-to-treat analysis, after adjusting for the baseline score, the ISI score at 12 weeks was 3.75 points lower in the CBT-I arm than in the control arm (95% CI [−5.06, −2.45], *p* < .001, d = −0.65). Results were similar after multiple imputation of the missing data (−3.72 [−5.05, −2.39]).

## Binary outcome (risks)

### What is it for?
Comparing the **frequency of an event** (remission, recovery, relapse, death) between arms, with absolute and relative measures of the effect.

### When should I use it?
When the primary outcome is yes/no. Enter the value that codes the event and whether it is favourable (remission) or unfavourable (relapse): the number needed to treat is then an NNT (benefit) or an NNH (harm).

### Watch out for
- Expected counts of at least 5 per cell for the χ²; otherwise Fisher's exact test is used automatically.
- An adjusted odds ratio (logistic regression) can take prognostic factors into account.

### Reading
- **Risk difference**: absolute gap, in percentage points;
- **Relative risk**: ratio of the risks (2 = twice as frequent);
- **Odds ratio**: close to the RR when the event is rare, larger otherwise;
- **Number needed to treat**: how many people to treat for one more (or one fewer) event.

### Reporting (APA) – example from the practice project
> At 12 weeks, 22 of 65 participants (33.8%) in the CBT-I arm and 10 of 68 (14.7%) in the control arm were in remission (risk difference 19.1%, 95% CI [4.6, 32.9]; RR = 2.30, 95% CI [1.18, 4.48]); about 5 people needed to be treated for one additional remission.

## Survival analysis (Kaplan-Meier, Cox)

### What is it for?
Analysing the **time to an event** (relapse, death, leaving the study) when some participants have incomplete follow-up: we only know they had not had the event by the end of their follow-up (**censoring**).

### When should I use it?
When the outcome is a time and follow-up lengths differ. You need a time variable and an event variable (1 = event, 0 = censored).

### Watch out for
- **Non-informative** censoring: people lost to follow-up must not have a different risk from the others.
- The Cox model assumes **proportional hazards** (the HR stays constant over time); a warning appears if the Schoenfeld residuals vary with time. Crossing curves are another warning sign.

### Reading
The **Kaplan-Meier curves** show the proportion of participants still event-free; the **median** is the time by which half have had the event. The **log-rank** test compares the curves; the Cox **HR** sums up the effect (HR < 1: later or less frequent event).

### Reporting (APA) – example from the practice project
> During follow-up, relapse was less frequent in the CBT-I arm (median 52 weeks vs. 26); log-rank χ²(1) = 10.33, *p* = .001; HR = 0.52, 95% CI [0.34, 0.78].

## Longitudinal follow-up (arm × time)

### What is it for?
Analysing an outcome measured **several times** (at baseline, 6 and 12 weeks) and showing whether its course differs by arm, estimating the difference between arms at each time point.

### When should I use it?
When the protocol includes several visits. The measures must be in wide format (one column per time point, in time order). The linear mixed model keeps participants who missed a visit, unlike repeated-measures ANOVA.

### Watch out for
- Data assumed **missing at random conditional on the observed measures** (MAR).
- The primary outcome (e.g. the difference at 12 weeks) must be chosen before the analysis; the interaction tests the whole profile.

### Reading
The **arm × time** interaction test says whether the courses differ; the table of differences says **when** the gap appears. At baseline, the difference should be close to 0 (randomization).

### Reporting (APA) – example from the practice project
> A linear mixed model showed a significant arm × time interaction, χ²(2) = 35.82, *p* < .001: the difference between arms was −2.41 points at 6 weeks and −3.51 points at 12 weeks (95% CI [−5.15, −1.87]).

## Subgroup analysis

### What is it for?
Examining whether the intervention effect **varies** with a characteristic (sex, site, baseline severity), with a **forest plot**.

### When should I use it?
For a few subgroups **planned in the protocol** and justified. Subgroups found afterwards are hypotheses.

### Watch out for
- The only evidence of heterogeneity is the **interaction test**, not one subgroup being significant and the other not.
- Each additional interaction test increases the risk of a false positive; subgroups have little power.

### Reading
Each row gives the effect in a subgroup with its CI. If the intervals overlap around the overall effect and the interaction is not significant, the overall effect applies to everyone.

### Reporting (APA) – example from the practice project
> The effect of CBT-I did not differ by sex (interaction *p* = .561) or by site (*p* = .830; Figure 2).

## Non-inferiority / equivalence

### What is it for?
Showing that an intervention (cheaper, better tolerated, simpler) **is not less effective** than the reference by more than a set **margin** (non-inferiority), or that it does not differ by more than ± the margin (equivalence).

### When should I use it?
When the aim is not to do better, but no worse. The margin must be set **before the trial** (clinically acceptable loss of efficacy, often a fraction of the reference's known effect).

### Watch out for
- Non-inferiority: one-sided test at the 2.5% level, read on the bound of the **two-sided 95% CI**. Equivalence: two one-sided tests (TOST), read on the **90% CI**.
- Analyse by intention to treat **and** per protocol: the conclusion must hold in both.
- State whether a higher or a lower value of the outcome is better.

### Reading
Non-inferiority is shown if the whole unfavourable side of the interval stays within the margin. If the interval also excludes 0 on the favourable side, superiority can be claimed. A non-significant superiority trial **never** proves equivalence.

### Reporting (APA) – example from the practice project
> With a non-inferiority margin of 2 ISI points, the upper bound of the 95% CI of the difference (−1.49) was below the margin: the CBT-I app was non-inferior to sleep hygiene advice.

## 2×2 crossover trial

### What is it for?
Analysing a trial in which **each participant receives both treatments**, in a random order (sequence AB or BA). Since each person is their own control, far fewer participants are needed.

### When should I use it?
For a **stable** chronic condition and treatments with a **reversible** effect (chronic pain, hypertension). The data are in wide format: sequence, period 1 measure, period 2 measure.

### Watch out for
- A long enough **washout period** between periods, to avoid a **carryover effect**.
- The carryover test has little power (10% level): it does not replace good design.

### Reading
The treatment effect (Hills and Armitage method) is half the difference, between sequences, of the period 1 − period 2 differences. The period effect shows a spontaneous change between periods.

### Reporting (APA) – example from the practice project
> In this 2×2 crossover trial (n = 24), pain was 1.30 points lower with the analgesic than with placebo (95% CI [−1.79, −0.81], *t*(22) = −5.52, *p* < .001); no carryover effect was detected (*p* = .259).

## Cluster randomized trial

### What is it for?
Analysing a trial in which **groups** (schools, clinics, villages) are randomized rather than people, often to avoid contamination between arms.

### When should I use it?
When the randomization arm is assigned to a whole cluster. You need a cluster variable, the arm and the individual outcome.

### Watch out for
- Members of a cluster are alike: the **intracluster correlation (ICC)** inflates the variance through the **design effect**. Ignoring clusters gives falsely small p-values.
- With few clusters (fewer than about fifteen per arm), prefer cautious tests (analysis of cluster means).

### Reading
The table compares three analyses: the **mixed model** (recommended), the analysis of **cluster means** (simple and robust) and ordinary regression (incorrect, shown to illustrate the error). The effective sample size says how many independent people the trial is worth.

### Reporting (APA) – example from the practice project
> Sixteen schools (401 pupils) were randomized. A mixed-model analysis accounting for clustering (ICC = 0.130) showed well-being 6.61 points higher in the programme schools (95% CI [1.92, 11.29], *p* = .006).
