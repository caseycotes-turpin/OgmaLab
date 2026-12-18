---
id: F6-types-d-essais
track: F
order: 6
title: Knowledge base: types of randomized trials
duration: 20 min
---

## How to read this page

This lesson is a **knowledge base**: no hands-on steps, only landmarks to choose a trial design, know how to analyse it in OgmaLab and which CONSORT extension to follow when reporting it.

For each design: **what it is for**, **when to choose it**, **pitfalls** and **analysis**.

:::beginner
First remember the question each design answers. The rest (calculations, CONSORT extensions) is for when you write the protocol.
:::

## Parallel superiority trial

**What it is for**: showing that an intervention does **better** than a control (placebo, usual care, another treatment). Each participant receives a single arm; this is the reference design.

**When to choose it**: the question is "is it more effective?" and the outcome can be measured once in each person.

**Pitfalls**: a non-significant result does not prove that the arms are equivalent; multiple analyses (secondary outcomes, subgroups) inflate the risk of false positives.

**Analysis in OgmaLab**: Analyze › Clinical trials: continuous outcome (ANCOVA), binary outcome, survival, longitudinal follow-up (lessons F3 and F4). **Reporting**: CONSORT 2025.

## Non-inferiority and equivalence

**What it is for**: showing that a simpler, cheaper or better-tolerated intervention **is not worse** than the reference by more than a **margin** set in advance (non-inferiority), or that it differs in neither direction (equivalence).

**When to choose it**: an effective treatment already exists and making the new treatment more "convenient" justifies a small possible loss of efficacy.

**Pitfalls**: the margin must be justified clinically **and** from the known effect of the reference against placebo; poor adherence brings the arms closer together and wrongly favours non-inferiority, which is why both intention-to-treat and per-protocol analyses are reported.

**Analysis**: Analyze › Clinical trials › Non-inferiority / equivalence (lesson F5). **Reporting**: CONSORT extension for non-inferiority and equivalence trials.

## Crossover trial

**What it is for**: each participant receives **both treatments** in a randomized order, separated by a washout period; each person is their own control, which requires far fewer participants.

**When to choose it**: a **chronic and stable** condition, and a treatment whose effect is **fast and reversible** (chronic pain, hypertension, sleep).

**Pitfalls**: unsuitable if the condition heals or the effect persists (**carryover**); dropouts during the study are costly, since each person counts twice.

**Analysis**: Analyze › Clinical trials › 2×2 crossover trial (lesson F5). **Reporting**: CONSORT extension for crossover trials.

## Cluster trial

**What it is for**: **groups** (schools, clinics, villages) are randomized rather than individuals.

**When to choose it**: the intervention targets the group (staff training, school programme) or would **contaminate** the control arm if individuals from the same place were randomized.

**Pitfalls**: members of a cluster are alike (**ICC**): more participants are needed (design effect 1 + (m − 1) × ICC) and the analysis must account for clusters. With few clusters (fewer than about fifteen per arm), imbalances are common and standard errors are fragile. Recruiting participants after randomization can introduce selection bias.

**Analysis**: Analyze › Clinical trials › Cluster randomized trial, or Linear mixed model (lesson F5). **Reporting**: CONSORT extension for cluster trials.

## Factorial trial

**What it is for**: testing **two (or more) interventions at the same time**. In a 2×2 design, each participant is randomized to A (yes/no) and to B (yes/no): four groups, two questions for the price of one trial.

**When to choose it**: the two interventions act through different mechanisms and little **interaction** is expected.

**Pitfalls**: if there is an interaction (A works less well with B), the main effects become hard to interpret, and power to detect the interaction is low; plan for it in the protocol.

**Analysis**: Univariate general linear model with both factors and their interaction, or logistic regression for a binary outcome. **Reporting**: CONSORT extension for factorial trials.

## Stepped-wedge trial

**What it is for**: all clusters start without the intervention, then **cross over** to it one wave after another, in a randomized order; by the end, all have received it.

**When to choose it**: the intervention will be rolled out everywhere anyway (policy, programme) but cannot be rolled out at once, or withholding it from some clusters seems unacceptable.

