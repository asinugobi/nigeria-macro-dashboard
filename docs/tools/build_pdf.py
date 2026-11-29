"""Render WRITEUP.md to a print-styled HTML page (then print it to PDF with headless Chrome).

Usage:  python docs/tools/build_pdf.py && "<Chrome>" --headless --print-to-pdf=... docs/writeup_print.html
"""
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
md = (ROOT / "WRITEUP.md").read_text()
body = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
# image paths in WRITEUP.md are relative to the repo root; the HTML lives in docs/
body = body.replace('src="docs/', 'src="')
body = body.replace('href="docs/', 'href="')
# drop table header rows that are entirely empty (markdown key/value tables)
body = re.sub(r"<thead>\s*<tr>(\s*<th>\s*</th>)+\s*</tr>\s*</thead>", "", body)

css = """
@page { size: Letter; margin: 0.6in 0.6in 0.7in; }
body { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; font-size: 10pt; line-height: 1.42; color: #1a1a1a; }
h1 { font-size: 19pt; margin: 0 0 4pt; color: #0b3d2e; }
h1 + p { color: #555; margin-top: 0; }
h2 { font-size: 14pt; margin-top: 18pt; padding-bottom: 3pt; border-bottom: 2px solid #0b7a4b; color: #0b3d2e; break-after: avoid; }
h3 { font-size: 11.5pt; margin-top: 12pt; color: #0b3d2e; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 8.6pt; break-inside: auto; }
th, td { border: 1px solid #cfd6d2; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #eaf3ee; }
tr { break-inside: avoid; }
img { max-width: 100%; display: block; margin: 6pt auto 10pt; border: 1px solid #cfd6d2; break-inside: avoid; }
p:has(> img) { break-inside: avoid; }
code { font-family: Menlo, monospace; font-size: 8.4pt; background: #f3f5f4; padding: 0 2px; }
pre { background: #f3f5f4; padding: 6pt 8pt; font-size: 7.6pt; white-space: pre-wrap; word-break: break-all; break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { margin: 6pt 0; padding: 4pt 10pt; border-left: 3px solid #0b7a4b; background: #f6faf8; }
a { color: #0b6b43; text-decoration: none; }
hr { border: 0; border-top: 1px solid #ddd; margin: 14pt 0; }
"""
html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Nigeria Country Dashboard — Submission</title>
<style>{css}</style></head><body>{body}</body></html>"""
(ROOT / "docs" / "writeup_print.html").write_text(html)
print("wrote docs/writeup_print.html")
