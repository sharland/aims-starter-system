# Reference texts

This folder is for the standards and legal texts that your AIMS quotes or relies on. It starts empty. Nothing in the pack depends on it, so you can leave it that way.

## What you can add

**Official legal texts that may be reused.** Many laws and regulations are published under terms that allow anyone to reproduce them. If your AIMS quotes one, you can add it here:

1. Check the publisher's reuse terms and note the wording they ask you to show.
2. Save the text as markdown in a subfolder of its own, named after the text.
3. List that subfolder in the settings file with `scan: true` and an `attribution` line that credits the source in the way the publisher asks.

That tells the build that the text is there, that it may be read, and how it must be credited.

## What you must never add

**Licensed standards.** ISO/IEC 42001 and other standards are copyright works sold under licence. Their text must never be pasted into this folder, into a document or into a data file. Refer to a clause or a control by its number and say in your own words what it is about. That is how every document in this pack is written.

## Keeping a licensed copy for checking only

If your organisation has bought a copy of a standard, you may keep it here so that the build can protect you from quoting it by accident:

1. Put the copy in a subfolder whose name contains "iso".
2. List that subfolder under `exclude` in the settings file.

An excluded folder is never published and never appears on a page. The build reads it for one purpose only: to check that none of its text has leaked on to a page. If it finds a match, rewrite the passage in your own words.

The check can read text, markdown and spreadsheet files, not PDFs. If your copy is a PDF, the pack includes a small tool that writes its text beside it as a `.txt` file: `engine/extras/standard_text.py`. The instructions are at the top of that file. If a folder holds only files the check cannot read, the Site health page says so, so you are never left assuming a standard is covered when it is not.

Check that your licence allows a copy to be stored where this folder lives. If the pack is kept in a shared or public repository, keep the licensed copy out of it altogether.

## In short

| Kind of text | May it go here? | Settings file |
|---|---|---|
| Official legal text with reuse permitted | Yes, as markdown in its own subfolder | Listed with `scan: true` and an `attribution` line |
| Licensed standard, such as ISO/IEC 42001 | Only in a subfolder with "iso" in its name, for the leak check | Listed under `exclude` |
| Anything else under copyright | No | Not listed |
