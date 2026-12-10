"""Turn a parent-portal HTML page into a short text payload."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

MAX_PAGE_TEXT = 8000


def parse_module_page(html: str) -> dict[str, object]:
    soup = BeautifulSoup(html, "html.parser")
    title = ""
    if soup.title is not None:
        title = _clean(soup.title.get_text(" ", strip=True))
        title = re.sub(r"\s*-\s*IServ\s*-\s*.*$", "", title).strip()

    for tag in soup.select("script, style, nav, header, footer"):
        tag.decompose()

    root = soup.select_one("main") or soup.select_one("#content") or soup.body
    text = root.get_text("\n", strip=True) if root is not None else ""
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    truncated = len(text) > MAX_PAGE_TEXT
    if truncated:
        text = text[:MAX_PAGE_TEXT].rstrip()

    return {
        "title": title,
        "text": text,
        "empty": text == "",
        "truncated": truncated,
    }


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
