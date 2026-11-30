# AI use case decision record template

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 24 November 2026 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 Annex A.9.2 to A.9.4 |

> **Adapting this document.** Copy this file into the `decision-records` folder (create the folder beside `processes` if it is not there), name it `ai-use-case-short-name-v1.md` and replace the guidance under each heading with your answers. Keep all nine sections, and keep each record to a page or two.

A decision record is the written answer to "may we use this AI tool for this purpose, and on what conditions?". Write one for each use, after the [impact assessment](ai-impact-assessment-process.md) and before the tool is used. In the header, set Status to `In use` or `Not approved` once the decision is made, and set Review to who approved it and when.<!-- example --> The two completed records in the pack show what a finished one looks like: [an approval](../decision-records/ai-use-case-drafting-assistant-v1.md) and [a refusal](../decision-records/ai-use-case-cv-screening-v1.md).<!-- /example -->

## 1. What is proposed

| Field | Entry |
|---|---|
| Register ID and tool | For example, AI-05 (image generation tool). |
| Supplier type and plan | Third-party service, and which plan or licence. |
| Proposed by | Who wants to use it. |
| Date proposed | The date the proposal was made. |

Add two or three sentences on what the tool does and the problem it is meant to solve.

## 2. Intended use

Say what the tool will be used for and by whom. Then say what it will not be used for. The second list matters as much as the first, because it is what stops a tool drifting into uses nobody assessed.

## 3. Data involved

List what will go into the tool and what comes out. Say whether any of it is personal data, customer confidential information or otherwise sensitive, and what the supplier does with it. Refer to the supplier register for the detail.

## 4. Impact conclusion

Give the conclusion of the impact assessment (negligible, minor or significant), the date, and the reason in a sentence. Link to the [impact assessment record](ai-impact-assessment-record.md) or say where it is kept.

## 5. Risks and treatments

| Risk | Risk register ID | Treatment |
|---|---|---|
| What could go wrong | Its ID in the register | What reduces it |

List only the risks that belong to this use. The scoring lives in the risk register and follows the [risk method](../risk-method.md).

## 6. Conditions of use

A short numbered list of rules that anyone using the tool must follow. Each condition should be something a person can clearly do or not do, and should trace back to a risk in section 5 or a rule in the [AI policy](../ai-policy.md).

## 7. How the conditions are checked

For each condition, or for the set, say who checks, how and how often. A check that nobody has time to do is worse than none, so keep it light: a setting confirmed in the admin console, a question asked at a team meeting, a sample of three pieces of work.

## 8. Decision

| Field | Entry |
|---|---|
| Decision | Approved, approved with conditions, or not approved. |
| Decided by | {{org.top_management}} |
| Date | The date of the decision. |
| Reason | One or two sentences. For a refusal, say what would have to change. |

## 9. Review triggers

List the events that reopen this decision: a change to the supplier's terms, a new purpose or new kind of data, an AI event involving the tool, a change in the law. Add a date for a routine review, usually one year on.

> **If you build AI.** A record for a system you develop would also cover its design requirements, how it was tested, how it is released and monitored, and the information given to the people who use it.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
| 0.1 | 24 November 2026 | Risk register ID guidance written in words; the note says to create the decision records folder if it is missing |
