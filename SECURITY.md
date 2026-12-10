# Security

This server talks to your own IServ parent account. Keep credentials, the session, and any access token out of the repository.

Store them only on the local machine:

```text
~/.config/iserv-mcp/credentials.json
~/.config/iserv-mcp/session.json
~/.config/iserv-mcp/token.json
```

Those files must be readable only by you (`chmod 600`). Login never asks for a password and never writes one. You sign in on the IServ page in the browser. The server keeps the resulting session.

`ISERV_ACCESS` defaults to `read`. `readwrite` can archive a parent letter and submit its confirmation form.

If you find a way that credentials or portal content leave the account unintentionally, report it through a private GitHub security advisory. Do not open a public issue that includes sample data from the account.
