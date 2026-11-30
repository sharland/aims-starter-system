# Supplier and customer management

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 Annex A.10.2 to A.10.4 |

> **Adapting this document.** Rewrite section 5 first so that it lists the promises you have really made to customers, then check the questions in section 3 against what your customers and regulators expect. Keep the rule that no AI tool is used for work before its supplier has been checked.

## 1. Purpose

{{org.short_name}} uses AI tools that other companies provide. This document says how responsibility is shared between us, our suppliers and our customers, how a supplier is checked before use and every year after, and how we keep our promises to customers about AI.

## 2. Who is responsible for what

| Party | Responsible for |
|---|---|
| The AI supplier | How the tool is built, trained and secured. Keeping to its published terms. Telling us about changes. |
| {{org.short_name}} | Choosing tools that suit the job. What we put into them. Checking what comes out before we rely on it. Telling customers how we use AI where we have said we will. |
| Our customers | Telling us about any limits they place on the use of AI with their information. |

Where a supplier's terms hand a responsibility to us (for example, checking outputs for accuracy), {{org.aims_owner}} notes it in the supplier register so that it is not missed.

## 3. Checking a supplier before use

No AI tool is used for work until {{org.aims_owner}} has answered these questions from the supplier's contract, terms and published documentation.

| Question | What we look for |
|---|---|
| What does the supplier do with our data? | It is used only to provide the service. The retention period is stated. We can delete it. |
| Does the supplier train on our data? | No, or there is an opt-out that we have switched on. |
| Where is the data processed? | The countries are named. Any transfer of personal data abroad has a lawful basis. |
| What does the supplier take responsibility for? | Its commitments on security, confidentiality and availability, and what it excludes. |
| How will it tell us about changes? | Notice of changes to terms, to subcontractors that handle our data, and to the model or its features. |

{{org.security_lead}} reviews the security answers. A supplier is marked Approved when every answer is acceptable, and Under review while any answer is outstanding. A free or consumer plan is a reason to look harder: such plans often allow the supplier to train on what users type.

## 4. Yearly check and changes

Each supplier is checked again once a year, and sooner if it changes its terms, changes ownership, or has a publicised security or privacy failure. The check repeats the questions in section 3 and records the date.

If an answer has got worse, {{org.aims_owner}} assesses it using the [risk method](risk-method.md), updates the risk register and, if needed, pauses use of the tool until {{org.top_management}} decides what to do.

## 5. What we have promised customers

| Promise | How it is kept |
|---|---|
| Customer confidential information is not put into an AI tool unless the customer has agreed. | Rule in the [AI policy](ai-policy.md), covered in staff briefings. |
| Anything we deliver has been checked by a person who takes responsibility for it. | Review rule in the AI policy and in each decision record. |
| We will tell a customer which AI tools we use in their work if they ask. | The AI system register is kept current, so the answer is quick and accurate. |
| We will tell a customer promptly if an AI event affects their information or what we deliver to them. | Section 4 of [nonconformity and corrective action](nonconformity-and-corrective-action.md). |

Before anyone signs a contract or answers a customer questionnaire with a new commitment about AI, {{org.aims_owner}} checks that it can be kept and adds it to this table.

## 6. Records

The per-supplier results are kept in the supplier register, one row per supplier. Contracts and copies of the terms that were reviewed are kept in {{org.document_store}}.

> **If you build AI.** An organisation that builds AI into what it sells is itself a supplier. It would also need to tell customers what its system is for, its limits and how to use it safely.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
