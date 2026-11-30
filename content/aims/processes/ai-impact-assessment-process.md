# AI impact assessment process

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clauses 6.1.4 and 8.4; Annex A.5.2 to A.5.5 |

> **Adapting this document.** Check the list of high-risk areas in step 3 against the AI law that applies where you work, and set the retention period in section 6 to match your other records. Keep the three conclusions and the rule that an assessment comes before use.

## 1. Purpose

An impact assessment asks one question: who could this use of AI affect, and how badly? It looks at people and society, not at {{org.short_name}}. Harm to the organisation is covered by the [risk method](../risk-method.md), which takes the result of this assessment as its starting point.

## 2. When to run one

- Before a new AI tool is used for work.
- Before an existing tool is used for a new purpose or with a new kind of data.
- When a supplier makes a change that alters what the tool does or what happens to our data.
- After an AI event that suggests the last assessment was wrong.
- Once a year, as a short re-read alongside the supplier check.

{{org.aims_owner}} runs the assessment with the person who wants to use the tool. {{org.reviewer}} reads the result before it is relied on. It usually takes under an hour.

## 3. The steps

1. **Name the system and the reason.** Give the register ID and the tool, what it will be used for, and why the assessment is being done now.
2. **Who could be affected, and how.** List the individuals: staff, customers, job applicants, members of the public. Then ask whether any group could be treated differently or worse, for example because of age, sex, ethnicity, disability or language. Say what could go wrong for them and whether they would know or could object.
3. **Wider society.** Test the use against areas that AI laws commonly treat as high-risk: employment decisions, access to essential services such as credit, insurance, housing or healthcare, education, and law enforcement. Ask too whether the use could mislead the public.
4. **Foreseeable misuse.** Think about how the tool could reasonably be used in ways not intended: the wrong data pasted in, output sent on without review, use creeping into decisions about people.
5. **Conclusion.** Choose negligible, minor or significant from the table in section 4 and give the reason in a sentence or two.
6. **Record it.** Fill in the [impact assessment record](ai-impact-assessment-record.md) and enter the conclusion and date in the AI system register.
7. **Pass it to risk assessment.** Each way that harm could happen becomes, or updates, a row in the risk register with a treatment and an owner.

## 4. The three conclusions

| Conclusion | Meaning | What follows |
|---|---|---|
| Negligible | No realistic way for this use to harm a person, a group or society. | Record it. Approval follows the normal [decision record](ai-use-case-decision-record-template.md). |
| Minor | Harm is possible but limited, affects few people and is easily put right. | Record it. Treatments go in the risk register and become conditions in the decision record. |
| Significant | The use could seriously affect someone's rights, opportunities, safety or livelihood, falls in a high-risk area, or would be hard to reverse. | The default answer is no. {{org.top_management}} decides, and takes outside advice before approving. |

When in doubt between two conclusions, choose the more serious one.

## 5. After the assessment

An assessment is not a permission: nothing is used until the decision record is approved. A tool found in use without an assessment is a nonconformity and is handled under [nonconformity and corrective action](../nonconformity-and-corrective-action.md).

## 6. Retention

Records are kept in {{org.document_store}} for as long as the system is in use and for at least three years after it is retired. Assessments of declined proposals are kept for three years too, so that the reasoning is there when the idea comes up again. Superseded versions are kept, not overwritten.

> **If you build AI.** An organisation that develops AI systems needs a fuller assessment: it must consider how its customers might use the system, test for biased or unsafe behaviour, and repeat the assessment through design, release and operation.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
