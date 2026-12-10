"""Run the MCP server, or check the login with `python -m iserv_mcp check`."""

from __future__ import annotations

import sys

from iserv_mcp.client import IServClient, IServError
from iserv_mcp.config import ConfigError, load_credentials
from iserv_mcp.letters import parse_letter_list
from iserv_mcp.server import mcp


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "check":
        raise SystemExit(check_login())
    if command == "login":
        from iserv_mcp.login_command import run_login

        raise SystemExit(run_login())
    mcp.run(transport="stdio")


def check_login() -> int:
    try:
        credentials = load_credentials()
        client = IServClient(credentials)
        try:
            name = client.display_name()
            count = len(parse_letter_list(client.list_letters_html(archive=False)))
        finally:
            client.close()
    except (ConfigError, IServError) as error:
        print(error, file=sys.stderr)
        return 1

    who = name or credentials.username
    print(f"Angemeldet als {who}. Posteingang: {count} Elternbriefe.")
    return 0


if __name__ == "__main__":
    main()
