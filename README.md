# IServ MCP

A local MCP server for your own IServ parent account. You sign in through the browser. The server then reads the same portal pages a parent can open: parent letters, notifications, absences, parent-teacher conferences, the timetable, the calendar, the account page, and the messenger overview.

These modules have no published API. The server uses the portal session. This project is independent of IServ GmbH. IServ is a trademark of IServ GmbH.

Write access stays off unless you turn it on.

## Installation

Python 3.11 or newer is required.

```bash
python -m venv .venv
.venv/bin/pip install -e .
mkdir -p ~/.config/iserv-mcp
cp credentials.example.json ~/.config/iserv-mcp/credentials.json
chmod 600 ~/.config/iserv-mcp/credentials.json
```

Set `url` in `~/.config/iserv-mcp/credentials.json` to your school address, for example `https://schule.example`. Leave the password out of this file. The login command never asks for it and never stores it.

```bash
.venv/bin/python -m iserv_mcp login
.venv/bin/python -m iserv_mcp check
```

`login` opens the IServ page in its own browser window. You enter the account and password there. The server keeps only the session cookie.

## Cursor

```json
{
  "mcpServers": {
    "iserv": {
      "command": "/absolute/path/iserv-mcp/.venv/bin/python",
      "args": ["-m", "iserv_mcp"],
      "cwd": "/absolute/path/iserv-mcp",
      "env": {
        "ISERV_CONFIG": "/home/you/.config/iserv-mcp/credentials.json",
        "ISERV_ACCESS": "read"
      }
    }
  }
}
```

After you change this entry, reload the server in the MCP settings.

## Access

The server reads `ISERV_ACCESS` when it starts.

- `read` is the default. Only read tools are registered.
- `readwrite` also registers `archive_parent_letter` and `confirm_parent_letter`.

Restart the server after you change the value. `session_status` reports whether writes are enabled. `list_endpoints` lists every endpoint and shows which ones the current mode exposes.

## Endpoints

Read tools:

- `session_status` checks the session and the access mode.
- `list_endpoints` lists the endpoints available in the current mode.
- `list_parent_letters` lists the inbox. Set `archive` to true for the archive. The archive returns rows only when `search` is set.
- `get_parent_letter` reads one letter. Take the UUIDs from `list_parent_letters`.
- `read_notifications` reads notifications.
- `read_absences` reads absences.
- `read_conferences` reads parent-teacher conferences.
- `read_timetable` reads the timetable.
- `read_calendar` reads the calendar.
- `read_account` reads the account page.
- `read_messenger` reads the messenger overview.

Write tools, only when `ISERV_ACCESS` is `readwrite`:

- `archive_parent_letter` moves one letter to the archive.
- `confirm_parent_letter` submits that letter's confirmation form to the school.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests
```

## Disclaimer

You use this software at your own risk. It is provided as is, without warranty of any kind. The authors and copyright holders accept no liability for damage, data loss, or any other consequence of its use, including actions on a school account such as a submitted confirmation or an archived letter.

The warranty and liability clause in `LICENSE` is the binding text.

## License

MIT. See `LICENSE`.
