# Roles and responsibilities

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clauses 5.1, 5.3 and 7.1; Annex A controls A.3.2 and A.3.3 |

> **Adapting this document.** Check that the names in your settings file are the people who will really do each job, and change the time allowances in section 5 to something you can keep to. One person may hold several roles, but the reviewer must not be the AIMS owner.

## 1. Leadership

{{org.top_management}} ({{org.top_management_role}}) is accountable for the AI management system. In practice that means:

- approving the [AI policy](ai-policy.md), the [scope](scope.md) and the [objectives](objectives.md), and making sure they fit where the business is going;
- making the AIMS part of how work is done, not a separate exercise;
- giving it the time and money set out in section 5;
- telling staff that responsible AI use matters, and following the rules personally;
- chairing the [management review](management-review.md) and acting on what it finds.

## 2. Who does what

| Role | Person | Responsibilities |
|---|---|---|
| Top management | {{org.top_management}} | Accountable for the AIMS. Decides new AI uses. Accepts residual risk above low |
| AIMS owner | {{org.aims_owner}} ({{org.aims_owner_role}}) | Runs the AIMS day to day. Keeps the registers and documents. Runs impact and risk assessments. Handles concerns and AI events. Reports to top management |
| Independent reviewer | {{org.reviewer}} | Reviews the AIMS owner's documents and assessments. Carries out or arranges the internal audit. Receives concerns about the AIMS owner |
| Security lead | {{org.security_lead}} | Sets up accounts, access and privacy settings for AI tools. Checks supplier security. Leads the response when an AI event is also a security incident |
| System owner | Named for each tool in the AI system register | Knows how the tool is used. Checks its conditions of use are kept. Reports changes and problems to the AIMS owner |
| All staff | Everyone | Follow the AI policy. Check AI output. Propose new uses before starting. Raise concerns |

## 3. Who approves what

| Item | Prepared by | Reviewed by | Approved by |
|---|---|---|---|
| AI policy, scope, objectives | {{org.aims_owner}} | {{org.reviewer}} | {{org.top_management}} |
| Statement of Applicability | {{org.aims_owner}} | {{org.reviewer}} | {{org.top_management}} |
| Other AIMS documents | {{org.aims_owner}} | {{org.reviewer}} | {{org.aims_owner}} |
| A new AI tool, or a use that affects people outside the team | {{org.aims_owner}} | {{org.reviewer}} | {{org.top_management}} |
| A new low-risk purpose for an approved tool | System owner | None needed | {{org.aims_owner}} |
| Residual risk rated low | System owner | None needed | {{org.aims_owner}} |
| Residual risk rated medium | {{org.aims_owner}} | {{org.reviewer}} | {{org.top_management}} |

Residual risk rated high is not accepted. See the [risk method](risk-method.md).

Where {{org.aims_owner}} is also the system owner for a tool, {{org.reviewer}} reviews that tool's assessments so that nobody approves their own work unchecked.

## 4. Raising concerns

Anyone, inside or outside {{org.short_name}}, can raise a concern about our use of AI:

- by email to {{org.concerns_email}}, which {{org.aims_owner}} reads;
- in person to {{org.aims_owner}};
- to {{org.reviewer}} or {{org.top_management}} if the concern is about {{org.aims_owner}} or has not been dealt with.

Concerns can be raised in confidence. Nobody is penalised for raising one in good faith. {{org.aims_owner}} acknowledges each concern within five working days, records it in the [AI event log](../records/ai-event-log.md) and tells the person what was done. A concern that shows a rule was broken is handled under [nonconformity and corrective action](nonconformity-and-corrective-action.md).

## 5. Time and resources

| Resource | Allowance |
|---|---|
| {{org.aims_owner}} | About half a day a week while the AIMS is being set up, then about one day a month |
| {{org.reviewer}} | About two days a year for document review, plus the internal audit |
| {{org.security_lead}} | Time as needed when a tool is set up, changed or retired |
| System owners | About an hour a quarter for each tool |
| All staff | Induction and a yearly policy read-through, about an hour a year |
| Money | Tool licences on business terms, training for the AIMS owner and reviewer, and external audit fees if we seek certification |

{{org.top_management}} confirms these allowances at each management review and changes them if the work is not getting done.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
