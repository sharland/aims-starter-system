# AI use case decision record: drafting assistant

| | |
|---|---|
| **Status** | In use |
| **Review** | Approved by {{org.top_management}}, 20 November 2026 |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Version** | 1.0 |
| **Addresses** | ISO/IEC 42001:2023 Annex A.9.2 to A.9.4 |

> **Adapting this document.** This is a worked example of an approval. Replace it with your own record for the assistant you use, or delete it. Keep the level of detail: enough for a colleague to know what is allowed without asking.

## 1. What is proposed

| Field | Entry |
|---|---|
| Register ID and tool | AI-01 (general-purpose AI assistant) |
| Supplier type and plan | Third-party service on the supplier's business plan, with accounts managed by {{org.short_name}} |
| Proposed by | {{org.aims_owner}} |
| Date proposed | 6 November 2026 |

The assistant answers written prompts and works on text that staff give it. Staff already use it to get a first draft on the page and to shorten long documents. This record puts that use on a formal footing.

## 2. Intended use

All staff may use AI-01 (general-purpose AI assistant) for drafting and summarising internal documents: meeting notes, plans, procedures, internal emails and first drafts.

It is not to be used for:

- anything that goes to a customer or the public without a person checking it against its source
- decisions about people, including staff appraisal and recruitment
- legal, financial or safety advice that will be relied on without a qualified person reviewing it

## 3. Data involved

Internal documents and notes go in. Text comes out. Colleagues' names may appear in passing. Customer confidential information and sensitive personal data must not be entered. On the business plan the supplier does not train its models on our content and lets us delete it. The detail is in the supplier register under "Assistant provider".

## 4. Impact conclusion

Negligible, assessed 6 November 2026. The use is internal, a person reviews every output, and no decision about any individual depends on it. The full assessment is the first worked example in the [impact assessment record](../processes/ai-impact-assessment-record.md).

## 5. Risks and treatments

| Risk | Risk register ID | Treatment |
|---|---|---|
| Output with errors is relied on or passed on without review | R-01 | The person who uses the output checks it and owns it. Text that leaves the organisation is checked against its source. |
| Confidential or personal data is pasted into the tool | R-02 | Business plan accounts only. A short list of what must never be entered. Covered in staff briefings. |
| The supplier changes its data terms | R-05 | Yearly supplier check, and the supplier's change notices go to {{org.aims_owner}}. |

## 6. Conditions of use

1. Use only the business plan account that {{org.short_name}} gave you. Do not use a personal or free account for work.
2. Do not enter customer confidential information, sensitive personal data, passwords or keys.
3. Read and check everything the assistant produces before you use it. You are the author and you are responsible for it.
4. If the text will leave the organisation, check every fact, figure, date and promise against its source before you send it.
5. Do not use the assistant to assess, rank or make a decision about a person.

Condition 4 was added after the near miss recorded in the [AI event log](../../records/ai-event-log.md) on 11 November 2026.

## 7. How the conditions are checked

| Check | Who | How often |
|---|---|---|
| The list of accounts in the admin console matches current staff, and the setting that prevents training on our content is on | {{org.security_lead}} | Every three months |
| Ask three members of staff how they used the assistant in the past week and what they checked | {{org.aims_owner}} | Every three months |
| Supplier check against the questions in [supplier and customer management](../supplier-and-customer-management.md) | {{org.aims_owner}} | Yearly |

Results are noted in the corrective action log only when something needs fixing.

## 8. Decision

| Field | Entry |
|---|---|
| Decision | Approved with the conditions in section 6. |
| Decided by | {{org.top_management}} |
| Date | 20 November 2026 |
| Reason | The benefit is clear, the impact is negligible, and the remaining risks are handled by simple rules that staff already follow. |

## 9. Review triggers

- The supplier changes its terms, its data handling or where it processes data.
- Someone wants to use the assistant for customer-facing work, with customer data, or connected to other systems so that it can act on its own.
- An AI event involves the assistant.
- Routine review at the management review in May 2027.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 20 November 2026 | Example decision record from the starter pack, approved by {{org.top_management}} |
