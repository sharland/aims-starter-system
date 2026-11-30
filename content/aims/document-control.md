# Document control

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clause 7.5 |

> **Adapting this document.** Set the retention periods in section 6 to match your legal and contractual duties, and say where your documents really live. Keep the header rows and their allowed values exactly as written, because the site reads them.

## 1. Purpose

This is how {{org.short_name}} writes, approves, stores and keeps the documents and records of its AIMS, so that people work from the current version and old versions can still be found.

## 2. The standard header

Every AIMS document starts with its title and then a table with these rows.

| Row | What it means | Allowed values |
|---|---|---|
| **Status** | Where the document is in its life | `Draft` (being written, not yet a rule), `In use` (approved and in force), `Superseded` (replaced, kept for the record), `Not approved` (proposed and turned down, kept for the record) |
| **Review** | Who has checked this version | `Author-reviewed` (only the writer has checked it), `Independently reviewed` (checked by someone other than the writer, normally {{org.reviewer}}), or `Approved by` followed by the approver's name and the date |
| **Owner** | The person who keeps the document correct | A name |
| **Last edited** | The date of the most recent change | A date written as day, month, year |
| **Next review** | When the document must next be looked at. The site marks it as due soon, then overdue | A date. Policy, management system and process documents carry this row, set to the next management review unless the document sets its own; records and decision records do not need it |
| **Version** | The version number | See section 3 |
| **Addresses** | The clauses and controls of the standard the document helps to meet | Clause and control numbers |

Each document ends with a revision history table showing version, date and what changed.

## 3. Versions

- Drafts are numbered 0.1, 0.2 and so on.
- The first approved version is 1.0.
- A small change that does not alter what people must do, such as a correction or clarification, raises the second number: 1.1, 1.2.
- A change to what people must do, or to who is responsible, raises the first number: 2.0.

Every change gets a line in the revision history. When a new version is approved, the old one is marked Superseded and kept.

## 4. Review and approval

1. The owner writes or edits the document. Its Review row reads Author-reviewed.
2. {{org.reviewer}} checks it for accuracy, clarity and fit with the rest of the AIMS. The row then reads Independently reviewed.
3. The approver named in [roles and responsibilities](roles-and-responsibilities.md) approves it. The row records their name and the date, and Status changes to In use.

A document is a rule only when its Status is In use. Every document is reviewed at least once a year, before the [management review](management-review.md), and whenever the activity it describes changes. A review that changes nothing is still noted in the revision history.

## 5. Where documents live

AIMS documents are text files kept in {{org.document_store}}. The site that presents the AIMS reads the header rows of every document and lists them all on its Documents page, which serves as our document register. Nobody needs to keep a separate list.

All staff can read the documents. Only {{org.aims_owner}} and {{org.reviewer}} can change them. The storage keeps earlier versions and is backed up. Printed or downloaded copies are not controlled.

Documents from outside that we rely on, such as supplier terms and assurance reports, are saved with the date they were obtained and noted in the supplier register.

## 6. Records and retention

Records are evidence of what was done, such as decision records, impact assessments, the AI event log and audit reports. Once complete they are not edited. A correction is added as a new dated entry.

| Kind of record | Kept for |
|---|---|
| Superseded versions of documents | Three years after being replaced |
| Decision records, impact assessments and risk assessments | The life of the AI system, plus three years |
| AI event log and corrective action log entries | Three years after the entry is closed |
| Audit reports and management review minutes | At least three years |
| Staff acknowledgements and competence records | While the person works for us, plus one year |

Records containing personal data are kept no longer than these periods. At the end of the period {{org.aims_owner}} deletes them, unless a legal claim or contract requires longer.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
