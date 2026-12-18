---
id: F7-randomisation-et-biais
track: F
order: 7
title: Knowledge base: randomization, blinding and risk of bias
duration: 15 min
---

## Randomization methods

- **Simple randomization**: each participant is allocated independently, like a coin toss. Unpredictable, but arm sizes can be unbalanced in small trials (below about 100 participants).
- **Permuted blocks**: within each block (for example 4), the same number of allocations to each arm, in a random order. Arms stay balanced throughout recruitment. **Variable, concealed block sizes** (4 or 6) stop anyone from guessing the next allocation.
- **Stratification**: a block list per stratum (site, sex, severity) guarantees balance on these factors. Keep to a few important factors: with too many strata, many remain half-filled and balance is lost.
- **Minimization**: each new participant is assigned, with a high probability, to the arm that most reduces imbalance across several factors. Useful with many prognostic factors; keep an element of chance so it stays unpredictable.
- **Response-adaptive randomization**: the allocation probability leans toward the arm that seems best; reserved for adaptive designs planned with a statistician.

OgmaLab offers simple randomization and permuted blocks, stratified or not (**🎲 Trials** workspace, lessons F1 and F2).

:::advanced
Adjust the analysis for the stratification or minimization factors (for example as ANCOVA covariates): randomization balanced them on purpose, and ignoring them gives standard errors that are too large.
:::

## Allocation concealment

**Allocation concealment** prevents the person recruiting from knowing the **next** arm before enrolment. Without it, a recruiter can, even unintentionally, enrol or delay some patients depending on the upcoming arm: this is selection bias, and it distorts the comparison from the start.

Safe methods: **central** randomization (telephone or web service, like OgmaLab's Trials workspace, which reveals the arm only once the participant is enrolled); failing that, opaque, sealed, numbered envelopes.

Do not confuse this with **blinding**, which happens **after** randomization.

## Blinding (masking)

Blinding means hiding the assigned arm from certain people during the trial:

- **participants** (expectations change responses, especially for subjective outcomes);
- **care providers** (they could treat the two arms differently);
- **outcome assessors** (their judgement could be influenced);
- **analysts** (analysis choices steered by the result).

Rather than "single" or "double blind", which are ambiguous, state **who** was blinded. When blinding participants is impossible (psychotherapy, surgery, exercise), the **assessor** can almost always stay blinded.

Emergency **unblinding** must remain possible and be logged (lesson F2: audit log).

## Risk of bias (RoB 2)

Cochrane's **RoB 2** tool assesses a randomized trial on five domains:

1. the **randomization process** (random sequence, concealment, baseline imbalances);
2. **deviations from intended interventions** (blinding, co-interventions, adherence);
3. **missing outcome data**;
4. **measurement of the outcome** (blinded assessor, same measurement in both arms);
5. **selection of the reported result** (were the outcome and analysis announced in advance?).

Each domain is judged "low risk", "some concerns" or "high risk". Designing the trial with these five domains in mind is the best way to avoid an unfavourable judgement in a systematic review.

:::beginner
Memory aid: **before** enrolment, conceal the allocation; **after** enrolment, maintain blinding; **at the end**, analyse everyone in their arm (intention to treat) and report the announced outcome.
:::

## Quiz

### Which method keeps the arms balanced throughout recruitment?
- [ ] simple randomization
- [x] permuted blocks
- [ ] response-adaptive randomization
> Each complete block contains the same number of allocations in each arm.

### A recruiter knows the next allocation and delays enrolling a very ill patient. What is the problem?
- [x] a failure of allocation concealment, leading to selection bias
- [ ] a failure of assessor blinding
- [ ] a missing-data problem
> Concealment protects the sequence **before** enrolment; blinding comes afterwards.

### In a psychotherapy trial, who can almost always stay blinded?
- [ ] the participant
- [ ] the therapist
- [x] the person assessing the outcome
> Having the outcome assessed by someone unaware of the arm limits measurement bias.

### What does domain 5 of RoB 2 judge?
- [ ] the quality of randomization
- [x] the selection of the reported result among several possible outcomes or analyses
- [ ] dropouts
> Hence the importance of registering the trial and its analysis plan before seeing the data.
