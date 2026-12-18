"""Build Samajh_Round1_Professional_Proposal.pdf from the HTML source and verify it.

Usage (from anywhere):
    "D:/open source/GHCI/backend/.venv/Scripts/python.exe" "D:/open source/GHCI/submissions/design/build_pdf.py"

Steps:
  1. Print the HTML to PDF with headless Chrome (vector text, embedded fonts, A4, no header/footer).
  2. Check the page count.
  3. Check that every sentence of ../round1_portal_text.txt appears in the PDF text, so the designed
     copy can never drift from the portal submission.
pypdf is needed for steps 2 and 3 (it is in backend/requirements.txt).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML = HERE / "Samajh_Round1_Professional_Proposal.html"
PDF = HERE.parent / "Samajh_Round1_Professional_Proposal.pdf"
PORTAL_TXT = HERE.parent / "round1_portal_text.txt"
EXPECTED_PAGES = 2

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    "/usr/bin/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if Path(c).is_file():
            return c
    sys.exit("Chrome not found; edit CHROME_CANDIDATES in build_pdf.py")


def build() -> None:
    chrome = find_chrome()
    if PDF.exists():
        PDF.unlink()
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=4000",
        f"--print-to-pdf={PDF}",
        HTML.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    if not PDF.exists():
        sys.exit("Chrome produced no PDF")
    print(f"wrote {PDF} ({PDF.stat().st_size:,} bytes)")


def squash(s: str) -> str:
    """Remove all whitespace so sub/superscripts and line breaks do not matter."""
    return re.sub(r"\s+", "", s).lower()


def verify() -> None:
    try:
        from pypdf import PdfReader
    except ImportError:
        print("pypdf not installed; skipping verification")
        return
    reader = PdfReader(str(PDF))
    pages = len(reader.pages)
    text = squash("".join(p.extract_text() or "" for p in reader.pages))
    print(f"pages: {pages} (expected {EXPECTED_PAGES})")
    ok = pages == EXPECTED_PAGES
    portal = PORTAL_TXT.read_text(encoding="utf-8")
    # The title line is set as wordmark + subtitle in the design; check its two halves separately.
    title, body = portal.split("\n", 1)
    title_parts = [t.strip(" :") for t in title.split(":", 1)]
    sentences = title_parts + [s.strip() for s in re.split(r"(?<=[.])\s+", body) if len(s.strip()) > 12]
    missing = [s for s in sentences if squash(s) not in text]
    print(f"portal sentences: {len(sentences)}; missing from PDF: {len(missing)}")
    for s in missing:
        print("  MISSING:", s[:90])
    ok = ok and not missing
    has_dev = any("\u0900" <= ch <= "\u097f" for ch in text)
    print(f"devanagari present: {has_dev}")
    ok = ok and has_dev
    if not ok:
        sys.exit("verification failed")
    print("verification passed")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
    verify()
