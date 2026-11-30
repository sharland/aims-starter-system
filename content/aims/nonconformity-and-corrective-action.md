# Nonconformity and corrective action

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clause 10.2 |

> **Adapting this document.** Change the examples in section 2 to ones your staff will recognise, and check that section 4 matches your contracts and any legal duty to notify. Keep the five steps and the rule that reporting is never punished.

## 1. Purpose

Things will go wrong. This document says what we do when they do, so that the problem is put right, the cause is found, and it is less likely to happen again. Reporting a problem or a near miss is always welcome and is never held against the person who reports it.

## 2. What counts

| Term | Meaning | Examples |
|---|---|---|
| Nonconformity | A requirement of the standard, of our own AIMS documents, or of a commitment we have made is not being met. | An AI tool in use without an impact assessment. A supplier not checked for over a year. A condition in a decision record ignored. |
| AI event | Something that happened, or nearly happened, in our use of AI that caused or could have caused harm, loss or embarrassment. | AI output with an error sent to a customer. Confidential data pasted into an unapproved tool. A meeting transcribed without people being told. |

A near miss is an AI event. An AI event often reveals a nonconformity, but not always: a tool can fail even when every rule was followed.

## 3. The steps

| Step | What happens | Who |
|---|---|---|
| 1. Contain | Stop the harm from spreading: recall the message, delete the data, pause the tool. Tell {{org.aims_owner}} the same day, in person or by {{org.concerns_email}}. | Whoever notices |
| 2. Record | Add an entry to the [AI event log](../records/ai-event-log.md). If something needs fixing, add a row to the corrective action log with an owner and a due date. | {{org.aims_owner}} |
| 3. Find the cause | Ask why it happened, and keep asking until the answer is something we can change. "Someone forgot" is rarely the cause: ask why forgetting was possible. Check whether the same thing could happen elsewhere. | {{org.aims_owner}} with the people involved |
| 4. Act | Make the change that removes the cause. Update the risk register, the decision record or the policy if the event showed them to be wrong. | Action owner |
| 5. Check it worked | After a sensible interval, usually a month, look for evidence that the fix is holding. Only then mark the action Closed. | {{org.aims_owner}} |

Where {{org.aims_owner}} is the person involved in the event, {{org.reviewer}} takes steps 3 and 5.

The effort should match the problem. A minor slip may need one line in each log. A serious event, meaning one that harmed a person, exposed personal or customer data, or breached a contract or the law, goes to {{org.top_management}} on the day it is found.

## 4. Telling people who are affected

If an event affects a customer's information or something we delivered to them, {{org.top_management}} tells the customer promptly, and within any period the contract sets. If personal data is involved, {{org.security_lead}} decides whether the data protection regulator or the people concerned must be told, and by when. If a supplier's tool was at fault, {{org.aims_owner}} reports it to the supplier.

Staff are told what happened and what has changed in {{org.staff_channel}}, without naming the person involved.

## 5. Records and follow-up

| Record | What it holds |
|---|---|
| AI event log | What happened, the effect, what was done and the lesson. |
| Corrective action log | The finding, the action, the owner, the due date and the status. Findings from internal audits and management reviews go here too. |

Each row in the corrective action log names its source, so an action can be traced back to the event or audit that raised it. Open actions are reviewed monthly by {{org.aims_owner}} and all actions are reported to the [management review](management-review.md), which looks for patterns across events.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
