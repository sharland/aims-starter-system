# AI management system starter pack

A ready-to-adapt AI management system (AIMS) for a small or medium-sized organisation
working towards ISO/IEC 42001, with a small site that shows where everything stands.

You get:

- **Exemplar documents** for every clause and control area, written for an organisation
  that uses third-party AI tools: policy, scope, roles, risk method, impact assessment
  process, decision records, audit and review, and the rest. They are in `content/`.
- **Registers** as plain spreadsheets in `data/`: AI systems, Statement of Applicability,
  risks, corrective actions, suppliers.
- **A site** built from those files, in `site/`. It opens from disk with no server, works
  offline, and sends nothing anywhere. It shows what to do next, what is overdue for
  review, who owns what, and what the build found to fix.

The pack does not include the text of ISO/IEC 42001. You need your own licensed copy to
work towards conformity; the documents here refer to its clauses by number.

## Look first

Open `site/index.html` in a browser. That is the site built from the exemplar content,
exactly as shipped. Nothing needs installing to read it.

## Make it yours

You need Python 3.10 or later (from python.org). Then, in this folder:

| | Windows | macOS or Linux |
|---|---|---|
| Once, to set up | double-click `setup.cmd` | `sh setup.sh` |
| After every change | double-click `build.cmd` | `sh build.sh` |
| To use the Site maintenance page, or share on your network | `serve.cmd` | `sh serve.sh` |
| To open the site ready for editing | `start-site.cmd` | `start-site.command` |

From a Windows command prompt, type each command with a dot and a backslash in front of it, for example `.\build.cmd`.

1. **Put your names in.** Open `site-config.yaml` in a text editor and change the
   `organisation` block at the top: your company name, who runs it, who owns the AIMS,
   where concerns go. Build. Every document now reads as yours.
2. **Follow "Where to start".** The site's guide lists the steps in a sensible order and
   shows which are in place. Begin by listing the AI tools your organisation really uses
   in `data/inventory.csv`, in place of any example rows there.
3. **Adapt each document.** Every document opens with a short note saying what to change
   first. When a document says what you actually do, set its `Status` to `In use`, and
   update its row in the clause table in `content/aims/README.md`.
4. **Check "Site health".** The link at the foot of every page lists what the last build
   found: a missing owner, a review date that has passed, a register row with a gap.

## Start empty

"Look first" shows the pack as shipped, with examples written about a fictional company:
its AI tools, its decisions, its events and its dates. They are there to show what finished
work looks like. When you are ready to write your own, the reset clears them away and
leaves empty templates:

- the two example decision records are deleted;
- the example rows in the registers are removed, and the Statement of Applicability keeps
  only its list of controls;
- passages about the fictional company are taken out of the documents, or replaced by a
  note in square brackets saying what to write there;
- each value in the `organisation` block of `site-config.yaml` becomes a prompt in square
  brackets, ready for your own. This includes any names you have already entered there. To
  keep them, set `organisation: false` under `reset:` in `site-config.yaml` before you reset.

The processes, the guidance and the shape of every document stay as they are.

To run it, start `serve.cmd` (or `sh serve.sh`), open the address it shows, follow the
**Site maintenance** link at the foot of any page and choose the reset. You are asked to type
the site's name to confirm. Without the server, run `build.cmd --reset` (or
`sh build.sh --reset`) in this folder; it asks for the same name. Add `--dry-run` to see what
would change without changing anything.

Before it changes anything, the reset copies every file it will change or delete into a
dated folder under `reset-backups/`. To undo it, copy everything in that folder except its
`README.txt` back over this folder, keeping the same folders, and build again.

Run `serve` only on a computer you alone use, and do not put it behind a proxy: any program
on the same computer can trigger the page's actions. With `lan` (`serve.cmd 8080 lan`), other
computers can read the site but cannot trigger anything. The buttons are switched on and off
in the `actions` block of `site-config.yaml`.

## How it works

- A **document** is a markdown file under `content/` with a small table under its title:
  Status, Review, Owner, Last edited, and optionally Next review and Version. The site
  reads those rows. A document can be changed in a text editor or, by the editor, on the
  site itself (see "Editing").
- The **clause table** in `content/aims/README.md` says which document satisfies each
  clause and where it stands. The overview, the guide and the **Clauses and controls**
  page come from it. That page lists every clause and every Annex A control, and joins on
  what the Statement of Applicability register says about each control.
- The **open items** file, `content/records/aims-open-items.md`, holds what is still to
  do and what is waiting for sign-off.
- A **register** is a CSV file in `data/`. Open it in any spreadsheet program, edit, save
  as CSV, build.
