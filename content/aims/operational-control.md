# Operational control

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clauses 8.1 and 6.3; Annex A controls A.9.2 and A.9.4 |

> **Adapting this document.** Walk one real proposal through section 2 and change any step that would not work for you. Keep the order (impact, then risk, then decision) and the rule that nothing starts before the decision is recorded.

## 1. Purpose

This is how {{org.short_name}} controls its use of AI in practice: how a new use is approved, how approved uses are kept within their limits, how the AIMS itself is changed, and how a tool is retired.

## 2. Approving a new AI use

A new use is a new tool, a new AI feature in existing software, or a new purpose for a tool we already have.

| Step | What happens | Who | Record |
|---|---|---|---|
| 1. Propose | The proposer says what they want to do, with which tool, with what information, and who could be affected | Anyone | A message to {{org.aims_owner}} |
| 2. Screen | Check whether an existing decision record already covers it, and whether it hits a refusal in the [AI policy](ai-policy.md) or a trigger in the [scope](scope.md) | {{org.aims_owner}} | Entry in the AI system register with status Proposed |
| 3. Assess impact | Work out who could be affected and how, using the [impact assessment process](processes/ai-impact-assessment-process.md) | {{org.aims_owner}} with the proposer | [Impact assessment record](processes/ai-impact-assessment-record.md) |
| 4. Assess risk | Rate the risks and choose safeguards using the [risk method](risk-method.md). {{org.security_lead}} checks the supplier's security and data terms | {{org.aims_owner}}, {{org.security_lead}} | Risk register, supplier register |
| 5. Decide | Approve, approve with conditions, or decline | {{org.top_management}}, or {{org.aims_owner}} for a new low-risk purpose of an approved tool | Decision record, using the [decision record template](processes/ai-use-case-decision-record-template.md) |
| 6. Put in place | Set up accounts and settings, name a system owner, update the register and tell staff the conditions of use | {{org.security_lead}}, {{org.aims_owner}} | AI system register, note in {{org.staff_channel}} |

Nothing is used for work before step 5 is recorded.<!-- example --> Two worked examples are [AI-01 (general-purpose AI assistant)](decision-records/ai-use-case-drafting-assistant-v1.md), which was approved, and [AI-04 (AI-assisted CV screening)](decision-records/ai-use-case-cv-screening-v1.md), which was declined.<!-- /example --> Declined proposals are kept so the reasoning is not lost.

## 3. Conditions of use and how they are checked

Each decision record states the intended use of the tool and its conditions: what it may be used for, what information may go in, what review the output needs and which settings must stay on. Using a tool outside its intended use is a new use and goes back to step 1.

| Check | How often | Who |
|---|---|---|
| Ask the team how the tool is being used and look at a few examples | Quarterly | System owner |
| Confirm account list, privacy settings and that leavers have been removed | Quarterly | {{org.security_lead}} |
| Review supplier notices of changed features or terms | As they arrive | System owner |
| Review each decision record against events, concerns and supplier changes | Yearly | {{org.aims_owner}} |

Anything found is recorded in the [AI event log](../records/ai-event-log.md). A broken condition is handled under [nonconformity and corrective action](nonconformity-and-corrective-action.md).

<!-- example -->AI-03 (code completion tool) was already in use when the AIMS started and its impact assessment is still to do. That gap is tracked in the [open items](../records/aims-open-items.md).<!-- /example -->

## 4. Planning changes to the AIMS

A change to the AIMS itself, such as a new role holder, a change of scope or a revised risk method, is planned before it is made. {{org.aims_owner}} adds a short note to the open items saying:

- what is changing and why;
- what it could affect, and what could go wrong meanwhile;
- which documents and registers need updating;
- who does what, by when, and how staff will be told.

{{org.top_management}} approves changes to scope, policy, objectives or roles. Unplanned changes, such as a supplier withdrawing a tool, are reviewed afterwards in the same way.

## 5. Retiring a tool

1. {{org.top_management}} or {{org.aims_owner}} decides to retire the tool and sets a date.
2. Staff are told in {{org.staff_channel}}, with the alternative if there is one.
3. {{org.security_lead}} exports anything we need to keep, closes the accounts and asks the supplier to delete our data, keeping the confirmation.
4. {{org.aims_owner}} marks the tool Retired in the AI system register, closes its risks and adds a dated closing note to its decision record.
5. Records are kept for the period set in [document control](document-control.md).

> **If you build AI.** A developer needs controlled stages for design, testing, release and monitoring of each system it builds. Those belong in a separate life cycle procedure, which this pack does not include.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
