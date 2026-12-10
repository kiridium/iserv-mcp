"""MCP tools for the logged-in IServ parent account."""

from __future__ import annotations

import json
import logging
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from iserv_mcp.client import IServClient, IServError
from iserv_mcp.config import (
    ACCESS_READ,
    ACCESS_READ_WRITE,
    ConfigError,
    load_access_mode,
    load_credentials,
)
from iserv_mcp.endpoints import MODULE_PAGES, endpoint_catalog
from iserv_mcp.letters import is_uuid, parse_letter_detail, parse_letter_list
from iserv_mcp.pages import parse_module_page

logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="[iserv-mcp] %(levelname)s %(message)s",
)

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=True)
ARCHIVE_WRITE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=True,
    open_world_hint=True,
)
CONFIRM_WRITE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)

_client: IServClient | None = None


def _session() -> IServClient:
    global _client
    if _client is None:
        _client = IServClient(load_credentials())
    return _client


def _json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _fail(error: Exception) -> str:
    return _json({"error": str(error)})


def _instructions(access: str) -> str:
    if access == ACCESS_READ_WRITE:
        return (
            "Elternkonto auf IServ. Lesen und Schreiben ist aktiv. "
            "archive_parent_letter verschiebt einen Brief ins Archiv. "
            "confirm_parent_letter sendet das Bestätigungsformular."
        )
    return (
        "Elternkonto auf IServ. Nur Lesen ist aktiv. "
        "Schreibende Endpunkte bleiben aus, bis ISERV_ACCESS in den MCP-Einstellungen "
        f"auf {ACCESS_READ_WRITE} steht."
    )


def create_server(access: str | None = None) -> MCPServer:
    mode = access if access is not None else load_access_mode()
    if mode not in (ACCESS_READ, ACCESS_READ_WRITE):
        raise ConfigError(f"Unbekannter Zugriffsmodus: {mode}")

    server = MCPServer("iserv", instructions=_instructions(mode), log_level="WARNING")
    _register_read_tools(server)
    if mode == ACCESS_READ_WRITE:
        _register_write_tools(server)
    return server


def _register_read_tools(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def session_status() -> str:
        """Prüft die Anmeldung und nennt den Zugriffsmodus aus den MCP-Einstellungen."""
        try:
            name = _session().display_name()
            mode = load_access_mode()
        except (ConfigError, IServError) as error:
            return _fail(error)
        return _json(
            {
                "signed_in": True,
                "display_name": name,
                "access": mode,
                "writes_enabled": mode == ACCESS_READ_WRITE,
            }
        )

    @server.tool(annotations=READ_ONLY)
    def list_endpoints() -> str:
        """Zeigt alle anbindbaren Endpunkte und ob sie im aktuellen Modus aktiv sind."""
        try:
            mode = load_access_mode()
        except ConfigError as error:
            return _fail(error)
        return _json({"access": mode, "endpoints": endpoint_catalog(mode)})

    @server.tool(annotations=READ_ONLY)
    def list_parent_letters(archive: bool = False, search: str = "") -> str:
        """Listet die Elternbriefe des angemeldeten Kontos.

        archive: True liest das Archiv, sonst den Posteingang.
        search: optionaler Suchbegriff. Das Archiv liefert erst mit Suche Zeilen.
        """
        try:
            letters = parse_letter_list(
                _session().list_letters_html(archive=archive, search=search or None)
            )
        except (ConfigError, IServError) as error:
            return _fail(error)
        return _json(
            {
                "source": "archive" if archive else "inbox",
                "count": len(letters),
                "letters": [letter.to_dict() for letter in letters],
            }
        )

    @server.tool(annotations=READ_ONLY)
    def get_parent_letter(letter_uuid: str, child_uuid: str) -> str:
        """Liest einen Elternbrief. Die UUIDs kommen aus list_parent_letters."""
        if not is_uuid(letter_uuid) or not is_uuid(child_uuid):
            return _fail(ValueError("letter_uuid und child_uuid müssen UUIDs sein."))
        try:
            html = _session().letter_html(letter_uuid, child_uuid)
            letter = parse_letter_detail(html, letter_uuid, child_uuid)
        except (ConfigError, IServError, ValueError) as error:
            return _fail(error)
        return _json(letter.to_dict())

    for page in MODULE_PAGES:
        _register_module_tool(server, page.tool, page.path, page.description)


def _register_module_tool(server: MCPServer, name: str, path: str, description: str) -> None:
    def read_page() -> str:
        try:
            html = _session().page_html(path)
        except (ConfigError, IServError) as error:
            return _fail(error)
        payload = parse_module_page(html)
        payload["endpoint"] = name
        payload["path"] = path
        return _json(payload)

    read_page.__name__ = name
    read_page.__doc__ = description
    server.add_tool(read_page, name=name, description=description, annotations=READ_ONLY)


def _register_write_tools(server: MCPServer) -> None:
    @server.tool(annotations=ARCHIVE_WRITE)
    def archive_parent_letter(letter_uuid: str, child_uuid: str) -> str:
        """Archiviert einen Elternbrief. Der Brief verschwindet aus dem Posteingang."""
        if not is_uuid(letter_uuid) or not is_uuid(child_uuid):
            return _fail(ValueError("letter_uuid und child_uuid müssen UUIDs sein."))
        try:
            _session().archive_parent_letter(letter_uuid, child_uuid)
        except (ConfigError, IServError) as error:
            return _fail(error)
        return _json(
            {
                "archived": True,
                "letter_uuid": letter_uuid,
                "child_uuid": child_uuid,
            }
        )

    @server.tool(annotations=CONFIRM_WRITE)
    def confirm_parent_letter(letter_uuid: str, child_uuid: str) -> str:
        """Sendet das Bestätigungsformular eines Elternbriefs an die Schule."""
        if not is_uuid(letter_uuid) or not is_uuid(child_uuid):
            return _fail(ValueError("letter_uuid und child_uuid müssen UUIDs sein."))
        try:
            _session().confirm_parent_letter(letter_uuid, child_uuid)
        except (ConfigError, IServError) as error:
            return _fail(error)
        return _json(
            {
                "confirmed": True,
                "letter_uuid": letter_uuid,
                "child_uuid": child_uuid,
            }
        )


mcp = create_server()
