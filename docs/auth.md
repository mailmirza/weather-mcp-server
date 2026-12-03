# Authentication options

Three levels, from simplest to most capable. Which one you can use depends on the MCP client.

## 1. No authentication

Fine for local stdio use and for public read-only data. Anyone who can reach an HTTP URL can call every tool.

## 2. Static bearer token (middleware)

One shared secret, checked on every request. Works with clients that let you set an
`Authorization` header (MCP Inspector's Custom Headers does). Claude Desktop's custom connector
dialog did not offer a header field when this was tested; it showed OAuth client ID and secret.

```python
import os
import secrets
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

EXPECTED_TOKEN = os.getenv("MCP_AUTH_TOKEN")


class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not EXPECTED_TOKEN:  # no token configured: auth disabled
            return await call_next(request)

        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return JSONResponse({"error": "Unauthorized"}, status_code=401)
        if not secrets.compare_digest(header[7:], EXPECTED_TOKEN):
            return JSONResponse({"error": "Forbidden"}, status_code=403)
        return await call_next(request)


# when starting the server:
mcp.run(transport="http", host="127.0.0.1", port=8000,
        middleware=[Middleware(BearerAuthMiddleware)])
```

Generate a token with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as
`MCP_AUTH_TOKEN` in the server's environment, never in the code. `compare_digest` avoids leaking
information through comparison timing. A single shared token means you cannot revoke one person
without rotating it for everyone.

## 3. OAuth with GitHub

Each user signs in with their own identity and the server never sees their password.
The weather server enables this when `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` are set.
It was tested with FastMCP 3.4.7 and MCP Inspector.

1. On GitHub, go to Settings, Developer settings, OAuth Apps, New OAuth App.
2. Set the callback URL to `<MCP_BASE_URL>/auth/callback`.
3. Set the environment variables and start the server over HTTP:

```bash
export GITHUB_CLIENT_ID=...
export GITHUB_CLIENT_SECRET=...
export MCP_BASE_URL=https://mcp.example.com
MCP_TRANSPORT=http python server.py
```

Notes:

- `MCP_BASE_URL` and the registered callback URL must match exactly. For local testing use
  `http://localhost:8000`. Claude's connector dialog requires `https://`, so it needs a real hostname.
- Quick tunnels (cloudflared, ngrok) give a new URL on every restart, which breaks the registered
  callback. A fixed hostname on a VPS avoids this.
- The flow is the standard authorization-code exchange: the browser carries a short-lived code, and
  the server swaps it for a token using the client secret. The secret never reaches the browser.
- Other providers (Google, Microsoft and so on) follow the same flow with different endpoints and scopes.
