# IServ MCP

Local MCP server for a parent's own IServ account. Sign-in happens in the browser. The server then exposes the modules a parent can open in the portal: parent letters, notifications, absences, parent-teacher conferences, the timetable, the calendar, the account page, and the messenger overview.

These modules have no published API. The server uses the same web session as the portal. This project is independent of IServ GmbH. IServ is a trademark of IServ GmbH.

Write access is disabled unless you enable it.

## Installation

This procedure installs the server and starts the first login.

1. If Python 3.11 is not installed, install Python 3.11 or a newer version.
2. Open a terminal.
3. Go to the project directory.
4. Make a virtual environment:

   ```bash
   python -m venv .venv
   ```

5. Install this project:

   ```bash
   .venv/bin/pip install -e .
   ```

6. Make this directory: `~/.config/iserv-mcp/`.
7. Copy `credentials.example.json` to `~/.config/iserv-mcp/credentials.json`.
8. Put the school address in the `url` field.
9. Do not put a password in the configuration file.
10. Set the file permission so only you can read and write it:

    ```bash
    chmod 600 ~/.config/iserv-mcp/credentials.json
    ```

11. Start the login:

    ```bash
    .venv/bin/python -m iserv_mcp login
    ```

    The login command opens the IServ page in the browser. You enter the account and the password on that page. The server keeps the session. The server does not keep the password.

12. Do this check:

    ```bash
    .venv/bin/python -m iserv_mcp check
    ```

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

Reload the server in the MCP settings after changing this entry.

## Access

`ISERV_ACCESS` is read when the server starts.

- `read` is the default. Only read tools are registered.
- `readwrite` also registers `archive_parent_letter` and `confirm_parent_letter`.

Restart the server after changing the value. `session_status` reports whether writes are enabled. `list_endpoints` lists every endpoint and whether the current mode exposes it.

## Endpoints

Read:

- `session_status` checks the session and the access mode.
- `list_endpoints` lists the endpoints available in the current mode.
- `list_parent_letters` lists the inbox, or the archive when `archive` is true. The archive returns rows only when `search` is set.
- `get_parent_letter` reads one letter. The UUIDs come from `list_parent_letters`.
- `read_notifications` reads notifications.
- `read_absences` reads absences.
- `read_conferences` reads parent-teacher conferences.
- `read_timetable` reads the timetable.
- `read_calendar` reads the calendar.
- `read_account` reads the account page.
- `read_messenger` reads the messenger overview.

Write, only when `ISERV_ACCESS` is `readwrite`:

- `archive_parent_letter` moves one letter to the archive.
- `confirm_parent_letter` submits that letter's confirmation form to the school.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests
```

## Disclaimer

You use this software at your own risk. It is provided "as is", without warranty of any kind. The authors and copyright holders accept no liability for damage, data loss, or other consequences that result from its use. This includes actions on a school account, such as a submitted confirmation or an archived letter.

The binding text is the warranty and liability clause in `LICENSE`.

## License

MIT. See `LICENSE`.
