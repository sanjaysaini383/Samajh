"""Download Google Fonts woff2 files for self-hosting and write an @font-face stylesheet.

Usage: python fetch_fonts.py <out_dir>
Fetches the CSS with a modern Chrome UA so Google serves woff2 with unicode-range subsets, keeps
only the subsets listed per family, downloads each file and writes <out_dir>/fonts.css.
"""
import re
import sys
import urllib.request
from pathlib import Path

FAMILIES = [
    # (css2 family spec, local name, subsets to keep)
    ("Bricolage+Grotesque:opsz,wght@12..96,500..800", "bricolage", {"latin"}),
    ("Inter:wght@400..700", "inter", {"latin"}),
    ("Mukta:wght@400;500;700", "mukta", {"latin", "devanagari"}),
]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main(out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    css_out = []
    for spec, local, keep in FAMILIES:
        css = get(f"https://fonts.googleapis.com/css2?family={spec}&display=swap").decode("utf-8")
        blocks = re.findall(r"/\* (\w[\w-]*) \*/\s*(@font-face \{.*?\})", css, re.S)
        n = 0
        for subset, block in blocks:
            if subset not in keep:
                continue
            family = re.search(r"font-family: '([^']+)'", block).group(1)
            style = re.search(r"font-style: (\w+)", block).group(1)
            weight = re.search(r"font-weight: ([\d ]+)", block).group(1).strip()
            url = re.search(r"url\(([^)]+)\)", block).group(1)
            uni = re.search(r"unicode-range: ([^;]+);", block).group(1)
            wtag = weight.replace(" ", "-")
            fname = f"{local}-{subset}-{wtag}.woff2"
            data = get(url)
            (out / fname).write_bytes(data)
            n += 1
            css_out.append(
                "@font-face {\n"
                f"  font-family: '{family}';\n  font-style: {style};\n  font-weight: {weight};\n"
                "  font-display: swap;\n"
                f"  src: url('/fonts/{fname}') format('woff2');\n"
                f"  unicode-range: {uni};\n}}"
            )
            print(f"{fname}: {len(data) // 1024} KB")
        if n == 0:
            raise SystemExit(f"no blocks matched for {spec}; css head: {css[:300]}")
    (out / "fonts.css").write_text(
        "/* Self-hosted web fonts (SIL Open Font License): Bricolage Grotesque for headings, Inter for the\n"
        "   interface, Mukta for Devanagari. Files fetched from Google Fonts; see scripts/fetch_fonts.py. */\n"
        + "\n".join(css_out) + "\n",
        encoding="utf-8",
    )
    print("wrote fonts.css with", len(css_out), "faces")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fonts_out")
