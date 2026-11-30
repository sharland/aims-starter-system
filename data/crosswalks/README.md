# Crosswalks

A crosswalk shows how the clauses and controls of your AI management system line up with
another framework: a standard you already hold, a law you must meet, a customer's
questionnaire. They all appear on one page of the site, **Crosswalk**, as one table.
ISO/IEC 42001 is always the first column. A reader ticks the others to set beside it,
either in the folded "Frameworks shown" list above the table or on the **Frameworks** page,
which lists every framework and says what each mapping is. The choice is remembered in
their browser. `max_columns` in `site-config.yaml` caps how many can be shown at once; 0
means no cap.

## What you start with

Five mappings ship with the site and are switched on in `site-config.yaml` under
`crosswalks`:

| Id | What it maps to | Links open |
|---|---|---|
| `eu-ai-act` | The EU AI Act, by article and annex | The official text, at the article |
| `nist-ai-rmf` | The NIST AI Risk Management Framework, by subcategory | The page for that function |
| `iso-27001` | ISO/IEC 27001, by clause and control | The standard's catalogue page |
| `en-18286` | EN 18286, by top-level clause only | The standards body's site |
| `ico-ai-guidance` | The UK regulator's guidance on AI and data protection, by chapter | The chapter |

ISO/IEC 27001 and EN 18286 are sold, not published, so each carries a "Paid standard" flag
on the page and a list of official places to buy the text. EN 18286 is also flagged
"Outline only": it was mapped without the text, at the level of whole clauses. If you hold
a copy, refine the file and remove its `# depth: outline` line.

They are indicative mappings written for this pack, not official correspondences, and
each says so on the Frameworks page. Treat them as a starting point and check them against your own
copy of each text. To drop one, remove its id from `library`. To change which three a
new reader sees first, edit `default`.

## Adding one of your own

1. Copy `_example.csv` and give the copy a short name without a leading underscore, such
   as `customer-questionnaire.csv`. Files whose names start with an underscore are ignored.
2. Change the lines at the top that start with `#` (see the table below).
3. Replace the rows. Each row maps one reference of this management system to one or
   more references in the other framework.
4. Rebuild the site. The new framework appears on the Frameworks page and in the list
   above the Crosswalk table. Nothing
   needs adding to `site-config.yaml`, unless you want it shown by default.

To replace a mapping that ships with the site with your own, give your file the same id:
either the same file name (`iso-27001.csv`) or a line `# id: iso-27001` at the top.

## Lines at the top of the file

| Line | What it is for |
|---|---|
| `# title:` | The name of the other framework, as you want it shown |
| `# version:` | Its edition or date |
| `# kind:` | One of `standard`, `law`, `framework`, `guidance` |
| `# jurisdiction:` | Where it applies, if that matters |
| `# url:` | The framework's own home page. References link here unless a pattern below says otherwise |
| `# link:` | A pattern for the address of each reference, used for all of them |
| `# link Article:` | A pattern used only for references that start with that word. Any word can follow `link` |
| `# access:` | `paid` when the text has to be bought. The page then shows a small "Paid standard" flag beside the name, so a reader knows why its references cannot link to the clause itself |
| `# depth:` | `outline` when only whole clauses are mapped, usually because the text was not to hand. The page shows "Outline only" |
| `# obtain:` | Where the text can be had through official channels, as `Label https://www.example.org/page`, with several separated by semicolons. Shown under the table as "Get the text from" |
| `# attribution:` | Where the mapping came from, and that it is not official if it is your own |
| `# note:` | A sentence or two shown under the table |
| `# id:` | Optional. Overrides the id taken from the file name |

In a link pattern, `{number}` is replaced by the first number in the reference
(`Article 26(2)` gives `26`), `{word}` by the word after the first (`Annex III` gives
`III`), and `{target}` by the whole reference.

## Columns

| Column | What goes in it |
|---|---|
| `ref` | A clause or Annex A control of ISO/IEC 42001, such as `6.1.2` or `A.5.2` |
| `target` | The matching reference in the other framework. Put several in one cell separated by semicolons. Write `none` when there is no counterpart: recording a gap is useful |
| `relation` | Optional. How close the match is, in your own words: equivalent, partial, related |
| `note` | Optional. Anything a reader should know |
| `url` | Optional. An address for this row alone, when the patterns above do not fit |

A remark in brackets after a space is treated as a note (`EF-2.1 (in part)`). Brackets
with no space before them are part of the reference (`Article 9(2)`).

The file can be CSV, YAML or JSON. In YAML or JSON, put `title`, `version` and the rest
at the top level, link patterns in a mapping called `links`, and the rows in a list
called `rows`.

The build warns about any `ref` it does not recognise as an ISO/IEC 42001 clause or
control, so a typing mistake does not pass unnoticed.
