# Vita Dream MCP connectivity PoC

Read-only connectivity probe using Python 3.11+ and the official MCP Python SDK v2. It checks DNS/HTTPS, the endpoint response, RFC 9728 protected-resource metadata and the advertised authorization-server metadata. The OAuth mode uses SDK `BrowserAuth`, then initializes MCP and calls only `list_tools`; it never calls a tool.

## Requirements

- Python 3.11+ (this machine: Python 3.12.10)
- Outbound access to PyPI and `dream.vita.day`
- Optional Vita Dream pre-registered OAuth client credentials

## Windows PowerShell setup

Run from `F:\pipeline\mcp_connection_test`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Put the approved client ID and, if issued, secret in `.env`. The pre-registered client callback URI must be registered with Vita Dream as `http://127.0.0.1:3030/{issuer_hash}/callback`. The issuer hash is supplied by the SDK from the issuer published in OAuth metadata. The secret and OAuth token store are excluded by `.gitignore`.

## Commands

Basic network and discovery probe (does not attempt OAuth registration):

```powershell
.\.venv\Scripts\python.exe .\test_connection.py basic
```

OAuth, MCP initialization and actual tool listing:

```powershell
.\.venv\Scripts\python.exe .\test_connection.py oauth
```

`BrowserAuth` opens the system browser when approval is required and receives the redirect on loopback. Sign in with your own enterprise account. The SDK follows the authorization metadata published by the server; this program does not guess OAuth endpoints. If registration is forbidden, it records the SDK error and does not intentionally retry registration.

## HTTP results

- `401`: authentication is required or credentials were rejected.
- `403`: authorization or client registration forbidden. Cloudflare challenge detection and Ray ID are recorded separately.
- `429`: rate limited; OAuth is skipped to avoid adding requests.
- An HTTP response alone is not MCP success. `CONNECTED` means OAuth succeeded, the SDK opened/initialized a session, and `list_tools` succeeded.

`connection_report.json` records status, metadata, Cloudflare Ray ID when available, capabilities and actual tool names/schemas. It never stores OAuth token values or the client secret.
