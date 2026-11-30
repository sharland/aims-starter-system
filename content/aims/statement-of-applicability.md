# Statement of Applicability

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clause 6.1.3 |

> **Adapting this document.** Go through the Statement of Applicability register one control at a time and <!-- example: record each decision, checked against your own risk register. -->confirm each decision against your own risk register.<!-- /example --> Keep the exclusion rule and the triggers below, and have top management approve the result.

## 1. What this is

The Statement of Applicability (SoA) is the list of controls {{org.short_name}} has decided it needs in order to treat its AI risks. It covers every control in Annex A of ISO/IEC 42001:2023, of which there are 38, plus any control of our own. For each one it says whether we apply it, why, and where the evidence is.

The control-by-control table is kept in the Statement of Applicability register. This document sets the rules for that register.

## 2. How to read the register

| Column | Meaning |
|---|---|
| Control | The Annex A number |
| What it asks for | A short description in our own words |
| Applicable | Yes or No |
| Justification | The risk, legal duty or contract term that makes the control necessary, or the reason for excluding it |
| Implementation status | Implemented, Partly implemented, Not implemented or Not applicable |
| Evidence | The document, register or practice that puts the control into effect |

A control marked Yes but not yet in place also appears in the [open items](../records/aims-open-items.md) with an owner and a date.

## 3. The rule for excluding a control

A control may be marked No only when all of these are true:

1. it deals with an activity {{org.short_name}} does not carry out;
2. no risk in the risk register depends on it;
3. no law, regulator or contract requires it.

Cost, effort and inconvenience are not reasons. The justification is written against each excluded control, one at a time. A blanket statement is not enough.

## 4. What we exclude today

{{org.short_name}} uses AI tools and does not develop them (see the [scope](scope.md)). <!-- example: [List the controls you exclude and the basis for excluding them, such as dealing only with designing, building, testing, releasing or training an AI system. Each one has its own justification in the register.] -->Nine controls deal only with designing, building, testing, releasing or training an AI system: A.6.1.2, A.6.1.3, A.6.2.2 to A.6.2.7 and A.7.2. They are excluded on that basis, each with its own justification in the register.<!-- /example -->

The rest of Annex A.6 and A.7 still applies to an organisation that only uses AI. A.6.2.8 asks for event logs, which for us means the records our tools keep of their use and the [AI event log](../records/ai-event-log.md). A.7.3 to A.7.6 concern where data comes from, its quality and how it is prepared, which for us means the information staff give to AI tools under the [AI policy](ai-policy.md) and the conditions of use in each decision record.

## 5. Triggers that bring excluded controls back

The exclusions stop being valid when any scope trigger occurs, in particular when we:

- start to build an AI feature into something we sell;
- run a model on our own hardware or in our own cloud account;
- use our data, or customers' data, to train or tune a model;
- connect an AI tool to our systems so that it acts without a person approving each action.

{{org.aims_owner}} then reassesses risk under the [risk method](risk-method.md) and revises the register before the new activity begins.

## 6. Approval and version

{{org.aims_owner}} prepares the register, {{org.reviewer}} checks it and {{org.top_management}} approves it. Each approved version carries a number and a date, and earlier versions are kept. The register is reviewed after every risk assessment and at each [management review](management-review.md).

<!-- example: [The current register's version number and date, and whether it has been approved.] -->The current register is version 0.1. It is a draft and has not been approved.<!-- /example -->

> **If you build AI.** Annex A.6 and A.7 will apply to you. Mark them Yes and write the life cycle and data management procedures they call for, which this pack does not include.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
