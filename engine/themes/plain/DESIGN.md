# Plain: the design system

The look of the site when no brand is applied. It is meant to read like a well-kept
handbook: quiet, dense enough to work in, and impossible to mistake for a marketing page.
Everything is in `site.css`; the tokens at the top of that file are the only values you
need to change to make it your own.

## Principles

1. **The words do the work.** A status is a word ("In use", "Open") with a small square in
   front of it. The square's colour helps a scanning eye; the word is what is read, printed
   and announced by a screen reader. Nothing is conveyed by colour alone.
2. **Rules, not boxes.** Structure comes from hairlines and one heavy rule under the top
   bar and above the summary. There are no cards, no panels, no shadows and no rounded
   containers.
3. **Tables are the main layout.** A management system is mostly lists of things with an
   owner, a status and a date. They are shown as tables, with numbers set in tabular figures
   so columns line up.
4. **One accent.** Links and focus rings use a single deep blue-green. No second accent, no
   gradients, no decorative colour.
5. **Nothing fetched.** The site uses the fonts already on the reader's machine and loads
   nothing from the internet, so it works from a file share or a laptop with no network.
6. **Readable first.** Body text is the reader's own default size. Lines of prose stop at
   about 68 characters. Every text colour meets 4.5:1 contrast on both surfaces in both
   themes, and the build checks it.

## Tokens

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--paper` | `#ffffff` | `#121212` | Page background |
| `--wash` | `#f4f4f1` | `#1c1c1b` | Code, the highlighted row |
| `--ink` | `#111111` | `#f4f4f4` | Headings, emphasis |
| `--text` | `#1f1f1f` | `#e6e6e6` | Body text |
| `--text-soft` | `#595959` | `#adadad` | Labels, captions, secondary text |
| `--link` | `#0b4f6c` | `#9fd3ea` | Links and focus rings (the one accent) |
| `--line` | `#dcdcd7` | `#343432` | Hairlines between rows and sections |
| `--rule` | `#111111` | `#e6e6e6` | The heavy rules that give the page its structure |
| `--ok` | `#1a7f4b` | `#58c48a` | Square beside a status that is in place |
| `--part` | `#b26a00` | `#e5a53a` | Square beside a status that is partly there or in draft |
| `--open` | `#b3261e` | `#f0857d` | Square beside a status that is open or overdue |
| `--off` | `#8a8a8a` | `#8f8f8f` | Square beside a status that is not applicable or superseded |

## The warning block

A warning is a paragraph with a 3px rule down its left edge in `--open`, and its first word,
"Warning", set in bold in the same colour. There is no box or fill.

## Type

One family: the system interface font (`system-ui`, falling back through Segoe UI, Roboto
and Helvetica). Clause numbers, step numbers and code use the system monospace font.

| Role | Size | Weight |
|---|---|---|
| Page title | 1.875rem | 650 |
| Section heading | 1.25rem | 650 |
| Sub-heading | 1.0625rem | 650 |
| Body | 1rem, line height 1.55 | 400 |
| Table and side text | 0.875rem | 400 |
| Label and caption | 0.8125rem | 400, in `--text-soft` |

Labels are written in sentence case. Nothing is set in capitals or letter-spaced.

## Space and shape

- Spacing steps from a 0.25rem unit: 0.25, 0.5, 0.75, 1, 1.5, 2.5.
- Corners are square. Form controls and buttons take a 2px radius so they read as controls.
- Buttons are an outline and a label. There is no filled button, because nothing on the
  site is a call to action.

## What it deliberately leaves out

Rows of large number tiles, pill-shaped tags, coloured cards, icons used as decoration,
emoji, capitalised micro-headings, drop shadows and gradients. If a change needs one of
these to make its point, the point probably belongs in a table.

## Making it yours

Copy this folder to `themes/<your-name>/`, change the tokens, and set `site.theme` to that
name in the site's settings file. Add a `logo.svg` to the folder and it appears beside the
site name. A `fonts/` folder is copied with the theme if you want to ship a typeface.
