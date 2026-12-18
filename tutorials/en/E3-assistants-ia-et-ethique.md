---
id: E3-assistants-ia-et-ethique
track: E
order: 3
title: External AI assistants: MCP access and ethics
duration: 12 min
---

## Two ways to work with an AI

OgmaLab offers two kinds of assistant:

- the built-in **Ollama tutor**, which runs **on your computer**: nothing leaves it;
- optional **external AI assistant access (MCP)**: software such as Claude Desktop can read the open project, run OgmaLab's statistics and suggest codes. Its answers are often richer, but **the data it reads leaves your computer**.

MCP (Model Context Protocol) is an open standard that lets an AI assistant use a program's tools. OgmaLab exposes only tools for **reading**, **computing** and **suggesting**.

## What leaves the computer

Everything the assistant reads is sent to the AI provider's servers, sometimes in another country, and processed under its terms: texts, coded excerpts, names of documents and themes, statistical results, references.

:::beginner
**Document names** count too: “Interview – Camille, 22, nurse in Rimouski” almost identifies a person. Rename documents before sharing.
:::

## Your responsibility

**You alone are responsible for the compliance of this sharing**: privacy laws (GDPR, Québec's Law 25, PIPEDA, HIPAA…), ethics approval and the approved protocol, participants' consent, confidentiality agreements, and the policies of your institution and funders.

Before turning access on, ask yourself three questions:

1. Does the **consent form** allow the data to be transferred to an external service?
2. Does the **approved protocol** provide for it?
3. Are the data **anonymised or de-identified**?

If any answer is no or uncertain, do not turn access on: use the offline Ollama tutor, or ask your ethics board first.

:::advanced
An amendment to the protocol is often needed to add processing by a cloud AI service. Describe the provider, the country of processing, the data categories, the retention period at the provider and the de-identification measures.
:::

## OgmaLab's safeguards

**File › External AI assistant (MCP)…**:

1. **Information and activation**: access is off by default; it is turned on project by project, after confirmation. The date is recorded.
2. **Shared data**: you tick the categories (structure, texts, statistics, bibliography, suggestions) and the visible documents.
3. **Connect AI software**: one-click addition to Claude Desktop, or a configuration to copy.
4. **Access log**: every request from the assistant is recorded.

Statistics are computed by OgmaLab, which returns only aggregated results, never the data rows. The assistant cannot change anything: its **coding suggestions** wait for your decision (**File › AI assistant's coding suggestions…**).

:::beginner
An accepted suggestion becomes a coding like any other: reread it. Quotes, codes and interpretations remain your scientific responsibility.
:::

## Quiz

### Who is responsible for the legal and ethical compliance of sharing through MCP?
- [ ] OgmaLab's authors
- [ ] The AI provider
- [x] The user who turns access on
> OgmaLab is provided “as is”; only you can check your obligations (laws, ethics, consent).

### Which option keeps all the data on your computer?
- [x] The built-in Ollama tutor
- [ ] MCP access with texts unticked
- [ ] MCP access with a new token
> Even when limited, MCP access sends the provider what the assistant reads.

### The assistant suggests a coding. What happens?
- [ ] The coding is added immediately
- [x] The suggestion waits for you to accept or reject it in OgmaLab
- [ ] The coding is sent to the ethics board
> Nothing is written to the project without your approval.
