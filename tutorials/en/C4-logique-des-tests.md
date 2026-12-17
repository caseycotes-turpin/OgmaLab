---
id: C4-logique-des-tests
track: C
order: 4
title: The logic of statistical tests
duration: 20 min
---

## From sample to population

We study a **sample** (150 students) to draw conclusions about a **population** (all comparable students). Two different samples would not give exactly the same figures: this is **sampling variability**. A statistical test tells you whether the observed difference exceeds what this variability alone can produce.

## Hypotheses, p value and α threshold

1. You state a **null hypothesis** H₀ (no effect, no difference) and an **alternative hypothesis** H₁.
2. You compute a test statistic (t, F, χ²…) and then the **p value**: the probability of obtaining a difference at least as large **if H₀ were true**.
3. If *p* < α (often .05), you reject H₀; otherwise, you cannot reject it.

:::beginner
“Not rejecting H₀” does not mean “proving there is no effect”: the effect may exist but be too small to be detected with this sample.
:::

## Two possible errors

| | H₀ true in reality | H₀ false in reality |
|---|---|---|
| H₀ is rejected | **Type I error** (false positive), risk α | Correct decision (power) |
| H₀ is not rejected | Correct decision | **Type II error** (false negative), risk β |

**Power** (1 − β) is the probability of detecting an effect that exists. It increases with the size of the effect and the size of the sample; .80 is a common target.

## Effect size and confidence interval

The p value tells you whether an effect is **detectable**, not whether it is **important**. With 10,000 participants, a tiny difference becomes significant. So you always report:

- an **effect size** (Cohen's d, r, η²), with conventional benchmarks (Cohen, 1988): d = 0.2 small, 0.5 medium, 0.8 large;
- a 95 % **confidence interval**: the set of plausible values of the effect in the population.

:::advanced
A 95 % CI that does not contain the null value corresponds to *p* < .05 two-sided. To plan a study, an **a priori power analysis** sets the sample size from the expected effect (G*Power, or R's pwr package). Avoid one-sided tests decided after the fact, “p-hacking” (running analyses until p < .05) and HARKing (forming the hypothesis after seeing the results): preregistration prevents them.
:::

## Step: Test a mean against a norm
target: quant_menus
check: result "One-sample t test" stress_post

Suppose a national study reports a mean stress of **50** among students. Is our sample more stressed?

Menu **Analyze › Compare means › One-sample t test…**: **stress_post** in “Test variables”, test value **50**, then **OK**.

## Step: Read the automatic interpretation
target: quant_resultats
check: interpretation_opened

In **📊 Results**, click **“🔎 Interpret this result”** below the test. Find the *p* value, Cohen's *d* and the confidence interval of the difference.

## Step: A hypothesis close to reality
target: quant_menus
check: result "One-sample t test" 57

Run the same test again with the test value **57**, very close to the observed mean. Compare: the *p* value is now large and the confidence interval of the difference **contains 0**.

## Interpret

Both tests use the same data; only the hypothesis changes. With 50, the difference is large, the *p* value very small and the effect large. With 57, the difference is tiny: you cannot conclude that the mean differs from 57, which does not prove that it is exactly 57.

## Quiz

### The p value is…
- [ ] the probability that H₀ is true
- [x] the probability of observing a difference at least as large if H₀ were true
- [ ] the size of the effect
> It is a probability conditional on H₀, not a probability of H₀.

### A Type II error means…
- [ ] rejecting H₀ when it is true
- [x] failing to detect an effect that exists
- [ ] using the wrong test
> The β risk decreases as power increases.

### With a very large sample, a significant result…
- [ ] is necessarily important in practice
- [x] may correspond to a tiny effect: look at the effect size
- [ ] is necessarily an error
> Significance depends strongly on n; the effect size measures importance.

### The 95 % CI of the difference contains 0. What can you conclude (two-sided)?
- [x] p > .05: the difference is not significant at the 5 % level
- [ ] p < .05
- [ ] The effect is large
> The CI and the two-sided test at the 5 % level give the same conclusion.
