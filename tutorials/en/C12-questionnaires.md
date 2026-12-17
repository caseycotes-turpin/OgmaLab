---
id: C12-questionnaires
track: C
order: 12
title: Questionnaires – reliability and factor analysis
duration: 25 min
---

## A score is only valid if its items go together

The survey contains eight **perceived stress** items (pss1 to pss8), rated from 1 (never) to 5 (very often). Before making a total score, two questions arise:

- **Reliability**: do the items measure the same thing? It is summarised by **Cronbach's α** (and **McDonald's ω**).
- **Structure**: how many dimensions does the questionnaire measure, and which items go together? That is the job of **factor analysis**.

:::beginner
A **reversed** item is worded the other way round: “I felt that I was on top of things” (pss7) expresses the opposite of stress. It must be recoded (1 becomes 5, 2 becomes 4…) before being added to the others, otherwise it lowers α.
:::

:::advanced
α assumes items of equal weight (tau-equivalence); ω does not and is often preferred. For the number of factors, Horn's parallel analysis is more reliable than the Kaiser criterion (eigenvalues > 1). In the human sciences, dimensions are almost always correlated: prefer an oblique rotation (Oblimin, Promax) and read the pattern matrix.
:::

## Step: Spot the reversed item
target: quant_menus
check: result "Reliability analysis" pss7

Menu **Analyze › Scale › Reliability analysis…**: put **pss1** to **pss8** in “Items”, keep the options, then **OK**.

Find the item whose **item-total correlation** is negative and look at “Cronbach's alpha if item deleted”.

## Step: Recode the item
target: quant_menus
check: variable_exists pss7r

Menu **Transform › Recode…**

- Source variable: **pss7**; target variable: **pss7r**; label: “PSS7 reversed”
- Rules: `1 = 5`, `2 = 4`, `3 = 3`, `4 = 2`, `5 = 1` (one per line), then **OK**.

## Step: Compute reliability again
target: quant_menus
check: result "Reliability analysis" pss7r

Run the **reliability analysis** again with **pss1** to **pss6**, **pss7r** and **pss8**. How has α changed?

## Step: The factor analysis
target: quant_menus
check: result "Factor analysis" pss1

Menu **Analyze › Dimension reduction › Factor analysis (PCA, EFA)…**

- Variables: the eight original items (**pss1** to **pss8**)
- Rotation: **Direct oblimin**; keep KMO, the scree plot and the **parallel analysis**, then **OK**.

## Step: Name the factors
target: quant_resultats
check: interpretation_opened

Click **“🔎 Interpret this result”** below the factor analysis. Read the **pattern matrix**: which items load on each factor? What do they share?

## Interpret

Before reversing, α is only .64: item 7 pulls the scale down. Once recoded, α exceeds .80. The factor analysis keeps **two related dimensions**: **feeling overwhelmed** (items 1 to 4) and **loss of control** (items 5 to 8, with item 7 loading negatively since it is not reversed). So you can report a reliable total score, and also two sub-scores (compute the reliability of each).

APA template (with **your** values):

> After reversing item 7, the scale's internal consistency was good (α = …, ω = …). A principal component analysis with oblimin rotation (KMO = …; Bartlett χ²(…) = …, *p* …) retained two components explaining … % of the variance.

## Quiz

### An item has a negative item-total correlation. Most likely?
- [ ] the scale is excellent
- [x] the item is worded the other way round and must be recoded
- [ ] all the other items must be deleted
> Recode it, then compute α again.

### Which criterion is most reliable for choosing the number of factors?
- [ ] always keep two factors
- [ ] eigenvalues greater than 1 only
- [x] parallel analysis, supplemented by theoretical meaning
> The Kaiser criterion often overestimates the number of factors.

### Why choose an oblique rotation (Oblimin)?
- [x] because psychological dimensions are often correlated with each other
- [ ] because it increases α
- [ ] because it removes weak items
> Varimax imposes independent factors, which is rarely realistic in the human sciences.
