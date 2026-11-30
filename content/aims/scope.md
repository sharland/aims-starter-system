# Scope of the AI management system

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clause 4.3, and the role determination under clause 4.1 |

> **Adapting this document.** Check the role in section 2 honestly before anything else, because the rest of the pack assumes it. Then edit the lists in sections 3 and 4 to match your tools, people and locations, and keep the triggers in section 5.

## 1. Scope statement

**The AI management system of {{org.name}} covers the selection, use, monitoring and retirement of third-party AI systems used by its staff in the course of its work.**

{{org.short_name}} {{org.activity}}. The scope covers the whole organisation. No team, site or kind of work is left out.

## 2. Our AI role

ISO/IEC 42001 asks an organisation to work out which roles it plays in relation to AI systems. Using the roles described in ISO/IEC 22989:

| Role | Does it apply? | Why |
|---|---|---|
| AI customer (AI user) | Yes | Our staff use AI tools that other companies supply |
| AI provider | No | We do not offer an AI product or service to anyone |
| AI producer (developer) | No | We do not design, build, train or tune AI models or systems |
| AI partner (for example data provider or integrator) | No | We do not supply data or components for other people's AI systems |

Our suppliers are the AI providers. We depend on them for how their systems are built and tested, and we manage that dependency through [supplier and customer management](supplier-and-customer-management.md).

## 3. What is in scope

- Everyone who works for {{org.short_name}}, including contractors, wherever they work.
- Every AI system in the AI system register.<!-- example --> Today these are AI-01 (general-purpose AI assistant), AI-02 (meeting transcription service) and AI-03 (code completion tool).<!-- /example -->
- AI features built into other software we use for work, once we know about them.
- Proposals for new AI uses, including those we decline<!-- example -->, such as AI-04 (AI-assisted CV screening)<!-- /example -->.
- Our dealings with the suppliers of these tools, and what we tell customers about our use of AI.

## 4. What is out of scope

| Excluded | Reason |
|---|---|
| Designing, developing, training or tuning AI systems | We do none of this. The matching controls in Annex A.6 and A.7 are excluded in the [Statement of Applicability](statement-of-applicability.md) |
| How suppliers run their own businesses and models | Outside our control. We rely on contract terms and the assurance information suppliers publish |
| Staff members' private use of AI that has nothing to do with work | Not our activity. Using a personal account for work is in scope, and the [AI policy](ai-policy.md) forbids it |
| Ordinary software with no AI component | Not an AI system |

## 5. Triggers that reopen the scope

The scope and the role above stop being true if any of these happens. Anyone who sees one coming tells {{org.aims_owner}}.

1. We start to build an AI feature into something we sell or give to customers.
2. We run an AI model on our own hardware or in our own cloud account.
3. We use our data, or our customers' data, to train or tune a model.
4. We connect an AI tool to our systems so that it can act without a person approving each action.
5. We use AI to make or materially shape decisions about people.
6. We resell, rebrand or pass on an AI service to others.
7. A law, regulator or customer contract gives us a new AI obligation.

When a trigger occurs, the activity waits until {{org.aims_owner}} has updated this scope, the risk assessment and the Statement of Applicability, and {{org.top_management}} has approved the changes. The work is planned as a change under [operational control](operational-control.md).

> **If you build AI.** An organisation that develops AI or provides it to others is an AI producer or AI provider as well as a user. Its scope must cover the systems it builds, and it cannot exclude Annex A.6 and A.7. This pack does not supply that material.

## 6. Review

{{org.aims_owner}} checks the scope at every [management review](management-review.md) and whenever a new AI use is proposed.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
