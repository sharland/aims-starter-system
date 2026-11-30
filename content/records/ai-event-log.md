# AI event log

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 Annex A.8.4 and clause 10.2 |

> **Adapting this document.** <!-- example: Add a row to the log for each event -->Delete the two fictional entries when you record your first real event<!-- /example -->, and keep the six columns. An empty log after a year of AI use usually means events are not being reported, not that none happened.

## 1. What gets logged

Anything that went wrong, or nearly went wrong, in our use of AI. That includes:

- AI output with an error that was relied on, sent out or nearly sent out
- confidential or personal data put into a tool that should not have had it
- a tool used outside its conditions of use, or a tool used that is not in the AI system register
- people affected by AI without being told, for example a meeting recorded without notice
- a supplier failure or change that affected our data or our work
- a complaint or concern about our use of AI, from staff, a customer or anyone else

Near misses are logged in the same way as events. They cost nothing and teach the same lesson.

Tell {{org.aims_owner}} in person or write to {{org.concerns_email}}. {{org.aims_owner}} writes the entry, usually the same day. Entries do not name the person involved. What happens next is set out in [nonconformity and corrective action](../aims/nonconformity-and-corrective-action.md).

## 2. The log

| Date | What happened | System | Effect | What was done | Lesson |
|---|---|---|---|---|---|
| <!-- example -->11 November 2026 | A project summary drafted with the assistant was pasted into a customer update without being checked. It gave a delivery date that nobody had agreed. A colleague asked to look over the email spotted it before it was sent. | AI-01 (general-purpose AI assistant) | Near miss. Nothing was sent. | The date was corrected. A reminder of the review rule was posted in {{org.staff_channel}}. Corrective action CA-01 raised and closed. | A summary written for internal use becomes a customer commitment the moment it is forwarded. Text that leaves the organisation is checked against its source.<!-- /example --> |
| <!-- example -->17 November 2026 | A weekly project meeting was transcribed without the organiser saying so at the start. Those present found out when the summary was circulated. | AI-02 (meeting transcription service) | No lasting harm. One person was unhappy that candid remarks had been recorded. | The transcript was deleted at that person's request and the organiser apologised to the group. Corrective action CA-02 raised to switch on the service's automatic notice. | A rule that depends on someone remembering will be missed sooner or later. Where the tool can make the announcement itself, let it.<!-- /example --> |

## 3. Lessons

{{org.aims_owner}} reads the whole log before each [management review](../aims/management-review.md) and looks for patterns that single entries do not show.<!-- example --> From the entries so far:<!-- /example -->

<!-- example -->
- Both events were lapses in a human step, not failures of a tool. The fixes that last are the ones that do not rely on memory: a setting, a template, a prompt at the right moment.
- Both were reported by colleagues, promptly and without blame. That is worth saying out loud in {{org.staff_channel}}, because it is what keeps the log honest.
- The first event led to a new condition in the [decision record for AI-01](../aims/decision-records/ai-use-case-drafting-assistant-v1.md). An event is often the best evidence of what a condition of use should say.
<!-- /example -->

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
