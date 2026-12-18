---
id: F1-planifier-un-essai
track: F
order: 1
title: Planning a randomized trial
duration: 25 min
---

## Why randomize?

A **randomized controlled trial** (RCT) compares an intervention with a reference (placebo, usual care) by drawing lots for each participant's arm. Chance spreads everything that influences the outcome evenly across both arms, **including what is not measured**: the difference observed at the end can then be attributed to the intervention.

In this track, you follow a fictional trial: the **SLEEP trial** compares a **cognitive behavioural therapy for insomnia** (CBT-I) app with simple sleep hygiene advice. The primary outcome is insomnia severity (**ISI**, 0 to 28) after 12 weeks.

Two decisions are made **before** the first participant:

1. **How many** participants are needed? (sample size)
2. **How** will they be allocated? (randomization plan)

:::beginner
**Power** is the probability of detecting the effect if it really exists. With 80% power, one trial in five would miss a real effect: this is why a trial that is too small is a waste, and sometimes an ethical problem.
:::

:::advanced
The target effect should be the **smallest clinically important effect** (for the ISI, about 3 to 6 points), not the hoped-for effect. The standard deviation comes from previous studies; choose a cautious value. The calculation and its assumptions belong in the protocol and the paper (CONSORT 7a).
:::

## Step: Calculate the sample size
target: quant_menus
check: result "Clinical trials – Sample size"

In the left bar, open the **📈 Quantitative** workspace, then the menu **Analyze › Clinical trials › Sample size…**

- Outcome type: **Mean (continuous variable)**; design: **Superiority (two-sided test)**
- Expected difference between means: **3**; standard deviation of the outcome: **6**
- α: **0.05**; power: **0.80**; ratio: **1**; dropout rate: **0.15**
- **OK**

How many participants must be **analysed** per arm? How many must be **recruited**?

## Step: Open the Trials workspace
target: tab:Randomization
check: tab Randomization

In the left bar, click **🎲 Trials**: the **🎲 Randomization** page opens. This is where you prepare the allocation list and randomize participants, as in REDCap's randomization module.

## Step: Create the randomization plan
target: rando_liste
check: rct_trial strata

Click **➕ New trial…** and fill in the plan:

- Name: **SLEEP trial**
- Arms: **Sleep hygiene** (code **A**, ratio 1) and **CBT-I app** (code **B**, ratio 1)
- Method: **Permuted blocks**; block sizes: **4, 6**; tick **Draw each block's size at random**
- Stratification: add the factor **Site** with the levels **A, B, C**
- Keep the proposed seed and the **Blinded trial** option, then **OK**.

The left panel summarizes the plan: note the **seed**, which lets you reproduce the list exactly.

## Interpret

With a 3-point difference and a standard deviation of 6 (effect d = 0.5), you need to analyse **64 participants per arm**; with 15% dropouts, you need to recruit **152**. Halving the target effect would multiply this number by four.

**Permuted blocks** keep the arms a similar size throughout recruitment; **variable block sizes** stop the team from guessing the next arm; **stratification by site** spreads each site's participants evenly. As in REDCap, the list is generated once and stays hidden: this is **allocation concealment**.

APA template (with **your** values):

> To detect a difference of … points (SD …) with …% power (α = …), … participants per arm were needed. Computer-generated 1:1 randomization, in permuted blocks of size …, stratified by …, was used; allocation was concealed.

## Quiz

### Why does randomization allow the difference to be attributed to the intervention?
- [ ] because it makes both arms certainly identical
- [x] because it spreads at random every factor that influences the outcome, even those that are not measured
- [ ] because it increases the sample size
> Chance does not guarantee perfect identity, but the remaining differences are due to chance, which statistical tests take into account.

### What are variable block sizes for?
- [ ] to go faster
- [x] to stop the team from guessing the next participant's arm
- [ ] to increase power
> With fixed blocks of 4, the last arm of each block can be guessed; variable sizes make the sequence unpredictable.

### If you halve the difference you want to detect, the required sample size is…
- [ ] halved
- [ ] doubled
- [x] multiplied by about four
> The sample size varies as the inverse square of the effect.
