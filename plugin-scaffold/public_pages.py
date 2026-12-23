"""The hosted privacy, terms and support pages, rendered from this repository's Markdown."""

from __future__ import annotations

import html
import re
from pathlib import Path

from runtime import legal_effective_date

PAGES = {"/privacy": "privacy-policy.md", "/terms": "terms-of-service.md", "/support": "support.md"}
PAGE_CSP = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
STYLE = ("body{margin:0;background:#fff;color:#1d1d1f;font:17px/1.6 'SF Pro Display',-apple-system,BlinkMacSystemFont,sans-serif}"
         "main{max-width:44rem;margin:0 auto;padding:3rem 1.25rem}h1{font-size:2rem;line-height:1.2}"
         "h2{font-size:1.25rem;margin-top:2.25rem}a{color:#1F3A5F}.status{color:#6e6e73}")


def _inline(text: str) -> str:
    text = html.escape(text, quote=True)
    text = re.sub(r"\[([^\]]+)\]\(((?:https://|mailto:|/)[^)\s]*)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def _status() -> str:
    effective = legal_effective_date()
    if effective is None:
        return "Draft. This page is not in effect yet."
    return f"Effective {effective:%B} {effective.day}, {effective.year}."


def render_page(path: str) -> str:
    """A small Markdown subset: headings, paragraphs, flat lists, links, bold and code."""
    source = (Path(__file__).resolve().parent / PAGES[path]).read_text(encoding="utf-8")
    title, parts = "WisdomTwin", []
    for block in re.split(r"\n\s*\n", source.strip()):
        lines = block.splitlines()
        if block.startswith("# "):
            title = block[2:].strip()
            parts.append(f"<h1>{_inline(title)}</h1>")
            if path != "/support":
                parts.append(f'<p class="status">{_status()}</p>')
        elif block.startswith("## "):
            parts.append(f"<h2>{_inline(block[3:].strip())}</h2>")
        elif all(line.startswith("- ") for line in lines):
            parts.append("<ul>" + "".join(f"<li>{_inline(line[2:])}</li>" for line in lines) + "</ul>")
        else:
            parts.append(f"<p>{_inline(' '.join(line.strip() for line in lines))}</p>")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{STYLE}</style></head><body><main>{''.join(parts)}</main></body></html>")
