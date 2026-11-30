# AI risk method

| | |
|---|---|
| **Status** | Draft |
| **Review** | Author-reviewed |
| **Owner** | {{org.aims_owner}} |
| **Last edited** | 20 November 2026 |
| **Next review** | 31 May 2027 |
| **Version** | 0.1 |
| **Addresses** | ISO/IEC 42001:2023 clauses 6.1.1, 6.1.2, 6.1.3, 8.2 and 8.3 |

> **Adapting this document.** Rewrite the impact descriptions in section 3 in terms that mean something in your business, and decide who may accept which level of risk. Keep the scales small: three levels are enough for an organisation this size.

## 1. Purpose

This is how {{org.short_name}} finds, rates and deals with the risks of using AI. Using one method every time keeps results consistent and comparable from year to year. The risks themselves are kept in the risk register, not in this document.

## 2. Finding risks

For each AI system in the AI system register, and for the AIMS as a whole, {{org.aims_owner}} and the system owner ask what could go wrong for:

- **people**, such as customers, staff and anyone described in the information we process;
- **{{org.short_name}}**, such as a contract breach, legal penalty, lost work or damaged reputation;
- **society more widely**, such as spreading false information.

Useful prompts are confidentiality, accuracy, fairness, over-reliance on output, intellectual property, supplier changes and security. The [impact assessment](processes/ai-impact-assessment-process.md) for the system is the main source for risks to people. We also note opportunities, meaning ways AI could improve our work, and pass them to the [objectives](objectives.md).

Each risk gets a short description, the system it relates to and an owner.

## 3. Rating risks

Rate likelihood and impact from 1 to 3, with existing safeguards taken into account.

| Level | Likelihood | Impact |
|---|---|---|
| 1 | Unlikely. Not expected in the next two years | Minor. Inconvenience or rework, put right within days, no lasting effect on anyone |
| 2 | Possible. Could happen in the next two years | Moderate. Real harm or distress to a person, a customer complaint, a contract breach or a reportable data incident |
| 3 | Likely. Expected within a year, or has happened before | Serious. Lasting harm to a person, legal action or a fine, or loss of a major customer |

Multiply the two to get the score. In the risk register the three levels are written Low, Medium and High, for likelihood and for impact alike.

| Score | Rating |
|---|---|
| 1 or 2 | Low |
| 3 or 4 | Medium |
| 6 or 9 | High |

## 4. Acceptance criteria

| Rating | What we do | Who can accept it |
|---|---|---|
| Low | Accept and keep an eye on it | {{org.aims_owner}} |
| Medium | Treat it if a reasonable safeguard exists. Otherwise accept it with a written reason | {{org.top_management}} |
| High | Not accepted. Treat it until it is medium or lower, or stop the use | Nobody |

Any risk with an impact of 3 on a person goes to {{org.top_management}}, whatever its score.

## 5. When assessments are run

- Before a new AI use is approved (see [operational control](operational-control.md)).
- When a tool or its use changes in a way that matters: new kinds of information, new features, new supplier terms, or new people affected.
- After an AI event or a serious concern.
- For the whole register, once a year before the [management review](management-review.md).

## 6. Treating risks

For each risk above low, the risk owner picks one or more options:

- **avoid** it by not doing the activity, or by narrowing the use;
- **reduce** it with a safeguard, such as a setting, a rule, a check or training;
- **share** it, for example through supplier contract terms;
- **accept** it under section 4.

The treatment, the person responsible and the due date are written in the risk register, which serves as the risk treatment plan. Once the safeguard is in place the risk is rated again. That second rating is the residual risk. The person named in section 4 accepts it, and their name and the date go in the register.

## 7. Link to the Statement of Applicability

{{org.aims_owner}} compares the chosen safeguards with the controls in Annex A of the standard to check nothing needed has been missed. Each Annex A control is then marked as applied or excluded, with a reason, in the Statement of Applicability register. The [Statement of Applicability](statement-of-applicability.md) explains the rules. A safeguard we need that is not in Annex A is added to the register as our own control.

> **If you build AI.** A developer also has to assess risks across the life cycle of each system it builds, including data quality, testing and release. This method can be reused, but those risk sources are not covered here.

## Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 20 November 2026 | Exemplar text from the starter pack |
