---
id: F2-randomiser-et-aveugle
track: F
order: 2
title: Randomizing participants and managing blinding
duration: 20 min
---

## Randomizing as recruitment goes

Once the plan is created (previous lesson), each participant is randomized **when they enrol**, after their eligibility and consent are checked. OgmaLab gives them the next free slot in their stratum: nobody can choose the arm.

In a **blinded** trial, the team only sees codes (A, B): neither participants nor assessors know who receives what, which stops expectations from influencing the measurements. **Unblinding** reveals a participant's real arm; it is reserved for emergencies (for example a serious adverse event) and it is **recorded** in the audit log.

:::beginner
The **audit log** keeps track of every action: who randomized whom, when, and who unblinded and why. It shows, during an inspection, that the randomization was respected.
:::

:::advanced
Distinguish **allocation concealment** (the next arm cannot be predicted before enrolment: it protects against selection bias) from **blinding** (after enrolment: it protects against performance and detection bias). An open trial can, and must, keep allocation concealed.
:::

## Step: Randomize four participants
target: rando_randomiser
check: rct_participants 4

In the **🎲 Trials** workspace (Randomization page), choose the **SLEEP trial**, then click **🎲 Randomize a participant…**

- Keep the proposed ID (P001) and choose a **Site**;
- tick **I have checked this participant's eligibility and consent**, then **🎲 Randomize**.

Repeat until you have **four participants**, varying the sites. The allocated arm only appears as a code.

## Step: Check the balance between arms
target: rando_menus
check: result "Randomization – Balance report"

Menu **Reports › Arm balance report**. The report opens in the results of the **📈 Quantitative** workspace: it counts participants by stratum and arm.

## Step: Unblind a participant
target: rando_levee
check: rct_unblinded

Go back to the **🎲 Trials** workspace and click **🔓 Unblinding…**

- Choose **P002**;
- reason: “Serious adverse event: the doctor needs to know the treatment”;
- **🔓 Unblind**.

The real arm is shown, and the participant's row says “unblinded”.

## Step: Read the audit log
target: rando_journal

The **audit log**, below the list of participants, records the creation of the trial, the generation of the list, each randomization and the unblinding with its reason. It can be exported (menu **Reports › Export the audit log (CSV)…**).

## Interpret

With permuted blocks, the gap between arms within a stratum never exceeds half the largest block size: your balance report confirms it. Every important action is dated and attributed to a user, as in REDCap. Unblinding must stay exceptional: each unblinding is reported in the paper, because it can weaken the blinding.

## Quiz

### What does allocation concealment protect?
- [x] the choice of which participants are enrolled (selection bias)
- [ ] the measurement of the outcome (detection bias)
- [ ] the power of the trial
> If the next arm could be predicted, some participants might be enrolled or turned away, even unintentionally.

### Can a participant be randomized a second time if their arm is not suitable?
- [ ] yes, if the reason is recorded
- [x] no, randomization is final
- [ ] yes, if they have not started the intervention yet
> Re-randomizing destroys chance; the participant is still analysed in their original arm (intention to treat).

### When should you unblind?
- [ ] at the end of every visit
- [x] only when the participant's safety requires it, with a recorded reason
- [ ] when the participant asks out of curiosity
> Unblinding is an emergency measure, recorded in the audit log.
