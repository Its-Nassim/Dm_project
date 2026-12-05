"""Build the standalone M4 report (Markdown -> HTML -> PDF).

The PDF is produced by headless Chrome/Edge, so no LaTeX or pandoc is needed.
Local images are embedded as base64 to keep the HTML self-contained.
"""
from __future__ import annotations

import base64
import mimetypes
import re
import subprocess
from pathlib import Path

import markdown

M4_DIR = Path(__file__).resolve().parents[1]
DOCS = M4_DIR / "docs"
MD_PATH = DOCS / "Rapport_M4.md"
HTML_PATH = DOCS / "Rapport_M4.html"
PDF_PATH = DOCS / "Rapport_M4.pdf"

CSS = """
@page { size: A4; margin: 17mm 15mm 18mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", "Calibri", sans-serif; color: #1f2937;
       font-size: 10.5pt; line-height: 1.5; margin: 0; }
h1 { font-size: 19pt; color: #1e3a8a; border-bottom: 3px solid #2563eb;
     padding-bottom: 6px; margin: 0 0 14px; page-break-after: avoid; }
body > h1 { page-break-before: always; }
h2 { font-size: 14.5pt; color: #1e40af; margin: 22px 0 8px;
     border-left: 5px solid #2563eb; padding-left: 9px; page-break-after: avoid; }
h3 { font-size: 12pt; color: #1f2937; margin: 16px 0 6px; page-break-after: avoid; }
p { margin: 6px 0; text-align: justify; }
ul, ol { margin: 6px 0 6px 18px; padding: 0; }
li { margin: 2px 0; }
table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 9pt;
        page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #eff6ff; color: #1e3a8a; text-align: left; }
th, td { border: 1px solid #d1d5db; padding: 4px 6px; vertical-align: top; }
tr:nth-child(even) td { background: #f9fafb; }
img { max-width: 100%; display: block; margin: 8px auto; border: 1px solid #e5e7eb;
      border-radius: 4px; page-break-inside: avoid; }
code { background: #f3f4f6; padding: 1px 4px; border-radius: 3px;
       font-family: Consolas, monospace; font-size: 8.8pt; }
pre { background: #f3f4f6; padding: 9px 11px; border-radius: 5px; overflow-x: auto;
      font-size: 8.6pt; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { border-left: 4px solid #93c5fd; background: #eff6ff;
             margin: 10px 0; padding: 6px 12px; color: #1e3a8a; }
.cover { text-align: center; padding-top: 42mm; page-break-after: always; }
.cover .kicker { letter-spacing: 2px; text-transform: uppercase; color: #2563eb;
                 font-weight: 700; font-size: 10pt; }
.cover h1 { border: 0; font-size: 30pt; margin: 14px 0 6px; }
.cover .subtitle { font-size: 15pt; color: #374151; margin-bottom: 26px; }
.cover .meta { color: #4b5563; font-size: 11pt; line-height: 1.9; }
.cover .rule { width: 70mm; height: 3px; background: #2563eb; margin: 20px auto; }
.cover .badge { display: inline-block; margin-top: 26px; padding: 6px 14px;
                background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 999px;
                color: #1e40af; font-size: 9.5pt; }
.toc { background: #f8fafc; border: 1px solid #e5e7eb; border-radius: 6px;
       padding: 10px 18px; font-size: 9pt; }
.toc ul { line-height: 1.35; }
.small { font-size: 9pt; color: #6b7280; }
"""


def embed_images(html: str, base: Path) -> str:
    def repl(match):
        src = match.group(2)
        if src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        path = (base / src).resolve()
        if not path.exists():
            print(f"[warn] image not found: {path}")
            return match.group(0)
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return f'{match.group(1)}"data:{mime};base64,{data}"'

    return re.sub(r'(src=)"([^"]+)"', repl, html)


def find_browser() -> str:
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    raise SystemExit("Chrome ou Edge introuvable pour generer le PDF.")


def main():
    text = MD_PATH.read_text(encoding="utf-8")
    body = markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        extension_configs={"toc": {"toc_depth": "2"}},
    )
    body = embed_images(body, MD_PATH.parent)
    html = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>Rapport M4 — Benchmark des six algorithmes</title>
<style>{CSS}</style></head>
<body>{body}</body></html>"""
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"HTML: {HTML_PATH} ({HTML_PATH.stat().st_size / 1024:.0f} KB)")

    browser = find_browser()
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", f"--print-to-pdf={PDF_PATH}",
           HTML_PATH.as_uri()]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or not PDF_PATH.exists():
        print(result.stdout[-2000:])
        print(result.stderr[-2000:])
        raise SystemExit("Echec de la generation PDF")
    print(f"PDF : {PDF_PATH} ({PDF_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