- The **Crosswalk** page sets ISO/IEC 42001 beside up to three other frameworks or laws
  that the reader ticks. Mappings to the EU AI Act, the NIST AI RMF, ISO/IEC 27001,
  EN 18286 and the UK regulator's AI guidance ship with the site as a starting point; they
  are indicative, not official. Adding another is one file dropped into
  `data/crosswalks/`. See the README in that folder.
- `site-config.yaml` lists every document the site shows. To add a document, add the file
  and an entry for it. The build warns about any markdown file under `content/` that has
  no entry.

## Editing

You can edit a document on the site itself. One person edits and everyone else reads; the
site's "Editing this site" page says how.

1. Double-click `start-site.cmd` (on a Mac, `start-site.command`; run `chmod +x start-site.command`
   once first, because a file copied from Windows has no permission to run). The site opens in
   your browser. To get an icon on the desktop, double-click `make-desktop-shortcut.cmd` once
   (Windows). This site uses port 8090, so it can run beside another copy on the usual port 8080.
2. Open a document. Two buttons are at the top of its page. **Edit** opens a text box with a
   preview beside it; press **Save** to write the change and build the site again. When the
   text or the title changes, not only the header rows, Last edited is set to today's date. **Ask an AI** shows a
   ready-made instruction to paste into an AI assistant, for a change that runs across several
   documents.
3. If the file was changed some other way after you opened it, the save is refused and nothing
   is written. The page then offers **Copy my text**, to keep what you typed, and **Load the
   new version**, to start again from the file as it now is.

The `edit:` block in `site-config.yaml` holds the editor's name, the build command written into
the AI instruction, and any extra rules for it.

Before each save the file as it was is copied into `edit-backups/`, under the date and time.
`edit-backups/README.txt` says how to put a copy back. Nothing removes the copies, so clear
the folder out now and then. You cannot edit registers, the settings file or documents kept
somewhere else from the site, or add or remove a document; change those in the files.

## Sharing it

- **Same office, same network drive:** put this folder on the shared drive. Everyone
  opens `site/index.html`.
- **From your own computer:** run `serve.cmd 8080 lan` or `sh serve.sh 8080 lan`, and
  colleagues on your network can read the site at your computer's address. Run it only on
  a computer you alone use (see "Start empty").
- **Internal web server:** copy the `site/` folder to any web server or intranet page. If
  you publish only `site/`, set `source_links: none` in `site-config.yaml` first, so no
  page links to a file outside it.
- **An auditor or reviewer:** `build.cmd --handover` (or `sh build.sh --handover`) writes
  a single zip into `handover/` holding the whole site, with a document register on its
  first page and nothing that links back to your systems.

## Changing how it looks

The look is the "plain" theme in `engine/themes/plain/`. Its rules are written down in
`DESIGN.md` there. To use your own colours or logo, copy the folder, change the values at
the top of `site.css`, add a `logo.svg` if you have one, and set `theme` in
`site-config.yaml` to your folder's name.

## What is in this folder

| | |
|---|---|
| `site-config.yaml` | Your settings and the list of documents |
| `content/` | The documents |
| `data/` | The registers and crosswalks |
| `site/` | The built site; safe to delete, the build makes it again |
| `reset-backups/` | The copies the reset makes before it changes anything; appears after the first reset |
| `edit-backups/` | The copies a save makes of a document before it replaces it; appears after the first save |
| `start-site.cmd`, `start-site.command`, `make-desktop-shortcut.cmd` | Open the site ready for editing, and put a shortcut on the Windows desktop |
| `engine/` | The program that builds the site; you should not need to change it |
| `setup`, `build`, `serve` | The three commands, for Windows (`.cmd`) and macOS or Linux (`.sh`) |
| `LICENSE`, `LICENSE-docs` | What you may do with the pack; see below |

## Licence

You may use, change and share this pack, including in paid work.

- **The documents and data** (`content/`, `data/`, the crosswalks and this README) are
  under Creative Commons Attribution 4.0. The file `LICENSE-docs` says what that covers.
  If you share the documents, or your own version of them, with anyone outside your
  organisation, say where they came from, link to the licence and say that you changed
  them. Documents you adapt and keep inside your own organisation need no credit line.
- **The program** (`engine/` and the scripts beside this file) is under the MIT licence
  in the file `LICENSE`. Keep that file with any copy of the program you pass on.

The copyright holder is named in both files.

## A word on proportion

A management system for ten people should be readable in an afternoon. The exemplar text
is deliberately short. Keep it that way: before adding a document, a register or a field,
ask what risk it reduces at your size. If the answer is none, leave it out.

This pack is a starting point, not legal advice and not a guarantee of certification.
