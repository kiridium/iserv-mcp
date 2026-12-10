"""Parse the IServ parent-letter pages. Those pages are HTML, not JSON."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime

from bs4 import BeautifulSoup, Tag

DATE_FORMAT = "%d.%m.%Y %H:%M"
DATE_FORMAT_DAY = "%d.%m.%Y"
UNREAD_CLASS = "parent-index-table-unread"
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
SHOW_PATH = re.compile(
    rf"/iserv/parentletter/parent/show/({_UUID})/({_UUID})",
    re.IGNORECASE,
)
HIDE_PATH = re.compile(
    rf"/iserv/parentletter/parent/parent_hide/({_UUID})/({_UUID})/({_UUID})",
    re.IGNORECASE,
)
UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)

COLUMN_TITLE = 1
COLUMN_CHILD = 2
COLUMN_SENDER = 3
COLUMN_ADDITIONAL_SENDERS = 4
COLUMN_RECIPIENT = 5
COLUMN_PUBLISHED = 6

NAVIGATION_HREFS = ("/parent/index", "/parent/archive", "/parent_hide/")


@dataclass
class LetterSummary:
    letter_uuid: str
    child_uuid: str
    title: str
    child: str
    sender: str
    additional_senders: str
    recipient: str
    published_at: str | None
    unread: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class LetterDetail:
    letter_uuid: str
    child_uuid: str
    title: str
    metadata: dict[str, str] = field(default_factory=dict)
    body: str = ""
    attachments: list[dict[str, str]] = field(default_factory=list)
    receipt_uuid: str | None = None
    confirmable: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def is_uuid(value: str) -> bool:
    return bool(UUID_PATTERN.fullmatch(value.strip()))


def parse_letter_list(html: str) -> list[LetterSummary]:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("#crud-table")
    if table is None:
        return []

    letters: list[LetterSummary] = []
    for row in table.select("tbody tr"):
        letter = _parse_row(row)
        if letter is not None:
            letters.append(letter)
    return letters


def parse_letter_detail(html: str, letter_uuid: str, child_uuid: str) -> LetterDetail:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one(".parent-show")
    if root is None:
        raise ValueError("Die Briefseite enthält keinen Elternbrief.")

    title_node = root.select_one("h2")
    title = _clean(title_node.get_text(" ", strip=True) if title_node else "")
    body_node = root.select_one(".parent-letter-body")
    body = body_node.get_text("\n", strip=True) if body_node else ""

    receipt = archive_target(html)
    return LetterDetail(
        letter_uuid=letter_uuid,
        child_uuid=child_uuid,
        title=title,
        metadata=_metadata(root),
        body=body,
        attachments=_attachments(root),
        receipt_uuid=receipt[1] if receipt is not None else None,
        confirmable=confirmation_token(html) is not None,
    )


def archive_target(html: str) -> tuple[str, str, str] | None:
    """Return letter, receipt and child UUIDs from the Archivieren link."""
    soup = BeautifulSoup(html, "html.parser")
    for link in soup.select('a[href*="/parent_hide/"]'):
        match = HIDE_PATH.search(link.get("href") or "")
        if match is not None:
            return match.group(1), match.group(2), match.group(3)
    return None


def confirmation_token(html: str) -> str | None:
    """Return the receipt-form token. Callers must not put this value in tool output."""
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one('form[name="form"] input[name="form[_token]"]')
    if node is None:
        return None
    token = str(node.get("value") or "").strip()
    return token or None


def _parse_row(row: Tag) -> LetterSummary | None:
    link = row.select_one('a[href*="/iserv/parentletter/parent/show/"]')
    if link is None:
        return None
    match = SHOW_PATH.search(link.get("href") or "")
    if match is None:
        return None

    cells = [_clean(cell.get_text(" ", strip=True)) for cell in row.find_all("td")]
    published = _cell(cells, COLUMN_PUBLISHED)
    return LetterSummary(
        letter_uuid=match.group(1),
        child_uuid=match.group(2),
        title=_cell(cells, COLUMN_TITLE),
        child=_cell(cells, COLUMN_CHILD),
        sender=_cell(cells, COLUMN_SENDER),
        additional_senders=_cell(cells, COLUMN_ADDITIONAL_SENDERS),
        recipient=_cell(cells, COLUMN_RECIPIENT),
        published_at=_normalize_date(published),
        unread=UNREAD_CLASS in " ".join(row.get("class") or []),
    )


def _metadata(root: Tag) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for row in root.select(".panel-heading tr"):
        label_node = row.select_one("strong")
        value_cells = row.find_all("td")
        if label_node is None or len(value_cells) < 2:
            continue
        label = _clean(label_node.get_text(" ", strip=True)).rstrip(":")
        value = _clean(value_cells[1].get_text(" ", strip=True))
        if label:
            metadata[label] = value
    return metadata


def _attachments(root: Tag) -> list[dict[str, str]]:
    attachments: list[dict[str, str]] = []
    seen: set[str] = set()
    for link in root.select("a[href]"):
        href = link.get("href") or ""
        if not href or href.startswith("#") or any(part in href for part in NAVIGATION_HREFS):
            continue
        if "translator" in " ".join(link.get("class") or []):
            continue
        if href in seen:
            continue
        if not _looks_like_file(href):
            continue
        seen.add(href)
        attachments.append({"name": _clean(link.get_text(" ", strip=True)) or href, "href": href})
    return attachments


def _looks_like_file(href: str) -> bool:
    lowered = href.lower()
    return (
        "/file/" in lowered
        or "download" in lowered
        or "/attachment" in lowered
        or lowered.endswith((".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png", ".zip"))
    )


def _cell(cells: list[str], index: int) -> str:
    if index >= len(cells):
        return ""
    return cells[index]


def _normalize_date(value: str) -> str | None:
    if not value:
        return None
    for date_format in (DATE_FORMAT, DATE_FORMAT_DAY):
        try:
            return datetime.strptime(value, date_format).isoformat(timespec="minutes")
        except ValueError:
            continue
    return value


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
