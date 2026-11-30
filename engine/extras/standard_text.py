"""Write the text of a PDF beside it as a .txt file, for the site's copy check.

The build checks that no twelve-word run from a licensed standard appears on any page,
but it can only read .md, .txt and .xlsx files. If your copy of a standard is a PDF, run
this once and the check covers it:

    python extras/standard_text.py path/to/the-standard.pdf

It needs one extra package, used by nothing else: pip install pypdf

The text is cut into paragraphs, because the check compares runs within a paragraph: a
line that ends a sentence closes one, and a clause number or a contents line stands alone.
Page furniture (running headers, the copyright line, a licence stamp carrying the
licensee's name) is left out. The .txt file is a copy of the standard: keep it in the same
excluded folder as the PDF, and check that your licence allows a working copy.
"""
import re
import sys
from pathlib import Path

try:
    import pypdf
except ImportError:          # the one package the site itself does not need
    raise SystemExit("This tool needs the pypdf package. Install it with: pip install pypdf")

FURNITURE = re.compile(r"^(?:Licensed to |ISO Store Order|Single user licence|ISO/IEC \d+:\d{4}\(E\)|© ISO|\(c\) ISO|All rights reserved|[ivxlc]+|\d{1,3})\s*$|^(?:Licensed to |ISO Store Order|Single user licence|© ISO)", re.I)
NUMBER_ONLY = re.compile(r"^(?:[A-Z]\.)?\d+(?:\.\d+)*\s*$")
CONTENTS = re.compile(r"\.{4,}")


def paragraphs(pdf: Path) -> list[str]:
    out: list[str] = []
    cur: list[str] = []

    def close() -> None:
        if cur:
            out.append(" ".join(cur))
            cur.clear()

    for page in pypdf.PdfReader(str(pdf)).pages:
        for raw in (page.extract_text() or "").splitlines():
            line = " ".join(raw.split())
            if not line:
                close()
                continue
            if FURNITURE.search(line):
                continue
            if NUMBER_ONLY.match(line) or CONTENTS.search(line):
                close()
                out.append(line)
                continue
            cur.append(line)
            if line.endswith((".", ":", ";")):
                close()
        close()                      # a paragraph never runs across a page
    return out


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print("Give the path of one PDF file.")
        return 1
    pdf = Path(sys.argv[1])
    paras = paragraphs(pdf)
    dest = pdf.with_suffix(".txt")
    dest.write_text((chr(10) * 2).join(paras) + chr(10), encoding="utf-8")
    words = sum(len(p.split()) for p in paras)
    print(f"{dest.name}: {len(paras)} paragraphs, {words} words, longest {max(len(p.split()) for p in paras)} words")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
