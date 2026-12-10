"""GoodBarber MCP v2 client (https://mcp.goodbarber.dev/v2/{webzine_id}/mcp).

The server only accepts OAuth 2.1 tokens (authorization code + PKCE, dynamic client
registration). The one-time browser sign-in is done by `scripts/gb_mcp_login.py`; the
client info and tokens are kept in backend/.goodbarber_mcp.json (git-ignored) and the
SDK refreshes the access token on its own afterwards.
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession
from mcp.client.auth import AuthorizationCodeResult, OAuthClientProvider, TokenStorage
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
LEGACY_TOKEN_FILE = _BACKEND_ROOT / ".goodbarber_mcp.json"
TOKEN_FILE = Path(
    os.environ.get("GOODBARBER_MCP_TOKEN_FILE")
    or str(_BACKEND_ROOT / ".mcp" / "goodbarber_mcp.json")
)
REDIRECT_URI = "http://127.0.0.1:8765/callback"


class McpNotConnectedError(RuntimeError):
    """Raised when no stored GoodBarber sign-in exists (run scripts/gb_mcp_login.py)."""


def mcp_url(webzine_id: str) -> str:
    return f"https://mcp.goodbarber.dev/v2/{webzine_id}/mcp"


def _read_token_file() -> dict:
    for path in (TOKEN_FILE, LEGACY_TOKEN_FILE):
        try:
            if path.is_file():
                data = json.loads(path.read_text())
                if isinstance(data, dict) and data:
                    return data
        except (OSError, ValueError):
            continue
    return {}


def is_connected() -> bool:
    return bool(_read_token_file().get("tokens"))


class FileTokenStorage(TokenStorage):
    def _read(self) -> dict:
        return _read_token_file()

    def _write(self, key: str, value: dict) -> None:
        data = self._read()
        data[key] = value
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(json.dumps(data, indent=2))
        TOKEN_FILE.chmod(0o600)

    async def get_tokens(self) -> OAuthToken | None:
        raw = self._read().get("tokens")
        return OAuthToken.model_validate(raw) if raw else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self._write("tokens", tokens.model_dump(mode="json", exclude_none=True))

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        raw = self._read().get("client_info")
        return OAuthClientInformationFull.model_validate(raw) if raw else None

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        self._write("client_info", client_info.model_dump(mode="json", exclude_none=True))


async def _no_interaction(_url: str) -> None:
    raise McpNotConnectedError(
        "Connexion GoodBarber MCP absente ou expirée : lancez `uv run python scripts/gb_mcp_login.py`."
    )


@asynccontextmanager
async def open_mcp_session(
    webzine_id: str,
    redirect_handler: Callable[[str], Awaitable[None]] | None = None,
    callback_handler: Callable[[], Awaitable[AuthorizationCodeResult]] | None = None,
) -> AsyncIterator[ClientSession]:
    """Initialized MCP session. Without handlers, a missing sign-in raises McpNotConnectedError."""
    if callback_handler is None and not is_connected():
        await _no_interaction("")
    auth = OAuthClientProvider(
        server_url=mcp_url(webzine_id),
        client_metadata=OAuthClientMetadata(
            client_name="Studio GoodBarber (hackathon)",
            redirect_uris=[REDIRECT_URI],
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
            token_endpoint_auth_method="none",
            scope="myapp:read myapp:write",
        ),
        storage=FileTokenStorage(),
        redirect_handler=redirect_handler or _no_interaction,
        callback_handler=callback_handler,
    )
    async with create_mcp_http_client(auth=auth) as http_client:
        async with streamable_http_client(mcp_url(webzine_id), http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
