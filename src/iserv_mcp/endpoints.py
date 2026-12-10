"""Parent-portal endpoints the MCP can expose.

Read endpoints stay available in every mode. Write endpoints are registered
only when the MCP setting ISERV_ACCESS is readwrite.
"""

from __future__ import annotations

from dataclasses import dataclass

from iserv_mcp.config import ACCESS_READ, ACCESS_READ_WRITE


@dataclass(frozen=True)
class Endpoint:
    name: str
    access: str
    description: str
    path: str | None = None


@dataclass(frozen=True)
class ModulePage:
    tool: str
    path: str
    description: str


MODULE_PAGES: tuple[ModulePage, ...] = (
    ModulePage("read_notifications", "/iserv/notification/", "Liest die Benachrichtigungen."),
    ModulePage(
        "read_absences",
        "/iserv/dsa-absences/absence-parents",
        "Liest die Abwesenheiten des Elternkontos.",
    ),
    ModulePage("read_conferences", "/iserv/parentconference/", "Liest die Elternsprechtage."),
    ModulePage("read_timetable", "/iserv/dsa-timetable/timetable", "Liest den Stundenplan."),
    ModulePage("read_calendar", "/iserv/calendar", "Liest den Kalender."),
    ModulePage("read_account", "/iserv/account/info", "Liest die Kontoinformationen."),
    ModulePage("read_messenger", "/iserv/messenger", "Liest die Messenger-Übersicht."),
)

ENDPOINTS: tuple[Endpoint, ...] = (
    Endpoint("session_status", ACCESS_READ, "Prüft die Anmeldung und den Zugriffsmodus."),
    Endpoint("list_endpoints", ACCESS_READ, "Zeigt, welche Endpunkte im aktuellen Modus aktiv sind."),
    Endpoint(
        "list_parent_letters",
        ACCESS_READ,
        "Listet Elternbriefe aus Posteingang oder Archiv.",
        "/iserv/parentletter/parent/index",
    ),
    Endpoint(
        "get_parent_letter",
        ACCESS_READ,
        "Liest einen Elternbrief.",
        "/iserv/parentletter/parent/show/{letter}/{child}",
    ),
    *(
        Endpoint(page.tool, ACCESS_READ, page.description, page.path)
        for page in MODULE_PAGES
    ),
    Endpoint(
        "archive_parent_letter",
        ACCESS_READ_WRITE,
        "Archiviert einen Elternbrief.",
        "/iserv/parentletter/parent/parent_hide/{letter}/{receipt}/{child}",
    ),
    Endpoint(
        "confirm_parent_letter",
        ACCESS_READ_WRITE,
        "Sendet das Bestätigungsformular eines Elternbriefs.",
        "/iserv/parentletter/parent/show/{letter}/{child}",
    ),
)


def endpoint_catalog(access: str) -> list[dict[str, object]]:
    return [
        {
            "name": endpoint.name,
            "access": endpoint.access,
            "enabled": endpoint.access == ACCESS_READ or access == ACCESS_READ_WRITE,
            "path": endpoint.path,
            "description": endpoint.description,
        }
        for endpoint in ENDPOINTS
    ]
