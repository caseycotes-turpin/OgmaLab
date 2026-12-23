---
id: B11-accord-inter-codeurs
track: B
order: 11
title: Coding as a team and measuring agreement
duration: 25 min
---

## Why code as a team?

When two people code the same interview, their differences reveal the vague definitions in the codebook. **Inter-coder agreement** measures how far they apply the themes in the same way.

This measure does not suit every approach. It is common in content analysis; in reflexive thematic analysis (Braun and Clarke), the analyst's subjectivity is a resource and an agreement score is not sought. In every case, **discussing the disagreements** is useful.

## The measures

- **Percent agreement**: the share of units where the coders made the same decision. Simple, but it rises by itself when a theme is rare.
- **Cohen's kappa** (two coders) or **Fleiss' kappa** (three or more): agreement corrected for chance.
- **Krippendorff's alpha**: corrected for chance, works with several coders and when not everyone coded every document.

1 means perfect agreement; 0, agreement equal to chance; a negative value, agreement worse than chance.

:::beginner
Example: a theme appears in only 2 paragraphs out of 100. Two people who never agree on that theme can still show 96% agreement, because they agree on the other 96 paragraphs. Kappa will be close to 0.
:::

:::advanced
Krippendorff (2004) recommends an alpha of at least .80, and at least .667 for tentative conclusions. These thresholds are conventions. The score also depends on the **unit** you choose (sentence, paragraph, second): always report it with the result.
:::

## Step: Add a second person
target: arbre

1. Open **Coding › Add a person…** and give a fictional name. New codes are now attributed to that person; the active person's name is shown at the bottom of the window.
2. The other person's codes are hidden: this is **blind coding**. The themes are shared.

## Step: Code the same interview
target: editeur
check: new_codes 2

Open an interview that is already coded and code at least two passages with the existing themes, without looking at the first codes.

## Step: Compare
target: arbre

1. Open **Coding › 🤝 Inter-coder agreement…**, tick the people and the documents **each of them really coded**, then **“Calculate agreement”**.
2. In **“Disagreements”**, double-click a row to open the passage.
3. **Coding › Show everyone's codes** displays all of them in the text.

## Working on two computers

**📤 Prepare a copy to code…** creates a file with the documents and the themes, without your codes. Send it to the other person; when they return it, **📥 Import codes from a copy…** adds them to your project under their name.

## Interpret

A low score is not a failure: it shows which theme to redefine. The usual approach is to code a few documents, discuss the disagreements, clarify the codebook, then code new documents and measure again. Report the measure, the unit, the number of coders and the share of the corpus that was double-coded. The “Inter-coder agreement” section of the report (**File › 📄 Create a report…**) includes the results.

## Quiz

### Two people have 97% agreement on a rare theme, but a kappa of .05. What should you conclude?
- [ ] Agreement is excellent
- [x] Agreement on this theme is hardly better than chance
- [ ] The kappa calculation is wrong
> The percentage is inflated by the many units where nobody applies the theme.

### Why hide the other person's codes?
- [x] So that the decisions are independent
- [ ] To go faster
- [ ] To avoid creating themes
> If the second person sees the first codes, the measured agreement no longer means anything.

### What should you always report with the score?
- [ ] How long the coding took
- [x] The unit compared and the number of coders
- [ ] The coders' names
> The same coding gives different scores depending on whether you compare sentences or paragraphs.
