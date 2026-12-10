import os
import unittest
from unittest.mock import patch

from iserv_mcp.config import ACCESS_READ, ACCESS_READ_WRITE, ConfigError, load_access_mode
from iserv_mcp.server import create_server

WRITE_TOOLS = {"archive_parent_letter", "confirm_parent_letter"}
READ_TOOLS = {
    "session_status",
    "list_endpoints",
    "list_parent_letters",
    "get_parent_letter",
    "read_notifications",
    "read_absences",
    "read_conferences",
    "read_timetable",
    "read_calendar",
    "read_account",
    "read_messenger",
}


def _tool_names(access: str) -> set[str]:
    server = create_server(access)
    return {tool.name for tool in server._tool_manager.list_tools()}


class AccessModeTests(unittest.TestCase):
    def test_defaults_to_read(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ISERV_ACCESS", None)
            self.assertEqual(load_access_mode(), ACCESS_READ)

    def test_accepts_read_write_aliases(self) -> None:
        with patch.dict(os.environ, {"ISERV_ACCESS": "lesen-schreiben"}):
            self.assertEqual(load_access_mode(), ACCESS_READ_WRITE)

    def test_rejects_unknown_mode(self) -> None:
        with patch.dict(os.environ, {"ISERV_ACCESS": "admin"}):
            with self.assertRaises(ConfigError):
                load_access_mode()

    def test_read_mode_hides_write_tools(self) -> None:
        names = _tool_names(ACCESS_READ)
        self.assertTrue(READ_TOOLS <= names)
        self.assertTrue(WRITE_TOOLS.isdisjoint(names))

    def test_read_write_mode_registers_every_endpoint(self) -> None:
        names = _tool_names(ACCESS_READ_WRITE)
        self.assertTrue(READ_TOOLS | WRITE_TOOLS <= names)
