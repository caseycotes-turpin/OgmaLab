---
id: B3-livre-de-codes
track: B
order: 3
title: Building a codebook and a hierarchy
duration: 20 min
---

## The codebook

The **codebook** describes each code so that it is applied the same way throughout the analysis, and by other people. For each code, note:

- the **name** (short, explicit);
- the **definition**: what the code covers;
- the **inclusion** and **exclusion** criteria: when to use it, when not to;
- a typical **example** from the data and, if possible, a **counter-example**.

:::beginner
Without a definition, the same code ends up meaning different things over the weeks. The codebook protects you from this drift.
:::

## Organising codes into a hierarchy

In OgmaLab, the slash `/` creates a level: `Signs of stress/Sleep` puts “Sleep” under “Signs of stress”. A clear hierarchy:

- groups codes of the **same kind** under one parent;
- avoids “catch-all” parents (“Miscellaneous”, “Other”);
- stays **shallow** (two or three levels are usually enough).

:::advanced
This grouping corresponds to **axial coding** in grounded theory, or to the move from codes to candidate themes in thematic analysis. If several people code, the codebook lets you measure inter-rater agreement (Cohen's kappa) on a sample of passages; OgmaLab does not compute it yet: have the same document coded by two people and compare the excerpts by theme.
:::

## Step: Create a hierarchical code
target: bouton_coder
check: theme_exists Signs of stress

Open **“Interview 01 – Camille”**. Select the passage where she says she sleeps badly and wakes up at night, then code it: `Signs of stress/Sleep`

## Step: Add a sibling code
target: editeur
check: new_codes 1

Open **“Interview 02 – Mehdi”** and code the passage about headaches, irritability and impatience: `Signs of stress/Irritability`

Both codes appear under the same parent in the Explorer.

## Step: Reorganise by drag and drop
target: arbre

In the Explorer, **drag** a code onto another one to place it underneath. For example, if you created `Sleep` at the top level, drop it onto `Signs of stress`.

Moving a code does not change the coded passages: only its place in the tree changes.

## Step: Write the codebook
target: memos
check: new_memos 1

Create a memo `Codebook`. For each code created so far, write one line following this model:

`Signs of stress/Sleep`: waking up, insomnia or tiredness that the person links to stress. Include: effects on sleep attributed to studies. Exclude: sleep disturbed for other reasons (baby, night work). Example (Camille): “I wake up at night thinking about everything I haven't finished”.

## Step: Check how a code is used
target: arbre

**Double-click** the theme `Signs of stress`: all its excerpts are displayed. Does each excerpt really match the definition? If not, recode it or refine the definition, and note the decision in the memo.

## Quiz

### What does a codebook entry contain?
- [ ] Only the code's name
- [x] The name, a definition, inclusion and exclusion criteria and an example
- [ ] The list of participants
> These elements make it possible to apply the code consistently.

### How do you create a sub-code in OgmaLab?
- [x] With a slash in the name, for example `Parent/Child`
- [ ] By writing the code in capitals
- [ ] By coding the same passage twice
> The slash creates a level in the theme hierarchy.

### A “Miscellaneous” parent code gathering everything that fits nowhere is…
- [ ] good practice
- [x] best avoided: it hides ideas that deserve to be defined
- [ ] compulsory
> Catch-all codes prevent you from analysing what they contain.