**Pitfalls**: the intervention effect is **confounded with time** (seasonal trends, other changes); the analysis must model the period. The trial lasts longer than a standard cluster trial.

**Analysis**: Linear mixed model with cluster as a random effect, and period and exposure to the intervention as fixed effects (long-format data: one row per measurement). **Reporting**: CONSORT extension for stepped-wedge trials.

## Pilot and feasibility trial

**What it is for**: checking that a future trial is **feasible**: recruitment rate, acceptability, adherence, retention, quality of measures, randomization procedures.

**Pitfalls**: a pilot trial is **not** meant to test efficacy; its effect estimate is too imprecise to size a definitive trial. Set **progression criteria** in advance (for example "at least 70% retention").

**Analysis**: mostly descriptive (proportions and confidence intervals); the observed standard deviation can feed the sample size calculation (Analyze › Clinical trials › Sample size). **Reporting**: CONSORT extension for pilot and feasibility trials.

## Pragmatic or explanatory trial

This is not a different design but a **continuum**: an **explanatory** trial tests whether the intervention can work under ideal conditions (selected participants, tightly controlled intervention); a **pragmatic** trial tests whether it works **in routine practice** (broad eligibility, usual clinicians, an outcome that matters to patients).

The **PRECIS-2** tool places a trial on nine domains (eligibility, recruitment, setting, organisation, flexibility of delivery and of adherence, follow-up, primary outcome, analysis). **Reporting**: CONSORT extension for pragmatic trials.

## N-of-1 trial

**What it is for**: a single patient receives the treatment and its alternative several times, in a random order (for example ABBA BAAB), to find out **what works for that person**. Several N-of-1 trials can then be combined.

**When to choose it**: same conditions as a crossover trial (stable condition, fast and reversible effect), with an individual treatment decision.

**Analysis**: comparison of pairs of periods within the patient (paired t test, Wilcoxon); for several patients, a linear mixed model. **Reporting**: CENT (CONSORT extension for N-of-1 trials).

## Adaptive designs, platforms and SMART

- **Adaptive design**: **interim analyses** planned in the protocol allow stopping early (efficacy, futility), re-estimating the sample size or dropping an arm. The rules must be set **before** seeing the data, otherwise the false-positive risk rises. **Reporting**: CONSORT ACE extension.
- **Platform trial**: a master protocol in which arms enter and leave over time against a shared control (common in oncology and during the COVID-19 pandemic).
- **SMART** (sequential multiple assignment randomized trial): participants who do not respond to the first treatment are **randomized again**; this is used to build treatment strategies adapted to response.

These designs require simulations and a statistician from the start; OgmaLab can analyse each stage, but not plan the stopping rules.

:::advanced
In these designs, interim "p values" must be compared with corrected thresholds (O'Brien-Fleming, Pocock, alpha-spending functions); a threshold of 0.05 at each look would give an overall error risk well above 5%.
:::

## Quiz

### A team wants to know whether a school stress-management programme reduces anxiety. The programme is delivered to the whole class. Which design?
- [ ] a crossover trial
- [x] a cluster trial, with the class or school as the unit of randomization
- [ ] an N-of-1 trial
> Randomizing pupils within the same class would expose the control arm to the programme (contamination).

### In a 2×2 factorial trial, what threatens the interpretation of the main effects?
- [ ] the small size of the four groups
- [x] an interaction between the two interventions
- [ ] the fact that each participant receives two treatments
> If A does not have the same effect with or without B, "the effect of A" no longer has a single meaning.

### Why must the analysis of a stepped-wedge trial model the period?
- [x] because the intervention is introduced over time, so its effect is mixed with time trends
- [ ] because the clusters are too small
- [ ] because the outcome is always binary
> Later periods have more exposed clusters: without adjustment, any time trend would look like an effect.

### What is a pilot trial for?
- [ ] estimating the treatment effect precisely
- [x] checking that a definitive trial is feasible (recruitment, retention, procedures)
- [ ] replacing the definitive trial when the effect is large
> The effect estimate from a pilot is too imprecise to draw conclusions or to size the trial.
