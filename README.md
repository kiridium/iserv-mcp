# IServ MCP

IServ MCP is a local MCP server for your own IServ parent account. You sign in through the browser. The server then reads the same portal pages a parent can open: parent letters, notifications, absences, parent-teacher conferences, the timetable, the calendar, the account page, and the messenger overview.

These modules have no published API. The server uses the portal session. This project is independent of IServ GmbH. IServ is a trademark of IServ GmbH.

Write access is off unless you enable it.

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
10. Set the file permissions so that only you can read and write the file:

    ```bash
    chmod 600 ~/.config/iserv-mcp/credentials.json
    ```

11. Start the login:

    ```bash
    .venv/bin/python -m iserv_mcp login
    ```

    Note: The login command opens the IServ page in a separate browser window. The password stays on that page. The server keeps the session and does not keep the password.

12. Check the login:

    ```bash
    .venv/bin/python -m iserv_mcp check
    ```

## Clients

Use the same server entry in each client. Replace both paths with absolute paths on your machine. Add the entry next to servers that are already in the file. Set `ISERV_ACCESS` to `read` or `readwrite`.

### Cursor

Add the entry to `~/.cursor/mcp.json`, or to `.cursor/mcp.json` in the project.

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

Reload the server in the MCP settings after you save the file.

### Claude Desktop

Open the Claude menu, choose Settings, open the Developer tab, and click Edit Config. The file is:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "iserv": {
      "command": "/absolute/path/iserv-mcp/.venv/bin/python",
      "args": ["-m", "iserv_mcp"],
      "env": {
        "ISERV_CONFIG": "/home/you/.config/iserv-mcp/credentials.json",
        "ISERV_ACCESS": "read"
      }
    }
  }
}
```

On Windows, escape backslashes in paths, for example `"C:\\Users\\you\\.config\\iserv-mcp\\credentials.json"`. Quit Claude Desktop completely, then open it again.

### Claude Code

For one project, put the entry in `.mcp.json` at the project root. For every project on this machine, put the same `iserv` object under the top-level `mcpServers` key in `~/.claude.json`.

```json
{
  "mcpServers": {
    "iserv": {
      "type": "stdio",
      "command": "/absolute/path/iserv-mcp/.venv/bin/python",
      "args": ["-m", "iserv_mcp"],
      "env": {
        "ISERV_CONFIG": "/home/you/.config/iserv-mcp/credentials.json",
        "ISERV_ACCESS": "read"
      }
    }
  }
}
```

You can add the same server from the terminal. Start a new Claude Code session after you save the file.

```bash
claude mcp add --scope user --transport stdio iserv \
  --env ISERV_CONFIG=/home/you/.config/iserv-mcp/credentials.json \
  --env ISERV_ACCESS=read \
  -- /absolute/path/iserv-mcp/.venv/bin/python -m iserv_mcp
```

## Access

The server reads the value of `ISERV_ACCESS` when it starts.

- `read` is the default. Only read tools are registered.
- `readwrite` also registers `archive_parent_letter` and `confirm_parent_letter`.

Restart the server after you change the value. `session_status` reports whether writes are enabled. `list_endpoints` lists every endpoint and whether the current mode includes it.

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

## Development

`main` is the production branch. Branch from `main` and open one pull request back into `main`. See `CONTRIBUTING.md`.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests
```

## Disclaimer

You use this software at your own risk. It is provided "as is", without warranty of any kind. The authors and copyright holders accept no liability for damage, data loss, or any other consequences of its use, including actions on a school account such as confirming or archiving a letter.

The warranty and liability clause in `LICENSE` is the binding text.

## License

MIT. See `LICENSE`.
